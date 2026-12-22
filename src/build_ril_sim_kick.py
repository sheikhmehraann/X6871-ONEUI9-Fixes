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
typedef void (*rfx_set_value_fn)(void*, uint32_t, const void*, int, int);
typedef const void* (*rfx_get_value_fn)(void*, uint32_t);
typedef void (*rfx_var_deinit_fn)(void*);
typedef void (*string8_ctor_fn)(void*, const char*);

static get_icc_resp_fn g_orig_fn = 0;
static get_icc_resp_fn g_orig_radio_power_fn = 0;
static sim_ind_fn g_radio_state_ind = 0;

typedef const char* (*get_profile_type_fn)(int);
typedef int (*get_apn_type_id_fn)(int);
static get_profile_type_fn g_orig_getProfileType = 0;
static get_apn_type_id_fn g_orig_getApnTypeId = 0;

typedef void (*mipc_add_str_fn)(void*, uint16_t, const char*);
typedef void (*mipc_add_u8_fn)(void*, uint16_t, uint8_t);
typedef void (*mipc_add_tlv_fn)(void*, uint16_t, uint16_t, void*);
typedef const char* (*mipc_get_str_fn)(void*, uint16_t);
typedef const uint8_t* (*mipc_get_val_fn)(void*, uint16_t, uint16_t*);
typedef const uint8_t* (*mipc_get_idx_val_fn)(void*, uint16_t, uint16_t, uint16_t*);
typedef uint16_t (*mipc_get_msgid_fn)(void*);
typedef void* (*mipc_get_data_fn)(void*);
typedef void* (*mipc_msg_add_array_fn)(void*, void*, uint16_t, uint16_t, uint16_t);
typedef int (*mipc_msg_add_idx_fn)(void*, void*, uint16_t, uint16_t, void*);
typedef int (*mipc_get_res_fn)(void*);
typedef void (*ref_fn)(void*, const void*);
static void* g_mipc_obtain = 0;
static void* g_mipc_sync = 0;
static mipc_add_str_fn g_mipc_add_str = 0;
static mipc_add_u8_fn g_mipc_add_u8 = 0;
static mipc_add_tlv_fn g_mipc_add_tlv = 0;
static mipc_get_str_fn g_mipc_get_str = 0;
static mipc_get_val_fn g_mipc_get_val = 0;
static mipc_get_idx_val_fn g_mipc_get_idx_val = 0;
static mipc_get_msgid_fn g_mipc_get_msgid = 0;
static mipc_get_data_fn g_mipc_get_data = 0;
static mipc_msg_add_array_fn g_mipc_msg_add_array = 0;
static mipc_msg_add_idx_fn g_mipc_msg_add_idx = 0;
static mipc_get_res_fn g_mipc_get_res = 0;
static ref_fn g_inc_strong = 0;
static ref_fn g_dec_strong = 0;
static void* volatile g_slot0_handler = 0;
static volatile int g_at_probed = 0;

static void dec_ref(void** sp_ptr);
static void inc_ref(void** sp_ptr);

