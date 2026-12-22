#include <stdint.h>
#include <stddef.h>
#include <string.h>

extern "C" {
void* dlsym(void* handle, const char* symbol);
void* dlvsym(void* handle, const char* symbol, const char* version);
int __android_log_print(int prio, const char* tag, const char* fmt, ...);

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
long lseek(int fd, long offset, int whence);
int close(int fd);
void* AIBinder_getUserData(void* binder);

int32_t AParcel_readInt32(const void* parcel, int32_t* value);
int32_t AParcel_readInt64(const void* parcel, int64_t* value);
int32_t AParcel_writeInt32(void* parcel, int32_t value);
int32_t AParcel_writeInt64(void* parcel, int64_t value);
int32_t AParcel_writeBool(void* parcel, bool value);
int32_t AParcel_writeString(void* parcel, const char* str, int32_t length);
int32_t AParcel_writeByteArray(void* parcel, const int8_t* arrayData, int32_t length);
int32_t AParcel_readStrongBinder(const void* parcel, void** binder);
int32_t AParcel_writeStrongBinder(void* parcel, void* binder);
void AParcel_delete(void* parcel);

int32_t AServiceManager_addService(void* binder, const char* instance);
int32_t AServiceManager_registerLazyService(void* binder, const char* instance);
int __system_property_get(const char* name, char* value);
int property_get(const char* key, char* value, const char* default_value);
void* fopen(const char* path, const char* mode);
void* fdopen(int fd, const char* mode);
int open(const char* path, int flags, ...);
int pipe2(int pipefd[2], int flags);
long write(int fd, const void* buf, size_t count);
int close(int fd);
void* malloc(size_t size);
void free(void* ptr);
}

#define RTLD_NEXT ((void*)-1L)
#define ANDROID_LOG_INFO 4
#define ANDROID_LOG_ERROR 6

static const char* kTag = "SEH_FACE_SHIM";
static void* get_real_dlsym_early(void) {
    return dlvsym(RTLD_NEXT, "dlsym", nullptr);
}

static int32_t real_AIBinder_transact(void* binder, uint32_t code, void** in, void** out, uint32_t flags) {
    using fn_t = int32_t (*)(void*, uint32_t, void**, void**, uint32_t);
    static fn_t real_fn = nullptr;
    if (!real_fn) {
        using fn_dlsym_t = void* (*)(void*, const char*);
        fn_dlsym_t rd = (fn_dlsym_t)get_real_dlsym_early();
        real_fn = rd ? (fn_t)rd(RTLD_NEXT, "AIBinder_transact") : nullptr;
    }
    return real_fn ? real_fn(binder, code, in, out, flags) : -1;
}

static int has_real_enrolled_face(void) {
    using fn_open_t = int (*)(const char*, int, ...);
    static fn_open_t real_open = nullptr;
    if (!real_open) {
        using fn_dlsym_t = void* (*)(void*, const char*);
        fn_dlsym_t rd = (fn_dlsym_t)get_real_dlsym_early();
        real_open = rd ? (fn_open_t)rd(RTLD_NEXT, "open") : nullptr;
    }
    if (!real_open) return 1;
    int fd = real_open("/data/vendor_de/0/facedata/faceIdEnroll.yuv", 0);
    if (fd < 0) return 0;
    long sz = lseek(fd, 0, 2 /* SEEK_END */);
    close(fd);
    return sz > 0 ? 1 : 0;
}

static const char* kSehFaceDesc = "vendor.samsung.hardware.biometrics.face.ISehFace";
static const char* kSehSessionDesc = "vendor.samsung.hardware.biometrics.face.ISehSession";
static const char* kCancelDesc = "android.hardware.biometrics.common.ICancellationSignal";

