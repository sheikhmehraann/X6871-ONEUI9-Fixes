# New-Fixes

All fixes are applied to hardlink-staged copies of the clean DNA directories:

- Base OneUI (untouched): `/data/DNA/DNA_X6871-ONEUI-Port-IMGS/{system,system_ext,product}`
- Base Stock (untouched): `/data/DNA/DNA_X6871-Stock-IMGS/{vendor,odm}`
- Staged output: `/data/DNA/DNA_ONEUI-Staged` and `/data/DNA/DNA_X6871-Stock-Staged`
- Packed EROFS images: `/data/DNA/DNA_ONEUI-Out/{system,system_ext,product,vendor,odm}.img`

## Applied Changes (Round 1 Minimal Boot)

### 1. Property fixes

`system/system/build.prop`:
- `media.settings.xml=/odm/etc/media_profiles_V1_0.xml` (stock X6871 media profiles)
- `dalvik.vm.heapsize=512m` (commented out in donor; matches stock)
- `persist.sys.force_sw_gles=0` (use Mali G610 via `libMEOW`)
- Added bring-up ADB-on-boot flags (when `--debug-adb` is passed):
  - `ro.adb.secure=0`
  - `ro.secure=0`
  - `ro.debuggable=1`
  - `persist.service.debuggable=1`
  - `persist.service.adb.enable=1`
  - `persist.sys.usb.config=adb`

### 2. Cgroup v2 config

- `system/system/etc/cgroups.json`: replaced OneUI's Cgroup v1 config
  (`sfreezer`, `/dev/freezer`) with stock X6871's Cgroup v2 `memory` config.

### 3. VINTF compatibility matrix

- `system/system/etc/vintf/compatibility_matrix.device.xml`: marked all 182
  `<hal format=...>` entries `optional="true"` so absent Samsung HALs do not
  fail checks against stock MT6895 vendor.

### 4. SELinux enforcing precompilation

- Removed 2 duplicate entries from stock `vendor/etc/selinux/vendor_hwservice_contexts`:
  - `vendor.mediatek.hardware.camera.lomoeffect::ILomoEffect` (line 22)
  - `vendor.mediatek.hardware.camera.ccap::ICCAPControl` (line 26)
- Emptied OneUI's conflicting `system_ext/etc/selinux/mapping/202504.cil` in
  the staged tree and compiled `odm/etc/selinux/precompiled_sepolicy` with
  `/system/bin/secilc -M true -m -G -N -c 33` plus matching `.sha256` stamps.
- Debug-only (`--debug-adb`): includes `odm/etc/selinux/debug_adb_root.cil` so
  `adb root` can transition `adbd` to permissive `su` for live debugging while
  the rest of the system stays Enforcing.

### 5. `netd` `napproxyd` socket SELinux label (Round 3)

- `system/system/etc/init/netd.rc`: keeps `socket napproxyd stream 0660 root inet`
  enabled (Round 2 commented it out, which still caused `netd` to exit `1`
  because OneUI's `netd` binary calls `NapProxyListener::startListener()` and
  requires the control socket from `init`).
- `system/system/etc/selinux/plat_file_contexts`: added
  `/dev/socket/napproxyd	u:object_r:dnsproxyd_socket:s0` so `init` can create
  the socket cleanly under SELinux Enforcing.

### 6. Samsung `ISehHealth` HAL extension (Round 4)

- Round 3 fixed `netd` (`napproxyd` labeled `dnsproxyd_socket`), and
  `system_server` progressed through `Preload Classes`, `Preload Resources`,
  `StartPackageManagerService`, and `startBootstrapServices`.
- `BatteryService.onStart()` then threw a `NullPointerException` in
  `HealthRegCallbackAidl.onRegistration()` because OneUI 9's
  `HealthServiceWrapperAidl` casts `IHealth/default->getExtension()` to
  `vendor.samsung.hardware.health.ISehHealth` with no null check.
- Instead of patching `services.jar`, copied OneUI's own
  `vendor.samsung.hardware.health-service` and its 4 vendor-namespace NDK libs
  into staged stock `vendor` (same `hal_health_default_exec` domain):
  - `vendor/bin/hw/vendor.samsung.hardware.health-service`
  - `vendor/lib64/android.hardware.health-V5-ndk.so`
  - `vendor/lib64/vendor.samsung.hardware.health-V1-ndk.so`
  - `vendor/lib64/vendor.samsung.hardware.thermal-V1-ndk.so`
  - `vendor/lib64/android.hardware.thermal-V3-ndk.so`
- Switched `vendor/etc/init/android.hardware.health-service.example.rc` to run
  `/vendor/bin/hw/vendor.samsung.hardware.health-service` and bumped
  `vendor/etc/vintf/manifest/android.hardware.health-service.example.xml` from
  `<version>4</version>` to `<version>5</version>`.
- Round 5 confirmed Android's `bionic` linker ignores `LD_LIBRARY_PATH` across
  `init`'s `AT_SECURE` domain transition into `hal_health_default`, so
  `vendor.health-default` still exited `1`.
- Round 6 removes `/vendor/lib64/seh_health/` and `setenv LD_LIBRARY_PATH`,
  copies OneUI's `libc++.so` to `/vendor/lib64/libcpx.so` (exact 9-byte length
  match), and patches the single NUL-terminated `libc++.so` `DT_NEEDED` /
  `DT_SONAME` string to `libcpx.so` in `vendor.samsung.hardware.health-service`,
  its 4 NDK libs, and `libcpx.so`. Stock `/vendor/lib64/libc++.so` stays
  untouched. Verified on the loop-mounted packed `vendor.img`: SELinux labels,
  `DT_SONAME`/`DT_NEEDED`, and live exec (`ENV_RC=124` under `timeout 2`).

### 7. `libvibratorservice.so` `getSehHal()` null-dereference (Round 7)

- Round 6 fixed `vendor.samsung.hardware.health-service` completely:
  `StartBatteryService` (`5097ms` to `12363ms`) and `startCoreServices` both
  passed in `pmsg-ramoops-0`.
- `system_server` then crashed in `startOtherServices()` inside
  `/system/lib64/libvibratorservice.so`:
  `android::vibrator::AidlHalWrapper::supportsHapticEngine()+64`
  (`SIGSEGV`, null pointer dereference at `0x1ac30`) because stock X6871's MTK
  vibrator HAL does not expose Samsung's `ISehVibrator` extension.
- Patched all 8 identical `supports*` capability queries (`0x1ac24` to
  `0x1b324`, spaced by `0x100`) to skip `getSehHal()` and return
  `HalResult<bool>::ok(false)` (`14008052 11000014` -> `MOV w20, #0; B +0x44`),
  leaving stock `/vendor/bin/hw/android.hardware.vibrator-service.mediatek`
  intact for real hardware haptics.

### 8. Round 7 boot check and `system.img` repack verification

- The `pmsg-ramoops` capture from the `07:30 UTC` boot still crashed at the
  exact same PC (`0x1ac30`, `supportsHapticEngine()+64`).
- Inspecting `/storage/emulated/0/DNA/DNA_X6871-ONEUI-Port-IMGS/system.img`
  showed SHA-256 `a1ed3fc531bfbcb7ace06ac3664be25af7cd6f04ddbd6af3ca3522e731fd6a41`
  (the unpatched Round 3 image from `06:00`, with original
  `libvibratorservice.so` SHA-256 `fae2f87c...`), even though the staged tree
  at `/data/DNA/DNA_ONEUI-Staged/system/system/lib64/libvibratorservice.so`
  already had the Round 7 patch (`63c5633c...`).
- `vendor.img` (Round 6) worked on that boot: `StartBatteryService` and
  `startCoreServices` passed on every `system_server` restart.
- Repacked `system.img` from the staged tree via a temporary file and `mv`,
  ran `fsck.erofs`, and loop-mount verified all 8 patched offsets
  (`1400805211000014`), SELinux label (`u:object_r:system_lib_file:s0`),
  properties, cgroup config, VINTF matrix (`182/182` optional), and `napproxyd`
  entries. Final output matches Round 7 checksum
  `eb34c496498f8f96f1715f3a99b409cd28f6de125ce8920e62a1e1d5bd2f0f5c`.

### 8. Remaining `getSehHal()` callers in `libvibratorservice.so` (Round 8)

- After flashing the verified Round 7 `system.img`, `supportsHapticEngine()`
  no longer crashed.
- `system_server` then crashed in the next unpatched `getSehHal()` caller:
  `android::vibrator::AidlHalWrapper::hasFeature(android::String16 const&)+220`
  (`SIGSEGV`, null dereference at `0x1b4cc`).
- Disassembled and patched all 11 remaining `getSehHal()` callers in
  `system/system/lib64/libvibratorservice.so` so all 19/19 call sites return
  safe `HalResult::ok(...)` values without touching the missing Samsung
  `ISehVibrator` extension:
  - `hasFeature` (`0x1b4bc`): `HalResult<bool>::ok(false)` (`mov w20, #0; b 0x1b508`)
  - `getNumberOfPrebakedHapticPattern` (`0x1bae4`): `HalResult<int>::ok(0)` (`mov w20, #0; b 0x1bb2c`)
  - `getAmplitudeList` (`0x1bed0`): `HalResult<vector<int>>::ok({})` (zero `[x19..x19+0x40]`, `x20=x24=0`, `b 0x1bf80`)
  - 8 `void` methods (`setAmplitude` `0x1b5e0`, `setFrequencyType` `0x1b6d0`,
    `performHapticEngine` `0x1b7c4`, `performCommonInputff` `0x1b8cc`,
    `performPrebakedHapticPattern` `0x1b9dc`, `setForceTouchAmplitude` `0x1bbf0`,
    `setFolderStatus` `0x1bce0`, `setFolderTentModeStatus` `0x1bdd0`):
    zero `[sp+0x10]` and `[sp+0x8]`, jump to each function's `HalResult<void>::ok()` block.
- Repacked only `system.img` to
  `/storage/emulated/0/DNA/DNA_X6871-ONEUI-Port-IMGS/system.img`
  (`834e8d6cbd5f496e3f4ac408446eca9655ba0d2efd23ff8b7d1305a743388c5c`,
  `3461050368` bytes). Loop-mount verified `libvibratorservice.so` SHA-256
  `e61fa9f32fb666552d34930a59ba290c4125279543ead9b2f921a048353648b8` and
  SELinux label `u:object_r:system_lib_file:s0`.

### 9. Disable incompatible stock `IFingerprint/default` in `odm.img` (Round 9)

- Round 8 fixed `libvibratorservice.so` completely: zero vibrator crashes in
  `pm9.bin`.
- `system_server` then crashed in `FingerprintHandler` with
  `java.lang.IllegalArgumentException` inside
  `vendor.samsung.hardware.biometrics.fingerprint.ISehFingerprint$Stub$Proxy.sehRequest`,
  called from `SemFpBaseRequestClient.startHalOperation()` during
  `FingerprintInternalEnumerateClient`.
