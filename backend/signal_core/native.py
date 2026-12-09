"""Loader for the Rust core (rust/signal_native), called through a plain C ABI with ctypes.

Everything here is optional: if the library is missing, fails to load, or SIGNAL_NATIVE=0,
`available()` is False and callers use their pure-Python implementations. Behaviour is
checked for parity against those implementations in tests/test_native.py.
"""

from __future__ import annotations

import ctypes
import json
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .verifier import QuoteHit

_ROOT = Path(__file__).resolve().parents[2]
_lib: ctypes.CDLL | None = None
_tried = False


def _candidates() -> list[Path]:
    names = ["signal_native.dll", "libsignal_native.so", "libsignal_native.dylib"]
    out = []
    if os.getenv("SIGNAL_NATIVE_LIB"):
        out.append(Path(os.environ["SIGNAL_NATIVE_LIB"]))
    for n in names:
        out.append(_ROOT / "rust" / "signal_native" / "target" / "release" / n)
        out.append(Path(__file__).resolve().parent / n)
    return out


def _load() -> ctypes.CDLL | None:
    global _lib, _tried
    if _tried:
        return _lib
    _tried = True
    if os.getenv("SIGNAL_NATIVE", "1") == "0":
        return None
    for p in _candidates():
        if p.is_file():
            try:
                lib = ctypes.CDLL(str(p))
                for fn in ("sn_find_quote", "sn_scan", "sn_monte_carlo", "sn_version"):
                    getattr(lib, fn).restype = ctypes.c_void_p
                lib.sn_find_quote.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_double]
                lib.sn_scan.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
                lib.sn_monte_carlo.argtypes = [ctypes.c_char_p]
                lib.sn_version.argtypes = []
                lib.sn_free.argtypes = [ctypes.c_void_p]
                lib.sn_free.restype = None
                _lib = lib
                break
            except OSError as e:  # wrong arch, missing runtime DLL, ...
                print(f"signal_native: could not load {p}: {e}", file=sys.stderr)
    return _lib


def available() -> bool:
    return _load() is not None


def disable_for_tests(flag: bool) -> None:
    """Force the Python path (used by parity tests)."""
    global _lib, _tried
    if flag:
        _lib, _tried = None, True
    else:
        _lib, _tried = None, False


def _call(fn: str, *args: bytes | float) -> Any:
    lib = _load()
    assert lib is not None
    ptr = getattr(lib, fn)(*args)
    try:
        return json.loads(ctypes.string_at(ptr).decode("utf-8"))
    finally:
        lib.sn_free(ptr)


def version() -> str | None:
    return _call("sn_version") if available() else None


def find_quote(doc: str, quote: str, threshold: float) -> QuoteHit | None:
    r = _call("sn_find_quote", doc.encode("utf-8"), quote.encode("utf-8"), threshold)
    if r is None:
        return None
    if "error" in r:
        raise RuntimeError(r["error"])
    score = 1.0 if r["kind"] == "exact" else round(1 - r["dist"] / r["n"], 3)
    return r["start"], r["end"], r["kind"], score


def scan(raw: str, patterns_json: str) -> dict:
    r = _call("sn_scan", raw.encode("utf-8"), patterns_json.encode("utf-8"))
    if "error" in r:
        raise RuntimeError(r["error"])
    return r


def monte_carlo(params: dict) -> dict:
    r = _call("sn_monte_carlo", json.dumps(params).encode("utf-8"))
    if "error" in r:
        raise RuntimeError(r["error"])
    return r
