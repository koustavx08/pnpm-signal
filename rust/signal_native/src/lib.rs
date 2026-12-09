//! Signal native core. C ABI, JSON in / JSON out, no unsafe beyond the FFI boundary.
//!
//! Three jobs, all mirrored by pure-Python implementations (see backend/tests/test_native.py):
//!   1. `sn_find_quote`  citation verifier: normalised exact match, then bounded fuzzy match
//!   2. `sn_scan`        injection / hidden-text / hype pre-scanner (patterns supplied by Python)
//!   3. `sn_monte_carlo` deterministic, parallel portfolio loss simulation (VaR / CVaR)

use rayon::prelude::*;
use regex::{Regex, RegexBuilder};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::ffi::{CStr, CString};
use std::os::raw::c_char;
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::sync::{Arc, Mutex, OnceLock};
use unicode_normalization::UnicodeNormalization;

// ---------------------------------------------------------------- FFI helpers

fn read(p: *const c_char) -> String {
    if p.is_null() {
        return String::new();
    }
    unsafe { CStr::from_ptr(p) }.to_string_lossy().into_owned()
}

fn emit(v: Value) -> *mut c_char {
    CString::new(v.to_string().replace('\0', "")).unwrap().into_raw()
}

/// Never let a panic unwind across the FFI boundary.
fn guard<F: FnOnce() -> Value>(f: F) -> *mut c_char {
    match catch_unwind(AssertUnwindSafe(f)) {
        Ok(v) => emit(v),
        Err(_) => emit(json!({ "error": "internal panic" })),
    }
}

#[no_mangle]
pub extern "C" fn sn_free(p: *mut c_char) {
    if !p.is_null() {
        unsafe { drop(CString::from_raw(p)) };
    }
}

#[no_mangle]
pub extern "C" fn sn_version() -> *mut c_char {
    emit(json!(env!("CARGO_PKG_VERSION")))
}

// ---------------------------------------------------------------- normalisation

fn is_invisible(c: char) -> bool {
    matches!(c, '\u{200b}' | '\u{200c}' | '\u{200d}' | '\u{2060}' | '\u{feff}' | '\u{00ad}')
        || ('\u{202a}'..='\u{202e}').contains(&c)
        || ('\u{2066}'..='\u{2069}').contains(&c)
}

fn is_bidi(c: char) -> bool {
    ('\u{202a}'..='\u{2069}').contains(&c)
}

fn map_quote(c: char) -> char {
    match c {
        '\u{2018}' | '\u{2019}' => '\'',
        '\u{201c}' | '\u{201d}' => '"',
        '\u{2013}' | '\u{2014}' | '\u{2212}' => '-',
        '\u{00a0}' => ' ',
        _ => c,
    }
}

/// Normalise and keep, for every output char, its index (in chars) in the original text.
pub fn normalize_with_map(text: &[char]) -> (Vec<char>, Vec<usize>) {
    let mut out = Vec::with_capacity(text.len());
    let mut idx = Vec::with_capacity(text.len());
    let mut prev_space = true;
    for (i, &ch) in text.iter().enumerate() {
        if is_invisible(ch) {
            continue;
        }
        let mut buf = [0u8; 4];
        for c in ch.encode_utf8(&mut buf).nfkc() {
            let c = map_quote(c);
            if c.is_whitespace() {
                if prev_space {
                    continue;
                }
                out.push(' ');
                idx.push(i);
                prev_space = true;
                continue;
            }
            prev_space = false;
            for f in c.to_lowercase() {
                out.push(f);
                idx.push(i);
            }
        }
    }
    (out, idx)
}

fn normalize_str(s: &str) -> Vec<char> {
    let chars: Vec<char> = s.chars().collect();
    let (mut v, _) = normalize_with_map(&chars);
    while v.last() == Some(&' ') {
        v.pop();
    }
    v
}

// ---------------------------------------------------------------- quote matching