- Stock X6871's `IFingerprint/default` HAL (declared in
  `odm/etc/vintf/manifest/fingerprint-default.xml` and started by
  `odm/etc/init/fingerprint-default.rc`) returns a non-Samsung binder
  extension, so OneUI's `sehRequest()` transaction fails with
  `STATUS_BAD_VALUE` (`IllegalArgumentException`) and brings down
  `system_server`.
- For minimal boot without patching `services.jar`, emptied
  `odm/etc/vintf/manifest/fingerprint-default.xml` and added `disabled` to
  `service vendor.fingerprint-default` in `odm/etc/init/fingerprint-default.rc`.
  `odm/etc/selinux/precompiled_sepolicy` (`1945908` bytes) stays untouched.
- Repacked only `odm.img` to
  `/storage/emulated/0/DNA/DNA_X6871-ONEUI-Port-IMGS/odm.img`
  (`abf09f967c8afce0ec40683ce7baed27022eed3ec5dace506783edcf8390df23`,
  `946610176` bytes). Note: fingerprint will stay disabled until a proper
  `ISehFingerprint` shim or HAL wrapper is built after boot succeeds.

### 10. Allow `system_server` to set `wifi_log_prop` (Round 10)

- Round 9 fixed `FingerprintHandler` completely and reached
  `StartBootPhaseSystemServicesReady` (boot phase 500).
- `system_server` then crashed with
  `java.lang.RuntimeException: failed to set system property "vendor.wifi.dualconcurrent.interface" to "wlan0"`
  inside `SemWifiApChipInfo.checkWifiSharingAndPowerSave()`.
- `cr10.bin` showed the exact SELinux denial:
  `source_context=u:r:system_server:s0, target_context=u:object_r:wifi_log_prop:s0`.
- Added `(allow system_server wifi_log_prop (property_service (set)))` to
  staged `odm/etc/selinux/odm_sepolicy.cil` (breaking the hardlink first),
  recompiled `odm/etc/selinux/precompiled_sepolicy` with
  `/system/bin/secilc -M true -m -G -N -c 33` (keeping `debug_adb_root.cil`
  included), and refreshed the `.sha256` stamps.
- Repacked only `odm.img` to
  `/storage/emulated/0/DNA/DNA_X6871-ONEUI-Port-IMGS/odm.img`
  (`768088a81f3d519889e2b4a786b1414487128289c8f247d27e92ea39cca28c05`,
  `946610176` bytes). Verified `odm_sepolicy.cil` (`216` B),
  `precompiled_sepolicy` (`1945920` B), and Round 9 fingerprint disablement on
  the loop-mounted image.

### 11. Port Samsung `service_manager` add rules from OneUI vendor policy (Round 11)

- Round 10 fixed `vendor.wifi.dualconcurrent.interface` completely: OneUI 9
  booted through `startOtherServices`, `boot_progress_ams_ready`,
  `enableScreen:true`, `onBootComplete`, `LOCKED BOOT COMPLETED`,
  `USER UNLOCKED`, and `com.android.phone`. `adbd` was also started
  (`init: Shutdown service: adbd` on reboot).
- The device rebooted because `RescueParty WARM_REBOOT by com.sec.sve`
  triggered after `com.sec.sve` (`SecVideoEngineService`) crash-looped on
  `java.lang.SecurityException: SELinux denied for service.` inside
  `ServiceManager.addService()`.
- `SveService` is labeled `u:object_r:Sve_service:s0` (part of
  `system_app_service_type`), and OneUI placed the `service_manager (add)`
  rules for `system_app` and `system_server` inside its own
  `vendor_sepolicy.cil` (absent on stock X6871 vendor).
- Added the `system_app_service_type` rule plus the Samsung `system_app` and
  `system_server` `service_manager (add)` rules (stripped of `_202604`) into
  staged `odm/etc/selinux/odm_sepolicy.cil`, keeping Round 10's
  `wifi_log_prop` rule and `debug_adb_root.cil`.
- Recompiled `odm/etc/selinux/precompiled_sepolicy` (`1945083` bytes) with
  `/system/bin/secilc -M true -m -G -N -c 33` and repacked only `odm.img` to
  `/storage/emulated/0/DNA/DNA_X6871-ONEUI-Port-IMGS/odm.img`
  (`82dd16e2a5613433e42dce0cf163472939f8d75bc0e9b396741c8af76a6ef121`,
  `946614272` bytes).

### 12. Allow `hal_health_default` to call stock `IThermal/default` (Round 12)

- Round 11 fixed `com.sec.sve` and `RescueParty` completely: OneUI 9 reached
  `sys.boot_completed=1`, `vold unlockCeStorage SUCCESS`, and
  `ActivityManager: !@Boot: bootcomplete`. Apps (`gms`, `phone`, `rampart`,
  `cidmanager`) started normally and the UI displayed.
- `cr12.bin` showed `hal_health_default` (`vendor.samsung.hardware.health-service`)
  being denied `service_manager (find)` on `hal_thermal_service`
  (`android.hardware.thermal.IThermal/default`) every 100ms, matching the
  charging error dialog shown on screen.
- Added `service_manager (find)`, bidirectional `binder (call transfer)`, and
  `fd (use)` between `hal_health_default` and `hal_thermal_default` in staged
  `odm/etc/selinux/odm_sepolicy.cil`.
- Recompiled `odm/etc/selinux/precompiled_sepolicy` (`1945143` bytes) with
  `/system/bin/secilc -M true -m -G -N -c 33` and repacked only `odm.img` to
  `/storage/emulated/0/DNA/DNA_X6871-ONEUI-Port-IMGS/odm.img`
  (`b12cdf3281d86ce57603df91da9a17f2c2df4d03c5185f93e8879e6cf0a86722`,
  `946614272` bytes).
- Separate loop cause in `pm12.bin`: after `bootcomplete`,
  `UserDataPreparer.prepareUserDataLI()` triggered
  `RecoverySystem.bootCommand(--prompt_and_wipe_data, --reason=failed to prepare internal storage for system user)`
  with no matching `vold` or `installd` SELinux denial in `cr12.bin`. Recommend
  installing onto a clean DSU userdata partition on the next test.

### 13. Fix `persist.sys.usb.config` override in `product/etc/build.prop` (Round 13)

- Round 12 booted cleanly to `bootcomplete` and Setup Wizard with zero
  `system_server` crashes, zero `RescueParty` reboots, zero
  `UserDataPreparer` errors, and no `hal_health_default` -> `IThermal/default`
  denials in `cr13.bin`. Only two minor SELinux denials remained in the boot
  log (`bluetooth` -> `ISehVaultKeeper`, `init` -> `power_off_reset_reason.txt`).
- Found why USB ADB never enumerated despite `ro.debuggable=1`,
  `ro.adb.secure=0`, and `persist.sys.usb.config=adb` in `system/build.prop`:
  line 144 of `product/etc/build.prop` overrode it with
  `persist.sys.usb.config=sec_charging`, which stock `init.mt6895.usb.rc` does
  not configure.
- Changed line 144 of staged `product/etc/build.prop` (breaking the hardlink
  first) to `persist.sys.usb.config=adb` and repacked only `product.img` to
  `/storage/emulated/0/DNA/DNA_X6871-ONEUI-Port-IMGS/product.img`
  (`ff0582cedd5a84d8eca417024d146f01d410d498942b32923c70ba192ca37a6f`,
  `1573928960` bytes).
- Once ADB comes up on Setup Wizard, `com.samsung.android.themecenter`
  (`IllegalStateException: openDatabase must be called before calling this method`),
  the Setup Wizard loading hang, and the charging dialog can be inspected and
  fixed live with `adb root`.

### 14. Live ADB bring-up, `themecenter` fix, and remaining findings (Round 14)

- Round 13 booted OneUI 9 (`CP2A.260605.016.M076BXXS5CZK4`) to
  `sys.boot_completed=1`, SELinux `Enforcing`, `sys.usb.config=adb`, and live
  `adb root` (`u:r:su:s0`).
- Live fix applied and verified after soft reboot (`stop; sleep 2; start`):
  - Created `/data/overlays/preferences` (`system:system`, `0775`) so
    `com.samsung.android.themecenter` stops crashing with
    `IllegalStateException: openDatabase must be called before calling this method`
    (verified PID `6511` stays alive with zero crashes).
  - Created `/data/log/summary` (`system:log`, `0775`) for `LsLogSummary` and
    `SecSetupWizard` logging.
- Remaining issues diagnosed from the 10.6 MB live `logcat` (to be baked into
  the next image repack):
  - `audioserver` aborts during output effect creation with
    `Could not parse effect configuration in any of the default locations`
    because OneUI's `libeffectsconfig.so` looks for `audio_effects_sec.xml`
    instead of stock's `audio_effects.xml` (both `vendor/etc/audio_effects.xml`
    and `system/etc/audio_effects.xml` are valid XML).
  - Charging dialog comes from `PowerUI.ChargerCompatUI: showIncompatible`
    (and `BSOHChargingDataCollector` missing `/sys/class/power_supply/battery/support_functions`
    on stock MTK kernel).
  - `SecSetupWizard` launches `SetupWizardPreActionActivity` while user 0
    reports `UsageStatsService: Failed to report event for locked user 0` and
    `Invalid resource ID 0x00000000`.
  - `dumpstate` aborts in `removeOldFiles` (benign crash-reporting cleanup).
