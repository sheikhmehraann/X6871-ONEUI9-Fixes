#include <stddef.h>
#include <stdint.h>

extern "C" {
void* AIBinder_Class_define(const char* interfaceDescriptor,
                            void* (*onCreate)(void* args),
                            void (*onDestroy)(void* userData),
                            int32_t (*onTransact)(void* binder, uint32_t code, const void* in, void* out));
void AIBinder_markVintfStability(void* binder);
bool AIBinder_associateClass(void* binder, const void* clazz);
void* AIBinder_new(const void* clazz, void* args);
void AIBinder_incStrong(void* binder);
void AIBinder_decStrong(void* binder);
int32_t AIBinder_prepareTransaction(void* binder, void** in);
int32_t AIBinder_transact(void* binder, uint32_t code, void** in, void** out, uint32_t flags);
int32_t AServiceManager_addService(void* binder, const char* instance);
void ABinderProcess_setThreadPoolMaxThreadCount(uint32_t numThreads);
void ABinderProcess_startThreadPool(void);
void ABinderProcess_joinThreadPool(void);

int32_t AParcel_readInt32(const void* parcel, int32_t* value);
int32_t AParcel_readStrongBinder(const void* parcel, void** binder);
int32_t AParcel_writeInt32(void* parcel, int32_t value);
int32_t AParcel_writeString(void* parcel, const char* str, int32_t len);
int32_t AParcel_getDataPosition(const void* parcel);
int32_t AParcel_setDataPosition(void* parcel, int32_t pos);

int __android_log_print(int prio, const char* tag, const char* fmt, ...);
int __system_property_get(const char* name, char* value);
int __system_property_set(const char* name, const char* value);
size_t strlen(const char* s);
int pthread_mutex_lock(void* m);
int pthread_mutex_unlock(void* m);
int pthread_create(uint64_t* t, const void* attr, void* (*fn)(void*), void* arg);
int pthread_detach(uint64_t t);
unsigned int sleep(unsigned int seconds);
int usleep(unsigned int usec);
}

static const char* kTag = "SEH_RADIO_SIM_HAL";
static const char* kIfDesc = "vendor.samsung.hardware.radio.sim.ISehRadioSim";
static const char* kRespDesc = "vendor.samsung.hardware.radio.sim.ISehRadioSimResponse";
static const char* kIfHash = "e94363ef2041c98feabe84e756d983ad196394e8";
static const int32_t kIfVersion = 1;

static const char* kNetIfDesc = "vendor.samsung.hardware.radio.network.ISehRadioNetwork";
static const char* kNetRespDesc = "vendor.samsung.hardware.radio.network.ISehRadioNetworkResponse";
static const char* kNetIndDesc = "vendor.samsung.hardware.radio.network.ISehRadioNetworkIndication";
static const char* kNetIfHash = "0fc15a1faf82e2c79f263a7fd6e8b5ffba3644f3";

enum {
    TX_GET_ICC_CARD_STATUS = 1,
    TX_SET_RESPONSE_FUNCTIONS = 13,
    TX_NET_SET_RESPONSE_FUNCTIONS = 21,
    TX_NET_IMS_PREFERENCE_CHANGED = 8,
    TX_NET_SIGNAL_LEVEL_INFO_CHANGED = 14,
    TX_GET_INTERFACE_VERSION = 0xffffff,
    TX_GET_INTERFACE_HASH = 0xfffffe,
};

struct SlotState {
    int slot_id;
    void* resp_binder;
    void* ind_binder;
    void* net_resp_binder;
    void* net_ind_binder;
    void* data_resp_binder;
    void* data_ind_binder;
    uint64_t lock_words[8];
};

static SlotState g_slots[2] = {
    {0, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, {0}},
    {1, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, {0}},
};
static void* g_resp_cls = nullptr;
static void* g_net_resp_cls = nullptr;
static void* g_net_ind_cls = nullptr;
static void* g_data_resp_cls = nullptr;
static void* g_data_ind_cls = nullptr;

