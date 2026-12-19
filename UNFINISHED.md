# Unfinished Project Handoff: OneUI 9.0 Port on Infinix GT 20 Pro (X6871)

Status: Paused before baking live DSU fixes into the Stock-repacked images. Switching focus to a new `SNAP-To-MTK` branch.

## Target & Base
- Device: Infinix GT 20 Pro (`X6871`, MT6895, GKI `6.12.38`)
- Stock base (untouched): `/data/DNA/DNA_X6871-Stock-IMGS/{vendor,odm}`
- Port base (untouched): `/data/DNA/DNA_X6871-ONEUI-Port-IMGS/{system,system_ext,product}` (`SM-M076B`, OneUI 9.0 / Android 17, `CP2A.260605.016.M076BXXS5CZK4`)
- Repack scripts: `New-Fixes/src/apply_oneui_fixes.py` and `New-Fixes/src/stage_and_pack.py`

## What Is Already Baked and Booting
- Full DSU boot to home screen with SELinux Enforcing, Mali G610 (`libMEOW`), `netd` (`napproxyd`), `ISehHealth` HAL (`vendor.samsung.hardware.health-service` + `libcpx.so`), `libvibratorservice.so` null-guard patch, `imsd`, `perfmond`, `ISehHyPer/default`, and `vendor.hardware.trantp-service` (`tran_tp_binder` -> `vndbinder_device`).
- See `New-Fixes/README.md` for full details of Rounds 1 through 34.

## What Was Fixed Live on DSU (Needs Baking Into Images on Stock)
1. **Battery level `0` in status bar, incompatible charger popup, and 45W/HV detection (`New-Fixes/src/build_health_shim.py`, `New-Fixes/src/build_preload_launcher.py`)**:
   - Built freestanding `libseh_health_shim.so` (`29176` bytes, Zig `0.14.0` `aarch64`) loaded via `LD_PRELOAD` into `vendor.samsung.hardware.health-service` using `health_launcher`.
   - Translates X6871 sysfs nodes into Samsung `healthd` inputs:
     - `battery/online`: `1` (`SEC_BATTERY_CABLE_NONE`) when unplugged (fixes `online=0` triggering `PowerUI.ChargerCompatUI: showIncompatible`), `4` (`USB`), `3` (`TA`), `11` (`HV_TA`), `19` (`PDIC_APDO`). Uses exact `is_plain_usb()` match so `USB_DCP` / `USB_PD` do not fall back to `Slow charging`.
     - `battery/hv_charger_status`: `0` / `1`.
     - `battery/charge_type`: `N/A` / `Slow` / `Fast`.
     - `battery/charge_full` and `charge_full_design`: `5000000` uAh.
     - `battery/charge_counter`: scaled `x10` into uAh.
     - `current_max` / `voltage_max`: `4500000`/`10000000` (PD/PPS), `2000000`/`9000000` (HV), `2000000`/`5000000` (AC), `500000`/`5000000` (USB), `0`/`0` (offline).
   - Verified live on DSU (`dmesg` `l=83`, `fc=5000000`, `Max charging current: 500000`, `Max charging voltage: 5000000`, unplugged `82` with `mIsIncompatibleCharging=false`). Physical 45W brick stability after the `is_plain_usb()` fix was not yet re-tested before pausing.
2. **Battery capacity `6000 mAh` -> `5000 mAh` (`New-Fixes/src/build_power_overlay.py`)**:
   - Built static RRO `X6871OneUI9PowerOverlay.apk` (`targetPackage="android"`, `priority="999"`, `battery.capacity=4900`, `battery.typical.capacity=5000`).
   - Verified live in `dumpsys batterystats` (`Capacity: 5000, Rated: 4900, Typical: 5000`) and Settings -> Battery information.
3. **Live SELinux rules (`ksud sepolicy patch`)**:
   - `allow hal_health_default sysfs_tc_charger_file file { read open getattr }`
   - `allow system_suspend sysfs file { read open getattr }`
   - Must be added to `odm/etc/selinux/odm_sepolicy.cil` (alongside the Round 29 `tran_tp_binder` rule) and compiled into `odm/etc/selinux/precompiled_sepolicy`.

## What Is Still Incomplete / Blocked
1. **SIM (`ISehRadioSim`)**:
   - `mtkfusionrild` is running and detects the physical SIM (`vendor.gsm.ril.uicctype=USIM`, `gsm.sim.preiccid_0=8991860`), but `SemRIL.getIccCardStatus()` calls `ServiceManager.waitForDeclaredService("vendor.samsung.hardware.radio.sim.ISehRadioSim/slot1")` and receives `null` because `ISehRadioSim` is not declared in `/vendor/etc/vintf/manifest/` at boot.
   - `New-Fixes/src/seh_radio_sim_hal.cpp` and `New-Fixes/src/build_seh_radio_sim_hal.py` build `vendor.samsung.hardware.radio.sim-service` (`7432` bytes), which registered `ISehRadioSim/slot1` and `slot2` in live tests.
   - Note for Stock bake: restore `AIBinder_markVintfStability()` in `seh_radio_sim_hal.cpp` before installing to `/vendor/bin/hw/vendor.samsung.hardware.radio.sim-service`, add its `.rc` file, add `/vendor/etc/vintf/manifest/vendor.samsung.hardware.sehradio_sim.xml`, and add `vendor.samsung.hardware.radio.sim.ISehRadioSim/slot1` and `slot2` to `vendor_service_contexts`.
2. **Baking live fixes into `apply_oneui_fixes.py`**:
   - `New-Fixes/src/apply_oneui_fixes.py` does not yet include `libseh_health_shim.so` + `health_launcher`, `X6871OneUI9PowerOverlay.apk`, `vendor.samsung.hardware.radio.sim-service`, or the Round 29/34 SELinux rules.

## Next Step to Resume
1. Boot the device to Stock, integrate the items above into `New-Fixes/src/apply_oneui_fixes.py`, run `python New-Fixes\src\stage_and_pack.py --debug-adb`, flash the updated `product.img`, `vendor.img`, and `odm.img` to DSU, and verify SIM registration + 45W PD/PPS charging.
