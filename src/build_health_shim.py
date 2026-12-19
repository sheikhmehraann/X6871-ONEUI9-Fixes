#!/usr/bin/env python3
"""
Builds freestanding Bionic aarch64 shared library:
  libseh_health_shim.so
Loaded via LD_PRELOAD into vendor.samsung.hardware.health-service to translate
Infinix X6871 MTK power_supply sysfs nodes into Samsung health HAL expectations:
  - battery/online -> 4 (USB) or 3 (AC/TA) from charger/online & charger/type
  - battery/charge_type -> Normal
  - battery/charge_full & charge_full_design -> 5000000 uAh (5000 mAh)
  - battery/charge_counter -> real charge_counter * 10 (uAh)
Uses pipe2() instead of memfd_create() so SELinux never blocks synthetic FDs.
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

SHIM_C = r"""
#define _GNU_SOURCE
#include <stddef.h>
#include <stdint.h>
#include <stdarg.h>

typedef long ssize_t;
typedef int mode_t;
typedef void FILE;

extern void* dlsym(void* handle, const char* symbol);
extern int strcmp(const char* a, const char* b);
extern size_t strlen(const char* s);
extern char* strstr(const char* h, const char* n);
extern int snprintf(char* s, size_t n, const char* fmt, ...);
extern FILE* fdopen(int fd, const char* mode);
extern long syscall(long number, ...);
extern int __android_log_print(int prio, const char* tag, const char* fmt, ...);

#define RTLD_NEXT ((void*)-1L)
#define O_RDONLY 0
#define O_CREAT 0100
#define O_CLOEXEC 02000000
#define SYS_pipe2 59
#define ANDROID_LOG_INFO 4

typedef int (*fn_open_t)(const char*, int, ...);
typedef int (*fn_open2_t)(const char*, int);
typedef int (*fn_openat_t)(int, const char*, int, ...);
typedef FILE* (*fn_fopen_t)(const char*, const char*);
typedef int (*fn_access_t)(const char*, int);
typedef ssize_t (*fn_read_t)(int, void*, size_t);
typedef ssize_t (*fn_write_t)(int, const void*, size_t);
typedef int (*fn_close_t)(int);

static fn_open_t real_open = 0;
static fn_open2_t real_open2 = 0;
static fn_openat_t real_openat = 0;
static fn_fopen_t real_fopen = 0;
static fn_access_t real_access = 0;
static fn_read_t real_read = 0;
static fn_write_t real_write = 0;
static fn_close_t real_close = 0;

static void init_syms(void) {
    if (real_open) return;
    real_open = (fn_open_t)dlsym(RTLD_NEXT, "open");
    real_open2 = (fn_open2_t)dlsym(RTLD_NEXT, "__open_2");
    real_openat = (fn_openat_t)dlsym(RTLD_NEXT, "openat");
    real_fopen = (fn_fopen_t)dlsym(RTLD_NEXT, "fopen");
    real_access = (fn_access_t)dlsym(RTLD_NEXT, "access");
    real_read = (fn_read_t)dlsym(RTLD_NEXT, "read");
    real_write = (fn_write_t)dlsym(RTLD_NEXT, "write");
    real_close = (fn_close_t)dlsym(RTLD_NEXT, "close");
}

static int read_real_sysfs(const char* path, char* buf, size_t cap) {
    init_syms();
    int fd = real_open(path, O_RDONLY);
    if (fd < 0) return -1;
    ssize_t n = real_read(fd, buf, cap - 1);
    real_close(fd);
    if (n <= 0) return -1;
    buf[n] = '\0';
    return (int)n;
}

static long parse_long_prefix(const char* s) {
    long v = 0;
    int neg = 0;
    while (*s == ' ' || *s == '\t') s++;
    if (*s == '-') { neg = 1; s++; }
    while (*s >= '0' && *s <= '9') {
        v = v * 10 + (*s - '0');
        s++;
    }
    return neg ? -v : v;
}

static int ends_with(const char* s, const char* suf) {
    size_t ls = strlen(s);
    size_t lf = strlen(suf);
    if (ls < lf) return 0;
    return strcmp(s + (ls - lf), suf) == 0;
}

static int is_plain_usb(const char* s) {
    return (s[0] == 'U' && s[1] == 'S' && s[2] == 'B' &&
            (s[3] == '\0' || s[3] == '\n' || s[3] == '\r'));
}

static int s_latched_fast_mode = 0;
static long long s_plug_start_ms = 0;

static int is_fast_or_hv_charger(int* out_is_pd_apdo);

static long long mono_ms(void) {
    struct { long tv_sec; long tv_nsec; } ts = {0, 0};
    if (syscall(113 /* SYS_clock_gettime */, 1 /* CLOCK_MONOTONIC */, &ts) == 0) {
        return (long long)ts.tv_sec * 1000LL + (long long)(ts.tv_nsec / 1000000LL);
    }
    return 0;
}

