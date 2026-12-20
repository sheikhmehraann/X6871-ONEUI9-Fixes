#!/usr/bin/env python3
"""
Builds freestanding Bionic aarch64 shared library:
  libmtkrillog.so
Replaces /vendor/lib64/libmtkrillog.so (linked by mtkfusionrild) so it:
1. Exports mtkLogV/D/I/W/E/mtkAssert via liblog __android_log_vprint.
2. Patches radioSim::getIccCardStatusResponse in librilfusion.so (.data.rel.ro/.data)
   to synthesize a USIM CardStatus when MTK RIL returns an error while
   vendor.gsm.ril.uicctype is populated.
3. Fires radioSim::simStatusChangedInd so UiccController re-polls SIM status.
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
HERE = Path(__file__).resolve().parent

C_SRC = r"""
#include <stdint.h>
#include <stddef.h>
#include <stdarg.h>

typedef struct {
    const char* dli_fname;
    void* dli_fbase;
    const char* dli_sname;
    void* dli_saddr;
} Dl_info;

void* dlopen(const char* filename, int flags);
void* dlsym(void* handle, const char* symbol);
int dladdr(const void* addr, Dl_info* info);
int __android_log_print(int prio, const char* tag, const char* fmt, ...);
int __android_log_vprint(int prio, const char* tag, const char* fmt, va_list ap);
int __system_property_get(const char* name, char* value);
int pthread_create(void* thread, const void* attr, void* (*start_routine)(void*), void* arg);
int pthread_detach(unsigned long thread);
int mprotect(void* addr, size_t len, int prot);
unsigned int sleep(unsigned int seconds);

void mtkLogV(const char* t, const char* f, ...) { va_list a; va_start(a, f); __android_log_vprint(2, t, f, a); va_end(a); }
void mtkLogD(const char* t, const char* f, ...) { va_list a; va_start(a, f); __android_log_vprint(3, t, f, a); va_end(a); }
void mtkLogI(const char* t, const char* f, ...) { va_list a; va_start(a, f); __android_log_vprint(4, t, f, a); va_end(a); }
void mtkLogW(const char* t, const char* f, ...) { va_list a; va_start(a, f); __android_log_vprint(5, t, f, a); va_end(a); }
void mtkLogE(const char* t, const char* f, ...) { va_list a; va_start(a, f); __android_log_vprint(6, t, f, a); va_end(a); }
void mtkAssert(const char* p) { (void)p; }

#define RTLD_NOW 2
#define RTLD_NOLOAD 4
#define PROT_READ 1
#define PROT_WRITE 2

typedef int (*sim_ind_fn)(uint32_t, int, int, int, const void*, size_t);
typedef int (*get_icc_resp_fn)(uint32_t, uint32_t, int, int, int, const void*, size_t);

static get_icc_resp_fn g_orig_fn = 0;
static get_icc_resp_fn g_orig_radio_power_fn = 0;
static sim_ind_fn g_radio_state_ind = 0;

typedef const char* (*get_profile_type_fn)(int);
typedef int (*get_apn_type_id_fn)(int);
static get_profile_type_fn g_orig_getProfileType = 0;
static get_apn_type_id_fn g_orig_getApnTypeId = 0;

static int normalize_profile_id(int id) {
    if (id >= 0x1000) return id & 0xFF;
    return id;
}

static const char* hook_getProfileType(int id) {
    return g_orig_getProfileType(normalize_profile_id(id));
}

static int hook_getApnTypeId(int id) {
    return g_orig_getApnTypeId(normalize_profile_id(id));
}

struct RilAppStatus {
    int32_t app_type;
    int32_t app_state;
    int32_t perso_substate;
    int32_t pad0;
    const char* aid_ptr;
    const char* app_label_ptr;
    int32_t pin1_replaced;
    int32_t pin1;
    int32_t pin2;
};

