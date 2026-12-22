/*
 * Native Face HAL enrollment camera bridge (/vendor/lib64/hw/face.default.so)
 * for Infinix X6871 running HyperOS 4 (Android 17).
 *
 * Pure freestanding Bionic aarch64 ABI (links only libc.so + libdl.so;
 * resolves liblog.so, libcamera2ndk_vendor.so, libmediandk.so, and
 * libnativewindow.so dynamically via dlopen/dlsym).
 *
 * Interposes /vendor/lib64/hw/face.stock.so in-place:
 *   - On enroll(dev, hat, preview_win): opens front camera ("1", fallback
 *     "1-faceid"), binds AImageReader (640x480 YUV_420_888) plus optional
 *     ANativeWindow preview surface into a single ACaptureSession, renders
 *     live viewfinder preview, and atomically writes 640x480 NV21 frames
 *     to /data/vendor_de/0/facedata/faceIdEnroll.yuv for SenseTime st_auth_enroll.
 *   - On FACE_ENROLLED (remaining==0), FACE_ERROR, cancel(), authenticate(),
 *     or close(): tears down the enrollment camera cleanly and releases
 *     preview_win so lockscreen face authentication never hits camera busy.
 */

#include <stddef.h>
#include <stdint.h>

// Bionic aarch64 libc / libdl ABI declarations
extern "C" {
void* dlopen(const char* filename, int flag);
void* dlsym(void* handle, const char* symbol);
char* dlerror(void);

struct bionic_timespec {
    int64_t tv_sec;
    int64_t tv_nsec;
};
int clock_gettime(int clk_id, struct bionic_timespec* tp);

// Android Bionic aarch64 pthread_mutex_t is 40 bytes (zero-initialized = NORMAL).
struct bionic_mutex_t {
    int32_t __private[10];
};
int pthread_mutex_lock(bionic_mutex_t* mutex);
int pthread_mutex_unlock(bionic_mutex_t* mutex);
int pthread_create(uint64_t* thread, const void* attr, void* (*start_routine)(void*), void* arg);
int pthread_detach(uint64_t thread);

int open(const char* pathname, int flags, ...);
long write(int fd, const void* buf, size_t count);
int64_t lseek(int fd, int64_t offset, int whence);
int close(int fd);
int rename(const char* oldpath, const char* newpath);
int unlink(const char* pathname);
int usleep(unsigned int usec);
void* memcpy(void* dst, const void* src, size_t n);
void* memset(void* dst, int c, size_t n);
}

static constexpr int BIONIC_RTLD_NOW    = 2;
static constexpr int BIONIC_RTLD_LOCAL  = 0;
static constexpr int BIONIC_RTLD_NOLOAD = 4;
static constexpr int BIONIC_CLOCK_MONOTONIC = 1;
static constexpr int BIONIC_O_RDONLY = 0x0000;
static constexpr int BIONIC_O_WRONLY = 0x0001;
static constexpr int BIONIC_O_CREAT  = 0x0040;
static constexpr int BIONIC_O_TRUNC  = 0x0200;
static constexpr int BIONIC_SEEK_END = 2;
static constexpr int BIONIC_ENOENT   = 2;
static constexpr int BIONIC_EINVAL   = 22;

// Minimal Android logging ABI (liblog.so)
enum { ANDROID_LOG_INFO = 4, ANDROID_LOG_WARN = 5, ANDROID_LOG_ERROR = 6 };
using log_print_fn = int (*)(int, const char*, const char*, ...);
static log_print_fn g_log_print = nullptr;

#define LOGI(...) do { if (g_log_print) g_log_print(ANDROID_LOG_INFO,  "X6871FaceWrap", __VA_ARGS__); } while (0)
#define LOGW(...) do { if (g_log_print) g_log_print(ANDROID_LOG_WARN,  "X6871FaceWrap", __VA_ARGS__); } while (0)
#define LOGE(...) do { if (g_log_print) g_log_print(ANDROID_LOG_ERROR, "X6871FaceWrap", __VA_ARGS__); } while (0)

// Minimal hardware.h ABI (aarch64)
struct hw_module_t;
struct hw_device_t;

struct hw_module_methods_t {
    int (*open)(const hw_module_t* module, const char* id, hw_device_t** device);
};

struct hw_module_t {
    uint32_t tag;
    uint16_t module_api_version;
    uint16_t hal_api_version;
    const char* id;
    const char* name;
    const char* author;
    hw_module_methods_t* methods;
    void* dso;
    uint64_t reserved[32 - 7];
};

// Verified face_device_t offsets in stock face.default.so (size 0x120)
using notify_fn_t     = void (*)(const void* msg);
using close_fn_t      = int (*)(void* dev);
using set_notify_fn_t = int (*)(void* dev, notify_fn_t cb);
using enroll_fn_t     = int (*)(void* dev, const void* hat);
using cancel_fn_t     = int (*)(void* dev);
using auth_fn_t       = int (*)(void* dev, uint64_t op_id, uint32_t gid);

