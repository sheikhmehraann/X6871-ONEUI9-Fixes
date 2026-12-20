#!/usr/bin/env python3
"""Build vendor.samsung.hardware.bluetooth-service (ISehBluetooth AIDL HAL) using Zig."""
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ZIG = r"C:\Users\Admin\.gemini\antigravity\brain\4ae3baaf-c4b7-4ac8-946b-2d8e42e281f2\scratch\zig_tool\zig-windows-x86_64-0.14.0\zig.exe"


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"Failed ({r.returncode}): {' '.join(cmd)}\n{r.stdout}\n{r.stderr}")


def build_stub(tmp: Path, soname: str, code: str) -> Path:
    c_path = tmp / f"{soname}.c"
    so_path = tmp / soname
    c_path.write_text(code, encoding="utf-8")
    run([ZIG, "cc", "-target", "aarch64-linux-musl", "-shared", "-fPIC",
         f"-Wl,-soname,{soname}", "-nostdlib", str(c_path), "-o", str(so_path)])
    return so_path


def main():
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "vendor.samsung.hardware.bluetooth-service"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="x6871_sehbt_") as td:
        td = Path(td)
        libc_so = build_stub(td, "libc.so", """
void __libc_init(void* raw_args, void (*onexit)(void), int (*slingshot)(int, char**, char**), void* structors) {}
void _exit(int status) { for (;;) {} }
""")
        liblog_so = build_stub(td, "liblog.so", """
int __android_log_print(int p, const char* t, const char* f, ...) { return 0; }
""")
        libbinder_so = build_stub(td, "libbinder_ndk.so", """
void* AIBinder_Class_define(const char* d, void*(*c)(void*), void(*d2)(void*), int(*t)(void*,unsigned,const void*,void*)){return 0;}
void* AIBinder_new(void* c, void* a){return 0;}
void AIBinder_markVintfStability(void* b){}
int AServiceManager_addService(void* b, const char* i){return 0;}
void ABinderProcess_setThreadPoolMaxThreadCount(unsigned n){}
void ABinderProcess_startThreadPool(void){}
void ABinderProcess_joinThreadPool(void){}
int AParcel_writeInt32(void* p, int v){return 0;}
int AParcel_writeBool(void* p, int v){return 0;}
int AParcel_writeString(void* p, const char* s, int l){return 0;}
""")
        crt_s = td / "crt_bionic.S"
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
        crt_o = td / "crt_bionic.o"
        main_o = td / "seh_bluetooth_hal.o"
        tmp_out = td / "vendor.samsung.hardware.bluetooth-service"
        run([ZIG, "cc", "-target", "aarch64-linux-musl", "-fPIE", "-c", str(crt_s), "-o", str(crt_o)])
        run([ZIG, "c++", "-target", "aarch64-linux-musl", "-std=c++20", "-O2",
             "-Wall", "-Wextra", "-fno-exceptions", "-fno-rtti", "-fPIE",
             "-c", str(HERE / "seh_bluetooth_hal.cpp"), "-o", str(main_o)])
        run([ZIG, "ld.lld", "-m", "aarch64linux", "-pie",
             "--dynamic-linker=/system/bin/linker64", "--hash-style=gnu",
             "-z", "max-page-size=4096", "-z", "now", "-z", "relro", "-s",
             str(crt_o), str(main_o),
             str(libbinder_so), str(liblog_so), str(libc_so),
             "-o", str(tmp_out)])
        out_path.write_bytes(tmp_out.read_bytes())
    data = out_path.read_bytes()
    print(f"BUILT {out_path} ({len(data)} bytes, sha256={hashlib.sha256(data).hexdigest()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
