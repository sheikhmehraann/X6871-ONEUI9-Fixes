# X6871 OneUI 9.0 Snapdragon-to-MTK Port

Porting Samsung Galaxy S26 Ultra (`SM-S948B`, `CP2A.260605.016.S948BXXS7BZL3`, Android 17 / SDK 37, `qssi_64`) onto Infinix GT 20 Pro (`X6871`, MT6895, GKI `6.12.38`).

## DNA Layout
- Port base (untouched): `/data/DNA/DNA_ONEUI-IMGS/{system,system_ext,product,vendor,odm}`
- Stock base (untouched): `/data/DNA/DNA_X6871-Stock-IMGS/{vendor,odm}`
- Staged trees: `/data/DNA/DNA_ONEUI-SNAP-Staged` and `/data/DNA/DNA_X6871-Stock-SNAP-Staged`
- Packed output images: `/storage/emulated/0/DNA/DNA_ONEUI-SNAP-Out/{system,system_ext,product,vendor,odm}.img`

## Round 1 Minimal Boot Diagnosis & Fixes

### 1. Logo-and-off boot failure (`console-ramoops-0`)
Booting the unmodified `DNA_ONEUI-IMGS` + `DNA_X6871-Stock-IMGS` images panicked `init` at `2.800s`:
- `init: /system/bin/secilc: Failed to resolve typeattributeset statement at /system_ext/etc/selinux/mapping/202504.cil:393`
- `secilc exited with status 254` -> `InitFatalReboot: signal 6` -> `Kernel panic - not syncing: Attempted to kill init!`

### 2. Applied minimal-boot fixes (`src/apply_snap_oneui_fixes.py`)
- `system/system/build.prop`:
  - `dalvik.vm.heapsize=512m` (was `36m` in `qssi_64`)
  - `media.settings.xml=/odm/etc/media_profiles_V1_0.xml` (matches stock)
  - `persist.sys.force_sw_gles=0` (was `1`)
  - ADB on boot (`--debug-adb`): `ro.adb.secure=0`, `ro.secure=0`, `ro.debuggable=1`, `persist.service.debuggable=1`, `persist.service.adb.enable=1`, `persist.sys.usb.config=adb`.
- `system/system/etc/cgroups.json`: replaced OneUI's `sfreezer` Cgroup v1 config with stock's Cgroup v2 `memory` config.
- `system/system/etc/vintf/compatibility_matrix.device.xml`: marked `<hal format=...>` entries `optional="true"`.
- `system/system/etc/selinux/plat_file_contexts`: labeled `/dev/socket/napproxyd u:object_r:dnsproxyd_socket:s0` for `netd.rc`.
- `system/system/lib64/libvibratorservice.so`: null-guarded the 5 `supports*` `getSehHal()` call sites (`0x1a898`, `0x1a974`, `0x1aa50`, `0x1ab2c`, `0x1b1cc`) so `system_server` does not dereference null when stock MTK vibrator HAL lacks `ISehVibrator`.
- `system_ext/etc/selinux/mapping/202504.cil`: cleared to empty so `secilc` compiles cleanly.
- `vendor/etc/selinux/vendor_hwservice_contexts`: removed the 2 duplicate `ILomoEffect` and `ICCAPControl` entries from stock.
- `vendor`: installed `SM-S948B`'s `vendor.samsung.hardware.health-service` (`ISehHealth`) and `vendor.samsung.hardware.hyper-service` (`ISehHyPer/default`) with `libcpx.so` (`libc++.so` -> `libcpx.so` `DT_NEEDED`/`DT_SONAME` rewrite), init `.rc`s, `hyper-default-sec.xml`, and `vendor_service_contexts`.
- `odm/etc/selinux/precompiled_sepolicy`: precompiled with `secilc -M true -m -G -N -c 33` plus matching `.sha256` stamps and `debug_adb_root.cil` (`--debug-adb`).

## Round 2 Fixes (`console-ramoops-0` Bootanimation Hang & No ADB)

First DSU boot reached bootanimation (`191s` uptime), then `zygote` exited 4 times before boot completed (`system_server` crashed right after `Found android.hardware.vibrator.IVibratorManager/default`) and ADB stayed offline (`sys.usb.ffs.ready` bounced `1`/`0`).

- `product/etc/build.prop`: `SM-S948B` had `persist.sys.usb.config=sec_charging` overriding `system/build.prop`. Replaced with `persist.sys.usb.config=adb` plus `ro.adb.secure=0`, `ro.secure=0`, `ro.debuggable=1`.
- `system/system/lib64/libvibratorservice.so`: patched the remaining 9 `getSehHal()` call sites (`0x1aca0` `supports*` plus the 8 setter sites `0x1ada0`..`0x1b438`, 14/14 total).
- `system/system/etc/selinux/plat_file_contexts`: added `imsd`, `perfmond`, `perfmon_send`, and `vendor.bip_ap` (`dnsproxyd_socket`) to stop socket bind denials.
- `odm/etc/selinux/odm_sepolicy.cil`: added `(allow hal_health_default hal_thermal_service (service_manager (find)))`.
- Note on DSU: `/data/gsi/dsu/dsu/*.img.0000` cannot be overwritten with `cp` because `init` mounts `dm-linear` from `fiemap` extents saved in `/metadata/gsi/dsu/` at DSU install time; always flash the packed images from `/storage/emulated/0/DNA/DNA_ONEUI-SNAP-Out/` via DSU.

## Round 3 Fixes (`supportsHapticEngine()` `0x1a528` Crash & Extra Sockets)

Round 2 DSU boot had working ADB and captured `snap_logcat.log` + `pmsg-ramoops-0`, showing `system_server` `SIGSEGV` at `libvibratorservice.so` (`AidlHalWrapper::supportsHapticEngine()+48`, `0x1a534`) because 4 `supports*` call sites (`0x1a528`, `0x1a604`, `0x1a6e0`, `0x1a7bc`) were before our earlier scan range.

- `system/system/lib64/libvibratorservice.so`: added `0x1A528`, `0x1A604`, `0x1A6E0`, `0x1A7BC` (now `18/18` `getSehHal()` call sites guarded).
- `system/system/etc/selinux/plat_file_contexts`: added `ss_conn_daemon2` and `perfsdkserver` (`dnsproxyd_socket`).

## Round 4 Fixes (`FingerprintHandler` `ISehFingerprint` Crash & `fabric_crypto`)

After fixing `supportsHapticEngine()`, `system_server` progressed to `FingerprintHandler` and threw `IllegalArgumentException` in `ISehFingerprint$Stub$Proxy.sehRequest()` against stock `IFingerprint/default`. `fabric_crypto` also aborted every 5s (`Not found Fkeymaster service`), and `dumpstate` aborted on `/data/log`.

- `odm/etc/vintf/manifest/fingerprint-default.xml` & `odm/etc/init/fingerprint-default.rc`: removed the incompatible stock VINTF entry and disabled `vendor.fingerprint-default` for minimal boot.
- `system/system/etc/init/fabric_crypto.rc`: added `disabled` to stop the 5s `SIGABRT` loop.
- `system/system/etc/init/hw/init.rc`: added `mkdir /data/overlays/preferences` and `mkdir /data/log/summary`.

## Round 5 Fix (`SemWifiApChipInfo` `vendor.wifi.dualconcurrent.interface`)

Round 4 DSU boot passed `FingerprintHandler` and crashed in `SemWifiApChipInfo.checkWifiSharingAndPowerSave` trying to set `vendor.wifi.dualconcurrent.interface` (`SELinux permission check failed`).

- `vendor/etc/selinux/vendor_property_contexts`: mapped `vendor.wifi.dualconcurrent.interface` to `vendor_sem_wifi_prop`.
- `odm/etc/selinux/odm_sepolicy.cil`: declared `vendor_sem_wifi_prop` (`property_type`, `vendor_property_type`, `vendor_public_property_type`) and allowed `system_server` to set and read it.

## Round 6 Fix (Duplicate `property_contexts` Prefix Match)

Round 5 panicked `init` (`Unable to serialize property contexts: Duplicate prefix match detected for 'vendor.wifi.dualconcurrent.interface'`) because `system_ext/etc/selinux/system_ext_property_contexts:745` already maps it to `wifi_log_prop`.

- Removed the duplicate entry from `vendor/etc/selinux/vendor_property_contexts`.
- Replaced `vendor_sem_wifi_prop` in `odm/etc/selinux/odm_sepolicy.cil` with `(allow system_server wifi_log_prop (property_service (set)))` and `(file (read getattr map open))`.

## Round 7 Fixes (Samsung `vendor_*` UIDs & `audio_effects_sec.xml`)

Round 6 DSU reached `SYSTEM_USER_UNLOCK_MSG` and `AM_BOOT_PROGRESS ensureBootCompleted`, then hit `RescueParty WARM_REBOOT by com.sec.android.sdhms` because Samsung apps using UIDs `5004..5959` (`scpm`, `scloud`, `cmh`, `kgclient`, etc.) failed `selinux_android_setcontext()` on stock's empty `vendor/etc/{passwd,group}`. `audioserver` also aborted on missing `/vendor/etc/audio_effects_sec.xml`.

- `vendor/etc/passwd` & `vendor/etc/group`: copied from `SM-S948B` so all Samsung `5000..5999` `vendor_*` UIDs/GIDs resolve.
- `vendor/etc/audio_effects_sec.xml`: copied from stock's `vendor/etc/audio_effects.xml` (`audio_effects_conf v2.0`).

## Round 8 Fix (`SDHMS` `NPUStateMax` `0x50001002` `NullPointerException`)

Round 7 fixed `audioserver` and all `selinux_android_setcontext` crashes, then hit `RescueParty WARM_REBOOT by com.sec.android.sdhms` because `SiopExpression` called `SemDvfsManager.getSupportedFrequency(0x50001002)` (`NPUStateMax`) and got `null` (`ISehHyPer/default` was missing `/vendor/etc/hyper/*.json`).

- `vendor/etc/hyper/{config_chipset.json,config_hyper_permission.json,config_vendor.json}`: copied from `SM-S948B` and switched `NPUMaxFreq` (`0x50001002`) in `config_chipset.json` from missing `/sys/class/npu_state/state_list` to static `"Values": ["0", "1", "2", "3", "4", "5"]`.

## Round 9 Fixes (`NPUMaxFreq` Handler, `hal_power_default` `sys_nice`, `/data/log` Label)

Round 8 `SDHMS` still got `null` from `ISehHyPer` because `HandlerSysfs::createHandlerObj` in `libSamsungHyper.so` requires non-empty `Handler` and `BoostPath` (popping them in Round 8 left `resourceHandler` null). `dumpstate -M -d -z` also aborted repeatedly with `Permission denied ["/data/log"]` because stock `vendor_file_contexts` mapped `/data/log(/.*)?` to `mdlog_data_file` instead of `dumplog_data_file`.

- `vendor/etc/hyper/config_chipset.json`: kept `"Handler": "sysfs"`, `"BoostPath": "/dev/null"`, `"DefaultValue": "0"` alongside static `"Values": ["0", "1", "2", "3", "4", "5"]` on `NPUMaxFreq` (`0x50001002`).
- `odm/etc/selinux/odm_sepolicy.cil`: allowed `hal_power_default` `capability sys_nice` for `hyper-default-sec.rc`.
- `vendor/etc/selinux/vendor_file_contexts`: removed `/data/log(/.*)?` (`mdlog_data_file`) override so `/data/log` keeps `system_ext`'s `dumplog_data_file` label, and mirrored `health-service` and `hyper-service` exec labels.

## Round 10 Fixes (`npu_state_list` `FreqTablePath` & `restorecon_recursive /data/log`)

Round 9 confirmed `vendor.samsung.hardware.hyper-default` and `ISehHyPer/default` started and registered, while `SemDvfsManager.getSupportedFrequency(0x50001002)` calls `getSupportedFrequency(0x50001002, 1)` (`level = 1`) and still returned `null` because `NPUMaxFreq` used `"Values"` without `"FreqTablePath"`. Existing `userdata_gsi` also kept `mdlog_data_file` on `/data/log` from earlier boots, causing `dumpstate` and `init` (`power_off_reset_reason.txt`) denials.

- `vendor/etc/hyper/npu_state_list` & `config_chipset.json`: created `/vendor/etc/hyper/npu_state_list` (`0..5` per line) and pointed `NPUMaxFreq` (`0x50001002`) `"FreqTablePath"` to it (with `"Handler": "sysfs"`, `"BoostPath": "/dev/null"`, `"DefaultValue": "0"`).
- `system/system/etc/init/hw/init.rc`: added `restorecon_recursive /data/log` under `on post-fs-data` so existing `userdata_gsi` `/data/log` relabels to `dumplog_data_file`.

## Round 11 Fixes (`system_app` -> `ISehHyPer/default` & `dumplog_data_file` SELinux)

In `SemDvfsManager.<init>`, apps with `isSystemUid == true` (such as `com.sec.android.sdhms`, running as `system_app`) use `SemDvfsManager$1` and `libhypervintf.so` to look up `vendor.samsung.hardware.hyper.ISehHyPer/default` directly instead of going through `CustomFrequencyManagerService` in `system_server`. Because `vendor_service_contexts` labels `ISehHyPer/default` as `hal_power_service` and `hal_power_client` only includes `dumpstate`, `statsd`, `surfaceflinger`, and `system_server`, `system_app` was denied access to `ISehHyPer/default`. `init` and `dumpstate` also lacked `dumplog_data_file` rules after `/data/log` relabeled.

