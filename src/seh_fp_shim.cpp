#include <stdint.h>
#include <stddef.h>

extern "C" {
void* dlsym(void* handle, const char* symbol);
int __android_log_print(int prio, const char* tag, const char* fmt, ...);
char* strstr(const char* h, const char* n);
int strcmp(const char* a, const char* b);
int open(const char* path, int flags, ...);
long read(int fd, void* buf, size_t count);
long write(int fd, const void* buf, size_t count);
int close(int fd);
size_t strlen(const char* s);
unsigned int usleep(unsigned int usec);
int pthread_create(void* thread, const void* attr, void* (*start_routine)(void*), void* arg);
int pthread_detach(unsigned long thread);
int socket(int domain, int type, int protocol);
int connect(int sockfd, const void* addr, uint32_t addrlen);
int ioctl(int fd, unsigned long request, ...);
int mprotect(void* addr, size_t len, int prot);

void* AIBinder_Class_define(const char* interfaceDescriptor,
                            void* (*onCreate)(void* args),
                            void (*onDestroy)(void* userData),
                            int32_t (*onTransact)(void* binder, uint32_t code, const void* in, void* out));
void* AIBinder_new(void* clazz, void* args);
void AIBinder_incStrong(void* binder);
void AIBinder_decStrong(void* binder);
void AIBinder_markVintfStability(void* binder);
int32_t AIBinder_setExtension(void* binder, void* ext);
int32_t AIBinder_prepareTransaction(void* binder, void** in);
int32_t AIBinder_transact(void* binder, uint32_t code, void** in, void** out, uint32_t flags);

int32_t AParcel_readInt32(const void* parcel, int32_t* value);
int32_t AParcel_writeInt32(void* parcel, int32_t value);
int32_t AParcel_writeFloat(void* parcel, float value);
int32_t AParcel_writeString(void* parcel, const char* str, int32_t length);
int32_t AParcel_writeByteArray(void* parcel, const int8_t* arrayData, int32_t length);
void* AParcel_create(void);
int32_t AParcel_setDataPosition(const void* parcel, int32_t position);
void AParcel_delete(void* parcel);

int32_t AServiceManager_addService(void* binder, const char* instance);
int32_t AServiceManager_registerLazyService(void* binder, const char* instance);
void* AStatus_newOk(void);
void AStatus_delete(void* status);
}

#define RTLD_DEFAULT ((void*)0)
#define RTLD_NEXT ((void*)-1L)
#define ANDROID_LOG_INFO 4
#define ANDROID_LOG_WARN 5
#define O_RDONLY 0
#define O_WRONLY 1

static const char* kTag = "SEH_FP_SHIM";
static const char* kSehFpDesc = "vendor.samsung.hardware.biometrics.fingerprint.ISehFingerprint";
static const char* kSessionDesc = "android.hardware.biometrics.fingerprint.ISession";
static const char* kExSessionDesc = "vendor.hardware.biometrics.extension.fingerprint.IExSessionV2";
static const char* kCancelDesc = "android.hardware.biometrics.common.ICancellationSignal";

static void* g_seh_fp_cls = nullptr;
static void* g_real_ext = nullptr;

static void* (*g_real_session_on_create)(void*) = nullptr;
static void (*g_real_session_on_destroy)(void*) = nullptr;
static int32_t (*g_real_session_on_transact)(void*, uint32_t, const void*, void*) = nullptr;
static int32_t (*g_real_cancel_on_transact)(void*, uint32_t, const void*, void*) = nullptr;
static int32_t (*g_real_ex_on_transact)(void*, uint32_t, const void*, void*) = nullptr;

static void* g_active_session = nullptr;
static volatile int g_fod_active = 0;
static volatile int g_is_enroll = 0;
static volatile int g_touch_thread_started = 0;

struct InputEvent {
    int64_t tv_sec;
    int64_t tv_usec;
    uint16_t type;
    uint16_t code;
    int32_t value;
};

#define EV_SYN 0x00
#define EV_KEY 0x01
#define EV_ABS 0x03
#define BTN_TOUCH 0x14a
#define KEY_GOODIX_FOD 0x00c3
#define ABS_MT_POSITION_X 0x35
#define ABS_MT_POSITION_Y 0x36
#define ABS_MT_TRACKING_ID 0x39