static int is_plug_settling(void) {
    char online_buf[32] = {0};
    if (read_real_sysfs("/sys/class/power_supply/charger/online", online_buf, sizeof(online_buf)) <= 0 ||
        parse_long_prefix(online_buf) != 1) {
        s_plug_start_ms = 0;
        s_latched_fast_mode = 0;
        return 0;
    }
    long long now = mono_ms();
    if (s_plug_start_ms == 0) {
        s_plug_start_ms = now;
    }
    int is_apdo = 0;
    int hv = is_fast_or_hv_charger(&is_apdo);
    if (hv >= 2 && is_apdo) {
        return 0;
    }
    if (now > 0 && s_plug_start_ms > 0 && (now - s_plug_start_ms) < 2200LL) {
        return 1;
    }
    return 0;
}

static int is_fast_or_hv_charger(int* out_is_pd_apdo) {
    char online_buf[32] = {0};
    char type_buf[64] = {0};
    char pd_buf[64] = {0};
    char vbus_buf[32] = {0};
    char cur_buf[32] = {0};
    char cap_buf[32] = {0};
    if (out_is_pd_apdo) *out_is_pd_apdo = 0;
    if (read_real_sysfs("/sys/class/power_supply/charger/online", online_buf, sizeof(online_buf)) <= 0 ||
        parse_long_prefix(online_buf) != 1) {
        s_latched_fast_mode = 0;
        return 0;
    }
    read_real_sysfs("/sys/class/power_supply/charger/type", type_buf, sizeof(type_buf));
    long vbus_mv = 0;
    if (read_real_sysfs("/sys/devices/platform/charger/ADC_Charger_Voltage", vbus_buf, sizeof(vbus_buf)) > 0) {
        vbus_mv = parse_long_prefix(vbus_buf);
    }
    long ibat_ua = 0;
    if (read_real_sysfs("/sys/class/power_supply/battery/current_now", cur_buf, sizeof(cur_buf)) > 0) {
        ibat_ua = parse_long_prefix(cur_buf);
        if (ibat_ua < 0) ibat_ua = -ibat_ua;
    }
    long adapter_cap = 0;
    if (read_real_sysfs("/sys/devices/platform/charger/adapter_capacity", cap_buf, sizeof(cap_buf)) > 0) {
        adapter_cap = parse_long_prefix(cap_buf);
    }
    if (read_real_sysfs("/sys/devices/platform/charger/pd_type", pd_buf, sizeof(pd_buf)) > 0) {
        if (strstr(pd_buf, "pps") != 0 || strstr(pd_buf, "PPS") != 0 ||
            strstr(pd_buf, "apdo") != 0 || strstr(pd_buf, "pe5") != 0 ||
            strstr(pd_buf, "PD") != 0) {
            s_latched_fast_mode = 2;
            if (out_is_pd_apdo) *out_is_pd_apdo = 1;
            return 2;
        }
    }
    char usb_type_buf[128] = {0};
    if (read_real_sysfs("/sys/class/power_supply/charger/usb_type", usb_type_buf, sizeof(usb_type_buf)) > 0 ||
        read_real_sysfs("/sys/class/power_supply/11280000.i2c:mt6375@34:chg/usb_type", usb_type_buf, sizeof(usb_type_buf)) > 0) {
        if (strstr(usb_type_buf, "[PD_PPS]") != 0 || strstr(usb_type_buf, "[PD]") != 0 ||
            strstr(usb_type_buf, "[PD_DRP]") != 0) {
            s_latched_fast_mode = 2;
            if (out_is_pd_apdo) *out_is_pd_apdo = 1;
            return 2;
        }
    }
    if (strstr(type_buf, "USB_PD") != 0 || vbus_mv >= 8000 || ibat_ua >= 3000000 ||
        (adapter_cap >= 25 && adapter_cap < 1000) || adapter_cap >= 25000) {
        s_latched_fast_mode = 2;
        if (out_is_pd_apdo) *out_is_pd_apdo = 1;
        return 2;
    }
    if (s_latched_fast_mode == 2) {
        if (out_is_pd_apdo) *out_is_pd_apdo = 1;
        return 2;
    }
    if (is_plain_usb(type_buf) && vbus_mv < 6500 && s_latched_fast_mode == 0) {
        return 0;
    }
    if (vbus_mv >= 6500 || strstr(type_buf, "USB_DCP") != 0 || strstr(type_buf, "USB_CDP") != 0 ||
        (pd_buf[0] != '\0' && pd_buf[0] != '\n' && strstr(pd_buf, "normal") == 0)) {
        if (s_latched_fast_mode < 1) s_latched_fast_mode = 1;
        return 1;
    }
    if (!is_plain_usb(type_buf) && type_buf[0] != '\0') {
        if (s_latched_fast_mode < 1) s_latched_fast_mode = 1;
        return 1;
    }
    return s_latched_fast_mode;
}