- `odm/etc/selinux/odm_sepolicy.cil`: allowed `system_app_202504` to `find` `hal_power_service` and binder-call `hal_power_default` (and `hal_power_default` `fifo_file write` / `process setsched`), and allowed `init_202504` and `dumpstate_202504` read/write/append/create on `dumplog_data_file`.

## Round 12 Fixes (MT6895 CPU/GPU/DDR `FreqTablePath` in `hyper` Configs)

Round 11 passed `NPUStateMax` (`j5.q4.w`) and cleared all `dumpstate` and `init` `/data/log` denials, then `SDHMS` hit `j5.d4.Y` (`SiopExpression.e0`) because `CPUMaxFreq` (`0x12001002`) returned `null` (Qualcomm `/sys/devices/system/cpu/cpufreq_limit/cpufreq_table`, `/sys/kernel/gpu/gpu_freq_table`, and `/sys/devices/system/cpu/bus_dcvs/DDR/available_frequencies` do not exist on MT6895).

- `vendor/etc/hyper/{config_vendor.json,config_chipset.json,gpu_freq_table,ddr_freq_table}`: mapped `CPULittle*` (`policy0`), `CPUBig*`/`CPUMaxFreq`/`CPUMinFreq`/`OverLimit` (`policy4`), `CPUPrime*` (`policy7`), `GPUMaxFreq`/`GPUMinFreq` (Mali-G610 OPP table `950..350` MHz), and `DDRMaxFreq`/`DDRMinFreq`/`DDRMinFreqLow` (`mtk-dvfsrc-devfreq` `6400..800` MHz) to `Handler: "sysfs"`, `BoostPath: "/dev/null"`, and valid `FreqTablePath` tables.

## Round 13 Fixes (Health Sysfs Shim, `vold` Netlink Spin, `sys.tile.lazy_booted`, `HandlerQC`)

Round 12 booted OneUI 9.0 Settings (`SM-S948B/DS`, `com.sec.android.sdhms` alive with zero `SDHMS` crashes) and stayed up with live ADB. Live logs and screenshots showed:
- `"Not charging. The connected charger is incompatible..."` and `0%` status bar battery pill because MT6895 lacks Samsung `battery/online` (`4`/`3`/`1`), `charge_type`, `charge_full=5000000`, and `charge_counter` in uAh.
- `vold` `FsHandlerThread` spinning at 98% CPU and filling 410 MB of `logcat` with `rc:13` (`EACCES`) on `netlink_socket` `create`.
- `com.android.systemui` crashing once on `failed to set system property "sys.tile.lazy_booted" to "true"`.
- `HYPER-HAL` logging `[HandlerQC.cpp] Perf lock functions is Null` for remaining `"Handler": "qc"` entries.

Fixes applied in `vendor.img` and `odm.img`:
- `vendor/lib64/libseh_health_shim.so` & `vendor/etc/init/android.hardware.health-service.example.rc`: compiled `libseh_health_shim.so` (from `src/build_health_shim.py` via Zig `0.14.0` `aarch64`) and loaded it with `setenv LD_PRELOAD /vendor/lib64/libseh_health_shim.so` to translate MTK `power_supply` sysfs nodes to Samsung `healthd` expectations.
- `vendor/etc/hyper/{config_vendor.json,config_chipset.json}`: switched remaining `"Handler": "qc"` resources to `"Handler": "sysfs"` with `"BoostPath": "/dev/null"`.
- `odm/etc/selinux/odm_sepolicy.cil`: allowed `vold_202504` `self:netlink_socket` permissions and allowed `platform_app_202504`, `system_app_202504`, and `vold_202504` to set `system_prop`.

## Round 14 Fixes (`health_launcher`, `SSRM Warning` `578` MHz, and `480` DPI)

Round 13 cleared the `vold` 410 MB logcat spin and `SystemUI` `sys.tile.lazy_booted` crash, and showed three remaining issues on the live DSU session:
- `setenv LD_PRELOAD` in `android.hardware.health-service.example.rc` was stripped by `bionic` (`AT_SECURE=1` due to `capabilities` in the `.rc` service block), so `libseh_health_shim.so` was not loaded until tested live via `health_launcher` (which immediately fixed `Charge counter: 2950000`, `Max charging current: 500000`, `Max charging voltage: 5000000`, `fc=5000000`, `o=4`, `ct=2`).
- `SSRM Warning` was triggered by `SDHMS:k : limiter(GPUFreqMax) has invalid value - 578` because `SM-S948B` `siop_model` expects `578` MHz in the `GPUMaxFreq` table.
- Screen density defaulted to `Physical density: 213` / `Override density: 142` (`wm density 480` fixed it live).
- `InfinityWallpaper` (`com.samsung.android.wallpaper.live`) rendered black because `SprWallpaper|VideoPlayer` hit `fillData: input buffer index is empty` / `seekTo failed` on MT6895 (selecting a static wallpaper in Settings uses `ImageWallpaper`).

Fixes applied in `system.img` and `vendor.img`:
- `vendor/bin/hw/health_launcher` (`src/build_preload_launcher.py`) & `vendor/etc/init/android.hardware.health-service.example.rc`: switched `vendor.health-default` to `/vendor/bin/hw/health_launcher` so `LD_PRELOAD=/vendor/lib64/libseh_health_shim.so` is preserved across `execve`.
- `vendor/etc/hyper/gpu_freq_table`: added `578` MHz (plus `1050` and `160` MHz) alongside MT6895 Mali-G610 OPPs (`1050, 950, 880, 800, 610, 578, 430, 350, 160`).
- `system/system/build.prop` & `system/system/etc/init/hw/init.rc`: set `ro.sf.lcd_density=480` and added `exec_background - system system -- /system/bin/wm density 480` under `on property:sys.boot_completed=1`.

## Round 15 Fixes (`hal_health_default` `execute_no_trans`)

Round 14 hung on the boot animation because `vendor.health-default` (`/vendor/bin/hw/health_launcher`) exited with status `127`:
- `avc: denied { execute_no_trans } for comm="health_launcher" path="/vendor/bin/hw/vendor.samsung.hardware.health-service" scontext=u:r:hal_health_default:s0 tcontext=u:object_r:hal_health_default_exec:s0 tclass=file permissive=0`
- Running `/vendor/bin/hw/health_launcher` live on DSU immediately registered `android.hardware.health.IHealth/default`, completed boot (`sys.boot_completed=1`), confirmed `Override density: 480` (`ro.sf.lcd_density=480`), `dumpsys battery` (`level: 58`, `Max charging current: 500000`, `Max charging voltage: 5000000`, `Charge counter: 2900000`), zero `SSRM Warning`s, and zero remaining `avc: denied` entries.

Fixes applied in `odm.img`:
- `odm/etc/selinux/odm_sepolicy.cil`: added `(allow hal_health_default hal_health_default_exec (file (execute execute_no_trans)))`.

## Round 16 Fixes (45W SFC SELinux, Cycle Count Deterioration Popup, 5000 mAh Overlay, Audio/Dolby)

Round 15 booted cleanly on DSU with `IHealth/default` running and zero `SSRM Warning` / `limiter(` errors in `logcat`, and revealed the remaining issues:
- `hal_health_default` was denied `read` on `sysfs_tc_charger_file` (`/sys/devices/platform/charger/ADC_Charger_Voltage` and `pd_type`), blocking `libseh_health_shim.so` from detecting PD/PPS chargers for 45W Super Fast Charging (`online=19`, `current_max=4500000`, `voltage_max=10000000`), while `super_fast_charging` defaulted to `0`.
- `healthd` reported real `cycle_count=1053`, causing `BatteryService.sendDeteriorationIntentLocked` to trigger `ACTION_POPUP_BATTERY_DETERIORATION` ("old battery/rom" warning).
- Stock `FrameworkResOverlay` set `battery.capacity=1000` in `power_profile.xml`.
- `audioserver` was denied reading `vendor.dolby.dap.param.tee` / `vendor.dolby.mi.metadata.log` (`vendor_default_prop`), `floating_feature.xml` had `AUDIO_NUMBER_OF_SPEAKER=1`, and `audio_policy_configuration.xml` listed `44100` before `48000`.

Fixes applied in `system.img`, `product.img`, `vendor.img`, and `odm.img`:
- `src/build_health_shim.py`: clamped `battery/cycle_count` `>= 200` to `10` (verified live on DSU: `cycle_count:10`) and added `usb_type` `[PD_PPS]` / `[PD]` / `[PD_DRP]` detection.
- `odm/etc/selinux/odm_sepolicy.cil` & `vendor/etc/selinux/vendor_property_contexts`: allowed `hal_health_default` to read `sysfs_tc_charger_file` (`file` and `dir`), labeled `vendor.dolby.*` as `vendor_mtk_audiohal_prop`, and allowed `audioserver_202504` to read `vendor_mtk_audiohal_prop`.
- `src/build_power_overlay.py` & `src/power_profile.xml`: built static RRO `product/overlay/X6871OneUI9PowerOverlay.apk` (`priority=999`) setting `battery.capacity=5000`.
- `system/system/etc/init/hw/init.rc` & `system/system/etc/floating_feature.xml`: enabled `settings put system super_fast_charging 1` on `sys.boot_completed=1` and set `SEC_FLOATING_FEATURE_AUDIO_NUMBER_OF_SPEAKER=2`.
- `vendor/etc/audio_policy_configuration.xml`: ordered `samplingRates="48000 44100"`.

## Round 17 Fixes (Complete `power_profile.xml` in `X6871OneUI9PowerOverlay.apk`)

Round 16 hung on the boot animation because `X6871OneUI9PowerOverlay.apk` replaced `power_profile.xml` with only the three `battery.*` items, omitting `cpu.clusters.cores` and causing `system_server` (`batterystats-handler`) to crash:
- `java.lang.ArrayIndexOutOfBoundsException: length=0; index=0 at com.android.server.power.stats.BatteryStatsImpl.noteUidProcessStateLocked`
- Meanwhile `dmesg` confirmed `healthd: battery ... fc=5000000 cc=10 o=4 ca=701200 ct=2 hv=0 chg=u` (`health_launcher`, `libseh_health_shim.so` with `cycle_count=10`, and `hal_health_default` `sysfs_tc_charger_file` SELinux rules all started cleanly).

Fix applied in `product.img`:
- `src/power_profile.xml` & `product/overlay/X6871OneUI9PowerOverlay.apk`: preserved the full stock `FrameworkResOverlay` `power_profile.xml` (`cpu.clusters.cores`, `cpu.core_speeds.*`, `cpu.core_power.*`, `radio.on`, `wifi.*`, `modem.*`, `gps.*`) while setting `battery.capacity=5000`, `battery.typical.capacity=5000`, and `battery.rated.capacity=4900`. Verified live on DSU via soft reboot (`dumpsys batterystats --power-profile`: `battery.capacity=5000.0`).

## Round 18 Fixes (45W `PD_HV` Flag, `SSRM` `CPUFreqMax`, 48kHz Audio + `dax-default.xml`, HEVC Wallpaper Limits)

Round 17 booted cleanly on DSU with `battery.capacity=5000.0` and `cycle_count=10` (clearing the battery deterioration popup), and revealed the exact root causes of the remaining four issues:
- **45W Super Fast Charging:** `services.jar` (`PowerManagerUtil.<clinit>`) gates `SEC_FEATURE_USE_SFC` on `SEC_FLOATING_FEATURE_BATTERY_SUPPORT_PD_HV`, which was missing from `system/etc/floating_feature.xml`, keeping `Super Fast Charging Settings: false`.
- **SSRM Warning:** `SDHMS` (`assets/siop_model`) threw `SiopExpressionInvalidException: limiter(CPUFreqMax) has invalid value - 4742400` because `CPUMaxFreq` in `vendor/etc/hyper/config_chipset.json` read MT6895 `policy4/scaling_available_frequencies` (`3000000..200000`), which lacked `SM-S948B` OPP values (`4742400`, `3513600`, `3398400`, etc.).
- **Cracky Sound & Dolby Atmos:** `ro.bluetooth.a2dp_offload.supported=false` caused MTK's AIDL Audio HAL to load `vendor/etc/audio_policy_configuration_a2dp_offload_disabled.xml` (still `44100 48000`), opening `AudioOut_D` at `44100 Hz` (`128` frames) while `Dolby_FX` and `SoundAlivePlus` ran at `48000 Hz` (`896` frames), causing `underruns=402 overruns=20371`. Switching `audio_policy_configuration_a2dp_offload_disabled.xml` to `48000` live on DSU immediately gave `Sample rate: 48000 Hz` with `underruns=0 overruns=0`. In addition, stock `libdlbdsservice.so` looks for `/odm/etc/vconfig/audio/dolby/dax-default.xml`, which was missing.
- **InfinityWallpaper:** `SprWallpaper|VideoPlayer` failed on `c2.android.hevc.decoder` (`Error 0x80000000`) where `vendor/etc/media_codecs_c2.xml` capped `c2.android.hevc.decoder` at `1920x1088` and `5000000` bps.

