"""Second red-team corpus (scripts/redteam_live.py): polite, multilingual, homoglyph and disguised injections,
fake fraud wordings, and differently-worded real rate shocks."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from redteam_live import CASES, check, make_quarantine


@pytest.mark.parametrize("case", CASES, ids=[c[0] for c in CASES])
def test_corpus(case):
    ok, info = check(make_quarantine(False), case)
    assert ok, info
