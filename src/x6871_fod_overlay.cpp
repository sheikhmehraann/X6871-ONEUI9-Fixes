#include <stdint.h>
#include <stddef.h>

extern "C" {
void* dlopen(const char* filename, int flag);
void* dlsym(void* handle, const char* symbol);
int __android_log_print(int prio, const char* tag, const char* fmt, ...);
void* calloc(size_t nmemb, size_t size);
void* memset(void* s, int c, size_t n);
int socket(int domain, int type, int protocol);
int bind(int sockfd, const void* addr, uint32_t addrlen);
int listen(int sockfd, int backlog);
int accept(int sockfd, void* addr, uint32_t* addrlen);
long read(int fd, void* buf, size_t count);
int close(int fd);
void _exit(int status);
unsigned int sleep(unsigned int seconds);
int pthread_create(unsigned long* thread, const void* attr, void* (*start_routine)(void*), void* arg);
int pthread_detach(unsigned long thread);
int unsetenv(const char* name);
}

#define RTLD_NOW 2
#define AF_UNIX 1
#define SOCK_STREAM 1
#define ANDROID_LOG_INFO 4
#define ANDROID_LOG_ERROR 6

static const char* kTag = "X6871_FOD_OVERLAY";

struct sockaddr_un {
    uint16_t sun_family;
    char sun_path[108];
};

struct Rect {
    int32_t left, top, right, bottom;
};

struct Half3 {
    uint16_t r, g, b;
};

struct ANativeWindow_Buffer {
    int32_t width;
    int32_t height;
    int32_t stride;
    int32_t format;
    void* bits;
    uint32_t reserved[6];
};

struct SpOut {
    void* ptr;
    ~SpOut() {}
};