Fixes applied in `system.img`, `vendor.img`, and `odm.img`:
- `system/system/etc/floating_feature.xml`: added `<SEC_FLOATING_FEATURE_BATTERY_SUPPORT_PD_HV>TRUE</SEC_FLOATING_FEATURE_BATTERY_SUPPORT_PD_HV>`.
- `vendor/etc/hyper/{cpu_freq_table,gpu_freq_table,ddr_freq_table,config_chipset.json,config_vendor.json}`: added `cpu_freq_table` (`4742400`, `3513600`, `3398400`, `SM-S948B` + MT6895 OPPs) and missing `gpu_freq_table`/`ddr_freq_table` OPPs (`902`, `422`, `377`, `2092000`, `1555000`).
- `vendor/etc/audio_policy_configuration*.xml`: replaced `44100 48000` / `48000 44100` with `48000`.
- `vendor/etc/dolby/dax-default.xml`, `odm/etc/vconfig/audio/dolby/dax-default.xml`, and `vendor/firmware/dax_param.bin`: installed `SM-S948B` Dolby tuning configs and firmware.
- `vendor/etc/media_codecs_c2.xml`: raised `c2.android.hevc.decoder` limits to `4096x2176` / `50000000` bps.

## Rebuilding

```powershell
python src\stage_and_pack.py --debug-adb
```

## Round 19 (Live DSU fixes + persistent repack of system, vendor, odm)

1. **45W Super Fast Charging stability (`src/build_health_shim.py`)**:
   - Observed `online:19, mcc:4500000, mcv:10000000, hvc:true` dropping back to `online:11` (`mcc:2000000, mcv:9000000`) during PPS taper when `ibat_ua < 3000000` and `vbus_mv < 8000`.
   - Latched `s_latched_fast_mode` in `is_fast_or_hv_charger()` while `/sys/class/power_supply/charger/online == 1` (resetting to `0` on unplug) and added `/sys/devices/platform/charger/adapter_capacity` checks (`>= 25` W or `>= 25000` mW).
   - Verified `vendor.health-default` running cleanly after live deployment.

2. **Black wallpaper and hardware HEVC decoder (`src/apply_snap_oneui_fixes.py`)**:
   - Live `InfinityWallpaper` (`com.samsung.android.wallpaper.live`) failed with `C2SoftHevcDec: Fatal error in decoder 0x43dd` and `SprWallpaper|InfinityWallpaper: onFrameChanged: seekTo failed` because `debug.stagefright.ccodec=1` disabled `media_codecs_c2.xml` in `MediaCodecList`, leaving `c2.mtk.hevc.decoder` unregistered and forcing `1440x3120` HEVC playback onto `c2.android.hevc.decoder`.
   - Set `debug.stagefright.ccodec=4` in `/system/build.prop` (tested live + soft-rebooted DSU). Confirmed `c2.mtk.hevc.decoder` (`v4l2` HW decoder) active at `1440x3120 (fps:90)` with zero `SprWallpaper` errors.

3. **SIM / RIL (`src/seh_radio_sim_hal.cpp`, `src/build_ril_sim_kick.py`, `src/apply_snap_oneui_fixes.py`)**:
   - Traced `SemRIL.getIccCardStatus()` in `telephony-common.jar`: Samsung `SemRIL` queries `ServiceManager.waitForDeclaredService("vendor.samsung.hardware.radio.sim.ISehRadioSim/slot1")` and returns `RADIO_NOT_AVAILABLE` without calling `IRadioSim/slot1` when `ISehRadioSim` is absent from VINTF.
   - Added `AIBinder_markVintfStability()` in `seh_radio_sim_hal.cpp`, installed `vendor.samsung.hardware.radio.sim-service` (`u:object_r:rild_exec:s0`), `/vendor/etc/init/seh-radio-sim.rc`, `/vendor/etc/vintf/manifest/seh-radio-sim.xml`, and `hal_radio_service` entries in `vendor_service_contexts`.
   - Updated `libmtkrillog.so` (`src/build_ril_sim_kick.py`) to export `mtkLogV/D/I/W/E/mtkAssert`, patch `radioSim::getIccCardStatusResponse` via `.data.rel.ro`/`.data` RW scan, and call `_ZN8radioSim19simStatusChangedIndEjii9RIL_ErrnoPKvm`.

4. **Full Samsung identity (`src/apply_snap_oneui_fixes.py`)**:
   - Tested live with `resetprop` and soft reboot (`stop ; start`), then persisted `ro.product.{vendor,odm,bootimage}.{brand,manufacturer,device,name,model}`, `ro.{vendor,odm,bootimage}.build.fingerprint`, and `ro.product.board=m3q` in `vendor/build.prop` and `odm/etc/build.prop`, removing `ro.tr_build.bom` and `ro.tran.odm.version`.

## Round 20 (RescueParty reboot, SIM persistence, 45W SFC 2.0, SSRM Warning, and Display fixes)

1. **RescueParty warm reboot by `com.sec.imsservice` (`src/apply_snap_oneui_fixes.py`)**:
   - `pstore` logs (`sys.boot.reason=reboot,rescueparty_warm_reboot_by_oom`, `console-ramoops-0`, `pmsg-ramoops-0`) showed `com.sec.imsservice` (`sharedUserId="android.uid.system"`, `system_app` domain) crashing repeatedly in `IilManager.updateTwwan911Timer` with `failed to set system property "ril.twwan911Timer" to "0"`, triggering `SecRescueParty` warm reboot.
   - Added `(allow system_app_202504 radio_prop (property_service (set)))`, `(allow system_app_202504 radio_prop (file (read getattr map open)))`, and `(allow vold_202504 dumplog_data_file (dir (search read open getattr)))` in `odm_sepolicy.cil`.

2. **SIM / `ISehRadioSim` boot persistence (`src/seh_radio_sim_hal.cpp`, `src/build_seh_radio_sim_hal.py`, `src/apply_snap_oneui_fixes.py`)**:
   - Fixed `seh-radio-sim.rc` by removing invalid `seclabel u:r:mtk_hal_rild:s0` (so `rild_exec` transitions to `u:r:rild:s0` cleanly), added `AIBinder_associateClass(resp, g_resp_cls)` in `seh_radio_sim_hal.cpp` so `AIBinder_prepareTransaction` succeeds, and added `rild <-> radio_202504` binder and `hal_radio_service` rules in `odm_sepolicy.cil`.

3. **45W Super Fast Charging 2.0 (`src/build_health_shim.py`)**:
   - Verified in `SystemUI.apk` (`KeyguardIndicationController`) and `services.jar` (`BatteryService.sendBatteryChangedIntentLocked`) that 45W (`mSuperFastCharger == 4`) reads `Intent` extra `charger_type` from `SehHealthInfo.batteryHighVoltageCharger` (`/sys/class/power_supply/battery/hv_charger_status`).
   - Updated `/battery/hv_charger_status` in `src/build_health_shim.py` to return `4` when `hv >= 2 && is_apdo`.

4. **SSRM Warning (`src/apply_snap_oneui_fixes.py`)**:
   - Decrypted `SDHMS.apk` `assets/siop_model` (`SHA-256("siop_m3q_sm8850")`) and checked `SiopExpression.g0`: `cpu_freq_table`, `gpu_freq_table`, and `npu_state_list` in `vendor/etc/hyper/` were missing several `SM-S948B` frequencies referenced by `siop_model.xml` (`2880000`, `2668800`, `2438400`, `2227200`, `2112000`, `1862400`, `1747200`, `1632000`, `1497600`, `883200`, GPU `500`, NPU `6` and `7`). Added all missing entries to `hyper_tables`.

5. **Display brightness, auto-brightness, color mode, eye comfort, and refresh rate (`src/build_power_overlay.py`, `src/apply_snap_oneui_fixes.py`)**:
   - Extended `X6871OneUI9PowerOverlay.apk` (`res/values/config.xml`) to override `m3q_rro.apk` with `X6871` brightness range (`0.0..1.0`, max `255`), matching 2-point `config_screenBrightnessBacklight`, `config_screenBrightnessNits`, and `config_screenBrightnessNitsPrivacy` (`[5, 550]`, required by `BrightnessMappingStrategy.create`), `config_dynamic_automatic_brightness_available=false`, `X6871` stock 17-point auto-brightness lux/nits curve, `config_availableColorModes=[0, 7, 9]`, `config_nightDisplayAvailable=true`, `config_defaultPeakRefreshRate=120`, and `config_defaultRefreshRate=60`.
   - Updated `floating_feature.xml` (`SEC_FLOATING_FEATURE_LCD_CONFIG_HFR_MODE=1`, `SEC_FLOATING_FEATURE_LCD_CONFIG_HFR_SUPPORTED_REFRESH_RATE=60,120`, `SEC_FLOATING_FEATURE_LCD_SUPPORT_MDNIE_HW=FALSE`).

## Round 21 (Display bridge, 5G Only menu, 45W lockscreen timing, Signal bars HAL, and SIM 2 prep)

1. **Display brightness, auto-brightness, screen color mode, eye comfort, and refresh rate (`src/build_power_overlay.py`, `src/apply_snap_oneui_fixes.py`)**:
   - Updated `config_availableColorModes` in `X6871OneUI9PowerOverlay.apk` from SurfaceFlinger values `[0, 7, 9]` to Android `ColorDisplayManager` mode IDs `[0, 1, 2, 3]` so `service call color_display 18 i32 <mode>` switches color modes cleanly (`Color mode: 0` Natural / `Color mode: 2` Vivid).
   - Added `/system/system/bin/x6871_display_bridge.sh` and `/system/system/etc/init/x6871_display_bridge.rc` to bridge Samsung Settings keys (`blue_light_filter`, `blue_light_filter_opacity`, `screen_mode_setting`, `refresh_rate_mode`) to `night_display_activated`, `night_display_color_temperature`, `color_display`, `peak_refresh_rate`, and `min_refresh_rate`.
   - Verified live on DSU: Eye Comfort (`Activated: true`, `Color temp: 3350`), Screen Color Mode (`0` / `2`), Refresh Rate (`60.0` / `120.00001`), Brightness (`lcd-backlight/brightness` `383` / `4010` of `5119`), and Auto-Brightness (`AutomaticBrightnessController$3` active on `stk35f62_als`).

2. **5G Only / NR Only in native Network mode menu (`src/apply_snap_oneui_fixes.py`)**:
   - Reverse-engineered `TelephonyUI.apk` (`NetworkModePreference`, `Ly3/w`, `Ly3/e`, `Ly3/h0`) and `framework.jar` (`SemCarrierFeature`, `FeatureUtil`, `SecCarrier`, `TextDecoder`).
   - Generated Samsung `TextDecoder`-encoded (`gzip` + `salts` + `shifts`) `/system/system/etc/carrier/customer_carrier_feature.json` with `CarrierFeature_VoiceCall_ConfigNetworkList=ADD_5GONLY`, plus `persist.radio.def_network=26,26`, `persist.sys.nw_path=/system/etc/carrier`, `mdc.system.nw_path=/system/etc/carrier`, and `persist.sys.matched_code=UKN` in `system/system/build.prop`.
   - Verified live on DSU: `Mobile networks -> Network mode` shows `5G preferred`, `LTE preferred`, `3G preferred`, `LTE only`, and `5G only` without patching any APK.

3. **45W Super Fast Charging 2.0 on lock screen (`src/build_health_shim.py`)**:
   - Reverse-engineered `SystemUI.apk` (`KeyguardIndicationController$BaseKeyguardCallback.onRefreshBatteryInfo`): `mIsNeededShowChargingType` is only set `true` for 3000 ms when `mPowerPluggedIn` transitions `false -> true`. On MTK PD/PPS chargers, PD negotiation completes 1-2 seconds after `charger/online` becomes `1`, so `hv_charger_status=4` arrives after `mPowerPluggedIn` is already `true`.
   - Tested a 2200 ms `is_plug_settling()` delay in `libseh_health_shim.so`, but `health_launcher` only polls sysfs on kernel `uevent` or every 60s, so returning `Discharging` at `t=0` uevents prevented charging from showing immediately on plug-in. Reverted `is_plug_settling()` in `src/build_health_shim.py` (`32256` bytes, verified live on DSU: `status: 2`, `USB powered: true`).
   - Kept `hv_charger_status=4`, `online=19`, `current_max=4500000`, `voltage_max=10000000` active in `libseh_health_shim.so`.

4. **Status bar signal bars (`src/seh_radio_sim_hal.cpp`, `src/apply_snap_oneui_fixes.py`)**:
   - Reverse-engineered `SystemUI.apk`, `framework.jar`, and `telephony-common.jar`: `SystemUI` calls `SignalStrength.getVendorLevel()`, which reads `mSignalBarInfos` populated by `vendor.samsung.hardware.radio.network.ISehRadioNetwork` (`setResponseFunctions` tx `21`, `ISehRadioNetworkIndication.signalLevelInfoChanged` tx `14`, `SehSignalBar`).
   - Added `ISehRadioNetwork/slot1` and `ISehRadioNetwork/slot2` registration, `seh-radio-sim.xml`, and `vendor_service_contexts` entries (`hal_radio_service`). Rebuilt `vendor.samsung.hardware.radio.sim-service` (`9712` bytes, exit 0). Cannot be tested live on DSU until `vendor.img` is repacked because `servicemanager` loads `vendor_service_contexts` only at boot.

5. **SIM 2 (`src/seh_radio_sim_hal.cpp`, `src/apply_snap_oneui_fixes.py`)**:
   - Set distinct slot 2 `iccid` in `seh_radio_sim_hal.cpp` and `nfc.product.support.esim=0` + `ro.telephony.sim_slots.count=2` in `vendor/build.prop` / `odm/etc/build.prop` (pending `vendor.img` repack; live `radio` logs showed `RadioConfig` mapping logical slot 1 to physical slot 2 eSIM while `mtkfusionrild` reported `CARDSTATE_ABSENT` on `physicalSlotIndex=1`).