static int hook_getIccCardStatusResponse(uint32_t slotId, uint32_t serial, int rtype, int token, int err, const void* resp, size_t len) {
    char uicctype[92];
    uicctype[0] = 0;
    __system_property_get(slotId == 0 ? "vendor.gsm.ril.uicctype" : "vendor.gsm.ril.uicctype.2", uicctype);

    uint8_t card[0x1c8];
    if ((err != 0 || resp == 0 || len != 0x1c8) && uicctype[0] != '\0') {
        for (size_t i = 0; i < sizeof(card); i++) card[i] = 0;
        int32_t* p32 = (int32_t*)card;
        p32[0] = 1;  // CARDSTATE_PRESENT
        p32[1] = 1;  // universal_pin_state = DISABLED
        p32[2] = 0;  // gsm_umts_subscription_app_index = 0
        p32[3] = -1; // cdma
        p32[4] = -1; // ims
        p32[5] = 1;  // num_applications = 1
        struct RilAppStatus* app = (struct RilAppStatus*)(card + 0x18);
        app->app_type = 2; // USIM
        app->app_state = 5; // READY
        app->perso_substate = 0;
        app->aid_ptr = "A0000000871002FFFFFFFF8907090000";
        app->app_label_ptr = "USIM";
        app->pin1_replaced = 0;
        app->pin1 = 3;
        app->pin2 = 3;
        err = 0;
        resp = card;
        len = 0x1c8;
        __android_log_print(4, "RIL_SIM_KICK", "Synthesized USIM CardStatus for slot=%u", slotId);
    }

    return g_orig_fn(slotId, serial, rtype, token, err, resp, len);
}

static int hook_setRadioPowerResponse(uint32_t slotId, uint32_t serial, int rtype, int token, int err, const void* resp, size_t len) {
    int rc = g_orig_radio_power_fn(slotId, serial, rtype, token, err, resp, len);
    // When a SIM slot is empty, MTK RIL rejects setRadioPower(true) with OPERATION_NOT_ALLOWED (54)
    // and leaves radioState at RADIO_UNAVAILABLE (2), which locks Samsung SimCardMgrActivity.
    // Emit RADIO_OFF (0) so Telephony knows the slot is idle rather than unavailable.
    if (err == 54 && g_radio_state_ind) {
        int32_t radio_off = 0;
        g_radio_state_ind(slotId, 1, 0, 0, &radio_off, sizeof(radio_off));
        __android_log_print(4, "RIL_SIM_KICK", "Emitted RADIO_OFF for empty slot=%u after err=54", slotId);
    }
    return rc;
}

static int scan_and_patch(uint64_t base, uint64_t start, uint64_t end, uint64_t target, uint64_t replacement) {
    int patched = 0;
    for (uint64_t off = start; off < end; off += 8) {
        uint64_t* p = (uint64_t*)(base + off);
        if (*p == target) {
            uint64_t page = ((uint64_t)p) & ~0xFFFULL;
            if (mprotect((void*)page, 0x1000, PROT_READ | PROT_WRITE) == 0) {
                *p = replacement;
                patched++;
            }
        }
    }
    return patched;
}