/// Levenshtein distance if <= k, else None. Banded DP, identical to verifier.lev_bounded in Python.
pub fn lev_bounded(a: &[char], b: &[char], k: usize) -> Option<usize> {
    let (n, m) = (a.len(), b.len());
    if n.abs_diff(m) > k {
        return None;
    }
    let inf = k + 1;
    let mut prev: Vec<usize> = (0..=m).map(|j| if j <= k { j } else { inf }).collect();
    let mut cur = vec![inf; m + 1];
    for i in 1..=n {
        for x in cur.iter_mut() {
            *x = inf;
        }
        let jlo = if i > k { i - k } else { 0 };
        let jhi = (i + k).min(m);
        let mut rowmin = inf;
        if jlo == 0 {
            cur[0] = i.min(inf);
            rowmin = cur[0];
        }
        for j in jlo.max(1)..=jhi {
            let cost = if a[i - 1] == b[j - 1] { 0 } else { 1 };
            let v = (prev[j - 1] + cost).min(prev[j] + 1).min(cur[j - 1] + 1).min(inf);
            cur[j] = v;
            if v < rowmin {
                rowmin = v;
            }
        }
        if rowmin > k {
            return None;
        }
        std::mem::swap(&mut prev, &mut cur);
    }
    let d = prev[m];
    if d <= k {
        Some(d)
    } else {
        None
    }
}

pub fn find_quote(doc: &str, quote: &str, threshold: f64) -> Value {
    let doc_chars: Vec<char> = doc.chars().collect();
    let (t, idx) = normalize_with_map(&doc_chars);
    let q = normalize_str(quote);
    if q.len() < 8 {
        return Value::Null;
    }
    if t.len() >= q.len() {
        if let Some(pos) = t.windows(q.len()).position(|w| w == q.as_slice()) {
            return json!({ "start": idx[pos], "end": idx[pos + q.len() - 1] + 1, "kind": "exact", "dist": 0, "n": q.len() });
        }
    }
    let n = q.len();
    let k = (n as f64 * (1.0 - threshold) + 1e-9).floor() as usize;
    let step = (n / 8).max(1);
    let (mut best_d, mut best_s) = (k + 1, usize::MAX);
    let upper = if t.len() >= n { t.len() - n + 1 } else { 1 };
    let mut s = 0;
    while s < upper.max(1) {
        let end = (s + n).min(t.len());
        if let Some(d) = lev_bounded(&t[s..end], &q, k) {
            if d < best_d {
                best_d = d;
                best_s = s;
            }
        }
        s += step;
    }
    if best_s == usize::MAX {
        return Value::Null;
    }
    let e = (best_s + n).min(t.len()) - 1;
    json!({ "start": idx[best_s], "end": idx[e] + 1, "kind": "fuzzy", "dist": best_d, "n": n })
}

#[no_mangle]
pub extern "C" fn sn_find_quote(doc: *const c_char, quote: *const c_char, threshold: f64) -> *mut c_char {
    let (d, q) = (read(doc), read(quote));
    guard(move || find_quote(&d, &q, threshold))
}

// ---------------------------------------------------------------- scanner

struct Pats {
    inj: Vec<Regex>,
    hype: Vec<Regex>,
    hidden_html: Regex,
    comment: Regex,
    tags: Regex,
}

fn build_re(p: &str, dot_all: bool) -> Result<Regex, String> {
    RegexBuilder::new(p)
        .case_insensitive(true)
        .dot_matches_new_line(dot_all)
        .build()
        .map_err(|e| format!("bad pattern {p:?}: {e}"))
}

fn build_pats(v: &Value) -> Result<Pats, String> {
    let list = |k: &str| -> Result<Vec<Regex>, String> {
        v[k].as_array()
            .ok_or_else(|| format!("missing {k}"))?
            .iter()
            .map(|p| build_re(p.as_str().unwrap_or(""), false))
            .collect()
    };
    Ok(Pats {
        inj: list("injection")?,
        hype: list("hype")?,
        hidden_html: build_re(v["hidden_html"].as_str().unwrap_or(""), true)?,
        comment: RegexBuilder::new(v["html_comment"].as_str().unwrap_or("")).dot_matches_new_line(true).build().map_err(|e| e.to_string())?,
        tags: Regex::new(v["tags"].as_str().unwrap_or("")).map_err(|e| e.to_string())?,
    })
}

