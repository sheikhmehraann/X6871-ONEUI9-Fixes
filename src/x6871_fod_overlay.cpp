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
unsigned int sleep(unsigned int seconds);
int pthread_create(unsigned long* thread, const void* attr, void* (*start_routine)(void*), void* arg);
int pthread_detach(unsigned long thread);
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

struct SpOut {
    void* ptr;
    ~SpOut() {}
};

static void* overlay_thread(void*) {
    void* libgui = dlopen("libgui.so", RTLD_NOW);
    void* libui = dlopen("libui.so", RTLD_NOW);
    void* libutils = dlopen("libutils.so", RTLD_NOW);
    if (!libgui || !libui || !libutils) {
        __android_log_print(ANDROID_LOG_ERROR, kTag, "dlopen failed (gui=%p ui=%p utils=%p)", libgui, libui, libutils);
        return nullptr;
    }

    using scc_default_t = SpOut (*)();
    using str8_ctor_t = void (*)(void*, const char*);
    using str8_dtor_t = void (*)(void*);
    using meta_ctor_t = void (*)(void*);
    using create_surf_checked_t = int32_t (*)(void* scc, void* str8, uint32_t w, uint32_t h, int32_t format,
        void** out_sc_sp, int32_t flags, void* parent_sp, void* metadata, uint32_t* outTransformHint);
    using gb_ctor_t = void (*)(void* gb, uint32_t w, uint32_t h, int32_t fmt, uint32_t layers, uint64_t usage, void* std_str);
    using gb_lock_t = int32_t (*)(void* gb, uint32_t usage, void** vaddr, int32_t* outBytesPerPixel, int32_t* outBytesPerStride);
    using gb_unlock_t = int32_t (*)(void* gb);
    using ref_inc_t = void (*)(void* obj, const void* id);
    using tx_ctor_t = void (*)(void*);
    using tx_dtor_t = void (*)(void*);
    using tx_layer_t = void* (*)(void* tx, void* sc_sp, int32_t z);
    using tx_pos_t = void* (*)(void* tx, void* sc_sp, float x, float y);
    using tx_crop_t = void* (*)(void* tx, void* sc_sp, void* rect);
    using tx_buffer_t = void* (*)(void* tx, void* sc_sp, void* gb_sp, void* opt_fence, void* opt_num, uint32_t frame, void* cb_fn, uint64_t pid);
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
    auto gb_ctor = (gb_ctor_t)dlsym(libui,
        "_ZN7android13GraphicBufferC1EjjijmNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE");
    auto gb_lock = (gb_lock_t)dlsym(libui, "_ZN7android13GraphicBuffer4lockEjPPvPiS3_");
    auto gb_unlock = (gb_unlock_t)dlsym(libui, "_ZN7android13GraphicBuffer6unlockEv");
    auto ref_inc = (ref_inc_t)dlsym(libutils, "_ZNK7android7RefBase9incStrongEPKv");
    auto tx_ctor = (tx_ctor_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11TransactionC1Ev");
    auto tx_dtor = (tx_dtor_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11TransactionD1Ev");
    auto tx_layer = (tx_layer_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11Transaction8setLayerERKNS_2spINS_14SurfaceControlEEEi");
    auto tx_pos = (tx_pos_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11Transaction11setPositionERKNS_2spINS_14SurfaceControlEEEff");
    auto tx_crop = (tx_crop_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11Transaction7setCropERKNS_2spINS_14SurfaceControlEEERKNS_4RectE");
    auto tx_buffer = (tx_buffer_t)dlsym(libgui,
        "_ZN7android21SurfaceComposerClient11Transaction9setBufferERKNS_2spINS_14SurfaceControlEEERKNS2_INS_13GraphicBufferEEERKNSt3__18optionalINS2_INS_5FenceEEEEERKNSC_ImEEjRKNSB_8functionIFvRKNS_17ReleaseCallbackIdERKSE_NSC_IjEEEEEl");
    auto tx_alpha = (tx_alpha_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11Transaction8setAlphaERKNS_2spINS_14SurfaceControlEEEf");
    auto tx_show = (tx_show_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11Transaction4showERKNS_2spINS_14SurfaceControlEEE");
    auto tx_hide = (tx_hide_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11Transaction4hideERKNS_2spINS_14SurfaceControlEEE");
    auto tx_apply = (tx_apply_t)dlsym(libgui, "_ZN7android21SurfaceComposerClient11Transaction5applyEbb");

    if (!scc_default || !meta_ctor || !create_surf || !gb_ctor || !gb_lock || !gb_unlock || !ref_inc ||
        !tx_ctor || !tx_buffer || !tx_show || !tx_hide || !tx_apply) {
        __android_log_print(ANDROID_LOG_ERROR, kTag, "missing libgui/libui symbols");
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

    // Allocate 232x232 white GraphicBuffer named "X6871FodHbm" (libc++ SSO std::string)
    struct {
        uint8_t size_x2;
        char data[23];
    } gb_name{};
    gb_name.size_x2 = (uint8_t)(11 * 2);
    const char* kName = "X6871FodHbm";
    for (int i = 0; i < 11; i++) gb_name.data[i] = kName[i];

    void* gb = calloc(1, 512);
    // USAGE_SW_READ_OFTEN(0x3) | USAGE_SW_WRITE_OFTEN(0x30) | USAGE_HW_COMPOSER(0x800) = 0x833
    gb_ctor(gb, 232, 232, 1 /* RGBA_8888 */, 1, 0x833ULL, &gb_name);
    ref_inc(gb, gb);
    void* vaddr = nullptr;
    int32_t bpp = 0, stride = 0;
    if (gb_lock(gb, 0x30, &vaddr, &bpp, &stride) == 0 && vaddr) {
        int32_t px_stride = stride > 0 ? stride : 232;
        uint32_t* px = (uint32_t*)vaddr;
        for (int y = 0; y < 232; y++) {
            for (int x = 0; x < 232; x++) {
                px[y * px_stride + x] = 0xFFFFFFFFu;
            }
        }
        gb_unlock(gb);
        __android_log_print(ANDROID_LOG_INFO, kTag, "filled GraphicBuffer %p stride=%d", gb, px_stride);
    }
    void* gb_sp[1] = {gb};
    uint8_t opt_fence[16] = {0};
    uint8_t opt_num[16] = {0};
    uint8_t empty_cb[64] = {0};

    void* tx = calloc(1, 4096);
    tx_ctor(tx);
    if (tx_layer) tx_layer(tx, sc_sp, 0x7fffffff);
    if (tx_pos) tx_pos(tx, sc_sp, 424.0f, 2075.0f);
    if (tx_crop) {
        Rect r{0, 0, 232, 232};
        tx_crop(tx, sc_sp, &r);
    }
    tx_buffer(tx, sc_sp, gb_sp, opt_fence, opt_num, 1, empty_cb, 0);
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
            tx_apply(tx, false, true);
            if (tx_dtor) tx_dtor(tx);
            __android_log_print(ANDROID_LOG_INFO, kTag, "X6871FodHbm -> %c", cmd);
        }
        close(cli);
    }
    return nullptr;
}

__attribute__((constructor)) static void init_x6871_fod_overlay() {
    unsigned long tid = 0;
    if (pthread_create(&tid, nullptr, overlay_thread, nullptr) == 0) {
        pthread_detach(tid);
    }
}
