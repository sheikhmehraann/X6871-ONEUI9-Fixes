#!/usr/bin/env python3
"""
Builds freestanding Bionic aarch64 PIE:
  vendor.samsung.hardware.radio.sim-service
implementing vendor.samsung.hardware.radio.sim.ISehRadioSim/slot1 & slot2.
"""
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ZIG = os.environ.get(
    "ZIG_EXE",
    r"C:\Users\Admin\.gemini\antigravity\brain\4ae3baaf-c4b7-4ac8-946b-2d8e42e281f2\scratch\zig_tool\zig-windows-x86_64-0.14.0\zig.exe",
)
HERE = Path(__file__).resolve().parent


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"Failed ({r.returncode}): {' '.join(cmd)}\n{r.stdout}\n{r.stderr}")


def build_stub(tmp: Path, soname: str, code: str) -> Path:
    c = tmp / f"{soname}.c"
    so = tmp / soname
    c.write_text(code, encoding="utf-8")
    run([ZIG, "cc", "-target", "aarch64-linux-musl", "-shared", "-nostdlib",
         f"-Wl,-soname,{soname}", str(c), "-o", str(so)])
    return so


def main() -> int:
    out_bin = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "vendor.samsung.hardware.radio.sim-service"
    out_bin.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="x6871_sehradio_sim_") as td:
        tmp = Path(td)
        libc_so = build_stub(tmp, "libc.so", """
#include <stddef.h>
void __libc_init(void* raw_args, void (*onexit)(void), int (*slingshot)(int, char**, char**), void* structors) {}
void _exit(int c) { for (;;) {} }
size_t strlen(const char* s) { return 0; }
int __system_property_get(const char* n, char* v) { return 0; }
int __system_property_set(const char* n, const char* v) { return 0; }
int pthread_mutex_lock(void* m) { return 0; }
int pthread_mutex_unlock(void* m) { return 0; }
int pthread_create(void* t, const void* a, void* (*fn)(void*), void* arg) { return 0; }
int pthread_detach(unsigned long t) { return 0; }
unsigned int sleep(unsigned int s) { return 0; }
int usleep(unsigned int u) { return 0; }
""")
        libbinder_so = build_stub(tmp, "libbinder_ndk.so", """
void* AIBinder_Class_define(const char* d, void* c, void* ds, void* t) { return 0; }
void AIBinder_markVintfStability(void* b) {}
int AIBinder_associateClass(void* b, const void* c) { return 1; }
void* AIBinder_new(const void* c, void* a) { return 0; }
void AIBinder_incStrong(void* b) {}
void AIBinder_decStrong(void* b) {}
int AIBinder_prepareTransaction(void* b, void** in) { return -1; }
int AIBinder_transact(void* b, unsigned int c, void** in, void** out, unsigned int f) { return -1; }
int AServiceManager_addService(void* b, const char* i) { return 0; }
void ABinderProcess_setThreadPoolMaxThreadCount(unsigned int n) {}
void ABinderProcess_startThreadPool(void) {}
void ABinderProcess_joinThreadPool(void) {}
int AParcel_readInt32(const void* p, int* v) { return 0; }
int AParcel_readStrongBinder(const void* p, void** b) { return 0; }
int AParcel_writeInt32(void* p, int v) { return 0; }
int AParcel_writeString(void* p, const char* s, int l) { return 0; }
int AParcel_getDataPosition(const void* p) { return 0; }
int AParcel_setDataPosition(void* p, int pos) { return 0; }
""")
        liblog_so = build_stub(tmp, "liblog.so", """
int __android_log_print(int p, const char* t, const char* f, ...) { return 0; }
""")
        crt_s = tmp / "crt_bionic.S"
        crt_s.write_text("""
.text
.global _start
_start:
    mov x0, sp
    sub sp, sp, #48
    mov x4, #-1
    str x4, [sp, #0]
    str xzr, [sp, #8]
    mov x5, sp
    str x5, [sp, #16]
    str x5, [sp, #24]
    str x5, [sp, #32]
    mov x1, #0
    adrp x2, main
    add x2, x2, :lo12:main
    add x3, sp, #16
    bl __libc_init
    bl _exit
""", encoding="utf-8")
        crt_o = tmp / "crt_bionic.o"
        main_o = tmp / "seh_radio_sim_hal.o"
        tmp_out = tmp / "vendor.samsung.hardware.radio.sim-service"

        run([ZIG, "cc", "-target", "aarch64-linux-musl", "-fPIE", "-c", str(crt_s), "-o", str(crt_o)])
        run([ZIG, "c++", "-target", "aarch64-linux-musl", "-std=c++20", "-O2",
             "-Wall", "-Wextra", "-fno-exceptions", "-fno-rtti", "-fPIE",
             "-c", str(HERE / "seh_radio_sim_hal.cpp"), "-o", str(main_o)])
        run([ZIG, "ld.lld", "-m", "aarch64linux", "-pie",
             "--dynamic-linker=/system/bin/linker64", "--hash-style=gnu",
             "-z", "max-page-size=4096", "-z", "now", "-z", "relro", "-s",
             str(crt_o), str(main_o),
             str(libbinder_so), str(liblog_so), str(libc_so),
             "-o", str(tmp_out)])
        out_bin.write_bytes(tmp_out.read_bytes())
        sha = hashlib.sha256(out_bin.read_bytes()).hexdigest()
        print(f"BUILT {out_bin} ({out_bin.stat().st_size} bytes, sha256={sha})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
