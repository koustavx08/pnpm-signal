//! Standalone verifier for Signal's evidence ledger. It trusts nothing from the Python app:
//! given an export it recomputes every hash itself.
//!   signal_verify chain  ledger.json            verify the whole hash chain + Merkle root
//!   signal_verify proof  proof.json [root]      verify one document's inclusion proof
use serde_json::Value;
use sha2::{Digest, Sha256};
use std::process::exit;

fn sha(s: &str) -> String {
    Sha256::digest(s.as_bytes()).iter().map(|b| format!("{:02x}", b)).collect()
}
fn leaf(e: &str) -> String { sha(&format!("leaf:{e}")) }
fn node(l: &str, r: &str) -> String { sha(&format!("node:{l}{r}")) }

fn merkle_root(entries: &[String]) -> String {
    if entries.is_empty() { return "0".repeat(64); }
    let mut level: Vec<String> = entries.iter().map(|e| leaf(e)).collect();
    while level.len() > 1 {
        let mut next = Vec::new();
        for i in (0..level.len()).step_by(2) {
            let a = &level[i];
            let b = level.get(i + 1).unwrap_or(a);
            next.push(node(a, b));
        }
        level = next;
    }
    level.remove(0)
}

fn s<'a>(v: &'a Value, k: &str) -> &'a str { v.get(k).and_then(Value::as_str).unwrap_or("") }

fn verify_proof(p: &Value, root_override: Option<&str>) -> bool {
    let mut cur = leaf(s(p, "entry_hash"));
    for step in p.get("path").and_then(Value::as_array).map(|a| a.as_slice()).unwrap_or(&[]) {
        let h = s(step, "hash");
        cur = if s(step, "side") == "right" { node(&cur, h) } else { node(h, &cur) };
    }
    cur == root_override.unwrap_or_else(|| s(p, "root"))
}

fn verify_chain(export: &Value) -> Result<String, String> {
    let docs = export.get("docs").and_then(Value::as_array).ok_or("export has no `docs` array")?;
    let mut prev = "0".repeat(64);
    let mut entries = Vec::new();
    for (i, d) in docs.iter().enumerate() {
        let id = s(d, "doc_id");
        if sha(s(d, "text")) != s(d, "content_hash") { return Err(format!("entry {i} ({id}): text does not match its content hash")); }
        if s(d, "prev_hash") != prev { return Err(format!("entry {i} ({id}): chain link broken")); }
        let e = sha(&[prev.as_str(), id, s(d, "source"), s(d, "content_hash"), s(d, "raw_hash")].join("|"));
        if e != s(d, "entry_hash") { return Err(format!("entry {i} ({id}): entry hash mismatch")); }
        prev = e.clone();
        entries.push(e);
    }
    let root = merkle_root(&entries);
    if let Some(a) = export.get("anchor") {
        if s(a, "merkle_root") != root { return Err(format!("Merkle root {root} does not match the published anchor {}", s(a, "merkle_root"))); }
        if s(a, "head_hash") != prev { return Err("head hash does not match the published anchor".into()); }
    }
    Ok(format!("OK: {} entries, head {}, merkle root {}", docs.len(), &prev[..16.min(prev.len())], root))
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 3 { eprintln!("usage: signal_verify chain <ledger.json> | proof <proof.json> [expected_root]"); exit(2); }
    let data = std::fs::read_to_string(&args[2]).unwrap_or_else(|e| { eprintln!("cannot read {}: {e}", args[2]); exit(2) });
    let v: Value = serde_json::from_str(&data).unwrap_or_else(|e| { eprintln!("invalid JSON: {e}"); exit(2) });
    match args[1].as_str() {
        "chain" => match verify_chain(&v) { Ok(m) => println!("{m}"), Err(m) => { println!("TAMPERED: {m}"); exit(1) } },
        "proof" => {
            if verify_proof(&v, args.get(3).map(String::as_str)) { println!("OK: document {} is included under the root", s(&v, "doc_id")); }
            else { println!("INVALID: proof does not lead to the root"); exit(1) }
        }
        _ => { eprintln!("unknown command"); exit(2) }
    }
}