static int synth_value(const char* path, char* out, size_t cap) {
    if (!path) return 0;
    if (ends_with(path, "/battery/status")) {
        if (is_plug_settling()) {
            snprintf(out, cap, "Discharging\n");
            return 1;
        }
        return 0;
    }
    if (ends_with(path, "/battery/online")) {
        char online_buf[32] = {0};
        char type_buf[64] = {0};
        if (read_real_sysfs("/sys/class/power_supply/charger/online", online_buf, sizeof(online_buf)) > 0 &&
            parse_long_prefix(online_buf) == 1 && !is_plug_settling()) {
            int is_apdo = 0;
            int hv = is_fast_or_hv_charger(&is_apdo);
            if (hv >= 2 && is_apdo) {
                snprintf(out, cap, "19\n"); // SEC_BATTERY_CABLE_PDIC_APDO (SFC 25W/45W)
            } else if (hv >= 1) {
                snprintf(out, cap, "11\n"); // SEC_BATTERY_CABLE_HV_TA_CHG_LIMIT (Fast)
            } else if (read_real_sysfs("/sys/class/power_supply/charger/type", type_buf, sizeof(type_buf)) > 0 &&
                is_plain_usb(type_buf)) {
                snprintf(out, cap, "4\n");  // SEC_BATTERY_CABLE_USB
            } else {
                snprintf(out, cap, "3\n");  // SEC_BATTERY_CABLE_TA
            }
        } else {
            snprintf(out, cap, "1\n");  // SEC_BATTERY_CABLE_NONE (0 = UNKNOWN/incompatible)
        }
        return 1;
    }
    if (ends_with(path, "/battery/hv_charger_status")) {
        int is_apdo = 0;
        int hv = is_fast_or_hv_charger(&is_apdo);
        if (hv >= 2 && is_apdo) {
            snprintf(out, cap, "4\n"); // 4 = Super fast charging 2.0 (45W)
        } else if (hv >= 1) {
            snprintf(out, cap, "1\n"); // 1 = Fast charging (AFC)
        } else {
            snprintf(out, cap, "0\n");
        }
        return 1;
    }
    if (ends_with(path, "/battery/charge_type")) {
        char online_buf[32] = {0};
        char type_buf[64] = {0};
        if (read_real_sysfs("/sys/class/power_supply/charger/online", online_buf, sizeof(online_buf)) > 0 &&
            parse_long_prefix(online_buf) == 1) {
            if (is_fast_or_hv_charger(0) > 0) {
                snprintf(out, cap, "Fast\n");
            } else if (read_real_sysfs("/sys/class/power_supply/charger/type", type_buf, sizeof(type_buf)) > 0 &&
                is_plain_usb(type_buf)) {
                snprintf(out, cap, "Slow\n");
            } else {
                snprintf(out, cap, "Fast\n");
            }
        } else {
            snprintf(out, cap, "N/A\n");
        }
        return 1;
    }
    if (ends_with(path, "/battery/charge_full") || ends_with(path, "/battery/charge_full_design")) {
        snprintf(out, cap, "5000000\n");
        return 1;
    }
    if (ends_with(path, "/current_max")) {
        char online_buf[32] = {0};
        char type_buf[64] = {0};
        if (read_real_sysfs("/sys/class/power_supply/charger/online", online_buf, sizeof(online_buf)) > 0 &&
            parse_long_prefix(online_buf) == 1) {
            int is_apdo = 0;
            int hv = is_fast_or_hv_charger(&is_apdo);
            if (hv >= 2 && is_apdo) {
                snprintf(out, cap, "4500000\n");
            } else if (hv >= 1) {
                snprintf(out, cap, "2000000\n");
            } else if (read_real_sysfs("/sys/class/power_supply/charger/type", type_buf, sizeof(type_buf)) > 0 &&
                       is_plain_usb(type_buf)) {
                snprintf(out, cap, "500000\n");
            } else {
                snprintf(out, cap, "2000000\n");
            }
        } else {
            snprintf(out, cap, "0\n");
        }
        return 1;
    }
    if (ends_with(path, "/voltage_max")) {
        char online_buf[32] = {0};
        if (read_real_sysfs("/sys/class/power_supply/charger/online", online_buf, sizeof(online_buf)) > 0 &&
            parse_long_prefix(online_buf) == 1) {
            int is_apdo = 0;
            int hv = is_fast_or_hv_charger(&is_apdo);
            if (hv >= 2 && is_apdo) {
                snprintf(out, cap, "10000000\n");
            } else if (hv >= 1) {
                snprintf(out, cap, "9000000\n");
            } else {
                snprintf(out, cap, "5000000\n");
            }
        } else {
            snprintf(out, cap, "0\n");
        }
        return 1;
    }
    if (ends_with(path, "/battery/cycle_count")) {
        char cyc_buf[32] = {0};
        if (read_real_sysfs("/sys/class/power_supply/battery/cycle_count", cyc_buf, sizeof(cyc_buf)) > 0) {
            long cyc = parse_long_prefix(cyc_buf);
            if (cyc >= 200 || cyc < 0) cyc = 10;
            snprintf(out, cap, "%ld\n", cyc);
        } else {
            snprintf(out, cap, "10\n");
        }
        return 1;
    }
    if (ends_with(path, "/battery/charge_counter")) {
        char cc_buf[32] = {0};
        if (read_real_sysfs("/sys/class/power_supply/battery/charge_counter", cc_buf, sizeof(cc_buf)) > 0) {
            long cc = parse_long_prefix(cc_buf);
            if (cc > 0 && cc < 1000000) cc *= 10;
            snprintf(out, cap, "%ld\n", cc);
            return 1;
        }
    }
    return 0;
}