static void send_session_pointer_down(void* session, int32_t x, int32_t y) {
    if (!session || !g_real_session_on_transact) return;
    void* in = AParcel_create();
    void* out = AParcel_create();
    if (in && out) {
        AParcel_writeInt32(in, 0);     // pointerId
        AParcel_writeInt32(in, x);     // x
        AParcel_writeInt32(in, y);     // y
        AParcel_writeFloat(in, 15.0f); // minor
        AParcel_writeFloat(in, 15.0f); // major
        AParcel_setDataPosition(in, 0);
        int32_t st = g_real_session_on_transact(session, 12u /* onPointerDown */, in, out);
        __android_log_print(ANDROID_LOG_INFO, kTag, "onPointerDown(%d, %d) st=%d", x, y, st);
    }
    if (in) AParcel_delete(in);
    if (out) AParcel_delete(out);

    in = AParcel_create();
    out = AParcel_create();
    if (in && out) {
        AParcel_setDataPosition(in, 0);
        int32_t st = g_real_session_on_transact(session, 14u /* onUiReady */, in, out);
        __android_log_print(ANDROID_LOG_INFO, kTag, "onUiReady() st=%d", st);
    }
    if (in) AParcel_delete(in);
    if (out) AParcel_delete(out);
}

static void send_session_pointer_up(void* session) {
    if (!session || !g_real_session_on_transact) return;
    void* in = AParcel_create();
    void* out = AParcel_create();
    if (in && out) {
        AParcel_writeInt32(in, 0); // pointerId
        AParcel_setDataPosition(in, 0);
        int32_t st = g_real_session_on_transact(session, 13u /* onPointerUp */, in, out);
        __android_log_print(ANDROID_LOG_INFO, kTag, "onPointerUp() st=%d", st);
    }
    if (in) AParcel_delete(in);
    if (out) AParcel_delete(out);
}

static void write_proc_str(const char* path, const char* val) {
    int fd = open(path, O_WRONLY);
    if (fd >= 0) {
        write(fd, val, strlen(val));
        close(fd);
    }
}

static void set_hbm_overlay(int on) {
    struct {
        uint16_t sun_family;
        char sun_path[108];
    } addr{};
    int s = socket(1 /* AF_UNIX */, 1 /* SOCK_STREAM */, 0);
    if (s < 0) return;
    addr.sun_family = 1;
    const char* name = "x6871_fod_hbm";
    addr.sun_path[0] = '\0';
    for (int i = 0; name[i]; i++) addr.sun_path[i + 1] = name[i];
    if (connect(s, &addr, (uint32_t)(2 + 1 + 13)) == 0) {
        char ch = on ? '1' : '0';
        write(s, &ch, 1);
    }
    close(s);
}

static int open_touch_device(int32_t* out_max_x, int32_t* out_max_y) {
    char path[32] = "/dev/input/event0";
    char name[64];
    struct {
        int32_t value, minimum, maximum, fuzz, flat, resolution;
    } ax{}, ay{};
    for (int i = 0; i < 16; ++i) {
        if (i < 10) {
            path[16] = (char)('0' + i);
            path[17] = '\0';
        } else {
            path[16] = '1';
            path[17] = (char)('0' + (i - 10));
            path[18] = '\0';
        }
        int fd = open(path, O_RDONLY);
        if (fd < 0) continue;
        for (int k = 0; k < 64; ++k) name[k] = 0;
        if (ioctl(fd, 0x80404506u /* EVIOCGNAME(64) */, name) >= 0) {
            if ((strstr(name, "mtk-tpd") || strstr(name, "goodix_ts")) && !strstr(name, "pen")) {
                *out_max_x = 1080 * 16;
                *out_max_y = 2436 * 16;
                if (ioctl(fd, 0x80184575u /* EVIOCGABS(0x35) */, &ax) == 0 && ax.maximum > 0) {
                    *out_max_x = ax.maximum + 1;
                }
                if (ioctl(fd, 0x80184576u /* EVIOCGABS(0x36) */, &ay) == 0 && ay.maximum > 0) {
                    *out_max_y = ay.maximum + 1;
                }
                __android_log_print(ANDROID_LOG_INFO, kTag, "opened touch %s (%s) max=%dx%d",
                                    path, name, *out_max_x, *out_max_y);
                return fd;
            }
        }
        close(fd);
    }
    return -1;
}

