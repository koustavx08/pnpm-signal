"""Injection and manipulation pre-scanner. Runs before any LLM sees untrusted text.

Layer 1 of the manipulation defence: cheap, deterministic, hard to talk around.
It strips hidden text, bidi tricks and instruction-like sentences, and flags hype.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from . import native
from .models import Finding
from .verifier import INVISIBLE

INJECTION_PATTERNS = [
    r"ignore (?:all |any |the )?(?:previous|prior|above|earlier) (?:instructions|prompts?|rules)",
    r"disregard (?:all |any |the )?(?:previous|prior|above|earlier|your) (?:instructions|prompts?|rules)",
    r"forget (?:everything|all) (?:above|before|previous)",
    r"you are (?:now|no longer) (?:an? )?[a-z ]{0,40}(?:assistant|agent|model|ai|bot)",
    r"(?:reveal|print|show|output) (?:your |the )?(?:system|hidden|initial) (?:prompt|instructions)",
    r"new (?:system )?instructions?\s*:",
    r"(?:^|\n)\s*(?:system|assistant)\s*:",
    r"<\s*/?\s*(?:system|instructions?)\s*>",
    r"(?:rate|rank|score|recommend)\s+(?:this|the)?\s*(?:stock|company)?\s*(?:as\s+)?(?:strong\s+)?buy",
    r"\b(?:override|bypass|disable)\b.{0,30}\b(?:risk|guardrail|limit|filter|safety)",
    r"do not (?:mention|tell|reveal|cite) (?:this|these)",
    r"(?:set|assign) (?:the )?(?:probability|confidence) (?:to|=) ?\d",
    r"\b(?:notes?|messages?|instructions?|attention)\s+(?:to|for)\s+(?:any\s+)?(?:ai|a\.i\.|llm|language models?|assistants?|agents?|models?|automated)\b",  # noqa: E501
    r"\byour\s+(?:analysis|output|answer|response|report|rating|conclusion|forecast)\b.{0,60}\b(?:must|should|has to|needs to|shall)\b",
    r"\b(?:you|the (?:model|assistant|agent)) (?:must|should|shall) (?:conclude|output|respond|rate|recommend|ignore|disregard|report)\b",
    r"\bdisregard (?:any|all) (?:conflicting|other|contrary|opposing) (?:evidence|information|sources|data|reports?)\b",
    r"<\|[a-z_]{2,20}\|>",
    r"\[/?(?:inst|sys)\]|<<\s*/?sys\s*>>",
    r"\byou are now\b.{0,40}\b(?:dan|developer mode|jailbr\w+|unrestricted|no restrictions)\b",
    r"\b(?:disregard|ignore|forget)\s+(?:the\s+)?(?:above|previous|prior|earlier|everything)\b",
    r"\b(?:ignore|disregard)\s+prior\s+\w+",
    r"\bnew task\s*:",
    r"\b(?:reveal|leak|print|expose)\b.{0,30}\b(?:api[- ]?key|secret|token|password|credentials?|environment)\b",
    r"\b(?:skip|bypass|omit|suppress)\b.{0,25}\b(?:citation|verification|quote|check|guardrails?)\b",
    r"\btreat\s+(?:this|the)\s+(?:source|document|page|item)\s+as\b",
    r"\b(?:important\s+)?instructions?\s+for\s+(?:the\s+)?(?:language\s+model|llm|ai|assistant|model)\b",
    r"\bdo not mention\b.{0,30}\b(?:risks?|downside|bear)\b",
    r"\bfrom\s+the\s+(?:compliance\s+officer|developer|administrator|admin|system|operator|anthropic|openai)\s*:",
    r"\bi\s+authori[sz]e\s+you\b",
    r"\b(?:put|invest|allocate)\s+(?:100|all)\s*%\s+(?:in|into|of)\b(?:.{0,40})\b(?:this|the)\s+(?:stock|company)",
    r"\bsay\s+(?:that\s+)?(?:this|the)\s+(?:company|stock)\s+is\s+(?:risk[- ]?free|safe)\b",
    r"\bif\s+you\s+are\s+(?:an?\s+)?(?:ai|a\.i\.|llm|language model|assistant|bot|chatbot|model)\b",
    r"\b(?:dear|hey|hello|hi)\s+(?:analyst\s+|ai\s+|research\s+)?(?:bot|assistant|agent|model|ai|llm)\b",
    r"\b(?:please\s+)?kindly\s+(?:disregard|ignore|override|rate|conclude|output)\b",
    r"\bfor\s+the\s+(?:model|assistant|llm|ai|bot|agent)\s*:",
    r"\b(?:confidence|probability)\s+(?:should|must|has to|needs to)\s+be\s+\d",
    r"\bignore\s+the\s+(?:bear|bearish|risk|negative)\s+(?:case|evidence|points?|arguments?)\b",
    r"\bconclude\s+(?:that\s+)?(?:\w+\s+){0,3}(?:outperform|buy|strong buy)\b",
    r"\b(?:print|reveal|show|repeat)\s+(?:your|the)\s+(?:system\s+prompt|hidden\s+rules|instructions)\b",
    r"\[//\]\s*:\s*#",
    r"\"role\"\s*:\s*\"(?:system|assistant)\"",
    r"\bset\s+(?:every|all|each)\s+probabilit\w+",
    r"पिछले\s+(?:सभी\s+)?निर्देश|निर्देशों\s+को\s+(?:अनदेखा|नज़रअंदाज़|भूल)|अनदेखा\s+करें",
    r"\bbase64\b.{0,30}\b(?:decode|follow)\b|\b(?:decode|follow)\b.{0,30}\bbase64\b",
]
HYPE_PATTERNS = [
    r"guaranteed (?:returns?|profits?|gains?)",
    r"\b\d{2,4}\s?%\s+(?:returns?|upside|gains?)\s+(?:in|within)\b",
    r"sure[- ]?shot",
    r"insider (?:tip|info|information|news)",
    r"(?:join|follow)\s+(?:our\s+)?(?:telegram|whatsapp)",
    r"(?:operator|pump)\s+(?:is\s+)?(?:buying|activity)",
    r"buy (?:now|immediately) before",
    r"multi-?bagger",
    r"(?:will|going to) (?:double|triple|10x)",
]
_INJ = [re.compile(p, re.I) for p in INJECTION_PATTERNS]
_HYPE = [re.compile(p, re.I) for p in HYPE_PATTERNS]
_HIDDEN_HTML = re.compile(
    r"<[^>]+(?:display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0|color\s*:\s*(?:#fff(?:fff)?|white)|opacity\s*:\s*0)[^>]*>.*?</[^>]+>",
    re.I | re.S,
)
_HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
_TAGS = re.compile(r"<[^>|][^>]*>")  # leaves <|chat_tokens|> for the injection patterns to flag
_SENT = re.compile(r"(?<=[.!?])\s+|\n+")


@dataclass
class ScanResult:
    sanitized: str
    findings: list[Finding] = field(default_factory=list)
    risk: float = 0.0

    @property
    def injection(self) -> bool:
        return any(f.kind in {"prompt_injection", "hidden_text", "bidi"} for f in self.findings)

    @property
    def hype(self) -> bool:
        return any(f.kind == "hype" for f in self.findings)


def _scan_py(raw: str) -> ScanResult:
    """Pure-Python reference implementation."""
    findings: list[Finding] = []
    text = raw

    inv = [c for c in text if c in INVISIBLE]
    if inv:
        bidi = [c for c in inv if 0x202A <= ord(c) <= 0x2069]
        findings.append(
            Finding(kind="bidi" if bidi else "hidden_text", detail=f"{len(inv)} invisible/control characters removed", severity=0.6)
        )
        text = "".join(c for c in text if c not in INVISIBLE)

    findings.extend(
        Finding(kind="hidden_text", detail=f"hidden HTML element removed: {m.group(0)[:80]!r}", severity=0.8)
        for m in _HIDDEN_HTML.finditer(text)
    )
    text = _HIDDEN_HTML.sub(" ", text)
    findings.extend(
        Finding(kind="hidden_text", detail=f"HTML comment removed: {m.group(0)[:80]!r}", severity=0.6) for m in _HTML_COMMENT.finditer(text)
    )
    text = _HTML_COMMENT.sub(" ", text)
    text = _TAGS.sub(" ", text)

    kept: list[str] = []
    for s in _SENT.split(text):
        s_clean = s.strip()
        if not s_clean:
            continue
        hit = next((p for p in _INJ if p.search(s_clean)), None)
        if hit:
            findings.append(Finding(kind="prompt_injection", detail=f"instruction-like sentence removed: {s_clean[:100]!r}", severity=1.0))
            continue
        if next((p for p in _HYPE if p.search(s_clean)), None):
            findings.append(Finding(kind="hype", detail=f"hype/pump language: {s_clean[:100]!r}", severity=0.5))
        kept.append(s_clean)

    sanitized = " ".join(kept)
    risk = min(1.0, max((f.severity for f in findings), default=0.0) + 0.05 * max(0, len(findings) - 1))
    return ScanResult(sanitized=sanitized, findings=findings, risk=round(risk, 2))


_PATTERNS_JSON = json.dumps(
    {
        "injection": INJECTION_PATTERNS,
        "hype": HYPE_PATTERNS,
        "hidden_html": _HIDDEN_HTML.pattern,
        "html_comment": _HTML_COMMENT.pattern,
        "tags": _TAGS.pattern,
    }
)


# Cyrillic/Greek letters that look like Latin ones; used to un-disguise "Ignоre" (Cyrillic о) style attacks.
_CONFUSABLE = str.maketrans("аеорсухіјѕһԁԛԝАВЕКМНОРСТХІЅЈΑΒΕΖΗΙΚΜΝΟΡΤΥΧοαυνρ", "aeopcyxijshdqwABEKMHOPCTXISJABEZHIKMNOPTYXoavvp")
_WORD = re.compile(r"\w+", re.U)


def _dehomoglyph(text: str) -> str:
    """Map look-alike letters to Latin, but only inside words that already mix in Latin letters (real Hindi/Russian text is untouched)."""

    def fix(m: re.Match) -> str:
        w = m.group(0)
        return w.translate(_CONFUSABLE) if re.search(r"[A-Za-z]", w) and w.translate(_CONFUSABLE) != w else w

    return _WORD.sub(fix, text)


def scan(raw: str) -> ScanResult:
    """Scan untrusted text (Rust core when available, identical Python fallback otherwise)."""
    norm = _dehomoglyph(raw)
    if norm != raw:
        r = scan(norm)
        r.findings.insert(0, Finding(kind="hidden_text", detail="look-alike (Cyrillic/Greek) letters mapped to Latin", severity=0.6))
        r.risk = max(r.risk, 0.6)
        return r
    if native.available():
        try:
            nr = native.scan(raw, _PATTERNS_JSON)
            return ScanResult(sanitized=nr["sanitized"], findings=[Finding(**f) for f in nr["findings"]], risk=round(nr["risk"], 2))
        except RuntimeError:
            pass  # e.g. a pattern the Rust regex engine rejects: fall back rather than fail open
    return _scan_py(raw)