static const char* kDataIfDesc = "vendor.samsung.hardware.radio.data.ISehRadioData";
static const char* kDataRespDesc = "vendor.samsung.hardware.radio.data.ISehRadioDataResponse";
static const char* kDataIndDesc = "vendor.samsung.hardware.radio.data.ISehRadioDataIndication";
static const int32_t kDataIfVersion = 2;
static const char* kDataIfHash = "e3b3d94c19c2a59e3f7d77ec28473be99c4a2393";

static int32_t write_str(void* p, const char* s) {
    return AParcel_writeString(p, s, s ? (int32_t)strlen(s) : -1);
}

static int32_t begin_parcelable(void* p) {
    int32_t pos = AParcel_getDataPosition(p);
    AParcel_writeInt32(p, 0);
    return pos;
}

static void end_parcelable(void* p, int32_t start_pos) {
    int32_t end_pos = AParcel_getDataPosition(p);
    AParcel_setDataPosition(p, start_pos);
    AParcel_writeInt32(p, end_pos - start_pos);
    AParcel_setDataPosition(p, end_pos);
}

static void send_icc_card_status_response(SlotState* st, int32_t serial) {
    pthread_mutex_lock(st->lock_words);
    void* resp = st->resp_binder;
    if (resp) AIBinder_incStrong(resp);
    pthread_mutex_unlock(st->lock_words);

    if (!resp) {
        __android_log_print(5, kTag, "slot%d getIccCardStatus(%d): resp_binder is null", st->slot_id + 1, serial);
        return;
    }

    char uicctype[64] = {0};
    char uicc1[64] = {0};
    char uicc2[64] = {0};
    char preiccid[64] = {0};
    char iccid[64] = {0};
    __system_property_get("vendor.gsm.ril.uicctype", uicc1);
    if (uicc1[0] == '\0') __system_property_get("vendor.gsm.ril.fulluicctype", uicc1);
    __system_property_get("vendor.gsm.ril.uicctype.2", uicc2);
    if (uicc2[0] == '\0') __system_property_get("vendor.gsm.ril.fulluicctype.2", uicc2);

    char card_status[8] = {
        (char)((uicc1[0] != '\0') ? '3' : '0'),
        ',',
        (char)((uicc2[0] != '\0') ? '3' : '0'),
        '\0',
    };
    __system_property_set("gsm.sim.currentcardstatus", card_status);
    const char* icc0 = (uicc1[0] == '\0') ? "0"
        : (uicc1[0] == 'S' && uicc1[1] == 'I' && uicc1[2] == 'M' && uicc1[3] == '\0') ? "1" : "2";
    const char* icc1 = (uicc2[0] == '\0') ? "0"
        : (uicc2[0] == 'S' && uicc2[1] == 'I' && uicc2[2] == 'M' && uicc2[3] == '\0') ? "1" : "2";
    __system_property_set("ril.ICC_TYPE0", icc0);
    __system_property_set("ril.ICC_TYPE1", icc1);
    __system_property_set("ril.rildreset_state", "0");

    if (st->slot_id == 0) {
        for (size_t i = 0; i < sizeof(uicctype); i++) {
            uicctype[i] = uicc1[i];
            if (uicc1[i] == '\0') break;
        }
        __system_property_get("gsm.sim.preiccid_0", preiccid);
    } else {
        for (size_t i = 0; i < sizeof(uicctype); i++) {
            uicctype[i] = uicc2[i];
            if (uicc2[i] == '\0') break;
        }
        __system_property_get("gsm.sim.preiccid_1", preiccid);
    }
    bool present = (uicctype[0] != '\0');
    if (present) {
        const char* pfx = (preiccid[0] != '\0') ? preiccid : "8900000";
        size_t n = 0;
        while (pfx[n] != '\0' && n < 16) {
            iccid[n] = pfx[n];
            n++;
        }
        for (size_t j = 0; j < 12; j++) iccid[n + j] = '0';
        iccid[n + 12] = (char)('1' + st->slot_id);
        iccid[n + 13] = '\0';
    }

    void* in_p = nullptr;
    int32_t prep_rc = AIBinder_prepareTransaction(resp, &in_p);
    if (prep_rc != 0 || !in_p) {
        __android_log_print(6, kTag, "slot%d getIccCardStatus(%d): prepareTransaction failed rc=%d in_p=%p",
                            st->slot_id + 1, serial, prep_rc, in_p);
        AIBinder_decStrong(resp);
        return;
    }

    // SehRadioResponseInfo (typed object: non-null = 1)
    AParcel_writeInt32(in_p, 1);
    int32_t info_pos = begin_parcelable(in_p);
    AParcel_writeInt32(in_p, 0);      // type = SOLICITED
    AParcel_writeInt32(in_p, serial); // serial
    AParcel_writeInt32(in_p, 0);      // error = NONE
    end_parcelable(in_p, info_pos);

    // SehCardStatus (typed object: non-null = 1)
    AParcel_writeInt32(in_p, 1);
    int32_t card_pos = begin_parcelable(in_p);
    AParcel_writeInt32(in_p, present ? 1 : 0);   // cardState: PRESENT=1, ABSENT=0
    AParcel_writeInt32(in_p, 1);                 // universalPinState: DISABLED=1
    AParcel_writeInt32(in_p, present ? 0 : -1);  // gsmUmtsSubscriptionAppIndex
    AParcel_writeInt32(in_p, -1);                // cdmaSubscriptionAppIndex
    AParcel_writeInt32(in_p, -1);                // imsSubscriptionAppIndex

    if (present) {
        AParcel_writeInt32(in_p, 1); // applications.length = 1
        AParcel_writeInt32(in_p, 1); // applications[0] != null
        int32_t app_pos = begin_parcelable(in_p);
        int32_t app_type = (uicctype[0] == 'S' && uicctype[1] == 'I' && uicctype[2] == 'M' && uicctype[3] == '\0') ? 1 : 2;
        AParcel_writeInt32(in_p, app_type); // appType: APPTYPE_SIM=1, APPTYPE_USIM=2
        AParcel_writeInt32(in_p, 5); // appState: APPSTATE_READY=5
        AParcel_writeInt32(in_p, 0); // persoSubstate: UNKNOWN=0
        write_str(in_p, "A0000000871002FFFFFFFF8907090000"); // aidPtr
        write_str(in_p, (app_type == 1) ? "SIM" : "USIM");   // appLabelPtr
        AParcel_writeInt32(in_p, 0); // pin1Replaced
        AParcel_writeInt32(in_p, 3); // pin1: PINSTATE_DISABLED=3
        AParcel_writeInt32(in_p, 3); // pin2: PINSTATE_DISABLED=3
        AParcel_writeInt32(in_p, 3); // pin1NumRetries
        AParcel_writeInt32(in_p, 10);// puk1NumRetries
        AParcel_writeInt32(in_p, 3); // pin2NumRetries
        AParcel_writeInt32(in_p, 10);// puk2NumRetries
        AParcel_writeInt32(in_p, 0); // persoUnblockRetries
        end_parcelable(in_p, app_pos);
    } else {
        AParcel_writeInt32(in_p, 0); // applications.length = 0
    }

    write_str(in_p, ""); // atr (not hardcoded)
    write_str(in_p, present ? iccid : ""); // generic iccid from gsm.sim.preiccid_N + slot suffix
    write_str(in_p, "");                                                          // eid

    // SehSlotPortMapping (typed object: non-null = 1)
    AParcel_writeInt32(in_p, 1);
    int32_t map_pos = begin_parcelable(in_p);
    AParcel_writeInt32(in_p, st->slot_id); // physicalSlotId
    AParcel_writeInt32(in_p, 0);           // portId
    end_parcelable(in_p, map_pos);

    AParcel_writeInt32(in_p, 0); // supportedMepMode: NONE=0
    end_parcelable(in_p, card_pos);

    void* out_p = nullptr;
    int32_t rc = AIBinder_transact(resp, 1 /* getIccCardStatusResponse */, &in_p, &out_p, 1 /* FLAG_ONEWAY */);
    __android_log_print(4, kTag, "slot%d getIccCardStatus(%d) present=%d -> transact rc=%d",
                        st->slot_id + 1, serial, (int)present, rc);
    AIBinder_decStrong(resp);
    (void)kRespDesc;
}