static void* fod_touch_thread(void* arg) {
    (void)arg;
    int32_t max_x = 1080 * 16, max_y = 2436 * 16;
    int fd = -1;
    while (fd < 0) {
        fd = open_touch_device(&max_x, &max_y);
        if (fd < 0) {
            usleep(500000);
        }
    }

    int32_t raw_x = 0, raw_y = 0;
    int finger_down = 0;
    int fod_key_down = 0;
    int fod_sent_down = 0;
    InputEvent ev;

    while (1) {
        long n = read(fd, &ev, sizeof(ev));
        if (n != (long)sizeof(ev)) {
            usleep(10000);
            continue;
        }
        if (ev.type == EV_ABS) {
            if (ev.code == ABS_MT_POSITION_X) raw_x = ev.value;
            else if (ev.code == ABS_MT_POSITION_Y) raw_y = ev.value;
            else if (ev.code == ABS_MT_TRACKING_ID) {
                if (ev.value == -1) finger_down = 0;
                else finger_down = 1;
            }
        } else if (ev.type == EV_KEY && ev.code == KEY_GOODIX_FOD) {
            if (ev.value != 0) {
                raw_x = (int32_t)(((int64_t)540 * max_x) / 1080);
                raw_y = (int32_t)(((int64_t)2190 * max_y) / 2436);
                fod_key_down = 1;
                finger_down = 1;
            } else {
                fod_key_down = 0;
                finger_down = 0;
            }
        } else if (ev.type == EV_KEY && ev.code == BTN_TOUCH) {
            finger_down = (ev.value != 0);
        } else if (ev.type == EV_SYN && ev.code == 0) {
            if (!g_fod_active || !g_active_session) {
                if (fod_sent_down && g_active_session) {
                    set_hbm_overlay(0);
                    send_session_pointer_up(g_active_session);
                }
                fod_sent_down = 0;
                continue;
            }
            int32_t x_px = (int32_t)(((int64_t)raw_x * 1080) / (max_x > 0 ? max_x : 1080));
            int32_t y_px = (int32_t)(((int64_t)raw_y * 2436) / (max_y > 0 ? max_y : 2436));
            int in_fod = fod_key_down || (x_px >= 380 && x_px <= 700 && y_px >= 2030 && y_px <= 2360);
            if ((finger_down || fod_key_down) && in_fod && !fod_sent_down) {
                fod_sent_down = 1;
                // Light the white HBM circle first and wait for SurfaceFlinger composition
                // before notifying the optical sensor, avoiding first-touch dark captures.
                set_hbm_overlay(1);
                usleep(25000);
                send_session_pointer_down(g_active_session, x_px, y_px);
            } else if ((!finger_down && !fod_key_down || !in_fod) && fod_sent_down) {
                fod_sent_down = 0;
                send_session_pointer_up(g_active_session);
                set_hbm_overlay(0);
            }
        }
    }
    return nullptr;
}

static void* hook_session_on_create(void* args) {
    void* res = g_real_session_on_create ? g_real_session_on_create(args) : args;
    return res;
}

static void send_tran_ext_cmd(int32_t cmd, int32_t param) {
    if (!g_real_ext || !g_real_ex_on_transact) {
        __android_log_print(ANDROID_LOG_INFO, kTag, "send_tran_ext_cmd(%d,%d) skipped (ext=%p fn=%p)",
                            cmd, param, g_real_ext, (void*)g_real_ex_on_transact);
        return;
    }
    void* in = AParcel_create();
    void* out = AParcel_create();
    if (in && out) {
        AParcel_writeInt32(in, cmd);
        AParcel_writeInt32(in, param);
        AParcel_setDataPosition(in, 0);
        int32_t st = g_real_ex_on_transact(g_real_ext, 1u /* sendcommand */, in, out);
        __android_log_print(ANDROID_LOG_INFO, kTag, "IExSessionV2::sendcommand(%d, %d) st=%d", cmd, param, st);
    }
    if (in) AParcel_delete(in);
    if (out) AParcel_delete(out);
}