__attribute__((visibility("hidden"), used)) void* get_orig_mipc_sync(void* h, void** sp_req) {
    if (h && !g_slot0_handler && *(int32_t*)((uint8_t*)h + 8) == 0) {
        g_slot0_handler = h;
    }
    if (h && sp_req && *sp_req && g_mipc_get_msgid) {
        uint16_t mid = g_mipc_get_msgid(*sp_req);
        if (mid == 0x0113) {
            int slot = *(int32_t*)((uint8_t*)h + 8);
            uint16_t cnt_len = 0;
            const uint8_t* cnt_p = g_mipc_get_val ? g_mipc_get_val(*sp_req, 0x0100, &cnt_len) : 0;
            uint16_t item_len = 0;
            const uint8_t* item0_p = g_mipc_get_idx_val ? g_mipc_get_idx_val(*sp_req, 0x8101, 0, &item_len) : 0;
            if (!item0_p && g_mipc_get_val) {
                item0_p = g_mipc_get_val(*sp_req, 0xFFFF, &item_len);
            }
            uint16_t acc_len = 0;
            const uint8_t* acc0_p = g_mipc_get_val ? g_mipc_get_val(*sp_req, 0x7FFE, &acc_len) : 0;
            __android_log_print(4, "RIL_SIM_KICK", "0x0113 seen: slot=%d cnt=%d item0=%p ilen=0x%x acc0=%p alen=0x%x",
                slot, cnt_p ? cnt_p[0] : -1, item0_p, item_len, acc0_p, acc_len);
            if (slot == 0 && cnt_p && cnt_len >= 1 && cnt_p[0] == 1 && item0_p && item_len == 0x11c &&
                g_mipc_obtain && g_mipc_add_u8 && g_mipc_get_data && g_mipc_msg_add_array && g_mipc_msg_add_idx) {
                uint8_t item0[0x11c];
                uint8_t item1[0x11c];
                for (int i = 0; i < 0x11c; i++) { item0[i] = item0_p[i]; item1[i] = item0_p[i]; }
                *(uint32_t*)(item1 + 0x00) = 2; // profileId = 2 (IMS)
                for (int i = 0; i < 100; i++) item1[0x0c + i] = 0;
                item1[0x0c] = 'i'; item1[0x0d] = 'm'; item1[0x0e] = 's';
                *(uint32_t*)(item1 + 0xf8) = 2; // MIPC_APN_TYPE_IMS = 2
                void* nreq = 0;
                register void** rx8 __asm__("x8") = &nreq;
                register uint64_t rx0 __asm__("x0") = 0x0113;
                register int rw1 __asm__("w1") = 0;
                void* fn_obt = g_mipc_obtain;
                __asm__ volatile("blr %3" : "+r"(rx0), "+r"(rx8) : "r"(rw1), "r"(fn_obt) : "x2","x3","x4","x5","x6","x7","x9","x10","x11","x12","x13","x14","x15","x16","x17","x30","memory");
                if (nreq) {
                    g_mipc_add_u8(nreq, 0x0100, 2);
                    void* m = g_mipc_get_data(nreq);
                    void* arr = g_mipc_msg_add_array(m, 0, 0, 0x8101, 2);
                    if (arr) {
                        g_mipc_msg_add_idx(m, arr, 0, 0x11c, item0);
                        g_mipc_msg_add_idx(m, arr, 1, 0x11c, item1);
                        if (acc0_p && acc_len == 0x18) {
                            uint8_t acc0[0x18], acc1[0x18];
                            for (int i = 0; i < 0x18; i++) { acc0[i] = acc0_p[i]; acc1[i] = acc0_p[i]; }
                            void* arr2 = g_mipc_msg_add_array(m, 0, 0, 0x0103, 2);
                            if (arr2) {
                                g_mipc_msg_add_idx(m, arr2, 0, 0x18, acc0);
                                g_mipc_msg_add_idx(m, arr2, 1, 0x18, acc1);
                            }
                        }
                        void* sp_new = nreq;
                        inc_ref(&sp_new);
                        dec_ref(sp_req);
                        *sp_req = sp_new;
                        __android_log_print(4, "RIL_SIM_KICK", "Injected IMS APN into 0x0113 APN_ADD_PROFILE_LIST_REQ (count=2)");
                    }
                    dec_ref(&nreq);
                }
            }
        }
    }
    return g_mipc_sync;
}

__attribute__((naked)) static void hook_mipc_sync(void) {
    __asm__ volatile(
        "stp x29, x30, [sp, #-0x40]!\n"
        "stp x0, x1, [sp, #0x10]\n"
        "stp x2, x8, [sp, #0x20]\n"
        "bl get_orig_mipc_sync\n"
        "mov x16, x0\n"
        "ldp x0, x1, [sp, #0x10]\n"
        "ldp x2, x8, [sp, #0x20]\n"
        "ldp x29, x30, [sp], #0x40\n"
        "br x16\n"
    );
}

static void dec_ref(void** sp_ptr) {
    uint8_t* obj = (uint8_t*)(*sp_ptr);
    if (!obj || !g_dec_strong) return;
    int64_t* vtbl = *(int64_t**)obj;
    int64_t off = *(int64_t*)((uint8_t*)vtbl - 0x18);
    g_dec_strong(obj + off, sp_ptr);
    *sp_ptr = 0;
}

