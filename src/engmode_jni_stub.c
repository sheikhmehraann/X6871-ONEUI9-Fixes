#include <stdint.h>
#include <stddef.h>

// Fast-fail stub for lib.engmodejni.samsung.so so Settings / ConfirmDeviceCredential
// never block 5s waiting for vendor.samsung.hardware.security.engmode.ISehEngmode/default.

int32_t nativeGetStatus(void* env, void* obj, int32_t mode) { (void)env; (void)obj; (void)mode; return -1; }
int32_t Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_getStatus(void* env, void* obj, int32_t mode) { (void)env; (void)obj; (void)mode; return -1; }
int32_t Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_getStatusWithSignature(void* env, void* obj, int32_t a, void* b, int32_t c, int32_t d) { (void)env; (void)obj; (void)a; (void)b; (void)c; (void)d; return -1; }
void* Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_getRequestMsg(void* env, void* obj, void* a, void* b, void* c, int32_t d) { (void)env; (void)obj; (void)a; (void)b; (void)c; (void)d; return NULL; }
int32_t Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_installToken(void* env, void* obj, void* a) { (void)env; (void)obj; (void)a; return -1; }
int32_t Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_isTokenInstalled(void* env, void* obj) { (void)env; (void)obj; return 0; }
int32_t Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_removeToken(void* env, void* obj) { (void)env; (void)obj; return -1; }
void* Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_getID(void* env, void* obj) { (void)env; (void)obj; return NULL; }
void* Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_getExpiryDate(void* env, void* obj) { (void)env; (void)obj; return NULL; }
void* Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_getServerTime(void* env, void* obj) { (void)env; (void)obj; return NULL; }
void* Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_makeTokenReq(void* env, void* obj, void* a, void* b, void* c, void* d) { (void)env; (void)obj; (void)a; (void)b; (void)c; (void)d; return NULL; }
int32_t Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_getTUC(void* env, void* obj, int32_t a) { (void)env; (void)obj; (void)a; return -1; }
void* Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_getToken(void* env, void* obj) { (void)env; (void)obj; return NULL; }
void* Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_makeITLReq(void* env, void* obj, void* a, void* b) { (void)env; (void)obj; (void)a; (void)b; return NULL; }
int32_t Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_recoveryITL(void* env, void* obj, void* a) { (void)env; (void)obj; (void)a; return -1; }
int32_t Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_sendFuseCmd(void* env, void* obj) { (void)env; (void)obj; return -1; }
void* Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_getTokenInfoForJanus(void* env, void* obj) { (void)env; (void)obj; return NULL; }
void* Java_com_samsung_android_service_EngineeringMode_EngineeringModeManager_00024EngineeringModeNative_commandForESS(void* env, void* obj, void* a) { (void)env; (void)obj; (void)a; return NULL; }
void* Java_com_android_server_SatsService_commandForESS(void* env, void* obj, void* a) { (void)env; (void)obj; (void)a; return NULL; }
