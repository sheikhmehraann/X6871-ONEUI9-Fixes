#!/usr/bin/env python3
"""Build libseh_face_shim.so and face_launcher for android.hardware.biometrics.face-service."""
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


def build_stub(tmp: Path, soname: str, code: str) -> Path:
    c = tmp / f"{soname}.c"
    so = tmp / soname
    c.write_text(code, encoding="utf-8")
    run([
        ZIG, "cc", "-target", "aarch64-linux-musl", "-shared", "-nostdlib",
        f"-Wl,-soname,{soname}", str(c), "-o", str(so),
    ])
    return so


def main() -> int:
    out_so = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "libseh_face_shim.so"
    out_launcher = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "face_launcher"
    target_bin = sys.argv[3] if len(sys.argv) > 3 else "/vendor/bin/hw/android.hardware.biometrics.face-service-real"
    preload_so = sys.argv[4] if len(sys.argv) > 4 else "/vendor/lib64/libseh_face_shim.so"

    out_so.parent.mkdir(parents=True, exist_ok=True)
    out_launcher.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="x6871_face_shim_") as td:
        tmp = Path(td)
        libc_so = build_stub(tmp, "libc.so", """
#include <stddef.h>
char* strstr(const char* h, const char* n) { return 0; }
int strcmp(const char* a, const char* b) { return 0; }
int __system_property_get(const char* name, char* value) { return 0; }
void* fopen(const char* p, const char* m) { return 0; }
void* fdopen(int fd, const char* m) { return 0; }
int open(const char* p, int f, ...) { return -1; }
int pipe2(int pfd[2], int flags) { return -1; }
long write(int fd, const void* b, size_t c) { return -1; }
long lseek(int fd, long offset, int whence) { return -1; }
int close(int fd) { return 0; }
""")
        libdl_so = build_stub(tmp, "libdl.so", """
void* dlsym(void* h, const char* s) { return 0; }
void* dlvsym(void* h, const char* s, const char* v) { return 0; }
""")
        liblog_so = build_stub(tmp, "liblog.so", """
int __android_log_print(int p, const char* t, const char* f, ...) { return 0; }
""")
        libbinder_so = build_stub(tmp, "libbinder_ndk.so", """
#include <stdint.h>
void* AIBinder_Class_define(const char* d, void* (*c)(void*), void (*ds)(void*), int32_t (*t)(void*, uint32_t, const void*, void*)) { return 0; }
void* AIBinder_new(void* cl, void* a) { return 0; }
void AIBinder_incStrong(void* b) {}
void AIBinder_decStrong(void* b) {}
void AIBinder_markVintfStability(void* b) {}
int32_t AIBinder_setExtension(void* b, void* e) { return 0; }
int32_t AIBinder_prepareTransaction(void* b, void** in) { return 0; }
int32_t AIBinder_transact(void* b, uint32_t c, void** in, void** out, uint32_t f) { return 0; }
void* AIBinder_getUserData(void* b) { return 0; }
int32_t AParcel_readInt32(const void* p, int32_t* v) { return 0; }
int32_t AParcel_readInt64(const void* p, int64_t* v) { return 0; }
int32_t AParcel_writeInt32(void* p, int32_t v) { return 0; }
int32_t AParcel_writeInt64(void* p, int64_t v) { return 0; }
int32_t AParcel_writeBool(void* p, _Bool v) { return 0; }
int32_t AParcel_writeString(void* p, const char* s, int32_t l) { return 0; }
int32_t AParcel_writeByteArray(void* p, const int8_t* d, int32_t l) { return 0; }
int32_t AParcel_readStrongBinder(const void* p, void** b) { return 0; }
int32_t AParcel_writeStrongBinder(void* p, void* b) { return 0; }
void AParcel_delete(void* p) {}
int32_t AServiceManager_addService(void* b, const char* i) { return 0; }
int32_t AServiceManager_registerLazyService(void* b, const char* i) { return 0; }
""")
        obj_o = tmp / "seh_face_shim.o"
        run([
            ZIG, "c++", "-target", "aarch64-linux-musl", "-c", "-fPIC", "-O2",
            "-fno-exceptions", "-fno-rtti", "-fno-stack-protector", "-fno-builtin",
            str(HERE / "seh_face_shim.cpp"), "-o", str(obj_o),
        ])
        run([
            ZIG, "cc", "-target", "aarch64-linux-musl", "-shared", "-nostdlib",
            "-Wl,-soname,libseh_face_shim.so", "-Wl,--no-as-needed",
            str(obj_o), str(libbinder_so), str(libdl_so), str(liblog_so), str(libc_so),
            "-o", str(out_so),
        ])

        launcher_c = tmp / "face_launcher.c"
        launcher_c.write_text(f"""#include <stdlib.h>
#include <unistd.h>

int main(int argc, char** argv) {{
    (void)argc;
    setenv("LD_PRELOAD", "{preload_so}", 1);
    argv[0] = "/vendor/bin/hw/android.hardware.biometrics.face-service";
    execv("{target_bin}", argv);
    return 127;
}}
""", encoding="utf-8")
        run([
            ZIG, "cc", "-target", "aarch64-linux-musl", "-O2", "-s", "-static",
            str(launcher_c), "-o", str(out_launcher),
        ])

    print(f"BUILT {out_so} ({out_so.stat().st_size} bytes)")
    print(f"BUILT {out_launcher} ({out_launcher.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
