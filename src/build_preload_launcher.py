#!/usr/bin/env python3
"""
Builds a minimal static freestanding aarch64 launcher binary that sets
LD_PRELOAD=<preload_so> and invokes __NR_execve (221) on <real_bin> with
the original argv and envp.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ZIG = os.environ.get(
    "ZIG_EXE",
    r"C:\Users\Admin\.gemini\antigravity\brain\4ae3baaf-c4b7-4ac8-946b-2d8e42e281f2\scratch\zig_tool\zig-windows-x86_64-0.14.0\zig.exe",
)

LAUNCHER_C = r"""
#include <stddef.h>
#include <stdint.h>

#define MAX_ENV 256

static int starts_with_ld_preload(const char* s) {
    const char* p = "LD_PRELOAD=";
    for (int i = 0; i < 11; i++) {
        if (s[i] != p[i]) return 0;
    }
    return 1;
}

static long sys_execve(const char* path, char* const argv[], char* const envp[]) {
    register const char* x0 __asm__("x0") = path;
    register char* const* x1 __asm__("x1") = argv;
    register char* const* x2 __asm__("x2") = envp;
    register long x8 __asm__("x8") = 221;
    __asm__ volatile("svc #0" : "+r"(x0) : "r"(x1), "r"(x2), "r"(x8) : "memory");
    return (long)x0;
}

static void sys_exit(int code) {
    register long x0 __asm__("x0") = code;
    register long x8 __asm__("x8") = 93;
    __asm__ volatile("svc #0" : : "r"(x0), "r"(x8));
    for (;;) {}
}

void launcher_entry(long* sp) {
    long argc = sp[0];
    char** argv = (char**)&sp[1];
    char** envp = (char**)&sp[1 + argc + 1];

    char* new_env[MAX_ENV];
    int n = 0;
    new_env[n++] = (char*)"LD_PRELOAD=" PRELOAD_SO;
    if (envp) {
        for (int i = 0; envp[i] != 0 && n < MAX_ENV - 1; i++) {
            if (starts_with_ld_preload(envp[i])) continue;
            new_env[n++] = envp[i];
        }
    }
    new_env[n] = 0;
    sys_execve(REAL_BIN, argv, new_env);
    sys_exit(127);
}

__attribute__((naked))
void _start(void) {
    __asm__ volatile(
        "mov x0, sp\n"
        "bl launcher_entry\n"
    );
}
"""


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"Failed ({r.returncode}): {' '.join(cmd)}\n{r.stdout}\n{r.stderr}")


def main() -> int:
    if len(sys.argv) != 4:
        print(f"Usage: {sys.argv[0]} <real_bin_path> <preload_so_path> <out_bin>", file=sys.stderr)
        return 2
    real_bin = sys.argv[1]
    preload_so = sys.argv[2]
    out_bin = Path(sys.argv[3])
    out_bin.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="x6871_launcher_") as td:
        tmp = Path(td)
        src_c = tmp / "launcher.c"
        src_c.write_text(LAUNCHER_C, encoding="utf-8")
        run([
            ZIG, "cc", "-target", "aarch64-linux-musl", "-static", "-O2",
            "-nostdlib", "-fno-stack-protector",
            f'-DREAL_BIN="{real_bin}"',
            f'-DPRELOAD_SO="{preload_so}"',
            str(src_c), "-o", str(out_bin),
        ])
    print("BUILT", out_bin, out_bin.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
