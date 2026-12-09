"""The standalone Rust verifier must agree with the Python ledger, and catch tampering."""

import json
import subprocess
from pathlib import Path

import pytest

from signal_core.ledger import Ledger
from signal_core.models import Tier

EXE = Path(__file__).resolve().parents[2] / "rust" / "signal_native" / "target" / "release" / "signal_verify.exe"
if not EXE.exists():
    EXE = EXE.with_suffix("")
pytestmark = pytest.mark.skipif(not EXE.exists(), reason="signal_verify not built")


def run(args):
    r = subprocess.run([str(EXE), *map(str, args)], capture_output=True, text=True)
    return r.returncode, r.stdout


def make(tmp_path, n=5):
    led = Ledger()
    for i in range(n):
        led.add(source=f"s{i}.com", tier=Tier.MAJOR_NEWS, text=f"Document number {i} about results.")
    export = {"docs": [d.model_dump(mode="json") for d in led.all()], "anchor": led.anchor()}
    return led, export


def test_chain_verifies_and_matches_anchor(tmp_path):
    _, ex = make(tmp_path)
    f = tmp_path / "l.json"
    f.write_text(json.dumps(ex))
    code, out = run(["chain", f])
    assert code == 0 and out.startswith("OK: 5 entries") and ex["anchor"]["merkle_root"] in out


def test_tampered_text_is_detected(tmp_path):
    _, ex = make(tmp_path)
    ex["docs"][2]["text"] = "Document number 2 about FRAUD."
    f = tmp_path / "l.json"
    f.write_text(json.dumps(ex))
    code, out = run(["chain", f])
    assert code == 1 and "TAMPERED" in out and "doc_0003" in out


def test_deleted_entry_is_detected(tmp_path):
    _, ex = make(tmp_path)
    del ex["docs"][1]
    f = tmp_path / "l.json"
    f.write_text(json.dumps(ex))
    assert run(["chain", f])[0] == 1


def test_merkle_proof_roundtrip_and_forgery(tmp_path):
    led, _ = make(tmp_path, 7)
    p = led.proof("doc_0004")
    f = tmp_path / "p.json"
    f.write_text(json.dumps(p))
    assert run(["proof", f])[0] == 0
    p["entry_hash"] = "ab" * 32
    f.write_text(json.dumps(p))
    assert run(["proof", f])[0] == 1