static void inc_ref(void** sp_ptr) {
    uint8_t* obj = (uint8_t*)(*sp_ptr);
    if (!obj || !g_inc_strong) return;
    int64_t* vtbl = *(int64_t**)obj;
    int64_t off = *(int64_t*)((uint8_t*)vtbl - 0x18);
    g_inc_strong(obj + off, sp_ptr);
}

static void run_at_cmd(const char* cmd) {
    if (!g_slot0_handler || !g_mipc_obtain || !g_mipc_sync || !g_mipc_add_str || !g_mipc_get_str || !g_mipc_get_res) return;
    void* req = 0;
    void* resp = 0;
    void* sp_arg = 0;
    register void** rx8 __asm__("x8") = &req;
    register uint64_t rx0 __asm__("x0") = 0x0003;
    register int rw1 __asm__("w1") = 0;
    void* fn_obt = g_mipc_obtain;
    __asm__ volatile("blr %3" : "+r"(rx0), "+r"(rx8) : "r"(rw1), "r"(fn_obt) : "x2","x3","x4","x5","x6","x7","x9","x10","x11","x12","x13","x14","x15","x16","x17","x30","memory");
    if (!req) return;
    g_mipc_add_str(req, 0x8100, cmd);
    sp_arg = req;
    inc_ref(&sp_arg);
    register void** sx8 __asm__("x8") = &resp;
    register void* sx0 __asm__("x0") = g_slot0_handler;
    register void** sx1 __asm__("x1") = &sp_arg;
    register uint32_t sw2 __asm__("w2") = 0x493e0;
    void* fn_sync = g_mipc_sync;
    __asm__ volatile("blr %4" : "+r"(sx0), "+r"(sx8) : "r"(sx1), "r"(sw2), "r"(fn_sync) : "x3","x4","x5","x6","x7","x9","x10","x11","x12","x13","x14","x15","x16","x17","x30","memory");
    dec_ref(&sp_arg);
    if (resp) {
        int res = g_mipc_get_res(resp);
        const char* out = g_mipc_get_str(resp, 0x8100);
        __android_log_print(4, "RIL_SIM_KICK", "AT[%s] res=%d out='%s'", cmd, res, out ? out : "(null)");
        dec_ref(&resp);
    }
    dec_ref(&req);
}

static rfx_set_value_fn g_orig_rfx_setValue = 0;
static rfx_get_value_fn g_orig_rfx_getValue = 0;
static rfx_var_deinit_fn g_rfx_var_deinit = 0;
static string8_ctor_fn g_string8_ctor = 0;
static void* volatile g_slot0_mgr = 0;
static volatile int g_rfx_seeded = 0;

struct RfxVarBuf {
    int32_t type;
    int32_t pad;
    int64_t data[4];
};

static int slot_has_sim(uint32_t slot) {
    char u[92];
    u[0] = 0;
    __system_property_get(slot == 0 ? "vendor.gsm.ril.uicctype" : "vendor.gsm.ril.uicctype.2", u);
    return u[0] != '\0';
}

static void hook_rfx_setValue(void* mgr, uint32_t key, const void* var, int force, int notify) {
    if (mgr) {
        int32_t slot = *(int32_t*)((uint8_t*)mgr + 0x40);
        if (slot == 0 && !g_slot0_mgr) g_slot0_mgr = mgr;
        if (slot == 0 && key == 0x28 && var && slot_has_sim(0)) {
            const int32_t* p = (const int32_t*)var;
            if (p[0] == 2 && p[2] == 6) {
                struct RfxVarBuf v;
                for (size_t i = 0; i < sizeof(v); i++) ((uint8_t*)&v)[i] = 0;
                v.type = 2;
                *((int32_t*)&v.data[0]) = 5;
                __android_log_print(4, "RIL_SIM_KICK", "Overrode SIM_STATE 6->5 for slot 0");
                g_orig_rfx_setValue(mgr, key, &v, force, notify);
                return;
            }
        }
    }
    g_orig_rfx_setValue(mgr, key, var, force, notify);
}

