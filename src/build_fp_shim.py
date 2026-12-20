#!/usr/bin/env python3
"""Build libseh_fp_shim.so and fp_launcher for android.hardware.biometrics.fingerprint-service."""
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
    out_so = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "libseh_fp_shim.so"
    out_launcher = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "fp_launcher"
    target_bin = sys.argv[3] if len(sys.argv) > 3 else "/vendor/bin/hw/android.hardware.biometrics.fingerprint-service-real"
    preload_so = sys.argv[4] if len(sys.argv) > 4 else "/vendor/lib64/libseh_fp_shim.so"

    out_so.parent.mkdir(parents=True, exist_ok=True)
    out_launcher.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="x6871_fp_shim_") as td:
        tmp = Path(td)
        libc_so = build_stub(tmp, "libc.so", """
char* strstr(const char* h, const char* n) { return 0; }
int socket(int d, int t, int p) { return -1; }
int connect(int s, const void* a, unsigned int l) { return -1; }
int ioctl(int fd, unsigned long req, ...) { return -1; }
int mprotect(void* addr, unsigned long len, int prot) { return 0; }
""")
        libdl_so = build_stub(tmp, "libdl.so", """
void* dlsym(void* h, const char* s) { return 0; }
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
int32_t AParcel_readInt32(const void* p, int32_t* v) { return 0; }
int32_t AParcel_writeInt32(void* p, int32_t v) { return 0; }
int32_t AParcel_writeString(void* p, const char* s, int32_t l) { return 0; }
int32_t AParcel_writeByteArray(void* p, const int8_t* d, int32_t l) { return 0; }
int32_t AServiceManager_addService(void* b, const char* i) { return 0; }
int32_t AServiceManager_registerLazyService(void* b, const char* i) { return 0; }
void* AStatus_newOk(void) { return 0; }
void AStatus_delete(void* s) {}
""")
        obj_o = tmp / "seh_fp_shim.o"
        run([
            ZIG, "c++", "-target", "aarch64-linux-musl", "-c", "-fPIC", "-O2",
            "-fno-exceptions", "-fno-rtti", "-fno-stack-protector", "-fno-builtin",
            str(HERE / "seh_fp_shim.cpp"), "-o", str(obj_o),
        ])
        run([
            ZIG, "cc", "-target", "aarch64-linux-musl", "-shared", "-nostdlib",
            "-Wl,-soname,libseh_fp_shim.so", "-Wl,--no-as-needed",
            str(obj_o), str(libbinder_so), str(libdl_so), str(liblog_so), str(libc_so),
            "-o", str(out_so),
        ])

        launcher_c = tmp / "fp_launcher.c"
        launcher_c.write_text(f"""#include <stdlib.h>
#include <unistd.h>

int main(int argc, char** argv) {{
    (void)argc;
    setenv("LD_PRELOAD", "{preload_so}", 1);
    argv[0] = "/vendor/bin/hw/android.hardware.biometrics.fingerprint-service";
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