using fn_class_define_t = void* (*)(const char*, void* (*)(void*), void (*)(void*), int32_t (*)(void*, uint32_t, const void*, void*));
using fn_on_destroy_t = void (*)(void*);
using fn_on_transact_t = int32_t (*)(void*, uint32_t, const void*, void*);
static fn_on_destroy_t g_real_common_cancel_destroy = nullptr;
static fn_on_transact_t g_real_common_cancel_transact = nullptr;
static void* g_canceled_keys[32] = {};

static int mark_key_canceled(void* k) {
    if (!k) return 1;
    for (int i = 0; i < 32; i++) {
        if (__atomic_load_n(&g_canceled_keys[i], __ATOMIC_ACQUIRE) == k) {
            return 0;
        }
    }
    for (int i = 0; i < 32; i++) {
        void* expected = nullptr;
        if (__atomic_compare_exchange_n(&g_canceled_keys[i], &expected, k, false, __ATOMIC_ACQ_REL, __ATOMIC_RELAXED)) {
            return 1;
        }
    }
    return 1;
}

static void clear_key_canceled(void* k) {
    if (!k) return;
    for (int i = 0; i < 32; i++) {
        void* expected = k;
        __atomic_compare_exchange_n(&g_canceled_keys[i], &expected, nullptr, false, __ATOMIC_ACQ_REL, __ATOMIC_RELAXED);
    }
}

static void hook_common_cancel_destroy(void* userData) {
    clear_key_canceled(userData);
    if (g_real_common_cancel_destroy) g_real_common_cancel_destroy(userData);
}

static int32_t hook_common_cancel_transact(void* binder, uint32_t code, const void* in, void* out) {
    if (code == 1u /* cancel */) {
        void* ud = AIBinder_getUserData(binder);
        void* key = ud ? ud : binder;
        if (!mark_key_canceled(key)) {
            __android_log_print(ANDROID_LOG_INFO, kTag, "suppressed duplicate ICancellationSignal::cancel(%p)", key);
            AParcel_writeInt32(out, 0);
            return 0;
        }
    }
    return g_real_common_cancel_transact ? g_real_common_cancel_transact(binder, code, in, out) : 0;
}

static int32_t on_cancel_transact(void* binder, uint32_t code, const void* in, void* out);

extern "C" __attribute__((visibility("default")))
void* AIBinder_Class_define(const char* interfaceDescriptor,
                            void* (*onCreate)(void*),
                            void (*onDestroy)(void*),
                            int32_t (*onTransact)(void*, uint32_t, const void*, void*)) {
    static fn_class_define_t real_fn = nullptr;
    if (!real_fn) {
        using fn_dlsym_t = void* (*)(void*, const char*);
        fn_dlsym_t rd = (fn_dlsym_t)dlvsym(RTLD_NEXT, "dlsym", nullptr);
        real_fn = rd ? (fn_class_define_t)rd(RTLD_NEXT, "AIBinder_Class_define") : nullptr;
    }
    if (interfaceDescriptor && strcmp(interfaceDescriptor, kCancelDesc) == 0 &&
        onTransact != hook_common_cancel_transact && onTransact != on_cancel_transact) {
        g_real_common_cancel_destroy = onDestroy;
        g_real_common_cancel_transact = onTransact;
        __android_log_print(ANDROID_LOG_INFO, kTag, "hooked stock ICancellationSignal AIBinder_Class");
        return real_fn ? real_fn(interfaceDescriptor, onCreate, hook_common_cancel_destroy, hook_common_cancel_transact) : nullptr;
    }
    return real_fn ? real_fn(interfaceDescriptor, onCreate, onDestroy, onTransact) : nullptr;
}

static void* g_real_iface = nullptr;
static void* g_seh_face_cls = nullptr;
static void* g_seh_session_cls = nullptr;
static void* g_cancel_cls = nullptr;

struct CancelWrapper {
    void* real_cancel;
    volatile int canceled;
};