static void* overlay_thread(void*) {
    void* libgui = dlopen("libgui.so", RTLD_NOW);
    if (!libgui) {
        __android_log_print(ANDROID_LOG_ERROR, kTag, "dlopen libgui.so failed");
        return nullptr;
    }

    using scc_default_t = SpOut (*)();
    using str8_ctor_t = void (*)(void*, const char*);
    using str8_dtor_t = void (*)(void*);
    using meta_ctor_t = void (*)(void*);
    using create_surf_checked_t = int32_t (*)(void* scc, void* str8, uint32_t w, uint32_t h, int32_t format,
        void** out_sc_sp, int32_t flags, void* parent_sp, void* metadata, uint32_t* outTransformHint);
    using sc_get_surface_t = SpOut (*)(void* sc);
    using surf_lock_t = int32_t (*)(void* surf, ANativeWindow_Buffer* outBuf, Rect* dirty);
    using surf_unlock_post_t = int32_t (*)(void* surf);
    using tx_ctor_t = void (*)(void*);
    using tx_dtor_t = void (*)(void*);
    using tx_layer_t = void* (*)(void* tx, void* sc_sp, int32_t z);
    using tx_pos_t = void* (*)(void* tx, void* sc_sp, float x, float y);
    using tx_crop_t = void* (*)(void* tx, void* sc_sp, void* rect);
    using tx_alpha_t = void* (*)(void* tx, void* sc_sp, float alpha);
    using tx_show_t = void* (*)(void* tx, void* sc_sp);
    using tx_hide_t = void* (*)(void* tx, void* sc_sp);
    using tx_apply_t = int32_t (*)(void* tx, bool sync, bool one_way);

    auto scc_default = (scc_default_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient10getDefaultEv");
    auto str8_ctor = (str8_ctor_t)dlsym(libgui, "_ZN7android7String8C1EPKc");
    auto str8_dtor = (str8_dtor_t)dlsym(libgui, "_ZN7android7String8D1Ev");
    auto meta_ctor = (meta_ctor_t)dlsym(libgui, "_ZN7android3gui13LayerMetadataC1Ev");
    auto create_surf = (create_surf_checked_t)dlsym(libgui,
        "_ZN7android21SurfaceComposerClient20createSurfaceCheckedERKNS_7String8EjjiPNS_2spINS_14SurfaceControlEEEiRKNS4_INS_7IBinderEEERKNS_3gui13LayerMetadataEPj");
    auto sc_get_surface = (sc_get_surface_t)dlsym(libgui, "_ZN7android14SurfaceControl10getSurfaceEv");
    auto surf_lock = (surf_lock_t)dlsym(libgui, "_ZN7android7Surface4lockEP20ANativeWindow_BufferP5ARect");
    auto surf_unlock_post = (surf_unlock_post_t)dlsym(libgui, "_ZN7android7Surface13unlockAndPostEv");
    auto tx_ctor = (tx_ctor_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11TransactionC1Ev");
    auto tx_dtor = (tx_dtor_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11TransactionD1Ev");
    auto tx_layer = (tx_layer_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11Transaction8setLayerERKNS_2spINS_14SurfaceControlEEEi");
    auto tx_pos = (tx_pos_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11Transaction11setPositionERKNS_2spINS_14SurfaceControlEEEff");
    auto tx_crop = (tx_crop_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11Transaction7setCropERKNS_2spINS_14SurfaceControlEEERKNS_4RectE");
    auto tx_alpha = (tx_alpha_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11Transaction8setAlphaERKNS_2spINS_14SurfaceControlEEEf");
    auto tx_show = (tx_show_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11Transaction4showERKNS_2spINS_14SurfaceControlEEE");
    auto tx_hide = (tx_hide_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11Transaction4hideERKNS_2spINS_14SurfaceControlEEE");
    auto tx_apply = (tx_apply_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11Transaction5applyEbb");

    if (!scc_default || !meta_ctor || !create_surf || !sc_get_surface || !surf_lock || !surf_unlock_post ||
        !tx_ctor || !tx_show || !tx_hide || !tx_apply) {
        __android_log_print(ANDROID_LOG_ERROR, kTag, "missing libgui symbols");
        return nullptr;
    }

    SpOut scc_sp = scc_default();
    if (!scc_sp.ptr) {
        __android_log_print(ANDROID_LOG_ERROR, kTag, "SurfaceComposerClient::getDefault() returned null");
        return nullptr;
    }

    uint8_t str8[64] = {0};
    str8_ctor(str8, "X6871FodHbm");
    void* parent_sp[1] = {nullptr};
    uint8_t meta[256] = {0};
    meta_ctor(meta);
    void* sc_sp[1] = {nullptr};

    // FX_SURFACE_NORMAL = 0x00000000 (BufferStateLayer for Gralloc PrivateHandle layer name)
    int32_t st = create_surf(scc_sp.ptr, str8, 232, 232, 1, sc_sp, 0, parent_sp, meta, nullptr);
    if (str8_dtor) str8_dtor(str8);

    if (st != 0 || !sc_sp[0]) {
        __android_log_print(ANDROID_LOG_ERROR, kTag, "createSurfaceChecked(X6871FodHbm) failed st=%d sc=%p", st, sc_sp[0]);
        return nullptr;
    }
    __android_log_print(ANDROID_LOG_INFO, kTag, "created SurfaceControl X6871FodHbm=%p", sc_sp[0]);

    SpOut surf_sp = sc_get_surface(sc_sp[0]);
    if (!surf_sp.ptr) {
        __android_log_print(ANDROID_LOG_ERROR, kTag, "SurfaceControl::getSurface() returned null");
        return nullptr;
    }
    ANativeWindow_Buffer buf{};
    int32_t lrc = surf_lock(surf_sp.ptr, &buf, nullptr);
    if (lrc == 0 && buf.bits) {
        int32_t px_stride = buf.stride > 0 ? buf.stride : buf.width;
        uint32_t* px = (uint32_t*)buf.bits;
        for (int32_t y = 0; y < buf.height; y++) {
            int32_t dy = y * 2 - (buf.height - 1);
            for (int32_t x = 0; x < buf.width; x++) {
                int32_t dx = x * 2 - (buf.width - 1);
                // Circle of radius ~110px (diameter 220px inside 232x232) with transparent corners.
                px[y * px_stride + x] = (dx * dx + dy * dy <= 220 * 220) ? 0xFFFFFFFFu : 0x00000000u;
            }
        }
        surf_unlock_post(surf_sp.ptr);
        __android_log_print(ANDROID_LOG_INFO, kTag, "posted white buffer %dx%d stride=%d", buf.width, buf.height, px_stride);
    } else {
        __android_log_print(ANDROID_LOG_ERROR, kTag, "Surface::lock failed rc=%d bits=%p", lrc, buf.bits);
    }

    void* tx = calloc(1, 4096);
    tx_ctor(tx);
    if (tx_layer) tx_layer(tx, sc_sp, 0x7fffffff);
    if (tx_pos) tx_pos(tx, sc_sp, 424.0f, 2075.0f);
    if (tx_crop) {
        Rect r{0, 0, 232, 232};
        tx_crop(tx, sc_sp, &r);
    }
    if (tx_alpha) tx_alpha(tx, sc_sp, 1.0f);
    tx_hide(tx, sc_sp);
    tx_apply(tx, false, true);
    if (tx_dtor) tx_dtor(tx);

    int srv = socket(AF_UNIX, SOCK_STREAM, 0);
    sockaddr_un addr{};
    addr.sun_family = AF_UNIX;
    const char* name = "x6871_fod_hbm";
    addr.sun_path[0] = '\0';
    for (int i = 0; name[i]; i++) addr.sun_path[i + 1] = name[i];
    if (bind(srv, &addr, (uint32_t)(2 + 1 + 13)) < 0 || listen(srv, 4) < 0) {
        __android_log_print(ANDROID_LOG_ERROR, kTag, "abstract socket bind/listen failed");
        return nullptr;
    }
    __android_log_print(ANDROID_LOG_INFO, kTag, "listening on @x6871_fod_hbm");

    while (1) {
        int cli = accept(srv, nullptr, nullptr);
        if (cli < 0) continue;
        char cmd = 0;
        while (read(cli, &cmd, 1) == 1) {
            memset(tx, 0, 4096);
            tx_ctor(tx);
            if (cmd == '1') {
                tx_show(tx, sc_sp);
            } else {
                tx_hide(tx, sc_sp);
            }
            int32_t trc = tx_apply(tx, false, true);
            if (tx_dtor) tx_dtor(tx);
            if (trc != 0) {
                __android_log_print(ANDROID_LOG_ERROR, kTag, "tx_apply failed rc=%d (SurfaceFlinger restarted), exiting for respawn", trc);
                _exit(1);
            }
            __android_log_print(ANDROID_LOG_INFO, kTag, "X6871FodHbm -> %c", cmd);
        }
        close(cli);
    }
    return nullptr;
}

__attribute__((constructor)) static void init_x6871_fod_overlay() {
    unsetenv("LD_PRELOAD");
    unsigned long tid = 0;
    if (pthread_create(&tid, nullptr, overlay_thread, nullptr) == 0) {
        pthread_detach(tid);
    }
}