static constexpr size_t OFF_CLOSE      = 0x70;
static constexpr size_t OFF_SET_NOTIFY = 0x88;
static constexpr size_t OFF_ENROLL     = 0xa0;
static constexpr size_t OFF_CANCEL     = 0xb0;
static constexpr size_t OFF_AUTH       = 0xe8;

static constexpr int32_t FACE_MSG_ERROR     = -1;
static constexpr int32_t FACE_MSG_ACQUIRED  = 1;
static constexpr int32_t FACE_MSG_ENROLLING = 3;
static constexpr int32_t MIUI_HELP_STEP_OK  = 1019;

// Opaque Camera2 / Media / NativeWindow NDK types
struct ACameraManager;
struct ACameraDevice;
struct ACameraCaptureSession;
struct ACaptureSessionOutputContainer;
struct ACaptureSessionOutput;
struct ACaptureRequest;
struct ACameraOutputTarget;
struct AImageReader;
struct AImage;
struct ANativeWindow;

struct ACameraDevice_StateCallbacks {
    void* context;
    void (*onDisconnected)(void* context, ACameraDevice* device);
    void (*onError)(void* context, ACameraDevice* device, int error);
};

struct ACameraCaptureSession_stateCallbacks {
    void* context;
    void (*onClosed)(void* context, ACameraCaptureSession* session);
    void (*onReady)(void* context, ACameraCaptureSession* session);
    void (*onActive)(void* context, ACameraCaptureSession* session);
};

struct AImageReader_ImageListener {
    void* context;
    void (*onImageAvailable)(void* context, AImageReader* reader);
};

struct NdkApi {
    bool loaded;
    ACameraManager* (*ACameraManager_create)();
    void (*ACameraManager_delete)(ACameraManager*);
    int (*ACameraManager_openCamera)(ACameraManager*, const char*, ACameraDevice_StateCallbacks*, ACameraDevice**);
    int (*ACameraDevice_close)(ACameraDevice*);
    int (*ACameraDevice_createCaptureRequest)(const ACameraDevice*, int, ACaptureRequest**);
    int (*ACameraDevice_createCaptureSession)(ACameraDevice*, const ACaptureSessionOutputContainer*, const ACameraCaptureSession_stateCallbacks*, ACameraCaptureSession**);
    int (*ACaptureSessionOutputContainer_create)(ACaptureSessionOutputContainer**);
    void (*ACaptureSessionOutputContainer_free)(ACaptureSessionOutputContainer*);
    int (*ACaptureSessionOutputContainer_add)(ACaptureSessionOutputContainer*, const ACaptureSessionOutput*);
    int (*ACaptureSessionOutput_create)(ANativeWindow*, ACaptureSessionOutput**);
    void (*ACaptureSessionOutput_free)(ACaptureSessionOutput*);
    int (*ACameraOutputTarget_create)(ANativeWindow*, ACameraOutputTarget**);
    void (*ACameraOutputTarget_free)(ACameraOutputTarget*);
    int (*ACaptureRequest_addTarget)(ACaptureRequest*, const ACameraOutputTarget*);
    void (*ACaptureRequest_free)(ACaptureRequest*);
    int (*ACameraCaptureSession_setRepeatingRequest)(ACameraCaptureSession*, void*, int, ACaptureRequest**, int*);
    int (*ACameraCaptureSession_stopRepeating)(ACameraCaptureSession*);
    void (*ACameraCaptureSession_close)(ACameraCaptureSession*);

    int (*AImageReader_newWithUsage)(int32_t, int32_t, int32_t, uint64_t, int32_t, AImageReader**);
    void (*AImageReader_delete)(AImageReader*);
    int (*AImageReader_getWindow)(AImageReader*, ANativeWindow**);
    int (*AImageReader_setImageListener)(AImageReader*, AImageReader_ImageListener*);
    int (*AImageReader_acquireLatestImage)(AImageReader*, AImage**);
    void (*AImage_delete)(AImage*);
    int (*AImage_getWidth)(const AImage*, int32_t*);
    int (*AImage_getHeight)(const AImage*, int32_t*);
    int (*AImage_getPlaneData)(const AImage*, int, uint8_t**, int*);
    int (*AImage_getPlaneRowStride)(const AImage*, int, int32_t*);
    int (*AImage_getPlanePixelStride)(const AImage*, int, int32_t*);

    void (*ANativeWindow_release)(ANativeWindow*);
};

static NdkApi g_ndk = {};
static void* g_stock_handle = nullptr;
static close_fn_t g_orig_close = nullptr;
static set_notify_fn_t g_orig_set_notify = nullptr;
static enroll_fn_t g_orig_enroll = nullptr;
static cancel_fn_t g_orig_cancel = nullptr;
static auth_fn_t g_orig_auth = nullptr;
static notify_fn_t g_client_notify = nullptr;