static void on_destroy_cancel(void* userData) {
    CancelWrapper* w = (CancelWrapper*)userData;
    if (w) {
        if (w->real_cancel) AIBinder_decStrong(w->real_cancel);
        free(w);
    }
}

static int32_t on_cancel_transact(void* binder, uint32_t code, const void* in, void* out) {
    (void)in;
    CancelWrapper* w = (CancelWrapper*)AIBinder_getUserData(binder);
    if (code == 16777215u) {
        AParcel_writeInt32(out, 0);
        AParcel_writeInt32(out, 4);
        return 0;
    }
    if (code == 16777214u) {
        AParcel_writeInt32(out, 0);
        AParcel_writeString(out, "notfrozen", 9);
        return 0;
    }
    if (code == 1u /* cancel */) {
        if (w && w->real_cancel && __sync_bool_compare_and_swap(&w->canceled, 0, 1)) {
            void* rin = nullptr;
            void* rout = nullptr;
            if (AIBinder_prepareTransaction(w->real_cancel, &rin) == 0) {
                real_AIBinder_transact(w->real_cancel, 1u, &rin, &rout, 0);
                if (rout) AParcel_delete(rout);
            }
        }
        AParcel_writeInt32(out, 0);
        return 0;
    }
    AParcel_writeInt32(out, 0);
    return 0;
}

static void* on_create_passthrough(void* args) { return args; }

static void on_destroy_session(void* userData) {
    if (userData) {
        AIBinder_decStrong(userData);
    }
}

static void on_destroy_noop(void* userData) { (void)userData; }