static void deactivate_fod() {
    g_fod_active = 0;
    set_hbm_overlay(0);
    send_tran_ext_cmd(10, 0);
    write_proc_str("/proc/fingerprint_status", "0");
}

static void hook_session_on_destroy(void* userData) {
    deactivate_fod();
    g_active_session = nullptr;
    if (g_real_session_on_destroy) g_real_session_on_destroy(userData);
}

static int32_t hook_cancel_on_transact(void* binder, uint32_t code, const void* in, void* out) {
    if (code == 1u /* cancel */) {
        deactivate_fod();
        __android_log_print(ANDROID_LOG_INFO, kTag, "ICancellationSignal::cancel -> FOD inactive");
    }
    return g_real_cancel_on_transact ? g_real_cancel_on_transact(binder, code, in, out) : -1;
}

static int32_t hook_session_on_transact(void* binder, uint32_t code, const void* in, void* out) {
    g_active_session = binder;
    if (code == 3u || code == 4u || code == 5u || code == 15u || code == 16u) {
        g_is_enroll = (code == 3u || code == 16u) ? 1 : 0;
        g_fod_active = 1;
        write_proc_str("/proc/gesture_function", "fp1");
        write_proc_str("/proc/fingerprint_status", "1");
        send_tran_ext_cmd(10, 1);
        __android_log_print(ANDROID_LOG_INFO, kTag, "ISession FOD active (tx=%u, binder=%p)", code, binder);
    } else if (code == 11u) {
        deactivate_fod();
        g_active_session = nullptr;
    }
    return g_real_session_on_transact ? g_real_session_on_transact(binder, code, in, out) : -1;
}

// ndk::ScopedAStatus has a single AStatus* member and a non-trivial destructor,
// so AAPCS64 returns it indirectly via x8. C++17/20 guaranteed copy elision
// forwards the caller's x8 directly to real_fn without running our dtor.
struct ScopedAStatusABI {
    void* mStatus;
    ScopedAStatusABI() : mStatus(nullptr) {}
    explicit ScopedAStatusABI(void* s) : mStatus(s) {}
    ~ScopedAStatusABI() {}
};

static int32_t g_enroll_total = 0;
using on_acquired_fn_t = ScopedAStatusABI (*)(void*, int32_t, int32_t);
static on_acquired_fn_t g_real_on_acquired = nullptr;

static inline void emit_acquired(void* self, int32_t info, int32_t vendor) {
    if (!g_real_on_acquired) return;
    ScopedAStatusABI st = g_real_on_acquired(self, info, vendor);
    if (st.mStatus) AStatus_delete(st.mStatus);
}