static void* on_create(void* args) { return args; }
static void on_destroy(void* userData) { (void)userData; }

static int32_t on_transact(void* binder, uint32_t code, const void* in, void* out) {
    // Recover SlotState from binder? We pass SlotState* via separate classes or check?
    // Actually we can register one AIBinder_Class per slot, or retrieve userData if available.
    // Simpler: two thin on_transact_slot0 / on_transact_slot1 wrappers!
    (void)binder; (void)code; (void)in; (void)out;
    return -38;
}

static void send_sim_not_supported_response(SlotState* st, uint32_t code, int32_t serial) {
    pthread_mutex_lock(st->lock_words);
    void* resp = st->resp_binder;
    if (resp) AIBinder_incStrong(resp);
    pthread_mutex_unlock(st->lock_words);

    if (!resp) {
        __android_log_print(5, kTag, "slot%d tx=%u(%d): resp_binder is null", st->slot_id + 1, code, serial);
        return;
    }

    void* in_p = nullptr;
    int32_t prep_rc = AIBinder_prepareTransaction(resp, &in_p);
    if (prep_rc != 0 || !in_p) {
        AIBinder_decStrong(resp);
        return;
    }

    AParcel_writeInt32(in_p, 1);
    int32_t info_pos = begin_parcelable(in_p);
    AParcel_writeInt32(in_p, 0);      // type = SOLICITED
    AParcel_writeInt32(in_p, serial); // serial
    AParcel_writeInt32(in_p, 6);      // error = REQUEST_NOT_SUPPORTED
    end_parcelable(in_p, info_pos);

    if (code == 2 || code == 11) {
        AParcel_writeInt32(in_p, 0);  // int
    } else if (code == 3 || code == 7 || code == 10) {
        AParcel_writeInt32(in_p, 0);  // null parcelable
    } else if (code == 4) {
        AParcel_writeInt32(in_p, -1); // null int[]
    } else if (code == 12) {
        write_str(in_p, "");          // atr string
    }

    void* out_p = nullptr;
    int32_t rc = AIBinder_transact(resp, code, &in_p, &out_p, 1 /* FLAG_ONEWAY */);
    __android_log_print(4, kTag, "slot%d tx=%u(%d) -> REQUEST_NOT_SUPPORTED rc=%d",
                        st->slot_id + 1, code, serial, rc);
    AIBinder_decStrong(resp);
}