static int32_t on_seh_session_transact(void* binder, uint32_t code, const void* in, void* out) {
    (void)in;
    void* real_session = AIBinder_getUserData(binder);
    switch (code) {
        case 16777215u: { // getInterfaceVersion
            AParcel_writeInt32(out, 0);
            AParcel_writeInt32(out, 1);
            return 0;
        }
        case 16777214u: { // getInterfaceHash
            AParcel_writeInt32(out, 0);
            AParcel_writeString(out, "notfrozen", 9);
            return 0;
        }
        case 1u:  // authenticate(long opId, int secMode, byte[] fido)
        case 13u: // authenticateWithNativeHandle
        case 16u: // authenticateWithSurface
        {
            int64_t op_id = 0;
            AParcel_readInt64(in, &op_id);
            if (!real_session) {
                AParcel_writeInt32(out, -32);
                return 0;
            }
            void* rin = nullptr;
            void* rout = nullptr;
            int32_t st = AIBinder_prepareTransaction(real_session, &rin);
            if (st == 0) {
                AParcel_writeInt64(rin, op_id);
                st = real_AIBinder_transact(real_session, 5u /* ISession::authenticate */, &rin, &rout, 0);
            }
            if (st != 0 || !rout) {
                __android_log_print(ANDROID_LOG_ERROR, kTag, "ISession::authenticate failed st=%d", st);
                if (rout) AParcel_delete(rout);
                AParcel_writeInt32(out, st != 0 ? st : -1);
                return 0;
            }
            int32_t aidl_st = 0;
            AParcel_readInt32(rout, &aidl_st);
            void* cancel_sig = nullptr;
            if (aidl_st == 0) {
                AParcel_readStrongBinder(rout, &cancel_sig);
            }
            AParcel_delete(rout);
            __android_log_print(ANDROID_LOG_INFO, kTag,
                                "ISehSession::authenticate(tx=%u, opId=%lld) -> aidl_st=%d cancel=%p",
                                code, (long long)op_id, aidl_st, cancel_sig);
            AParcel_writeInt32(out, aidl_st);
            if (aidl_st == 0) {
                void* wrapped = nullptr;
                if (cancel_sig) {
                    if (!g_cancel_cls) {
                        g_cancel_cls = AIBinder_Class_define(
                            kCancelDesc, on_create_passthrough, on_destroy_cancel, on_cancel_transact);
                    }
                    CancelWrapper* w = (CancelWrapper*)malloc(sizeof(CancelWrapper));
                    if (w) {
                        w->real_cancel = cancel_sig; // takes ownership of cancel_sig ref
                        w->canceled = 0;
                        wrapped = AIBinder_new(g_cancel_cls, w);
                        if (wrapped) AIBinder_markVintfStability(wrapped);
                    }
                }
                if (wrapped) {
                    AParcel_writeStrongBinder(out, wrapped);
                    AIBinder_decStrong(wrapped);
                } else {
                    AParcel_writeStrongBinder(out, cancel_sig);
                    if (cancel_sig) AIBinder_decStrong(cancel_sig);
                }
            } else if (cancel_sig) {
                AIBinder_decStrong(cancel_sig);
            }
            return 0;
        }
        case 2u: { // getWrappedData() -> byte[]
            AParcel_writeInt32(out, 0);
            AParcel_writeByteArray(out, nullptr, -1);
            return 0;
        }
        case 3u:  // loadTA() -> int
        case 4u:  // unloadTA() -> int
        case 6u:  // pause() -> int
        case 7u:  // resume() -> int
        case 10u: // setFaceTag(byte[]) -> int
        case 11u: // setRotation(int) -> int
        {
            AParcel_writeInt32(out, 0);
            AParcel_writeInt32(out, 0);
            return 0;
        }
        case 5u: { // isTAUnloaded() -> bool
            AParcel_writeInt32(out, 0);
            AParcel_writeBool(out, false);
            return 0;
        }
        case 9u: { // getFaceTag() -> SehFaceTag (nullable)
            AParcel_writeInt32(out, 0);
            AParcel_writeInt32(out, 0);
            return 0;
        }
        case 12u: { // close() -> void
            if (real_session) {
                void* rin = nullptr;
                void* rout = nullptr;
                if (AIBinder_prepareTransaction(real_session, &rin) == 0) {
                    real_AIBinder_transact(real_session, 11u /* ISession::close */, &rin, &rout, 0);
                    if (rout) AParcel_delete(rout);
                }
            }
            AParcel_writeInt32(out, 0);
            return 0;
        }
        case 14u: { // getWrappedDataFromMemory() -> Ashmem (nullable)
            AParcel_writeInt32(out, 0);
            AParcel_writeInt32(out, 0);
            return 0;
        }
        case 15u: { // getTaInfo() -> String
            AParcel_writeInt32(out, 0);
            AParcel_writeString(out, "mt6895-stock", 12);
            return 0;
        }
        default: {
            __android_log_print(ANDROID_LOG_INFO, kTag, "ISehSession unhandled tx=%u", code);
            AParcel_writeInt32(out, 0);
            return 0;
        }
    }
}