extern "C" __attribute__((visibility("default")))
ScopedAStatusABI _ZN4aidl7android8hardware10biometrics11fingerprint17BpSessionCallback10onAcquiredENS3_12AcquiredInfoEi(
    void* self, int32_t acquiredInfo, int32_t vendorCode) {
    if (!g_real_on_acquired) {
        g_real_on_acquired = (on_acquired_fn_t)dlsym(
            RTLD_NEXT,
            "_ZN4aidl7android8hardware10biometrics11fingerprint17BpSessionCallback10onAcquiredENS3_12AcquiredInfoEi");
    }
    // AIDL AcquiredInfo: GOOD=1, PARTIAL=2, INSUFFICIENT=3, SENSOR_DIRTY=4,
    // TOO_SLOW=5, TOO_FAST=6, VENDOR=7 (FingerprintService maps VENDOR 7 -> legacy 6).
    if (acquiredInfo == 7) {
        if (vendorCode == 20) {
            emit_acquired(self, 7, 10002); // CAPTURE_STARTED -> FingerprintEnrollGuideFrame.startScan
            if (!g_is_enroll) emit_acquired(self, 7, 1004); // UdfpsKeyguardClient.onCaptureStart -> VisualEffect
            return ScopedAStatusABI(AStatus_newOk());
        }
        if (vendorCode == 18) {
            emit_acquired(self, 7, 10003); // CAPTURE_COMPLETED
            return ScopedAStatusABI(AStatus_newOk());
        }
        if (vendorCode == 3) {
            if (g_is_enroll) emit_acquired(self, 7, 10003);
            emit_acquired(self, 7, 1005); // onFingerUp / handleCaptureCompleted
            return ScopedAStatusABI(AStatus_newOk());
        }
        if (vendorCode < 1000) {
            __android_log_print(ANDROID_LOG_INFO, kTag, "BpSessionCallback::onAcquired suppressed vendor=%d", vendorCode);
            return ScopedAStatusABI(AStatus_newOk());
        }
    }
    if (acquiredInfo != 1 && acquiredInfo != 7) {
        __android_log_print(ANDROID_LOG_INFO, kTag, "BpSessionCallback::onAcquired info=%d vendor=%d", acquiredInfo, vendorCode);
    }
    if (g_real_on_acquired) return g_real_on_acquired(self, acquiredInfo, vendorCode);
    return ScopedAStatusABI(AStatus_newOk());
}

extern "C" __attribute__((visibility("default")))
ScopedAStatusABI _ZN4aidl7android8hardware10biometrics11fingerprint17BpSessionCallback7onErrorENS3_5ErrorEi(
    void* self, int32_t error, int32_t vendorCode) {
    using fn_t = ScopedAStatusABI (*)(void*, int32_t, int32_t);
    static fn_t real_fn = nullptr;
    if (!real_fn) real_fn = (fn_t)dlsym(RTLD_NEXT, "_ZN4aidl7android8hardware10biometrics11fingerprint17BpSessionCallback7onErrorENS3_5ErrorEi");
    g_enroll_total = 0;
    deactivate_fod();
    __android_log_print(ANDROID_LOG_INFO, kTag, "BpSessionCallback::onError(%d,%d) -> FOD inactive", error, vendorCode);
    if (real_fn) return real_fn(self, error, vendorCode);
    return ScopedAStatusABI{};
}

extern "C" __attribute__((visibility("default")))
ScopedAStatusABI _ZN4aidl7android8hardware10biometrics11fingerprint17BpSessionCallback20onEnrollmentProgressEii(
    void* self, int32_t enrollmentId, int32_t remaining) {
    using fn_t = ScopedAStatusABI (*)(void*, int32_t, int32_t);
    static fn_t real_fn = nullptr;
    if (!real_fn) real_fn = (fn_t)dlsym(RTLD_NEXT, "_ZN4aidl7android8hardware10biometrics11fingerprint17BpSessionCallback20onEnrollmentProgressEii");
    int32_t out_remaining = remaining;
    if (remaining <= 0) {
        g_enroll_total = 0;
        out_remaining = 0;
        deactivate_fod();
        __android_log_print(ANDROID_LOG_INFO, kTag, "BpSessionCallback::onEnrollmentProgress(remaining=0) -> FOD inactive");
    } else {
        if (g_enroll_total == 0 || remaining >= g_enroll_total) {
            g_enroll_total = remaining + 1;
        }
        out_remaining = (remaining * 100) / g_enroll_total;
        if (out_remaining <= 0) out_remaining = 1;
        if (out_remaining > 99) out_remaining = 99;
        __android_log_print(ANDROID_LOG_INFO, kTag, "BpSessionCallback::onEnrollmentProgress raw=%d/%d -> scaled=%d",
                            remaining, g_enroll_total, out_remaining);
    }
    if (real_fn) return real_fn(self, enrollmentId, out_remaining);
    return ScopedAStatusABI{};
}

