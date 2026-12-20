#!/usr/bin/env python3
"""Build health_launcher binary (sets LD_PRELOAD=libseh_health_shim.so and execs health-service)."""
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ZIG = r"C:\Users\Admin\.gemini\antigravity\brain\4ae3baaf-c4b7-4ac8-946b-2d8e42e281f2\scratch\zig_tool\zig-windows-x86_64-0.14.0\zig.exe"


def main() -> int:
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "health_launcher"
    target_bin = sys.argv[2] if len(sys.argv) > 2 else "/vendor/bin/hw/vendor.samsung.hardware.health-service"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    code = f"""#include <stdlib.h>
#include <unistd.h>

int main(int argc, char** argv) {{
    (void)argc;
    setenv("LD_PRELOAD", "/vendor/lib64/libseh_health_shim.so", 1);
    argv[0] = "{target_bin}";
    execv("{target_bin}", argv);
    return 127;
}}
"""
    with tempfile.TemporaryDirectory(prefix="x6871_health_launcher_") as td:
        c_path = Path(td) / "health_launcher.c"
        c_path.write_text(code, encoding="utf-8")
        r = subprocess.run(
            [ZIG, "cc", "-target", "aarch64-linux-musl", "-O2", "-s", "-static", str(c_path), "-o", str(out_path)],
            capture_output=True, text=True,
        )
        if r.returncode != 0:
            print(r.stdout, r.stderr, file=sys.stderr)
            return r.returncode
    print(f"Built {out_path} ({out_path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