static int32_t on_seh_face_transact(void* binder, uint32_t code, const void* in, void* out) {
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
    if (code == 2u /* createSession */) {
        int32_t sensor_id = 0;
        int32_t user_id = 0;
        void* cb = nullptr;
        AParcel_readInt32(in, &sensor_id);
        AParcel_readInt32(in, &user_id);
        AParcel_readStrongBinder(in, &cb);

        if (!g_real_iface) {
            if (cb) AIBinder_decStrong(cb);
            AParcel_writeInt32(out, -32);
            return 0;
        }

        void* rin = nullptr;
        void* rout = nullptr;
        int32_t st = AIBinder_prepareTransaction(g_real_iface, &rin);
        if (st == 0) {
            AParcel_writeInt32(rin, sensor_id);
            AParcel_writeInt32(rin, user_id);
            AParcel_writeStrongBinder(rin, cb);
            st = real_AIBinder_transact(g_real_iface, 2u /* IFace::createSession */, &rin, &rout, 0);
        }
        if (cb) AIBinder_decStrong(cb);

        if (st != 0 || !rout) {
            __android_log_print(ANDROID_LOG_ERROR, kTag, "IFace::createSession failed st=%d", st);
            if (rout) AParcel_delete(rout);
            AParcel_writeInt32(out, st != 0 ? st : -1);
            return 0;
        }

        int32_t aidl_st = 0;
        AParcel_readInt32(rout, &aidl_st);
        if (aidl_st != 0) {
            __android_log_print(ANDROID_LOG_ERROR, kTag, "IFace::createSession aidl_st=%d", aidl_st);
            AParcel_delete(rout);
            AParcel_writeInt32(out, aidl_st);
            return 0;
        }

        void* real_session = nullptr;
        AParcel_readStrongBinder(rout, &real_session);
        AParcel_delete(rout);

        if (!real_session) {
            AParcel_writeInt32(out, -1);
            return 0;
        }

        void* seh_session = AIBinder_new(g_seh_session_cls, real_session);
        AIBinder_markVintfStability(seh_session);
        int32_t ext_rc = AIBinder_setExtension(seh_session, real_session);
        __android_log_print(ANDROID_LOG_INFO, kTag,
                            "createSession(sensor=%d, user=%d) -> real=%p seh=%p ext_rc=%d",
                            sensor_id, user_id, real_session, seh_session, ext_rc);

        AParcel_writeInt32(out, 0);
        AParcel_writeStrongBinder(out, seh_session);
        AIBinder_decStrong(seh_session);
        return 0;
    }

    __android_log_print(ANDROID_LOG_INFO, kTag, "ISehFace unhandled tx=%u", code);
    AParcel_writeInt32(out, 0);
    return 0;
}

static void maybe_attach_seh_face(void* binder, const char* instance) {
    if (binder && instance && strstr(instance, "android.hardware.biometrics.face.IFace")) {
        g_real_iface = binder;
        AIBinder_incStrong(g_real_iface);
        if (!g_seh_face_cls) {
            g_seh_face_cls = AIBinder_Class_define(kSehFaceDesc, on_create_passthrough, on_destroy_noop, on_seh_face_transact);
        }
        if (!g_seh_session_cls) {
            g_seh_session_cls = AIBinder_Class_define(kSehSessionDesc, on_create_passthrough, on_destroy_session, on_seh_session_transact);
        }
        void* seh_face = AIBinder_new(g_seh_face_cls, nullptr);
        AIBinder_markVintfStability(seh_face);
        int32_t ext_rc = AIBinder_setExtension(binder, seh_face);
        __android_log_print(ANDROID_LOG_INFO, kTag, "attached ISehFace ext to %s ext_rc=%d", instance, ext_rc);
        AIBinder_decStrong(seh_face);
    }
}

static void* get_real_dlsym(void) {
    return dlvsym(RTLD_NEXT, "dlsym", nullptr);
}

extern "C" __attribute__((visibility("default")))
void* dlsym(void* handle, const char* symbol) {
    using fn_dlsym_t = void* (*)(void*, const char*);
    static fn_dlsym_t real_dlsym = nullptr;
    if (!real_dlsym) real_dlsym = (fn_dlsym_t)get_real_dlsym();
    if (handle != RTLD_NEXT && symbol) {
        if (strcmp(symbol, "__system_property_get") == 0) {
            return (void*)&__system_property_get;
        }
        if (strcmp(symbol, "property_get") == 0) {
            return (void*)&property_get;
        }
    }
    return real_dlsym ? real_dlsym(handle, symbol) : nullptr;
}

static int make_fake_cmdline_fd(void) {
    int pfd[2] = {-1, -1};
    if (pipe2(pfd, 02000000 /* O_CLOEXEC */) == 0) {
        static const char kCmd[] = "/vendor/bin/hw/android.hardware.biometrics.face-service\0default\0";
        write(pfd[1], kCmd, sizeof(kCmd) - 1);
        close(pfd[1]);
        return pfd[0];
    }
    return -1;
}