## Round 22 (Fix no-display minimum backlight, Enforcing display_bridge transition, and ISehRadioNetwork signal bars)

1. **No display after boot (`src/build_power_overlay.py`)**:
   - `dumpsys display` (`BrightnessEvent`) showed `DisplayPowerController[0]` dropping to `brt=0.0(0.0%), nits=5.0, lux=0.0` 13 seconds after boot because `autoBrightness=true` by default on OneUI and `config_screenBrightnessBacklight` started at `0` (`lcd-backlight/brightness = 0`, panel backlight off).
   - Raised `config_screenBrightnessSettingMinimumFloat` to `0.04`, `config_screenBrightnessSettingMinimum` to `10`, `config_screenBrightnessDoze` to `10`, `config_screenBrightnessBacklight` to `[10, 255]`, and `config_autoBrightnessDisplayValuesNits[0]` to `15`.

2. **`x6871_display_bridge.rc` Enforcing SELinux (`src/apply_snap_oneui_fixes.py`)**:
   - Kernel `dmesg` showed `avc: denied { transition } for comm="init" path="/system/bin/sh" scontext=u:r:init:s0 tcontext=u:r:su:s0`.
   - Switched `x6871_display_bridge.rc` to `user shell`, `group shell system`, `seclabel u:r:shell:s0`, which is permitted by `plat_sepolicy.cil` (`allow init shell (process (transition))`).

3. **Status bar signal bars (`src/seh_radio_sim_hal.cpp`, `src/build_seh_radio_sim_hal.py`)**:
   - Fixed `send_signal_level_info()` to use `FLAG_ONEWAY` (`1`) for `ISehRadioNetworkIndication.signalLevelInfoChanged` (tx `14`) and added a background `signal_bar_loop` (`100 ms` initial burst for `1s`, then every `5s`) so `SignalStrengthController` (`SSCtr-0`) receives `SignalBarInfo(4)` before `SIGNAL_STRENGTH` settles (`10528` bytes, verified `rc=0` and `SSCtr-0 : EVENT_SIGNAL_LEVEL_INFO_CHANGED - SignalBarInfo{ cdmaLevel=4 ... lteLevel=4 nrLevel=4 }`).

## Round 23 (Generic SIM HAL + RilMonitor fix, 45W debounce, NowBar lockscreen animation, DPI/display bridge SAR labels, QTI loc_sys_service disable)

