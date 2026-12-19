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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port-root", required=True, type=Path)
    ap.add_argument("--stock-root", required=True, type=Path)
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

    print("APPLY_DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