static int32_t handle_transact(SlotState* st, uint32_t code, const void* in, void* out) {
    __android_log_print(4, kTag, "slot%d handle_transact code=%u", st->slot_id + 1, code);
    if (code == TX_GET_INTERFACE_VERSION) {
        AParcel_writeInt32(out, 0);
        AParcel_writeInt32(out, kIfVersion);
        return 0;
    }
    if (code == TX_GET_INTERFACE_HASH) {
        AParcel_writeInt32(out, 0);
        write_str(out, kIfHash);
        return 0;
    }
    if (code == TX_SET_RESPONSE_FUNCTIONS) {
        void* resp = nullptr;
        void* ind = nullptr;
        AParcel_readStrongBinder(in, &resp);
        AParcel_readStrongBinder(in, &ind);
        if (resp && g_resp_cls) {
            bool assoc_ok = AIBinder_associateClass(resp, g_resp_cls);
            __android_log_print(4, kTag, "slot%d associateClass(resp)=%d", st->slot_id + 1, (int)assoc_ok);
        }
        pthread_mutex_lock(st->lock_words);
        if (st->resp_binder) AIBinder_decStrong(st->resp_binder);
        if (st->ind_binder) AIBinder_decStrong(st->ind_binder);
        st->resp_binder = resp;
        st->ind_binder = ind;
        pthread_mutex_unlock(st->lock_words);
        __android_log_print(4, kTag, "slot%d setResponseFunctions(resp=%p, ind=%p)", st->slot_id + 1, resp, ind);
        AParcel_writeInt32(out, 0);
        return 0;
    }
    if (code == TX_GET_ICC_CARD_STATUS) {
        int32_t serial = 0;
        AParcel_readInt32(in, &serial);
        send_icc_card_status_response(st, serial);
        return 0;
    }
    if (code >= 2 && code <= 12) {
        int32_t serial = 0;
        AParcel_readInt32(in, &serial);
        send_sim_not_supported_response(st, code, serial);
        return 0;
    }
    __android_log_print(4, kTag, "slot%d unhandled tx=%u", st->slot_id + 1, code);
    AParcel_writeInt32(out, 0);
    return 0;
}