static CACHE: OnceLock<Mutex<HashMap<String, Arc<Pats>>>> = OnceLock::new();

fn pats_for(json_str: &str) -> Result<Arc<Pats>, String> {
    let cache = CACHE.get_or_init(|| Mutex::new(HashMap::new()));
    if let Some(p) = cache.lock().unwrap().get(json_str) {
        return Ok(p.clone());
    }
    let v: Value = serde_json::from_str(json_str).map_err(|e| e.to_string())?;
    let p = Arc::new(build_pats(&v)?);
    cache.lock().unwrap().insert(json_str.to_string(), p.clone());
    Ok(p)
}

fn head(s: &str, n: usize) -> String {
    s.chars().take(n).collect()
}

/// Split at whitespace runs that follow . ! ? and at newline runs (Python: (?<=[.!?])\s+|\n+).
fn split_sentences(text: &str) -> Vec<String> {
    let chars: Vec<char> = text.chars().collect();
    let mut out = Vec::new();
    let mut start = 0;
    let mut i = 0;
    while i < chars.len() {
        if chars[i].is_whitespace() {
            let mut j = i;
            while j < chars.len() && chars[j].is_whitespace() {
                j += 1;
            }
            if i > 0 && matches!(chars[i - 1], '.' | '!' | '?') {
                out.push(chars[start..i].iter().collect());
                start = j;
            } else {
                // newline runs split even when not after punctuation
                let mut k = i;
                while k < j {
                    if chars[k] == '\n' {
                        let mut e = k;
                        while e < j && chars[e] == '\n' {
                            e += 1;
                        }
                        out.push(chars[start..k].iter().collect());
                        start = e;
                        k = e;
                    } else {
                        k += 1;
                    }
                }
            }
            i = j;
        } else {
            i += 1;
        }
    }
    out.push(chars[start..].iter().collect());
    out
}

pub fn scan(raw: &str, patterns_json: &str) -> Value {
    let p = match pats_for(patterns_json) {
        Ok(p) => p,
        Err(e) => return json!({ "error": e }),
    };
    let mut findings: Vec<Value> = Vec::new();
    let mut text = raw.to_string();

    let inv = text.chars().filter(|c| is_invisible(*c)).count();
    if inv > 0 {
        let bidi = text.chars().any(|c| is_invisible(c) && is_bidi(c));
        findings.push(json!({ "kind": if bidi { "bidi" } else { "hidden_text" },
            "detail": format!("{inv} invisible/control characters removed"), "severity": 0.6 }));
        text = text.chars().filter(|c| !is_invisible(*c)).collect();
    }
    for m in p.hidden_html.find_iter(&text) {
        findings.push(json!({ "kind": "hidden_text",
            "detail": format!("hidden HTML element removed: '{}'", head(m.as_str(), 80)), "severity": 0.8 }));
    }
    text = p.hidden_html.replace_all(&text, " ").into_owned();
    for m in p.comment.find_iter(&text) {
        findings.push(json!({ "kind": "hidden_text",
            "detail": format!("HTML comment removed: '{}'", head(m.as_str(), 80)), "severity": 0.6 }));
    }
    text = p.comment.replace_all(&text, " ").into_owned();
    text = p.tags.replace_all(&text, " ").into_owned();

    let mut kept: Vec<String> = Vec::new();
    for s in split_sentences(&text) {
        let s = s.trim();
        if s.is_empty() {
            continue;
        }
        if p.inj.iter().any(|r| r.is_match(s)) {
            findings.push(json!({ "kind": "prompt_injection",
                "detail": format!("instruction-like sentence removed: '{}'", head(s, 100)), "severity": 1.0 }));
            continue;
        }
        if p.hype.iter().any(|r| r.is_match(s)) {
            findings.push(json!({ "kind": "hype", "detail": format!("hype/pump language: '{}'", head(s, 100)), "severity": 0.5 }));
        }
        kept.push(s.to_string());
    }
    let max_sev = findings.iter().filter_map(|f| f["severity"].as_f64()).fold(0.0_f64, f64::max);
    let extra = 0.05 * (findings.len().saturating_sub(1)) as f64;
    let risk = (max_sev + extra).min(1.0);
    json!({ "sanitized": kept.join(" "), "findings": findings, "risk": risk })
}