static int make_pipe_fd(const char* content) {
    init_syms();
    int fds[2] = {-1, -1};
    if (syscall(SYS_pipe2, fds, O_CLOEXEC) != 0) return -1;
    size_t len = strlen(content);
    real_write(fds[1], content, len);
    real_close(fds[1]);
    return fds[0];
}

int open(const char* pathname, int flags, ...) {
    init_syms();
    char buf[64];
    if (synth_value(pathname, buf, sizeof(buf))) {
        int fd = make_pipe_fd(buf);
        if (fd >= 0) return fd;
    }
    if (flags & O_CREAT) {
        va_list ap;
        va_start(ap, flags);
        mode_t mode = (mode_t)va_arg(ap, int);
        va_end(ap);
        return real_open(pathname, flags, mode);
    }
    return real_open(pathname, flags);
}

int __open_2(const char* pathname, int flags) {
    init_syms();
    char buf[64];
    if (synth_value(pathname, buf, sizeof(buf))) {
        int fd = make_pipe_fd(buf);
        if (fd >= 0) return fd;
    }
    return real_open2(pathname, flags);
}

int openat(int dirfd, const char* pathname, int flags, ...) {
    init_syms();
    char buf[64];
    if (synth_value(pathname, buf, sizeof(buf))) {
        int fd = make_pipe_fd(buf);
        if (fd >= 0) return fd;
    }
    if (flags & O_CREAT) {
        va_list ap;
        va_start(ap, flags);
        mode_t mode = (mode_t)va_arg(ap, int);
        va_end(ap);
        return real_openat(dirfd, pathname, flags, mode);
    }
    return real_openat(dirfd, pathname, flags);
}

FILE* fopen(const char* pathname, const char* mode) {
    init_syms();
    char buf[64];
    if (synth_value(pathname, buf, sizeof(buf))) {
        int fd = make_pipe_fd(buf);
        if (fd >= 0) {
            FILE* f = fdopen(fd, mode);
            if (f) return f;
            real_close(fd);
        }
    }
    return real_fopen(pathname, mode);
}

int access(const char* pathname, int mode) {
    init_syms();
    char buf[64];
    if (synth_value(pathname, buf, sizeof(buf))) {
        return 0;
    }
    return real_access(pathname, mode);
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
    out_so = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("libseh_health_shim.so")
    out_so.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="x6871_health_shim_") as td:
        tmp = Path(td)
        libc_so = build_stub(tmp, "libc.so", """
#include <stddef.h>
int strcmp(const char* a, const char* b) { return 0; }
size_t strlen(const char* s) { return 0; }
char* strstr(const char* h, const char* n) { return 0; }
int snprintf(char* s, size_t n, const char* fmt, ...) { return 0; }
void* fdopen(int fd, const char* mode) { return 0; }
long syscall(long n, ...) { return -1; }
""")
        libdl_so = build_stub(tmp, "libdl.so", """
void* dlsym(void* h, const char* s) { return 0; }
""")
        liblog_so = build_stub(tmp, "liblog.so", """
int __android_log_print(int p, const char* t, const char* f, ...) { return 0; }
""")
        src_c = tmp / "seh_health_shim.c"
        src_c.write_text(SHIM_C, encoding="utf-8")
        run([
            ZIG, "cc", "-target", "aarch64-linux-musl", "-shared", "-O2",
            "-nostdlib", "-Wl,-soname,libseh_health_shim.so",
            "-Wl,--allow-shlib-undefined",
            str(src_c), str(libc_so), str(libdl_so), str(liblog_so),
            "-o", str(out_so),
        ])
    print("BUILT", out_so, out_so.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