extern "C" __attribute__((visibility("default")))
void* fopen(const char* path, const char* mode) {
    using fn_t = void* (*)(const char*, const char*);
    static fn_t real_fn = nullptr;
    if (!real_fn) {
        using fn_dlsym_t = void* (*)(void*, const char*);
        fn_dlsym_t rd = (fn_dlsym_t)get_real_dlsym();
        real_fn = rd ? (fn_t)rd(RTLD_NEXT, "fopen") : nullptr;
    }
    if (path && strcmp(path, "/proc/self/cmdline") == 0) {
        int fd = make_fake_cmdline_fd();
        if (fd >= 0) {
            void* f = fdopen(fd, mode ? mode : "r");
            if (f) {
                return f;
            }
            close(fd);
        }
    }
    return real_fn ? real_fn(path, mode) : nullptr;
}

extern "C" __attribute__((visibility("default")))
int open(const char* path, int flags, ...) {
    using fn_t = int (*)(const char*, int, int);
    static fn_t real_fn = nullptr;
    if (!real_fn) {
        using fn_dlsym_t = void* (*)(void*, const char*);
        fn_dlsym_t rd = (fn_dlsym_t)get_real_dlsym();
        real_fn = rd ? (fn_t)rd(RTLD_NEXT, "open") : nullptr;
    }
    if (path && strcmp(path, "/proc/self/cmdline") == 0) {
        int fd = make_fake_cmdline_fd();
        if (fd >= 0) {
            return fd;
        }
    }
    int mode = 0;
    if (flags & 0100 /* O_CREAT */) {
        __builtin_va_list ap;
        __builtin_va_start(ap, flags);
        mode = __builtin_va_arg(ap, int);
        __builtin_va_end(ap);
    }
    return real_fn ? real_fn(path, flags, mode) : -1;
}

extern "C" __attribute__((visibility("default")))
int32_t AServiceManager_addService(void* binder, const char* instance) {
    using fn_add_t = int32_t (*)(void*, const char*);
    static fn_add_t real_add = nullptr;
    if (!real_add) {
        using fn_dlsym_t = void* (*)(void*, const char*);
        fn_dlsym_t rd = (fn_dlsym_t)get_real_dlsym();
        real_add = rd ? (fn_add_t)rd(RTLD_NEXT, "AServiceManager_addService") : nullptr;
    }
    maybe_attach_seh_face(binder, instance);
    return real_add ? real_add(binder, instance) : -1;
}

static int spoof_stock_prop(const char* name, char* value) {
    if (!name || !value) return -1;
    const char* repl = nullptr;
    if (strstr(name, "ro.product.") && strstr(name, ".brand")) repl = "Infinix";
    else if (strstr(name, "ro.product.brand")) repl = "Infinix";
    else if (strstr(name, "ro.product.") && strstr(name, ".manufacturer")) repl = "INFINIX";
    else if (strstr(name, "ro.product.manufacturer")) repl = "INFINIX";
    else if (strstr(name, "ro.product.") && strstr(name, ".model")) repl = "Infinix X6871";
    else if (strstr(name, "ro.product.model")) repl = "Infinix X6871";
    else if (strstr(name, "ro.product.") && strstr(name, ".device")) repl = "Infinix-X6871";
    else if (strstr(name, "ro.product.device")) repl = "Infinix-X6871";
    else if (strstr(name, "ro.product.") && strstr(name, ".name")) repl = "X6871";
    else if (strstr(name, "ro.product.name")) repl = "X6871";
    else if (strstr(name, "ro.product.board")) repl = "mt6895";
    if (!repl) return -1;
    int i = 0;
    while (repl[i] && i < 91) {
        value[i] = repl[i];
        i++;
    }
    value[i] = '\0';
    return i;
}

static __thread int tls_in_prop = 0;