- Round 14 live follow-up (`adb unroot` -> `shell` verified `settings`, `pm`,
  `am`, and `dumpsys` work; `u:r:su:s0` failed with `translate fd failed`
  because `system_server` lacks `(allow system_server su (fd (use)))`):
  - Marked `device_provisioned=1` and `user_setup_complete=1`, disabled both
    `com.sec.android.app.SecSetupWizard` and `com.google.android.setupwizard`,
    and sent `HOME`. Android landed on `com.android.settings/.FallbackHome`.
  - `dumpsys user` and `dumpsys mount` confirmed why both Setup Wizard and Home
    hang: user 0 is stuck in `State: RUNNING_LOCKED` (`CE unlocked users: []`,
    `System unlocked users: []`), even though `cmd lock_settings verify`
    succeeds (`Lock credential verified successfully`).
  - `/data/misc_ce/0` still shows encrypted `fscrypt` ciphertext filenames
    from `07:56` (Round 11's RescueParty boot), `/data/misc/vold/user_keys/ce/0/current`
    is also from `07:56`, `/data/system/locksettings.db` is from `08:04`, and
    `/data/system_de/0/spblob/` does not exist. Reinstalling onto a **fresh,
    clean DSU userdata** fixes the mismatched CE key state.
  - `dumpsys battery` reports real hardware readings (`92%`, `4336 mV`,
    `24.1 C`, `274600 uA`, `status: 2`, `USB powered: true`). The
    `PowerUI.ChargerCompatUI: showIncompatible` notice is from PC USB reporting
    `charge_type:0, charger_type:0`.
  - Minor `vold` denial logged every minute: `ioctlcmd=0xf520` on `/data`
    (`getUsedF2fsFileNode -> errno=13 Permission denied`).

### 15. Bake Round 14 live fixes into `vendor.img` and `odm.img` (Round 15)

- `vendor.img`: copied `vendor/etc/audio_effects.xml` to
  `vendor/etc/audio_effects_sec.xml` (`0644`, `u:object_r:vendor_configs_file:s0`)
  so OneUI's `libeffectsconfig.so` stops aborting `audioserver` in
  `AudioPolicyEffects`. Verified `vendor.samsung.hardware.health-service` and
  `libcpx.so` remain intact with their SELinux labels.
- `odm.img`:
  - Added `mkdir /data/overlays/preferences 0775 system system` and
    `mkdir /data/log/summary 0775 system log` under `on post-fs-data` in
    `odm/etc/init/fingerprint-default.rc` so `com.samsung.android.themecenter`
    no longer crashes on a clean boot.
  - Added `(allow vold system_data_root_file (dir (ioctl)))` to
    `odm/etc/selinux/odm_sepolicy.cil` to stop the minute-by-minute
    `getUsedF2fsFileNode errno=13` denial.
  - Added `(allow system_server su (fd (use)))` to debug-only
    `New-Fixes/odm/etc/selinux/debug_adb_root.cil` so `cmd` and `dumpsys`
    work under `adb root` without `translate fd failed`.
  - Recompiled `odm/etc/selinux/precompiled_sepolicy` (`1945155` bytes) with
    `/system/bin/secilc -M true -m -G -N -c 33`.
- Repacked only `vendor.img`
  (`5328f50292ed280ec4909be6796afbe186948ab63d003a7161190f3244a80566`,
  `975290368` bytes) and `odm.img`
  (`a846dac170941d73b76769df9d8007bf8b159e60f2f8e0b8c774d143ff847e4c`,
  `946614272` bytes) to `/storage/emulated/0/DNA/DNA_X6871-ONEUI-Port-IMGS/`.
- Important for DSU testing: flash on a fresh, clean DSU userdata partition
  so `vold` creates matching `de/0`, `ce/0`, and `spblob` keys instead of
  leaving user 0 in `RUNNING_LOCKED`.

### 16. Full 5-image repack and verification (Round 16)

- Live Round 15 verification (`96,784` lines of logcat): `audioserver`
  `EffectsConfig` errors `0`, `hal_health_default` -> `hal_thermal_service`
  denials `0`, `com.sec.sve` / `RescueParty` `0`, `libvibratorservice.so` `0`,
  `FingerprintHandler` `0`, `system_server` crashes `0`, `sys.boot_completed=1`,
  SELinux `Enforcing`, `adb root` active.
- Repacked all 5 EROFS images cleanly into
  `/storage/emulated/0/DNA/DNA_X6871-ONEUI-Port-IMGS/` with original DNA UUIDs,
  checked each with `/system/bin/fsck.erofs`, and loop-mount verified all fix
  markers and SELinux labels. All 5 SHA-256 checksums are deterministic and
  recorded in `New-Fixes/CHECKSUMS.sha256`.
- Install on a **fresh, clean DSU userdata partition** so `vold` creates
  matching `de/0`, `ce/0`, and `spblob` keys instead of reusing stale `07:56`
  keys from Round 11 (which caused `State: RUNNING_LOCKED` / `FallbackHome`).

### 17. Disable stock NFC feature XMLs in `odm.img` (Round 17)

- Round 16 boot logs (`pm17.bin`, `524276` B) showed two exact crashes:
  - `com.sec.android.app.SecSetupWizard` crash-looped `262` times with
    `java.lang.NoClassDefFoundError: com.samsung.android.nfc.adapter.SamsungNfcAdapter`
    inside `SetupWizardPreActionActivity.onCreate()`. The OneUI 9 donor
    (`SM-M076B`) ships `com.android.nfcservices-non-nfc.capex` (no NFC), while
    stock X6871's `odm.img` declared `android.hardware.nfc`,
    `android.hardware.nfc.hce`, and `android.hardware.nfc.any`.
  - `com.sec.android.sdhms` crashed `4` times with
    `java.lang.IllegalArgumentException: Unknown authority com.samsung.android.scpm.policy`,
    triggering `RescueParty WARM_REBOOT by com.sec.android.sdhms`.
    `SCPMAgent.apk` is present in `/system/priv-app/SCPMAgent/` and provides
    `com.samsung.android.scpm.policy`; it is hidden from `ContentResolver`
    while user 0 is not unlocked yet.
- `themecenter` `openDatabase` count in `pm17.bin` dropped to `0` (Round 15's
  `post-fs-data` `mkdir` fix worked).
- Emptied the 3 stock NFC XMLs in staged `odm` (breaking hardlinks first) so
  `SecSetupWizard` sees no NFC hardware and stops calling `SamsungNfcAdapter`:
  - `odm/etc/permissions/android.hardware.nfc.xml`
  - `odm/etc/permissions/android.hardware.nfc.hce.xml`
  - `odm/etc/vintf/manifest/nfc2-service-nxp.xml`
- Repacked only `odm.img` to
  `/storage/emulated/0/DNA/DNA_X6871-ONEUI-Port-IMGS/odm.img`
  (`8cc0cad1bceb5f2f589015e4c9379ac6dfa59724bfdd9cb030d8f658ed206ea6`,
  `946610176` bytes). Verified all 3 XMLs and `precompiled_sepolicy`
  (`1945155` B) on the loop-mounted image.

### 18. Merge Samsung `vendor_*` OEM UIDs/GIDs and allow `sys.tile.lazy_booted` (Round 18)

- Round 17 dropped `SecSetupWizard` `SamsungNfcAdapter` crashes from `262` to
  `0`.
- `pm18.bin` exposed the root cause behind `com.sec.android.sdhms`
  `RescueParty WARM_REBOOT`, `scloud` ("cloud assist"), `sharelive` ("quick
  share"), `beaconmanager`, `mdx.kit`, and `cmh` crashing all at once:
  `Zygote.cpp:2219: selinux_android_setcontext(5004/5006/5009/5025/5026, ...) failed`.
  Stock X6871's `vendor/etc/passwd` and `vendor/etc/group` were missing all 17
  Samsung `vendor_*` OEM UID/GID definitions (`5004` through `5959`) needed by
  `system_ext/etc/selinux/system_ext_seapp_contexts`.
  - Because `com.samsung.android.scpm` (`5009`) failed to spawn in Zygote,
    `com.sec.android.sdhms` threw `Unknown authority com.samsung.android.scpm.policy`
    10 times and triggered `RescueParty WARM_REBOOT`.
- `vendor.img`: merged all 17 non-conflicting `vendor_*` entries from OneUI's
  `vendor/etc/passwd` and `vendor/etc/group` into staged stock `vendor`
  (breaking hardlinks first).
- `odm.img`: added `(allow platform_app system_prop (property_service (set)))`,
  `(allow system_app system_prop (property_service (set)))`, and
  `(allow vold system_prop (property_service (set)))` to `odm_sepolicy.cil` to
  fix SystemUI's crash on `sys.tile.lazy_booted` and `vold`'s denial on
  `sys.is_vold_shutdown`. Recompiled `precompiled_sepolicy` (`1945179` bytes).
- Repacked only `vendor.img`
  (`661870226d87088e976fd1c77cce9c6fedaf4c5966969d0b45bddcb026ead3f7`) and
  `odm.img`
  (`888de304e386ec442e55be6fad20db5c1a7b5bcd484438bd7b757ace2b1fe890`) to
  `/storage/emulated/0/DNA/DNA_X6871-ONEUI-Port-IMGS/`.

### 19. Full unlocked boot to OneUI 9.0 Settings verified live (Round 19)

- Flashed Round 18 `vendor.img` and `odm.img` with Round 16 `system`,
  `system_ext`, and `product`:
  - `Enforcing`, `sys.boot_completed=1`, `State: RUNNING_UNLOCKED`,
    `CP2A.260605.016.M076BXXS5CZK4`, live `adb root`, landed in Settings
    (`com.android.settings/.Settings$UsbDetailsActivity`).
  - Across `139,196` lines of live `logcat`:
    - `SamsungNfcAdapter`: `0`
    - `selinux_android_setcontext`: `0`
    - `Unknown authority com.samsung.android.scpm.policy`: `0`
    - `sys.tile.lazy_booted`: `0`
    - `audioserver EffectsConfig`: `0`
    - `hal_health_default` -> `hal_thermal_service`: `0`
    - `system_server`, `SystemUI`, `SecSetupWizard`, `scloud`, `sharelive`,
      and `sdhms` crashes: `0`.
- Remaining items observed live:
  - `/vendor/bin/hw/android.hardware.nfc2-service.nxp_w` (`vendor.nfc_hal_service`)
    aborts on startup because `nfc2-service-nxp.xml` was emptied in Round 17.
    Stopped live with `stop vendor.nfc_hal_service`; add `disabled` to
    `vendor/etc/init/nfc2-service-nxp.rc` on the next `vendor.img` repack.
  - Battery capacity shows `Rated: 5830, Typical: 6000` in
    `dumpsys batterystats` from donor RRO
    `/product/overlay/framework-res__a07xddxx__auto_generated_rro_product.apk`,
    while `Estimated battery capacity: 500 mAh` comes from stock MTK kernel
    reporting `charge_full` / `charge_full_design` as `500000` (10 uAh units).
    Not patched in-place to respect the no-APK-patching rule; needs either a
    minimal custom RRO (`config_battery_rated/typical` -> `5000`) or kernel/HAL
    scaling (`500000` -> `5000000` uAh) on the next repack.
  - `com.samsung.android.themecenter` still logs `openDatabase` early on boot
    (`2` crashes) before user 0 unlocks; harmless once unlocked.

### 20. Live SIM / RIL diagnosis (Round 20)

- Live `radio` buffer (`10,218` lines) showed `mtkfusionrild` already read the
  Jio USIM (`vendor.gsm.ril.fulluicctype=USIM`, `mccmnc=405860`,
  `preiccid_0=8991860`) and registered on Jio True5G NR (`nr_arfcn=634080`,
  `ssRsrp=-103 dBm`, `ssSinr=7 dB`).
- `RILJ` linked cleanly to all standard stock AIDL radio HALs (`RADIO 2.0`,
  `DATA/MESSAGING/MODEM/NETWORK/SIM/VOICE 2.3`, `IRadioConfig 2.3`). `SEM_RILJ`
  disabled the 4 missing Samsung extensions (`SEH_NETWORK`, `SEH_DATA`,
  `SEH_SIM`, `SEH_MESSAGING`).
- At cold boot, `mtkfusionrild` fired `SIM_STATUS_CHANGED_IND` at `14:28:29.3`,
  7 seconds before `com.android.phone` linked (`14:28:36.169`), so
  `UiccController` never called `GET_SLOT_STATUS` or `GET_SIM_STATUS`.
- Live test (`stop vendor.ril-daemon-mtk; sleep 2; start vendor.ril-daemon-mtk`
  while `com.android.phone` is running, zero APK patching):
  - `GET_SLOT_STATUS` succeeded (`CARDSTATE_PRESENT`,
    `iccid=89918600400111878214`, `logicalSlotIndex=0`).
  - `ServiceStateTracker` moved from `OUT_OF_SERVICE` to `IN_SERVICE` on both
    voice and data: `NR_SA` (`rat=20`), `BAND_78`, `mCellBandwidths=[100000]`,
    `IsVoiceCallAvailable=true`, `mOperatorAlphaLongRaw=Jio True5G`,
    `gsm.network.type=NR_SA`.
  - Remaining gap: `mtkfusionrild`'s `RfxRoot` rejected
    `RFX_MSG_REQUEST_GET_SIM_STATUS(50503)` (`getIccCardStatusResponse: Invalid response`
    -> `CommandException: RADIO_NOT_AVAILABLE`) during the restart transition,
    and `UiccController` did not retry after `RADIO_STATE_ON`, leaving
    `mSimState[0]=UNKNOWN`.

### 21. Bake one-shot `vendor.ril-daemon-mtk` boot restart into `odm.img` (Round 21)

- Added `on property:sys.boot_completed=1` -> `restart vendor.ril-daemon-mtk`
  to `odm/etc/init/fingerprint-default.rc` so `mtkfusionrild` re-fires
  `SIM_STATUS_CHANGED_IND` and `RADIO_STATE_CHANGED` after `com.android.phone`
  has linked, bringing Jio True5G NR SA `IN_SERVICE` and `GET_SLOT_STATUS`
  ICCID automatically on boot with zero APK patching.
- Checked `vendor/etc/init/nfc2-service-nxp.rc`: `vendor.nfc_hal_service`
  already had `disabled` (so `vendor.img` stayed bit-for-bit identical at
  `661870226d87088e976fd1c77cce9c6fedaf4c5966969d0b45bddcb026ead3f7`; it is
  started separately by `vendor.tran_nfc_hal_launcher`).
- Repacked `odm.img`
  (`bc9d31af849a7c26c219dc1b7175c66a33008d7be699c88c5e041c71977a30bd`) to
  `/storage/emulated/0/DNA/DNA_X6871-ONEUI-Port-IMGS/` and verified with
  `fsck.erofs` and a read-only loop mount.
- Still open (documented in Round 19/20, no APK patching performed):
  - `IRadioSim/slot1` proxy to retry `GET_SIM_STATUS` after `RADIO_STATE_ON`
    (fixes `mSimState[0]=UNKNOWN`).
  - `IHealth` / `ISehHealth` HAL shim to fix `getProperty(4)` returning
    `LONG_MIN` and scale `charge_full` `500000` -> `5000000` uAh, plus a
    standalone RRO overlay for Settings' `Typical: 6000` -> `5000 mAh` label.
  - Disable `vendor.tran_nfc_hal_launcher` in `vendor` to silence the NFC
    HAL `SIGABRT`.
- Live verification after flashing Round 21 `odm.img`:
  - `Enforcing`, `sys.boot_completed=1`.
  - Automatic boot-order restart brought `JIO 4G` LTE Band 40 `IN_SERVICE`
    without manual commands (`mVoiceRegState=0(IN_SERVICE)`,
    `mDataRegState=0(IN_SERVICE)`, `mOperatorAlphaLongRaw=JIO 4G`,
    `rRplmn=405860`, `IsVoiceCallAvailable=true`, `gsm.network.type=LTE,Unknown`).
  - `dumpsys battery` reports real values (`level: 86`, `4241 mV`, `28.5 C`,
    `status: 2`, `USB powered: true`), while
    `BatteryService_BatteryPropertiesRegistrar` still logs `LONG_MIN`
    (`-9223372036854775808`) on `getProperty(1)` and `getProperty(3)`
    (and `getProperty(4)` in Round 20).

### 22. Deep read-only log audit before next stock repack (Round 22)

No device files, APKs, or images were modified in this round. Full logs were
dumped from the live OneUI 9.0 boot (`Enforcing`, `CP2A.260605.016.M076BXXS5CZK4`,
`logcat_all`: 53,213 lines, `logcat_crash`: 279 lines, `logcat_radio`: 3,611
lines, `dmesg`: 21,608 lines, `events`: 973 lines) to queue HAL, init, and
SELinux fixes for the next stock-side repack.

#### Native crashes (crash buffer)

- `android.hardware.nfc2-service.nxp_w` (5x `SIGABRT`,
  `Check failed: status == STATUS_OK`): `vendor.nfc_hal_service` is already
  `disabled` in `vendor/etc/init/nfc2-service-nxp.rc`, but is launched by
  `vendor.tran_nfc_hal_launcher` in
  `/vendor/etc/init/vendor.transsion.nfc-service.rc`.
  Fix for next repack: mark `vendor.tran_nfc_hal_launcher` `disabled` in
  `vendor` (and silence `insmod /vendor/lib/modules/tms_device_modules.ko` in
  `vendor/etc/init/init.thn31.nfc.rc:15`).
- `/system/bin/dumpstate` (1x `SIGABRT` in `removeOldFiles`): uncaught
  `filesystem_error: in posix_stat ... Permission denied` on `/data/log/...`.
  Fix for next repack: fix `/data/log` creation/labeling in `odm_sepolicy.cil`
  and init.

#### Java crashes and ANRs

- `com.samsung.android.themecenter` (1x `IllegalStateException: openDatabase
  must be called before calling this method`, plus 32x `SharedPreferencesImpl`
  errors for `/data/overlays/preferences/`).
  Root cause from `dmesg`: `mkdir /data/overlays/preferences 0775 system system`
  in `/odm/etc/init/fingerprint-default.rc:11` fails during `post-fs-data`.
  (Same for line 12: `mkdir /data/log/summary 0775 system log` fails with
  `lstat() failed: Permission denied`.)
- Zero ANRs in `events` buffer (`am_anr` empty). Zero `RescueParty` resets
  (only `Factory reset disabled status: true`). Zero `Watchdog` timeouts.

#### Init service crash loops and `dmesg` failures

- `imsd` exited status 1 (5x in `dmesg`, triggers
  `process with updatable components 'imsd' exited 4 times in 4 minutes`):
  `Could not create socket 'imsd': Failed to bind socket 'imsd': Permission
  denied`. Matches 5x `init -> socket_device (sock_file) {create}` denials.
- `connsyslogger` exited status 1 (6x in `dmesg`): denied setting
  `vendor.pullFWlog` (`u:object_r:vendor_default_prop:s0`).
- `scs` exited status 255 (3x in `dmesg`).
- 3 unexported property trigger parse failures in `dmesg`:
  - `/vendor/etc/init/hw/init_conninfra.rc:39` (`persist.vendor.connsys.coredump.mode`)
  - `/vendor/etc/init/hw/init.modem.rc:32` (`ro.tr_net.upload.mark.support`)
  - `/vendor/etc/init/vendor.mediatek.hardware.mtkpower@1.0-init.rc:1366`
    (`persist.tr_powerhal.lmode.model`)
- `audioserver` (6x) and `bootanim` (3x) denied setting
  `persist.audio.sales_code` and `persist.audio.isfmactive`
  (`u:object_r:audio_prop:s0`).
- Expected read-only `mkdir` errors on unused mountpoints (`/tranfs`,
  `/storage/usbotg`, `/cache/*`, `/efs/*`).

#### SELinux denials in `dmesg` (35 unique, 68 total)

Top actionable denials for `odm_sepolicy.cil`:
- `init_insmod_sh -> proc_cmdline (file) {read}` (11x)
- `system_server -> system_data_file (file) {ioctl}` (7x)
- `init -> socket_device (sock_file) {create}` (5x, blocks `imsd`)
- `bluetooth -> mdlog_data_file (dir) {search}` (4x)
- `init -> proc (file) {write}` (3x)
- `ddexe -> ttyGS_device (chr_file) {read write}` (3x)
- `perfmond -> proc_uptime (file) {read}` (3x)
- `system_server -> efs_file (dir) {search}` (2x)
- `system_server -> mdlog_data_file (dir) {read}` (2x)
- `hal_health_default -> efs_file (dir) {search}` (1x)
- `system_server -> sysfs_batteryinfo (file) {read}` (1x)
- `platform_app -> exported_wifi_prop (file) {read}` (1x)
- `mtk_hal_bluetooth -> efs_file (dir) {search}` (1x)
- `vendor_init -> system_data_file (dir) {write}` (1x, blocks `mkdir /data/overlays/preferences`)
- `vendor_init -> mdlog_data_file (dir) {search}` (1x)

#### Top error spam in `logcat_all`

- `SystemServiceRegistry` (726x): includes 30x `No service published for: dropbox`.
- `vold-log` (322x, 300x `writeLogLine : log+fd fail` opening `/data/log/vold-dump_00: Permission denied`).
- `ServiceManager` (281x).
- `SQLiteDatabase` (248x) / `SQLiteLog` (58x).
- `[SS]BattUtils` (245x): missing Samsung sysfs nodes (`support_functions`, `qr_code`, `battery_cycle`).
- `LsLogSummary` (115x): `Failed to prepare dir : /data/log/summary/`.
- `AppWidgetXmlUtil` (125x): missing `semMonotoneInfo` / `semColorfulInfo` attributes.
- `system_server` (59x `No package ID 7f found for resource ID 0x7f080750`).
- `KeyguardClockInteractor` (53x `No clock is available`).
- `SharedPreferencesImpl` (48x, `/data/overlays/preferences/...`).
- `ccci_fsd(1)` (55x), `AT_Distributor`/`ATD` (47x each), `connsyslogger` (45x), `TlcKM` (42x), `HYPER_NATIVE_INTF` (39x), `C2MtkVdec` (35x), `NetlinkUtils` (35x).

#### Radio / SIM and Battery / Health status (still open, HAL-level)

- `IHealth/default` responds directly over binder (level `87`, status `2`,
  current/charge_counter readable), but
  `BatteryService_BatteryPropertiesRegistrar.getProperty(1/3/4)` still returns
  `LONG_MIN` (`-9223372036854775808`).
- `vendor.samsung.hardware.health-service` still logs
  `sehtBinder.get() is null` (no `ISehThermal/default` registered).
- Stock MTK kernel exposes `charge_full` and `charge_full_design` as `500000`
  (reported as `500 mAh` in `batterystats`). Donor RRO reports `Typical: 6000`.
- `mtkfusionrild`: `GET_SLOT_STATUS` sees Jio USIM (`CARDSTATE_PRESENT`,
  `iccid=89918600400111878214`) and `JIO 4G` LTE / `Jio True5G` NR SA register
  `IN_SERVICE` after RIL restart, but `librilfusion.so`
  `radioSim::getIccCardStatusResponse` (`0xed090`) hits `Invalid response`
  (`RfxRoot` rejected `RFX_MSG_REQUEST_GET_SIM_STATUS(50503)` on slot 1 /
  during restart), leaving `mSimState[0]=UNKNOWN` and `defaultSubId=-1`.
  `SEM_RILJ` also logs `SEH_DATA for slot1 is disabled` (7x).

### 23. Apply Round 22 audit fixes and repack `system.img`, `vendor.img`, `odm.img` (Round 23)

Applied on Stock ROM (`X6871-16.3.0.155SP22(IN009PF001AZ)`) and persisted in
`New-Fixes/src/apply_oneui_fixes.py`. Zero APKs or JARs were patched.

- `system.img` (`f8baed9e49d65b03808746de3102c157d2cc04faa56d62652cbaca7bbc22853a`, `3461050368` B):
  - Added `/dev/socket/imsd u:object_r:dnsproxyd_socket:s0` to
    `system/system/etc/selinux/plat_file_contexts` so `init` can bind the
    `imsd` socket (stops 5x `imsd` exit 1 crash loop).
  - Moved `mkdir /data/overlays/preferences 0775 system system` and
    `mkdir /data/log/summary 0775 system log` into
    `system/system/etc/init/hw/init.rc` right after `/data/overlays` and
    `/data/log` so they run under `init` instead of `vendor_init` (fixes
    `themecenter` `openDatabase` crash, `SharedPreferencesImpl` errors, and
    `LsLogSummary` dir prep errors).
- `vendor.img` (`241854f9bd9426ecd6b971c22dfb7b2cd78c4520924a3a548be0f9de7782f7db`, `975290368` B):
  - Added `disabled` to `service vendor.tran_nfc_hal_launcher` in
    `vendor/etc/init/vendor.transsion.nfc-service.rc` (stops 5x
    `android.hardware.nfc2-service.nxp_w` `SIGABRT`).
  - Commented out missing `insmod /vendor/lib/modules/tms_device_modules.ko` in
    `vendor/etc/init/init.thn31.nfc.rc`.
  - Fixed stock `on property:property:persist.vendor.connsys.coredump.mode=0`
    typo in `vendor/etc/init/hw/init_conninfra.rc`.
- `odm.img` (`3a9e4319c971fecb4bd88330ebf4f6d74dd2cb43094cbfdc45a881f80d2ab6f9`, `946614272` B):
  - Removed the two `mkdir` lines from `odm/etc/init/fingerprint-default.rc`
    (moved to `system/system/etc/init/hw/init.rc`). Kept the Round 21
    `on property:sys.boot_completed=1` -> `restart vendor.ril-daemon-mtk`
    trigger.
  - Appended 14 SELinux `allow` rules to `odm/etc/selinux/odm_sepolicy.cil`
    covering `init_insmod_sh proc_cmdline`, `audioserver`/`bootanim`
    `audio_prop`, `connsyslogger vendor_default_prop`, `bluetooth`/
    `system_server mdlog_data_file`, `system_server`/`hal_health_default`/
    `mtk_hal_bluetooth efs_file`, `system_server sysfs_batteryinfo`,
    `system_server system_data_file ioctl`, `platform_app exported_wifi_prop`,
    `perfmond proc_uptime`, and `ddexe ttyGS_device`.
- Verification:
  - `secilc` compiled `odm/etc/selinux/precompiled_sepolicy` with zero errors.
  - `stage_and_pack.py --debug-adb --reuse-staged --only "system vendor odm"`
    exited `0`, passed `fsck.erofs` and read-only loop-mount checks, and
    confirmed each changed line inside the packed EROFS images.
  - Not yet booted on DSU.
- Still blocked on missing local Android NDK / `clang` toolchain (no APK
  patching done):
  - Custom `IHealth`/`ISehHealth` HAL shim for `getProperty(1/3/4)`
    `LONG_MIN` and `charge_full` `500000` -> `5000000` uAh scaling (plus
    standalone RRO for `Typical: 6000` -> `5000 mAh`).
  - Custom `IRadioSim/slot1` proxy to retry `GET_SIM_STATUS` after
    `RADIO_STATE_ON` (fixes `mSimState[0]=UNKNOWN`).

### 24. Deep read-only log audit after flashing Round 23 (Round 24)

No device files, APKs, or images were modified in this round. Full logs were
dumped from the live Round 23 OneUI 9.0 boot (`Enforcing`,
`CP2A.260605.016.M076BXXS5CZK4`, `sys.boot_completed=1`, `uptime 3 min`,
`logcat_all`: 167,690 lines, `logcat_crash`: 104 lines, `logcat_radio`: 8,008
lines, `dmesg`: 22,713 lines, `events`: 5,128 lines).

#### Verified wins from Round 23

- `android.hardware.nfc2-service.nxp_w` `SIGABRT`: dropped from 5x to 0x.
- `imsd` exit 1 crash loop: dropped from 5x to 0x (`init.svc.imsd=running`).
- `/data/overlays/preferences` (`drwxrwxr-x system system`) and
  `/data/log/summary` (`drwxrwxr-x system log`) are now created cleanly at
  boot with 0 `dmesg` errors.
- Vendor `.rc` `ParseTriggers()` errors: dropped from 3x to 0x.
- `tms_device_modules.ko` `insmod` error: dropped from 1x to 0x.
- `audioserver`/`bootanim` `audio_prop` denials: dropped from 9x to 0x.
- `init_insmod_sh proc_cmdline` denials: dropped from 11x to 0x.
- `hal_health_default efs_file` and `system_server sysfs_batteryinfo` denials:
  dropped to 0x.
- Total crash buffer shrunk from 64 KB (Round 22) to 23 KB. Zero ANRs, zero
  `RescueParty` resets, zero `Watchdog` timeouts.

#### Remaining crashes (crash buffer)

- Native (1x): `/system/bin/dumpstate` `SIGABRT` in `removeOldFiles`
  (`posix_stat: Permission denied` on `/data/log/...`).
- Java (1x): `com.samsung.android.themecenter` `IllegalStateException:
  openDatabase must be called before calling this method`.

#### Remaining init service exits and SELinux denials (`dmesg`: 53 unique, 255 total)

- `perfmond` exited status 0 (30x) and `init -> socket_device (sock_file)
  {create}` (38x): missing `plat_file_contexts` labels for
  `/dev/socket/perfmond`, `/dev/socket/perfmon_send`, and
  `/dev/socket/vendor.bip_ap`.
- `connsyslogger` exited status 1 (31x): denied
  `connsyslogger -> consyslog_data_file (dir) {search}` (31x) and
  `connsyslogger -> sysfs_boot_info (file) {read}` (9x).
- `scs` exited status 255 (3x) and `SMD-daemon` exited status 255 (2x).
- Other top actionable denials for `odm_sepolicy.cil`:
  - `system_server -> system_data_file (file) {ioctl}` (38x)
  - `system_app -> at_distributor (unix_stream_socket) {connectto}` (22x)
  - `priv_app -> system_data_file (dir) {read}` (4x)
  - `platform_app_36 -> sec_data_file (dir) {search}` (4x)
  - `system_app -> cgroup (dir) {search}` (3x)
  - `init -> property_data_file (file) {ioctl}` (3x)
  - `hal_health_default -> sysfs_tran_auto_test (dir) {search}` (2x)
  - `hal_health_default -> block_device (dir) {search}` (2x)
  - `hal_health_default -> boot_status_prop (file) {read}` (1x)
  - `system_app -> system_data_file (dir) {read}` (2x),
    `sysfs_devices_block (dir) {search}` (2x), `efs_file (dir) {search}` (2x)
  - `system_server -> mdlog_data_file (dir) {write}` (1x)
  - `mtk_hal_pq -> hal_graphics_composer_server_tmpfs (file) {read write}` (1x)

#### Top error spam in `logcat_all`

- `system_server`: 4,109x `setState is called with an earlier timestamp`, 91x
  `No package ID 7f found for resource ID`.
- `HYPER_NATIVE_INTF`: 241x `HyPerHalVersion is not Exist`, 189x
  `HyPerHalVersion is NULL`.
- `vold-log`: 300x `writeLogLine : log+fd fail` (`/data/log/vold-dump_00`).
- `[SS]BattUtils`: 302x (missing Samsung sysfs nodes).
- `connsyslogger`: 270x; `RILClient`: 138x `Connect_RILD_Internal: Connection refused`;
  `thermal_core`: 78x missing `mtk-master-charger` thermal zone;
  `KeyguardClockInteractor`: 81x `No clock is available`.

#### Deep root cause: battery `0%` in status bar and charging error

- `dumpsys battery` reports real hardware values (`level: 83`, `status: 2`,
  `health: 2`, `USB powered: true`, `voltage: 4191`, `temperature: 283`,
  `current now: 73800`, `charge counter: 415000`).
- `BatteryService_BatteryPropertiesRegistrar` returns `LONG_MIN`
  (`-9223372036854775808`) on 16/16 calls: `id:4` (10x,
  `BATTERY_PROPERTY_CAPACITY`), `id:1` (4x), `id:3` (2x). Any UI reading
  `BatteryManager.getIntProperty(4)` gets `0`.
- `PowerUI.ChargingAnimationUI` logged `notifyIndicatorPluggedIn: level=1`
  right after `ChargingAnimationCtrl` saw `level=83`.
- Charging error popup is `PowerUI.ChargerCompatUI: showIncompatible` on PC
  USB (`charge_type:0, charger_type:0, online:0`).
- `sehhealth-service` logs `sehtBinder.get() is null` (27x) and
  `/dev/block/paramcan not open` (`param offset: -1, enable: 0`, 2x).

#### Deep root cause: SIM not working

- `GET_SLOT_STATUS` reads the Jio USIM (`CARDSTATE_PRESENT`,
  `iccid=89918600400111878214`) and `gsm.network.type=LTE,Unknown`.
- `RfxRoot` rejected `RFX_MSG_REQUEST_GET_SIM_STATUS(50503)`, causing 5x
  `RILC: getIccCardStatusResponse: Invalid response` and 2x
  `UiccController: Error getting ICC status ... RADIO_NOT_AVAILABLE`.
- `GsmCdmaPhone` falls back to `CARDSTATE_ABSENT`, leaving
  `mSimState[0]=UNKNOWN`, `ICCID: ""` in `isub`, and `defaultSubId=-1`.
- `SEM_RILJ` logs 75x `SEH_DATA for slot1 is disabled [PHONE0]` and 93x
  `serviceProxy == null [PHONE0]`, driving 75x
  `ACTION_DEFAULT_DATA_SUBSCRIPTION_CHANGE_FAIL` broadcasts.
- `RILClient` logs 138x `Connect_RILD_Internal: Connection refused` (Samsung
  RILD socket missing on MTK).

### 25. Apply Round 24 socket labels and SELinux rules, repack `system.img` and `odm.img` (Round 25)

Applied on Stock ROM (`X6871-16.3.0.155SP22(IN009PF001AZ)`) and persisted in
`New-Fixes/src/apply_oneui_fixes.py`. Zero APKs or JARs were patched.

- `system.img` (`76932796efde4928a16d2c1df5911285722819a62b4fab729390620bacad35ff`, `3461050368` B):
  - Added `/dev/socket/perfmond`, `/dev/socket/perfmon_send`, and
    `/dev/socket/vendor.bip_ap` labeled `u:object_r:dnsproxyd_socket:s0` in
    `system/system/etc/selinux/plat_file_contexts` (stops 38x
    `init -> socket_device {create}` denials, 30x `perfmond` restart loops,
    and `vendor.bip_ap` bind failure).
- `odm.img` (`c00fca77bc64f0f2319a5b250969d3324b717bd7b2fd34b503fcbdbf09b16b95`, `946614272` B):
  - Appended 13 SELinux `allow` rules to `odm/etc/selinux/odm_sepolicy.cil`
    covering `connsyslogger` (`consyslog_data_file`, `sysfs_boot_info`),
    `system_app` (`at_distributor`, `cgroup`, `sysfs_devices_block`,
    `efs_file`), `hal_health_default` (`sysfs_tran_auto_test`, `block_device`,
    `boot_status_prop`), `platform_app_36 sec_data_file`,
    `system_server mdlog_data_file`,
    `mtk_hal_pq hal_graphics_composer_server_tmpfs`, and
    `init property_data_file ioctl`.
- Verification:
  - `secilc` compiled `odm/etc/selinux/precompiled_sepolicy` with zero errors.
  - `stage_and_pack.py --debug-adb --reuse-staged --only "system odm"` exited
    `0`, passed `fsck.erofs` and read-only loop-mount checks, and confirmed
    all Round 25 lines inside the packed EROFS images.
  - Not yet booted on DSU.
- Still open (requires a local Android NDK / `clang` toolchain, not installed
  on this PC):
  - Native `IHealth`/`ISehHealth` HAL proxy for
    `BatteryPropertiesRegistrar.getProperty(1/3/4)` returning `LONG_MIN` and
    `charge_full` `500000` -> `5000000` uAh scaling (plus standalone RRO for
    `Typical: 6000` -> `5000 mAh`).
  - Native `IRadioSim/slot1` proxy to retry `GET_SIM_STATUS` after
    `RADIO_STATE_ON` (fixes `mSimState[0]=UNKNOWN`).

### 26. Deep read-only log audit after flashing Round 25 and missing HAL inventory (Round 26)

No device files, APKs, or images were modified in this round. Full logs were
dumped from the live Round 25 OneUI 9.0 boot (`Enforcing`,
`CP2A.260605.016.M076BXXS5CZK4`, `sys.boot_completed=1`, `uptime 1 min`,
`gsm.network.type=NR_SA,Unknown`, `logcat_all`: 91,383 lines, `logcat_crash`:
104 lines, `logcat_radio`: 5,209 lines, `dmesg`: 23,534 lines).

#### Verified wins from Round 25

- `perfmond` restart loop dropped from 30x to 0x (`init.svc.perfmond=running`,
  `/dev/socket/perfmond` and `/dev/socket/perfmon_send` created cleanly).
- `Could not create socket 'perfmond'`, `'perfmon_send'`, and
  `'vendor.bip_ap'` all dropped to 0 hits.
- `init -> socket_device (sock_file) {create}` denials dropped from 38x to 1x.
- `connsyslogger -> sysfs_boot_info` denials dropped from 9x to 0x.
- `hal_health_default` denials dropped from 5x to 0x.
- `mtk_hal_pq` denials dropped from 1x to 0x.
- Total `dmesg` SELinux denials dropped from 255 to 100 (unique: 53 to 42).
- `imsd` and `perfmond` are both `running`; `vendor.nfc_hal_service` and
  `vendor.tran_nfc_hal_launcher` are both stopped with 0 NFC crashes.

#### Remaining crashes and denials for next stock repack

- Native crash (1x): `/system/bin/dumpstate` `SIGABRT` in `removeOldFiles`
  (`posix_stat: Permission denied` on `/data/log/...`).
- Java crash (1x): `com.samsung.android.themecenter` `IllegalStateException:
  openDatabase must be called before calling this method`.
- Init exits: `connsyslogger` exited status 1 (13x, now only blocked on
  `consyslog_data_file (file/fifo_file) {create}`), `scs` exited status 255
  (3x).
- Top remaining `dmesg` denials:
  - `system_server -> system_data_file (file) {ioctl}` (19x)
  - `init -> property_data_file (file) {ioctl}` (7x)
  - `connsyslogger -> consyslog_data_file (file) {create}` (6x) and
    `(fifo_file) {create}` (2x)
  - `system_app -> mdlog_data_file (file) {create}` (5x)
  - `system_server -> apex_tethering_data_file (file) {ioctl}` (4x)
  - `system_server -> mdlog_data_file (dir) {create}` (3x) and
    `(file) {create}` (2x)
  - `system_server -> perfmond (unix_stream_socket) {connectto}` (2x)
  - `tran_tp_binder -> vndbinder_device (chr_file) {read}` (1x)

#### Missing Samsung HAL inventory probed by OneUI 9.0

Can be built as freestanding Bionic `aarch64` PIE services with the bundled
Zig `0.14.0` toolchain (`scratch/zig_tool/zig-windows-x86_64-0.14.0/zig.exe`)
following the same stub-link pattern as `X6871-COS-17-Fixes/src/build_charger_hal.py`:

- `vendor.samsung.hardware.hyper.ISehHyPer/default` (138x `HYPER_NATIVE_INTF`,
  2x `ServiceManager`)
- `vendor.samsung.hardware.sysinput.ISehSysInputDev` (85x `SysinputHALEmpty`)
- `vendor.samsung.hardware.radio.data.ISehRadioData/slot1` (22x `SEH_DATA for
  slot1 is disabled`)
- `vendor.samsung.hardware.security.vaultkeeper.ISehVaultKeeper/default` (23x)
- `vendor.samsung.hardware.tlc.kg.ISehKg/default` (17x)
- `vendor.samsung.hardware.security.engmode.ISehEngmode/default` (6x)
- `vendor.samsung.hardware.security.rtts.ISehRealTimeToken/default` (4x)
- `vendor.samsung.hardware.thermal.ISehThermal/default` (4x
  `sehhealth-service: sehtBinder.get() is null`)
- `vendor.samsung.hardware.gnss.ISehGnss/default` (1x)
- Samsung RILD socket (`RILClient`: 50x `Connection refused`).

#### Battery and SIM status (unchanged, HAL-level)

- Battery: `BatteryPropertiesRegistrar.getProperty` returned `LONG_MIN` on
  11/11 calls (`id=4`: 9x, `id=1`: 1x, `id=3`: 1x); `showIncompatible` fired
  2x on PC USB; `sehtBinder.get() is null` (4x); `param offset: -1` (2x).
- SIM: `gsm.network.type=NR_SA,Unknown` (Jio True5G registered automatically),
  but `RfxRoot` rejected `RFX_MSG_REQUEST_GET_SIM_STATUS(50503)`, causing 5x
  `getIccCardStatusResponse: Invalid response` and 2x `Error getting ICC
  status`, leaving `mSimState[0]=UNKNOWN` and `defaultSubId=-1`.

### 27. Port OneUI `ISehHyPer/default` HAL and fix remaining Round 26 SELinux denials (Round 27)

Checked OneUI donor `vendor/bin/hw/` first before building custom shims.
Found `vendor.samsung.hardware.hyper-service` (52 KB),
`vendor.samsung.hardware.sysinput-service` (254 KB), and
`vendor.samsung.hardware.tlc.kg-service` (86 KB) already present in the donor
vendor image. Stock already ships `libcrypto.so`, `libjsoncpp.so`, and
`libcpx.so`. `ISehThermal` is not a standalone binary in the donor (it lives
inside OneUI's `android.hardware.thermal-service.mediatek`).

Applied on Stock ROM (`X6871-16.3.0.155SP22(IN009PF001AZ)`) and persisted in
`New-Fixes/src/apply_oneui_fixes.py`. Zero APKs or JARs were patched.

- `vendor.img` (`984e2fb656082a3f0b0463cbfcb1d686de2513aad1ab12b372fbd12390f62310`, `975679488` B):
  - Installed OneUI's `bin/hw/vendor.samsung.hardware.hyper-service`,
    `lib64/libSamsungHyper.so`, and
    `lib64/vendor.samsung.hardware.hyper-V2-ndk.so`, each patched
    `libc++.so` -> `libcpx.so`.
  - Installed `etc/init/hyper-default-sec.rc` and
    `etc/vintf/manifest/hyper-default-sec.xml`.
  - Registered `vendor.samsung.hardware.hyper.ISehHyPer/default` in
    `vendor/etc/selinux/vendor_service_contexts` as
    `u:object_r:hal_power_service:s0` (runs in existing `hal_power_default`
    domain; targets the 138x `HYPER_NATIVE_INTF` spam).
- `odm.img` (`2ce37aa4ff78e580deba445bbbf6fb6512fd86e2561c3006263a4f04d9a769ea`, `946614272` B):
  - Appended 15 SELinux `allow` rules to `odm/etc/selinux/odm_sepolicy.cil`
    covering `connsyslogger consyslog_data_file` (`file` and `fifo_file`),
    `system_server apex_tethering_data_file ioctl`, `system_server`/
    `system_app mdlog_data_file`, `system_server dnsproxyd_socket`,
    `tran_tp_binder vndbinder_device`, and `system_app`/`system_server` <->
    `hal_power_default` (`hal_power_service` find + bidirectional binder).
- Verification:
  - `secilc` compiled `odm/etc/selinux/precompiled_sepolicy` with zero errors.
  - `stage_and_pack.py --debug-adb --reuse-staged --only "vendor odm"` exited
    `0`, passed `fsck.erofs` and read-only loop-mount checks, and confirmed
    `NEEDED: libcpx.so` on all three hyper binaries plus all 15
    `odm_sepolicy.cil` rules inside the packed EROFS images.
  - Not yet booted on DSU.
- Still open (next Zig `0.14.0` custom HAL pass):
  - `vendor.samsung.hardware.thermal.ISehThermal/default` (not a standalone
    donor binary; stops `sehhealth-service: sehtBinder.get() is null`).
  - `IHealth`/`BatteryPropertiesRegistrar` `getProperty(1/3/4) = LONG_MIN`
    and `charge_full` `500000 -> 5000000` uAh scaling.
  - `IRadioSim/slot1` proxy to retry `GET_SIM_STATUS` after `RADIO_STATE_ON`
    (fixes `mSimState[0]=UNKNOWN`).

### 28. Deep read-only log audit after flashing Round 27 (Round 28)

No device files, APKs, or images were modified in this round. Full logs were
dumped from the live Round 27 OneUI 9.0 boot (`Enforcing`,
`CP2A.260605.016.M076BXXS5CZK4`, `uptime 1 min`, `logcat_all`: 43,839 lines,
`logcat_crash`: 267 lines, `logcat_radio`: 819 KB, `dmesg`: 18,905 lines).

#### Verified wins from Round 27

- `vendor.samsung.hardware.hyper.ISehHyPer/default` is **found** and running
  (`init.svc.vendor.samsung.hardware.hyper-default=running`).
- `HYPER_NATIVE_INTF` spam dropped from 138x to 0x.
- `connsyslogger` exit 1 crash loop dropped from 13x to 0x
  (`init.svc.connsyslogger=running`; `consyslog_data_file` denials: 0 hits).
- `perfmond` and `imsd` are both `running`.
- Total `dmesg` SELinux denials dropped from 255 (Round 24) to 100 (Round 26)
  to 48 (Round 28). Unique denials dropped from 53 to 42 to 29.

#### New 1-line regression caught and remaining issues for next stock repack

- **Regression to fix immediately:** `vendor.hardware.trantp-service` (4x
  `SIGABRT`, `Opening '/dev/vndbinder' failed: Permission denied`). Round 27
  only granted `read` on `vndbinder_device`; it needs `write open ioctl map`
  plus `mdlog_data_file (dir (search))` (4x).
- Remaining crashes:
  - `/system/bin/dumpstate` (1x `SIGABRT`, `posix_stat: Permission denied` on
    `/data/log/...`).
  - `com.samsung.android.themecenter` (2x `IllegalStateException: openDatabase
    must be called before calling this method`).
- Remaining small `dmesg` denials to add to `odm_sepolicy.cil`:
  - `tran_tp_binder -> vndbinder_device (chr_file) {write open ioctl map}`
  - `tran_tp_binder -> mdlog_data_file (dir) {search}` (4x)
  - `hal_power_default -> product_ship_prop (file) {read}` (1x, for `ISehHyPer`)
  - `system_server -> mdlog_data_file (file) {setattr}` (1x)
  - `system_server -> socket_device (dir) {write}` (1x)
  - `system_server -> sysfs_devices_block (file) {read}` (1x)
- Still open (Zig `0.14.0` custom HAL pass):
  - `ISehThermal/default` (`sehtBinder.get() is null`, 4x).
  - Battery `getProperty(1/3/4) = LONG_MIN` (8x), `param offset: -1` (2x),
    `showIncompatible` (2x).
  - SIM `GET_SIM_STATUS` retry proxy (`mSimState[0]=UNKNOWN`).

### 29. Fix `tran_tp_binder` `vndbinder` crash and remaining Round 28 denials (Round 29)

Applied on Stock ROM (`X6871-16.3.0.155SP22(IN009PF001AZ)`). Zero APKs or JARs
were patched.

- Confirmed via string inspection of `vendor.samsung.hardware.health-service`
  that `ISehThermal` is obtained via `AIBinder_getExtension(tBinder.get(),
  sehtBinder.getR())` on `android.hardware.thermal.IThermal/default`, not as
  a standalone service. A standalone `ISehThermal/default` stub would not fix
  `sehtBinder.get() is null`; it requires wrapping `IThermal/default` and
  attaching the extension via `AIBinder_setExtension()`.
- `odm.img` (`f199113af95f2b4b7773ae77c26553f0d82b5de2642b3769698d7992b63ecb6e`, `946614272` B):
  - Appended 10 SELinux `allow` rules to `odm/etc/selinux/odm_sepolicy.cil`:
    - `tran_tp_binder -> vndbinder_device (chr_file) {read write open ioctl map}`
      (fixes the 4x `vendor.hardware.trantp-service` `SIGABRT` crash loop).
    - `tran_tp_binder -> mdlog_data_file (dir) {search}`.
    - `hal_power_default -> product_ship_prop (file) {read open getattr map}`
      (for `vendor.samsung.hardware.hyper-service`).
    - `system_server -> mdlog_data_file (file) {setattr}`,
      `socket_device (dir) {write add_name}`, and
      `sysfs_devices_block (file) {read open getattr}`.
    - `deviceauthen` and `paytrigger -> vendor_tr_teeos_prop (file) {read open getattr map}`.
    - `idmap -> system_data_file (file) {read open getattr}`.
    - `logd -> boot_dram_info_prop (file) {read open getattr map}`.
- Verification:
  - `secilc` compiled `odm/etc/selinux/precompiled_sepolicy` with zero errors.
  - `stage_and_pack.py --debug-adb --reuse-staged --only odm` exited `0`,
    passed `fsck.erofs` and read-only loop-mount checks, and confirmed all 10
    Round 29 rules inside `odm.img`.
  - Not yet booted on DSU.

### 30. Deep read-only log audit after flashing Round 29 (Round 30)

No device files, APKs, or images were modified in this round. Full logs were
dumped from the live Round 29 OneUI 9.0 boot (`Enforcing`,
`CP2A.260605.016.M076BXXS5CZK4`, `sys.boot_completed=1`,
`gsm.network.type=NR_SA,Unknown`, `uptime 1 min`, `logcat_all`: 83,119 lines,
`logcat_crash`: 104 lines, `logcat_radio`: 5,188 lines, `dmesg`: 22,418 lines).

#### Verified wins from Round 29

- `vendor.hardware.trantp-service` `vndbinder_device` `SIGABRT` crash loop:
  dropped from 4x to 0x (`tran_tp_binder` denials: 0 hits).
- `hal_power_default`, `deviceauthen`, `paytrigger`, `boot_dram_info_prop`,
  and `consyslog_data_file` denials: all 0 hits.
- Running cleanly on boot: `vendor.samsung.hardware.hyper-default`
  (`ISehHyPer/default: found`), `connsyslogger`, `perfmond`, and `imsd`.
- `HYPER_NATIVE_INTF` and `HyPerHalVersion` errors: 0 hits.
- `LsLogSummary` dropped out of the top-20 error tags.
- Crash buffer back down to 23 KB (104 lines). Zero ANRs, zero
  `RescueParty` resets, zero `Watchdog` timeouts.
- `Jio True5G` (`NR_SA`) registered automatically on boot.

#### Only remaining issues (queued for next Stock + Zig `0.14.0` pass)

- Crashes (2 total across entire boot):
  - `/system/bin/dumpstate` (1x `SIGABRT` in `removeOldFiles`, `posix_stat:
    Permission denied` on `/data/log/...`).
  - `com.samsung.android.themecenter` (1x `IllegalStateException:
    openDatabase must be called before calling this method`).
- Small non-`su` `dmesg` denials (43 unique, 77 total including `su` debug
  rules):
  - `system_server -> mdlog_data_file` (`file ioctl` 2x, `dir remove_name` 2x)
  - `radio -> configfs (dir) {search}` (2x)
  - `rpmbservice -> vendor_tr_teeos_prop (file) {read}` (1x)
  - `heatmap_default -> sysfs (dir) {read}` (1x) and `mdlog_data_file (dir)
    {search}` (1x)
- 3 core HAL-level items (no APK patching):
  - **SIM (`mSimState[0]=UNKNOWN`, `defaultSubId=-1`):** `RfxRoot` rejected
    `RFX_MSG_REQUEST_GET_SIM_STATUS(50503)` -> 5x `getIccCardStatusResponse:
    Invalid response`, 2x `Error getting ICC status`, 17x `SEH_DATA` disabled.
  - **Battery (`0%` in status bar, charging error):**
    `BatteryPropertiesRegistrar.getProperty(1/3/4)` returns `LONG_MIN` (8x),
    `showIncompatible` (2x), `param offset: -1` (2x).
  - **`ISehThermal`:** `sehtBinder.get() is null` (5x); requires wrapping
    `IThermal/default` with `AIBinder_setExtension()`.

### 31. Live root root-cause proofs for SIM, battery, and `/data/log`, plus soft reboot verification (Round 31)

No APKs, JARs, or images were modified in this round. All diagnostics were
run live under `adb root` on OneUI 9.0 (`CP2A.260605.016.M076BXXS5CZK4`).

#### SIM root cause proved live

- Calling `service call android.hardware.radio.sim.IRadioSim/slot1 12 i32 8881`
  and `.../slot2 12 i32 8882` directly after `mtkfusionrild` settled both
  returned `error: 0` (`NO_ERROR`) in `RILJ` (`processResponse: Unexpected
  response! serial: 8881, error: 0 [PHONE0]` and `serial: 8882, error: 0
  [PHONE1]`).
- `getIccCardStatusResponse` (`librilfusion.so+0xed090`) only fails when
  `UiccController` fires during `vendor.ril-daemon-mtk` startup (before
  `RfxRoot` is ready), which returns `RADIO_NOT_AVAILABLE` and leaves
  `UiccController` stuck without retrying.
- Restarting `com.android.phone` alone did not re-poll `GET_ICC_CARD_STATUS`,
  and restarting `vendor.ril-daemon-mtk` re-triggered the same startup race.
- Fix needed (HAL level, no APK patching): a minimal `IRadioSim/slot1` proxy
  or helper that retries `getIccCardStatus()` / re-emits `simStatusChanged()`
  after `RADIO_STATE_ON` settles.

#### Battery and `/data/log` proofs

- `IHealth/default` TX 12 (`getHealthInfo()`) returns exact live hardware
  values: `level=81`, `voltage=4215 mV`, `temp=295` (29.5 C),
  `current_now=457700 uA`, `charge_full=500000 uAh`,
  `charge_counter=405000 uAh`, `status=2`, `health=2`, `technology=Li-ion`.
  TX 4/5/6/7/9 also return valid values; TX 8/10/11 return `-7`
  (`UNSUPPORTED_OPERATION`).
- `/data/log` is labeled `u:object_r:mdlog_data_file:s0` (Stock MTK label)
  while OneUI uses it for Android logs (`dumpstate`, `vold`, `ThemeCenter.log`,
  `SF_Dump`, `battery_service`), explaining the `dumpstate` `posix_stat`
  `SIGABRT` and `mdlog_data_file` denials.
- `/data/overlays/preferences` exists cleanly as `drwxrwxr-x system system
  u:object_r:system_data_file:s0`.

#### Soft reboot verification

- Executed `stop; sleep 2; start`:
  - `sys.boot_completed=1`
  - `getenforce=Enforcing`
  - `vendor.samsung.hardware.hyper.ISehHyPer/default: found`
  - `init.svc.imsd=running`
  - `init.svc.perfmond=running`
  - `init.svc.connsyslogger=running`
  - `gsm.network.type=NR_SA,Unknown`

### 32. Visual screenshot proof of status bar `0` battery pill vs lockscreen `82%` and `6000 mAh` source (Round 32)

No APKs, JARs, or images were modified in this round.

- Captured live OneUI 9.0 lockscreen screenshot (`ui_awake.png`):
  - Bottom lockscreen charging indicator displays **`82%`** with a charging
    bolt (reads `BatteryController.mLevel=82` from `ACTION_BATTERY_CHANGED`).
  - Top-right status bar battery pill displays **`0`** with a crossed-out
    charging bolt (matches `online:0, charge_type:0, charger_type:0` in
    `dumpsys battery` plus early-boot `LONG_MIN` from
    `BatteryPropertiesRegistrar.getProperty(4)`).
  - Top-left displays **`No service`** (matches `mSimState[0]=UNKNOWN`).
- Confirmed live `service call batteryproperties 1 i32 <id>` returns real
  values after boot completes:
  - `id=1` (`CHARGE_COUNTER`): `0x64190` (`410000` uAh)
  - `id=2` (`CURRENT_NOW`): `0x6fbe4` (`457700` uA)
  - `id=3` (`CURRENT_AVERAGE`): `0x69334` (`430900` uA)
  - `id=4` (`CAPACITY`): `0x52` (`82`)
  - `id=6` (`STATUS`): `2` (`Charging`)
  So `LONG_MIN` only happens during early boot before `health-service` is
  ready.
- Confirmed `6000 mAh` source without patching APKs:
  `/product/overlay/framework-res__a07xddxx__auto_generated_rro_product.apk`
  contains `res/xml/power_profile.xml` with `6000` (2x) and `5830` (1x).
  Fix path: add a higher-priority standalone RRO APK in `product/overlay/`
  overriding `power_profile.xml` to `5000` / `4900` (no modification to the
  donor APK).
- Found `/data/adb/ksud` is present on live DSU for future PID-1 `tmpfs`/
  `overlayfs` live experiments (matching the pattern in
  `X6871-COS-17-Fixes/src/apply_all_fixes_live.py`).

### 33. Live HAL and standalone RRO fixes for battery `0%`, incompatible charger popup, `6000 mAh`, and `ISehRadioSim` (Round 33)

Zero APKs or JARs were patched. All native components were compiled with
Zig `0.14.0` (`aarch64`) and applied live over `tmpfs`/`overlayfs` + `ksud
sepolicy` + soft reboot (`stop; sleep 2; start`).

- **Battery `0%` status bar pill & incompatible charger popup FIXED LIVE**
  (`New-Fixes/src/build_health_shim.py` -> `libseh_health_shim.so`,
  `New-Fixes/src/build_preload_launcher.py`):
  - Loaded via `LD_PRELOAD` into `vendor.samsung.hardware.health-service`
    using a static launcher (`health_launcher`). Uses `pipe2()` synthetic FDs
    to translate Infinix MTK sysfs nodes into Samsung `healthd` inputs:
    - `/sys/class/power_supply/battery/online` -> `4` (USB) or `3` (AC/TA)
      from `/sys/class/power_supply/charger/{online,type}`
    - `/sys/class/power_supply/battery/charge_type` -> `Slow` (USB) /
      `Fast` (AC) / `N/A` (offline)
    - `/sys/class/power_supply/battery/charge_full` and
      `charge_full_design` -> `5000000` uAh
    - `/sys/class/power_supply/battery/charge_counter` -> scaled `x10` into
      real uAh (`4100000` uAh).
  - Live verified in `dmesg`:
    `healthd: battery l=82 v=4200 t=23.5 h=2 st=2 c=79900 fc=5000000 cc=1053 o=4 ca=176300 ct=2 chg=u`.
  - Live verified in `dumpsys battery`: `online:4, cc:4100000, status:2,
    level:82`.
  - Live verified in screenshot `ui_r33d.png`: top-right status bar battery
    pill now shows **`82`** with a normal charging bolt (no longer `0` with
    crossed-out bolt), and Settings -> Battery information shows **`Charging
    (USB)`** with zero "Not charging / incompatible charger" popup.
- **`6000 mAh` -> `5000 mAh` capacity FIXED LIVE**
  (`New-Fixes/src/build_power_overlay.py` -> `X6871OneUI9PowerOverlay.apk`):
  - Built a standalone static RRO (`targetPackage="android"`,
    `priority="999"`) overriding `res/xml/power_profile.xml` with
    `battery.capacity=4900` and `battery.typical.capacity=5000`, mounted in
    `/product/overlay/` via `tmpfs` without touching the donor `a07xddxx` APK.
  - Live verified in `dumpsys batterystats`: `Rated: 4900, Typical: 5000`.
  - Live verified in screenshot `ui_r33d.png`: Settings -> Battery information
    shows **`5000 mAh (typical)`** and **`The rated capacity is 4900 mAh.`**
- **SIM root cause isolated and `ISehRadioSim` HAL built**
  (`New-Fixes/src/seh_radio_sim_hal.cpp`,
  `New-Fixes/src/build_seh_radio_sim_hal.py`):
  - Disassembly of `SemRIL.smali` and `ISehRadioSim$Stub.smali` from
    `telephony-common.jar` and `framework.jar` proved `SemRIL.getIccCardStatus`
    does not call AOSP `IRadioSim/slot1` at all; it calls
    `ServiceManager.waitForDeclaredService("vendor.samsung.hardware.radio.sim.ISehRadioSim/slot1")`.
  - Built `vendor.samsung.hardware.radio.sim-service` (`7432` B) implementing
    `ISehRadioSim/slot1` and `ISehRadioSim/slot2` (`VERSION=1`,
    `setResponseFunctions` TX 13, `getIccCardStatus` TX 1 ->
    `ISehRadioSimResponse::getIccCardStatusResponse` TX 1).
  - Live verified registration (`registered ISehRadioSim/slot1=0 slot2=0`,
    `dumpsys -l` lists both instances), but `ServiceManager.waitForDeclaredService`
    still returns `null` to `SemRIL` until the VINTF manifest entry
    (`vendor.samsung.hardware.sehradio_sim.xml`) and `vendor_service_contexts`
    are present in `vendor.img` at boot (cached by `servicemanager` at boot).

## Live Update (Round 34: 45W/HV/PD Detection and Unplugged Pill Verification)

- **Unplugged status bar battery pill verified (`81`, not `0`)**:
  - Tested `dumpsys battery unplug` with `libseh_health_shim.so` active and
    captured `ui_unplugged.png`: status bar shows **`81`** and
    `ACTION_BATTERY_CHANGED` broadcasts `level:81, status:3, online:0,
    charge_type:0`.
- **45W / HV / PD charger reporting added to `libseh_health_shim.so`**
  (`New-Fixes/src/build_health_shim.py`, `25616` B):
  - Added `/sys/class/power_supply/battery/hv_charger_status` synthesis (`0` on
    normal 5V USB, `1` when PD PPS/APDO or `ADC_Charger_Voltage >= 6500` mV).
  - Maps `online=19` (`PDIC_APDO`) when `/sys/devices/platform/charger/pd_type`
    contains `pps` or `apdo` or `ADC_Charger_Voltage >= 8000` mV, `online=11`
    (`HV_TA`) when `>= 6500` mV, and `charge_type=Fast` for fast/HV/AC adapters.
  - Live verified on PC USB in `dmesg`:
    `healthd: battery l=81 v=4238 t=19.5 h=2 st=2 c=292900 fc=5000000 cc=1053 o=4 ca=284400 ct=2 hv=0 chg=u`
    (`hv=0`, `o=4`, `ct=2`, `fc=5000000`) and zero `avc: denied` in `dmesg` tail.
- **Unplugged `online=1` (`SEC_BATTERY_CABLE_NONE`) and `current_max` / `voltage_max` added**:
  - `BatteryStateRepository` in `SystemUI` treats `online=0` as
    `isIncompatibleCharger=true` (`PowerUI.ChargerCompatUI: showIncompatible`
    observed on physical unplug). Updated `libseh_health_shim.so` (`27368` B)
    to return `1` (`SEC_BATTERY_CABLE_NONE`) when unplugged, plus
    `/current_max` (`4500000` / `2000000` / `500000` / `0` uA) and
    `/voltage_max` (`10000000` / `9000000` / `5000000` / `0` uV) synthesis for
    45W/HV/AC/USB detection.
  - Patched live SELinux policy via `ksud sepolicy patch` for
    `hal_health_default` -> `sysfs_tc_charger_file` (`read open getattr`) and
    `system_suspend` -> `sysfs` (`read open getattr`), eliminating all
    `avc: denied` entries in `dmesg` tail.
  - Verified `ui_unplugged2.png`: status bar shows `82` with
    `mIsIncompatibleCharging=false`.
- **Fixed 45W/HV dropping to `Slow charging` after a few seconds (`libseh_health_shim.so`, `29176` B)**:
  - `BattActionChangedLogBuffer` showed `17:20:33` (`ac:true`, `online:11`,
    `charge_type:1`, `hvc:true`) dropping 7s later at `17:20:40` to
    `ac:true`, `online:4`, `charge_type:2` (`Slow charging`), `hvc:false`.
  - Root cause: `strstr(type_buf, "USB")` matched `USB_DCP` / `USB_PD` /
    `USB_CDP` as plain `USB`. Replaced with `is_plain_usb()` exact `"USB"`
    check and added `USB_PD` / `pe5` / `PD` / `ibat >= 3A` detection for
    `online=19` (`PDIC_APDO`, `4500000` uA / `10000000` uV) and
    `USB_DCP`/`USB_CDP` for `online=11` (`HV_TA`, `charge_type=Fast`,
    `hv_charger_status=1`).
- **Next step (requires Stock boot to repack `vendor.img`, `product.img`, `odm.img`)**:
  - Bake `libseh_health_shim.so` + `health_launcher`,
    `X6871OneUI9PowerOverlay.apk`, `vendor.samsung.hardware.radio.sim-service`
    (with VINTF manifest `vendor.samsung.hardware.sehradio_sim.xml` +
    `vendor_service_contexts` so `SemRIL.waitForDeclaredService` resolves
    `ISehRadioSim/slot1`), and the remaining SELinux rules into the staged
    images and repack for DSU.

## Rebuilding

```powershell
python New-Fixes\src\stage_and_pack.py --debug-adb
```

To repack only `system.img` on top of existing staged trees:

```powershell
python New-Fixes\src\stage_and_pack.py --debug-adb --reuse-staged --only system
```

Omit `--debug-adb` for a non-debug build.
