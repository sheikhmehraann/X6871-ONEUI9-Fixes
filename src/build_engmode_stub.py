#!/usr/bin/env python3
"""Build fast-fail lib.engmodejni.samsung.so stub."""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ZIG = os.environ.get(
    "ZIG_EXE",
    r"C:\Users\Admin\.gemini\antigravity\brain\4ae3baaf-c4b7-4ac8-946b-2d8e42e281f2\scratch\zig_tool\zig-windows-x86_64-0.14.0\zig.exe",
)


def main() -> int:
    out_so = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "lib.engmodejni.samsung.so"
    out_so.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(
        [
            ZIG, "cc", "-target", "aarch64-linux-musl", "-shared", "-nostdlib", "-O2",
            "-Wl,-soname,lib.engmodejni.samsung.so",
            str(HERE / "engmode_jni_stub.c"), "-o", str(out_so),
        ],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        print(r.stdout, r.stderr, file=sys.stderr)
        return r.returncode
    print(f"BUILT {out_so} ({out_so.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