static const void* hook_rfx_getValue(void* mgr, uint32_t key) {
    static int g_gv_log = 0;
    if (mgr && !g_slot0_mgr) {
        int32_t slot = *(int32_t*)((uint8_t*)mgr + 0x40);
        if (g_gv_log < 5) {
            g_gv_log++;
            __android_log_print(4, "RIL_SIM_KICK", "getValue mgr=%p slot=%d key=0x%x", mgr, slot, key);
        }
        if (slot == 0) g_slot0_mgr = mgr;
    }
    return g_orig_rfx_getValue(mgr, key);
}

static void try_seed_rfx_status(void) {
    if (g_rfx_seeded) return;
    char mccmnc[92];
    mccmnc[0] = 0;
    __system_property_get("vendor.gsm.ril.uicc.mccmnc", mccmnc);
    __android_log_print(4, "RIL_SIM_KICK", "try_seed mgr=%p sv=%p s8=%p de=%p sim0=%d mccmnc='%s'",
                        g_slot0_mgr, (void*)g_orig_rfx_setValue, (void*)g_string8_ctor, (void*)g_rfx_var_deinit,
                        slot_has_sim(0), mccmnc);
    if (!g_slot0_mgr || !g_orig_rfx_setValue || !g_string8_ctor || !g_rfx_var_deinit) return;
    if (!slot_has_sim(0) || mccmnc[0] == '\0') return;
    g_rfx_seeded = 1;

    struct RfxVarBuf v_sim;
    for (size_t i = 0; i < sizeof(v_sim); i++) ((uint8_t*)&v_sim)[i] = 0;
    v_sim.type = 2;
    *((int32_t*)&v_sim.data[0]) = 5;
    g_orig_rfx_setValue(g_slot0_mgr, 0x28, &v_sim, 0, 0);

    struct RfxVarBuf v_str;
    for (size_t i = 0; i < sizeof(v_str); i++) ((uint8_t*)&v_str)[i] = 0;
    v_str.type = 4;
    g_string8_ctor(&v_str.data[0], mccmnc);
    g_orig_rfx_setValue(g_slot0_mgr, 0xa, &v_str, 0, 0);
    g_orig_rfx_setValue(g_slot0_mgr, 0x75, &v_str, 0, 0);
    g_rfx_var_deinit(&v_str);
    __android_log_print(4, "RIL_SIM_KICK", "Seeded RfxStatusManager slot 0: simState=5 mccmnc=%s", mccmnc);
}