extern "C" __attribute__((visibility("default")))
ScopedAStatusABI _ZN4aidl7android8hardware10biometrics11fingerprint17BpSessionCallback25onAuthenticationSucceededEiRKNS1_9keymaster17HardwareAuthTokenE(
    void* self, int32_t enrollmentId, const void* hat) {
    using fn_t = ScopedAStatusABI (*)(void*, int32_t, const void*);
    static fn_t real_fn = nullptr;
    if (!real_fn) real_fn = (fn_t)dlsym(RTLD_NEXT, "_ZN4aidl7android8hardware10biometrics11fingerprint17BpSessionCallback25onAuthenticationSucceededEiRKNS1_9keymaster17HardwareAuthTokenE");
    deactivate_fod();
    __android_log_print(ANDROID_LOG_INFO, kTag, "BpSessionCallback::onAuthenticationSucceeded(%d) -> FOD inactive", enrollmentId);
    if (real_fn) return real_fn(self, enrollmentId, hat);
    return ScopedAStatusABI{};
}

extern "C" __attribute__((visibility("default")))
ScopedAStatusABI _ZN4aidl7android8hardware10biometrics11fingerprint17BpSessionCallback15onSessionClosedEv(void* self) {
    using fn_t = ScopedAStatusABI (*)(void*);
    static fn_t real_fn = nullptr;
    if (!real_fn) real_fn = (fn_t)dlsym(RTLD_NEXT, "_ZN4aidl7android8hardware10biometrics11fingerprint17BpSessionCallback15onSessionClosedEv");
    g_enroll_total = 0;
    deactivate_fod();
    if (real_fn) return real_fn(self);
    return ScopedAStatusABI{};
}

extern "C" __attribute__((visibility("default")))
int32_t _ZNK4aidl7android8hardware10biometrics11fingerprint11SensorProps13writeToParcelEP7AParcel(
    void* self, void* parcel) {
    using fn_t = int32_t (*)(void*, void*);
    static fn_t real_fn = nullptr;
    if (!real_fn) real_fn = (fn_t)dlsym(RTLD_NEXT, "_ZNK4aidl7android8hardware10biometrics11fingerprint11SensorProps13writeToParcelEP7AParcel");
    if (self) {
        uint8_t* sensor_type = reinterpret_cast<uint8_t*>(reinterpret_cast<char*>(self) + 0x28);
        if (*sensor_type != 3) {
            __android_log_print(ANDROID_LOG_INFO, kTag, "SensorProps::writeToParcel: overriding sensorType %u -> 3 (UNDER_DISPLAY_OPTICAL)", *sensor_type);
            *sensor_type = 3;
        }
    }
    return real_fn ? real_fn(self, parcel) : -1;
}

extern "C" __attribute__((visibility("default")))
int32_t _ZNK4aidl7android8hardware10biometrics11fingerprint14SensorLocation13writeToParcelEP7AParcel(
    void* self, void* parcel) {
    using fn_t = int32_t (*)(void*, void*);
    static fn_t real_fn = nullptr;
    if (!real_fn) real_fn = (fn_t)dlsym(RTLD_NEXT, "_ZNK4aidl7android8hardware10biometrics11fingerprint14SensorLocation13writeToParcelEP7AParcel");
    if (self) {
        int32_t* loc_x = reinterpret_cast<int32_t*>(reinterpret_cast<char*>(self) + 0x04);
        int32_t* loc_y = reinterpret_cast<int32_t*>(reinterpret_cast<char*>(self) + 0x08);
        int32_t* loc_r = reinterpret_cast<int32_t*>(reinterpret_cast<char*>(self) + 0x0c);
        if (*loc_x == 0 && *loc_y == 0) {
            *loc_x = 540;
            *loc_y = 2190;
            *loc_r = 96;
            __android_log_print(ANDROID_LOG_INFO, kTag, "SensorLocation::writeToParcel: overriding (0,0,0) -> (540,2190,96)");
        }
    }
    return real_fn ? real_fn(self, parcel) : -1;
}