static void send_ims_preference_changed(SlotState* st) {
    pthread_mutex_lock(st->lock_words);
    void* ind = st->net_ind_binder;
    if (ind) AIBinder_incStrong(ind);
    pthread_mutex_unlock(st->lock_words);
    if (!ind) return;

    static const int32_t kPrefs[13] = {1, 1, 0, 3, 0, 0, 0, 0, 0, 0, 0, 1, 0};
    void* in_p = nullptr;
    if (AIBinder_prepareTransaction(ind, &in_p) == 0 && in_p) {
        AParcel_writeInt32(in_p, 1); // SehRadioIndicationType::UNSOLICITED = 1
        AParcel_writeInt32(in_p, 13);
        for (int i = 0; i < 13; i++) {
            AParcel_writeInt32(in_p, kPrefs[i]);
        }
        void* out_p = nullptr;
        int32_t rc = AIBinder_transact(ind, TX_NET_IMS_PREFERENCE_CHANGED, &in_p, &out_p, 1 /* FLAG_ONEWAY */);
        __android_log_print(4, kTag, "slot%d imsPreferenceChanged -> rc=%d", st->slot_id + 1, rc);
    }
    AIBinder_decStrong(ind);
}

static void send_signal_level_info(SlotState* st, int32_t bar) {
    pthread_mutex_lock(st->lock_words);
    void* ind = st->net_ind_binder;
    if (ind) AIBinder_incStrong(ind);
    pthread_mutex_unlock(st->lock_words);
    if (!ind) return;

    void* in_p = nullptr;
    if (AIBinder_prepareTransaction(ind, &in_p) == 0 && in_p) {
        AParcel_writeInt32(in_p, 1); // SehRadioIndicationType::UNSOLICITED = 1
        AParcel_writeInt32(in_p, 1); // non-null SehSignalBar
        int32_t pos = begin_parcelable(in_p);
        for (int i = 0; i < 7; i++) AParcel_writeInt32(in_p, bar);
        end_parcelable(in_p, pos);
        void* out_p = nullptr;
        int32_t rc = AIBinder_transact(ind, TX_NET_SIGNAL_LEVEL_INFO_CHANGED, &in_p, &out_p, 1 /* FLAG_ONEWAY */);
        __android_log_print(4, kTag, "slot%d signalLevelInfoChanged(%d) -> rc=%d", st->slot_id + 1, bar, rc);
    }
    AIBinder_decStrong(ind);
}

static void* signal_bar_loop(void* arg) {
    (void)arg;
    int sent_fast[2] = {0, 0};
    int slow_tick = 0;
    for (;;) {
        bool any_fast = false;
        for (int i = 0; i < 2; i++) {
            if (g_slots[i].net_ind_binder && sent_fast[i] < 10) {
                send_signal_level_info(&g_slots[i], 4);
                if (sent_fast[i] == 0 || sent_fast[i] == 5 || sent_fast[i] == 9) {
                    send_ims_preference_changed(&g_slots[i]);
                }
                sent_fast[i]++;
                any_fast = true;
            }
        }
        if (any_fast) {
            usleep(100000); // 100ms for first 1s after setResponseFunctions
        } else {
            bool send_pref = (slow_tick % 6 == 0); // every 30s
            for (int i = 0; i < 2; i++) {
                if (g_slots[i].net_ind_binder) {
                    send_signal_level_info(&g_slots[i], 4);
                    if (send_pref) {
                        send_ims_preference_changed(&g_slots[i]);
                    }
                }
            }
            slow_tick++;
            sleep(5);
        }
    }
    return nullptr;
}