static bionic_mutex_t g_cam_mtx = {{0}};
static volatile int g_enrolling = 0;
static volatile int g_sent_step_help = 0;
static volatile int64_t g_last_write_ms = 0;
static volatile int g_frame_count = 0;
static volatile uint64_t g_cam_gen = 0;

static ACameraManager* g_cam_mgr = nullptr;
static ACameraDevice* g_cam_dev = nullptr;
static ACameraCaptureSession* g_cam_sess = nullptr;
static ACaptureSessionOutputContainer* g_out_container = nullptr;
static ACaptureSessionOutput* g_out_reader = nullptr;
static ACaptureSessionOutput* g_out_preview = nullptr;
static ACaptureRequest* g_req = nullptr;
static ACameraOutputTarget* g_tgt_reader = nullptr;
static ACameraOutputTarget* g_tgt_preview = nullptr;
static AImageReader* g_reader = nullptr;
static ANativeWindow* g_preview_win = nullptr;

static constexpr int32_t FRAME_W = 640;
static constexpr int32_t FRAME_H = 480;
static constexpr size_t NV21_SIZE = FRAME_W * FRAME_H * 3 / 2;
static uint8_t g_nv21_buf[NV21_SIZE];

static const char* kEnrollYuvPath = "/data/vendor_de/0/facedata/faceIdEnroll.yuv";
static const char* kEnrollTmpPath = "/data/vendor_de/0/facedata/.faceIdEnroll.tmp";

