#include <stdint.h>
#include <stddef.h>

extern "C" {
void* dlsym(void* handle, const char* symbol);
int __android_log_print(int prio, const char* tag, const char* fmt, ...);
char* strstr(const char* h, const char* n);

void* AIBinder_Class_define(const char* interfaceDescriptor,
                            void* (*onCreate)(void* args),
                            void (*onDestroy)(void* userData),
                            int32_t (*onTransact)(void* binder, uint32_t code, const void* in, void* out));
void* AIBinder_new(void* clazz, void* args);
void AIBinder_incStrong(void* binder);
void AIBinder_decStrong(void* binder);
void AIBinder_markVintfStability(void* binder);
int32_t AIBinder_setExtension(void* binder, void* ext);

int32_t AParcel_readInt32(const void* parcel, int32_t* value);
int32_t AParcel_writeInt32(void* parcel, int32_t value);
int32_t AParcel_writeString(void* parcel, const char* str, int32_t length);
int32_t AParcel_writeByteArray(void* parcel, const int8_t* arrayData, int32_t length);

int32_t AServiceManager_addService(void* binder, const char* instance);
int32_t AServiceManager_registerLazyService(void* binder, const char* instance);
}

#define RTLD_NEXT ((void*)-1L)
#define ANDROID_LOG_INFO 4

static const char* kTag = "SEH_FP_SHIM";
static const char* kSehFpDesc = "vendor.samsung.hardware.biometrics.fingerprint.ISehFingerprint";

static void* g_seh_fp_cls = nullptr;
static void* g_real_ext = nullptr;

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
        if (cmd == 6) {
            ret_val = 100040; // STATUS_OK for semGetSensorStatus
        }
        __android_log_print(ANDROID_LOG_INFO, kTag,
                            "sehRequest(sensor=%d, cmd=%d, param=%d) -> ret=%d",
                            sensor_id, cmd, param, ret_val);
        AParcel_writeInt32(out, 0);       // AIDL status OK
        AParcel_writeInt32(out, 1);       // non-null SehResult
        AParcel_writeInt32(out, 12);      // parcelable size
        AParcel_writeInt32(out, ret_val); // retValue
        AParcel_writeByteArray(out, nullptr, -1); // data = null
        return 0;
    }
    __android_log_print(ANDROID_LOG_INFO, kTag, "ISehFingerprint unhandled tx=%u", code);
    AParcel_writeInt32(out, 0);
    return 0;
}

static void attach_seh_fp(void* binder, const char* instance) {
    if (!binder || !instance || !strstr(instance, "android.hardware.biometrics.fingerprint.IFingerprint")) {
        return;
    }
    using fn_ext_t = int32_t (*)(void*, void*);
    static fn_ext_t real_set_ext = nullptr;
    if (!real_set_ext) real_set_ext = (fn_ext_t)dlsym(RTLD_NEXT, "AIBinder_setExtension");

    if (!g_seh_fp_cls) {
        g_seh_fp_cls = AIBinder_Class_define(kSehFpDesc, on_create_noop, on_destroy_noop, on_seh_fp_transact);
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
