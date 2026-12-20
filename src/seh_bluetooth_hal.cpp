#include <stdint.h>
#include <stddef.h>
#include <string.h>

extern "C" {
int __android_log_print(int prio, const char* tag, const char* fmt, ...);
void* AIBinder_Class_define(const char* interfaceDescriptor,
                            void* (*onCreate)(void* args),
                            void (*onDestroy)(void* userData),
                            int32_t (*onTransact)(void* binder, uint32_t code, const void* in, void* out));
void* AIBinder_new(void* clazz, void* args);
void AIBinder_markVintfStability(void* binder);
int32_t AServiceManager_addService(void* binder, const char* instance);
void ABinderProcess_setThreadPoolMaxThreadCount(uint32_t numThreads);
void ABinderProcess_startThreadPool(void);
void ABinderProcess_joinThreadPool(void);
int32_t AParcel_writeInt32(void* parcel, int32_t value);
int32_t AParcel_writeBool(void* parcel, bool value);
int32_t AParcel_writeString(void* parcel, const char* str, int32_t length);
}

static const char* kTag = "SEH_BT_HAL";
static const char* kIfDesc = "vendor.samsung.hardware.bluetooth.ISehBluetooth";

static void* on_create(void* args) { return args; }
static void on_destroy(void* userData) { (void)userData; }

static int32_t on_transact(void* binder, uint32_t code, const void* in, void* out) {
    (void)binder;
    (void)in;
    if (code == 16777215u /* getInterfaceVersion */) {
        AParcel_writeInt32(out, 0);
        AParcel_writeInt32(out, 1);
        return 0;
    }
    if (code == 16777214u /* getInterfaceHash */) {
        AParcel_writeInt32(out, 0);
        AParcel_writeString(out, "notfrozen", 9);
        return 0;
    }
    if (code == 1 /* writeFile */ || code == 3 /* setProperty */) {
        AParcel_writeInt32(out, 0);
        AParcel_writeBool(out, true);
        return 0;
    }
    if (code == 2 /* readFile */ || code == 4 /* getProperty */) {
        AParcel_writeInt32(out, 0);
        AParcel_writeString(out, "", 0);
        return 0;
    }
    AParcel_writeInt32(out, 0);
    return 0;
}

int main(void) {
    ABinderProcess_setThreadPoolMaxThreadCount(2);
    ABinderProcess_startThreadPool();
    void* cls = AIBinder_Class_define(kIfDesc, on_create, on_destroy, on_transact);
    void* b = AIBinder_new(cls, nullptr);
    AIBinder_markVintfStability(b);
    int32_t rc = AServiceManager_addService(b, "vendor.samsung.hardware.bluetooth.ISehBluetooth/default");
    __android_log_print(4, kTag, "registered ISehBluetooth/default rc=%d", rc);
    ABinderProcess_joinThreadPool();
    return 0;
}
