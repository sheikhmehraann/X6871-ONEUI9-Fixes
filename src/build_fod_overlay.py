#!/usr/bin/env python3
import os
import subprocess
import sys
from pathlib import Path

ZIG = os.environ.get(
    "ZIG_EXE",
    r"C:\Users\Admin\.gemini\antigravity\brain\4ae3baaf-c4b7-4ac8-946b-2d8e42e281f2\scratch\zig_tool\zig-windows-x86_64-0.14.0\zig.exe",
)
HERE = Path(__file__).resolve().parent
SRC = HERE / "x6871_fod_overlay.cpp"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "libx6871_fod_overlay.so"

def main():
    tmp = HERE / "_build_fod_overlay"
    tmp.mkdir(exist_ok=True)
    stubs = tmp / "stubs.c"
    stubs.write_text(
        "void __android_log_print() {}\n"
        "void* dlopen(const char* f, int m) { return 0; }\n"
        "void* dlsym(void* h, const char* s) { return 0; }\n",
        encoding="utf-8",
    )
    stub_so = tmp / "libstub.so"
    subprocess.check_call([
        ZIG, "cc", "-target", "aarch64-linux-musl", "-shared", "-fPIC",
        "-nostdlib", "-Wl,-soname,liblog.so", str(stubs), "-o", str(stub_so),
    ])
    # Link against bionic libc.so + libdl.so + liblog.so using stub .so
    lib_c = tmp / "libc.so"
    lib_dl = tmp / "libdl.so"
    for name, dst in [("libc.so", lib_c), ("libdl.so", lib_dl)]:
        c_src = tmp / f"{name}.c"
        c_src.write_text(
            "void* calloc(unsigned long n, unsigned long s){return 0;}\n"
            "void* memset(void* s, int c, unsigned long n){return s;}\n"
            "int socket(int a, int b, int c){return -1;}\n"
            "int bind(int a, const void* b, unsigned int c){return -1;}\n"
            "int listen(int a, int b){return -1;}\n"
            "int accept(int a, void* b, unsigned int* c){return -1;}\n"
            "long read(int a, void* b, unsigned long c){return -1;}\n"
            "int close(int a){return 0;}\n"
            "unsigned int sleep(unsigned int s){return 0;}\n"
            "int pthread_create(unsigned long* t, const void* a, void*(*f)(void*), void* arg){return -1;}\n"
            "int pthread_detach(unsigned long t){return 0;}\n"
            "int unsetenv(const char* n){return 0;}\n"
            "void* dlopen(const char* f, int m){return 0;}\n"
            "void* dlsym(void* h, const char* s){return 0;}\n",
            encoding="utf-8",
        )
        subprocess.check_call([
            ZIG, "cc", "-target", "aarch64-linux-musl", "-shared", "-fPIC",
            "-nostdlib", f"-Wl,-soname,{name}", str(c_src), "-o", str(dst),
        ])
    obj = tmp / "x6871_fod_overlay.o"
    subprocess.check_call([
        ZIG, "c++", "-target", "aarch64-linux-musl", "-O2", "-c", "-fPIC",
        "-fno-exceptions", "-fno-rtti", "-fno-stack-protector", "-fno-builtin",
        str(SRC), "-o", str(obj),
    ])
    subprocess.check_call([
        ZIG, "cc", "-target", "aarch64-linux-musl", "-shared", "-nostdlib",
        "-Wl,-soname,libx6871_fod_overlay.so", "-Wl,--no-as-needed",
        str(obj), str(lib_c), str(lib_dl), str(stub_so),
        "-o", str(OUT),
    ])
    print(f"BUILT {OUT} ({OUT.stat().st_size} bytes)")

if __name__ == "__main__":
    main()
