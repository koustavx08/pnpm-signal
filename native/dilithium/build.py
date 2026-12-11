"""Compile the vendored pq-crystals Dilithium3 code.

python native/dilithium/build.py            server library (Zig if installed, else the system C compiler)
python native/dilithium/build.py --wasm     browser module (needs Zig: pip install ziglang)
"""

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
REF = ROOT / "third_party" / "dilithium" / "ref"
CORE = ["sign.c", "packing.c", "polyvec.c", "poly.c", "ntt.c", "reduce.c", "rounding.c", "fips202.c", "symmetric-shake.c"]
FLAGS = ["-O3", "-DDILITHIUM_MODE=3", f"-I{REF}"]


def zig() -> list[str] | None:
    return [sys.executable, "-m", "ziglang", "cc"] if importlib.util.find_spec("ziglang") else None


def native() -> Path:
    name = {"win32": "dilithium3.dll", "darwin": "libdilithium3.dylib"}.get(sys.platform, "libdilithium3.so")
    out = HERE / "build" / name
    out.parent.mkdir(exist_ok=True)
    compiler = zig() or [os.environ.get("CC") or shutil.which("cc") or "gcc"]
    extra = ["-ladvapi32", "-Wl,--export-all-symbols"] if sys.platform == "win32" else ["-fPIC"]
    sources = [str(REF / f) for f in [*CORE, "randombytes.c"]]
    subprocess.run([*compiler, *FLAGS, "-shared", *sources, "-o", str(out), *extra], check=True)
    return out


def wasm() -> Path:
    compiler = zig()
    if not compiler:
        sys.exit("the wasm build needs Zig: pip install ziglang")
    out = ROOT / "frontend" / "public" / "dilithium.wasm"
    out.parent.mkdir(exist_ok=True)
    sources = [str(REF / f) for f in CORE] + [str(HERE / "wasm_glue.c")]
    flags = ["--target=wasm32-freestanding", "-nostdlib", "-fno-builtin", "-Wl,--no-entry", "-Wl,-z,stack-size=262144", "-s"]
    subprocess.run([*compiler, *FLAGS, *flags, *sources, "-o", str(out)], check=True)
    return out


if __name__ == "__main__":
    print("built", wasm() if "--wasm" in sys.argv else native())