extern "C" __attribute__((visibility("default")))
int __system_property_get(const char* name, char* value) {
    using fn_t = int (*)(const char*, char*);
    static fn_t real_fn = nullptr;
    if (!real_fn) {
        using fn_dlsym_t = void* (*)(void*, const char*);
        fn_dlsym_t rd = (fn_dlsym_t)get_real_dlsym();
        real_fn = rd ? (fn_t)rd(RTLD_NEXT, "__system_property_get") : nullptr;
    }
    if (tls_in_prop) {
        return real_fn ? real_fn(name, value) : 0;
    }
    tls_in_prop = 1;
    int s = spoof_stock_prop(name, value);
    if (s >= 0) {
        __android_log_print(ANDROID_LOG_INFO, kTag, "spoof __system_property_get(%s) -> %s", name, value);
        tls_in_prop = 0;
        return s;
    }
    int rc = real_fn ? real_fn(name, value) : 0;
    if (name && strstr(name, "ro.product")) {
        __android_log_print(ANDROID_LOG_INFO, kTag, "pass __system_property_get(%s) -> %s", name, value ? value : "");
    }
    tls_in_prop = 0;
    return rc;
}

extern "C" __attribute__((visibility("default")))
int property_get(const char* key, char* value, const char* default_value) {
    using fn_t = int (*)(const char*, char*, const char*);
    static fn_t real_fn = nullptr;
    if (!real_fn) {
        using fn_dlsym_t = void* (*)(void*, const char*);
        fn_dlsym_t rd = (fn_dlsym_t)get_real_dlsym();
        real_fn = rd ? (fn_t)rd(RTLD_NEXT, "property_get") : nullptr;
    }
    if (tls_in_prop) {
        return real_fn ? real_fn(key, value, default_value) : 0;
    }
    tls_in_prop = 1;
    int s = spoof_stock_prop(key, value);
    if (s >= 0) {
        __android_log_print(ANDROID_LOG_INFO, kTag, "spoof property_get(%s) -> %s", key, value);
        tls_in_prop = 0;
        return s;
    }
    int rc = real_fn ? real_fn(key, value, default_value) : 0;
    if (key && strstr(key, "ro.")) {
        __android_log_print(ANDROID_LOG_INFO, kTag, "pass property_get(%s) -> %s", key, value ? value : "");
    }
    tls_in_prop = 0;
    return rc;
}

extern "C" __attribute__((visibility("default")))
int32_t AServiceManager_registerLazyService(void* binder, const char* instance) {
    using fn_reg_t = int32_t (*)(void*, const char*);
    static fn_reg_t real_reg = nullptr;
    if (!real_reg) {
        using fn_dlsym_t = void* (*)(void*, const char*);
        fn_dlsym_t rd = (fn_dlsym_t)get_real_dlsym();
        real_reg = rd ? (fn_reg_t)rd(RTLD_NEXT, "AServiceManager_registerLazyService") : nullptr;
    }
    maybe_attach_seh_face(binder, instance);
    return real_reg ? real_reg(binder, instance) : -1;
}

int32_t AIBinder_transact(void* binder, uint32_t code, void** in, void** out, uint32_t flags) {
    if (code == 13u /* ISessionCallback::onEnrollmentsEnumerated */ &&
        flags == 0x10000000u /* FLAG_ONEWAY */ &&
        in && *in && !has_real_enrolled_face()) {
        void* empty_in = nullptr;
        if (AIBinder_prepareTransaction(binder, &empty_in) == 0 && empty_in) {
            AParcel_writeInt32(empty_in, 0);
            int32_t rc = real_AIBinder_transact(binder, code, &empty_in, out, flags);
            if (empty_in) AParcel_delete(empty_in);
            __android_log_print(ANDROID_LOG_INFO, kTag,
                                "suppressed phantom enumerated face id (faceIdEnroll.yuv missing/empty)");
            return rc;
        }
    }
    return real_AIBinder_transact(binder, code, in, out, flags);
}