static int64_t now_ms() {
    bionic_timespec ts = {0, 0};
    clock_gettime(BIONIC_CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000LL + ts.tv_nsec / 1000000LL;
}

template <typename T>
static bool load_sym(void* lib, const char* name, T& out) {
    out = reinterpret_cast<T>(dlsym(lib, name));
    if (!out) {
        LOGE("dlsym(%s) failed", name);
        return false;
    }
    return true;
}

static void init_logging() {
    if (g_log_print) return;
    void* liblog = dlopen("liblog.so", BIONIC_RTLD_NOW | BIONIC_RTLD_NOLOAD);
    if (!liblog) liblog = dlopen("liblog.so", BIONIC_RTLD_NOW);
    if (liblog) {
        g_log_print = reinterpret_cast<log_print_fn>(dlsym(liblog, "__android_log_print"));
    }
}

static bool init_ndk_api() {
    if (g_ndk.loaded) return true;
    void* camlib = dlopen("libcamera2ndk_vendor.so", BIONIC_RTLD_NOW | BIONIC_RTLD_NOLOAD);
    if (!camlib) camlib = dlopen("libcamera2ndk_vendor.so", BIONIC_RTLD_NOW);
    void* medlib = dlopen("libmediandk.so", BIONIC_RTLD_NOW | BIONIC_RTLD_NOLOAD);
    if (!medlib) medlib = dlopen("libmediandk.so", BIONIC_RTLD_NOW);
    void* winlib = dlopen("libnativewindow.so", BIONIC_RTLD_NOW | BIONIC_RTLD_NOLOAD);
    if (!winlib) winlib = dlopen("libnativewindow.so", BIONIC_RTLD_NOW);

    if (!camlib || !medlib || !winlib) {
        LOGE("dlopen NDK libs failed: cam=%p med=%p win=%p", camlib, medlib, winlib);
        return false;
    }

    bool ok = true;
    ok &= load_sym(camlib, "ACameraManager_create", g_ndk.ACameraManager_create);
    ok &= load_sym(camlib, "ACameraManager_delete", g_ndk.ACameraManager_delete);
    ok &= load_sym(camlib, "ACameraManager_openCamera", g_ndk.ACameraManager_openCamera);
    ok &= load_sym(camlib, "ACameraDevice_close", g_ndk.ACameraDevice_close);
    ok &= load_sym(camlib, "ACameraDevice_createCaptureRequest", g_ndk.ACameraDevice_createCaptureRequest);
    ok &= load_sym(camlib, "ACameraDevice_createCaptureSession", g_ndk.ACameraDevice_createCaptureSession);
    ok &= load_sym(camlib, "ACaptureSessionOutputContainer_create", g_ndk.ACaptureSessionOutputContainer_create);
    ok &= load_sym(camlib, "ACaptureSessionOutputContainer_free", g_ndk.ACaptureSessionOutputContainer_free);
    ok &= load_sym(camlib, "ACaptureSessionOutputContainer_add", g_ndk.ACaptureSessionOutputContainer_add);
    ok &= load_sym(camlib, "ACaptureSessionOutput_create", g_ndk.ACaptureSessionOutput_create);
    ok &= load_sym(camlib, "ACaptureSessionOutput_free", g_ndk.ACaptureSessionOutput_free);
    ok &= load_sym(camlib, "ACameraOutputTarget_create", g_ndk.ACameraOutputTarget_create);
    ok &= load_sym(camlib, "ACameraOutputTarget_free", g_ndk.ACameraOutputTarget_free);
    ok &= load_sym(camlib, "ACaptureRequest_addTarget", g_ndk.ACaptureRequest_addTarget);
    ok &= load_sym(camlib, "ACaptureRequest_free", g_ndk.ACaptureRequest_free);
    ok &= load_sym(camlib, "ACameraCaptureSession_setRepeatingRequest", g_ndk.ACameraCaptureSession_setRepeatingRequest);
    ok &= load_sym(camlib, "ACameraCaptureSession_stopRepeating", g_ndk.ACameraCaptureSession_stopRepeating);
    ok &= load_sym(camlib, "ACameraCaptureSession_close", g_ndk.ACameraCaptureSession_close);

    ok &= load_sym(medlib, "AImageReader_newWithUsage", g_ndk.AImageReader_newWithUsage);
    ok &= load_sym(medlib, "AImageReader_delete", g_ndk.AImageReader_delete);
    ok &= load_sym(medlib, "AImageReader_getWindow", g_ndk.AImageReader_getWindow);
    ok &= load_sym(medlib, "AImageReader_setImageListener", g_ndk.AImageReader_setImageListener);
    ok &= load_sym(medlib, "AImageReader_acquireLatestImage", g_ndk.AImageReader_acquireLatestImage);
    ok &= load_sym(medlib, "AImage_delete", g_ndk.AImage_delete);
    ok &= load_sym(medlib, "AImage_getWidth", g_ndk.AImage_getWidth);
    ok &= load_sym(medlib, "AImage_getHeight", g_ndk.AImage_getHeight);
    ok &= load_sym(medlib, "AImage_getPlaneData", g_ndk.AImage_getPlaneData);
    ok &= load_sym(medlib, "AImage_getPlaneRowStride", g_ndk.AImage_getPlaneRowStride);
    ok &= load_sym(medlib, "AImage_getPlanePixelStride", g_ndk.AImage_getPlanePixelStride);

    ok &= load_sym(winlib, "ANativeWindow_release", g_ndk.ANativeWindow_release);

    g_ndk.loaded = ok;
    return ok;
}

static void on_cam_disconnected(void*, ACameraDevice*) {
    LOGW("enroll camera disconnected");
    __atomic_store_n(&g_enrolling, 0, __ATOMIC_RELEASE);
}

static void on_cam_error(void*, ACameraDevice*, int error) {
    LOGE("enroll camera error=%d", error);
    __atomic_store_n(&g_enrolling, 0, __ATOMIC_RELEASE);
}

static void on_sess_closed(void*, ACameraCaptureSession*) {}
static void on_sess_ready(void*, ACameraCaptureSession*) {}
static void on_sess_active(void*, ACameraCaptureSession*) {}

static bool enroll_yuv_empty() {
    int fd = open(kEnrollYuvPath, BIONIC_O_RDONLY);
    if (fd < 0) return true;
    int64_t sz = lseek(fd, 0, BIONIC_SEEK_END);
    close(fd);
    return sz < static_cast<int64_t>(NV21_SIZE);
}

static void on_image_available(void*, AImageReader* reader) {
    AImage* img = nullptr;
    if (g_ndk.AImageReader_acquireLatestImage(reader, &img) != 0 || !img) {
        return;
    }
    if (!__atomic_load_n(&g_enrolling, __ATOMIC_ACQUIRE)) {
        g_ndk.AImage_delete(img);
        return;
    }

    int64_t t = now_ms();
    int64_t prev = __atomic_load_n(&g_last_write_ms, __ATOMIC_RELAXED);
    if (!enroll_yuv_empty() && prev != 0 && (t - prev) < 60) {
        g_ndk.AImage_delete(img);
        return;
    }
    __atomic_store_n(&g_last_write_ms, t, __ATOMIC_RELAXED);

    int32_t w = 0, h = 0;
    g_ndk.AImage_getWidth(img, &w);
    g_ndk.AImage_getHeight(img, &h);
    if (w == FRAME_W && h == FRAME_H) {
        uint8_t *y_ptr = nullptr, *u_ptr = nullptr, *v_ptr = nullptr;
        int y_len = 0, u_len = 0, v_len = 0;
        int32_t y_row = 0, uv_row = 0, uv_pix = 1;
        g_ndk.AImage_getPlaneData(img, 0, &y_ptr, &y_len);
        g_ndk.AImage_getPlaneData(img, 1, &u_ptr, &u_len);
        g_ndk.AImage_getPlaneData(img, 2, &v_ptr, &v_len);
        g_ndk.AImage_getPlaneRowStride(img, 0, &y_row);
        g_ndk.AImage_getPlaneRowStride(img, 1, &uv_row);
        g_ndk.AImage_getPlanePixelStride(img, 1, &uv_pix);

        if (y_ptr && u_ptr && v_ptr && y_row >= FRAME_W && uv_row >= (FRAME_W / 2)) {
            uint8_t* dst = g_nv21_buf;
            for (int r = 0; r < FRAME_H; ++r) {
                memcpy(dst + r * FRAME_W, y_ptr + r * y_row, FRAME_W);
            }
            uint8_t* dst_uv = g_nv21_buf + FRAME_W * FRAME_H;
            for (int r = 0; r < FRAME_H / 2; ++r) {
                const uint8_t* vr = v_ptr + r * uv_row;
                const uint8_t* ur = u_ptr + r * uv_row;
                uint8_t* out = dst_uv + r * FRAME_W;
                for (int c = 0; c < FRAME_W / 2; ++c) {
                    out[c * 2]     = vr[c * uv_pix];
                    out[c * 2 + 1] = ur[c * uv_pix];
                }
            }

            int fd = open(kEnrollTmpPath, BIONIC_O_WRONLY | BIONIC_O_CREAT | BIONIC_O_TRUNC, 0600);
            if (fd >= 0) {
                size_t total = 0;
                while (total < NV21_SIZE) {
                    long n = write(fd, g_nv21_buf + total, NV21_SIZE - total);
                    if (n <= 0) break;
                    total += (size_t)n;
                }
                close(fd);
                if (total == NV21_SIZE) {
                    rename(kEnrollTmpPath, kEnrollYuvPath);
                    int fc = __atomic_add_fetch(&g_frame_count, 1, __ATOMIC_RELAXED);
                    if (fc == 1 || (fc % 20) == 0) {
                        LOGI("wrote NV21 enroll frame #%d (%zu B)", fc, total);
                    }
                }
            } else {
                LOGE("open(%s) failed", kEnrollTmpPath);
            }
        }
    }
    g_ndk.AImage_delete(img);
}

static void stop_enroll_camera_locked() {
    __atomic_store_n(&g_enrolling, 0, __ATOMIC_RELEASE);
    if (g_cam_sess) {
        g_ndk.ACameraCaptureSession_stopRepeating(g_cam_sess);
        g_ndk.ACameraCaptureSession_close(g_cam_sess);
        g_cam_sess = nullptr;
    }
    if (g_req) {
        g_ndk.ACaptureRequest_free(g_req);
        g_req = nullptr;
    }
    if (g_tgt_preview) {
        g_ndk.ACameraOutputTarget_free(g_tgt_preview);
        g_tgt_preview = nullptr;
    }
    if (g_tgt_reader) {
        g_ndk.ACameraOutputTarget_free(g_tgt_reader);
        g_tgt_reader = nullptr;
    }
    if (g_out_preview) {
        g_ndk.ACaptureSessionOutput_free(g_out_preview);
        g_out_preview = nullptr;
    }
    if (g_out_reader) {
        g_ndk.ACaptureSessionOutput_free(g_out_reader);
        g_out_reader = nullptr;
    }
    if (g_out_container) {
        g_ndk.ACaptureSessionOutputContainer_free(g_out_container);
        g_out_container = nullptr;
    }
    if (g_cam_dev) {
        g_ndk.ACameraDevice_close(g_cam_dev);
        g_cam_dev = nullptr;
    }
    if (g_reader) {
        AImageReader_ImageListener empty_l = {nullptr, nullptr};
        g_ndk.AImageReader_setImageListener(g_reader, &empty_l);
        g_ndk.AImageReader_delete(g_reader);
        g_reader = nullptr;
    }
    if (g_cam_mgr) {
        g_ndk.ACameraManager_delete(g_cam_mgr);
        g_cam_mgr = nullptr;
    }
    if (g_preview_win) {
        g_ndk.ANativeWindow_release(g_preview_win);
        g_preview_win = nullptr;
    }
    unlink(kEnrollTmpPath);
}

static void stop_enroll_camera() {
    __atomic_store_n(&g_enrolling, 0, __ATOMIC_RELEASE);
    pthread_mutex_lock(&g_cam_mtx);
    bool was_active = (g_cam_dev != nullptr || g_reader != nullptr || g_preview_win != nullptr);
    stop_enroll_camera_locked();
    pthread_mutex_unlock(&g_cam_mtx);
    if (was_active) {
        LOGI("enroll camera stopped cleanly (frames=%d)", __atomic_load_n(&g_frame_count, __ATOMIC_RELAXED));
    }
}

static void* stop_camera_thread_fn(void* arg) {
    uint64_t target_gen = static_cast<uint64_t>(reinterpret_cast<uintptr_t>(arg));
    pthread_mutex_lock(&g_cam_mtx);
    bool should_stop = (__atomic_load_n(&g_cam_gen, __ATOMIC_ACQUIRE) == target_gen);
    bool was_active = should_stop && (g_cam_dev != nullptr || g_reader != nullptr || g_preview_win != nullptr);
    if (should_stop) {
        stop_enroll_camera_locked();
    }
    pthread_mutex_unlock(&g_cam_mtx);
    if (was_active) {
        LOGI("enroll camera stopped async cleanly (gen=%llu frames=%d)",
             static_cast<unsigned long long>(target_gen),
             __atomic_load_n(&g_frame_count, __ATOMIC_RELAXED));
    }
    return nullptr;
}

static void stop_enroll_camera_async(uint64_t target_gen) {
    __atomic_store_n(&g_enrolling, 0, __ATOMIC_RELEASE);
    uint64_t tid = 0;
    void* arg = reinterpret_cast<void*>(static_cast<uintptr_t>(target_gen));
    if (pthread_create(&tid, nullptr, stop_camera_thread_fn, arg) == 0) {
        pthread_detach(tid);
    } else {
        stop_camera_thread_fn(arg);
    }
}

static bool setup_session_locked(ANativeWindow* reader_win, ANativeWindow* preview_win) {
    if (g_ndk.ACaptureSessionOutputContainer_create(&g_out_container) != 0) return false;
    if (g_ndk.ACaptureSessionOutput_create(reader_win, &g_out_reader) != 0) return false;
    if (g_ndk.ACaptureSessionOutputContainer_add(g_out_container, g_out_reader) != 0) return false;

    if (preview_win) {
        if (g_ndk.ACaptureSessionOutput_create(preview_win, &g_out_preview) == 0) {
            if (g_ndk.ACaptureSessionOutputContainer_add(g_out_container, g_out_preview) != 0) {
                g_ndk.ACaptureSessionOutput_free(g_out_preview);
                g_out_preview = nullptr;
            }
        }
    }

    ACameraCaptureSession_stateCallbacks scb = {nullptr, on_sess_closed, on_sess_ready, on_sess_active};
    int rc = g_ndk.ACameraDevice_createCaptureSession(g_cam_dev, g_out_container, &scb, &g_cam_sess);
    if (rc != 0 || !g_cam_sess) {
        LOGW("createCaptureSession(preview=%p) failed rc=%d", preview_win, rc);
        if (g_out_preview) { g_ndk.ACaptureSessionOutput_free(g_out_preview); g_out_preview = nullptr; }
        if (g_out_reader) { g_ndk.ACaptureSessionOutput_free(g_out_reader); g_out_reader = nullptr; }
        if (g_out_container) { g_ndk.ACaptureSessionOutputContainer_free(g_out_container); g_out_container = nullptr; }
        return false;
    }

    auto cleanup_session_partial = [&]() {
        if (g_cam_sess) { g_ndk.ACameraCaptureSession_close(g_cam_sess); g_cam_sess = nullptr; }
        if (g_req) { g_ndk.ACaptureRequest_free(g_req); g_req = nullptr; }
        if (g_tgt_preview) { g_ndk.ACameraOutputTarget_free(g_tgt_preview); g_tgt_preview = nullptr; }
        if (g_tgt_reader) { g_ndk.ACameraOutputTarget_free(g_tgt_reader); g_tgt_reader = nullptr; }
        if (g_out_preview) { g_ndk.ACaptureSessionOutput_free(g_out_preview); g_out_preview = nullptr; }
        if (g_out_reader) { g_ndk.ACaptureSessionOutput_free(g_out_reader); g_out_reader = nullptr; }
        if (g_out_container) { g_ndk.ACaptureSessionOutputContainer_free(g_out_container); g_out_container = nullptr; }
    };

    if (g_ndk.ACameraDevice_createCaptureRequest(g_cam_dev, 1 /* TEMPLATE_PREVIEW */, &g_req) != 0) {
        cleanup_session_partial();
        return false;
    }
    if (g_ndk.ACameraOutputTarget_create(reader_win, &g_tgt_reader) != 0) {
        cleanup_session_partial();
        return false;
    }
    if (g_ndk.ACaptureRequest_addTarget(g_req, g_tgt_reader) != 0) {
        cleanup_session_partial();
        return false;
    }

    if (g_out_preview && preview_win) {
        if (g_ndk.ACameraOutputTarget_create(preview_win, &g_tgt_preview) == 0) {
            g_ndk.ACaptureRequest_addTarget(g_req, g_tgt_preview);
        }
    }

    rc = g_ndk.ACameraCaptureSession_setRepeatingRequest(g_cam_sess, nullptr, 1, &g_req, nullptr);
    if (rc != 0) {
        LOGE("setRepeatingRequest failed rc=%d", rc);
        cleanup_session_partial();
        return false;
    }
    return true;
}

static bool start_enroll_camera(ANativeWindow* preview_win) {
    if (!init_ndk_api()) {
        if (preview_win && g_ndk.ANativeWindow_release) g_ndk.ANativeWindow_release(preview_win);
        return false;
    }

    pthread_mutex_lock(&g_cam_mtx);
    stop_enroll_camera_locked();
    __atomic_add_fetch(&g_cam_gen, 1, __ATOMIC_RELEASE);
    g_preview_win = preview_win;
    __atomic_store_n(&g_frame_count, 0, __ATOMIC_RELAXED);
    __atomic_store_n(&g_last_write_ms, 0, __ATOMIC_RELAXED);

    int rc = g_ndk.AImageReader_newWithUsage(FRAME_W, FRAME_H, 0x23 /* YUV_420_888 */, 3 /* CPU_READ_OFTEN */, 3, &g_reader);
    if (rc != 0 || !g_reader) {
        LOGE("AImageReader_newWithUsage failed rc=%d", rc);
        stop_enroll_camera_locked();
        pthread_mutex_unlock(&g_cam_mtx);
        return false;
    }

    AImageReader_ImageListener il = {nullptr, on_image_available};
    g_ndk.AImageReader_setImageListener(g_reader, &il);

    ANativeWindow* reader_win = nullptr;
    rc = g_ndk.AImageReader_getWindow(g_reader, &reader_win);
    if (rc != 0 || !reader_win) {
        LOGE("AImageReader_getWindow failed rc=%d", rc);
        stop_enroll_camera_locked();
        pthread_mutex_unlock(&g_cam_mtx);
        return false;
    }

    g_cam_mgr = g_ndk.ACameraManager_create();
    if (!g_cam_mgr) {
        LOGE("ACameraManager_create failed");
        stop_enroll_camera_locked();
        pthread_mutex_unlock(&g_cam_mtx);
        return false;
    }

    ACameraDevice_StateCallbacks dcb = {nullptr, on_cam_disconnected, on_cam_error};
    const char* opened_id = nullptr;
    const char* candidates[2] = {"1", "1-faceid"};
    for (int i = 0; i < 2; ++i) {
        rc = g_ndk.ACameraManager_openCamera(g_cam_mgr, candidates[i], &dcb, &g_cam_dev);
        if (rc == 0 && g_cam_dev) {
            opened_id = candidates[i];
            break;
        }
        LOGW("openCamera(%s) failed rc=%d", candidates[i], rc);
    }
    if (!g_cam_dev) {
        LOGE("failed to open front camera for face enrollment");
        stop_enroll_camera_locked();
        pthread_mutex_unlock(&g_cam_mtx);
        return false;
    }

    __atomic_store_n(&g_enrolling, 1, __ATOMIC_RELEASE);
    bool ok = false;
    if (g_preview_win) {
        ok = setup_session_locked(reader_win, g_preview_win);
        if (!ok) {
            LOGW("retrying enroll session without preview surface");
            ok = setup_session_locked(reader_win, nullptr);
        }
    } else {
        ok = setup_session_locked(reader_win, nullptr);
    }

    if (!ok) {
        stop_enroll_camera_locked();
        pthread_mutex_unlock(&g_cam_mtx);
        return false;
    }

    LOGI("enroll camera started: cam=%s preview=%p (active=%d)", opened_id, g_preview_win, g_out_preview != nullptr);
    pthread_mutex_unlock(&g_cam_mtx);
    return true;
}

static void emit_miui_step_help() {
    if (!g_client_notify) return;
    alignas(8) uint8_t acq_msg[96];
    memset(acq_msg, 0, sizeof(acq_msg));
    int32_t mtype = FACE_MSG_ACQUIRED;
    int32_t code = MIUI_HELP_STEP_OK;
    memcpy(acq_msg, &mtype, sizeof(mtype));
    memcpy(acq_msg + 8, &code, sizeof(code));
    __atomic_store_n(&g_sent_step_help, 1, __ATOMIC_RELEASE);
    g_client_notify(acq_msg);
}

static void wrap_notify(const void* msg) {
    if (msg && __atomic_load_n(&g_enrolling, __ATOMIC_ACQUIRE)) {
        int32_t mtype = 0;
        memcpy(&mtype, msg, sizeof(mtype));
        if (mtype == FACE_MSG_ENROLLING) {
            int32_t remaining = -1;
            memcpy(&remaining, reinterpret_cast<const uint8_t*>(msg) + 0x0c, sizeof(remaining));
            LOGI("notify FACE_ENROLLING remaining=%d", remaining);
            if (remaining > 0) {
                if (remaining >= 5) {
                    return;
                }
                int32_t scaled = remaining * 20; // 4->80(20%), 3->60(40%), 2->40(60%), 1->20(80%)
                alignas(8) uint8_t out_msg[96];
                memcpy(out_msg, msg, sizeof(out_msg));
                memcpy(out_msg + 0x0c, &scaled, sizeof(scaled));
                if (g_client_notify) {
                    g_client_notify(out_msg);
                }
                return;
            }
            __atomic_store_n(&g_enrolling, 0, __ATOMIC_RELEASE);
            uint64_t gen = __atomic_load_n(&g_cam_gen, __ATOMIC_ACQUIRE);
            if (g_client_notify) {
                g_client_notify(msg);
            }
            stop_enroll_camera_async(gen);
            return;
        }
        if (mtype == FACE_MSG_ACQUIRED) {
            int32_t code = 0;
            memcpy(&code, reinterpret_cast<const uint8_t*>(msg) + 8, sizeof(code));
            if (code >= 1000) {
                return;
            }
            if (g_client_notify) {
                g_client_notify(msg);
            }
            return;
        }
        if (mtype == FACE_MSG_ERROR) {
            LOGI("notify FACE_ERROR -> stopping enroll camera async");
            __atomic_store_n(&g_enrolling, 0, __ATOMIC_RELEASE);
            uint64_t gen = __atomic_load_n(&g_cam_gen, __ATOMIC_ACQUIRE);
            if (g_client_notify) {
                g_client_notify(msg);
            }
            stop_enroll_camera_async(gen);
            return;
        }
    }
    if (g_client_notify) {
        g_client_notify(msg);
    }
}

static int wrap_set_notify(void* dev, notify_fn_t cb) {
    g_client_notify = cb;
    return g_orig_set_notify(dev, cb ? wrap_notify : nullptr);
}

static int wrap_enroll(void* dev, const void* hat, ANativeWindow* preview_win) {
    LOGI("wrap_enroll(dev=%p, hat=%p, preview=%p)", dev, hat, preview_win);
    __atomic_store_n(&g_sent_step_help, 0, __ATOMIC_RELEASE);
    if (start_enroll_camera(preview_win)) {
        for (int i = 0; i < 50 && __atomic_load_n(&g_frame_count, __ATOMIC_ACQUIRE) == 0; ++i) {
            usleep(10000);
        }
    }
    int rc = g_orig_enroll(dev, hat);
    if (rc != 0) {
        LOGE("stock face_enroll returned %d -> stopping camera", rc);
        stop_enroll_camera();
    }
    return rc;
}

static int wrap_cancel(void* dev) {
    stop_enroll_camera();
    return g_orig_cancel(dev);
}

static int wrap_authenticate(void* dev, uint64_t op_id, uint32_t gid) {
    stop_enroll_camera();
    return g_orig_auth(dev, op_id, gid);
}

static int wrap_close(void* dev) {
    stop_enroll_camera();
    return g_orig_close(dev);
}

static int wrap_open(const hw_module_t* module, const char* id, hw_device_t** device) {
    (void)module;
    init_logging();

    if (!g_stock_handle) {
        g_stock_handle = dlopen("/vendor/lib64/hw/face.stock.so", BIONIC_RTLD_NOW | BIONIC_RTLD_LOCAL);
        if (!g_stock_handle) {
            LOGE("dlopen(/vendor/lib64/hw/face.stock.so) failed: %s", dlerror());
            return -BIONIC_ENOENT;
        }
    }
    auto* stock_hmi = reinterpret_cast<hw_module_t*>(dlsym(g_stock_handle, "HMI"));
    if (!stock_hmi || !stock_hmi->methods || !stock_hmi->methods->open) {
        LOGE("stock HMI missing");
        return -BIONIC_EINVAL;
    }

    int rc = stock_hmi->methods->open(stock_hmi, id, device);
    if (rc != 0 || !device || !*device) {
        LOGE("stock face_open failed rc=%d", rc);
        return rc;
    }

    auto* base = reinterpret_cast<uint8_t*>(*device);
    memcpy(&g_orig_close,      base + OFF_CLOSE,      sizeof(void*));
    memcpy(&g_orig_set_notify, base + OFF_SET_NOTIFY, sizeof(void*));
    memcpy(&g_orig_enroll,     base + OFF_ENROLL,     sizeof(void*));
    memcpy(&g_orig_cancel,     base + OFF_CANCEL,     sizeof(void*));
    memcpy(&g_orig_auth,       base + OFF_AUTH,       sizeof(void*));

    void* p_close      = reinterpret_cast<void*>(wrap_close);
    void* p_set_notify = reinterpret_cast<void*>(wrap_set_notify);
    void* p_enroll     = reinterpret_cast<void*>(wrap_enroll);
    void* p_cancel     = reinterpret_cast<void*>(wrap_cancel);
    void* p_auth       = reinterpret_cast<void*>(wrap_authenticate);

    memcpy(base + OFF_CLOSE,      &p_close,      sizeof(void*));
    memcpy(base + OFF_SET_NOTIFY, &p_set_notify, sizeof(void*));
    memcpy(base + OFF_ENROLL,     &p_enroll,     sizeof(void*));
    memcpy(base + OFF_CANCEL,     &p_cancel,     sizeof(void*));
    memcpy(base + OFF_AUTH,       &p_auth,       sizeof(void*));

    LOGI("face_open wrapped stock device=%p cleanly", *device);
    return 0;
}

static hw_module_methods_t g_face_methods = {
    .open = wrap_open,
};

extern "C" __attribute__((visibility("default"))) hw_module_t HMI = {
    .tag = 0x48574d54u, // HARDWARE_MODULE_TAG
    .module_api_version = 0x0100,
    .hal_api_version = 0x0100,
    .id = "face",
    .name = "X6871 HyperOS Face HAL Enrollment Wrapper",
    .author = "X6871-Ports",
    .methods = &g_face_methods,
    .dso = nullptr,
    .reserved = {0},
};