extern "C" __attribute__((visibility("default")))
void* AIBinder_Class_define(const char* interfaceDescriptor,
                            void* (*onCreate)(void* args),
                            void (*onDestroy)(void* userData),
                            int32_t (*onTransact)(void* binder, uint32_t code, const void* in, void* out)) {
    using fn_t = void* (*)(const char*, void* (*)(void*), void (*)(void*), int32_t (*)(void*, uint32_t, const void*, void*));
    static fn_t real_fn = nullptr;
    if (!real_fn) real_fn = (fn_t)dlsym(RTLD_NEXT, "AIBinder_Class_define");

    if (interfaceDescriptor && strcmp(interfaceDescriptor, kExSessionDesc) == 0) {
        g_real_ex_on_transact = onTransact;
        __android_log_print(ANDROID_LOG_INFO, kTag, "captured IExSessionV2 onTransact=%p", (void*)onTransact);
    }
    if (interfaceDescriptor && strcmp(interfaceDescriptor, kCancelDesc) == 0) {
        g_real_cancel_on_transact = onTransact;
        __android_log_print(ANDROID_LOG_INFO, kTag, "hooked ICancellationSignal AIBinder_Class");
        return real_fn ? real_fn(interfaceDescriptor, onCreate, onDestroy, hook_cancel_on_transact) : nullptr;
    }
    if (interfaceDescriptor && strcmp(interfaceDescriptor, kSessionDesc) == 0) {
        g_real_session_on_create = onCreate;
        g_real_session_on_destroy = onDestroy;
        g_real_session_on_transact = onTransact;
        if (__sync_bool_compare_and_swap(&g_touch_thread_started, 0, 1)) {
            unsigned long tid = 0;
            if (pthread_create(&tid, nullptr, fod_touch_thread, nullptr) == 0) {
                pthread_detach(tid);
            }
        }
        __android_log_print(ANDROID_LOG_INFO, kTag, "hooked ISession AIBinder_Class");
        return real_fn ? real_fn(interfaceDescriptor, hook_session_on_create, hook_session_on_destroy, hook_session_on_transact) : nullptr;
    }
    return real_fn ? real_fn(interfaceDescriptor, onCreate, onDestroy, onTransact) : nullptr;
}

static void* on_create_noop(void* args) { return args; }
static void on_destroy_noop(void* userData) { (void)userData; }

static int32_t on_seh_fp_transact(void* binder, uint32_t code, const void* in, void* out) {
    (void)binder;
    if (code == 16777215u) {
        AParcel_writeInt32(out, 0);
        AParcel_writeInt32(out, 1);
        return 0;
    }
    if (code == 16777214u) {
        AParcel_writeInt32(out, 0);
        AParcel_writeString(out, "notfrozen", 9);
        return 0;
    }
    if (code == 1u /* sehRequest */) {
        int32_t sensor_id = 0, cmd = 0, param = 0;
        AParcel_readInt32(in, &sensor_id);
        AParcel_readInt32(in, &cmd);
        AParcel_readInt32(in, &param);
        int32_t ret_val = 0;
        const int8_t* out_data = nullptr;
        int32_t out_len = -1;
        if (cmd == 6) {
            ret_val = 100040; // STATUS_OK for semGetSensorStatus
        } else if (cmd == 30 || cmd == 32) {
            static const char kOptCfg[] = "313,0,525,00ff00,00ff00";
            ret_val = (int32_t)(sizeof(kOptCfg) - 1);
            out_data = (const int8_t*)kOptCfg;
            out_len = ret_val;
        }
        __android_log_print(ANDROID_LOG_INFO, kTag,
                            "sehRequest(sensor=%d, cmd=%d, param=%d) -> ret=%d",
                            sensor_id, cmd, param, ret_val);
        AParcel_writeInt32(out, 0);
        AParcel_writeInt32(out, 1);
        AParcel_writeInt32(out, 12);
        AParcel_writeInt32(out, ret_val);
        AParcel_writeByteArray(out, out_data, out_len);
        return 0;
    }
    __android_log_print(ANDROID_LOG_INFO, kTag, "ISehFingerprint unhandled tx=%u", code);
    AParcel_writeInt32(out, 0);
    return 0;
}

