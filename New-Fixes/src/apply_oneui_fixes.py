#!/usr/bin/env python3
"""
Applies verified OneUI 9 (Android 17, SM-M076B / a07x) -> Infinix X6871 (MT6895,
Stock 16.3.0.155SP22) minimal boot fixes to staged DNA directories.

Every edit is idempotent and validates the target file before writing.
"""
import argparse
import os
import re
import shutil
import sys
from pathlib import Path

SYSTEM_PROP_UPDATES = {
    "media.settings.xml": "/odm/etc/media_profiles_V1_0.xml",
    "dalvik.vm.heapsize": "512m",
    "persist.sys.force_sw_gles": "0",
}
SYSTEM_PROP_DEBUG_ADB = {
    "ro.adb.secure": "0",
    "ro.secure": "0",
    "ro.debuggable": "1",
    "persist.service.debuggable": "1",
    "persist.service.adb.enable": "1",
    "persist.sys.usb.config": "adb",
}


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="surrogateescape")


def write_text_atomic(path: Path, data: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp_ephs")
    tmp.write_bytes(data.replace("\r\n", "\n").encode("utf-8", errors="surrogateescape"))
    os.chmod(tmp, path.stat().st_mode & 0o7777 if path.exists() else 0o644)
    os.replace(tmp, path)


def copy_unlink(src: Path, dst: Path, mode: int = 0o644) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() or dst.is_symlink():
        dst.unlink()
    shutil.copyfile(src, dst)
    os.chmod(dst, mode)


def patch_build_prop(path: Path, updates: dict) -> int:
    if not path.is_file():
        raise FileNotFoundError(f"Missing prop file: {path}")
    lines = read_text(path).splitlines()
    out = []
    seen = set()
    changed = 0
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in line:
            key, val = line.split("=", 1)
            key = key.strip()
            if key in updates:
                if key in seen:
                    continue
                new_val = updates[key]
                if val.strip() != new_val:
                    changed += 1
                out.append(f"{key}={new_val}")
                seen.add(key)
                continue
        out.append(line)
    for key, new_val in updates.items():
        if key not in seen:
            out.append(f"{key}={new_val}")
            changed += 1
    write_text_atomic(path, "\n".join(out) + "\n")
    return changed


def patch_vintf_optional(path: Path) -> int:
    if not path.is_file():
        raise FileNotFoundError(f"Missing VINTF matrix: {path}")
    text = read_text(path)
    count = 0

    def repl(match: re.Match) -> str:
        nonlocal count
        tag = match.group(0)
        if "optional=" in tag:
            return tag
        count += 1
        return tag[:-1] + ' optional="true">'

    new_text = re.sub(r'<hal\s+format="[^"]+"[^>]*>', repl, text)
    if count:
        write_text_atomic(path, new_text)
    return count


def dedup_hwservice_contexts(path: Path) -> int:
    if not path.is_file():
        raise FileNotFoundError(f"Missing hwservice contexts: {path}")
    lines = read_text(path).splitlines()
    seen = set()
    out = []
    removed = 0
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            out.append(line)
            continue
        iface = stripped.split()[0]
        if iface in seen:
            removed += 1
            continue
        seen.add(iface)
        out.append(line)
    if removed:
        write_text_atomic(path, "\n".join(out) + "\n")
    return removed


def ensure_config_line(path: Path, line: str, key: str) -> bool:
    if not path.is_file():
        raise FileNotFoundError(f"Missing DNA config: {path}")
    text = read_text(path)
    for existing in text.splitlines():
        if existing.strip().startswith(key + " "):
            return False
    sep = "" if (not text or text.endswith("\n")) else "\n"
    write_text_atomic(path, text + sep + line + "\n")
    return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port-root", required=True, type=Path)
    ap.add_argument("--stock-root", required=True, type=Path)
    ap.add_argument("--port-vendor-root", type=Path, default=None)
    ap.add_argument("--cgroups-json", required=True, type=Path)
    ap.add_argument("--debug-adb", action="store_true")
    args = ap.parse_args()

    pr = args.port_root
    sr = args.stock_root

    sys_updates = dict(SYSTEM_PROP_UPDATES)
    if args.debug_adb:
        sys_updates.update(SYSTEM_PROP_DEBUG_ADB)

    c = patch_build_prop(pr / "system/system/build.prop", sys_updates)
    print(f"[system/build.prop] changed={c} debug_adb={args.debug_adb}")

    cgroups_dst = pr / "system/system/etc/cgroups.json"
    copy_unlink(args.cgroups_json, cgroups_dst, 0o644)
    print(f"[cgroups.json] installed -> {cgroups_dst}")

    vintf_count = patch_vintf_optional(pr / "system/system/etc/vintf/compatibility_matrix.device.xml")
    print(f"[vintf compat] marked optional={vintf_count}")

    dup_rm = dedup_hwservice_contexts(sr / "vendor/etc/selinux/vendor_hwservice_contexts")
    print(f"[vendor_hwservice_contexts] removed duplicates={dup_rm}")

    # OneUI system_ext/etc/selinux/mapping/202504.cil fails secilc at boot
    # (exit 254, InitFatalReboot) against stock X6871 vendor. Replace with an
    # empty file in the staged tree so precompiled and live compiles succeed.
    bad_map = pr / "system_ext/etc/selinux/mapping/202504.cil"
    if bad_map.is_file():
        write_text_atomic(bad_map, "")
        print(f"[selinux mapping] emptied conflicting {bad_map}")

    # OneUI's netd calls NapProxyListener::startListener() which requires the
    # napproxyd control socket from init (exits 1 without it and kills zygote).
    # Keep socket napproxyd enabled in netd.rc and label it dnsproxyd_socket in
    # plat_file_contexts so init can create it under SELinux Enforcing.
    netd_rc = pr / "system/system/etc/init/netd.rc"
    if netd_rc.is_file():
        lines = read_text(netd_rc).splitlines()
        out = []
        hits = 0
        for line in lines:
            if line.strip() == "# disabled for X6871: socket napproxyd stream 0660 root inet":
                out.append("    socket napproxyd stream 0660 root inet")
                hits += 1
            else:
                out.append(line)
        if hits:
            write_text_atomic(netd_rc, "\n".join(out) + "\n")
        print(f"[netd.rc] restored napproxyd={hits}")

    plat_fc = pr / "system/system/etc/selinux/plat_file_contexts"
    if plat_fc.is_file():
        text = read_text(plat_fc)
        entry = "/dev/socket/napproxyd\tu:object_r:dnsproxyd_socket:s0"
        if not any(l.strip().startswith("/dev/socket/napproxyd") for l in text.splitlines()):
            sep = "" if (not text or text.endswith("\n")) else "\n"
            write_text_atomic(plat_fc, text + sep + entry + "\n")
            print("[plat_file_contexts] added /dev/socket/napproxyd")
        else:
            print("[plat_file_contexts] /dev/socket/napproxyd already present")

    # OneUI 9 AidlHalWrapper::supports* methods dereference getSehHal() without
    # a null check, crashing system_server in startOtherServices() on stock MTK
    # vibrator HAL. Patch all 8 identical capability queries (0x1ac24..0x1b324)
    # to skip getSehHal() and jump straight to HalResult<bool>::ok(false).
    # Keeps stock /vendor/bin/hw/android.hardware.vibrator-service.mediatek intact.
    vib_so = pr / "system/system/lib64/libvibratorservice.so"
    if vib_so.is_file():
        vib_data = bytearray(vib_so.read_bytes())
        expected_tail = bytes.fromhex("890218327f0a00b97f220079084100917fa2003969920278680200f9")
        mov_w20_0 = bytes.fromhex("14008052")
        b_plus_44 = bytes.fromhex("11000014")
        bases = [0x1AC24, 0x1AD24, 0x1AE24, 0x1AF24, 0x1B024, 0x1B124, 0x1B224, 0x1B324]
        patched = 0
        already = 0
        for b in bases:
            if bytes(vib_data[b + 0x50 : b + 0x6C]) != expected_tail:
                raise ValueError(f"libvibratorservice.so ok_tail mismatch at 0x{b:x}")
            cur = bytes(vib_data[b : b + 8])
            if cur == mov_w20_0 + b_plus_44:
                already += 1
                continue
            if bytes(vib_data[b - 8 : b]) != bytes.fromhex("bf431f38ff0f00f9"):
                raise ValueError(f"libvibratorservice.so prologue mismatch at 0x{b:x}")
            vib_data[b : b + 4] = mov_w20_0
            vib_data[b + 4 : b + 8] = b_plus_44
            patched += 1
        if patched:
            tmp = vib_so.with_suffix(".so.tmp_ephs")
            tmp.write_bytes(vib_data)
            os.chmod(tmp, 0o644)
            os.replace(tmp, vib_so)
        print(f"[libvibratorservice.so] patched={patched} already={already}")

    # OneUI 9 BatteryService.onStart() casts IHealth/default->getExtension() to
    # vendor.samsung.hardware.health.ISehHealth with no null check. Copy OneUI's
    # own vendor.samsung.hardware.health-service (V5 + ISehHealth extension) and
    # its 4 vendor-namespace NDK libs into staged stock vendor instead of
    # patching services.jar.
    pvr = args.port_vendor_root
    if pvr and pvr.is_dir():
        health_files = [
            ("bin/hw/vendor.samsung.hardware.health-service", 0o755, r"/(vendor|system/vendor)/bin/hw/vendor\.samsung\.hardware\.health-service", "u:object_r:hal_health_default_exec:s0"),
            ("lib64/android.hardware.health-V5-ndk.so", 0o644, r"/(vendor|system/vendor)/lib64/android\.hardware\.health-V5-ndk\.so", "u:object_r:vendor_file:s0"),
            ("lib64/vendor.samsung.hardware.health-V1-ndk.so", 0o644, r"/(vendor|system/vendor)/lib64/vendor\.samsung\.hardware\.health-V1-ndk\.so", "u:object_r:vendor_file:s0"),
            ("lib64/vendor.samsung.hardware.thermal-V1-ndk.so", 0o644, r"/(vendor|system/vendor)/lib64/vendor\.samsung\.hardware\.thermal-V1-ndk\.so", "u:object_r:vendor_file:s0"),
            ("lib64/android.hardware.thermal-V3-ndk.so", 0o644, r"/(vendor|system/vendor)/lib64/android\.hardware\.thermal-V3-ndk\.so", "u:object_r:vendor_file:s0"),
        ]
        vfc = sr / "config/vendor_file_contexts"
        vfs = sr / "config/vendor_fs_config"
        for rel, mode, fc_pat, fc_ctx in health_files:
            src = pvr / rel
            dst = sr / "vendor" / rel
            if not src.is_file():
                raise FileNotFoundError(f"Missing OneUI health HAL file: {src}")
            copy_unlink(src, dst, mode)
            ensure_config_line(vfc, f"{fc_pat} {fc_ctx}", fc_pat)
            gid = 2000 if mode == 0o755 else 0
            ensure_config_line(vfs, f"vendor/{rel} 0 {gid} 0{mode:o}", f"vendor/{rel}")
        print("[health HAL] installed vendor.samsung.hardware.health-service + 4 NDK libs")

        # OneUI 9 (Android 17) health HAL requires std::__1::__hash_memory from
        # OneUI's newer libc++.so. bionic ignores LD_LIBRARY_PATH across init's
        # AT_SECURE domain transition into hal_health_default, so copy OneUI's
        # libc++.so as /vendor/lib64/libcpx.so (same 9-byte length) and patch
        # the single NUL-terminated DT_NEEDED/DT_SONAME string in the Samsung
        # health binary and its 4 NDK libs. Stock /vendor/lib64/libc++.so stays
        # untouched.
        old_soname = b"\x00libc++.so\x00"
        new_soname = b"\x00libcpx.so\x00"

        def patch_libcpx(path: Path) -> int:
            data = path.read_bytes()
            cnt = data.count(old_soname)
            if cnt:
                tmp = path.with_suffix(path.suffix + ".tmp_ephs")
                tmp.write_bytes(data.replace(old_soname, new_soname))
                os.chmod(tmp, path.stat().st_mode & 0o7777)
                os.replace(tmp, path)
            return cnt

        for rel, _, _, _ in health_files:
            cnt = patch_libcpx(sr / "vendor" / rel)
            print(f"[health HAL libcpx] {rel}: patched={cnt}")

        # Remove Round 5 private seh_health dir if reusing staged tree
        seh_dir = sr / "vendor/lib64/seh_health"
        if seh_dir.exists():
            shutil.rmtree(seh_dir)

        libcpx_dst = sr / "vendor/lib64/libcpx.so"
        copy_unlink(pvr / "lib64/libc++.so", libcpx_dst, 0o644)
        cnt = patch_libcpx(libcpx_dst)
        ensure_config_line(
            vfc,
            r"/(vendor|system/vendor)/lib64/libcpx\.so u:object_r:vendor_file:s0",
            r"/(vendor|system/vendor)/lib64/libcpx\.so",
        )
        ensure_config_line(vfs, "vendor/lib64/libcpx.so 0 0 0644", "vendor/lib64/libcpx.so")
        print(f"[health HAL libcpx] installed /vendor/lib64/libcpx.so (soname patched={cnt})")

        hrc = sr / "vendor/etc/init/android.hardware.health-service.example.rc"
        if hrc.is_file():
            old = read_text(hrc)
            lines = []
            for line in old.splitlines():
                if "LD_LIBRARY_PATH" in line and "seh_health" in line:
                    continue
                lines.append(
                    line.replace(
                        "/vendor/bin/hw/android.hardware.health-service.example",
                        "/vendor/bin/hw/vendor.samsung.hardware.health-service",
                    )
                )
            new = "\n".join(lines) + "\n"
            if new != old:
                write_text_atomic(hrc, new)
                print("[health HAL rc] switched vendor.health-default to Samsung health service (no LD_LIBRARY_PATH)")
            else:
                print("[health HAL rc] already switched cleanly")

        hxml = sr / "vendor/etc/vintf/manifest/android.hardware.health-service.example.xml"
        if hxml.is_file():
            old = read_text(hxml)
            new = old.replace("<version>4</version>", "<version>5</version>")
            if new != old:
                write_text_atomic(hxml, new)
                print("[health HAL vintf] bumped IHealth version 4 -> 5")
            else:
                print("[health HAL vintf] already version 5")

        # Round 27: install OneUI's own vendor.samsung.hardware.hyper-service
        # (ISehHyPer/default) using existing libcpx.so and hal_power_default.
        hyper_files = [
            ("bin/hw/vendor.samsung.hardware.hyper-service", 0o755, r"/(vendor|system/vendor)/bin/hw/vendor\.samsung\.hardware\.hyper-service", "u:object_r:hal_power_default_exec:s0"),
            ("lib64/libSamsungHyper.so", 0o644, r"/(vendor|system/vendor)/lib64/libSamsungHyper\.so", "u:object_r:vendor_file:s0"),
            ("lib64/vendor.samsung.hardware.hyper-V2-ndk.so", 0o644, r"/(vendor|system/vendor)/lib64/vendor\.samsung\.hardware\.hyper-V2-ndk\.so", "u:object_r:vendor_file:s0"),
        ]
        if all((pvr / rel).is_file() for rel, _, _, _ in hyper_files):
            for rel, mode, fc_pat, fc_ctx in hyper_files:
                copy_unlink(pvr / rel, sr / "vendor" / rel, mode)
                patch_libcpx(sr / "vendor" / rel)
                ensure_config_line(vfc, f"{fc_pat} {fc_ctx}", fc_pat)
                gid = 2000 if mode == 0o755 else 0
                ensure_config_line(vfs, f"vendor/{rel} 0 {gid} 0{mode:o}", f"vendor/{rel}")
            copy_unlink(pvr / "etc/init/hyper-default-sec.rc", sr / "vendor/etc/init/hyper-default-sec.rc", 0o644)
            ensure_config_line(vfc, r"/(vendor|system/vendor)/etc/init/hyper-default-sec\.rc u:object_r:vendor_configs_file:s0", r"/(vendor|system/vendor)/etc/init/hyper-default-sec\.rc")
            ensure_config_line(vfs, "vendor/etc/init/hyper-default-sec.rc 0 0 0644", "vendor/etc/init/hyper-default-sec.rc")
            copy_unlink(pvr / "etc/vintf/manifest/hyper-default-sec.xml", sr / "vendor/etc/vintf/manifest/hyper-default-sec.xml", 0o644)
            ensure_config_line(vfc, r"/(vendor|system/vendor)/etc/vintf/manifest/hyper-default-sec\.xml u:object_r:vendor_configs_file:s0", r"/(vendor|system/vendor)/etc/vintf/manifest/hyper-default-sec\.xml")
            ensure_config_line(vfs, "vendor/etc/vintf/manifest/hyper-default-sec.xml 0 0 0644", "vendor/etc/vintf/manifest/hyper-default-sec.xml")
            vsc = sr / "vendor/etc/selinux/vendor_service_contexts"
            if vsc.is_file():
                ensure_config_line(
                    vsc,
                    "vendor.samsung.hardware.hyper.ISehHyPer/default\tu:object_r:hal_power_service:s0",
                    "vendor.samsung.hardware.hyper.ISehHyPer/default",
                )
            print("[hyper HAL] installed vendor.samsung.hardware.hyper-service + 2 libs + rc + xml")

    # Round 23/25: label OneUI and MTK sockets so init can bind them
    # (stops 5x imsd exit 1, 30x perfmond loops, and 38x socket_device denials).
    plat_fc = pr / "system/system/etc/selinux/plat_file_contexts"
    if plat_fc.is_file():
        lines = read_text(plat_fc).splitlines()
        sock_entries = [
            ("/dev/socket/imsd", "/dev/socket/imsd\tu:object_r:dnsproxyd_socket:s0"),
            ("/dev/socket/perfmond", "/dev/socket/perfmond\tu:object_r:dnsproxyd_socket:s0"),
            ("/dev/socket/perfmon_send", "/dev/socket/perfmon_send\tu:object_r:dnsproxyd_socket:s0"),
            ("/dev/socket/vendor.bip_ap", "/dev/socket/vendor.bip_ap\tu:object_r:dnsproxyd_socket:s0"),
        ]
        added = 0
        for key, entry in sock_entries:
            if not any(l.strip().startswith(key) for l in lines):
                lines.append(entry)
                added += 1
        if added:
            write_text_atomic(plat_fc, "\n".join(lines) + "\n")
            print(f"[plat_file_contexts] added_sockets={added}")

    # Round 23: create /data/overlays/preferences and /data/log/summary in init
    # context (fails with Permission denied when run from odm/vendor_init).
    init_rc = pr / "system/system/etc/init/hw/init.rc"
    if init_rc.is_file():
        lines = read_text(init_rc).splitlines()
        out = []
        has_ov = any(l.strip().startswith("mkdir /data/overlays/preferences ") for l in lines)
        has_log = any(l.strip().startswith("mkdir /data/log/summary ") for l in lines)
        changed = False
        for line in lines:
            out.append(line)
            if not has_ov and line.strip().startswith("mkdir /data/overlays "):
                out.append("    mkdir /data/overlays/preferences 0775 system system")
                changed = True
            if not has_log and line.strip().startswith("mkdir /data/log "):
                out.append("    mkdir /data/log/summary 0775 system log")
                changed = True
        if changed:
            write_text_atomic(init_rc, "\n".join(out) + "\n")
            print("[init.rc] added /data/overlays/preferences and /data/log/summary")

    # Round 23: disable vendor.tran_nfc_hal_launcher (stops 5x nfc2 SIGABRT).
    tnfc = sr / "vendor/etc/init/vendor.transsion.nfc-service.rc"
    if tnfc.is_file():
        text = read_text(tnfc)
        if "    disabled" not in text.splitlines():
            out = [l.rstrip("\r") for l in text.splitlines()]
            out.append("    disabled")
            write_text_atomic(tnfc, "\n".join(out) + "\n")
            print("[vendor.transsion.nfc-service.rc] added disabled")

    # Round 23: comment out missing tms_device_modules.ko insmod.
    thn = sr / "vendor/etc/init/init.thn31.nfc.rc"
    if thn.is_file():
        old = read_text(thn)
        new = old.replace(
            "    insmod /vendor/lib/modules/tms_device_modules.ko",
            "    # disabled for X6871 OneUI port (module missing): insmod /vendor/lib/modules/tms_device_modules.ko",
        )
        if new != old:
            write_text_atomic(thn, new)
            print("[init.thn31.nfc.rc] disabled missing tms_device_modules.ko insmod")

    # Round 23: fix double "property:" typo in stock init_conninfra.rc:39.
    conn = sr / "vendor/etc/init/hw/init_conninfra.rc"
    if conn.is_file():
        old = read_text(conn)
        new = old.replace(
            "on property:property:persist.vendor.connsys.coredump.mode=0",
            "on property:persist.vendor.connsys.coredump.mode=0",
        )
        if new != old:
            write_text_atomic(conn, new)
            print("[init_conninfra.rc] fixed property:property: typo")

    print("APPLY_DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