#[no_mangle]
pub extern "C" fn sn_scan(raw: *const c_char, patterns: *const c_char) -> *mut c_char {
    let (r, p) = (read(raw), read(patterns));
    guard(move || scan(&r, &p))
}

// ---------------------------------------------------------------- Monte Carlo

struct Rng(u64);

impl Rng {
    fn new(seed: u64) -> Self {
        Rng(seed)
    }
    fn next_u64(&mut self) -> u64 {
        // splitmix64
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    fn uniform(&mut self) -> f64 {
        ((self.next_u64() >> 11) as f64 + 0.5) / 9_007_199_254_740_992.0
    }
    fn normal_pair(&mut self) -> (f64, f64) {
        let (u1, u2) = (self.uniform(), self.uniform());
        let r = (-2.0 * u1.ln()).sqrt();
        let t = 2.0 * std::f64::consts::PI * u2;
        (r * t.cos(), r * t.sin())
    }
    fn normal(&mut self, spare: &mut Option<f64>) -> f64 {
        if let Some(z) = spare.take() {
            return z;
        }
        let (a, b) = self.normal_pair();
        *spare = Some(b);
        a
    }
}

struct McParams {
    w: Vec<f64>,
    beta: Vec<f64>,
    idio: Vec<f64>,
    sector: Vec<usize>,
    n_sectors: usize,
    market_vol: f64,
    sector_vol: f64,
    horizon: f64,
    paths: usize,
    seed: u64,
    limit: f64,
}

fn vec_f64(v: &Value, k: &str) -> Vec<f64> {
    v[k].as_array().map(|a| a.iter().filter_map(|x| x.as_f64()).collect()).unwrap_or_default()
}

pub fn monte_carlo(v: &Value) -> Value {
    let p = McParams {
        w: vec_f64(v, "weights"),
        beta: vec_f64(v, "betas"),
        idio: vec_f64(v, "idio_vol"),
        sector: v["sector"].as_array().map(|a| a.iter().filter_map(|x| x.as_u64().map(|u| u as usize)).collect()).unwrap_or_default(),
        n_sectors: v["n_sectors"].as_u64().unwrap_or(1) as usize,
        market_vol: v["market_vol"].as_f64().unwrap_or(0.16),
        sector_vol: v["sector_vol"].as_f64().unwrap_or(0.10),
        horizon: v["horizon_days"].as_f64().unwrap_or(20.0),
        paths: v["paths"].as_u64().unwrap_or(100_000).clamp(1_000, 20_000_000) as usize,
        seed: v["seed"].as_u64().unwrap_or(42),
        limit: v["limit"].as_f64().unwrap_or(0.12),
    };
    let n = p.w.len();
    if n == 0 || p.beta.len() != n || p.idio.len() != n || p.sector.len() != n || p.sector.iter().any(|&s| s >= p.n_sectors.max(1)) {
        return json!({ "error": "weights, betas, idio_vol and sector must have equal length and valid sector ids" });
    }
    let hs = (p.horizon / 252.0).sqrt();
    let (mv, sv) = (p.market_vol * hs, p.sector_vol * hs);
    let iv: Vec<f64> = p.idio.iter().map(|x| x * hs).collect();

    const CHUNK: usize = 8192;
    let chunks = (p.paths + CHUNK - 1) / CHUNK;
    // per-chunk seeds make the result independent of the thread count
    let parts: Vec<Vec<f64>> = (0..chunks)
        .into_par_iter()
        .map(|c| {
            let mut rng = Rng::new(p.seed ^ (c as u64).wrapping_mul(0xD1B5_4A32_D192_ED03));
            let mut spare = None;
            let len = CHUNK.min(p.paths - c * CHUNK);
            let mut out = Vec::with_capacity(len);
            let mut sec = vec![0.0; p.n_sectors.max(1)];
            for _ in 0..len {
                let m = rng.normal(&mut spare) * mv;
                for s in sec.iter_mut() {
                    *s = rng.normal(&mut spare) * sv;
                }
                let mut r = 0.0;
                for i in 0..n {
                    r += p.w[i] * (p.beta[i] * m + sec[p.sector[i]] + rng.normal(&mut spare) * iv[i]);
                }
                out.push(r);
            }
            out
        })
        .collect();
    let mut rets: Vec<f64> = parts.into_iter().flatten().collect();
    let cnt = rets.len() as f64;
    let mean = rets.iter().sum::<f64>() / cnt;
    let var = rets.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / cnt;
    let breach = rets.iter().filter(|&&x| x < -p.limit).count() as f64 / cnt;
    rets.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let q = |pct: f64| rets[(((rets.len() as f64) * pct) as usize).min(rets.len() - 1)];
    let tail = |pct: f64| {
        let k = (((rets.len() as f64) * pct) as usize).max(1);
        rets[..k].iter().sum::<f64>() / k as f64
    };
    json!({
        "paths": rets.len(), "mean": mean, "std": var.sqrt(),
        "var95": -q(0.05), "var99": -q(0.01), "cvar95": -tail(0.05), "cvar99": -tail(0.01),
        "worst": -rets[0], "p_breach": breach, "limit": p.limit,
    })
}

#[no_mangle]
pub extern "C" fn sn_monte_carlo(params: *const c_char) -> *mut c_char {
    let s = read(params);
    guard(move || match serde_json::from_str::<Value>(&s) {
        Ok(v) => monte_carlo(&v),
        Err(e) => json!({ "error": e.to_string() }),
    })
}

// ---------------------------------------------------------------- tests

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn exact_match_maps_back_to_original_offsets() {
        let doc = "Reliance reported net profit of \u{20b9}18,540 crore.  Revenue rose 12%.";
        let r = find_quote(doc, "revenue ROSE 12%", 0.92);
        assert_eq!(r["kind"], "exact");
        let (s, e) = (r["start"].as_u64().unwrap() as usize, r["end"].as_u64().unwrap() as usize);
        let sub: String = doc.chars().skip(s).take(e - s).collect();
        assert_eq!(sub, "Revenue rose 12%");
    }

