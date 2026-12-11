"""Post-quantum signatures: Dilithium3 (ML-DSA-65, FIPS 204) from the pq-crystals reference code.

The code in third_party/dilithium is compiled by native/dilithium/build.py and called through ctypes.
There is deliberately no fallback: without the compiled library nothing is signed or accepted.
"""

from __future__ import annotations

import ctypes
import os
import sys
from functools import lru_cache
from pathlib import Path

ALGORITHM = "ML-DSA-65"
PUBLIC_KEY_BYTES = 1952
SECRET_KEY_BYTES = 4032
SIGNATURE_BYTES = 3309
_PREFIX = "pqcrystals_dilithium3_ref_"
_BUILD = Path(__file__).resolve().parents[2] / "native" / "dilithium" / "build"


class SigningUnavailable(RuntimeError):
    """The Dilithium library has not been built."""


def _library_path() -> Path:
    name = {"win32": "dilithium3.dll", "darwin": "libdilithium3.dylib"}.get(sys.platform, "libdilithium3.so")
    return Path(os.getenv("SIGNAL_DILITHIUM_LIB") or _BUILD / name)


@lru_cache(maxsize=1)
def _library() -> ctypes.CDLL:
    path = _library_path()
    if not path.exists():
        raise SigningUnavailable("signing library not built; run: python native/dilithium/build.py")
    return ctypes.CDLL(str(path))


def available() -> bool:
    try:
        _library()
    except (SigningUnavailable, OSError):
        return False
    return True


def keypair() -> tuple[bytes, bytes]:
    pk = ctypes.create_string_buffer(PUBLIC_KEY_BYTES)
    sk = ctypes.create_string_buffer(SECRET_KEY_BYTES)
    if getattr(_library(), _PREFIX + "keypair")(pk, sk) != 0:
        raise RuntimeError("key generation failed")
    return pk.raw, sk.raw


def sign(secret_key: bytes, message: bytes, context: bytes) -> bytes:
    if len(secret_key) != SECRET_KEY_BYTES:
        raise ValueError("wrong secret key length")
    sig = ctypes.create_string_buffer(SIGNATURE_BYTES)
    length = ctypes.c_size_t(0)
    fail = getattr(_library(), _PREFIX + "signature")(
        sig, ctypes.byref(length), message, ctypes.c_size_t(len(message)), context, ctypes.c_size_t(len(context)), secret_key
    )
    if fail:
        raise RuntimeError("signing failed")
    return sig.raw[: length.value]


def verify(public_key: bytes, message: bytes, signature: bytes, context: bytes) -> bool:
    if len(public_key) != PUBLIC_KEY_BYTES or len(signature) != SIGNATURE_BYTES:
        return False
    return (
        getattr(_library(), _PREFIX + "verify")(
            signature,
            ctypes.c_size_t(len(signature)),
            message,
            ctypes.c_size_t(len(message)),
            context,
            ctypes.c_size_t(len(context)),
            public_key,
        )
        == 0
    )