static void* kick_thread(void* arg) {
    (void)arg;
    void* h = dlopen("librilfusion.so", RTLD_NOW | RTLD_NOLOAD);
    if (!h) h = dlopen("/vendor/lib64/librilfusion.so", RTLD_NOW);
    if (!h) return 0;

    void* sym = dlsym(h, "_ZN8radioSim24getIccCardStatusResponseEjjii9RIL_ErrnoPKvm");
    if (sym) {
        g_orig_fn = (get_icc_resp_fn)sym;
        Dl_info info;
        if (dladdr(sym, &info) != 0 && info.dli_fbase) {
            uint64_t base = (uint64_t)info.dli_fbase;
            uint64_t target = (uint64_t)sym;
            scan_and_patch(base, 0x12c000, 0x12fd00, target, (uint64_t)(void*)hook_getIccCardStatusResponse);
            scan_and_patch(base, 0x134000, 0x135cb8, target, (uint64_t)(void*)hook_getIccCardStatusResponse);
        }
    }

    g_radio_state_ind = (sim_ind_fn)dlsym(h, "_ZN10radioModem20radioStateChangedIndEjii9RIL_ErrnoPKvm");
    void* rp_sym = dlsym(h, "_ZN10radioModem21setRadioPowerResponseEjjii9RIL_ErrnoPKvm");
    if (rp_sym && g_radio_state_ind) {
        g_orig_radio_power_fn = (get_icc_resp_fn)rp_sym;
        Dl_info info;
        if (dladdr(rp_sym, &info) != 0 && info.dli_fbase) {
            uint64_t base = (uint64_t)info.dli_fbase;
            uint64_t target = (uint64_t)rp_sym;
            scan_and_patch(base, 0x12c000, 0x12fd00, target, (uint64_t)(void*)hook_setRadioPowerResponse);
            scan_and_patch(base, 0x134000, 0x135cb8, target, (uint64_t)(void*)hook_setRadioPowerResponse);
        }
    }

    void* hm = dlopen("libmtkmipc-ril.so", RTLD_NOW | RTLD_NOLOAD);
    if (!hm) hm = dlopen("/vendor/lib64/libmtkmipc-ril.so", RTLD_NOW);
    if (hm) {
        void* pt = dlsym(hm, "_ZN12RmmDcUtility14getProfileTypeEi");
        if (pt) {
            g_orig_getProfileType = (get_profile_type_fn)pt;
            Dl_info info;
            if (dladdr(pt, &info) != 0 && info.dli_fbase) {
                int n = scan_and_patch((uint64_t)info.dli_fbase, 0x3d6278, 0x3dfc68, (uint64_t)pt, (uint64_t)(void*)hook_getProfileType);
                __android_log_print(4, "RIL_SIM_KICK", "Hooked getProfileType (%d)", n);
            }
        }
        void* at = dlsym(hm, "_ZN12RmmDcUtility12getApnTypeIdEi");
        if (at) {
            g_orig_getApnTypeId = (get_apn_type_id_fn)at;
            Dl_info info;
            if (dladdr(at, &info) != 0 && info.dli_fbase) {
                int n = scan_and_patch((uint64_t)info.dli_fbase, 0x3d6278, 0x3dfc68, (uint64_t)at, (uint64_t)(void*)hook_getApnTypeId);
                __android_log_print(4, "RIL_SIM_KICK", "Hooked getApnTypeId (%d)", n);
            }
        }
    }

    sim_ind_fn ind = (sim_ind_fn)dlsym(h, "_ZN8radioSim19simStatusChangedIndEjii9RIL_ErrnoPKvm");
    for (int i = 0; i < 6; i++) {
        sleep(3);
        if (ind) {
            ind(0, 1, 0, 0, 0, 0);
            ind(1, 1, 0, 0, 0, 0);
        }
        if (g_radio_state_ind) {
            for (uint32_t s = 0; s < 2; s++) {
                char u[92];
                u[0] = 0;
                __system_property_get(s == 0 ? "vendor.gsm.ril.uicctype" : "vendor.gsm.ril.uicctype.2", u);
                if (u[0] == '\0') {
                    int32_t radio_off = 0;
                    g_radio_state_ind(s, 1, 0, 0, &radio_off, sizeof(radio_off));
                }
            }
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


def build_stub(tmp: Path, soname: str, code: str) -> Path:
    c = tmp / f"{soname}.c"
    so = tmp / soname
    c.write_text(code, encoding="utf-8")
    r = subprocess.run(
        [ZIG, "cc", "-target", "aarch64-linux-musl", "-shared", "-nostdlib",
         f"-Wl,-soname,{soname}", str(c), "-o", str(so)],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(f"Stub failed: {r.stderr}")
    return so


def main() -> int:
    out_so = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "libmtkrillog.so"
    out_so.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="x6871_ril_kick_") as td:
        tmp = Path(td)
        libc = build_stub(tmp, "libc.so", """
int __system_property_get(const char* n, char* v) { return 0; }
int pthread_create(void* t, const void* a, void* (*f)(void*), void* ar) { return 0; }
int pthread_detach(unsigned long t) { return 0; }
int mprotect(void* a, unsigned long l, int p) { return 0; }
unsigned int sleep(unsigned int s) { return 0; }
""")
        libdl = build_stub(tmp, "libdl.so", """
void* dlopen(const char* f, int fl) { return 0; }
void* dlsym(void* h, const char* s) { return 0; }
int dladdr(const void* a, void* i) { return 0; }
""")
        liblog = build_stub(tmp, "liblog.so", """
int __android_log_print(int p, const char* t, const char* f, ...) { return 0; }
int __android_log_vprint(int p, const char* t, const char* f, void* a) { return 0; }
""")
        cfile = tmp / "hook.c"
        cfile.write_text(C_SRC, encoding="utf-8")
        r = subprocess.run(
            [ZIG, "cc", "-target", "aarch64-linux-musl", "-shared", "-O2", "-s", "-nostdlib",
             "-fno-stack-protector", "-Wl,-soname,libmtkrillog.so",
             str(cfile), str(libc), str(libdl), str(liblog), "-o", str(out_so)],
            capture_output=True, text=True,
        )
        if r.returncode != 0:
            raise RuntimeError(f"Build failed: {r.stderr}")
    print(f"BUILT {out_so} ({out_so.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