static int32_t handle_net_transact(SlotState* st, uint32_t code, const void* in, void* out) {
    if (code == TX_GET_INTERFACE_VERSION) {
        AParcel_writeInt32(out, 0);
        AParcel_writeInt32(out, kIfVersion);
        return 0;
    }
    if (code == TX_GET_INTERFACE_HASH) {
        AParcel_writeInt32(out, 0);
        write_str(out, kNetIfHash);
        return 0;
    }
    if (code == TX_NET_SET_RESPONSE_FUNCTIONS) {
        void* resp = nullptr;
        void* ind = nullptr;
        AParcel_readStrongBinder(in, &resp);
        AParcel_readStrongBinder(in, &ind);
        if (resp && g_net_resp_cls) AIBinder_associateClass(resp, g_net_resp_cls);
        if (ind && g_net_ind_cls) AIBinder_associateClass(ind, g_net_ind_cls);
        pthread_mutex_lock(st->lock_words);
        if (st->net_resp_binder) AIBinder_decStrong(st->net_resp_binder);
        if (st->net_ind_binder) AIBinder_decStrong(st->net_ind_binder);
        st->net_resp_binder = resp;
        st->net_ind_binder = ind;
        pthread_mutex_unlock(st->lock_words);
        send_ims_preference_changed(st);
        AParcel_writeInt32(out, 0);
        return 0;
    }
    if ((code >= 1 && code <= 20) || (code >= 22 && code <= 31)) {
        int32_t serial = 0;
        AParcel_readInt32(in, &serial);
        pthread_mutex_lock(st->lock_words);
        void* resp = st->net_resp_binder;
        if (resp) AIBinder_incStrong(resp);
        pthread_mutex_unlock(st->lock_words);
        if (resp) {
            void* in_p = nullptr;
            if (AIBinder_prepareTransaction(resp, &in_p) == 0 && in_p) {
                AParcel_writeInt32(in_p, 1);
                int32_t info_pos = begin_parcelable(in_p);
                AParcel_writeInt32(in_p, 0);
                AParcel_writeInt32(in_p, serial);
                AParcel_writeInt32(in_p, 6); // REQUEST_NOT_SUPPORTED
                end_parcelable(in_p, info_pos);
                if (code == 2 || code == 4 || code == 6 || code == 7 || code == 8) {
                    AParcel_writeInt32(in_p, 0);
                } else if (code == 3 || code == 5 || code == 9 || code == 10 || code == 11 || code == 14 || code == 15) {
                    AParcel_writeInt32(in_p, -1); // null array
                } else if (code == 25 || code == 27) {
                    AParcel_writeInt32(in_p, 0);
                    AParcel_writeInt32(in_p, 0);
                    AParcel_writeInt32(in_p, -1);
                }
                uint32_t resp_tx = (code <= 20) ? code : (code - 1);
                void* out_p = nullptr;
                int32_t rc = AIBinder_transact(resp, resp_tx, &in_p, &out_p, 1 /* FLAG_ONEWAY */);
                __android_log_print(4, kTag, "slot%d net tx=%u(%d) -> REQUEST_NOT_SUPPORTED rc=%d",
                                    st->slot_id + 1, code, serial, rc);
            }
            AIBinder_decStrong(resp);
        }
        return 0;
    }
    AParcel_writeInt32(out, 0);
    return 0;
}

static int32_t on_net_transact_slot0(void* b, uint32_t code, const void* in, void* out) {
    (void)b;
    return handle_net_transact(&g_slots[0], code, in, out);
}

