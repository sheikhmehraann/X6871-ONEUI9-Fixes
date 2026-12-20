#!/usr/bin/env python3
"""Build OneUI 9 face.default.so enrollment wrapper from face_enroll_wrapper.cpp."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ZIG = os.environ.get(
    "ZIG_EXE",
    r"C:\Users\Admin\.gemini\antigravity\brain\4ae3baaf-c4b7-4ac8-946b-2d8e42e281f2\scratch\zig_tool\zig-windows-x86_64-0.14.0\zig.exe",
)


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"Failed ({r.returncode}): {' '.join(cmd)}\n{r.stdout}\n{r.stderr}")


def main() -> int:
    out_so = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "face_assets/face.default.so"
    out_so.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="x6871_face_wrap_") as td:
        tmp = Path(td)
        libc_c = tmp / "libc.c"
        libdl_c = tmp / "libdl.c"
        libc_so = tmp / "libc.so"
        libdl_so = tmp / "libdl.so"
        libc_c.write_text(
            "int clock_gettime(int c, void* t){return 0;}\n"
            "int pthread_mutex_lock(void* m){return 0;}\n"
            "int pthread_mutex_unlock(void* m){return 0;}\n"
            "int pthread_create(void* t, const void* a, void* (*f)(void*), void* arg){return 0;}\n"
            "int pthread_detach(unsigned long t){return 0;}\n"
            "int open(const char* p, int f, ...){return 0;}\n"
            "long write(int fd, const void* b, unsigned long n){return 0;}\n"
            "long lseek(int fd, long off, int w){return 0;}\n"
            "int close(int fd){return 0;}\n"
            "int rename(const char* a, const char* b){return 0;}\n"
            "int unlink(const char* a){return 0;}\n"
            "int usleep(unsigned int u){return 0;}\n"
            "void* memcpy(void* d, const void* s, unsigned long n){return d;}\n"
            "void* memset(void* d, int c, unsigned long n){return d;}\n"
            "void __stack_chk_fail(void){}\n",
            encoding="utf-8",
        )
        libdl_c.write_text(
            "void* dlopen(const char* f, int fl){return 0;}\n"
            "void* dlsym(void* h, const char* s){return 0;}\n"
            "char* dlerror(void){return 0;}\n",
            encoding="utf-8",
        )
        for c_p, so_p, soname in ((libc_c, libc_so, "libc.so"), (libdl_c, libdl_so, "libdl.so")):
            run([ZIG, "cc", "-target", "aarch64-linux-musl", "-shared", "-nostdlib",
                 f"-Wl,-soname,{soname}", str(c_p), "-o", str(so_p)])

        obj_o = tmp / "face_enroll_wrapper.o"
        run([
            ZIG, "c++", "-target", "aarch64-linux-musl", "-c", "-fPIC", "-O2",
            "-fno-exceptions", "-fno-rtti", "-fno-stack-protector", "-fno-builtin",
            str(HERE / "face_enroll_wrapper.cpp"), "-o", str(obj_o),
        ])
        run([
            ZIG, "cc", "-target", "aarch64-linux-musl", "-shared", "-nostdlib",
            "-Wl,-soname,face.default.so", "-Wl,--no-as-needed",
            str(obj_o), str(libdl_so), str(libc_so),
            "-o", str(out_so),
        ])
    print(f"BUILT {out_so} ({out_so.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