static int normalize_profile_id(int id) {
    if (id >= 0x800) return id & 0xFF;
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
        g_rfx_var_deinit = (rfx_var_deinit_fn)dlsym(hm, "_ZN10RfxVariant6deinitEv");
        void* sv = dlsym(hm, "_ZN16RfxStatusManager8setValueEjRK10RfxVariantbb");
        if (sv) {
            g_orig_rfx_setValue = (rfx_set_value_fn)sv;
            Dl_info info;
            if (dladdr(sv, &info) != 0 && info.dli_fbase) {
                uint64_t base = (uint64_t)info.dli_fbase;
                g_string8_ctor = (string8_ctor_fn)(*(uint64_t*)(base + 0x3d8f68));
                int n = scan_and_patch(base, 0x3d6278, 0x3dfc68, (uint64_t)sv, (uint64_t)(void*)hook_rfx_setValue);
                __android_log_print(4, "RIL_SIM_KICK", "Hooked MIPC RfxStatusManager::setValue (%d) s8=%p deinit=%p", n, (void*)g_string8_ctor, (void*)g_rfx_var_deinit);
            }
        }
        void* gv = dlsym(hm, "_ZNK16RfxStatusManager8getValueEj");
        if (gv) {
            g_orig_rfx_getValue = (rfx_get_value_fn)gv;
            Dl_info info;
            if (dladdr(gv, &info) != 0 && info.dli_fbase) {
                int n = scan_and_patch((uint64_t)info.dli_fbase, 0x3d6278, 0x3dfc68, (uint64_t)gv, (uint64_t)(void*)hook_rfx_getValue);
                __android_log_print(4, "RIL_SIM_KICK", "Hooked MIPC RfxStatusManager::getValue (%d)", n);
            }
        }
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
        g_mipc_obtain = dlsym(hm, "_ZN11RfxMipcData14obtainMipcDataEti");
        g_mipc_add_str = (mipc_add_str_fn)dlsym(hm, "_ZN11RfxMipcData13addMipcTlvStrEtPKc");
        g_mipc_add_u8 = (mipc_add_u8_fn)dlsym(hm, "_ZN11RfxMipcData15addMipcTlvUint8Eth");
        g_mipc_add_tlv = (mipc_add_tlv_fn)dlsym(hm, "_ZN11RfxMipcData10addMipcTlvEttPv");
        g_mipc_get_str = (mipc_get_str_fn)dlsym(hm, "_ZN11RfxMipcData10getMipcStrEt");
        g_mipc_get_val = (mipc_get_val_fn)dlsym(hm, "_ZN11RfxMipcData10getMipcValEtPt");
        g_mipc_get_idx_val = (mipc_get_idx_val_fn)dlsym(hm, "_ZN11RfxMipcData13getMipcIdxValEttPt");
        g_mipc_get_msgid = (mipc_get_msgid_fn)dlsym(hm, "_ZN11RfxMipcData12getMipcMsgIdEv");
        g_mipc_get_data = (mipc_get_data_fn)dlsym(hm, "_ZN11RfxMipcData7getDataEv");
        g_mipc_msg_add_array = (mipc_msg_add_array_fn)dlsym(hm, "mipc_msg_add_array");
        g_mipc_msg_add_idx = (mipc_msg_add_idx_fn)dlsym(hm, "mipc_msg_add_idx");
        if (!g_mipc_msg_add_array || !g_mipc_msg_add_idx) {
            void* hmsg = dlopen("libmipc_msg.so", 4);
            if (hmsg) {
                if (!g_mipc_msg_add_array) g_mipc_msg_add_array = (mipc_msg_add_array_fn)dlsym(hmsg, "mipc_msg_add_array");
                if (!g_mipc_msg_add_idx) g_mipc_msg_add_idx = (mipc_msg_add_idx_fn)dlsym(hmsg, "mipc_msg_add_idx");
            }
        }
        g_mipc_get_res = (mipc_get_res_fn)dlsym(hm, "_ZN11RfxMipcData9getResultEv");
        g_inc_strong = (ref_fn)dlsym(hm, "_ZNK7android7RefBase9incStrongEPKv");
        g_dec_strong = (ref_fn)dlsym(hm, "_ZNK7android7RefBase9decStrongEPKv");
        void* ms = dlsym(hm, "_ZN14RfxBaseHandler17callToMipcMsgSyncEN7android2spI11RfxMipcDataEEj");
        if (ms) {
            g_mipc_sync = ms;
            Dl_info info;
            if (dladdr(ms, &info) != 0 && info.dli_fbase) {
                int n = scan_and_patch((uint64_t)info.dli_fbase, 0x3d6278, 0x3dfc68, (uint64_t)ms, (uint64_t)(void*)hook_mipc_sync);
                __android_log_print(4, "RIL_SIM_KICK", "Hooked callToMipcMsgSync (%d)", n);
            }
        }
    }

    sim_ind_fn ind = (sim_ind_fn)dlsym(h, "_ZN8radioSim19simStatusChangedIndEjii9RIL_ErrnoPKvm");
    for (int i = 0; i < 6; i++) {
        sleep(3);
        try_seed_rfx_status();
        if (!g_at_probed && g_slot0_handler && i >= 1) {
            g_at_probed = 1;
            run_at_cmd("AT+CEVDP?");
            run_at_cmd("AT+CEMODE?");
            run_at_cmd("AT+ESBP?");
            run_at_cmd("AT+EIMS?");
            run_at_cmd("AT+EIMSPDN?");
            run_at_cmd("AT+ECFGGET=\"ims_support\"");
            run_at_cmd("AT+ECFGGET=\"volte_enable\"");
            run_at_cmd("AT+ECFGGET=\"vonr_enable\"");
        }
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
             "-fno-stack-protector", "-Wl,-Bsymbolic", "-Wl,-soname,libmtkrillog.so",
             str(cfile), str(libc), str(libdl), str(liblog), "-o", str(out_so)],
            capture_output=True, text=True,
        )
        if r.returncode != 0:
            raise RuntimeError(f"Build failed: {r.stderr}")
    print(f"BUILT {out_so} ({out_so.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
