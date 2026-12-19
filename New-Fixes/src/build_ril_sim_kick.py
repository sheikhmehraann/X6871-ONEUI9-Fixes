#!/usr/bin/env python3
"""
Builds freestanding Bionic aarch64 shared library:
  libril_sim_kick.so
Loaded via LD_PRELOAD into /vendor/bin/hw/mtkfusionrild. Spawns a detached
thread that waits for RfxRoot and com.android.phone to settle, then calls
radioSim::simStatusChangedInd(0, 1, 0, 0, 0, 0) in librilfusion.so so
UiccController re-polls IRadioSim/slot1::getIccCardStatus() after the
startup RADIO_NOT_AVAILABLE race.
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

KICK_C = r"""
#include <stddef.h>
#include <stdint.h>

extern void* dlsym(void* handle, const char* symbol);
extern int pthread_create(void* thread, const void* attr, void* (*start_routine)(void*), void* arg);
extern int pthread_detach(unsigned long thread);
extern unsigned int sleep(unsigned int seconds);
extern int __android_log_print(int prio, const char* tag, const char* fmt, ...);

#define RTLD_DEFAULT ((void*)0)
#define ANDROID_LOG_INFO 4

typedef int (*sim_ind_fn)(unsigned int slot, int ind_type, int token, int err, const void* data, size_t len);

static void* kick_thread(void* arg) {
    (void)arg;
    const int delays[] = {5, 5};
    for (int i = 0; i < 2; i++) {
        sleep((unsigned int)delays[i]);
        sim_ind_fn fn = (sim_ind_fn)dlsym(RTLD_DEFAULT, "_ZN8radioSim19simStatusChangedIndEjii9RIL_ErrnoPKvm");
        if (fn) {
            __android_log_print(ANDROID_LOG_INFO, "RIL_SIM_KICK", "firing simStatusChangedInd(slot=0) pass=%d", i);
            fn(0, 1, 0, 0, 0, 0);
        } else {
            __android_log_print(ANDROID_LOG_INFO, "RIL_SIM_KICK", "symbol not found pass=%d", i);
        }
    }
    return 0;
}

__attribute__((constructor))
static void on_load(void) {
    unsigned long tid = 0;
    if (pthread_create(&tid, 0, kick_thread, 0) == 0) {
        pthread_detach(tid);
    }
}
"""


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
    out_so = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("libril_sim_kick.so")
    out_so.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="x6871_ril_kick_") as td:
        tmp = Path(td)
        libc_so = build_stub(tmp, "libc.so", """
int pthread_create(void* t, const void* a, void* (*fn)(void*), void* arg) { return 0; }
int pthread_detach(unsigned long t) { return 0; }
unsigned int sleep(unsigned int s) { return 0; }
""")
        libdl_so = build_stub(tmp, "libdl.so", """
void* dlsym(void* h, const char* s) { return 0; }
""")
        liblog_so = build_stub(tmp, "liblog.so", """
int __android_log_print(int p, const char* t, const char* f, ...) { return 0; }
""")
        use_wrap = len(sys.argv) > 2 and sys.argv[2] == "--wrap-rillog"
        extra_deps = [str(build_stub(tmp, "libmtkril_o.so", "void __ephs_stub(void) {}\n"))] if use_wrap else []
        soname = "libmtkrillog.so" if use_wrap else "libril_sim_kick.so"
        src_c = tmp / "ril_sim_kick.c"
        src_c.write_text(KICK_C, encoding="utf-8")
        run([
            ZIG, "cc", "-target", "aarch64-linux-musl", "-shared", "-O2",
            "-nostdlib", f"-Wl,-soname,{soname}",
            "-Wl,--no-as-needed",
            "-Wl,--allow-shlib-undefined",
            str(src_c), str(libc_so), str(libdl_so), str(liblog_so), *extra_deps,
            "-o", str(out_so),
        ])
    print("BUILT", out_so, out_so.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