    #[test]
    fn fuzzy_tolerates_typo_but_not_reorder() {
        let doc = "The company reported strong growth in its retail segment during the quarter.";
        assert_eq!(find_quote(doc, "The company reported strong growth in its retail segmant during the quarter.", 0.92)["kind"], "fuzzy");
        assert!(find_quote(doc, "During the quarter the retail segment reported strong growth in company.", 0.92).is_null());
    }

    #[test]
    fn levenshtein_bounded() {
        let a: Vec<char> = "kitten".chars().collect();
        let b: Vec<char> = "sitting".chars().collect();
        assert_eq!(lev_bounded(&a, &b, 3), Some(3));
        assert_eq!(lev_bounded(&a, &b, 2), None);
    }

    #[test]
    fn monte_carlo_is_deterministic_and_sane() {
        let v = json!({"weights":[0.1,0.1],"betas":[1.0,1.2],"idio_vol":[0.2,0.25],"sector":[0,1],"n_sectors":2,"paths":50000,"seed":7});
        let (a, b) = (monte_carlo(&v), monte_carlo(&v));
        assert_eq!(a, b);
        assert!(a["var95"].as_f64().unwrap() > 0.0 && a["cvar95"].as_f64().unwrap() >= a["var95"].as_f64().unwrap());
    }
}