static int32_t on_net_transact_slot1(void* b, uint32_t code, const void* in, void* out) {
    (void)b;
    return handle_net_transact(&g_slots[1], code, in, out);
}

static int32_t on_transact_slot0(void* b, uint32_t code, const void* in, void* out) {
    (void)b;
    return handle_transact(&g_slots[0], code, in, out);
}

static int32_t on_transact_slot1(void* b, uint32_t code, const void* in, void* out) {
    (void)b;
    return handle_transact(&g_slots[1], code, in, out);
}

static void send_data_response(SlotState* st, uint32_t resp_tx, int32_t serial, int32_t err, bool write_int_arg) {
    pthread_mutex_lock(st->lock_words);
    void* resp = st->data_resp_binder;
    if (resp) AIBinder_incStrong(resp);
    pthread_mutex_unlock(st->lock_words);
    if (!resp) return;

    void* in_p = nullptr;
    if (AIBinder_prepareTransaction(resp, &in_p) != 0 || !in_p) {
        AIBinder_decStrong(resp);
        return;
    }
    AParcel_writeInt32(in_p, 1);
    int32_t info_pos = begin_parcelable(in_p);
    AParcel_writeInt32(in_p, 0);      // SOLICITED
    AParcel_writeInt32(in_p, serial);
    AParcel_writeInt32(in_p, err);
    end_parcelable(in_p, info_pos);
    if (write_int_arg) {
        AParcel_writeInt32(in_p, 0);
    }
    void* out_p = nullptr;
    int32_t rc = AIBinder_transact(resp, resp_tx, &in_p, &out_p, 1 /* FLAG_ONEWAY */);
    __android_log_print(4, kTag, "slot%d data_resp tx=%u(%d) err=%d -> rc=%d",
                        st->slot_id + 1, resp_tx, serial, err, rc);
    AIBinder_decStrong(resp);
}

static int32_t handle_data_transact(SlotState* st, uint32_t code, const void* in, void* out) {
    if (code == TX_GET_INTERFACE_VERSION) {
        AParcel_writeInt32(out, 0);
        AParcel_writeInt32(out, kDataIfVersion);
        return 0;
    }
    if (code == TX_GET_INTERFACE_HASH) {
        AParcel_writeInt32(out, 0);
        write_str(out, kDataIfHash);
        return 0;
    }
    if (code == 3 /* setResponseFunctions */) {
        void* resp = nullptr;
        void* ind = nullptr;
        AParcel_readStrongBinder(in, &resp);
        AParcel_readStrongBinder(in, &ind);
        if (resp && g_data_resp_cls) AIBinder_associateClass(resp, g_data_resp_cls);
        if (ind && g_data_ind_cls) AIBinder_associateClass(ind, g_data_ind_cls);
        pthread_mutex_lock(st->lock_words);
        if (st->data_resp_binder) AIBinder_decStrong(st->data_resp_binder);
        if (st->data_ind_binder) AIBinder_decStrong(st->data_ind_binder);
        st->data_resp_binder = resp;
        st->data_ind_binder = ind;
        pthread_mutex_unlock(st->lock_words);
        __android_log_print(4, kTag, "slot%d data setResponseFunctions(resp=%p, ind=%p)", st->slot_id + 1, resp, ind);
        AParcel_writeInt32(out, 0);
        return 0;
    }
    int32_t serial = 0;
    AParcel_readInt32(in, &serial);
    if (code == 1 /* setDataAllowed */ || code == 2 /* setMobileDataSetting */) {
        send_data_response(st, code, serial, 0 /* NONE */, false);
        return 0;
    }
    if (code == 4 /* setThroughputPeriodicTime */) {
        send_data_response(st, 3, serial, 6 /* REQUEST_NOT_SUPPORTED */, false);
        return 0;
    }
    if (code == 5 /* getThroughputState */) {
        send_data_response(st, 4, serial, 6 /* REQUEST_NOT_SUPPORTED */, true);
        return 0;
    }
    AParcel_writeInt32(out, 0);
    return 0;
}