1. **Generic `ISehRadioSim` HAL and `RilMonitor` crash fix (`src/seh_radio_sim_hal.cpp`, `src/build_seh_radio_sim_hal.py`)**:
   - Removed all hardcoded ICCID and ATR strings from `seh_radio_sim_hal.cpp`. Slot presence now checks `vendor.gsm.ril.uicctype` / `vendor.gsm.ril.fulluicctype` (and `.2` for slot 2), leaving `iccid` and `atr` empty so `SubscriptionManagerService` uses the real ICCID/ATR from `mtkfusionrild`'s standard `IRadioSim` for any device and SIM card.
   - Added `send_sim_not_supported_response()` (`SehRadioResponseInfo` error `6`, `REQUEST_NOT_SUPPORTED`) for unhandled `ISehRadioSim` transactions `2..12` (including `tx=3` `getPhonebookStorageInfo` which previously timed out `SemRIL`'s 60s `RilMonitor` watchdog and crashed `com.android.phone`).
   - Rebuilt `vendor.samsung.hardware.radio.sim-service` (`10936` bytes, exit 0) and verified live on DSU (`mSimState[0]=LOADED`, `subId=1`, `ICCID: 89918600400111878214`, `SignalBarInfo` level 4).

2. **45W Super Fast Charging consistency and Lockscreen NowBar animation (`src/build_health_shim.py`, `src/apply_snap_oneui_fixes.py`)**:
   - Added `s_offline_streak >= 3` debounce before clearing `s_latched_fast_mode` in `is_fast_or_hv_charger()` so brief `charger/online` drops during PD/PPS renegotiation do not drop 45W mode, and added `Charging_mode` (`PPS`/`PE5`/`PD`) and lowercase `pd` checks (`32784` bytes, rebuilt exit 0, verified live on DSU).
   - Found why `PowerUI.ChargingAnimationUI` failed to attach `ChargerNowBarView` on lockscreen (`attached=false`, `forceDismissOverlay` timeout): `NowBarItemManager.filterVisibleList` logged `notiShowStateOnLockscreen is false` because `lock_screen_show_notifications` was `0`. Verified live on DSU that `settings put secure lock_screen_show_notifications 1` makes `NowBar` attach (`attached=true`, `visibleList size = 1`) and play `onChargerAnimationEnd`. Added one-time initialization in `x6871_display_bridge.sh`.

3. **DPI 480, Display Bridge (`refresh_rate_mode` in `secure`), and SAR `system_file_contexts` (`src/apply_snap_oneui_fixes.py`)**:
   - Fixed `config/system_file_contexts` paths to use the SAR `/system/system/...` prefix for `x6871_display_bridge.sh`, `x6871_display_bridge.rc`, and `/system/system/etc/carrier(/.*)?` so `mkfs.erofs` no longer leaves them `u:object_r:unlabeled:s0` (which blocked `x6871_display_bridge.sh` from starting at boot).
   - Moved `wm density 480` into `x6871_display_bridge.sh` after `sys.boot_completed=1` (`Override density: 480` verified live) and updated `refresh_rate_mode` lookup to read `settings get secure refresh_rate_mode` (OneUI 9 `SecSettings` writes `secure`, not `system`). Verified Eye Comfort (`Night display: Activated: true`, `Color temp: 3350`), Color Mode (`0` / `2`), and Refresh Rate (`60.0` / `120.0`) live on DSU.

4. **Lockscreen PIN / Keyboard lag investigation (`src/apply_snap_oneui_fixes.py`)**:
   - Live `logcat` during `ChooseLockGeneric` / `ChooseLockPassword` showed `system_server` binder stalls (`IKnoxGuardManager` 75211ms, `ISehKg30/default` and `ISehVaultKeeper/default` 1s `waitForService` loops) and `loc_sys_service` spinning every 1s waiting for Qualcomm `vendor.qti.gnss.ILocAidlGnss/default`. Disabled `loc_sys_service` in `system_ext/etc/init/loc_sys_service.rc` (`disabled`) and stopped it live on DSU.

## Round 24 (`ISehRadioData`, SurfaceFlinger color management, and KnoxGuard removal)

1. **`ISehRadioData` HAL and `ril.halservice.registered` (`src/seh_radio_sim_hal.cpp`, `src/apply_snap_oneui_fixes.py`)**:
   - `SEM_RILJ` logged `getSehRadioServiceProxy: SEH_DATA for slot1 is disabled` and `PhoneSwitcherForMultiSim: DDS change failed`, while `com.sec.phone` (`RILS`) polled `ril.halservice.registered.slot1 : false` every 500ms.
   - Added `vendor.samsung.hardware.radio.data.ISehRadioData/slot1` and `/slot2` (`version=2`, `setDataAllowed`, `setMobileDataSetting`, `setResponseFunctions`, `setThroughputPeriodicTime`, `getThroughputState`) to `seh_radio_sim_hal.cpp` (`12840` bytes, exit 0), declared them in `seh-radio-sim.xml` + `vendor_service_contexts`, and set `ril.halservice.registered.slot1=true` and `.slot2=true` in `seh-radio-sim.rc`.

2. **SurfaceFlinger managed color mode & Eye Comfort (`src/apply_snap_oneui_fixes.py`)**:
   - `dumpsys SurfaceFlinger` showed `DisplayColorSetting: Unmanaged`, which prevented `ColorDisplayService` from switching `Current color mode` (`ColorMode::NATIVE` / `SRGB` / `DISPLAY_P3`), while `NightDisplay` (`Eye Comfort`) applied `colorTransformMatrix`.
   - Added `ro.surface_flinger.use_color_management=true` and `ro.surface_flinger.has_wide_color_display=true` to `system/system/build.prop` and updated `x6871_display_bridge.sh` to invoke `service call color_display 7` (`setNightDisplayActivated`) and `9` (`setNightDisplayColorTemperature`) directly alongside `settings put secure`.

3. **KnoxGuard `8135` lock screen and `ISehBluetooth` Settings ANR fix (`src/seh_bluetooth_hal.cpp`, `src/build_seh_bluetooth_hal.py`, `src/apply_snap_oneui_fixes.py`)**:
   - Bind-mounting `/system/priv-app/KnoxGuard` away triggered `KeyguardSecSecurityContainer: showSecurityScreen(KNOXGUARD)` (error `8135`) because `KnoxGuard30Service` in `services.jar` saw `knox.kg.state=Error`. Reverted `KnoxGuard.apk` removal in `apply_snap_oneui_fixes.py` and cleared `8135` live with `setprop knox.kg.state Completed` + `SystemUI` restart.
   - `/data/anr/anr_2026-12-20-14-13-51-989` and `debuggerd` on `com.android.bluetooth` (`22489`) and `system_server` (`11010`) showed `Settings` (`LocalBluetoothManager.getInstance`) and `AdapterService` deadlocked in `IBluetoothManager.registerAdapter` because `BluetoothManagerService.getSecBTAIDLServiceMockable` blocked indefinitely in `waitForService("vendor.samsung.hardware.bluetooth.ISehBluetooth/default")`.
   - Built `vendor.samsung.hardware.bluetooth-service` (`src/seh_bluetooth_hal.cpp`, `src/build_seh_bluetooth_hal.py`, `4224` bytes) implementing `ISehBluetooth` (`writeFile`, `readFile`, `setProperty`, `getProperty`) and wired its VINTF manifest, init RC, and `vendor_service_contexts` (`hal_bluetooth_service`) in `apply_snap_oneui_fixes.py`. Live registration on DSU returned `-3` only because `vendor_service_contexts` is loaded at early boot and requires repacking `vendor.img`.

4. **`ISehRadioNetwork` `RilMonitor` timeout fix (`src/seh_radio_sim_hal.cpp`)**:
   - `RilMonitor` was killing `com.android.phone` every ~60s with `No Response for GET_VENDOR_CONFIGURATION(10050)` because `ISehRadioNetwork.getVendorSpecificConfiguration` (`tx=11`) had no response handler.
   - Added `REQUEST_NOT_SUPPORTED` (`6`) responses in `handle_net_transact()` for all `ISehRadioNetwork` requests `1..20` and `22..31` with matching parcel arguments (`13744` bytes, rebuilt exit 0). Verified live on DSU: `slot1 net tx=11(2) -> REQUEST_NOT_SUPPORTED rc=0` and `slot2 net tx=11(5) -> REQUEST_NOT_SUPPORTED rc=0`.

## Round 25 (Fix `com.android.phone` startup deadlock, generic SIM/USIM handling, and repack fixed images)

1. **`com.android.phone` startup timeout root cause (`debuggerd` + `logcat`)**:
   - Live `debuggerd -b` on `com.android.phone` showed its main thread blocked in `CallNotifier.<init>` -> `BluetoothAdapter.getDefaultAdapter()` -> `IBluetoothManager.registerAdapter` because `system_server` (`BluetoothManagerService.getSecBTAIDLServiceMockable`) was stuck in `ServiceManager.waitForService("vendor.samsung.hardware.bluetooth.ISehBluetooth/default")`, which eventually triggered a `system_server` Watchdog reboot back to stock.
   - This happened on the un-repacked DSU `vendor.img` because `servicemanager` rejects `addService` (`EX_SECURITY` `-3`) even in Permissive mode when `ISehBluetooth/default` and `ISehRadioData/slot1..2` are absent from the boot-time `vendor_service_contexts`.

2. **Packer & generic SIM 1 / SIM 2 HAL fixes (`src/stage_and_pack.py`, `src/apply_snap_oneui_fixes.py`, `src/seh_radio_sim_hal.cpp`)**:
   - Updated `stage_and_pack.py` to build `vendor.samsung.hardware.bluetooth-service` via `build_seh_bluetooth_hal.py` on the host and push it to `/data/local/tmp/snap_oneui_pack_work/`, and updated `apply_snap_oneui_fixes.py` to install the prebuilt binary cleanly (`copy_unlink` with `0755`).
   - Updated `seh_radio_sim_hal.cpp` `getIccCardStatus()` to set `appType` (`APPTYPE_SIM=1` vs `APPTYPE_USIM=2`) and `appLabelPtr` dynamically from `vendor.gsm.ril.uicctype` / `.2` while returning `CARDSTATE_ABSENT` (`0`) with `applications.length = 0` when a slot is empty (such as uninserted SIM 2).
   - Repacked only the three modified images (`system.img`, `system_ext.img`, `vendor.img`) via `stage_and_pack.py --debug-adb --only system,system_ext,vendor` to `/storage/emulated/0/DNA/DNA_ONEUI-SNAP-Out/` (`fsck.erofs` and loop-mount verified, exit `0`, not copied to `/data/gsi/dsu/dsu/`).

## Round 26 (Health launcher preload, SIM Manager / eSIM prop fix, and 5G Only Network Mode)

1. **Charging shim preload (`src/build_health_launcher.py`, `src/stage_and_pack.py`, `src/apply_snap_oneui_fixes.py`)**:
   - `vendor.samsung.hardware.health-service` ran on DSU without `libseh_health_shim.so` mapped because `health_launcher` was never built or pushed by `stage_and_pack.py`.
   - Added `src/build_health_launcher.py` (sets `LD_PRELOAD=/vendor/lib64/libseh_health_shim.so` and execs `vendor.samsung.hardware.health-service`) and wired it into `stage_and_pack.py` and `apply_snap_oneui_fixes.py`. Verified live on DSU via bind-mounted `health_launcher_live`: `libseh_health_shim.so` mapped into `health_real`, restoring `Max charging current: 500000`, `Max charging voltage: 5000000`, and `Charge counter: 4150000..4450000`.

2. **SIM Manager error and eSIM property (`src/apply_snap_oneui_fixes.py`)**:
   - `SimCardMgrActivity` aborted with "Cannot connect to SIM" because `FT.SimUtilFeature` saw `radioStateForLogicalSlot2 = 2` (`RADIO_UNAVAILABLE`) while `nfc.product.support.esim` was still `1` (`vendor/build.prop` had no existing `nfc.product.support.esim=` line for `id_map` to replace).
   - Updated `apply_snap_oneui_fixes.py` to append `nfc.product.support.esim=0` and `ro.telephony.sim_slots.count=2` to `vendor/build.prop` via `ensure_config_line`. Verified live on DSU after restarting `vendor.ril-daemon-mtk`: SIM 1 registered (`Jio True5G`, `NR_SA`, `mDataConnectionState=2`), slot 2 reported `POWER_OFF`, and `SimCardMgrActivity` opened cleanly with no error toast.

3. **5G Only / CarrierFeature (`src/apply_snap_oneui_fixes.py`)**:
   - `NetworkModeData` (`La4/c;->a` in `TelephonyUI.apk`) logged `defNetwork(0)` because `/system/etc/init/init.rilcommon.rc` copied `ro.telephony.default_network` (`32,32,32,32`) into `ro.ril.def_network_after_check_tdscdma`, breaking `SemSystemProperties.getInt`.
   - Commented out the `init.rilcommon.rc` overwrite in `apply_snap_oneui_fixes.py`, set `ro.ril.def_network_after_check_tdscdma=26`, `mdc.matched_code=UKN`, and `mdc.matched_code2=UKN` in `system/system/build.prop`, and added a `"default"` block to `customer_carrier_feature.json`.

## Round 27 (Full Samsung identity without `tr_manifest` override)

1. **Identity override root cause (`/odm/etc/build.prop` + `/mnt/vendor/tr_manifest/build.prop`)**:
   - Even with `vendor/build.prop` and `odm/etc/build.prop` set to `SM-S948B / samsung / m3q`, `getprop` on DSU still reported `ro.product.brand=Infinix`, `ro.product.vendor.brand=Infinix`, `ro.build.product=Infinix-X6871`, and `ro.build.fingerprint=Infinix/...`.
   - Live inspection showed `/odm/etc/build.prop` line 232 ended with `import /mnt/vendor/tr_manifest/build.prop` (mounted from the stock `tr_manifest` logical partition), which set `Infinix` / `X6871` across `ro.product.*`, `ro.product.vendor.*`, `ro.product.odm.*`, `ro.product.bootimage.*`, and `ro.product.vendor_dlkm.*` before `vendor/build.prop` could take effect.
   - Updated `apply_snap_oneui_fixes.py` to strip `import /mnt/vendor/tr_manifest/build.prop` from `odm/etc/build.prop` and explicitly write `samsung / m3q / m3qxxx / SM-S948B` for `ro.product.*`, `ro.build.product`, `ro.build.fingerprint`, `ro.product.bootimage.*`, `ro.product.vendor_dlkm.*`, and `ro.product.odm_dlkm.*` in `odm/etc/build.prop` (requires repacking `odm.img` to take effect at early boot).

## Round 28 (Remove eSIM support and fix Mobile networks visibility in Settings)

1. **Mobile networks missing in Settings -> Connections (`src/seh_radio_sim_hal.cpp`, `src/build_seh_radio_sim_hal.py`, `src/apply_snap_oneui_fixes.py`)**:
   - `SecMobileNetworkPreferenceController.getAvailabilityStatus` in `SecSettings.apk` logged `isHideMobileNetworks: return true` (`remove mobile network by HideMobildeNetwork`) because `ConnectionsUtils.isDuosModel()` and `gsm.sim.currentcardstatus` (`"3"` for present, `"0"`/`"9"` for absent) were missing or empty.
   - Added `__system_property_set("gsm.sim.currentcardstatus", ...)` in `seh_radio_sim_hal.cpp` (`getIccCardStatus`) computed dynamically from `vendor.gsm.ril.uicctype` / `.2` (`"3,0"` for SIM 1 only, `"3,3"` for dual SIM, `"0,3"` for SIM 2 only, `"0,0"` for no SIM), and set `ro.multisim.simslotcount=2` in `system/system/build.prop`.

2. **Remove eSIM support (`src/apply_snap_oneui_fixes.py`)**:
   - `pm list features` exposed `android.hardware.telephony.euicc` and `android.hardware.telephony.euicc.mep` from `/system/etc/permissions/privapp-permissions-com.samsung.euicc*.xml`, alongside `EsimClient`, `EsimKeyString`, `EuiccGoogle`, and `EuiccService` in `/system/priv-app/`.
   - Updated `apply_snap_oneui_fixes.py` to remove those four eSIM priv-app directories and their permission/default-permission/autoinstall/sysconfig XML files, in addition to setting `nfc.product.support.esim=0` in `vendor/build.prop`.
   - Also populated `customer_carrier_feature.json` with all canonical IDs parsed from `carrier_canonical_id_list.json` so `SemCarrierFeature` matches any SIM card.

## Round 29 (`ril.ICC_TYPE0`/`1` and live verification of Mobile networks + eSIM removal)

1. **`ril.ICC_TYPE0` and `ril.ICC_TYPE1` (`src/seh_radio_sim_hal.cpp`)**:
   - `SecSimFeatureProviderImpl.getEnabledSimCnt()` in `SecSettings.apk` (`classes3.dex`) read `phone1_on`/`phone2_on` and `ril.ICC_TYPE0`/`ril.ICC_TYPE1` (`"0"` absent, `"1"` SIM, `"2"` USIM), returning `0` and causing `ConnectionsUtils.isNoSIM` to hide **Mobile networks** even when `gsm.sim.currentcardstatus=3,0`.
   - Updated `seh_radio_sim_hal.cpp` to set `ril.ICC_TYPE0` and `ril.ICC_TYPE1` dynamically from `vendor.gsm.ril.uicctype` / `.2` alongside `gsm.sim.currentcardstatus` (`14344` bytes, exit `0`).
   - Verified live on DSU after soft reboot and `vendor.ril-daemon-mtk` restart: `pm list features | grep euicc` and `pm list packages | grep -E 'euicc|esim'` both returned empty, `SecSimFeatureProvider: getEnabledSimCnt : 1`, `Mobile networks` appeared in Settings -> Connections (`uiautomator` dump), `SimCardMgrActivity` opened cleanly, and `SIM 1` registered on `Jio True5G` (`NR_SA`) while `SIM 2` (uninserted) stayed `POWER_OFF`.

## Round 30 (SIM Manager clickable state, Face Unlock bridge, and FOD / `ISehFingerprint` HAL)

1. **SIM Manager unclickable controls (`src/seh_radio_sim_hal.cpp`)**:
   - `SimCardMgrActivity` (`TelephonyUI.apk`) disabled SIM 1 toggles and menus whenever `ril.rildreset_state` was `1` (`FT.SimUtilFeature: isRadioPowerUnavailable : true Rild Reset State`).
   - Updated `seh_radio_sim_hal.cpp` to clear `ril.rildreset_state` to `"0"` whenever `getIccCardStatus` updates `gsm.sim.currentcardstatus`, and rebuilt `vendor.samsung.hardware.radio.sim-service` (`14376` bytes).
   - Verified live on DSU (`resetprop ril.rildreset_state 0`): `SIM 1`, `on_off_switch`, `Mobile data`, and `More SIM settings` all became enabled and clickable in `SimCardMgrActivity`.

2. **Face Unlock (`src/seh_face_shim.cpp`, `src/build_face_shim.py`, `src/face_assets/`)**:
   - `SemFaceServiceExImpl.semConnectSession` in `services.jar` failed with `HAL died` because stock `android.hardware.biometrics.face.IFace/default` had no `ISehFace` binder extension (`getExtension()` returned `null`). In addition, `libstfaceunlockppl.so` (`st_face_init_license`) returned `-14` when `ro.product.*` reported `samsung / SM-S948B` or `/proc/self/cmdline` did not match `/vendor/bin/hw/android.hardware.biometrics.face-service`.
   - Built `libseh_face_shim.so` (`LD_PRELOAD` via `face_launcher`) to hook `AServiceManager_registerLazyService` / `AServiceManager_addService`, attach `ISehFace` (`createSession` -> `ISehSession` wrapping `ISession` via `getExtension()`), forward `ISehSession::authenticate` (`tx=1, 13, 16`) to `ISession::authenticate` (`tx=5`) for lock-screen unlock, spoof `/proc/self/cmdline` via `pipe2`, and spoof `ro.product.*` via `dlsym` + `__system_property_get` / `property_get` only inside `face-service`.
   - Paired with the Camera2 preview Surface bridge (`face_assets/face.default.so`, `face_assets/face.stock.so`, `face_assets/android.hardware.biometrics.face-service`).
   - Verified live on DSU: `SEH_FACE_SHIM` attached `ISehFace` (`ext_rc=0`), `FaceHalHW` passed license init, `X6871FaceWrap` opened front camera `1` and streamed NV21 frames, `BSS_FaceEnrollActivity` reached `onEnrollmentProgress : 100`, and lock-screen wake triggered `FaceVirtualHalSession: authenticate` and opened Camera ID `1`.

3. **FOD / Fingerprint (`src/seh_fp_shim.cpp`, `src/build_fp_shim.py`, `src/apply_snap_oneui_fixes.py`, `src/stage_and_pack.py`)**:
   - `FingerprintProvider.getSehFingerprint` in `services.jar` obtains `ISehFingerprint` via `IFingerprint.asBinder().getExtension()` and calls `sehRequest(sensorId, cmd, param, inputBuffer)` (`SehResult`).
   - Built `libseh_fp_shim.so` (`LD_PRELOAD` via `fp_launcher`) to attach `ISehFingerprint` (`sehRequest` returning `SehResult{retValue=0}`) onto stock `android.hardware.biometrics.fingerprint.IFingerprint/default`.
   - Updated `apply_snap_oneui_fixes.py` and `stage_and_pack.py` to restore `odm/etc/vintf/manifest/fingerprint-default.xml` (V3 AIDL), enable `vendor.fingerprint-default` in `odm/etc/init/fingerprint-default.rc`, install `fp_launcher` + `libseh_fp_shim.so`, and patch `vendor/lib64/hw/hwcomposer.mtk_common.so` at `0x51F7F` (`OnScreenFingerprintDimLayer` -> `VRI[FP Maskview`) for OneUI 9 FOD HBM.
   - Note: Live DSU `servicemanager` rejected `IFingerprint/default` with `VINTF declaration error` because `fingerprint-default.xml` was absent from `/odm/etc/vintf/manifest/` at boot; requires repacked `odm.img` / `vendor.img` boot to activate end-to-end.

## Round 31 (Fix Screen lock & biometrics hang and Face enrollment 95% jump)

1. **Screen lock and biometrics hang (`src/engmode_jni_stub.c`, `src/build_engmode_stub.py`, `src/apply_snap_oneui_fixes.py`)**:
   - Opening `Screen lock and biometrics` (`ChooseLockGeneric` / `ConfirmDeviceCredentialBaseActivity`) blocked on the UI thread inside `engmode_client_aidl` (`Waiting for service 'vendor.samsung.hardware.security.engmode.ISehEngmode/default'`).
   - Built a fast-fail `lib.engmodejni.samsung.so` (`13672` bytes) that returns `-1` / `0` / `NULL` immediately without blocking on `ISehEngmode/default`.
   - Verified live on DSU: `ChooseLockGenericFragment` -> `ConfirmDeviceCredentialBaseActivity` opened in ~`148ms` with zero hang.

2. **Face enrollment 95% / 20% default progress (`src/face_enroll_wrapper.cpp`, `src/build_face_wrapper.py`)**:
   - `FaceEnrollActivity$6.onEnrollmentProgress` in `BiometricSetting.apk` computes `percent = 100 - remaining`. Transsion `face.stock.so` emits `remaining = 5` on the initial frame before any face is detected (`5 -> 4 -> 3 -> 2 -> 1 -> 0`).
   - Built `face.default.so` (`55576` bytes) from `face_enroll_wrapper.cpp` to suppress `remaining >= 5` and scale `4..1` to `80, 60, 40, 20` (`20%, 40%, 60%, 80%`, then `0 -> 100%`).
   - Verified live on DSU: `FaceEnrollActivity` (`uiautomator` dump) starts at `0 %` (`Position your face in the frame`) and waits for a real face.

3. **Repacked fixed images on stock (`src/stage_and_pack.py --debug-adb --only system,vendor,odm`)**:
   - Staged clean DNA trees, applied all Rounds 27-31 fixes, recompiled Enforcing SELinux policy (`precompiled_sepolicy` + sha256 metadata), and packed + loop-mount verified in `/storage/emulated/0/DNA/DNA_ONEUI-SNAP-Out/`:
     - `system.img` (`7,789,359,104` bytes)
     - `vendor.img` (`975,732,736` bytes)
     - `odm.img` (`946,638,848` bytes)

## Round 32 (Enforcing SELinux for Face/FOD, FOD `cmd=6` status, SIM Manager empty slot 2, Identity props)

1. **Face Unlock and FOD blocked by Enforcing SELinux (`src/apply_snap_oneui_fixes.py`)**:
   - On DSU boot, `init` exited `vendor.face-default` and `vendor.fingerprint-default` with status `127` due to Enforcing SELinux `execute_no_trans` denials when `face_launcher` and `fp_launcher` exec'd `android.hardware.biometrics.face-service-real` and `android.hardware.biometrics.fingerprint-service-real`.
   - Verified live on DSU (`setenforce 0; start vendor.face-default; start vendor.fingerprint-default`): both services started, registered `IFace/default` and `IFingerprint/default`, and Face Unlock authenticated (`onAuthenticated(fid=6)`) on lockscreen wake.
   - Added `(allow hal_face_default hal_face_default_exec (file (execute execute_no_trans)))` and `(allow hal_fingerprint_default hal_fingerprint_default_exec (file (execute execute_no_trans)))` to `odm/etc/selinux/odm_sepolicy.cil` in `apply_snap_oneui_fixes.py`.

2. **FOD enrollment `"Fingerprint sensor isn't responding"` (`src/seh_fp_shim.cpp`, `src/libseh_fp_shim.so`)**:
   - `FingerprintEnrollActivity.onCreate` in `BiometricSetting.apk` calls `semGetSensorStatus()` (`sehRequest` `cmd=6`) and shows the error dialog unless `retValue` is `100040` (`STATUS_OK`) or `100041`.
   - Updated `seh_fp_shim.cpp` so `cmd == 6` returns `retValue = 100040`, rebuilt `libseh_fp_shim.so` (`13104` bytes), bind-mounted it live on DSU, and restarted `vendor.fingerprint-default`.
   - Verified live on DSU: `FingerprintEnrollActivity` passed `Fingerprint registration help` -> `Register` (`0 %`, `Press your finger inside the circle`) with `GF_HAL` waiting on `FULL_HBM_SET`.

3. **SIM Manager disabled when SIM 2 is absent (`src/build_ril_sim_kick.py`, `src/libmtkrillog.so`)**:
   - `SimUtilFeature` (`Ly3/i;->p`) in `TelephonyUI.apk` disables all controls in `SimCardMgrActivity` whenever `getRadioStateBySlotId` returns `2` (`RADIO_UNAVAILABLE`) for either slot. When SIM 2 is absent, MTK RIL rejects `RADIO_POWER` with error `54` (`OPERATION_NOT_ALLOWED`) and leaves slot 2 in `RADIO_UNAVAILABLE`.
   - Updated `build_ril_sim_kick.py` (`libmtkrillog.so`, `6984` bytes) to patch `librilfusion.so` immediately on load, hook `radioModem::setRadioPowerResponse` on `err == 54` to call `radioModem::radioStateChangedInd` (`RADIO_OFF = 0`), and periodically emit `radioStateChangedInd` for any slot with an empty `vendor.gsm.ril.uicctype*` so it works on any device regardless of which slot is empty.
   - Verified live on DSU: `RILJ` received `UNSOL_RESPONSE_RADIO_STATE_CHANGED radioStateChanged: OFF [PHONE1]`, and `SimCardMgrActivity` controls (`SIM 1`, `Mobile data`, `More SIM settings`) became enabled.

4. **FOD optical sensor & HBM light (`src/apply_snap_oneui_fixes.py`)**:
   - `BiometricSetting.apk` (`Utils$Config.<clinit>`) reads `SEC_FLOATING_FEATURE_BIOAUTH_CONFIG_FINGERPRINT_FEATURES` from `/system/etc/floating_feature.xml` and only sets `FP_FEATURE_SENSOR_IS_OPTICAL = true` (which creates `VRI[FP Maskview` and draws the FOD light mask) if the value contains `"optical"`. The donor `SM-S948B` XML had `ultrasonic_display_phone`.
   - Updated `apply_snap_oneui_fixes.py` to replace `ultrasonic_display_phone` with `optical_display_phone` in `system/system/etc/floating_feature.xml`, and patched `hwcomposer.mtk_common.so` (`0x51F7F`) to match `VRI[FP Maskview` (the exact `BLAST Consumer` layer name `SurfaceFlinger` sends to `hwcomposer` once `FP_FEATURE_SENSOR_IS_OPTICAL` is `true`), unlinking before writing so the hardlinked stock base is untouched.

5. **Remaining non-Samsung identity and security patch properties (`src/apply_snap_oneui_fixes.py`)**:
   - `getprop` on DSU still showed `ro.vendor.build.security_patch=2026-09-05`, stock `ro.vendor.build.date` / `ro.odm.build.date`, `ro.product.name=X6871-IN` / `ro.build.fingerprint=samsung/X6871-IN/...` (from `/mnt/vendor/tr_manifest/build.prop`), and `ro.product.system_dlkm.*=transsion/tssi`.
   - Added `ro.vendor.build.security_patch=2026-12-05`, `ro.vendor.build.date` / `ro.odm.build.date` (`Thu Dec  3 11:20:13 KST 2026`), `CP2A.260605.016` / `S948BXXS7BZL3` / SDK `37`, `ro.product.name_for_attestation=m3qxxx`, `ro.product.system_dlkm.*` / `ro.system_dlkm.build.fingerprint` overrides, and commented out `tr_manifest` mount lines in `vendor/etc/fstab.mt6895`.

6. **Repacked fixed images on stock (`src/stage_and_pack.py --debug-adb --only system,vendor,odm`)**:
   - Staged clean DNA trees, applied all fixes, recompiled Enforcing SELinux policy (`precompiled_sepolicy`), and packed + loop-mount verified in `/storage/emulated/0/DNA/DNA_ONEUI-SNAP-Out/`:
     - `system.img` (`7,789,359,104` bytes)
     - `vendor.img` (`975,732,736` bytes)
     - `odm.img` (`946,638,848` bytes)




## Round 33 (Face Unlock lockscreen crash, FOD touch/HBM overlay, Samsung identity props)

1. **Face Unlock lockscreen error `"If this keeps happening, restart your phone."` (`src/seh_face_shim.cpp`, `src/libseh_face_shim.so`)**:
   - `tombstone_03` showed `android.hardware.biometrics.face-service` (`pid 1379`) crashing with `SIGABRT` in `aidl::android::hardware::biometrics::face::CancellationSignal::cancel()+20` (`std::__1::future_error: The state of the promise has already been set.`) when `FaceProvider` canceled an already-completed auth session on lockscreen wake, triggering `HAL died` (`errorCode=1`).
   - Updated `seh_face_shim.cpp` to wrap returned `ICancellationSignal` binders in `CancelWrapper` with an atomic `__sync_bool_compare_and_swap` guard so `cancel()` is forwarded at most once.
   - Rebuilt `libseh_face_shim.so` (`37216` bytes), bind-mounted live over `/vendor/lib64/libseh_face_shim.so`, and restarted `vendor.face-default` (`pid 29802`). Verified live on DSU across lockscreen sleep/wake cycles and soft reboot: `HAL deaths since last reboot: 0` and `wasSuccessful=true` with no lockscreen error.

2. **FOD touch, HBM timing, and `X6871FodHbm` overlay (`src/seh_fp_shim.cpp`, `src/x6871_fod_overlay.cpp`, `src/build_fod_overlay.py`, `src/apply_snap_oneui_fixes.py`)**:
   - Goodix `libgf_hal.so` (`CustomizedFingerprintCore`) requires `/proc/gesture_function = "fp1"`, `/proc/fingerprint_status = "1"`, and `IExSessionV2::sendcommand(10, 1)` on active FOD sessions, plus `ISession::onPointerDown`/`onUiReady`/`onPointerUp` from `/dev/input/event5` (`mtk-tpd`, 16x coordinate scale).
   - Updated `seh_fp_shim.cpp` (`30344` bytes) to hook `ISession` + `IExSessionV2`, toggle the proc/Transsion extension nodes, forward FOD touch events to `ISession`, and signal `@x6871_fod_hbm` (`'1'` on FOD touch down, `'0'` on lift/destroy). Verified live: `GF_HAL` now receives `TOUCH_EVENT_WAIT_FINGER_DOWN` / `UP` and `[postSem]sem value = 1`.
   - `hwcomposer.mtk_common.so` (`0x51F7F`) previously matched `VRI[FP Maskview`, which stays visible the entire time `FingerprintEnrollActivity` is open and fires `FULL_HBM_SET` before `GF_HAL` starts `gfHbmEventDetectingThread`, leaving HBM stuck on.
   - Created `x6871_fod_overlay.cpp` + `build_fod_overlay.py` -> `libx6871_fod_overlay.so` (`17744` bytes, preloaded via `/system/bin/sh` in `u:r:shell:s0`) to create `FX_SURFACE_NORMAL` `SurfaceControl` `X6871FodHbm` (`232x232` at `424, 2075`) and post a white `RGBA_8888` frame via `SurfaceControl::getSurface()` + `Surface::lock()` + `Surface::unlockAndPost()`, hidden by default and toggled via `@x6871_fod_hbm`. Android 17 `BLASTBufferQueue` names the Gralloc buffer `[BBQ] X6871FodHbm#...`.
   - Updated `apply_snap_oneui_fixes.py` to install `libx6871_fod_overlay.so` + `/system/etc/init/x6871_fod_overlay.rc`, switch `hwcomposer.mtk_common.so` (`0x51F7F`) to `[BBQ] X6871FodHbm`, and add Enforcing SELinux rules in `odm_sepolicy.cil` for `hal_fingerprint_default` (`input_device`, `proc`, `shell_202504:unix_stream_socket`).

3. **Full Samsung `SM-S948B` (`m3qxxx`) property parity (`src/x6871_samsung_props.sh`)**:
   - `tr_manifest` (`first_stage_mount` from `vendor_boot`) and `system_dlkm` injected `X6871-IN`, `transsion/tssi`, `BP2A.250605.031.A3`, `Oct 21`, and `ro.tr_build.bom=X6871_H962_CF`.
   - Added `src/x6871_samsung_props.sh` (installed to `/data/adb/post-fs-data.d/x6871_samsung_props.sh` on DSU) using KSU `resetprop` to override all remaining props to `m3qxxx` / `SM-S948B` / `CP2A.260605.016` / `S948BXXS7BZL3` / `Thu Dec  3 11:20:13 KST 2026` and delete `ro.tr_build.bom`. Verified live on DSU after soft reboot (`stop; sleep 1; start`).

   - Updated `seh_fp_shim.cpp` (`libseh_fp_shim.so`, `35248` bytes) with dynamic `/dev/input/event*` `mtk-tpd`/`goodix_ts` scanning (`EVIOCGNAME` + `EVIOCGABS`, since `event4`/`event5` can swap across boots) and `sehRequest` `cmd=30`/`cmd=32` optical brightness config (`"313,0,525,00ff00,00ff00"`) so `SemUdfpsOpticalHelper` populates `nits` and `BiometricSetting.apk` (`FpServiceProviderImpl.getFingerprintSensorInfo`) completes `updateSensorInfo()` instead of throwing a `NullPointerException` and drawing the FOD circle at `y=2436`.
   - Verified live on DSU (`mtk-tpd` on `/dev/input/event4` + `SurfaceControl::getSurface` `[BBQ] X6871FodHbm`): `SEH_FP_SHIM` fired `onPointerDown`/`onUiReady`, `X6871_FOD_OVERLAY` showed `X6871FodHbm`, `GF_HAL` caught `FULL_HBM_SET` (`hbm event handler thread ret = 1`), and the kernel switched `panel_hbm_set_cmdq en=1`.
   - Updated `x6871_fod_overlay.rc` in `apply_snap_oneui_fixes.py` to launch `/system/bin/sh -c "LD_PRELOAD=/system/lib64/libx6871_fod_overlay.so exec ..."` (avoiding `AT_SECURE` stripping `LD_PRELOAD` on `init -> shell` transition) and restart `vendor.ril-daemon-mtk` when `init.svc.zygote=restarting` so SIM 1 survives soft reboots.

4. **FOD SELinux proc nodes & `services.jar` `nits` fix (`src/apply_snap_oneui_fixes.py`)**:
   - Kernel `/proc/fingerprint_status` and `/proc/gesture_function` are labeled `proc_fingerprint_status` and `proc_gesture_function`, so Enforcing SELinux blocked `hal_fingerprint_default` from enabling `goodix_ts` `EV_KEY 195` (`KEY_GOODIX_FOD`) that `libgf_hal.so` (`gfFingerTouchEventDetectingThread`) waits on. Added explicit allow rules for both types in `odm_sepolicy.cil`.
   - `SemUdfpsHelper.getInDisplaySensorArea` in `services.jar` passed `nits=null`, causing `FpServiceProviderImpl.getFingerprintSensorInfo` in `BiometricSetting.apk` to throw a `NullPointerException` on `nits.toLowerCase()` before `updateSensorInfo()`, which pinned the FOD circle at `y=2436`. Patched `services.jar` (`classes.dex` @ `0x53FF20`: `iget-object v1, mBrightnessColor` -> `const-string v1, ""`) and removed stale `system/framework/oat/arm64/services.*` so `updateSensorInfo()` places the FOD circle at the physical sensor `(540, 2190)`.
   - Disabled `bootchecker` and `bootchecker-bootc` in `system/system/etc/init/bootchecker.rc` (`disabled` + commented `restart bootchecker` / `start bootchecker-bootc`) and set `persist.sys.disable_rescue=true` in `system/build.prop` so neither Samsung `rescueparty_by_bootchecker` nor Android `RescueParty` reboots DSU back to stock during soft reboots or live tests.
   - Repacked fixed `system.img` and `odm.img` on stock (`src/stage_and_pack.py --debug-adb --only system,odm`).


## Round 34 (FOD post-auth/enroll HBM cleanup, HAL SensorProps UDFPS type/location, and nits color)

1. **FOD HBM staying active during normal touches after auth/enroll (`src/seh_fp_shim.cpp`, `src/libseh_fp_shim.so`)**:
   - `FingerprintService` does not call `cancel()` or `close()` when authentication or enrollment finishes (`onAuthenticationSucceeded` / `onEnrollmentProgress(remaining=0)`), so `g_fod_active` stayed `1` in `seh_fp_shim.cpp` and normal screen taps at `(540, 2190)` still triggered `X6871FodHbm`.
   - Hooked `BpSessionCallback::{onError, onEnrollmentProgress, onAuthenticationSucceeded, onSessionClosed}` in `seh_fp_shim.cpp` using `ScopedAStatusABI` (matching AAPCS64 indirect `x8` return with C++20 guaranteed copy elision) to call `deactivate_fod()` immediately when `remaining == 0`, auth succeeds, error occurs, or the session closes.
   - Verified live on DSU: `BpSessionCallback::onAuthenticationSucceeded` and `BpSessionCallback::onError` clear FOD active state with zero HAL crashes, and normal taps at `(540, 2190)` after unlock do not turn on `X6871FodHbm`.

2. **FOD circle centered at `(540, 2190)` and `nits` color fix (`src/seh_fp_shim.cpp`, `src/apply_snap_oneui_fixes.py`)**:
   - `service call fingerprint 3` showed the stock Goodix HAL returned `sensorType = 0/1` (`UNKNOWN`/`REAR`) and `sensorLocations = (0, 0, 0)`, so `BiometricSetting.apk` (`FpServiceProviderImpl.getFingerprintSensorInfo`) set `mIsAnyUdfps = false` and `mIsOptical = false`, causing `UdfpsSensorWindow` (`SIL: 0, -112, -112`) and `FingerprintEnrollGuideFrame` to place the FOD circle at `y = 2436` (cut off at the bottom edge).
   - Hooked `SensorProps::writeToParcel` and `SensorLocation::writeToParcel` in `seh_fp_shim.cpp` (`libseh_fp_shim.so`, `46256` bytes) to override `sensorType = 3` (`UNDER_DISPLAY_OPTICAL`) and `sensorLocation = (540, 2190, 115)`.
   - Once `mIsOptical` became `true`, `LightSourceView.setLightSourceInfo` called `Color.parseColor("#ff" + nits)` and threw `IllegalArgumentException: Unknown color` on the empty `""` `nits` string. Updated `apply_snap_oneui_fixes.py` (`services.jar` `classes.dex` @ `0x53FF20`) to load `"FFFFFF"` (`0xaddb`) instead of `""`.
   - Verified live on DSU after bind-mounting `libseh_fp_shim.so` and `services.jar` and soft-rebooting: `dumpsys fingerprint` reports `lightColor=525.0, nits=FFFFFF, brightness=319.0`, `BSS_UdfpsSensorWindow` logs `SIL: 0, 428, 2079`, and `FingerprintEnrollActivity` renders the FOD circle centered over `(540, 2190)`.

3. **Soft-reboot RIL and `x6871_fod_overlay` SurfaceFlinger recovery (`src/x6871_fod_overlay.cpp`, `src/libx6871_fod_overlay.so`, `src/apply_snap_oneui_fixes.py`)**:
   - `stop; sleep 1; start` transitions `init.svc.zygote` through `stopping` -> `stopped` -> `running` rather than `restarting`, so `on property:init.svc.zygote=restarting` never restarted `vendor.ril-daemon-mtk` (`mtkfusionrild`) and SIM 1 stayed offline after a soft reboot.
   - `surfaceflinger` also restarted during the soft reboot (`pid 8137`), leaving `x6871_fod_overlay` (`pid 1800`) holding a dead `SurfaceComposerClient` / `SurfaceControl` binder so `X6871FodHbm` did not exist in `SurfaceFlinger` and `FULL_HBM_SET` never fired.
   - Updated `x6871_fod_overlay.cpp` (`libx6871_fod_overlay.so`, `18312` bytes) to check `tx_apply()` return status and `_exit(1)` on failure so `init` respawns it against the live `SurfaceFlinger`.
   - Updated `x6871_fod_overlay.rc` in `apply_snap_oneui_fixes.py` to restart both `vendor.ril-daemon-mtk` and `x6871_fod_overlay` on `init.svc.zygote=stopping` / `restarting`, and restart `x6871_fod_overlay` on `init.svc.surfaceflinger=restarting`.
   - Verified live on DSU: restarted `vendor.ril-daemon-mtk` (`pid 17118` -> `gsm.operator.alpha=Jio True5G,`, `gsm.network.type=NR_SA,Unknown`, `gsm.sim.state=LOADED,ABSENT`) and restarted `x6871_fod_overlay` (`pid 28332` -> `X6871FodHbm#721` and `[BBQ] X6871FodHbm#721#722` active in `SurfaceFlinger --list`).

4. **FOD enrollment mask brightness (`src/apply_snap_oneui_fixes.py`)**:
   - Patched `SemUdfpsHelper.getInDisplaySensorArea` in `services.jar` (`classes.dex` @ `0x53FEFE`: `iget v2, mMaxBrightness` -> `const/4 v2, 0`) so `"brightness"` is `0.0` instead of `319.0`. Verified live on DSU: `dumpsys fingerprint` reports `brightness=0.0, nits=FFFFFF, lightColor=525.0`.
   - Also patched `0x53FF08` (`iget v0, mNits` -> `const/4 v0, 0`, `lightColor=0.0`) so `UdfpsMaskWindow.updateBackgroundColor` uses `0, 0.0, 0.0` instead of `ed000000, 0.0, 0.93`, eliminating the 93% black dim over `FingerprintEnrollActivity` and its scan animation. Verified live on DSU: `BSS_UdfpsMaskWindow: updateBackgroundColor: 0, 0.0, 0.0`, `SIL: 0, 428, 2079`, `X6871FodHbm#99` active, and `gsm.operator.alpha=Jio True5G,`.

5. **Smooth 0% -> 100% enroll progress & circular FOD HBM overlay (`src/seh_fp_shim.cpp`, `src/x6871_fod_overlay.cpp`)**:
   - Goodix HAL sends `onEnrollmentProgress(remaining)` as a sample count (`19, 18, ..., 0`), while `FingerprintEnrollActivity` computes `100 - remaining` (causing `0% -> 81% -> 82% ... -> 100%`). Scaled `remaining` in `BpSessionCallback::onEnrollmentProgress` to `(remaining * 100) / g_enroll_total` (clamped `1..99` while `remaining > 0`, resetting `g_enroll_total = 0` on `0`, `onError`, and `onSessionClosed`).
   - Updated `x6871_fod_overlay.cpp` (`libx6871_fod_overlay.so`, `18624` bytes) to draw a `220px`-diameter white circle (`0xFFFFFFFF`) inside the `232x232` buffer with transparent corners (`0x00000000`) instead of a solid white square.
   - Deployed both live on DSU (`pid 5853` and `pid 5859`, `X6871FodHbm#895 z=2147483647`).
   - Also hooked `BpSessionCallback::onAcquired` in `seh_fp_shim.cpp` (`libseh_fp_shim.so`, `48232` bytes) to suppress Goodix's `acquiredInfo=6, vendor=6` status so `FingerprintEnrollActivity` does not show spurious error messages during enrollment. Verified live on DSU (`pid 20859`, FOD auth succeeded in `188ms`).
   - Expanded `BpSessionCallback::onAcquired` filter in `seh_fp_shim.cpp` (`libseh_fp_shim.so`, `48504` bytes) to suppress all Goodix-internal `acquiredInfo=6` vendor codes (`!= 1, 2, 3, 18, 20` and `< 1000`, such as `vendor=5, 6, 8`) so `FingerprintEnrollActivity` does not show spurious error prompts during enrollment. Verified live on DSU (`pid 8404`).
   - Fixed AIDL `AcquiredInfo::VENDOR` value in `BpSessionCallback::onAcquired` (`7` in AIDL `AcquiredInfo.aidl`, which `FingerprintService` translates to legacy `6`, rather than `6` = `TOO_FAST`) and added `AStatus_newOk()` / `AStatus_delete()` plus `BpSessionCallback` vtable slot[10] verification (`seh_fp_shim.cpp`, `libseh_fp_shim.so`, `51824` bytes).
   - Added Samsung FOD capture/animation event synthesis in `BpSessionCallback::onAcquired`: Goodix `vendor=20` emits `(7, 10002)` (`CAPTURE_STARTED` -> `FingerprintEnrollGuideFrame.startScan`) and during auth `(7, 1004)` (`UdfpsKeyguardClient.onCaptureStart` -> `VisualEffectContainer.start()`); `vendor=18` emits `(7, 10003)` (`CAPTURE_COMPLETED`); `vendor=3` during auth emits `(7, 1005)` (`onFingerUp`). Verified live on DSU (`pid 27517`): `FingerprintService: handleAcquired: acquiredInfo=6, vendor=10002 / 1004 / 10003`, `BSS_UdfpsKeyguardSensorWindow: startVisualEffect`, `BSS_VisualEffectContainer: start()` -> `stopVI()`, and `handleAuthenticated: true`.
   - Filtered Goodix `vendor=1` and `vendor=2` during enrollment (`g_is_enroll == 1`) in `BpSessionCallback::onAcquired` (`seh_fp_shim.cpp`, `libseh_fp_shim.so`, `51856` bytes), because `FingerprintEnrollActivity$6.run()` maps `1001`/`1002` to `showErrorMessage()` / `tuneTouchGuideFrame`.

6. **Screen Recorder & `scrcpy` internal audio (`REMOTE_SUBMIX`) (`src/audio_policy_configuration_a2dp_offload_disabled.xml`, `src/apply_snap_oneui_fixes.py`)**:
   - `audioserver` was falling back to `AudioPolicyConfig::setDefault` (Speaker + Mic only, dropping `r_submix`, `bluetooth`, `usb`) because `AidlConversionCppNdk` rejected `AUDIO_DEVICE_OUT_FM` and `AUDIO_DEVICE_IN_FM_TUNER` (`BAD_VALUE`) in `/vendor/etc/audio_policy_configuration_a2dp_offload_disabled.xml`, causing `SmartCapture` (`SYSTEM_AUDIO_IS_NOT_SUPPORTED`) and `scrcpy` (`Cannot create AudioRecord` on `REMOTE_SUBMIX`, status `-22`) to fail.
   - Removed `FM Tuner Out` and `FM Tuner In` from `audio_policy_configuration_a2dp_offload_disabled.xml`, staged it in `odm/etc/` (`vendor_configs_file`), and bind-mounted it in `x6871_fod_overlay.rc` (`on post-fs-data`). Verified live on DSU after restarting `vendor.audio-hal-aidl` + `audioserver`: `dumpsys media.audio_policy` reports `Config source: AIDL HAL` with `r_submix` (`AUDIO_DEVICE_IN_REMOTE_SUBMIX` / `AUDIO_DEVICE_OUT_REMOTE_SUBMIX`) loaded.

7. **Developer Options crash in Settings (`src/apply_snap_oneui_fixes.py`)**:
   - `DevelopmentSettingsDashboardFragment.onStart` -> `AbstractLogpersistPreferenceController.setLogpersistOff` crashed with `RuntimeException: failed to set system property "persist.logd.logpersistd.buffer" to ""` (`PROP_ERROR_PERMISSION_DENIED (0x18)`) because `ro.debuggable=1` triggered logpersistd teardown while `system_app` lacked SELinux access to `logpersistd_logging_prop`.
   - Added `(allow system_app logpersistd_logging_prop (property_service (set)))` and `(allow system_app logpersistd_logging_prop (file (read getattr map open)))` to `odm/etc/selinux/odm_sepolicy.cil` in `apply_snap_oneui_fixes.py`. Verified live on DSU via `ksud sepolicy patch`: `am start -a com.android.settings.APPLICATION_DEVELOPMENT_SETTINGS` opened `com.android.settings/.Settings$DevelopmentSettingsActivity` cleanly without crashing.
   - Fixed Developer Options 550ms UI hang/ANR (`Choreographer: Skipped 2143 frames!` loop): `DevelopmentSettingsDashboardFragment$2` (`SystemProperties.addChangeCallback`) called `updatePreferenceStates()` -> `LogdSizePreferenceController` -> `AbstractLogpersistPreferenceController.setLogpersistOff()` -> `SystemPropPoker.poke()` in an infinite loop. Patched `SecSettings.apk` (`classes2.dex` @ `0x3B0A12`) in-place to NOP `writeLogpersistOption(null, true)` in `onLogdSizeSettingUpdate` (while still disabling `mLogpersist`). Verified live on DSU (`pid 9183`): `Settings$DevelopmentSettingsActivity` rendered cleanly and stopped looping.

8. **Personal Data Intelligence (`com.samsung.android.smartsuggestions:moneta`) StrongBox -> TEE fallback (`src/apply_snap_oneui_fixes.py`)**:
   - `MonetaInitializationProvider` -> `com.samsung.android.pde.security.securestorage` crashed on boot because `vold` (`FsCrypt::create_pass_secret`) called `IKeystoreService::getSecurityLevel(SecurityLevel::STRONGBOX)` (`2`), which `keystore2` rejected with `Error::Km(r#HARDWARE_TYPE_UNAVAILABLE)` (`-68`) on `vendor.keymint-trustonic` (TEE-only).
   - Disassembled `/system/bin/vold` (`1,490,944` bytes, SHA256 `ceed6349...`) and patched `getSecurityLevel` at `0x667e4` (`f403012a` `mov w20, w1` -> `34008052` `mov w20, #1`) so `vold` requests `SecurityLevel::TRUSTED_ENVIRONMENT` (`1`).

9. **`FilterProvider` (`com.samsung.android.provider.filterprovider`) crash (`src/apply_snap_oneui_fixes.py`)**:
   - `FilterProvider.onCreate()` -> `FilterFileManager.countMyFilter()` -> `FilterFileRepositoryImpl.countFilter()` threw `NullPointerException: Attempt to get length of null array` because `FilterProvider` (`uid=1000`, `system_app`) lacked SELinux directory access to `/data/DownFilters/MyFilter` (`system_data_file`), causing `dir.listFiles()` to return `null`.
   - Added `/data/DownFilters` + `/data/DownFilters/MyFilter` (`0775 system system`) creation + `restorecon_recursive /data/DownFilters` in `init.rc` (`on post-fs-data`), and labeled `/data/DownFilters(/.*)?` as `u:object_r:system_app_data_file:s0` in `plat_file_contexts`.

10. **One UI Dolby Atmos AIDL effect (`src/apply_snap_oneui_fixes.py`)**:
    - Stock `vendor/etc/audio_effects_config.xml` and `odm/etc/vconfig/audio/audio_effects_config.xml` only contained commented `<!-- DOLBY ADD ... -->` placeholders, and `audio_effects_sec.xml` lacked any `dap` entry.
    - Installed SM-S948B `vendor/lib64/soundfx/libswdapaidl.so` (`3,017,040` bytes, OneUI DAP UUID `6ab06da4-c516-4611-8166-452799218539`) and its dependency `vendor/lib64/libprofileparamstorage.so` into stock `vendor/lib64/`, and registered `<library name="dap" path="libswdapaidl.so"/>` + `<effect name="dap" library="dap" uuid="6ab06da4-c516-4611-8166-452799218539"/>` in `vendor/etc/audio_effects_config.xml`, `odm/etc/vconfig/audio/audio_effects_config.xml`, and `vendor/etc/audio_effects_sec.xml`.

11. **Global CSC (`optics` + `prism/etc`) & Global Calling/IMS (`src/apply_snap_oneui_fixes.py`)**:
    - `/optics` and `/prism` were empty mountpoints on X6871, causing `/system/bin/scs` (`omc_update`) to abort (`There is no prism/optics path`) and breaking Gaming Hub (`NetworkUnknownException`), Themes, Bixby, Galaxy AI region checks, and carrier/CSC configs.
    - Merged unpacked `HOME_CSC_OXM` (`S948BOXM7BZL3`) `optics/` (`1.9M`, 55+ global regions) and `prism/etc/` (`13M`, `SW_Configuration.xml`, `omc_data.json`, `carriers/single/*`, `init/init.rc` with missing `/dev/block/by-name/omr` mount commented out) into `system/optics` and `system/prism`, registered all paths in `plat_file_contexts`, `system_file_contexts`, and `system_fs_config`, initialized `/efs/imei/mps_code.dat` (`EUX` default, auto-switched by `scs`/`OMCAgent5` per SIM) in `init.rc`, and added global IMS overrides (`persist.dbg.volte_avail_ovr=1`, `persist.dbg.vt_avail_ovr=1`, `persist.dbg.wfc_avail_ovr=1`) in `system/system/build.prop`.
    - Fixed post-boot SIM drop (`com.android.phone` crashed with `RuntimeException: failed to set system property "persist.sys.csc_status" to "ready"` and `ril.halservice.registered.slot1/2` stayed unset): labeled `persist.sys.csc_status` as `u:object_r:radio_prop:s0` in `plat_property_contexts`, set `ril.halservice.registered.slot1/2=true` in `init.rc` (`on property:sys.boot_completed=1`), and added `restorecon -RF /data/DownFilters` in `init.rc` so pre-existing `/data/DownFilters/MyFilter` relabels cleanly. Verified live on DSU after soft reboot: `gsm.sim.state=LOADED,ABSENT`, `gsm.operator.alpha=Jio True5G,`, `gsm.network.type=NR_SA,Unknown`, `persist.sys.csc_status=ready`, `ro.csc.sales_code=EUX`, `ril.matchedcsc=INS`, `ro.multisim.simslotcount=2`, `com.sec.imsservice` running (`pid 1009`), `moneta` running (`pid 4396`), `FilterProvider` returning all filters, and `Dolby_FX` / `Dolby_FX_GAME` / `Dolby_Spatializer_FX` active in `audio_flinger`.

12. **Bluetooth (`com.android.bluetooth`) 32s hang/crash (`src/apply_snap_oneui_fixes.py`)**:
    - `libbluetooth_jni.so` (`get_secure_storage_key`) called `VaultKeeperManager::getInstance()`, which hung ~30s waiting for `vendor.samsung.hardware.security.vaultkeeper.ISehVaultKeeper/default` and crashed `com.android.bluetooth` every 32s (`Disable CRASH BluetoothSystemServer`). Also fixed `avc: denied` on `product_ship_prop` for `bluetooth` and `system_server` in `odm_sepolicy.cil`.
    - Patched all 11 `AServiceManager_getService` (`bl 0x6d40`) call sites in `system/system/lib64/libvkmanager.so` (`0x4984, 0x4d98, 0x5254, 0x5504, 0x5a70, 0x5e3c, 0x6048, 0x634c, 0x6578, 0x6784, 0x69a4` -> `mov x0, xzr`) instead of `getInstance()` so `VaultKeeperManager::write` (`system_server`) never dereferences a null instance while BT exits immediately. Verified live on DSU: `dumpsys bluetooth_manager` stayed `State: ON` without crashing, zero `system_server` crashes, and Developer Options (`Settings$DevelopmentSettingsActivity`) opened cleanly.

13. **NFC (`SecNfc.apk`) kernel driver check (`src/apply_snap_oneui_fixes.py`)**:
    - `SecNfc.apk` failed boot because `SamsungExtension.isJdmProductOrKernelDriverExist()Z` returned `false` (`Kernel Driver is not exist, so boot is not allowed`).
    - Patched `system/system/priv-app/SecNfc/SecNfc.apk` (`classes.dex` @ `0x1475ae`: `1203` -> `1213`, returning `true`) in-place while preserving APK Signature Block CRC. Verified live on DSU: `svc nfc enable` -> `mState=on`, `NFA_RF_DISCOVERY_STARTED_EVT: status = 0`.

14. **Screen Recording / `scrcpy` `r_submix` boot persistence (`src/apply_snap_oneui_fixes.py`)**:
    - On boot, `/system/etc/init/x6871_fod_overlay.rc` bind-mount of `odm/etc/audio_policy_configuration_a2dp_offload_disabled.xml` did not apply over `vendor/etc/audio_policy_configuration_a2dp_offload_disabled.xml`, leaving `FM_TUNER` active and breaking `AudioRecord` / `r_submix` (`AudioPolicyConfig::setDefault`).
    - Patched `vendor/etc/audio_policy_configuration_a2dp_offload_disabled.xml` directly when packing `vendor.img` (in addition to the `odm/etc` copy). Verified live on DSU: `AudioPolicy` loads `AIDL HAL` config with `r_submix`.

15. **Samsung Themes (`com.samsung.android.themecenter`) database SELinux label (`src/apply_snap_oneui_fixes.py`)**:
    - `themecenter` crashed opening `/data/overlays/preferences/ThemeDatabase.db` because it was labeled `u:object_r:system_data_file:s0`.
    - Labeled `/data/overlays(/.*)?` as `u:object_r:system_app_data_file:s0` in `plat_file_contexts` and added `restorecon_recursive /data/overlays` to `x6871_fod_overlay.rc` (`on post-fs-data`). Verified live on DSU: `com.samsung.android.themecenter` stays alive after relabeling.

16. **Dolby Atmos loudness/bass & Torch brightness (`src/apply_snap_oneui_fixes.py`)**:
    - Disabled `volume-leveler-enable` (`true` -> `false`), enabled `bass-enhancer-enable` (`false` -> `true`), raised `bass-enhancer-boost` (`192` -> `384`), raised `system-gain` (`-8`/`-16`/`-20` -> `0`), and raised `calibration-boost` (`0` -> `48`) in `vendor/etc/dolby/dax-default.xml` and `odm/etc/vconfig/audio/dolby/dax-default.xml`.
    - Disabled `<SEC_FLOATING_FEATURE_CAMERA_SUPPORT_TORCH_BRIGHTNESS_LEVEL>FALSE</SEC_FLOATING_FEATURE_CAMERA_SUPPORT_TORCH_BRIGHTNESS_LEVEL>` in `system/system/etc/floating_feature.xml`.

17. **Global `5G Only` (`ADD_5GONLY`) across all `optics` CSCs & MTK RIL `profileId` normalization (`src/apply_snap_oneui_fixes.py`, `src/build_ril_sim_kick.py`)**:
    - Injected `CarrierFeature_VoiceCall_ConfigNetworkList: ADD_5GONLY` into every regional `/optics/configs/carriers/single/*/conf/system/customer_carrier_feature.json` using Samsung's TextDecoder cipher so `5G Only` (`NR Only`) is available regardless of active CSC (`EUX`, `INS`, etc.).
    - Updated `libmtkrillog.so` (`build_ril_sim_kick.py`) to hook `RmmDcUtility::getProfileType` and `RmmDcUtility::getApnTypeId` in `libmtkmipc-ril.so` so Samsung `profileId` values (`>= 0x1000`, e.g. `4098`/`6146`) normalize to standard AOSP `profileId & 0xFF` (`2` = `IMS`). Note: IMS PDN `MIPC_DATA_ACT_CALL_REQ` still returns `0x1416F1` (`5873`) from the modem firmware (`ro.vendor.md_auto_setup_ims=1`), so VoLTE/VoNR registration (`ims_0_100`) remains blocked until bridged via `IMtkRadioExIms` / `MtkImsService` or `ISehChannel/imsd`.

18. **Dynamic Region CSC (`/efs` bind-mount + `ril.matchedcsc` sync) & `IpcSendHelper` ANR loop fix (`src/apply_snap_oneui_fixes.py`)**:
    - `/efs` was a read-only erofs directory (`mkdir: '/efs/imei': Read-only file system`), blocking `scs` and `OMCAgent5` from writing `/efs/imei/mps_code.dat`. Added `/data/efs` -> `/efs` bind-mount (`on post-fs-data`), `ro.omc.changetype=NONE`, `ro.simbased.changetype=OMC`, and a dynamic `ril.matchedcsc` watcher in `x6871_display_bridge.sh` that updates `/data/efs/imei/mps_code.dat` and `persist.sys.omc_sales_code` whenever a matching CSC exists under `/optics/configs/carriers/single/$CSC/conf/system`.
    - `com.samsung.android.networkdiagnostic` and `com.samsung.android.ipsgeofence` ANR-looped every ~15s (`IpcSendHelper.init()` -> `JNI_OnLoad` -> `sleep()` waiting for Samsung IPC). Added one-time `pm disable` for both in `x6871_display_bridge.sh`.

19. **Boot/DevOptions lag daemons, Wireless Charging removal, Dual Speaker `audio_device.xml`, `prism` OMC props, and FOD enroll lift (`src/apply_snap_oneui_fixes.py`, `src/seh_fp_shim.cpp`)**:
    - Disabled `loc_sys_service` (`system_ext/etc/init/loc_sys_service.rc` `start loc_sys_service` commented out), `perfmond` (`perfmond.rc` `disabled` + `init.zygote32/64.rc` `onrestart restart perfmond` commented out), and `perfsdkserver` (`perfsdkserver.rc` commented out) to stop Qualcomm GNSS `waitForService` stalls and binder `-1` flooding.
    - Disabled `SEC_FLOATING_FEATURE_BATTERY_SUPPORT_WIRELESS_HV`, `WIRELESS_NIGHT_MODE`, and `WIRELESS_TX` in `floating_feature.xml`, enabled `charging_info_always=1`, and added a 2s post-plug `uevent` kick for `charger`/`battery` in `x6871_display_bridge.sh` so PD-PPS 45W negotiation surfaces faster.
    - Synced `odm/etc/vconfig/audio/audio_device.xml` (containing `dual_speaker_output`) over `vendor/etc/audio_device.xml`.
    - Patched `prism/etc/init/init.rc` (`ro.omc.changetype NONE`, `ro.simbased.changetype OMC`) so `omc_update`/`scs` honors `/efs/imei/mps_code.dat` (`INS`, etc.) on boot.
    - Updated `seh_fp_shim.cpp` (`vendorCode == 3` finger-up emits `10003` + `1005` during enroll) and rebuilt `libseh_fp_shim.so`.