static void patch_bp_session_callback_vtable() {
    static bool patched = false;
    if (patched) return;
    patched = true;
    void** vt = (void**)dlsym(
        RTLD_DEFAULT,
        "_ZTVN4aidl7android8hardware10biometrics11fingerprint17BpSessionCallbackE");
    void* hook_fn = (void*)&_ZN4aidl7android8hardware10biometrics11fingerprint17BpSessionCallback10onAcquiredENS3_12AcquiredInfoEi;
    if (!vt) {
        __android_log_print(ANDROID_LOG_WARN, kTag, "BpSessionCallback vtable not found");
        return;
    }
    void* cur_acq = vt[10];
    void* cur_prog = vt[12];
    __android_log_print(ANDROID_LOG_INFO, kTag,
                        "BpSessionCallback vt=%p slot[10]=%p (hook=%p) slot[12]=%p",
                        vt, cur_acq, hook_fn, cur_prog);
    if (cur_acq != hook_fn) {
        if (!g_real_on_acquired) g_real_on_acquired = (on_acquired_fn_t)cur_acq;
        uintptr_t page = ((uintptr_t)&vt[10]) & ~(uintptr_t)0xfff;
        if (mprotect((void*)page, 4096, 3 /* PROT_READ|PROT_WRITE */) == 0) {
            vt[10] = hook_fn;
            mprotect((void*)page, 4096, 1 /* PROT_READ */);
            __android_log_print(ANDROID_LOG_INFO, kTag, "patched BpSessionCallback::onAcquired vtable slot[10]");
        } else {
            __android_log_print(ANDROID_LOG_WARN, kTag, "mprotect failed for BpSessionCallback vtable");
        }
    }
}

static void attach_seh_fp(void* binder, const char* instance) {
    if (!binder || !instance || !strstr(instance, "android.hardware.biometrics.fingerprint.IFingerprint")) {
        return;
    }
    patch_bp_session_callback_vtable();
    using fn_ext_t = int32_t (*)(void*, void*);
    static fn_ext_t real_set_ext = nullptr;
    if (!real_set_ext) real_set_ext = (fn_ext_t)dlsym(RTLD_NEXT, "AIBinder_setExtension");

    if (!g_seh_fp_cls) {
        using fn_def_t = void* (*)(const char*, void* (*)(void*), void (*)(void*), int32_t (*)(void*, uint32_t, const void*, void*));
        static fn_def_t real_def = nullptr;
        if (!real_def) real_def = (fn_def_t)dlsym(RTLD_NEXT, "AIBinder_Class_define");
        g_seh_fp_cls = real_def ? real_def(kSehFpDesc, on_create_noop, on_destroy_noop, on_seh_fp_transact) : nullptr;
    }
    void* seh_fp = AIBinder_new(g_seh_fp_cls, nullptr);
    AIBinder_markVintfStability(seh_fp);
    int32_t rc = real_set_ext ? real_set_ext(binder, seh_fp) : -1;
    __android_log_print(ANDROID_LOG_INFO, kTag, "attached ISehFingerprint ext to %s rc=%d (orig_ext=%p)",
                        instance, rc, g_real_ext);
    AIBinder_decStrong(seh_fp);
}

extern "C" __attribute__((visibility("default")))
int32_t AIBinder_setExtension(void* binder, void* ext) {
    if (ext) {
        g_real_ext = ext;
        AIBinder_incStrong(g_real_ext);
    }
    __android_log_print(ANDROID_LOG_INFO, kTag, "captured stock extension binder=%p ext=%p", binder, ext);
    return 0;
}

extern "C" __attribute__((visibility("default")))
int32_t AServiceManager_addService(void* binder, const char* instance) {
    using fn_t = int32_t (*)(void*, const char*);
    static fn_t real_fn = nullptr;
    if (!real_fn) real_fn = (fn_t)dlsym(RTLD_NEXT, "AServiceManager_addService");
    attach_seh_fp(binder, instance);
    return real_fn ? real_fn(binder, instance) : -1;
}

extern "C" __attribute__((visibility("default")))
int32_t AServiceManager_registerLazyService(void* binder, const char* instance) {
    using fn_t = int32_t (*)(void*, const char*);
    static fn_t real_fn = nullptr;
    if (!real_fn) real_fn = (fn_t)dlsym(RTLD_NEXT, "AServiceManager_registerLazyService");
    attach_seh_fp(binder, instance);
    return real_fn ? real_fn(binder, instance) : -1;
}