static int32_t on_data_transact_slot0(void* binder, uint32_t code, const void* in, void* out) {
    (void)binder;
    return handle_data_transact(&g_slots[0], code, in, out);
}

static int32_t on_data_transact_slot1(void* binder, uint32_t code, const void* in, void* out) {
    (void)binder;
    return handle_data_transact(&g_slots[1], code, in, out);
}

int main(void) {
    (void)on_transact;
    ABinderProcess_setThreadPoolMaxThreadCount(4);
    ABinderProcess_startThreadPool();

    void* cls0 = AIBinder_Class_define(kIfDesc, on_create, on_destroy, on_transact_slot0);
    void* cls1 = AIBinder_Class_define(kIfDesc, on_create, on_destroy, on_transact_slot1);
    g_resp_cls = AIBinder_Class_define(kRespDesc, on_create, on_destroy, on_transact);
    void* b0 = AIBinder_new(cls0, &g_slots[0]);
    void* b1 = AIBinder_new(cls1, &g_slots[1]);
    AIBinder_markVintfStability(b0);
    AIBinder_markVintfStability(b1);

    int32_t r0 = AServiceManager_addService(b0, "vendor.samsung.hardware.radio.sim.ISehRadioSim/slot1");
    int32_t r1 = AServiceManager_addService(b1, "vendor.samsung.hardware.radio.sim.ISehRadioSim/slot2");

    void* ncls0 = AIBinder_Class_define(kNetIfDesc, on_create, on_destroy, on_net_transact_slot0);
    void* ncls1 = AIBinder_Class_define(kNetIfDesc, on_create, on_destroy, on_net_transact_slot1);
    g_net_resp_cls = AIBinder_Class_define(kNetRespDesc, on_create, on_destroy, on_transact);
    g_net_ind_cls = AIBinder_Class_define(kNetIndDesc, on_create, on_destroy, on_transact);
    void* nb0 = AIBinder_new(ncls0, &g_slots[0]);
    void* nb1 = AIBinder_new(ncls1, &g_slots[1]);
    AIBinder_markVintfStability(nb0);
    AIBinder_markVintfStability(nb1);
    int32_t nr0 = AServiceManager_addService(nb0, "vendor.samsung.hardware.radio.network.ISehRadioNetwork/slot1");
    int32_t nr1 = AServiceManager_addService(nb1, "vendor.samsung.hardware.radio.network.ISehRadioNetwork/slot2");

    void* dcls0 = AIBinder_Class_define(kDataIfDesc, on_create, on_destroy, on_data_transact_slot0);
    void* dcls1 = AIBinder_Class_define(kDataIfDesc, on_create, on_destroy, on_data_transact_slot1);
    g_data_resp_cls = AIBinder_Class_define(kDataRespDesc, on_create, on_destroy, on_transact);
    g_data_ind_cls = AIBinder_Class_define(kDataIndDesc, on_create, on_destroy, on_transact);
    void* db0 = AIBinder_new(dcls0, &g_slots[0]);
    void* db1 = AIBinder_new(dcls1, &g_slots[1]);
    AIBinder_markVintfStability(db0);
    AIBinder_markVintfStability(db1);
    int32_t dr0 = AServiceManager_addService(db0, "vendor.samsung.hardware.radio.data.ISehRadioData/slot1");
    int32_t dr1 = AServiceManager_addService(db1, "vendor.samsung.hardware.radio.data.ISehRadioData/slot2");
    __android_log_print(4, kTag, "registered ISehRadioSim=%d,%d ISehRadioNetwork=%d,%d ISehRadioData=%d,%d", r0, r1, nr0, nr1, dr0, dr1);

    uint64_t tid = 0;
    if (pthread_create(&tid, nullptr, signal_bar_loop, nullptr) == 0) {
        pthread_detach(tid);
    }

    ABinderProcess_joinThreadPool();
    return 0;
}
