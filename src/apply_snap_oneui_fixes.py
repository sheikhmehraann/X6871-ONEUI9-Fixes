#!/usr/bin/env python3
"""
Minimal-boot patcher for Galaxy S26 Ultra (SM-S948B, OneUI 9.0 Snapdragon)
onto Infinix GT 20 Pro (X6871, MT6895) staged DNA trees.
"""
import argparse
import gzip
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="surrogateescape")


def write_text_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp_ephs")
    tmp.write_text(text, encoding="utf-8", errors="surrogateescape")
    os.replace(tmp, path)


def copy_unlink(src: Path, dst: Path, mode: int) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() or dst.is_symlink():
        dst.unlink()
    shutil.copy2(src, dst)
    os.chmod(dst, mode)


def ensure_config_line(cfg: Path, line: str, match_prefix: str) -> None:
    lines = read_text(cfg).splitlines()
    for i, existing in enumerate(lines):
        if existing.strip().startswith(match_prefix):
            if existing == line:
                return
            lines[i] = line
            write_text_atomic(cfg, "\n".join(lines) + "\n")
            return
    lines.append(line)
    write_text_atomic(cfg, "\n".join(lines) + "\n")


def patch_libcpx_needed(elf_path: Path) -> int:
    data = elf_path.read_bytes()
    old = b"\x00libc++.so\x00"
    new = b"\x00libcpx.so\x00"
    cnt = data.count(old)
    if cnt:
        tmp = elf_path.with_name(elf_path.name + ".tmp_ephs")
        tmp.write_bytes(data.replace(old, new))
        os.chmod(tmp, elf_path.stat().st_mode & 0o777)
        os.replace(tmp, elf_path)
    return cnt


def _sign_apk_v2(apk_bytes: bytes) -> bytes:
    """Re-pack APK with 4-byte aligned ZIP_STORED resources.arsc and pure-Python APK Signature Scheme v2."""
    import hashlib, io, zipfile

    _N = 0xc02933f78a76fcbb555cd0f11373c59c936bb1055fd66d9f72ea8c62fc9743033f66ed152e2d0fc5156e8085f1fd01df1c1c2634351f4ccb176c691e765111eb81d2b30045ac5d49f93943bfcaa693ad09228c55d616d1eb81a9573e47bc44fc60f39da7fd6d92c2dffef26e82d6eeacd25782a266b451a9498c067b0f94942b81ada46562a5067d1fd097a9e0130043869601d178da48e39015712b65100f81177941e2cf21fc9eaa25bbfa79008928e75b1a3e2dc54b556be76193f8d5842724c268eef7ad8b68370738408614e8838d2ab7444fa14f0fceec5f867c565cbb6fed2517b8fda94a2e2641e6c28c62f362192a74c5681e299cb90990bc00eb59
    _D = 0xa4ce66d63ee4f9c4154040e0758390cc8732e8618e280efc0f6d971f4e7d8be917afb83c40327e8c257181460eb585ad323036f7c7f574324a61782a76300b606dacb80ae15f3e0d84d17f4994849a6e315affaffc450cbeef49f5ed2973acd62556e42b2fde8bb590fd0aef7e8c744cbe588df018af242ec8047bc8dda0777edbf2435c53cf3d38112d7fedd9bbf4799e51b9d607f5cbbf97198cf982afb9ded6a33aec2af222a4e5ff7f55170059f8d0c27b0f425c5a1e0d6422fe8d155a5d50d3c7d078d6355079ac636e5586b05931c4d00ab3f1fb1f2e46ee8257362125fa6a2dd141a6dc5bf336cde49b78ce5f19aaf4e4a63b5e8548feae2b604f29
    cert_der = b'0\x82\x02\xaa0\x82\x01\x92\xa0\x03\x02\x01\x02\x02\x04\x07[\xcd\x150\r\x06\t*\x86H\x86\xf7\r\x01\x01\x0b\x05\x000\x171\x150\x13\x06\x03U\x04\x03\x0c\x0cEPHS TestKey0\x1e\x17\r260101000000Z\x17\r351230000000Z0\x171\x150\x13\x06\x03U\x04\x03\x0c\x0cEPHS TestKey0\x82\x01"0\r\x06\t*\x86H\x86\xf7\r\x01\x01\x01\x05\x00\x03\x82\x01\x0f\x000\x82\x01\n\x02\x82\x01\x01\x00\xc0)3\xf7\x8av\xfc\xbbU\\\xd0\xf1\x13s\xc5\x9c\x93k\xb1\x05_\xd6m\x9fr\xea\x8cb\xfc\x97C\x03?f\xed\x15.-\x0f\xc5\x15n\x80\x85\xf1\xfd\x01\xdf\x1c\x1c&45\x1fL\xcb\x17li\x1evQ\x11\xeb\x81\xd2\xb3\x00E\xac]I\xf99C\xbf\xca\xa6\x93\xad\t"\x8cU\xd6\x16\xd1\xeb\x81\xa9W>G\xbcD\xfc`\xf3\x9d\xa7\xfdm\x92\xc2\xdf\xfe\xf2n\x82\xd6\xee\xac\xd2W\x82\xa2f\xb4Q\xa9I\x8c\x06{\x0f\x94\x94+\x81\xad\xa4eb\xa5\x06}\x1f\xd0\x97\xa9\xe0\x13\x00C\x86\x96\x01\xd1x\xdaH\xe3\x90\x15q+e\x10\x0f\x81\x17yA\xe2\xcf!\xfc\x9e\xaa%\xbb\xfay\x00\x89(\xe7[\x1a>-\xc5KUk\xe7a\x93\xf8\xd5\x84\'$\xc2h\xee\xf7\xad\x8bh7\x078@\x86\x14\xe8\x83\x8d*\xb7DO\xa1O\x0f\xce\xec_\x86|V\\\xbbo\xed%\x17\xb8\xfd\xa9J.&A\xe6\xc2\x8cb\xf3b\x19*t\xc5h\x1e)\x9c\xb9\t\x90\xbc\x00\xebY\x02\x03\x01\x00\x010\r\x06\t*\x86H\x86\xf7\r\x01\x01\x0b\x05\x00\x03\x82\x01\x01\x00\x1a\x006\xd9\x9e\xb6\x84xu4\xed\x9c\xe9\xa7<`\xb1g\xb5\xb7\xcb\xa7\x1bXVU\r\x06\x18\xd3\xa3zR\x04\xf2\xd6\xd6Bk\xb7\xd8\xde\xef\x83\xf7\xa7\xa7;(\\\xbaIQ\x08\x0c8\xd8e\xf5V\xe1]J\xef~\xe6\xccb\x9a\x97DAB\x01v\x88\'b,\xa06\x88\x07\xdd\xc4\x1c\xd7\xe3\x8b\x1aL\x8c\x86\\\xf6\xdcD\xad7\xc3\x1b\xdb\xc1\x9bh\xb6\xfa\xe5\xbf\xee|\xec\xdc\r\x9d\xf0,\x08U\xb9%\xdd\xd2\xb8OR\x04\x1e\x87"\xc8\xfa\x87k\x8a\t\xef@\x0e\xb8\xb5\x1d\x88\'RKfy"\xd8Hu\xc9\x92\xb0\x93\xb1\xffqN\xf3\xd2g\x86X\xce\xd2U\xac\x1b\x82\xa7\xaf\x0f\x04\x18\xd2\x85z\x03\xe8\xe7\xd2\xbf\x19\xb2\xbf*.\xd4\xa5\xfbp+\x95\xac\x7f\x87\xcag\xcc~\xcfZB\xb5J\x1d\x1b\xb2\xaa\x93\x81\xcf\xdfd&\xa6\xcc\xd9:hP\xfe3 \x19lC\x19!K\xcc\xa7\x8a(d\xc9\xc5\x8aF\x15\xf0L$&0\xddt \xfd\x13\xbfk\xd6\xf5'
    pub_der = b'0\x82\x01"0\r\x06\t*\x86H\x86\xf7\r\x01\x01\x01\x05\x00\x03\x82\x01\x0f\x000\x82\x01\n\x02\x82\x01\x01\x00\xc0)3\xf7\x8av\xfc\xbbU\\\xd0\xf1\x13s\xc5\x9c\x93k\xb1\x05_\xd6m\x9fr\xea\x8cb\xfc\x97C\x03?f\xed\x15.-\x0f\xc5\x15n\x80\x85\xf1\xfd\x01\xdf\x1c\x1c&45\x1fL\xcb\x17li\x1evQ\x11\xeb\x81\xd2\xb3\x00E\xac]I\xf99C\xbf\xca\xa6\x93\xad\t"\x8cU\xd6\x16\xd1\xeb\x81\xa9W>G\xbcD\xfc`\xf3\x9d\xa7\xfdm\x92\xc2\xdf\xfe\xf2n\x82\xd6\xee\xac\xd2W\x82\xa2f\xb4Q\xa9I\x8c\x06{\x0f\x94\x94+\x81\xad\xa4eb\xa5\x06}\x1f\xd0\x97\xa9\xe0\x13\x00C\x86\x96\x01\xd1x\xdaH\xe3\x90\x15q+e\x10\x0f\x81\x17yA\xe2\xcf!\xfc\x9e\xaa%\xbb\xfay\x00\x89(\xe7[\x1a>-\xc5KUk\xe7a\x93\xf8\xd5\x84\'$\xc2h\xee\xf7\xad\x8bh7\x078@\x86\x14\xe8\x83\x8d*\xb7DO\xa1O\x0f\xce\xec_\x86|V\\\xbbo\xed%\x17\xb8\xfd\xa9J.&A\xe6\xc2\x8cb\xf3b\x19*t\xc5h\x1e)\x9c\xb9\t\x90\xbc\x00\xebY\x02\x03\x01\x00\x01'

    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(apk_bytes), "r") as zin, zipfile.ZipFile(buf, "w") as zout:
        for info in zin.infolist():
            if info.filename.startswith("META-INF/") and info.filename.endswith((".SF", ".RSA", ".DSA", ".EC", "MANIFEST.MF")):
                continue
            ni = zipfile.ZipInfo(info.filename, info.date_time)
            ni.compress_type = zipfile.ZIP_STORED if info.filename == "resources.arsc" else info.compress_type
            ni.external_attr = info.external_attr
            if ni.compress_type == zipfile.ZIP_STORED:
                rem = (buf.tell() + 30 + len(ni.filename.encode("utf-8"))) % 4
                if rem:
                    ni.extra = b"\x00" * (4 - rem)
            zout.writestr(ni, zin.read(info.filename))

    raw = bytearray(buf.getvalue())
    eocd_off = raw.rfind(b"PK\x05\x06")
    assert eocd_off != -1, "APK EOCD not found"
    _, cd_off = struct.unpack_from("<II", raw, eocd_off + 12)
    sec1, sec3, sec4 = bytes(raw[:cd_off]), bytes(raw[cd_off:eocd_off]), bytearray(raw[eocd_off:])

    def _chunk_digests(blob: bytes) -> list[bytes]:
        if not blob:
            return [hashlib.sha256(b"\xa5\x00\x00\x00\x00").digest()]
        return [
            hashlib.sha256(b"\xa5" + struct.pack("<I", len(blob[o : o + 1048576])) + blob[o : o + 1048576]).digest()
            for o in range(0, len(blob), 1048576)
        ]

    def _lp(b: bytes) -> bytes:
        return struct.pack("<I", len(b)) + b

    chunks = _chunk_digests(sec1) + _chunk_digests(sec3) + _chunk_digests(bytes(sec4))
    top_digest = hashlib.sha256(b"\x5a" + struct.pack("<I", len(chunks)) + b"".join(chunks)).digest()
    alg_id = 0x0103
    signed_data = _lp(_lp(struct.pack("<I", alg_id) + _lp(top_digest))) + _lp(_lp(cert_der)) + _lp(b"")
    # Pure-Python RSASSA-PKCS1-v1_5 with SHA-256 (DER DigestInfo prefix + 32-byte SHA-256)
    digest_info = b"\x30\x31\x30\x0d\x06\x09\x60\x86\x48\x01\x65\x03\x04\x02\x01\x05\x00\x04\x20" + hashlib.sha256(signed_data).digest()
    ps_len = 256 - 3 - len(digest_info)
    em = b"\x00\x01" + (b"\xff" * ps_len) + b"\x00" + digest_info
    sig = pow(int.from_bytes(em, "big"), _D, _N).to_bytes(256, "big")
    signers_seq = _lp(_lp(_lp(signed_data) + _lp(_lp(struct.pack("<I", alg_id) + _lp(sig))) + _lp(pub_der)))
    pair = struct.pack("<QI", 4 + len(signers_seq), 0x7109871A) + signers_seq
    total_inner = len(pair) + 8 + 16
    sig_block = struct.pack("<Q", total_inner) + pair + struct.pack("<Q", total_inner) + b"APK Sig Block 42"
    struct.pack_into("<I", sec4, 16, cd_off + len(sig_block))
    return sec1 + sig_block + sec3 + bytes(sec4)


def _patch_axml_utf16_strings(m: bytes, replacements: dict[str, str]) -> bytes:
    sp_type, sp_hdr, sp_size, sp_cnt, style_cnt, flags, str_start, style_start = struct.unpack_from("<HHIIIIII", m, 8)
    assert flags == 0 and style_cnt == 0, f"Unexpected AXML flags={flags} style_cnt={style_cnt}"
    offs = struct.unpack_from(f"<{sp_cnt}I", m, 36)
    base = 8 + str_start
    strings = []
    for i in range(sp_cnt):
        p = base + offs[i]
        u16l = struct.unpack_from("<H", m, p)[0]
        s = m[p + 2 : p + 2 + u16l * 2].decode("utf-16-le", "replace")
        strings.append(replacements.get(s, s))
    new_pool, new_offs = bytearray(), []
    for s in strings:
        new_offs.append(len(new_pool))
        new_pool += struct.pack("<H", len(s)) + s.encode("utf-16-le") + b"\x00\x00"
    while len(new_pool) % 4 != 0:
        new_pool += b"\x00"
    sp_hdr_bytes = bytearray(m[8 : 8 + str_start])
    struct.pack_into("<I", sp_hdr_bytes, 4, str_start + len(new_pool))
    struct.pack_into(f"<{sp_cnt}I", sp_hdr_bytes, 28, *new_offs)
    out = bytearray(m[:8]) + sp_hdr_bytes + new_pool + m[8 + sp_size :]
    struct.pack_into("<I", out, 4, len(out))
    return bytes(out)


def _strip_shared_uid_manifest(m: bytes) -> bytes:
    _, _, sp_size, sp_cnt, _, flags, str_start, _ = struct.unpack_from("<HHIIIIII", m, 8)
    offs = struct.unpack_from(f"<{sp_cnt}I", m, 36)
    base = 8 + str_start

    def _get_s(idx: int) -> str:
        p = base + offs[idx]
        if flags & 0x100:
            p += 2 if (m[p] & 0x80) else 1
            u8l = ((m[p] & 0x7F) << 8) | m[p + 1] if (m[p] & 0x80) else m[p]
            p += 2 if (m[p] & 0x80) else 1
            return m[p : p + u8l].decode("utf-8", "replace")
        u16l = struct.unpack_from("<H", m, p)[0]
        return m[p + 2 : p + 2 + u16l * 2].decode("utf-16-le", "replace")

    pos = 8 + sp_size
    while pos < len(m):
        ct, _, csz = struct.unpack_from("<HHI", m, pos)
        if ct == 0x0102:
            _, _, _, _, acnt = struct.unpack_from("<IIHHH", m, pos + 16)
            for i in range(acnt):
                a_off = pos + 36 + i * 20
                _, aname, _, _, _, _, _ = struct.unpack_from("<IIIHBBI", m, a_off)
                if _get_s(aname) == "sharedUserId":
                    out = bytearray(m[:a_off] + m[a_off + 20 :])
                    struct.pack_into("<I", out, pos + 4, csz - 20)
                    struct.pack_into("<H", out, pos + 28, acnt - 1)
                    struct.pack_into("<I", out, 4, struct.unpack_from("<I", out, 4)[0] - 20)
                    return bytes(out)
            break
        pos += csz
    return m


def _patch_ims_apk(ims_bytes: bytes, volte_dex: bytes | None = None) -> bytes:
    """Patch Stock MTK ImsService.apk for standalone non-phone-UID execution and v2-sign it."""
    import hashlib, io, zipfile, zlib
    dex_patches = [
        (0x2FBC82, "6e40c3634365", "000000000000"),
        (0x2FEC12, "7100c16300000c00", "1200000000000000"),
        (0x301AA8, "7406c2630100", "000000000000"),
        (0x2FF38E, "6e30c4633204", "000000000000"),
        (0x30342E, "7407c5630d00", "000000000000"),
        (0x31F716, "6e40c3634165", "000000000000"),
        (0x320646, "7100c16300000c01", "1201000000000000"),
        (0x321156, "7406c2630100", "000000000000"),
        (0x2CF458, "702029681000", "0e0000000000"),
        (0x2C4EAC, "7010dc660c00", "000000000000"),
        (0x2C4EBE, "7010dc660c00", "000000000000"),
        (0x2AC3C6, "7130d22f2403", "000000000000"),
        (0x31B0D4, "7130d22f0201", "000000000000"),
        (0x2AC3A4, "6e20786b5000", "000000000000"),
        (0x2DF7DC, "1a00b9bf", "12000f00"),
        (0x2DFCFC, "1a008141", "0e000000"),
        (0x2E4DC4, "2200bc0d", "0e000000"),
    ]
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(ims_bytes), "r") as zin, zipfile.ZipFile(buf, "w") as zout:
        for info in zin.infolist():
            if info.filename == "classes2.dex" and volte_dex is not None:
                continue
            data = zin.read(info.filename)
            if info.filename == "classes.dex":
                d = bytearray(data)
                for off, exp_hex, rep_hex in dex_patches:
                    exp = bytes.fromhex(exp_hex)
                    if bytes(d[off : off + len(exp)]) == exp:
                        d[off : off + len(exp)] = bytes.fromhex(rep_hex)
                d[12:32] = hashlib.sha1(d[32:]).digest()
                struct.pack_into("<I", d, 8, zlib.adler32(d[12:]) & 0xFFFFFFFF)
                data = bytes(d)
            elif info.filename == "AndroidManifest.xml":
                data = _patch_axml_utf16_strings(data, {
                    "com.newcall.permission.BIND_ARCALL_SERVICE": "com.mtkcall.permission.BIND_ARCALL_SERVICE",
                    "com.mediatek.presence.permission.PRESENCE": "android.permission.CONNECTIVITY_USE_RESTRICTED_NETWORKS",
                    "com.mediatek.permission.START_WFO_SERVICE": "android.permission.WRITE_SECURE_SETTINGS",
                    "com.transsion.tranradionet.START_RADIO_NET_SERVICE": "android.permission.STATUS_BAR",
                    "androidx.startup.InitializationProvider": "com.mediatek.ims.VolteIconProvider",
                    "androidx.legacy.coreutils.androidx-startup": "com.mediatek.ims.volteicon",
                })
                b = bytearray(data)
                idx_tsdk = b.find(b"\x24\x00\x00\x00", 0x2300)
                if idx_tsdk != -1:
                    struct.pack_into("<I", b, idx_tsdk, 33)
                data = _strip_shared_uid_manifest(bytes(b))
            ni = zipfile.ZipInfo(info.filename, info.date_time)
            ni.compress_type = info.compress_type
            ni.external_attr = info.external_attr
            zout.writestr(ni, data)
        if volte_dex is not None:
            ni2 = zipfile.ZipInfo("classes2.dex", (2009, 1, 1, 0, 0, 0))
            ni2.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(ni2, volte_dex)
    return _sign_apk_v2(buf.getvalue())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port-root", required=True, type=Path)
    ap.add_argument("--stock-root", required=True, type=Path)
    ap.add_argument("--port-vendor-root", required=True, type=Path)
    ap.add_argument("--cgroups-json", required=True, type=Path)
    ap.add_argument("--debug-adb", action="store_true")
    args = ap.parse_args()

    pr = args.port_root
    sr = args.stock_root
    pvr = args.port_vendor_root

    # 1. system/system/build.prop fixes + bring-up ADB props
    bp = pr / "system/system/build.prop"
    bp_lines = read_text(bp).splitlines()
    repls = {
        "#media.settings.xml=": "media.settings.xml=/odm/etc/media_profiles_V1_0.xml",
        "media.settings.xml=": "media.settings.xml=/odm/etc/media_profiles_V1_0.xml",
        "dalvik.vm.heapsize=": "dalvik.vm.heapsize=512m",
        "persist.sys.force_sw_gles=": "persist.sys.force_sw_gles=0",
        "ro.sf.lcd_density=": "ro.sf.lcd_density=480",
        "debug.stagefright.ccodec=": "debug.stagefright.ccodec=4",
        "dalvik.vm.dexopt.thermal-cutoff=": "dalvik.vm.dexopt.thermal-cutoff=4",
    }
    adb_props = [
        ("ro.adb.secure", "0"),
        ("ro.secure", "0"),
        ("ro.debuggable", "1"),
        ("persist.service.debuggable", "1"),
        ("persist.service.adb.enable", "1"),
        ("persist.sys.usb.config", "mtp,adb"),
        ("persist.sys.disable_rescue", "true"),
    ]
    out_bp = []
    seen_adb = set()
    for line in bp_lines:
        if line.startswith("ro.bluetooth.library_name="):
            continue
        replaced = False
        for k, v in repls.items():
            if line.startswith(k):
                out_bp.append(v)
                replaced = True
                break
        if replaced:
            continue
        if args.debug_adb:
            matched_adb = False
            for pk, pv in adb_props:
                if line.startswith(pk + "="):
                    out_bp.append(f"{pk}={pv}")
                    seen_adb.add(pk)
                    matched_adb = True
                    break
            if matched_adb:
                continue
        out_bp.append(line)
    if not any(l.startswith("debug.stagefright.ccodec=") for l in out_bp):
        out_bp.append("debug.stagefright.ccodec=4")
    if args.debug_adb:
        missing = [(pk, pv) for pk, pv in adb_props if pk not in seen_adb]
        if missing:
            out_bp.append("")
            out_bp.append("# ADB on boot")
            for pk, pv in missing:
                out_bp.append(f"{pk}={pv}")
    write_text_atomic(bp, "\n".join(out_bp) + "\n")
    print("[build.prop] updated heapsize/media/gles" + (" + debug ADB" if args.debug_adb else ""))

    # 1b. product/etc/build.prop overrides system/build.prop at boot (has persist.sys.usb.config=sec_charging)
    pbp = pr / "product/etc/build.prop"
    if args.debug_adb and pbp.is_file():
        pbp_lines = read_text(pbp).splitlines()
        out_pbp = []
        seen_padb = set()
        for line in pbp_lines:
            matched = False
            for pk, pv in adb_props:
                if line.startswith(pk + "="):
                    out_pbp.append(f"{pk}={pv}")
                    seen_padb.add(pk)
                    matched = True
                    break
            if not matched:
                out_pbp.append(line)
        for pk, pv in adb_props:
            if pk not in seen_padb:
                out_pbp.append(f"{pk}={pv}")
        write_text_atomic(pbp, "\n".join(out_pbp) + "\n")
        print("[product/build.prop] set persist.sys.usb.config=mtp,adb + debug ADB props")

    # 2. Replace cgroups.json (remove sfreezer v1, use stock Cgroup v2)
    cg_dst = pr / "system/system/etc/cgroups.json"
    copy_unlink(args.cgroups_json, cg_dst, 0o644)
    print("[cgroups.json] replaced with stock Cgroup v2 config")

    # 2b. Replace OneUI init.usb.configfs.rc (which comments out sys.usb.config triggers) with stock MTK-compatible configfs RC
    usb_cfg_src = Path(args.cgroups_json).resolve().parent / "init.usb.configfs.rc"
    if usb_cfg_src.is_file():
        copy_unlink(usb_cfg_src, pr / "system/system/etc/init/hw/init.usb.configfs.rc", 0o644)
        print("[init.usb.configfs.rc] installed stock configfs USB triggers (adb/mtp/ptp/rndis)")

    # 3. Mark compatibility_matrix.device.xml entries optional="true"
    cm = pr / "system/system/etc/vintf/compatibility_matrix.device.xml"
    cm_text = read_text(cm)
    cm_new = re.sub(
        r'<hal format="([^"]+)"(?![^>]*optional=)',
        r'<hal format="\1" optional="true"',
        cm_text,
    )
    if cm_new != cm_text:
        write_text_atomic(cm, cm_new)
    print("[compatibility_matrix.device.xml] marked HAL entries optional=true")

    # 4. Label /dev/socket/{napproxyd,imsd,perfmond,perfmon_send,vendor.bip_ap,ss_conn_daemon2,perfsdkserver} in plat_file_contexts
    plat_fc = pr / "system/system/etc/selinux/plat_file_contexts"
    if plat_fc.is_file():
        for sock in ("napproxyd", "imsd", "perfmond", "perfmon_send", "vendor.bip_ap", "ss_conn_daemon2", "perfsdkserver"):
            ensure_config_line(
                plat_fc,
                f"/dev/socket/{sock}\tu:object_r:dnsproxyd_socket:s0",
                f"/dev/socket/{sock}",
            )
        print("[plat_file_contexts] labeled napproxyd/imsd/perfmond/perfmon_send/vendor.bip_ap/ss_conn_daemon2/perfsdkserver")

    # 5. Empty conflicting system_ext/etc/selinux/mapping/202504.cil
    map25 = pr / "system_ext/etc/selinux/mapping/202504.cil"
    if map25.is_file() and map25.stat().st_size > 0:
        write_text_atomic(map25, "")
        print("[202504.cil] cleared conflicting system_ext mapping")

    # 5b. Disable Qualcomm QTI loc_sys_service, perfmond, and perfsdkserver on MTK.
    loc_rc = pr / "system_ext/etc/init/loc_sys_service.rc"
    if loc_rc.is_file():
        loc_txt = read_text(loc_rc)
        loc_new = loc_txt.replace("    start loc_sys_service\n", "    # start loc_sys_service\n")
        if "    disabled\n" not in loc_new and "service loc_sys_service " in loc_new:
            loc_new = loc_new.replace("service loc_sys_service /system_ext/bin/loc_sys_service\n",
                                      "service loc_sys_service /system_ext/bin/loc_sys_service\n    disabled\n", 1)
        if loc_new != loc_txt:
            write_text_atomic(loc_rc, loc_new)
            print("[loc_sys_service.rc] disabled QTI loc_sys_service on MTK")
    perf_rc = pr / "system/system/etc/init/perfmond.rc"
    if perf_rc.is_file():
        pt = read_text(perf_rc)
        if "    disabled\n" not in pt and "service perfmond " in pt:
            pt = pt.replace("service perfmond /system/bin/perfmond\n",
                            "service perfmond /system/bin/perfmond\n    disabled\n", 1)
            write_text_atomic(perf_rc, pt)
            print("[perfmond.rc] disabled perfmond")
    for zyg_name in ("init.zygote32.rc", "init.zygote64.rc"):
        zp = pr / "system/system/etc/init/hw" / zyg_name
        if zp.is_file():
            zt = read_text(zp)
            if "    onrestart restart perfmond\n" in zt:
                write_text_atomic(zp, zt.replace("    onrestart restart perfmond\n", "    # onrestart restart perfmond\n"))
    psdk_rc = pr / "system/system/etc/init/perfsdkserver.rc"
    if psdk_rc.is_file():
        st = read_text(psdk_rc)
        st2 = st.replace("    start perfsdkserver", "    # start perfsdkserver").replace("    restart perfsdkserver", "    # restart perfsdkserver")
        if st2 != st:
            write_text_atomic(psdk_rc, st2)
            print("[perfsdkserver.rc] disabled perfsdkserver")

    # 6. Patch libvibratorservice.so supports* getSehHal() null-deref calls
    vib_so = pr / "system/system/lib64/libvibratorservice.so"
    if vib_so.is_file():
        vib_data = bytearray(vib_so.read_bytes())
        mov_w20_0 = bytes.fromhex("14008052")
        b_plus_44 = bytes.fromhex("11000014")
        bases = [
            0x1A528, 0x1A604, 0x1A6E0, 0x1A7BC,
            0x1A898, 0x1A974, 0x1AA50, 0x1AB2C, 0x1B1CC,
        ]
        patched = 0
        already = 0
        for b in bases:
            cur = bytes(vib_data[b : b + 8])
            if cur == mov_w20_0 + b_plus_44:
                already += 1
                continue
            pro = bytes(vib_data[b - 8 : b])
            if pro not in (
                bytes.fromhex("bfc31f38ff0b00f9"),
                bytes.fromhex("bfc31fb8ff0b00f9"),
            ):
                raise ValueError(f"libvibratorservice.so prologue mismatch at 0x{b:x}: {pro.hex()}")
            if bytes(vib_data[b + 0x48 : b + 0x4C]) != bytes.fromhex("7f0a00b9"):
                raise ValueError(f"libvibratorservice.so tail mismatch at 0x{b:x}")
            vib_data[b : b + 4] = mov_w20_0
            vib_data[b + 4 : b + 8] = b_plus_44
            patched += 1
        # 6th supports* call site at 0x1aca0 (tail at +0x4c -> b +0x48 = 0x14000012)
        b6 = 0x1ACA0
        b_plus_48 = bytes.fromhex("12000014")
        if bytes(vib_data[b6 : b6 + 8]) == mov_w20_0 + b_plus_48:
            already += 1
        else:
            if bytes(vib_data[b6 + 0x4C : b6 + 0x50]) != bytes.fromhex("7f0a00b9"):
                raise ValueError("libvibratorservice.so tail mismatch at 0x1aca0")
            vib_data[b6 : b6 + 4] = mov_w20_0
            vib_data[b6 + 4 : b6 + 8] = b_plus_48
            patched += 1
        # Void/Status setter call sites (skip getSehHal deref -> jump straight to str wzr, [x19, #8])
        setter_sites = [
            (0x1ADA0, 0x2C, bytes.fromhex("0b000014")),
            (0x1AE68, 0x2C, bytes.fromhex("0b000014")),
            (0x1AF38, 0x30, bytes.fromhex("0c000014")),
            (0x1B014, 0x34, bytes.fromhex("0d000014")),
            (0x1B0F4, 0x34, bytes.fromhex("0d000014")),
            (0x1B2A8, 0x2C, bytes.fromhex("0b000014")),
            (0x1B370, 0x2C, bytes.fromhex("0b000014")),
            (0x1B438, 0x2C, bytes.fromhex("0b000014")),
        ]
        for sb, tail_off, br in setter_sites:
            if bytes(vib_data[sb : sb + 4]) == br:
                already += 1
                continue
            if bytes(vib_data[sb + tail_off : sb + tail_off + 4]) != bytes.fromhex("7f0a00b9"):
                raise ValueError(f"libvibratorservice.so setter tail mismatch at 0x{sb:x}")
            vib_data[sb : sb + 4] = br
            patched += 1
        if patched:
            tmp = vib_so.with_name(vib_so.name + ".tmp_ephs")
            tmp.write_bytes(vib_data)
            os.chmod(tmp, 0o644)
            os.replace(tmp, vib_so)
        print(f"[libvibratorservice.so] patched={patched} already={already}")

    # 7. Remove 2 duplicate lines in stock vendor_hwservice_contexts
    vhw = sr / "vendor/etc/selinux/vendor_hwservice_contexts"
    if vhw.is_file():
        vhw_lines = read_text(vhw).splitlines()
        seen_hw = set()
        out_vhw = []
        removed_hw = 0
        for l in vhw_lines:
            s = l.strip()
            if s and not s.startswith("#"):
                key = s.split()[0]
                if key in seen_hw:
                    removed_hw += 1
                    continue
                seen_hw.add(key)
            out_vhw.append(l)
        if removed_hw:
            write_text_atomic(vhw, "\n".join(out_vhw) + "\n")
        print(f"[vendor_hwservice_contexts] removed_dups={removed_hw}")

    # 8. Install SM-S948B ISehHealth + ISehHyPer + libcpx.so into stock vendor
    vfc = sr / "config/vendor_file_contexts"
    vfs = sr / "config/vendor_fs_config"
    libcpx_targets = []

    health_files = [
        ("bin/hw/vendor.samsung.hardware.health-service", 0o755, r"/(vendor|system/vendor)/bin/hw/vendor\.samsung\.hardware\.health-service", "u:object_r:hal_health_default_exec:s0"),
        ("lib64/vendor.samsung.hardware.health-V1-ndk.so", 0o644, r"/(vendor|system/vendor)/lib64/vendor\.samsung\.hardware\.health-V1-ndk\.so", "u:object_r:vendor_file:s0"),
        ("lib64/vendor.samsung.hardware.thermal-V1-ndk.so", 0o644, r"/(vendor|system/vendor)/lib64/vendor\.samsung\.hardware\.thermal-V1-ndk\.so", "u:object_r:vendor_file:s0"),
        ("lib64/android.hardware.thermal-V3-ndk.so", 0o644, r"/(vendor|system/vendor)/lib64/android\.hardware\.thermal-V3-ndk\.so", "u:object_r:vendor_file:s0"),
    ]
    for rel, mode, fc_pat, fc_ctx in health_files:
        dst = sr / "vendor" / rel
        copy_unlink(pvr / rel, dst, mode)
        ensure_config_line(vfc, f"{fc_pat} {fc_ctx}", fc_pat)
        gid = 2000 if mode == 0o755 else 0
        ensure_config_line(vfs, f"vendor/{rel} 0 {gid} 0{mode:o}", f"vendor/{rel}")
        libcpx_targets.append(dst)

    hyper_files = [
        ("bin/hw/vendor.samsung.hardware.hyper-service", 0o755, r"/(vendor|system/vendor)/bin/hw/vendor\.samsung\.hardware\.hyper-service", "u:object_r:hal_power_default_exec:s0"),
        ("lib64/libSamsungHyper.so", 0o644, r"/(vendor|system/vendor)/lib64/libSamsungHyper\.so", "u:object_r:vendor_file:s0"),
        ("lib64/vendor.samsung.hardware.hyper-V2-ndk.so", 0o644, r"/(vendor|system/vendor)/lib64/vendor\.samsung\.hardware\.hyper-V2-ndk\.so", "u:object_r:vendor_file:s0"),
    ]
    for rel, mode, fc_pat, fc_ctx in hyper_files:
        dst = sr / "vendor" / rel
        copy_unlink(pvr / rel, dst, mode)
        ensure_config_line(vfc, f"{fc_pat} {fc_ctx}", fc_pat)
        gid = 2000 if mode == 0o755 else 0
        ensure_config_line(vfs, f"vendor/{rel} 0 {gid} 0{mode:o}", f"vendor/{rel}")
        libcpx_targets.append(dst)

    libcpx_dst = sr / "vendor/lib64/libcpx.so"
    copy_unlink(pvr / "lib64/libc++.so", libcpx_dst, 0o644)
    ensure_config_line(vfc, r"/(vendor|system/vendor)/lib64/libcpx\.so u:object_r:vendor_file:s0", r"/(vendor|system/vendor)/lib64/libcpx\.so")
    ensure_config_line(vfs, "vendor/lib64/libcpx.so 0 0 0644", "vendor/lib64/libcpx.so")
    libcpx_targets.append(libcpx_dst)
    for t in libcpx_targets:
        patch_libcpx_needed(t)

    work_dir = Path(__file__).resolve().parent
    shim_src = work_dir / "libseh_health_shim.so"
    if shim_src.is_file():
        copy_unlink(shim_src, sr / "vendor/lib64/libseh_health_shim.so", 0o644)

    launcher_src = work_dir / "health_launcher"
    if launcher_src.is_file():
        copy_unlink(launcher_src, sr / "vendor/bin/hw/health_launcher", 0o755)

    # Switch health RC to health_launcher (sets LD_PRELOAD=libseh_health_shim.so
    # without AT_SECURE stripping it) -> execs vendor.samsung.hardware.health-service.
    hrc = sr / "vendor/etc/init/android.hardware.health-service.example.rc"
    has_launcher = (sr / "vendor/bin/hw/health_launcher").is_file()
    target_health_bin = "/vendor/bin/hw/health_launcher" if has_launcher else "/vendor/bin/hw/vendor.samsung.hardware.health-service"
    if hrc.is_file():
        lines_hrc = []
        for line in read_text(hrc).splitlines():
            if "setenv LD_PRELOAD /vendor/lib64/libseh_health_shim.so" in line:
                continue
            if line.strip().startswith("service vendor.health-"):
                lines_hrc.append(f"service vendor.health-default {target_health_bin}")
            else:
                lines_hrc.append(line)
        write_text_atomic(hrc, "\n".join(lines_hrc) + "\n")
    if has_launcher:
        ensure_config_line(
            vfc,
            r"/(vendor|system/vendor)/bin/hw/health_launcher u:object_r:hal_health_default_exec:s0",
            r"/(vendor|system/vendor)/bin/hw/health_launcher",
        )
        ensure_config_line(
            vfs,
            "vendor/bin/hw/health_launcher 0 2000 0755",
            "vendor/bin/hw/health_launcher",
        )
    if (sr / "vendor/lib64/libseh_health_shim.so").is_file():
        ensure_config_line(
            vfc,
            r"/(vendor|system/vendor)/lib64/libseh_health_shim\.so u:object_r:vendor_file:s0",
            r"/(vendor|system/vendor)/lib64/libseh_health_shim\.so",
        )
        ensure_config_line(
            vfs,
            "vendor/lib64/libseh_health_shim.so 0 0 0644",
            "vendor/lib64/libseh_health_shim.so",
        )

    # Face Unlock bridge: Camera2 preview Surface bridge (face.default.so + face.stock.so)
    # + libseh_face_shim.so (ISehFace / ISehSession extension + SenseTime license/prop shim).
    face_real_src = work_dir / "android.hardware.biometrics.face-service"
    face_def_src = work_dir / "face.default.so"
    face_stock_src = work_dir / "face.stock.so"
    face_shim_src = work_dir / "libseh_face_shim.so"
    face_launch_src = work_dir / "face_launcher"
    if face_shim_src.is_file() and face_launch_src.is_file():
        copy_unlink(face_shim_src, sr / "vendor/lib64/libseh_face_shim.so", 0o644)
        ensure_config_line(
            vfc,
            r"/(vendor|system/vendor)/lib64/libseh_face_shim\.so u:object_r:vendor_file:s0",
            r"/(vendor|system/vendor)/lib64/libseh_face_shim\.so",
        )
        ensure_config_line(
            vfs,
            "vendor/lib64/libseh_face_shim.so 0 0 0644",
            "vendor/lib64/libseh_face_shim.so",
        )
        face_real_dst = sr / "vendor/bin/hw/android.hardware.biometrics.face-service-real"
        face_bin_dst = sr / "vendor/bin/hw/android.hardware.biometrics.face-service"
        if face_real_src.is_file():
            copy_unlink(face_real_src, face_real_dst, 0o755)
        elif face_bin_dst.is_file() and not face_real_dst.is_file():
            copy_unlink(face_bin_dst, face_real_dst, 0o755)
        copy_unlink(face_launch_src, face_bin_dst, 0o755)
        ensure_config_line(
            vfc,
            r"/(vendor|system/vendor)/bin/hw/android\.hardware\.biometrics\.face-service-real u:object_r:hal_face_default_exec:s0",
            r"/(vendor|system/vendor)/bin/hw/android\.hardware\.biometrics\.face-service-real",
        )
        ensure_config_line(
            vfs,
            "vendor/bin/hw/android.hardware.biometrics.face-service-real 0 2000 0755",
            "vendor/bin/hw/android.hardware.biometrics.face-service-real",
        )
        if face_def_src.is_file() and face_stock_src.is_file():
            copy_unlink(face_stock_src, sr / "vendor/lib64/hw/face.stock.so", 0o644)
            copy_unlink(face_def_src, sr / "vendor/lib64/hw/face.default.so", 0o644)
            ensure_config_line(
                vfc,
                r"/(vendor|system/vendor)/lib64/hw/face\.stock\.so u:object_r:vendor_file:s0",
                r"/(vendor|system/vendor)/lib64/hw/face\.stock\.so",
            )
            ensure_config_line(
                vfs,
                "vendor/lib64/hw/face.stock.so 0 0 0644",
                "vendor/lib64/hw/face.stock.so",
            )
        print("[face] installed face_launcher, libseh_face_shim.so, and Camera2 enrollment bridge")

    engmode_src = work_dir / "lib.engmodejni.samsung.so"
    engmode_dst = pr / "system/system/lib64/lib.engmodejni.samsung.so"
    if engmode_src.is_file() and engmode_dst.parent.is_dir():
        copy_unlink(engmode_src, engmode_dst, 0o644)
        print("[engmode] installed fast-fail lib.engmodejni.samsung.so")

    # Install hyper RC + VINTF XML + vendor_service_contexts
    hyper_rc_src = pvr / "etc/init/hyper-default-sec.rc"
    hyper_xml_src = pvr / "etc/vintf/manifest/hyper-default-sec.xml"
    copy_unlink(hyper_rc_src, sr / "vendor/etc/init/hyper-default-sec.rc", 0o644)
    copy_unlink(hyper_xml_src, sr / "vendor/etc/vintf/manifest/hyper-default-sec.xml", 0o644)
    ensure_config_line(vfc, r"/(vendor|system/vendor)/etc/init/hyper-default-sec\.rc u:object_r:vendor_configs_file:s0", r"/(vendor|system/vendor)/etc/init/hyper-default-sec\.rc")
    ensure_config_line(vfs, "vendor/etc/init/hyper-default-sec.rc 0 0 0644", "vendor/etc/init/hyper-default-sec.rc")
    ensure_config_line(vfc, r"/(vendor|system/vendor)/etc/vintf/manifest/hyper-default-sec\.xml u:object_r:vendor_configs_file:s0", r"/(vendor|system/vendor)/etc/vintf/manifest/hyper-default-sec\.xml")
    ensure_config_line(vfs, "vendor/etc/vintf/manifest/hyper-default-sec.xml 0 0 0644", "vendor/etc/vintf/manifest/hyper-default-sec.xml")
    vsc = sr / "vendor/etc/selinux/vendor_service_contexts"
    if vsc.is_file():
        ensure_config_line(
            vsc,
            "vendor.samsung.hardware.hyper.ISehHyPer/default\tu:object_r:hal_power_service:s0",
            "vendor.samsung.hardware.hyper.ISehHyPer/default",
        )
    print("[health + hyper HAL] installed SM-S948B health & hyper HALs + libcpx.so")

    # 9. Allow hal_health_default -> hal_thermal_service, hal_power_default sys_nice,
    # system_app -> hal_power_service/hal_power_default (for libhypervintf.so in SDHMS),
    # and init/dumpstate -> dumplog_data_file (/data/log) in odm_sepolicy.cil.
    odm_cil = sr / "odm/etc/selinux/odm_sepolicy.cil"
    if odm_cil.is_file():
        cil_text = read_text(odm_cil)
        added = False
        for rule in (
            "(allow hal_health_default hal_health_default_exec (file (execute execute_no_trans)))",
            "(allow hal_face_default hal_face_default_exec (file (execute execute_no_trans)))",
            "(allow hal_fingerprint_default hal_fingerprint_default_exec (file (execute execute_no_trans)))",
            "(allow hal_health_default sysfs_tc_charger_file (file (read open getattr)))",
            "(allow hal_health_default sysfs_tc_charger_file (dir (search read open getattr)))",
            "(allow hal_health_default hal_thermal_service (service_manager (find)))",
            "(allow audioserver_202504 vendor_mtk_audiohal_prop (file (read open getattr map)))",
            "(allow hal_power_default self (capability (sys_nice)))",
            "(allow system_app_202504 hal_power_service (service_manager (find)))",
            "(allow system_app_202504 hal_power_default (binder (call transfer)))",
            "(allow hal_power_default system_app_202504 (binder (transfer)))",
            "(allow system_app_202504 hal_power_default (fd (use)))",
            "(allow hal_power_default system_app_202504 (fifo_file (write)))",
            "(allow hal_power_default system_app_202504 (process (setsched)))",
            "(allow init_202504 dumplog_data_file (dir (ioctl read write getattr lock open watch watch_reads search add_name remove_name)))",
            "(allow init_202504 dumplog_data_file (file (ioctl read write create getattr setattr lock append map unlink rename open watch watch_reads)))",
            "(allow dumpstate_202504 dumplog_data_file (dir (ioctl read write getattr lock open watch watch_reads search add_name remove_name)))",
            "(allow dumpstate_202504 dumplog_data_file (file (ioctl read write create getattr setattr lock append map unlink rename open watch watch_reads)))",
            "(allow vold_202504 self (netlink_socket (create bind connect listen accept read write getattr setattr lock append getopt setopt shutdown)))",
            "(allow platform_app_202504 system_prop (property_service (set)))",
            "(allow system_app_202504 system_prop (property_service (set)))",
            "(allow system_app_202504 radio_prop (property_service (set)))",
            "(allow system_app_202504 radio_prop (file (read getattr map open)))",
            "(allow vold_202504 system_prop (property_service (set)))",
            "(allow vold_202504 dumplog_data_file (dir (search read open getattr)))",
            "(allow rild hal_radio_service (service_manager (add find)))",
            "(allow rild radio_202504 (binder (call transfer)))",
            "(allow radio_202504 rild (binder (call transfer)))",
            "(allow radio_202504 hal_radio_service (service_manager (find)))",
            "(allow hal_fingerprint_default input_device (dir (search read open)))",
            "(allow hal_fingerprint_default input_device (chr_file (read open ioctl)))",
            "(allow hal_fingerprint_default proc (file (write open getattr)))",
            "(allow hal_fingerprint_default proc_fingerprint_status (file (read write open getattr)))",
            "(allow hal_fingerprint_default proc_gesture_function (file (read write open getattr)))",
            "(allow hal_fingerprint_default shell_202504 (unix_stream_socket (connectto)))",
            "(allow system_server_202504 efs_file (dir (search getattr open)))",
            "(allow hal_health_default efs_file (dir (search getattr open)))",
            "(allow radio_202504 efs_file (dir (search getattr open write add_name remove_name)))",
            "(allow radio_202504 efs_file (file (create getattr open read write setattr unlink lock)))",
            "(allow hal_health_default sysfs_pump_express (file (read open getattr)))",
            "(allow ddexe ttyGS_device (chr_file (read write open getattr)))",
            "(allow system_server_202504 dumplog_data_file (dir (search getattr open read)))",
            "(allow system_server_202504 proc_net_tcp_udp (file (read open getattr)))",
            "(allow radio_202504 product_ship_prop (file (read getattr map open)))",
            "(allow radio_202504 vendor_mtk_ims_prop (file (read getattr map open)))",
            "(allow radio_202504 vendor_mtk_wfc_prop (file (read getattr map open)))",
            "(allow radio_202504 vendor_mtk_log_tel_dbg_prop (file (read getattr map open)))",
            "(allow system_app_202504 hal_thermal_default (binder (call)))",
            "(allow heatmap_default sysfs_batteryinfo (dir (search getattr open)))",
            "(allow heatmap_default efs_file (dir (search getattr open)))",
            "(allow ss_conn_daemon sysfs_android_usb (dir (search getattr open)))",
        ):
            if rule not in cil_text:
                cil_text = cil_text.rstrip() + "\n" + rule + "\n"
                added = True
        if added:
            write_text_atomic(odm_cil, cil_text)
            print("[odm_sepolicy.cil] updated hal_health_default / hal_power_default / dumplog rules")

    # 10. Enable stock IFingerprint/default with ISehFingerprint extension shim
    # (libseh_fp_shim.so + fp_launcher) and patch hwcomposer FOD dim layer name.
    fp_xml = sr / "odm/etc/vintf/manifest/fingerprint-default.xml"
    if not fp_xml.is_file():
        write_text_atomic(
            fp_xml,
            '<manifest version="1.0" type="device">\n'
            '    <hal format="aidl">\n'
            '        <name>android.hardware.biometrics.fingerprint</name>\n'
            '        <version>3</version>\n'
            '        <fqname>IFingerprint/default</fqname>\n'
            '    </hal>\n'
            '</manifest>\n',
        )
        print("[fingerprint-default.xml] restored V3 AIDL VINTF entry")
    fp_rc = sr / "odm/etc/init/fingerprint-default.rc"
    if fp_rc.is_file():
        lines = [ln for ln in read_text(fp_rc).splitlines() if ln.strip() != "disabled"]
        write_text_atomic(fp_rc, "\n".join(lines) + "\n")
        print("[fingerprint-default.rc] enabled vendor.fingerprint-default")

    fp_shim_src = work_dir / "libseh_fp_shim.so"
    fp_launch_src = work_dir / "fp_launcher"
    fp_bin_dst = sr / "vendor/bin/hw/android.hardware.biometrics.fingerprint-service"
    fp_real_dst = sr / "vendor/bin/hw/android.hardware.biometrics.fingerprint-service-real"
    if fp_shim_src.is_file() and fp_launch_src.is_file() and fp_bin_dst.is_file():
        copy_unlink(fp_shim_src, sr / "vendor/lib64/libseh_fp_shim.so", 0o644)
        ensure_config_line(
            vfc,
            r"/(vendor|system/vendor)/lib64/libseh_fp_shim\.so u:object_r:vendor_file:s0",
            r"/(vendor|system/vendor)/lib64/libseh_fp_shim\.so",
        )
        ensure_config_line(
            vfs,
            "vendor/lib64/libseh_fp_shim.so 0 0 0644",
            "vendor/lib64/libseh_fp_shim.so",
        )
        if not fp_real_dst.is_file():
            copy_unlink(fp_bin_dst, fp_real_dst, 0o755)
        copy_unlink(fp_launch_src, fp_bin_dst, 0o755)
        ensure_config_line(
            vfc,
            r"/(vendor|system/vendor)/bin/hw/android\.hardware\.biometrics\.fingerprint-service-real u:object_r:hal_fingerprint_default_exec:s0",
            r"/(vendor|system/vendor)/bin/hw/android\.hardware\.biometrics\.fingerprint-service-real",
        )
        ensure_config_line(
            vfs,
            "vendor/bin/hw/android.hardware.biometrics.fingerprint-service-real 0 2000 0755",
            "vendor/bin/hw/android.hardware.biometrics.fingerprint-service-real",
        )
        print("[fingerprint] installed fp_launcher and libseh_fp_shim.so")

    hwc_so = sr / "vendor/lib64/hw/hwcomposer.mtk_common.so"
    if hwc_so.is_file():
        hwc_buf = bytearray(hwc_so.read_bytes())
        hwc_off = 0x51F7F
        hwc_origs = (
            b"OnScreenFingerprintDimLayer\x00",
            b"VRI[FP Maskview\x00",
            b"VRI[FP Maskview\x00intDimLayer\x00",
            b"VRI-Sys2008:com.samsung\x00",
            b"X6871FodHbm\x00",
            b"[BBQ] X6871FodHbm\x00",
        )
        hwc_repl = b"[BBQ] X6871FodHbm\x00"
        if any(hwc_buf[hwc_off : hwc_off + len(o)] == o for o in hwc_origs):
            hwc_buf[hwc_off : hwc_off + 28] = hwc_repl.ljust(28, b"\x00")
            hwc_so.unlink()
            hwc_so.write_bytes(hwc_buf)
            os.chmod(hwc_so, 0o644)
            print("[hwcomposer.mtk_common.so] patched FOD HBM layer @ 0x51F7F -> [BBQ] X6871FodHbm")

    fod_overlay_src = work_dir / "libx6871_fod_overlay.so"
    if fod_overlay_src.is_file():
        copy_unlink(fod_overlay_src, pr / "system/system/lib64/libx6871_fod_overlay.so", 0o644)
        fod_rc = pr / "system/system/etc/init/x6871_fod_overlay.rc"
        write_text_atomic(
            fod_rc,
            "on post-fs-data\n"
            "    mkdir /data/efs 0775 radio system\n"
            "    mkdir /data/efs/imei 0775 radio system\n"
            "    mount none /data/efs /efs bind\n"
            "    restorecon_recursive /data/efs\n"
            "    restorecon_recursive /data/overlays\n"
            "    restorecon_recursive /data/DownFilters\n"
            "    mount none /odm/etc/audio_policy_configuration_a2dp_offload_disabled.xml /vendor/etc/audio_policy_configuration_a2dp_offload_disabled.xml bind\n\n"
            "service x6871_fod_overlay /system/bin/sh -c \"LD_PRELOAD=/system/lib64/libx6871_fod_overlay.so exec /system/bin/sh -c 'while true; do sleep 3600; done'\"\n"
            "    class main\n"
            "    user system\n"
            "    group graphics system\n"
            "    seclabel u:r:shell:s0\n\n"
            "on property:init.svc.zygote=restarting\n"
            "    restart vendor.ril-daemon-mtk\n"
            "    restart x6871_fod_overlay\n\n"
            "on property:init.svc.zygote=stopping\n"
            "    restart vendor.ril-daemon-mtk\n"
            "    restart x6871_fod_overlay\n\n"
            "on property:init.svc.surfaceflinger=restarting\n"
            "    restart x6871_fod_overlay\n\n"
            "service x6871_postboot /system/bin/sh /system/bin/x6871_postboot.sh\n"
            "    class late_start\n"
            "    user root\n"
            "    group root\n"
            "    seclabel u:r:su:s0\n"
            "    disabled\n"
            "    oneshot\n\n"
            "on property:sys.boot_completed=1\n"
            "    setprop knox.kg.state Completed\n"
            "    stop imsd\n"
            "    write /proc/sys/vm/swappiness 20\n"
            "    write /proc/sys/vm/page-cluster 0\n"
            "    write /proc/sys/vm/vfs_cache_pressure 50\n"
            "    write /proc/sys/vm/dirty_writeback_centisecs 3000\n"
            "    write /sys/kernel/tracing/tracing_on 0\n"
            "    write /sys/devices/system/cpu/cpufreq/policy0/sugov_ext/up_rate_limit_us 2000\n"
            "    write /sys/devices/system/cpu/cpufreq/policy0/sugov_ext/down_rate_limit_us 2000\n"
            "    write /sys/devices/system/cpu/cpufreq/policy4/sugov_ext/up_rate_limit_us 4000\n"
            "    write /sys/devices/system/cpu/cpufreq/policy4/sugov_ext/down_rate_limit_us 2000\n"
            "    write /sys/devices/system/cpu/cpufreq/policy7/sugov_ext/up_rate_limit_us 4000\n"
            "    write /sys/devices/system/cpu/cpufreq/policy7/sugov_ext/down_rate_limit_us 2000\n"
            "    start x6871_postboot\n",
        )
        os.chmod(fod_rc, 0o644)
        postboot_sh = pr / "system/system/bin/x6871_postboot.sh"
        write_text_atomic(
            postboot_sh,
            "#!/system/bin/sh\n"
            "mkdir -p /data/DownFilters/Lib /data/DownFilters/Lib64 /data/DownFilters/Res /data/DownFilters/Tex /data/DownFilters/MyFilter\n"
            "mkdir -p /data/overlays/preferences /data/overlays/current_locale_apks /data/overlays/db /data/overlays/wallpapertheme /data/overlays/main_packages /data/overlays/jsonfiles /data/overlays/cached_data /data/overlays/version\n"
            "mkdir -p /data/efs/imei\n"
            "if [ ! -s /data/efs/imei/mps_code.dat ]; then printf 'INS' > /data/efs/imei/mps_code.dat; fi\n"
            "chown 1000:1000 /data/efs/imei /data/efs/imei/mps_code.dat 2>/dev/null || true\n"
            "chmod 0775 /data/efs/imei 2>/dev/null || true\n"
            "chmod 0664 /data/efs/imei/mps_code.dat 2>/dev/null || true\n"
            "chown -R system:system /data/DownFilters /data/overlays 2>/dev/null || true\n"
            "chmod -R 0775 /data/DownFilters /data/overlays 2>/dev/null || true\n"
            "chcon -R u:object_r:radio_data_file:s0 /data/efs/sec_efs/sim_profile.db* 2>/dev/null || true\n"
            "chcon -R u:object_r:system_app_data_file:s0 /data/overlays /data/DownFilters 2>/dev/null || true\n"
            "R=/data/adb/ksu/bin/resetprop\n"
            "if [ -x \"$R\" ]; then\n"
            "  \"$R\" ro.csc.sales_code INS\n"
            "  \"$R\" persist.sys.omc_sales_code INS\n"
            "  \"$R\" persist.sys.ims.last_omcnw_code INS\n"
            "  \"$R\" ro.product.system_dlkm.brand samsung\n"
            "  \"$R\" ro.product.system_dlkm.device m3q\n"
            "  \"$R\" ro.product.system_dlkm.manufacturer samsung\n"
            "  \"$R\" ro.product.system_dlkm.model SM-S948B\n"
            "  \"$R\" ro.product.system_dlkm.name m3qxxx\n"
            "  \"$R\" ro.system_dlkm.build.date \"Thu Dec  3 11:20:13 KST 2026\"\n"
            "  \"$R\" ro.system_dlkm.build.date.utc 1796264413\n"
            "  \"$R\" ro.system_dlkm.build.fingerprint samsung/m3qxxx/m3q:17/CP2A.260605.016/S948BXXS7BZL3:user/release-keys\n"
            "  \"$R\" ro.system_dlkm.build.id CP2A.260605.016\n"
            "  \"$R\" ro.system_dlkm.build.version.incremental S948BXXS7BZL3\n"
            "  \"$R\" ro.system_dlkm.build.version.release 17\n"
            "  \"$R\" ro.system_dlkm.build.version.release_or_codename 17\n"
            "  \"$R\" ro.system_dlkm.build.version.sdk 37\n"
            "  \"$R\" ro.system_dlkm.build.version.sdk_full 37.0\n"
            "fi\n"
            "i=0\n"
            "while [ $i -lt 15 ]; do\n"
            "  dp=$(settings get global device_provisioned 2>/dev/null)\n"
            "  [ -n \"$dp\" ] && [ \"$dp\" != \"null\" ] && break\n"
            "  sleep 1\n"
            "  i=$((i + 1))\n"
            "done\n"
            "pm disable-user --user 0 com.sec.imsservice >/dev/null 2>&1 || true\n"
            "pm unhide com.sec.imsservice >/dev/null 2>&1 || true\n"
            "pm disable-user --user 0 com.samsung.android.networkdiagnostic >/dev/null 2>&1 || true\n"
            "pm hide com.samsung.android.networkdiagnostic >/dev/null 2>&1 || true\n"
            "pm disable com.samsung.android.service.aircommand >/dev/null 2>&1 || true\n"
            "pm disable com.samsung.android.app.factoryaircommandmanager >/dev/null 2>&1 || true\n"
            "pm disable com.samsung.gpuwatchapp >/dev/null 2>&1 || true\n"
            "if [ \"$(getprop persist.sys.usb.config)\" = \"adb\" ]; then setprop persist.sys.usb.config mtp,adb; fi\n"
            "setprop persist.vendor.mtk.volte.enable 1\n"
            "setprop persist.vendor.mtk.vonr.enable 1\n"
            "setprop persist.vendor.radio.volte_state 1\n"
            "setprop persist.radio.is_vonr_enabled_0 true\n"
            "setprop persist.radio.is_vonr_enabled_1 true\n"
            "settings put system voicecall_type 0\n"
            "settings put system voicecall_type2 0\n"
            "settings put global volte_vt_enabled 1\n"
            "echo 3e1 > /proc/gesture_function 2>/dev/null || true\n"
            "echo cc1 > /proc/gesture_function 2>/dev/null || true\n"
            "echo fp1 > /proc/gesture_function 2>/dev/null || true\n"
            "ab=$(settings get global adaptive_battery_management_enabled 2>/dev/null)\n"
            "if [ -z \"$ab\" ] || [ \"$ab\" = \"null\" ]; then settings put global adaptive_battery_management_enabled 1; fi\n"
            "r=$(settings get global ram_expand_size_list 2>/dev/null)\n"
            "if [ -z \"$r\" ] || [ \"$r\" = \"null\" ]; then settings put global ram_expand_size_list 2,4,6,8; settings put global ram_expand_size 8; fi\n"
            "sz=$(settings get global ram_expand_size 2>/dev/null)\n"
            "case \"$sz\" in 2|4|6|8) ;; *) sz=8; settings put global ram_expand_size 8 ;; esac\n"
            "tgt=$((sz * 1073741824))\n"
            "cur=$(cat /sys/block/zram0/disksize 2>/dev/null)\n"
            "if [ -n \"$cur\" ] && [ \"$cur\" != \"$tgt\" ]; then\n"
            "  swapoff /dev/block/zram0 2>/dev/null && echo 1 > /sys/block/zram0/reset && echo lz4 > /sys/block/zram0/comp_algorithm && echo \"$tgt\" > /sys/block/zram0/disksize && mkswap /dev/block/zram0 >/dev/null 2>&1 && swapon /dev/block/zram0 >/dev/null 2>&1 || true\n"
            "fi\n",
        )
        os.chmod(postboot_sh, 0o755)
        pfc = pr / "system/system/etc/selinux/plat_file_contexts"
        sfc = pr / "config/system_file_contexts"
        sfs = pr / "config/system_fs_config"
        ensure_config_line(pfc, r"/system/lib64/libx6871_fod_overlay\.so u:object_r:system_lib_file:s0", r"/system/lib64/libx6871_fod_overlay\.so")
        ensure_config_line(pfc, r"/system/etc/init/x6871_fod_overlay\.rc u:object_r:system_file:s0", r"/system/etc/init/x6871_fod_overlay\.rc")
        ensure_config_line(pfc, r"/system/bin/x6871_postboot\.sh u:object_r:system_file:s0", r"/system/bin/x6871_postboot\.sh")
        ensure_config_line(pfc, r"/data/overlays(/.*)? u:object_r:system_app_data_file:s0", r"/data/overlays(/.*)?")
        ensure_config_line(sfc, r"/system/system/lib64/libx6871_fod_overlay\.so u:object_r:system_lib_file:s0", r"/system/system/lib64/libx6871_fod_overlay\.so")
        ensure_config_line(sfc, r"/system/system/etc/init/x6871_fod_overlay\.rc u:object_r:system_file:s0", r"/system/system/etc/init/x6871_fod_overlay\.rc")
        ensure_config_line(sfc, r"/system/system/bin/x6871_postboot\.sh u:object_r:system_file:s0", r"/system/system/bin/x6871_postboot\.sh")
        ensure_config_line(sfs, "system/system/lib64/libx6871_fod_overlay.so 0 0 0644", "system/system/lib64/libx6871_fod_overlay.so")
        ensure_config_line(sfs, "system/system/etc/init/x6871_fod_overlay.rc 0 0 0644", "system/system/etc/init/x6871_fod_overlay.rc")
        ensure_config_line(sfs, "system/system/bin/x6871_postboot.sh 0 0 0755", "system/system/bin/x6871_postboot.sh")
        print("[fingerprint] installed libx6871_fod_overlay.so + init RC")

    # 10b. Patch services.jar SemUdfpsHelper.getInDisplaySensorArea in-place so "nits" is
    # "FFFFFF" (0xaddb) instead of null/empty (preserves 4-byte ZIP alignment and DEX v041
    # container header checksum, and avoids Color.parseColor("#ff") crash in BiometricSetting).
    svc_jar = pr / "system/system/framework/services.jar"
    if svc_jar.is_file():
        import hashlib as _hl, struct as _st, zlib as _zl
        buf = bytearray(svc_jar.read_bytes())
        if buf[0:4] == b"PK\x03\x04":
            comp, = _st.unpack_from("<H", buf, 8)
            crc_old, csz, usz, nlen, elen = _st.unpack_from("<IIIHH", buf, 14)
            dex_off = 30 + nlen + elen
            if buf[30 : 30 + nlen] == b"classes.dex" and comp == 0 and csz == usz:
                fsz, = _st.unpack_from("<I", buf, dex_off + 32)
                off_br = dex_off + 0x53FEFE
                if buf[off_br : off_br + 4] == b"\x52\x12\xbd\x71":
                    # Replace iget v2, v1, mMaxBrightness with const/4 v2, 0 (0.0f) so
                    # UdfpsMaskWindow does not apply a 93% black dim (0xed000000) over enroll UI.
                    buf[off_br : off_br + 4] = b"\x12\x02\x00\x00"
                off_nits = dex_off + 0x53FF08
                if buf[off_nits : off_nits + 4] == b"\x52\x10\xbe\x71":
                    # Replace iget v0, v1, mNits with const/4 v0, 0 (lightColor=0.0f) so
                    # UdfpsMaskWindow alpha stays 0.0 instead of 0.93.
                    buf[off_nits : off_nits + 4] = b"\x12\x00\x00\x00"
                off = dex_off + 0x53FF20
                if buf[off : off + 4] in (b"\x54\x11\xb0\x71", b"\x1a\x01\x00\x00"):
                    buf[off : off + 4] = b"\x1a\x01\xdb\xad"
                # Patch KnoxGuardSeService + KnoxGuard30Service lock/TA methods so missing
                # Samsung KG 3.0 AIDL/TA never triggers error 8135 device lock on Setup Wizard.
                kg_patches = [
                    (0xc18788,  b"\x08\x01\x23\x00",                 b"\x12\x00\x0f\x00"),
                    (0xc194f0,  b"\x6e\x20\xe0\x45\x54\x00",         b"\x12\x00\x0f\x00\x00\x00"),
                    (0x123a7ac, b"\x62\x00\x40\x8c",                 b"\x0e\x00\x00\x00"),
                    (0x123af48, b"\x1b\x00\x32\x7f\x02\x00",         b"\x0e\x00\x00\x00\x00\x00"),
                    (0x123b1bc, b"\x62\x00\x49\x8c",                 b"\x0e\x00\x00\x00"),
                    (0x123b228, b"\x62\x00\x49\x8c",                 b"\x0e\x00\x00\x00"),
                    (0x123a828, b"\x71\x00\xd9\xd3\x00\x00",         b"\x0e\x00\x00\x00\x00\x00"),
                    (0x12dea94, b"\x62\x01\x40\x8c",                 b"\x12\x00\x0f\x00"),
                    (0x12394f8, b"\x62\x00\x40\x8c",                 b"\x12\x00\x0f\x00"),
                    (0x12398b8, b"\x12\x00\x6e\x20\xf8\xd3\x01\x00", b"\x12\x00\x0f\x00\x00\x00\x00\x00"),
                    (0x12398d4, b"\x60\x01\x1a\x8c",                 b"\x12\x00\x0f\x00"),
                    (0x123f258, b"\x1a\x00\xb2\xd4",                 b"\x12\x00\x0f\x00"),
                    (0x123f830, b"\x1a\x00\xb2\xd4",                 b"\x12\x00\x0f\x00"),
                    (0x124151c, b"\x1a\x00\xb2\xd4",                 b"\x0e\x00\x00\x00"),
                    (0x1241540, b"\x1a\x00\xb2\xd4",                 b"\x0e\x00\x00\x00"),
                    (0x12410d0, b"\x1a\x01\xb2\xd4",                 b"\x0e\x00\x00\x00"),
                    (0x123f638, b"\x62\x01\xf3\x8c",                 b"\x12\x00\x0f\x00"),
                    (0x123f7c4, b"\x62\x00\xf3\x8c",                 b"\x12\x00\x0f\x00"),
                    (0x123fce0, b"\x1a\x01\xb2\xd4",                 b"\x12\x00\x0f\x00"),
                    (0x123fd04, b"\x1a\x00\xb2\xd4",                 b"\x12\x00\x0f\x00"),
                ]
                kg_patched = 0
                for kg_off, kg_orig, kg_rep in kg_patches:
                    abs_kg = dex_off + kg_off
                    if buf[abs_kg : abs_kg + len(kg_orig)] == kg_orig:
                        buf[abs_kg : abs_kg + len(kg_rep)] = kg_rep
                        kg_patched += 1
                sec_pos = 0
                while sec_pos < usz and buf[dex_off + sec_pos : dex_off + sec_pos + 4] == b"dex\n":
                    s_fsz, = _st.unpack_from("<I", buf, dex_off + sec_pos + 32)
                    buf[dex_off + sec_pos + 12 : dex_off + sec_pos + 32] = _hl.sha1(buf[dex_off + sec_pos + 32 : dex_off + sec_pos + s_fsz]).digest()
                    _st.pack_into("<I", buf, dex_off + sec_pos + 8, _zl.adler32(buf[dex_off + sec_pos + 12 : dex_off + sec_pos + s_fsz]) & 0xFFFFFFFF)
                    sec_pos += s_fsz
                crc_new = _zl.crc32(buf[dex_off : dex_off + usz]) & 0xFFFFFFFF
                _st.pack_into("<I", buf, 14, crc_new)
                eocd = buf.rfind(b"PK\x05\x06")
                cd_off, = _st.unpack_from("<I", buf, eocd + 16)
                if buf[cd_off : cd_off + 4] == b"PK\x01\x02" and _st.unpack_from("<I", buf, cd_off + 16)[0] == crc_old:
                    _st.pack_into("<I", buf, cd_off + 16, crc_new)
                    svc_jar.unlink()
                    svc_jar.write_bytes(buf)
                    os.chmod(svc_jar, 0o644)
                    for oat_name in (
                        "services.art", "services.art.fsv_meta",
                        "services.odex", "services.odex.fsv_meta",
                        "services.vdex", "services.vdex.fsv_meta",
                    ):
                        oat_p = pr / "system/system/framework/oat/arm64" / oat_name
                        if oat_p.exists():
                            oat_p.unlink()
                    print(f"[services.jar] patched SemUdfpsHelper + KnoxGuard ({kg_patched}/16) + cleared stale oat/services.*")

    # 10c. Disable Samsung bootchecker (rescueparty_by_bootchecker R2) so soft reboots
    # and live framework/HAL tests do not reboot DSU back to stock.
    bc_rc = pr / "system/system/etc/init/bootchecker.rc"
    if bc_rc.is_file():
        bc_lines = []
        for l in read_text(bc_rc).splitlines():
            s = l.strip()
            if s in ("restart bootchecker", "start bootchecker-bootc"):
                bc_lines.append("# " + l)
                continue
            bc_lines.append(l)
            if s.startswith("service bootchecker ") or s.startswith("service bootchecker-bootc "):
                bc_lines.append("    disabled")
        write_text_atomic(bc_rc, "\n".join(bc_lines) + "\n")
        print("[bootchecker.rc] disabled bootchecker and bootchecker-bootc")

    # 10d. Patch SecSettings.apk classes2.dex in-place: NOP out writeLogpersistOption(null, true)
    # in AbstractLogpersistPreferenceController.-$$Nest$monLogdSizeSettingUpdate (0x3b0a12)
    # so SystemPropPoker.poke() does not trigger an infinite DevelopmentSettings update loop.
    sec_apk = pr / "system/system/priv-app/SecSettings/SecSettings.apk"
    if sec_apk.is_file():
        import hashlib as _hl, struct as _st, zlib as _zl
        sbuf = bytearray(sec_apk.read_bytes())
        sidx = sbuf.find(b"PK\x03\x04")
        while sidx != -1:
            comp, = _st.unpack_from("<H", sbuf, sidx + 8)
            crc_old, csz, usz, nlen, elen = _st.unpack_from("<IIIHH", sbuf, sidx + 14)
            if sbuf[sidx + 30 : sidx + 30 + nlen] == b"classes2.dex" and comp == 0 and csz == usz:
                dex_off = sidx + 30 + nlen + elen
                fsz, = _st.unpack_from("<I", sbuf, dex_off + 32)
                off = dex_off + 0x3B0A12
                if sbuf[off : off + 6] == b"\x6e\x30\xaf\xa8\x43\x01":
                    sbuf[off : off + 6] = b"\x00" * 6
                    sbuf[dex_off + 12 : dex_off + 32] = _hl.sha1(sbuf[dex_off + 32 : dex_off + fsz]).digest()
                    _st.pack_into("<I", sbuf, dex_off + 8, _zl.adler32(sbuf[dex_off + 12 : dex_off + fsz]) & 0xFFFFFFFF)
                    crc_new = _zl.crc32(sbuf[dex_off : dex_off + usz]) & 0xFFFFFFFF
                    _st.pack_into("<I", sbuf, sidx + 14, crc_new)
                    eocd = sbuf.rfind(b"PK\x05\x06")
                    cd_off, = _st.unpack_from("<I", sbuf, eocd + 16)
                    pos = cd_off
                    while pos < eocd and sbuf[pos : pos + 4] == b"PK\x01\x02":
                        cnlen, celen, cclen = _st.unpack_from("<HHH", sbuf, pos + 28)
                        if sbuf[pos + 46 : pos + 46 + cnlen] == b"classes2.dex":
                            _st.pack_into("<I", sbuf, pos + 16, crc_new)
                            break
                        pos += 46 + cnlen + celen + cclen
                    sec_apk.unlink()
                    sec_apk.write_bytes(sbuf)
                    os.chmod(sec_apk, 0o644)
                    sec_oat_dir = pr / "system/system/priv-app/SecSettings/oat/arm64"
                    if sec_oat_dir.is_dir():
                        for oat_p in sec_oat_dir.iterdir():
                            if oat_p.is_file():
                                oat_p.unlink()
                    print("[SecSettings.apk] patched AbstractLogpersistPreferenceController in-place + cleared stale oat")
                break
            sidx = sbuf.find(b"PK\x03\x04", sidx + 30 + nlen + elen + csz)

    # 11. Disable fabric_crypto (SIGABRT: Not found Fkeymaster service).
    fab_rc = pr / "system/system/etc/init/fabric_crypto.rc"
    if fab_rc.is_file():
        lines = read_text(fab_rc).splitlines()
        if "    disabled" not in lines:
            out = []
            for line in lines:
                out.append(line)
                if line.startswith("service fabric_crypto "):
                    out.append("    disabled")
            write_text_atomic(fab_rc, "\n".join(out) + "\n")
            print("[fabric_crypto.rc] added disabled")

    # 12. Allow system_server to set vendor.wifi.dualconcurrent.interface
    # (already mapped to wifi_log_prop in system_ext_property_contexts:745).
    vpc = sr / "vendor/etc/selinux/vendor_property_contexts"
    if vpc.is_file():
        vpc_lines = read_text(vpc).splitlines()
        cleaned = [l for l in vpc_lines if not l.strip().startswith("vendor.wifi.dualconcurrent.interface")]
        if len(cleaned) != len(vpc_lines):
            write_text_atomic(vpc, "\n".join(cleaned) + "\n")
            print("[vendor_property_contexts] removed duplicate vendor.wifi.dualconcurrent.interface")
    if odm_cil.is_file():
        cil_lines = [l for l in read_text(odm_cil).splitlines() if "vendor_sem_wifi_prop" not in l]
        wifi_rules = [
            "(allow system_server wifi_log_prop (property_service (set)))",
            "(allow system_server wifi_log_prop (file (read getattr map open)))",
            "(allow system_app logpersistd_logging_prop (property_service (set)))",
            "(allow system_app logpersistd_logging_prop (file (read getattr map open)))",
            "(allow bluetooth product_ship_prop (file (read getattr map open)))",
            "(allow system_server product_ship_prop (file (read getattr map open)))",
        ]
        for r in wifi_rules:
            if r not in cil_lines:
                cil_lines.append(r)
        write_text_atomic(odm_cil, "\n".join(cil_lines) + "\n")
        print("[odm_sepolicy.cil] allowed system_server -> wifi_log_prop set/read")

    # 13. Create /data/overlays/preferences and /data/log/summary in init.rc,
    # and restorecon_recursive /data/log so existing userdata_gsi relabels to dumplog_data_file.
    init_rc = pr / "system/system/etc/init/hw/init.rc"
    if init_rc.is_file():
        lines = read_text(init_rc).splitlines()
        has_ov = any(l.strip().startswith("mkdir /data/overlays/preferences ") for l in lines)
        has_log = any(l.strip().startswith("mkdir /data/log/summary ") for l in lines)
        has_rc = any(l.strip() == "restorecon_recursive /data/log" for l in lines)
        has_sfc = any("settings put system super_fast_charging 1" in l for l in lines)
        out = []
        changed = False
        for line in lines:
            if line.strip().startswith("mkdir /data/overlays "):
                out.append("    mkdir /data/overlays 0775 system system")
                if line.strip() != "mkdir /data/overlays 0775 system system":
                    changed = True
                if not has_ov:
                    out.append("    mkdir /data/overlays/preferences 0775 system system")
                    changed = True
                continue
            out.append(line)
            if not has_log and line.strip().startswith("mkdir /data/log "):
                out.append("    mkdir /data/log/summary 0775 system log")
                changed = True
            if not has_rc and line.strip().startswith("mkdir /data/log/panel_screenshot_log "):
                out.append("    restorecon_recursive /data/log")
                changed = True
            if line.strip() == "on post-fs-data":
                if not any(l.strip().startswith("mkdir /data/DownFilters ") for l in lines):
                    out.append("    mkdir /data/DownFilters 0777 system system")
                    out.append("    mkdir /data/DownFilters/MyFilter 0777 system system")
                    out.append("    restorecon_recursive /data/DownFilters")
                    out.append("    exec - root root -- /system/bin/restorecon -RF /data/DownFilters")
                    changed = True
                if not any(l.strip().startswith("mkdir /efs/imei ") for l in lines):
                    out.append("    mkdir /efs/imei 0775 radio system")
                    out.append("    write /efs/imei/mps_code.dat EUX")
                    out.append("    chown radio system /efs/imei/mps_code.dat")
                    out.append("    chmod 0664 /efs/imei/mps_code.dat")
                    changed = True
            if line.strip() == "on property:sys.boot_completed=1":
                if not any("ril.halservice.registered.slot1" in l for l in lines):
                    out.append("    setprop ril.halservice.registered.slot1 true")
                    out.append("    setprop ril.halservice.registered.slot2 true")
                    changed = True
                if not has_sfc:
                    out.append("    exec_background - system system -- /system/bin/settings put system super_fast_charging 1")
                    changed = True
        if changed:
            write_text_atomic(init_rc, "\n".join(out) + "\n")
            print("[init.rc] added /data/overlays/preferences, /data/log/summary, restorecon_recursive /data/log, wm density 480")

    # 14. Copy SM-S948B vendor/etc/{passwd,group} so Samsung 5000..5999 vendor_* UIDs
    # resolve in getpwuid() and selinux_android_setcontext() (stops scpm/sdhms RescueParty).
    for name in ("passwd", "group"):
        src_pg = pvr / "etc" / name
        dst_pg = sr / "vendor/etc" / name
        if src_pg.is_file():
            copy_unlink(src_pg, dst_pg, 0o644)
            ensure_config_line(vfc, rf"/(vendor|system/vendor)/etc/{name} u:object_r:vendor_configs_file:s0", rf"/(vendor|system/vendor)/etc/{name}")
            ensure_config_line(vfs, f"vendor/etc/{name} 0 0 0644", f"vendor/etc/{name}")
    print("[vendor/etc/passwd+group] installed SM-S948B Samsung vendor_* UID/GID tables")

    # 15. Install OneUI Dolby Atmos AIDL effect (libswdapaidl.so + libprofileparamstorage.so)
    # and register <library name="dap"> + <effect name="dap"> in vendor/odm audio_effects configs.
    oneui_dap = pvr / "lib64/soundfx/libswdapaidl.so"
    oneui_pps = pvr / "lib64/libprofileparamstorage.so"
    if oneui_dap.is_file() and oneui_pps.is_file():
        copy_unlink(oneui_dap, sr / "vendor/lib64/soundfx/libswdapaidl.so", 0o644)
        copy_unlink(oneui_pps, sr / "vendor/lib64/libprofileparamstorage.so", 0o644)
        ensure_config_line(vfc, r"/(vendor|system/vendor)/lib64/libprofileparamstorage\.so u:object_r:same_process_hal_file:s0", r"/(vendor|system/vendor)/lib64/libprofileparamstorage\.so")
        ensure_config_line(vfs, "vendor/lib64/libprofileparamstorage.so 0 0 0644", "vendor/lib64/libprofileparamstorage.so")
        print("[dolby] installed OneUI libswdapaidl.so + libprofileparamstorage.so into vendor/lib64")

    def _enable_dap_in_effects_xml(xml_path: Path) -> bool:
        if not xml_path.is_file():
            return False
        txt = read_text(xml_path)
        new_txt = txt
        dap_effect_tag = '<effect name="dap" library="dap" uuid="6ab06da4-c516-4611-8166-452799218539" type="46d279d9-9be7-453d-9d7c-ef937f675587"/>'
        if 'name="dap"' not in new_txt:
            new_txt = new_txt.replace(
                "<!-- DOLBY ADD LIBRARY: don't remove it -->",
                '<library name="dap" path="libswdapaidl.so"/>',
            ).replace(
                "<!-- DOLBY ADD UUID: don't remove it -->",
                dap_effect_tag,
            )
            if 'name="dap"' not in new_txt:
                new_txt = new_txt.replace(
                    "</libraries>",
                    '        <library name="dap" path="libswdapaidl.so"/>\n    </libraries>',
                    1,
                ).replace(
                    "</effects>",
                    f'        {dap_effect_tag}\n    </effects>',
                    1,
                )
        elif '<effect name="dap" library="dap" uuid="6ab06da4-c516-4611-8166-452799218539"/>' in new_txt:
            new_txt = new_txt.replace(
                '<effect name="dap" library="dap" uuid="6ab06da4-c516-4611-8166-452799218539"/>',
                dap_effect_tag,
            )
        if new_txt != txt:
            write_text_atomic(xml_path, new_txt)
            return True
        return False

    _enable_dap_in_effects_xml(sr / "vendor/etc/audio_effects_config.xml")
    _enable_dap_in_effects_xml(sr / "odm/etc/vconfig/audio/audio_effects_config.xml")

    ae_src = sr / "vendor/etc/audio_effects.xml"
    ae_dst = sr / "vendor/etc/audio_effects_sec.xml"
    if ae_src.is_file():
        copy_unlink(ae_src, ae_dst, 0o644)
        _enable_dap_in_effects_xml(ae_dst)
        ensure_config_line(vfc, r"/(vendor|system/vendor)/etc/audio_effects_sec\.xml u:object_r:vendor_configs_file:s0", r"/(vendor|system/vendor)/etc/audio_effects_sec\.xml")
        ensure_config_line(vfs, "vendor/etc/audio_effects_sec.xml 0 0 0644", "vendor/etc/audio_effects_sec.xml")
        print("[audio_effects_sec.xml] built from stock audio_effects.xml with OneUI dap effect")

    # 16. Install SM-S948B /vendor/etc/hyper/*.json and give NPUMaxFreq (0x50001002)
    # static "Values" instead of missing Qualcomm /sys/class/npu_state/state_list
    # so SDHMS SiopExpression does not NPE and trigger RescueParty WARM_REBOOT.
    import json
    hyper_dir_src = pvr / "etc/hyper"
    hyper_dir_dst = sr / "vendor/etc/hyper"
    if hyper_dir_src.is_dir():
        hyper_dir_dst.mkdir(parents=True, exist_ok=True)
        ensure_config_line(vfc, r"/(vendor|system/vendor)/etc/hyper(/.*)? u:object_r:vendor_configs_file:s0", r"/(vendor|system/vendor)/etc/hyper(/.*)?")
        ensure_config_line(vfs, "vendor/etc/hyper 0 0 0755", "vendor/etc/hyper")
        for jf in ("config_chipset.json", "config_hyper_permission.json", "config_vendor.json"):
            src_j = hyper_dir_src / jf
            dst_j = hyper_dir_dst / jf
            if src_j.is_file():
                copy_unlink(src_j, dst_j, 0o644)
                ensure_config_line(vfs, f"vendor/etc/hyper/{jf} 0 0 0644", f"vendor/etc/hyper/{jf}")
        hyper_tables = {
            "npu_state_list": "0\n1\n2\n3\n4\n5\n6\n7\n",
            "cpu_freq_table": (
                "4742400\n3513600\n3398400\n3100000\n3000000\n2880000\n2850000\n2750000\n"
                "2668800\n2650000\n2550000\n2450000\n2438400\n2350000\n2300000\n2250000\n"
                "2227200\n2200000\n2150000\n2112000\n2100000\n2050000\n2000000\n1996800\n"
                "1958400\n1900000\n1862400\n1800000\n1747200\n1728000\n1700000\n1632000\n"
                "1612800\n1600000\n1500000\n1497600\n1400000\n1300000\n1267200\n1200000\n"
                "1100000\n1000000\n900001\n900000\n883200\n800000\n700000\n600000\n585600\n"
                "537600\n500000\n400000\n300000\n200000\n"
            ),
            "gpu_freq_table": "1050\n950\n902\n880\n800\n610\n578\n500\n430\n422\n377\n350\n160\n",
            "ddr_freq_table": "2092000\n1555000\n6400\n5500\n4266\n3200\n2667\n2133\n1866\n800\n",
        }
        for tname, tcontent in hyper_tables.items():
            tp = hyper_dir_dst / tname
            write_text_atomic(tp, tcontent)
            os.chmod(tp, 0o644)
            ensure_config_line(vfs, f"vendor/etc/hyper/{tname} 0 0 0644", f"vendor/etc/hyper/{tname}")

        hyper_res_map = {
            "CPULittleMinFreq": ("/sys/devices/system/cpu/cpufreq/policy0/scaling_available_frequencies", "450000"),
            "CPULittleMaxFreq": ("/sys/devices/system/cpu/cpufreq/policy0/scaling_available_frequencies", "2000000"),
            "CPUBigMinFreq": ("/vendor/etc/hyper/cpu_freq_table", "200000"),
            "CPUBigMaxFreq": ("/vendor/etc/hyper/cpu_freq_table", "3000000"),
            "CPUPrimeMinFreq": ("/vendor/etc/hyper/cpu_freq_table", "500000"),
            "CPUPrimeMaxFreq": ("/vendor/etc/hyper/cpu_freq_table", "3100000"),
            "CPUMinFreq": ("/vendor/etc/hyper/cpu_freq_table", "200000"),
            "CPUMaxFreq": ("/vendor/etc/hyper/cpu_freq_table", "3000000"),
            "OverLimit": ("/vendor/etc/hyper/cpu_freq_table", "3000000"),
            "GPUMinFreq": ("/vendor/etc/hyper/gpu_freq_table", "350"),
            "GPUMaxFreq": ("/vendor/etc/hyper/gpu_freq_table", "950"),
            "DDRMinFreq": ("/vendor/etc/hyper/ddr_freq_table", "800"),
            "DDRMinFreqLow": ("/vendor/etc/hyper/ddr_freq_table", "800"),
            "DDRMaxFreq": ("/vendor/etc/hyper/ddr_freq_table", "6400"),
            "NPUMaxFreq": ("/vendor/etc/hyper/npu_state_list", "0"),
        }
        for jname in ("config_vendor.json", "config_chipset.json"):
            jp = hyper_dir_dst / jname
            if not jp.is_file():
                continue
            jd = json.loads(read_text(jp))
            for res in jd.get("Resources", []):
                rname = res.get("Name")
                if rname in hyper_res_map:
                    ftp, dv = hyper_res_map[rname]
                    res.pop("Values", None)
                    res.pop("Formula", None)
                    if "ID" in res or "Handler" in res:
                        res["Handler"] = "sysfs"
                        res["BoostPath"] = "/dev/null"
                        res["DefaultValue"] = dv
                    res["FreqTablePath"] = ftp
                elif res.get("Handler") == "qc":
                    res["Handler"] = "sysfs"
                    res["BoostPath"] = "/dev/null"
                    if not res.get("DefaultValue"):
                        res["DefaultValue"] = "0"
            write_text_atomic(jp, json.dumps(jd, indent=2) + "\n")
        print("[/vendor/etc/hyper] installed SM-S948B hyper configs with MT6895 CPU/GPU/DDR/NPU tables")

    # 17. Remove /data/log(/.*)? from stock vendor_file_contexts so it does not
    # override system_ext_file_contexts (dumplog_data_file) and crash dumpstate
    # with Permission denied ["/data/log"]. Also mirror health/hyper exec labels.
    runtime_vfc = sr / "vendor/etc/selinux/vendor_file_contexts"
    if runtime_vfc.is_file():
        rvfc_lines = [
            l for l in read_text(runtime_vfc).splitlines()
            if not l.strip().startswith("/data/log(/.*)?")
        ]
        write_text_atomic(runtime_vfc, "\n".join(rvfc_lines) + "\n")
        ensure_config_line(
            runtime_vfc,
            r"/(vendor|system/vendor)/bin/hw/vendor\.samsung\.hardware\.health-service u:object_r:hal_health_default_exec:s0",
            r"/(vendor|system/vendor)/bin/hw/vendor\.samsung\.hardware\.health-service",
        )
        ensure_config_line(
            runtime_vfc,
            r"/(vendor|system/vendor)/bin/hw/vendor\.samsung\.hardware\.hyper-service u:object_r:hal_power_default_exec:s0",
            r"/(vendor|system/vendor)/bin/hw/vendor\.samsung\.hardware\.hyper-service",
        )
        ensure_config_line(
            runtime_vfc,
            r"/(vendor|system/vendor)/lib64/libseh_health_shim\.so u:object_r:vendor_file:s0",
            r"/(vendor|system/vendor)/lib64/libseh_health_shim\.so",
        )
        ensure_config_line(
            runtime_vfc,
            r"/(vendor|system/vendor)/bin/hw/health_launcher u:object_r:hal_health_default_exec:s0",
            r"/(vendor|system/vendor)/bin/hw/health_launcher",
        )
        print("[vendor_file_contexts] removed /data/log override and added health/hyper/shim labels")

    # 18. (X6871OneUI9PowerOverlay.apk is built and registered in system_ext/overlay below)

    # 19. Dual-speaker + PD_HV (SFC) floating_feature, 48kHz audio_policy, Dolby dax-default, c2.android.hevc limits
    ff = pr / "system/system/etc/floating_feature.xml"
    if ff.is_file():
        ff_txt = read_text(ff)
        ff_new = ff_txt.replace(
            "<SEC_FLOATING_FEATURE_AUDIO_NUMBER_OF_SPEAKER>1</SEC_FLOATING_FEATURE_AUDIO_NUMBER_OF_SPEAKER>",
            "<SEC_FLOATING_FEATURE_AUDIO_NUMBER_OF_SPEAKER>2</SEC_FLOATING_FEATURE_AUDIO_NUMBER_OF_SPEAKER>",
        ).replace(
            "<SEC_FLOATING_FEATURE_LCD_CONFIG_HFR_MODE>4</SEC_FLOATING_FEATURE_LCD_CONFIG_HFR_MODE>",
            "<SEC_FLOATING_FEATURE_LCD_CONFIG_HFR_MODE>1</SEC_FLOATING_FEATURE_LCD_CONFIG_HFR_MODE>",
        ).replace(
            "<SEC_FLOATING_FEATURE_LCD_CONFIG_HFR_SUPPORTED_REFRESH_RATE>1,60,120</SEC_FLOATING_FEATURE_LCD_CONFIG_HFR_SUPPORTED_REFRESH_RATE>",
            "<SEC_FLOATING_FEATURE_LCD_CONFIG_HFR_SUPPORTED_REFRESH_RATE>60,120</SEC_FLOATING_FEATURE_LCD_CONFIG_HFR_SUPPORTED_REFRESH_RATE>",
        ).replace(
            "<SEC_FLOATING_FEATURE_LCD_SUPPORT_MDNIE_HW>TRUE</SEC_FLOATING_FEATURE_LCD_SUPPORT_MDNIE_HW>",
            "<SEC_FLOATING_FEATURE_LCD_SUPPORT_MDNIE_HW>FALSE</SEC_FLOATING_FEATURE_LCD_SUPPORT_MDNIE_HW>",
        ).replace(
            "<SEC_FLOATING_FEATURE_BIOAUTH_CONFIG_FINGERPRINT_FEATURES>ultrasonic_display_phone</SEC_FLOATING_FEATURE_BIOAUTH_CONFIG_FINGERPRINT_FEATURES>",
            "<SEC_FLOATING_FEATURE_BIOAUTH_CONFIG_FINGERPRINT_FEATURES>optical_display_phone</SEC_FLOATING_FEATURE_BIOAUTH_CONFIG_FINGERPRINT_FEATURES>",
        )
        if "SEC_FLOATING_FEATURE_BATTERY_SUPPORT_PD_HV" not in ff_new:
            ff_new = ff_new.replace(
                "<SEC_FLOATING_FEATURE_BATTERY_SUPPORT_HV>TRUE</SEC_FLOATING_FEATURE_BATTERY_SUPPORT_HV>",
                "<SEC_FLOATING_FEATURE_BATTERY_SUPPORT_HV>TRUE</SEC_FLOATING_FEATURE_BATTERY_SUPPORT_HV>\n"
                "    <SEC_FLOATING_FEATURE_BATTERY_SUPPORT_PD_HV>TRUE</SEC_FLOATING_FEATURE_BATTERY_SUPPORT_PD_HV>",
            )
        for _wl_tag in (
            "SEC_FLOATING_FEATURE_BATTERY_SUPPORT_WIRELESS_HV",
            "SEC_FLOATING_FEATURE_BATTERY_SUPPORT_WIRELESS_NIGHT_MODE",
            "SEC_FLOATING_FEATURE_BATTERY_SUPPORT_WIRELESS_TX",
        ):
            ff_new = ff_new.replace(f"<{_wl_tag}>TRUE</{_wl_tag}>", f"<{_wl_tag}>FALSE</{_wl_tag}>")
        if ff_new != ff_txt:
            write_text_atomic(ff, ff_new)
            print("[floating_feature.xml] set AUDIO_NUMBER_OF_SPEAKER=2, PD_HV=TRUE, and disabled wireless charging")

    odm_adev = sr / "odm/etc/vconfig/audio/audio_device.xml"
    ven_adev = sr / "vendor/etc/audio_device.xml"
    if odm_adev.is_file():
        ad_txt = read_text(odm_adev)
        ad_new = ad_txt.replace(
            '<path name="dual_speaker_output" value="turnon">\n'
            '            <kctl name="DAC In Mux" value="Normal Path" />\n'
            '            <kctl name="LOL Mux" value="Playback" />\n'
            '            <kctl name="RCV Mux" value="Playback_R_DAC" />\n'
            '        </path>',
            '<path name="dual_speaker_output" value="turnon">\n'
            '            <kctl name="DAC In Mux" value="Normal Path" />\n'
            '            <kctl name="LOL Mux" value="Playback" />\n'
            '            <kctl name="RCV Mux" value="Playback_R_DAC" />\n'
            '            <kctl name="Ext_Speaker_Amp Switch" value="1" />\n'
            '            <kctl name="FSM_Amp_Switch" value="1" />\n'
            '        </path>',
        ).replace(
            '<path name="dual_speaker_output" value="turnoff">\n'
            '            <kctl name="LOL Mux" value="Open" />\n'
            '            <kctl name="RCV Mux" value="Open" />\n'
            '        </path>',
            '<path name="dual_speaker_output" value="turnoff">\n'
            '            <kctl name="LOL Mux" value="Open" />\n'
            '            <kctl name="RCV Mux" value="Open" />\n'
            '            <kctl name="Ext_Speaker_Amp Switch" value="0" />\n'
            '            <kctl name="FSM_Amp_Switch" value="0" />\n'
            '        </path>',
        ).replace(
            '<path name="speaker_output" value="turnon">\n'
            '            <kctl name="DAC In Mux" value="Normal Path" />\n'
            '            <kctl name="LOL Mux" value="Playback" />\n'
            '        </path>',
            '<path name="speaker_output" value="turnon">\n'
            '            <kctl name="DAC In Mux" value="Normal Path" />\n'
            '            <kctl name="LOL Mux" value="Playback" />\n'
            '            <kctl name="Ext_Speaker_Amp Switch" value="1" />\n'
            '            <kctl name="FSM_Amp_Switch" value="1" />\n'
            '        </path>',
        ).replace(
            '<path name="speaker_output" value="turnoff">\n'
            '            <kctl name="LOL Mux" value="Open" />\n'
            '        </path>',
            '<path name="speaker_output" value="turnoff">\n'
            '            <kctl name="LOL Mux" value="Open" />\n'
            '            <kctl name="Ext_Speaker_Amp Switch" value="0" />\n'
            '            <kctl name="FSM_Amp_Switch" value="0" />\n'
            '        </path>',
        ).replace(
            '<path name="receiver_output" value="turnon">\n'
            '            <kctl name="DAC In Mux" value="Normal Path" />\n'
            '            <kctl name="RCV Mux" value="Playback_R_DAC" />\n'
            '        </path>',
            '<path name="receiver_output" value="turnon">\n'
            '            <kctl name="DAC In Mux" value="Normal Path" />\n'
            '            <kctl name="RCV Mux" value="Playback_R_DAC" />\n'
            '            <kctl name="Ext_Speaker_Amp Switch" value="1" />\n'
            '            <kctl name="FSM_Amp_Switch" value="1" />\n'
            '        </path>',
        ).replace(
            '<path name="receiver_output" value="turnoff">\n'
            '            <kctl name="RCV Mux" value="Open" />\n'
            '        </path>',
            '<path name="receiver_output" value="turnoff">\n'
            '            <kctl name="RCV Mux" value="Open" />\n'
            '            <kctl name="Ext_Speaker_Amp Switch" value="0" />\n'
            '            <kctl name="FSM_Amp_Switch" value="0" />\n'
            '        </path>',
        )
        if ad_new != ad_txt:
            write_text_atomic(odm_adev, ad_new)
        if ven_adev.is_file():
            copy_unlink(odm_adev, ven_adev, 0o644)
        print("[audio_device.xml] enabled Ext_Speaker_Amp + FSM_Amp in dual_speaker_output/speaker_output/receiver_output")

    # Boost MTK speaker + call analog/digital gain tables for X6871 FS1599N dual PA + earpiece PA
    for ap_dir in (sr / "odm/etc/vconfig/audio/audio_param", sr / "vendor/etc/audio_param"):
        if not ap_dir.is_dir():
            continue
        pva = ap_dir / "PlaybackVolAna_AudioParam.xml"
        if pva.is_file():
            t = read_text(pva)
            nt = t.replace('<Param name="speaker_pga" value="10"/>', '<Param name="speaker_pga" value="0"/>')
            if nt != t:
                write_text_atomic(pva, nt)
        sv = ap_dir / "SpeechVol_AudioParam.xml"
        if sv.is_file():
            t = read_text(sv)
            nt = re.sub(
                r'(<ParamUnit param_id="0">.*?<Param name="dl_gain" value=")[^"]+("/>)',
                r'\g<1>48,45,41,37,33,29,25,22,18,15,12,9,6,3,0\g<2>',
                t,
                count=1,
                flags=re.DOTALL,
            )
            if nt != t:
                write_text_atomic(sv, nt)
        vgm = ap_dir / "VolumeGainMap_AudioParam.xml"
        if vgm.is_file():
            t = read_text(vgm)
            def _fix_vgm_pid(gain_db: int):
                def _fn(m: re.Match) -> str:
                    blk = m.group(1)
                    blk = re.sub(
                        r'(<Param name="dl_analog_gain" value=")[^"]+("/>)',
                        lambda x: x.group(1) + ",".join([str(gain_db)] * 41) + x.group(2),
                        blk,
                    )
                    blk = re.sub(
                        r'(<Param name="dl_total_gain" value=")[^"]+("/>)',
                        lambda x: x.group(1) + ",".join(f"{gain_db - i}.000000" for i in range(41)) + x.group(2),
                        blk,
                    )
                    return blk
                return _fn
            nt = re.sub(r'(<ParamUnit param_id="3">.*?</ParamUnit>)', _fix_vgm_pid(5), t, flags=re.DOTALL)
            nt = re.sub(r'(<ParamUnit param_id="7">.*?</ParamUnit>)', _fix_vgm_pid(8), nt, flags=re.DOTALL)
            if nt != t:
                write_text_atomic(vgm, nt)
    print("[audio_param] set SPK_LO (+5dB) and RCV call gain (+8dB) + SpeechVol RCV dl_gain")

    for apc_path in (
        sr / "odm/etc/audio_policy_configuration_a2dp_offload_disabled.xml",
        sr / "vendor/etc/audio_policy_configuration_a2dp_offload_disabled.xml",
        work_dir / "audio_policy_configuration_a2dp_offload_disabled.xml",
    ):
        if apc_path.is_file():
            apc_t = read_text(apc_path)
            apc_n = re.sub(
                r'(<route\b[^>]*\bsink="Speaker"[^>]*\bsources=")([^"]+)(")',
                lambda m: m.group(1)
                + ",".join(
                    s for s in m.group(2).split(",") if s not in ("deep_buffer", "fast")
                )
                + m.group(3),
                apc_t,
            )
            if apc_n != apc_t:
                write_text_atomic(apc_path, apc_n)
                print(f"[{apc_path.name}] routed Speaker media via primary output (no deep_buffer)")
    vendor_bp_audio = sr / "vendor/build.prop"
    if vendor_bp_audio.is_file():
        ensure_config_line(vendor_bp_audio, "audio.deep_buffer.media=false", "audio.deep_buffer.media=")

    stage_cfg = sr / "system/system/etc/stage_policy.conf"
    if stage_cfg.is_file():
        st_txt = read_text(stage_cfg)
        st_new = re.sub(r"STAGE_EFFECT_SOUNDBOOSTER(?:_EQ)?(?::lazy)?\|?", "", st_txt)
        st_new = re.sub(r"\|([ \t]*$)", r"\1", st_new, flags=re.MULTILINE)
        st_new = re.sub(r"^([ \t]*(?:postfx|integ-pre|integ-post))[ \t]*$", r"\1 STAGE_EFFECT_NONE", st_new, flags=re.MULTILINE)
        if "\na2dp {" in st_new and "\nsuboutput {" in st_new:
            _ai = st_new.index("\na2dp {")
            _aj = st_new.index("\nsuboutput {", _ai)
            _ab = re.sub(r"(prefx|postfx|integ-pre|integ-post|globalfx)\s+[^\r\n]+", r"\1 STAGE_EFFECT_NONE", st_new[_ai:_aj])
            st_new = st_new[:_ai] + _ab + st_new[_aj:]
        if st_new != st_txt:
            write_text_atomic(stage_cfg, st_new)
            print("[stage_policy.conf] bypassed SoundBoosterPlus/SoundBoosterEQ on media outputs")

    # Disable LE Audio BAP/VCP/CSIP/MCP/CCP on MTK BT so standard A2DP SW works cleanly
    if vendor_bp_audio.is_file():
        for _bt_k, _bt_v in (
            ("bluetooth.profile.bap.broadcast.assist.enabled", "false"),
            ("bluetooth.profile.bap.broadcast.source.enabled", "false"),
            ("bluetooth.profile.bap.unicast.client.enabled", "false"),
            ("bluetooth.profile.vcp.controller.enabled", "false"),
            ("bluetooth.profile.csip.set_coordinator.enabled", "false"),
            ("bluetooth.profile.mcp.server.enabled", "false"),
            ("bluetooth.profile.ccp.server.enabled", "false"),
            ("persist.vendor.bluetooth.leaudio_mode", "ums"),
            ("persist.vendor.vonr_setting_support", "1"),
            ("persist.vendor.mtk.vonr.force.enable", "1"),
            ("persist.vendor.mtk_dynamic_ims_switch", "0"),
            ("persist.vendor.mtk.wfc.enable", "1"),
            ("persist.vendor.wfc.sys_wfc_support", "1"),
            ("ro.security.ai.privacy", "false"),
            ("persist.vendor.mtk.vodata.enable", "1"),
            ("ro.vendor.vodata_support", "1"),
            ("ro.vendor.mtk_backlight_hwc_support", "1"),
        ):
            ensure_config_line(vendor_bp_audio, f"{_bt_k}={_bt_v}", f"{_bt_k}=")

    # Fix Jio IMS APN casing (apn="IMS" -> apn="ims") in apns-conf.xml
    apns_xml = pr / "system/system/etc/apns-conf.xml"
    if apns_xml.is_file():
        apns_t = read_text(apns_xml)
        apns_n = apns_t.replace('apn="IMS"\n      type="ims"', 'apn="ims"\n      type="ims"')
        if apns_n != apns_t:
            write_text_atomic(apns_xml, apns_n)
            print("[apns-conf.xml] lowercased Jio IMS apn=\"IMS\" -> apn=\"ims\"")

    for apc in sorted((sr / "vendor/etc").glob("audio_policy_configuration*.xml")):
        apc_txt = read_text(apc)
        apc_new = (
            apc_txt.replace('samplingRates="44100 48000"', 'samplingRates="48000"')
            .replace('samplingRates="48000 44100"', 'samplingRates="48000"')
        )
        if apc_new != apc_txt:
            write_text_atomic(apc, apc_new)
            print(f"[{apc.name}] forced 48000 Hz primary sampling rate")

    dax_src = pvr / "etc/dolby/dax-default.xml"
    if dax_src.is_file():
        v_dax_dir = sr / "vendor/etc/dolby"
        v_dax_dir.mkdir(parents=True, exist_ok=True)
        copy_unlink(dax_src, v_dax_dir / "dax-default.xml", 0o644)
        for dax_dst in (v_dax_dir / "dax-default.xml",):
            _dax_t = read_text(dax_dst)
            _dax_t = _dax_t.replace('<volume-leveler-enable value="true" />', '<volume-leveler-enable value="false" />')
            _dax_t = _dax_t.replace('<bass-enhancer-enable value="false" />', '<bass-enhancer-enable value="true" />')
            _dax_t = _dax_t.replace('<bass-enhancer-boost value="192" />', '<bass-enhancer-boost value="256" />')
            _dax_t = _dax_t.replace('<system-gain value ="-8" />', '<system-gain value ="0" />')
            _dax_t = _dax_t.replace('<system-gain value ="-16" />', '<system-gain value ="0" />')
            _dax_t = _dax_t.replace('<system-gain value ="-20" />', '<system-gain value ="0" />')
            _dax_t = _dax_t.replace('<calibration-boost value="0" />', '<calibration-boost value="48" />')
            _dax_t = _dax_t.replace('<calibration-boost value="144" />', '<calibration-boost value="48" />')
            write_text_atomic(dax_dst, _dax_t)
        ensure_config_line(vfc, r"/(vendor|system/vendor)/etc/dolby(/.*)? u:object_r:vendor_configs_file:s0", r"/(vendor|system/vendor)/etc/dolby(/.*)?")
        ensure_config_line(vfs, "vendor/etc/dolby 0 0 0755", "vendor/etc/dolby")
        ensure_config_line(vfs, "vendor/etc/dolby/dax-default.xml 0 0 0644", "vendor/etc/dolby/dax-default.xml")

        ofc = sr / "config/odm_file_contexts"
        ofs = sr / "config/odm_fs_config"
        o_dax_dir = sr / "odm/etc/vconfig/audio/dolby"
        o_dax_dir.mkdir(parents=True, exist_ok=True)
        copy_unlink(dax_src, o_dax_dir / "dax-default.xml", 0o644)
        _o_dax_t = read_text(o_dax_dir / "dax-default.xml")
        _o_dax_t = _o_dax_t.replace('<volume-leveler-enable value="true" />', '<volume-leveler-enable value="false" />')
        _o_dax_t = _o_dax_t.replace('<bass-enhancer-enable value="false" />', '<bass-enhancer-enable value="true" />')
        _o_dax_t = _o_dax_t.replace('<bass-enhancer-boost value="192" />', '<bass-enhancer-boost value="256" />')
        _o_dax_t = _o_dax_t.replace('<system-gain value ="-8" />', '<system-gain value ="0" />')
        _o_dax_t = _o_dax_t.replace('<system-gain value ="-16" />', '<system-gain value ="0" />')
        _o_dax_t = _o_dax_t.replace('<system-gain value ="-20" />', '<system-gain value ="0" />')
        _o_dax_t = _o_dax_t.replace('<calibration-boost value="0" />', '<calibration-boost value="48" />')
        _o_dax_t = _o_dax_t.replace('<calibration-boost value="144" />', '<calibration-boost value="48" />')
        write_text_atomic(o_dax_dir / "dax-default.xml", _o_dax_t)
        ensure_config_line(ofc, r"/odm/etc/vconfig/audio/dolby(/.*)? u:object_r:vendor_configs_file:s0", r"/odm/etc/vconfig/audio/dolby(/.*)?")
        ensure_config_line(ofs, "odm/etc/vconfig/audio/dolby 0 0 0755", "odm/etc/vconfig/audio/dolby")
        ensure_config_line(ofs, "odm/etc/vconfig/audio/dolby/dax-default.xml 0 0 0644", "odm/etc/vconfig/audio/dolby/dax-default.xml")
        print("[dolby] installed SM-S948B dax-default.xml in vendor/etc/dolby and odm/etc/vconfig/audio/dolby")

    ap_xml_src = work_dir / "audio_policy_configuration_a2dp_offload_disabled.xml"
    if ap_xml_src.is_file():
        ofc = sr / "config/odm_file_contexts"
        ofs = sr / "config/odm_fs_config"
        o_ap_dst = sr / "odm/etc/audio_policy_configuration_a2dp_offload_disabled.xml"
        o_ap_dst.parent.mkdir(parents=True, exist_ok=True)
        copy_unlink(ap_xml_src, o_ap_dst, 0o644)
        v_ap_dst = sr / "vendor/etc/audio_policy_configuration_a2dp_offload_disabled.xml"
        if v_ap_dst.parent.is_dir():
            copy_unlink(ap_xml_src, v_ap_dst, 0o644)
            ensure_config_line(vfc, r"/(vendor|system/vendor)/etc/audio_policy_configuration_a2dp_offload_disabled\.xml u:object_r:vendor_configs_file:s0", r"/(vendor|system/vendor)/etc/audio_policy_configuration_a2dp_offload_disabled\.xml")
            ensure_config_line(vfs, "vendor/etc/audio_policy_configuration_a2dp_offload_disabled.xml 0 0 0644", "vendor/etc/audio_policy_configuration_a2dp_offload_disabled.xml")
        ensure_config_line(ofc, r"/odm/etc/audio_policy_configuration_a2dp_offload_disabled\.xml u:object_r:vendor_configs_file:s0", r"/odm/etc/audio_policy_configuration_a2dp_offload_disabled\.xml")
        ensure_config_line(ofs, "odm/etc/audio_policy_configuration_a2dp_offload_disabled.xml 0 0 0644", "odm/etc/audio_policy_configuration_a2dp_offload_disabled.xml")
        print("[audio] installed patched audio_policy_configuration_a2dp_offload_disabled.xml in odm/etc")

    audio_core_so = sr / "vendor/lib64/android.hardware.audio.core-impl-mediatek.so"
    if audio_core_so.is_file():
        _ac_bytes = bytearray(audio_core_so.read_bytes())
        _bt_old = bytes.fromhex("0d000014e82380b9880200f9e88340b9")
        _bt_new = bytes.fromhex("0d00001408c48952880200f9e88340b9")
        if _ac_bytes.count(_bt_old) == 1:
            _ac_idx = _ac_bytes.index(_bt_old)
            _ac_bytes[_ac_idx : _ac_idx + len(_bt_old)] = _bt_new
            audio_core_so.write_bytes(_ac_bytes)
            print("[audio] patched android.hardware.audio.core-impl-mediatek.so getPreferredDataIntervalUs -> 20000us (1024 frames / 4096B for BT A2DP)")
        elif _ac_bytes.count(_bt_new) == 1:
            print("[audio] android.hardware.audio.core-impl-mediatek.so getPreferredDataIntervalUs already patched (20000us)")

    mtk_ril_so = sr / "vendor/lib64/libmtk-ril.so"
    if mtk_ril_so.is_file():
        _ril_b = bytearray(mtk_ril_so.read_bytes())
        _sms_old1 = bytes.fromhex("610a8052e2031f2a1efb fc97c0020036".replace(" ", ""))
        _sms_new1 = bytes.fromhex("610a8052e2031f2a1efbfc971f2003d5")
        _sms_old2 = bytes.fromhex("610a8052e2031f2a35f0fc97a0030037")
        _sms_new2 = bytes.fromhex("610a8052e2031f2a35f0fc971d000014")
        _ril_changed = False
        if _ril_b.count(_sms_old1) == 1:
            _si1 = _ril_b.index(_sms_old1)
            _ril_b[_si1 : _si1 + len(_sms_old1)] = _sms_new1
            _ril_changed = True
        if _ril_b.count(_sms_old2) == 1:
            _si2 = _ril_b.index(_sms_old2)
            _ril_b[_si2 : _si2 + len(_sms_old2)] = _sms_new2
            _ril_changed = True
        if _ril_changed:
            mtk_ril_so.write_bytes(_ril_b)
            print("[ril] patched libmtk-ril.so RtmGsmSmsCtrl/RtcGsmSmsController to allow incoming SMS URCs")
        elif _ril_b.count(_sms_new1) == 1 and _ril_b.count(_sms_new2) == 1:
            print("[ril] libmtk-ril.so incoming SMS patches already applied")

    mipc_ril_so = sr / "vendor/lib64/libmtkmipc-ril.so"
    if mipc_ril_so.is_file():
        _mril_b = bytearray(mipc_ril_so.read_bytes())
        _msms_old1 = bytes.fromhex("610a8052e2031f2a0485fd9760000036")
        _msms_new1 = bytes.fromhex("610a8052e2031f2a0485fd971f2003d5")
        _msms_old2 = bytes.fromhex("610a8052e2031f2aba78fd97c00a0036")
        _msms_new2 = bytes.fromhex("610a8052e2031f2aba78fd971f2003d5")
        _mril_changed = False
        if _mril_b.count(_msms_old1) == 1:
            _mi1 = _mril_b.index(_msms_old1)
            _mril_b[_mi1 : _mi1 + len(_msms_old1)] = _msms_new1
            _mril_changed = True
        if _mril_b.count(_msms_old2) == 1:
            _mi2 = _mril_b.index(_msms_old2)
            _mril_b[_mi2 : _mi2 + len(_msms_old2)] = _msms_new2
            _mril_changed = True
        if _mril_changed:
            mipc_ril_so.write_bytes(_mril_b)
            print("[ril] patched libmtkmipc-ril.so RtmGsmSmsCtrl to allow incoming SMS URCs")
        elif _mril_b.count(_msms_new1) == 1 and _mril_b.count(_msms_new2) == 1:
            print("[ril] libmtkmipc-ril.so incoming SMS patches already applied")

    dax_bin_src = pvr / "firmware/dax_param.bin"
    if dax_bin_src.is_file():
        copy_unlink(dax_bin_src, sr / "vendor/firmware/dax_param.bin", 0o644)
        ensure_config_line(vfc, r"/(vendor|system/vendor)/firmware/dax_param\.bin u:object_r:vendor_firmware_file:s0", r"/(vendor|system/vendor)/firmware/dax_param\.bin")
        ensure_config_line(vfs, "vendor/firmware/dax_param.bin 0 0 0644", "vendor/firmware/dax_param.bin")

    mc2 = sr / "vendor/etc/media_codecs_c2.xml"
    if mc2.is_file():
        mc2_txt = read_text(mc2)
        old_hevc = (
            '        <MediaCodec name="c2.android.hevc.decoder" type="video/hevc" update="true">\n'
            '            <Alias name="OMX.google.hevc.decoder" />\n'
            '            <Limit name="alignment" value="2x2" />\n'
            '            <Limit name="block-size" value="8x8" />\n'
            '            <Limit name="size" min="2x2" max="1920x1088" />\n'
            '            <!-- profiles and levels:  ProfileMain : MainTierLevel51 -->\n'
            '            <Limit name="block-count" range="1-65536" />\n'
            '            <Limit name="blocks-per-second" range="1-491520" />\n'
            '            <Limit name="bitrate" range="1-5000000" />'
        )
        new_hevc = (
            '        <MediaCodec name="c2.android.hevc.decoder" type="video/hevc" update="true">\n'
            '            <Alias name="OMX.google.hevc.decoder" />\n'
            '            <Limit name="alignment" value="2x2" />\n'
            '            <Limit name="block-size" value="8x8" />\n'
            '            <Limit name="size" min="2x2" max="4096x2176" />\n'
            '            <!-- profiles and levels:  ProfileMain : MainTierLevel51 -->\n'
            '            <Limit name="block-count" range="1-131072" />\n'
            '            <Limit name="blocks-per-second" range="1-2000000" />\n'
            '            <Limit name="bitrate" range="1-50000000" />'
        )
        if old_hevc in mc2_txt:
            write_text_atomic(mc2, mc2_txt.replace(old_hevc, new_hevc))
            print("[media_codecs_c2.xml] raised c2.android.hevc.decoder limits to 4096x2176")

    vpc = sr / "vendor/etc/selinux/vendor_property_contexts"
    if vpc.is_file():
        ensure_config_line(vpc, "vendor.dolby.    u:object_r:vendor_mtk_audiohal_prop:s0", "vendor.dolby.")
        ensure_config_line(vpc, "ro.vendor.vodata_support u:object_r:vendor_mtk_wfc_prop:s0", "ro.vendor.vodata_support")
        print("[vendor_property_contexts] labeled vendor.dolby.* and ro.vendor.vodata_support")

    # Install libmtkrillog.so hook + ISehRadioSim HAL + init RC + VINTF + SELinux context
    ril_kick_src = work_dir / "libmtkrillog.so"
    if ril_kick_src.is_file():
        copy_unlink(ril_kick_src, sr / "vendor/lib64/libmtkrillog.so", 0o644)
        ensure_config_line(vfc, r"/(vendor|system/vendor)/lib64/libmtkrillog\.so u:object_r:same_process_hal_file:s0", r"/(vendor|system/vendor)/lib64/libmtkrillog\.so")
        ensure_config_line(vfs, "vendor/lib64/libmtkrillog.so 0 0 0644", "vendor/lib64/libmtkrillog.so")

    seh_sim_src = work_dir / "vendor.samsung.hardware.radio.sim-service"
    if seh_sim_src.is_file():
        copy_unlink(seh_sim_src, sr / "vendor/bin/hw/vendor.samsung.hardware.radio.sim-service", 0o755)
        ensure_config_line(vfc, r"/(vendor|system/vendor)/bin/hw/vendor\.samsung\.hardware\.radio\.sim-service u:object_r:rild_exec:s0", r"/(vendor|system/vendor)/bin/hw/vendor\.samsung\.hardware\.radio\.sim-service")
        ensure_config_line(vfs, "vendor/bin/hw/vendor.samsung.hardware.radio.sim-service 0 2000 0755", "vendor/bin/hw/vendor.samsung.hardware.radio.sim-service")

        seh_sim_rc = sr / "vendor/etc/init/seh-radio-sim.rc"
        write_text_atomic(seh_sim_rc, (
            "service vendor.seh-radio-sim /vendor/bin/hw/vendor.samsung.hardware.radio.sim-service\n"
            "    class hal\n"
            "    user radio\n"
            "    group radio\n"
            "\n"
            "on property:init.svc.vendor.seh-radio-sim=running\n"
            "    setprop ril.halservice.registered.slot1 true\n"
            "    setprop ril.halservice.registered.slot2 true\n"
        ))
        ensure_config_line(vfc, r"/(vendor|system/vendor)/etc/init/seh-radio-sim\.rc u:object_r:vendor_configs_file:s0", r"/(vendor|system/vendor)/etc/init/seh-radio-sim\.rc")
        ensure_config_line(vfs, "vendor/etc/init/seh-radio-sim.rc 0 0 0644", "vendor/etc/init/seh-radio-sim.rc")

        seh_sim_xml = sr / "vendor/etc/vintf/manifest/seh-radio-sim.xml"
        seh_sim_xml.parent.mkdir(parents=True, exist_ok=True)
        write_text_atomic(seh_sim_xml, (
            '<manifest version="1.0" type="device">\n'
            '    <hal format="aidl">\n'
            '        <name>vendor.samsung.hardware.radio.sim</name>\n'
            '        <version>1</version>\n'
            '        <fqname>ISehRadioSim/slot1</fqname>\n'
            '        <fqname>ISehRadioSim/slot2</fqname>\n'
            '    </hal>\n'
            '    <hal format="aidl">\n'
            '        <name>vendor.samsung.hardware.radio.network</name>\n'
            '        <version>1</version>\n'
            '        <fqname>ISehRadioNetwork/slot1</fqname>\n'
            '        <fqname>ISehRadioNetwork/slot2</fqname>\n'
            '    </hal>\n'
            '    <hal format="aidl">\n'
            '        <name>vendor.samsung.hardware.radio.data</name>\n'
            '        <version>2</version>\n'
            '        <fqname>ISehRadioData/slot1</fqname>\n'
            '        <fqname>ISehRadioData/slot2</fqname>\n'
            '    </hal>\n'
            '</manifest>\n'
        ))
        ensure_config_line(vfc, r"/(vendor|system/vendor)/etc/vintf/manifest/seh-radio-sim\.xml u:object_r:vendor_configs_file:s0", r"/(vendor|system/vendor)/etc/vintf/manifest/seh-radio-sim\.xml")
        ensure_config_line(vfs, "vendor/etc/vintf/manifest/seh-radio-sim.xml 0 0 0644", "vendor/etc/vintf/manifest/seh-radio-sim.xml")

        if vsc.is_file():
            ensure_config_line(vsc, "vendor.samsung.hardware.radio.sim.ISehRadioSim/slot1\tu:object_r:hal_radio_service:s0", "vendor.samsung.hardware.radio.sim.ISehRadioSim/slot1")
            ensure_config_line(vsc, "vendor.samsung.hardware.radio.sim.ISehRadioSim/slot2\tu:object_r:hal_radio_service:s0", "vendor.samsung.hardware.radio.sim.ISehRadioSim/slot2")
            ensure_config_line(vsc, "vendor.samsung.hardware.radio.network.ISehRadioNetwork/slot1\tu:object_r:hal_radio_service:s0", "vendor.samsung.hardware.radio.network.ISehRadioNetwork/slot1")
            ensure_config_line(vsc, "vendor.samsung.hardware.radio.network.ISehRadioNetwork/slot2\tu:object_r:hal_radio_service:s0", "vendor.samsung.hardware.radio.network.ISehRadioNetwork/slot2")
            ensure_config_line(vsc, "vendor.samsung.hardware.radio.data.ISehRadioData/slot1\tu:object_r:hal_radio_service:s0", "vendor.samsung.hardware.radio.data.ISehRadioData/slot1")
            ensure_config_line(vsc, "vendor.samsung.hardware.radio.data.ISehRadioData/slot2\tu:object_r:hal_radio_service:s0", "vendor.samsung.hardware.radio.data.ISehRadioData/slot2")
        print("[radio] installed libmtkrillog.so + ISehRadioSim/ISehRadioNetwork/ISehRadioData HAL + VINTF + init RC")

    # Install vendor.samsung.hardware.bluetooth-service (ISehBluetooth/default) so
    # BluetoothManagerService.getSecBTAIDLServiceMockable does not deadlock Settings and BT.
    bt_src = work_dir / "vendor.samsung.hardware.bluetooth-service"
    bt_hal_builder = work_dir / "build_seh_bluetooth_hal.py"
    if bt_src.is_file() or bt_hal_builder.is_file():
        bt_bin = sr / "vendor/bin/hw/vendor.samsung.hardware.bluetooth-service"
        if bt_src.is_file():
            copy_unlink(bt_src, bt_bin, 0o755)
        else:
            bt_bin.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run([sys.executable, str(bt_hal_builder), str(bt_bin)], check=True)
            os.chmod(bt_bin, 0o755)
        ensure_config_line(vfc, r"/(vendor|system/vendor)/bin/hw/vendor\.samsung\.hardware\.bluetooth-service u:object_r:hal_bluetooth_default_exec:s0", r"/(vendor|system/vendor)/bin/hw/vendor\.samsung\.hardware\.bluetooth-service")
        ensure_config_line(vfs, "vendor/bin/hw/vendor.samsung.hardware.bluetooth-service 0 2000 0755", "vendor/bin/hw/vendor.samsung.hardware.bluetooth-service")

        bt_rc = sr / "vendor/etc/init/seh-bluetooth.rc"
        write_text_atomic(bt_rc, (
            "service vendor.seh-bluetooth /vendor/bin/hw/vendor.samsung.hardware.bluetooth-service\n"
            "    class hal\n"
            "    user bluetooth\n"
            "    group bluetooth\n"
        ))
        ensure_config_line(vfc, r"/(vendor|system/vendor)/etc/init/seh-bluetooth\.rc u:object_r:vendor_configs_file:s0", r"/(vendor|system/vendor)/etc/init/seh-bluetooth\.rc")
        ensure_config_line(vfs, "vendor/etc/init/seh-bluetooth.rc 0 0 0644", "vendor/etc/init/seh-bluetooth.rc")

        bt_xml = sr / "vendor/etc/vintf/manifest/seh-bluetooth.xml"
        bt_xml.parent.mkdir(parents=True, exist_ok=True)
        write_text_atomic(bt_xml, (
            '<manifest version="1.0" type="device">\n'
            '    <hal format="aidl">\n'
            '        <name>vendor.samsung.hardware.bluetooth</name>\n'
            '        <version>1</version>\n'
            '        <fqname>ISehBluetooth/default</fqname>\n'
            '    </hal>\n'
            '</manifest>\n'
        ))
        ensure_config_line(vfc, r"/(vendor|system/vendor)/etc/vintf/manifest/seh-bluetooth\.xml u:object_r:vendor_configs_file:s0", r"/(vendor|system/vendor)/etc/vintf/manifest/seh-bluetooth\.xml")
        ensure_config_line(vfs, "vendor/etc/vintf/manifest/seh-bluetooth.xml 0 0 0644", "vendor/etc/vintf/manifest/seh-bluetooth.xml")

        if vsc.is_file():
            ensure_config_line(vsc, "vendor.samsung.hardware.bluetooth.ISehBluetooth/default\tu:object_r:hal_bluetooth_service:s0", "vendor.samsung.hardware.bluetooth.ISehBluetooth/default")
        print("[bluetooth] installed ISehBluetooth/default HAL + VINTF + init RC")

    # Install display_bridge daemon to sync OneUI Eye Comfort, Screen Mode, and Refresh Rate
    # with Android ColorDisplayManager and DisplayModeDirector.
    db_sh = pr / "system/system/bin/x6871_display_bridge.sh"
    write_text_atomic(db_sh, (
        "#!/system/bin/sh\n"
        "while [ \"$(getprop sys.boot_completed)\" != \"1\" ]; do sleep 1; done\n"
        "wm density 480 >/dev/null 2>&1\n"
        "if [ \"$(getprop persist.x6871.locknoti_init)\" != \"1\" ]; then\n"
        "  settings put secure lock_screen_show_notifications 1 >/dev/null 2>&1\n"
        "  settings put system charging_info_always 1 >/dev/null 2>&1\n"
        "  setprop persist.x6871.locknoti_init 1\n"
        "fi\n"
        "prev_chg=\"0\"\n"
        "if [ \"$(getprop persist.x6871.anr_pkg_disabled)\" != \"1\" ]; then\n"
        "  pm disable com.samsung.android.networkdiagnostic >/dev/null 2>&1\n"
        "  pm disable com.samsung.android.ipsgeofence >/dev/null 2>&1\n"
        "  setprop persist.x6871.anr_pkg_disabled 1\n"
        "fi\n"
        "prev_blf=\"\"\n"
        "prev_op=\"\"\n"
        "prev_sm=\"\"\n"
        "prev_rr=\"\"\n"
        "while true; do\n"
        "  blf=$(settings get system blue_light_filter 2>/dev/null)\n"
        "  op=$(settings get system blue_light_filter_opacity 2>/dev/null)\n"
        "  sm=$(settings get system screen_mode_setting 2>/dev/null)\n"
        "  rr=$(settings get secure refresh_rate_mode 2>/dev/null)\n"
        "  if [ -z \"$rr\" ] || [ \"$rr\" = \"null\" ]; then\n"
        "    rr=$(settings get system refresh_rate_mode 2>/dev/null)\n"
        "  fi\n"
        "  if [ \"$blf\" != \"$prev_blf\" ] || [ \"$op\" != \"$prev_op\" ]; then\n"
        "    if [ \"$blf\" = \"1\" ]; then\n"
        "      settings put secure night_display_activated 1\n"
        "      service call color_display 7 i32 1 >/dev/null 2>&1\n"
        "      case \"$op\" in\n"
        "        [0-9]|10) temp=$((4500 - op * 230)); settings put secure night_display_color_temperature \"$temp\"; service call color_display 9 i32 \"$temp\" >/dev/null 2>&1 ;;\n"
        "      esac\n"
        "    elif [ \"$blf\" = \"0\" ]; then\n"
        "      settings put secure night_display_activated 0\n"
        "      service call color_display 7 i32 0 >/dev/null 2>&1\n"
        "    fi\n"
        "    prev_blf=\"$blf\"; prev_op=\"$op\"\n"
        "  fi\n"
        "  if [ \"$sm\" != \"$prev_sm\" ]; then\n"
        "    if [ \"$sm\" = \"4\" ] || [ \"$sm\" = \"1\" ] || [ \"$sm\" = \"2\" ]; then\n"
        "      service call color_display 18 i32 9 >/dev/null 2>&1\n"
        "    elif [ \"$sm\" = \"3\" ] || [ \"$sm\" = \"0\" ]; then\n"
        "      service call color_display 18 i32 0 >/dev/null 2>&1\n"
        "    fi\n"
        "    prev_sm=\"$sm\"\n"
        "  fi\n"
        "  if [ \"$rr\" != \"$prev_rr\" ]; then\n"
        "    if [ \"$rr\" = \"0\" ]; then\n"
        "      settings put system peak_refresh_rate 60.0\n"
        "      settings put system min_refresh_rate 60.0\n"
        "    elif [ \"$rr\" = \"1\" ] || [ \"$rr\" = \"2\" ]; then\n"
        "      settings put system peak_refresh_rate 120.0\n"
        "      settings put system min_refresh_rate 60.0\n"
        "    fi\n"
        "    prev_rr=\"$rr\"\n"
        "  fi\n"
        "  mcsc=$(getprop ril.matchedcsc 2>/dev/null)\n"
        "  if [ -n \"$mcsc\" ] && [ -d \"/optics/configs/carriers/single/$mcsc/conf/system\" ]; then\n"
        "    cur_mps=$(cat /data/efs/imei/mps_code.dat 2>/dev/null)\n"
        "    if [ \"$cur_mps\" != \"$mcsc\" ]; then\n"
        "      mkdir -p /data/efs/imei\n"
        "      printf '%s' \"$mcsc\" > /data/efs/imei/mps_code.dat\n"
        "      printf '%s' \"$mcsc\" > /efs/imei/mps_code.dat 2>/dev/null\n"
        "      chmod 644 /data/efs/imei/mps_code.dat\n"
        "      setprop persist.sys.omc_sales_code \"$mcsc\"\n"
        "    fi\n"
        "  fi\n"
        "  chg=$(cat /sys/class/power_supply/charger/online 2>/dev/null)\n"
        "  if [ \"$chg\" = \"1\" ] && [ \"$prev_chg\" != \"1\" ]; then\n"
        "    sleep 2\n"
        "    echo change > /sys/class/power_supply/charger/uevent 2>/dev/null\n"
        "    echo change > /sys/class/power_supply/battery/uevent 2>/dev/null\n"
        "  fi\n"
        "  prev_chg=\"$chg\"\n"
        "  sleep 3\n"
        "done\n"
    ))
    os.chmod(db_sh, 0o755)
    db_rc = pr / "system/system/etc/init/x6871_display_bridge.rc"
    write_text_atomic(db_rc, (
        "service x6871_display_bridge /system/bin/sh /system/bin/x6871_display_bridge.sh\n"
        "    class late_start\n"
        "    user shell\n"
        "    group shell system\n"
        "    seclabel u:r:shell:s0\n"
    ))
    os.chmod(db_rc, 0o644)
    pfc = pr / "system/system/etc/selinux/plat_file_contexts"
    sfc = pr / "config/system_file_contexts"
    sfs = pr / "config/system_fs_config"
    if pfc.is_file():
        ensure_config_line(pfc, r"/system/bin/x6871_display_bridge\.sh u:object_r:system_file:s0", r"/system/bin/x6871_display_bridge\.sh")
        ensure_config_line(pfc, r"/system/etc/init/x6871_display_bridge\.rc u:object_r:system_file:s0", r"/system/etc/init/x6871_display_bridge\.rc")
    if sfc.is_file():
        ensure_config_line(sfc, r"/system/system/bin/x6871_display_bridge\.sh u:object_r:system_file:s0", r"/system/system/bin/x6871_display_bridge\.sh")
        ensure_config_line(sfc, r"/system/system/etc/init/x6871_display_bridge\.rc u:object_r:system_file:s0", r"/system/system/etc/init/x6871_display_bridge\.rc")
    if sfs.is_file():
        ensure_config_line(sfs, "system/system/bin/x6871_display_bridge.sh 0 2000 0755", "system/system/bin/x6871_display_bridge.sh")
        ensure_config_line(sfs, "system/system/etc/init/x6871_display_bridge.rc 0 0 0644", "system/system/etc/init/x6871_display_bridge.rc")
    print("[display] installed x6871_display_bridge.sh + init RC")

    # Install Samsung TextDecoder-encoded customer_carrier_feature.json to expose
    # native "5G only" (NR Only) in TelephonyUI Network mode menu without APK patching.
    _salts = [65, 197, 33, 222, 107, 28, 149, 55, 78, 17, 175, 6, 176, 135, 221, 233, 72, 122, 193, 213, 68, 119, 178, 145, 196, 31, 60, 57, 92, 168, 156, 187, 150, 91, 69, 93, 110, 23, 93, 53, 212, 205, 64, 176, 46, 2, 252, 12, 211, 80, 212, 221, 145, 228, 190, 140, 39, 2, 229, 211, 204, 125, 39, 66, 166, 63, 151, 189, 84, 199, 252, 252, 101, 166, 81, 10, 223, 1, 67, 199, 185, 18, 182, 102, 96, 167, 64, 239, 54, 162, 172, 190, 14, 119, 121, 2, 178, 177, 89, 63, 93, 109, 178, 205, 66, 220, 32, 86, 3, 198, 241, 92, 58, 2, 167, 176, 243, 255, 122, 252, 48, 63, 212, 59, 100, 214, 211, 59, 249, 239, 202, 34, 202, 71, 192, 230, 169, 176, 239, 212, 218, 144, 70, 10, 150, 95, 232, 252, 138, 45, 171, 243, 85, 25, 154, 137, 13, 219, 116, 46, 187, 59, 42, 166, 218, 151, 101, 137, 220, 97, 253, 194, 165, 159, 131, 17, 14, 106, 184, 137, 99, 111, 20, 18, 229, 113, 64, 232, 74, 196, 156, 26, 56, 212, 186, 12, 205, 156, 224, 245, 26, 48, 139, 98, 163, 51, 231, 177, 225, 97, 87, 151, 192, 7, 243, 155, 33, 134, 5, 152, 89, 212, 139, 63, 176, 250, 185, 146, 227, 151, 116, 107, 163, 91, 215, 243, 20, 141, 178, 43, 79, 134, 6, 102, 224, 52, 138, 205, 72, 152, 41, 218, 124, 72, 130, 221]
    _shifts = [1, 1, 0, 2, 2, 4, 5, 0, 4, 7, 1, 6, 5, 3, 3, 1, 2, 5, 0, 6, 2, 2, 4, 2, 2, 3, 0, 2, 1, 2, 4, 3, 4, 0, 0, 0, 3, 5, 3, 1, 6, 5, 6, 1, 1, 1, 0, 0, 3, 2, 7, 7, 5, 6, 7, 3, 5, 1, 0, 7, 6, 3, 6, 5, 4, 5, 3, 5, 1, 3, 3, 1, 5, 4, 1, 0, 0, 2, 6, 6, 6, 6, 4, 0, 1, 1, 0, 5, 5, 4, 2, 4, 6, 1, 7, 1, 2, 1, 1, 6, 5, 4, 7, 6, 5, 1, 6, 7, 0, 2, 6, 3, 1, 7, 1, 1, 7, 4, 0, 4, 2, 5, 3, 1, 1, 5, 6, 0, 3, 5, 3, 6, 5, 7, 2, 5, 6, 6, 2, 2, 3, 6, 0, 4, 3, 2, 0, 2, 2, 3, 5, 3, 3, 2, 5, 5, 5, 1, 3, 1, 1, 1, 4, 5, 1, 6, 2, 4, 7, 1, 4, 6, 0, 6, 4, 3, 2, 6, 1, 6, 3, 2, 1, 6, 7, 3, 2, 1, 1, 5, 6, 7, 2, 2, 2, 7, 4, 6, 7, 5, 3, 1, 4, 2, 7, 1, 6, 2, 4, 1, 5, 6, 5, 4, 5, 0, 1, 1, 6, 3, 7, 2, 0, 2, 5, 0, 1, 3, 3, 2, 6, 7, 7, 2, 5, 6, 0, 4, 1, 2, 5, 3, 7, 6, 5, 2, 5, 2, 0, 1, 3, 1, 4, 3, 4, 2]
    _cids = {-1, 0, 2018, 30310}
    _cid_list_path = pr / "system/system/etc/carrier/carrier_canonical_id_list.json"
    if _cid_list_path.is_file():
        try:
            _cenc = _cid_list_path.read_bytes()
            _cdec = bytearray(len(_cenc))
            for _i, _b in enumerate(_cenc):
                _k = _i % 256
                _s = _shifts[_k]
                _x = ((_b << _s) | (_b >> (8 - _s))) & 0xFF if _s else _b
                _cdec[_i] = _x ^ _salts[_k]
            _clist = json.loads(gzip.decompress(bytes(_cdec)).decode("utf-8"))
            for _c in _clist.get("carrier", []):
                if "canonical_id" in _c:
                    _cids.add(int(_c["canonical_id"]))
        except Exception as _exc:
            print(f"[carrier] warn: could not parse carrier_canonical_id_list.json: {_exc}")
    _feat_all = {
        "CarrierFeature_Common_CarrierGroup": "UKN",
        "CarrierFeature_VoiceCall_ConfigNetworkList": "ADD_5GONLY",
    }
    _cf_data = {
        "version": "1",
        "mapped_cid_version": "1",
        "default": {
            "feature": _feat_all
        },
        "specific": [{"canonical_id": _cid, "feature": _feat_all} for _cid in sorted(_cids)],
        "customer": [
            {
                "carrier_group": "UKN",
                "feature": {
                    "CarrierFeature_VoiceCall_ConfigNetworkList": "ADD_5GONLY",
                },
            }
        ],
    }
    _gz = gzip.compress(json.dumps(_cf_data, separators=(",", ":")).encode("utf-8"))
    _enc = bytearray(len(_gz))
    for _i, _b in enumerate(_gz):
        _k = _i % 256
        _x = _b ^ _salts[_k]
        _s = _shifts[_k]
        _enc[_i] = ((_x >> _s) | (_x << (8 - _s))) & 0xFF if _s else _x
    cf_dir = pr / "system/system/etc/carrier"
    cf_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(cf_dir, 0o755)
    cf_path = cf_dir / "customer_carrier_feature.json"
    cf_tmp = cf_path.with_name(cf_path.name + ".tmp_ephs")
    cf_tmp.write_bytes(bytes(_enc))
    os.replace(cf_tmp, cf_path)
    os.chmod(cf_path, 0o644)
    # Also inject ADD_5GONLY into every optics CSC customer_carrier_feature.json (global 5G Only)
    def _dec_ccf(raw_b: bytes) -> dict:
        _d = bytearray(len(raw_b))
        for _i, _b in enumerate(raw_b):
            _k = _i % 256
            _s = _shifts[_k]
            _x = ((_b << _s) | (_b >> (8 - _s))) & 0xFF if _s else _b
            _d[_i] = _x ^ _salts[_k]
        return json.loads(gzip.decompress(bytes(_d)).decode("utf-8"))

    def _enc_ccf(obj: dict) -> bytes:
        _gz2 = gzip.compress(json.dumps(obj, separators=(",", ":")).encode("utf-8"))
        _out2 = bytearray(len(_gz2))
        for _i, _b in enumerate(_gz2):
            _k = _i % 256
            _x = _b ^ _salts[_k]
            _s = _shifts[_k]
            _out2[_i] = ((_x >> _s) | (_x << (8 - _s))) & 0xFF if _s else _x
        return bytes(_out2)

    def _add_5g_feat(feat: dict) -> None:
        _cur = feat.get("CarrierFeature_VoiceCall_ConfigNetworkList", "")
        if "ADD_5GONLY" not in _cur:
            feat["CarrierFeature_VoiceCall_ConfigNetworkList"] = (_cur + ",ADD_5GONLY").lstrip(",")

    _optics_patched = 0
    _seen_optics = set()
    for _opt_base in (pr / "optics", sr / "optics", pr.parent / "optics", sr.parent / "optics"):
        _single = _opt_base / "configs/carriers/single"
        if not _single.is_dir():
            continue
        for _ccf in _single.glob("*/conf/system/customer_carrier_feature.json"):
            _rc = _ccf.resolve()
            if _rc in _seen_optics:
                continue
            _seen_optics.add(_rc)
            try:
                _obj = _dec_ccf(_ccf.read_bytes())
                _obj.setdefault("default", {}).setdefault("feature", {})
                _add_5g_feat(_obj["default"]["feature"])
                for _ce in _obj.get("customer", []):
                    _add_5g_feat(_ce.setdefault("feature", {}))
                for _se in _obj.get("specific", []):
                    _add_5g_feat(_se.setdefault("feature", {}))
                _tmp_c = _ccf.with_name(_ccf.name + ".tmp_ephs")
                _tmp_c.write_bytes(_enc_ccf(_obj))
                os.replace(_tmp_c, _ccf)
                os.chmod(_ccf, 0o644)
                _optics_patched += 1
            except Exception as _oexc:
                print(f"[optics] warn: {_ccf}: {_oexc}")
    if _optics_patched:
        print(f"[optics] injected ADD_5GONLY into {_optics_patched} regional customer_carrier_feature.json files")
    if pfc.is_file():
        ensure_config_line(pfc, r"/system/etc/carrier(/.*)? u:object_r:system_file:s0", r"/system/etc/carrier")
    if sfc.is_file():
        ensure_config_line(sfc, r"/system/system/etc/carrier(/.*)? u:object_r:system_file:s0", r"/system/system/etc/carrier")
    if sfs.is_file():
        ensure_config_line(sfs, "system/system/etc/carrier 0 0 0755", "system/system/etc/carrier ")
        ensure_config_line(sfs, "system/system/etc/carrier/customer_carrier_feature.json 0 0 0644", "system/system/etc/carrier/customer_carrier_feature.json")
    ril_rc = pr / "system/system/etc/init/init.rilcommon.rc"
    if ril_rc.is_file():
        rc_lines = []
        skip_set_td = False
        for line in read_text(ril_rc).splitlines():
            s = line.strip()
            if s.startswith("on property:ro.telephony.default_network=*") or s.startswith("on property:ro.ril.def_network_after_check_tdscdma=*"):
                rc_lines.append("# " + line)
                skip_set_td = True
                continue
            if skip_set_td and (s.startswith("setprop ro.ril.def_network_after_check_tdscdma") or s.startswith("setprop ro.telephony.default_network")):
                rc_lines.append("# " + line)
                skip_set_td = False
                continue
            skip_set_td = False
            rc_lines.append(line)
        rc_text = "\n".join(rc_lines) + "\n"
        if "service DR-daemon /system/bin/ddexe" in rc_text and "service DR-daemon /system/bin/ddexe\n    disabled" not in rc_text:
            rc_text = rc_text.replace(
                "service DR-daemon /system/bin/ddexe\n",
                "service DR-daemon /system/bin/ddexe\n    disabled\n",
            )
        write_text_atomic(ril_rc, rc_text)
        print("[carrier] prevented init.rilcommon.rc from overwriting ro.ril.def_network_after_check_tdscdma + disabled ddexe")

    sys_bp = pr / "system/system/build.prop"
    if sys_bp.is_file():
        ensure_config_line(sys_bp, "persist.radio.def_network=26,26", "persist.radio.def_network=")
        ensure_config_line(sys_bp, "ro.ril.def_network_after_check_tdscdma=26", "ro.ril.def_network_after_check_tdscdma=")
        ensure_config_line(sys_bp, "persist.sys.nw_path=/system/etc/carrier", "persist.sys.nw_path=")
        ensure_config_line(sys_bp, "mdc.system.nw_path=/system/etc/carrier", "mdc.system.nw_path=")
        ensure_config_line(sys_bp, "persist.sys.matched_code=INS", "persist.sys.matched_code=")
        ensure_config_line(sys_bp, "persist.sys.matched_code2=INS", "persist.sys.matched_code2=")
        ensure_config_line(sys_bp, "persist.ril.matched_code=INS", "persist.ril.matched_code=")
        ensure_config_line(sys_bp, "mdc.matched_code=INS", "mdc.matched_code=")
        ensure_config_line(sys_bp, "mdc.matched_code2=INS", "mdc.matched_code2=")
        ensure_config_line(sys_bp, "ro.surface_flinger.use_color_management=true", "ro.surface_flinger.use_color_management=")
        ensure_config_line(sys_bp, "ro.surface_flinger.has_wide_color_display=true", "ro.surface_flinger.has_wide_color_display=")
        ensure_config_line(sys_bp, "ro.multisim.simslotcount=2", "ro.multisim.simslotcount=")
        ensure_config_line(sys_bp, "persist.dbg.volte_avail_ovr=1", "persist.dbg.volte_avail_ovr=")
        ensure_config_line(sys_bp, "ro.omc.changetype=NONE", "ro.omc.changetype=")
        ensure_config_line(sys_bp, "ro.simbased.changetype=NO_DFLT_CSC,OMC", "ro.simbased.changetype=")
        ensure_config_line(sys_bp, "persist.dbg.vt_avail_ovr=1", "persist.dbg.vt_avail_ovr=")
        ensure_config_line(sys_bp, "persist.dbg.wfc_avail_ovr=1", "persist.dbg.wfc_avail_ovr=")

    # Patch vold getSecurityLevel() (0x667e4: mov w20, w1 -> mov w20, #1) so FsCrypt
    # uses TEE instead of missing StrongBox (fixes keystore2 -68 / Personal Data Intelligence crash).
    vold_path = pr / "system/system/bin/vold"
    if vold_path.is_file():
        vdata = bytearray(vold_path.read_bytes())
        if vdata[0x667e4:0x667e8] == bytes.fromhex("f403012a"):
            vdata[0x667e4:0x667e8] = bytes.fromhex("34008052")
            vold_tmp = vold_path.with_name("vold.tmp_ephs")
            vold_tmp.write_bytes(bytes(vdata))
            os.chmod(vold_tmp, 0o755)
            os.replace(vold_tmp, vold_path)
            print("[vold] patched getSecurityLevel StrongBox -> TRUSTED_ENVIRONMENT at 0x667e4")
        elif vdata[0x667e4:0x667e8] == bytes.fromhex("34008052"):
            print("[vold] StrongBox -> TEE patch already applied")
        else:
            print(f"[vold] warn: unexpected bytes at 0x667e4: {vdata[0x667e4:0x667e8].hex()}")

    # Label /data/DownFilters and /data/efs in file_contexts.
    if pfc.is_file():
        ensure_config_line(pfc, r"/data/DownFilters(/.*)? u:object_r:system_app_data_file:s0", r"/data/DownFilters")
        ensure_config_line(pfc, r"/data/efs(/.*)? u:object_r:efs_file:s0", r"/data/efs")
    if sfc.is_file():
        ensure_config_line(sfc, r"/data/efs(/.*)? u:object_r:efs_file:s0", r"/data/efs")
    # Label persist.sys.csc_status and persist.sys.omc.* as radio_prop so com.android.phone (radio) can set them.
    ppc = pr / "system/system/etc/selinux/plat_property_contexts"
    if ppc.is_file():
        ensure_config_line(ppc, "persist.sys.csc_status\tu:object_r:radio_prop:s0", "persist.sys.csc_status")
        ensure_config_line(ppc, "persist.sys.omc.\tu:object_r:radio_prop:s0", "persist.sys.omc.")
        ensure_config_line(ppc, "persist.sys.sec_subid\tu:object_r:radio_prop:s0", "persist.sys.sec_subid")
        for _cid_prop in (
            "persist.sys.activation_result",
            "persist.sys.opu_status",
            "persist.sys.sec_group",
            "persist.sys.sec_operator",
            "persist.sys.sed_update",
            "persist.sys.singlesku_activate",
            "persist.sys.setupwizard.activation_reboot",
            "persist.sys.vzw_setup_running",
            "ril.matched_code",
            "ril.matchedcsc",
        ):
            ensure_config_line(ppc, f"{_cid_prop}\tu:object_r:csc_prop:s0", _cid_prop)

    # Populate /optics and /prism/etc from unpacked HOME_CSC_OXM (55+ global regions) so scs/OMCAgent
    # sets ro.csc.*, countryiso, and global carrier/IMS/GamingHub/Themes/Bixby/AI configs.
    csc_dirs = sorted(pvr.parent.parent.glob("DNA_HOME_CSC_*"))
    if csc_dirs:
        csc_root = csc_dirs[0]
        optics_src = csc_root / "optics"
        prism_etc_src = csc_root / "prism/etc"
        if optics_src.is_dir():
            optics_dst = pr / "system/optics"
            if optics_dst.exists():
                shutil.rmtree(optics_dst)
            shutil.copytree(optics_src, optics_dst, symlinks=True)
            _opt_ccf_cnt = 0
            for _ccf2 in optics_dst.glob("configs/carriers/single/*/conf/system/customer_carrier_feature.json"):
                try:
                    _obj2 = _dec_ccf(_ccf2.read_bytes())
                    _obj2.setdefault("default", {}).setdefault("feature", {})
                    _add_5g_feat(_obj2["default"]["feature"])
                    for _ce2 in _obj2.get("customer", []):
                        _add_5g_feat(_ce2.setdefault("feature", {}))
                    for _se2 in _obj2.get("specific", []):
                        _add_5g_feat(_se2.setdefault("feature", {}))
                    _tmp_c2 = _ccf2.with_name(_ccf2.name + ".tmp_ephs")
                    _tmp_c2.write_bytes(_enc_ccf(_obj2))
                    os.replace(_tmp_c2, _ccf2)
                    os.chmod(_ccf2, 0o644)
                    _opt_ccf_cnt += 1
                except Exception as _oexc2:
                    print(f"[optics] warn: {_ccf2}: {_oexc2}")
            if _opt_ccf_cnt:
                print(f"[optics] injected ADD_5GONLY into {_opt_ccf_cnt} copied regional customer_carrier_feature.json files")
            for _csc_f in optics_dst.glob("configs/carriers/single/*/conf/system/cscfeature.xml"):
                try:
                    _raw_cf = _csc_f.read_bytes()
                    _d_cf = bytearray(len(_raw_cf))
                    for _i, _b in enumerate(_raw_cf):
                        _k = _i % 256
                        _s = _shifts[_k]
                        _x = ((_b << _s) | (_b >> (8 - _s))) & 0xFF if _s else _b
                        _d_cf[_i] = _x ^ _salts[_k]
                    _txt_cf = gzip.decompress(bytes(_d_cf)).decode("utf-8")
                    if "CscFeature_SetupWizard_ConfigProvidedCountrySet" in _txt_cf or "CscFeature_SetupWizard_SupportEsimAsPrimary>TRUE" in _txt_cf:
                        _extra_cc = "IN_IN;ID_ID;AE_AE;SA_SA;MY_MY;TH_TH;VN_VN;PH_PH;SG_SG;PK_PK;BD_BD;LK_LK;NP_NP;EG_EG;TR_TR;ZA_ZA;RU_RU;KZ_KZ;BR_BR;MX_MX;US_US;CA_CA;AU_AU;NZ_NZ;"
                        _new_cf = _txt_cf
                        if "<CscFeature_SetupWizard_ConfigProvidedCountrySet>" in _new_cf and "IN_IN;" not in _new_cf:
                            _new_cf = _new_cf.replace(
                                "<CscFeature_SetupWizard_ConfigProvidedCountrySet>",
                                "<CscFeature_SetupWizard_ConfigProvidedCountrySet>" + _extra_cc,
                            )
                        _new_cf = _new_cf.replace(
                            "<CscFeature_SetupWizard_SupportEsimAsPrimary>TRUE</CscFeature_SetupWizard_SupportEsimAsPrimary>",
                            "<CscFeature_SetupWizard_SupportEsimAsPrimary>FALSE</CscFeature_SetupWizard_SupportEsimAsPrimary>",
                        )
                        _gz_cf = gzip.compress(_new_cf.encode("utf-8"))
                        _out_cf = bytearray(len(_gz_cf))
                        for _i, _b in enumerate(_gz_cf):
                            _k = _i % 256
                            _x = _b ^ _salts[_k]
                            _s = _shifts[_k]
                            _out_cf[_i] = ((_x >> _s) | (_x << (8 - _s))) & 0xFF if _s else _x
                        _tmp_cf = _csc_f.with_name(_csc_f.name + ".tmp_ephs")
                        _tmp_cf.write_bytes(bytes(_out_cf))
                        os.replace(_tmp_cf, _csc_f)
                        os.chmod(_csc_f, 0o644)
                except Exception:
                    pass
        if prism_etc_src.is_dir():
            prism_dst = pr / "system/prism"
            if prism_dst.exists():
                shutil.rmtree(prism_dst)
            prism_dst.mkdir(parents=True, exist_ok=True)
            for sub in ("app", "priv-app", "preload", "HWRDB", "sipdb"):
                (prism_dst / sub).mkdir(exist_ok=True)
            shutil.copytree(prism_etc_src, prism_dst / "etc", symlinks=True)
            sales_dat = prism_dst / "etc/sales_code.dat"
            if sales_dat.is_file():
                sales_dat.unlink()
            prism_rc = prism_dst / "etc/init/init.rc"
            if prism_rc.is_file():
                prc_lines = []
                for l in read_text(prism_rc).splitlines():
                    if "/dev/block/by-name/omr" in l or "mount ext4 /dev/block/by-name/omr" in l:
                        prc_lines.append("# " + l)
                    elif "ro.omc.changetype DATA_RESET_ON,TRUE" in l:
                        prc_lines.append(l.replace("DATA_RESET_ON,TRUE", "NONE"))
                    elif "ro.simbased.changetype NO_DFLT_CSC,OMC" in l:
                        prc_lines.append(l)
                    else:
                        prc_lines.append(l)
                write_text_atomic(prism_rc, "\n".join(prc_lines) + "\n")
            omc_json_p = prism_dst / "etc/omc_data.json"
            if omc_json_p.is_file():
                try:
                    _omc_d = json.loads(read_text(omc_json_p))
                    _eux = _omc_d.get("unified_sales_code_list", {}).get("EUX", [])
                    for _cc in ("IN", "ID", "AE", "SA", "MY", "TH", "VN", "PH", "SG", "PK", "BD", "LK", "NP", "EG", "TR", "ZA", "RU", "KZ", "BR", "MX", "US", "CA", "AU", "NZ"):
                        if _cc not in _eux:
                            _eux.append(_cc)
                    write_text_atomic(omc_json_p, json.dumps(_omc_d, indent=4) + "\n")
                    print("[csc] expanded omc_data.json EUX country list to include global regions (IN, ID, etc.)")
                except Exception as _oj_err:
                    print(f"[csc] warn: omc_data.json update failed: {_oj_err}")
        scs_rc = pr / "system/system/etc/init/scs.rc"
        if scs_rc.is_file():
            scs_txt = read_text(scs_rc)
            scs_new = scs_txt.replace(
                "on post-fs\n    omc_update\n    exec_start scs\n",
                "on post-fs-data\n"
                "    mkdir /data/efs 0775 radio system\n"
                "    mkdir /data/efs/imei 0775 radio system\n"
                "    chown radio system /data/efs/imei/mps_code.dat\n"
                "    chmod 0664 /data/efs/imei/mps_code.dat\n"
                "    restorecon_recursive /data/efs\n"
                "    omc_update\n"
                "    exec_start scs\n",
            ).replace(
                "on property:ro.persistent_properties.ready=true\n    exec_start scs\n",
                "on property:ro.persistent_properties.ready=true\n",
            )
            if scs_new != scs_txt:
                write_text_atomic(scs_rc, scs_new)
                print("[scs.rc] moved omc_update + scs after /data/efs INS seed in post-fs-data")
        efs_imei_dir = pr / "system/efs/imei"
        efs_imei_dir.mkdir(parents=True, exist_ok=True)
        mps_dat = efs_imei_dir / "mps_code.dat"
        if mps_dat.is_file():
            mps_dat.unlink()
        if pfc.is_file():
            ensure_config_line(pfc, r"/efs(/.*)? u:object_r:efs_file:s0", r"/efs(/.*)?")
        if sfc.is_file():
            ensure_config_line(sfc, r"/system/efs(/.*)? u:object_r:efs_file:s0", r"/system/efs(/.*)?")
        if sfs.is_file():
            ensure_config_line(sfs, "system/efs 0 0 0755", "system/efs ")
            ensure_config_line(sfs, "system/efs/imei 1001 1000 0775", "system/efs/imei ")
            ensure_config_line(sfs, "system/efs/imei/mps_code.dat 1001 1000 0664", "system/efs/imei/mps_code.dat")
        if pfc.is_file():
            ensure_config_line(pfc, r"/optics(/.*)? u:object_r:system_file:s0", r"/optics(/.*)?")
            ensure_config_line(pfc, r"/prism(/.*)? u:object_r:system_file:s0", r"/prism(/.*)?")
        if sfc.is_file():
            ensure_config_line(sfc, r"/system/optics(/.*)? u:object_r:system_file:s0", r"/system/optics(/.*)?")
            ensure_config_line(sfc, r"/system/prism(/.*)? u:object_r:system_file:s0", r"/system/prism(/.*)?")
        if sfs.is_file():
            existing_fs = set(read_text(sfs).splitlines())
            add_fs = []
            for top_name in ("optics", "prism"):
                top_dir = pr / "system" / top_name
                if not top_dir.is_dir():
                    continue
                for cur, dirs, files in os.walk(top_dir):
                    rel_dir = Path(cur).relative_to(pr).as_posix()
                    d_line = f"{rel_dir} 0 0 0755"
                    if d_line not in existing_fs:
                        add_fs.append(d_line)
                        existing_fs.add(d_line)
                    for fn in files:
                        rel_f = f"{rel_dir}/{fn}"
                        f_line = f"{rel_f} 0 0 0644"
                        if f_line not in existing_fs:
                            add_fs.append(f_line)
                            existing_fs.add(f_line)
            if add_fs:
                write_text_atomic(sfs, read_text(sfs).rstrip("\n") + "\n" + "\n".join(add_fs) + "\n")
        print(f"[csc] installed optics + prism/etc from {csc_root.name} for global CSC/IMS/Samsung services")
    vendor_bp = sr / "vendor/build.prop"
    if vendor_bp.is_file():
        ensure_config_line(vendor_bp, "nfc.product.support.esim=0", "nfc.product.support.esim=")
        ensure_config_line(vendor_bp, "ro.telephony.sim_slots.count=2", "ro.telephony.sim_slots.count=")

    # Remove eSIM APKs, permission XMLs, and euicc feature declarations so Android does not expose eSIM.
    for esim_rel in (
        "system/system/priv-app/EsimClient",
        "system/system/priv-app/EsimKeyString",
        "system/system/priv-app/EuiccGoogle",
        "system/system/priv-app/EuiccService",
        "system/system/priv-app/KnoxGuard",
        "system/system/priv-app/DigitalKey",
        "system/system/priv-app/SKMSAgent",
        "system/system/priv-app/HdmApk",
        "system/system/priv-app/FotaAgent",
        "system/system/priv-app/SOAgent77",
        "system/system/etc/permissions/privapp-permissions-com.sec.android.soagent.xml",
        "system/system/etc/permissions/privapp-permissions-com.wssyncmldm.xml",
        "system/system/etc/sysconfig/preinstalled-packages-com.sec.android.soagent.xml",
        "system/system/etc/sysconfig/preinstalled-packages-com.wssyncmldm.xml",
        "system/system/etc/permissions/privapp-permissions-com.samsung.euicc.xml",
        "system/system/etc/permissions/privapp-permissions-com.samsung.euicc.mep.xml",
        "system/system/etc/permissions/privapp-permissions-com.samsung.android.app.esimkeystring.xml",
        "system/system/etc/permissions/privapp-permissions-com.samsung.android.app.telephonyui.esimclient.xml",
        "system/system/etc/permissions/privapp-permissions-google-euicc.xml",
        "system/system/etc/default-permissions/default-permissions-com.google.android.euicc.xml",
        "system/system/etc/autoinstalls/autoinstalls-com.google.android.euicc.xml",
        "system/system/etc/sysconfig/preinstalled-packages-com.samsung.euicc.xml",
        "system/system/etc/sysconfig/preinstalled-packages-com.samsung.android.app.esimkeystring.xml",
        "system/system/etc/sysconfig/preinstalled-packages-com.samsung.android.app.telephonyui.esimclient.xml",
    ):
        ep = pr / esim_rel
        if ep.is_dir():
            shutil.rmtree(ep, ignore_errors=True)
        elif ep.is_file():
            ep.unlink(missing_ok=True)
    print("[carrier] removed eSIM packages/euicc features + installed customer_carrier_feature.json (ADD_5GONLY)")

    # Full Samsung identity in vendor/build.prop and odm/etc/build.prop
    sam_fp = "samsung/m3qxxx/m3q:17/CP2A.260605.016/S948BXXS7BZL3:user/release-keys"
    id_map = {
        "ro.product.vendor.brand=": "ro.product.vendor.brand=samsung",
        "ro.product.vendor.manufacturer=": "ro.product.vendor.manufacturer=samsung",
        "ro.product.vendor.device=": "ro.product.vendor.device=m3q",
        "ro.product.vendor.name=": "ro.product.vendor.name=m3qxxx",
        "ro.product.vendor.model=": "ro.product.vendor.model=SM-S948B",
        "ro.vendor.build.fingerprint=": f"ro.vendor.build.fingerprint={sam_fp}",
        "ro.vendor.build.security_patch=": "ro.vendor.build.security_patch=2026-12-05",
        "ro.vendor.build.date=": "ro.vendor.build.date=Thu Dec  3 11:20:13 KST 2026",
        "ro.vendor.build.date.utc=": "ro.vendor.build.date.utc=1796264413",
        "ro.vendor.build.id=": "ro.vendor.build.id=CP2A.260605.016",
        "ro.vendor.build.version.incremental=": "ro.vendor.build.version.incremental=S948BXXS7BZL3",
        "ro.vendor.build.version.release=": "ro.vendor.build.version.release=17",
        "ro.vendor.build.version.release_or_codename=": "ro.vendor.build.version.release_or_codename=17",
        "ro.vendor.build.version.sdk=": "ro.vendor.build.version.sdk=37",
        "ro.product.bootimage.brand=": "ro.product.bootimage.brand=samsung",
        "ro.product.bootimage.manufacturer=": "ro.product.bootimage.manufacturer=samsung",
        "ro.product.bootimage.device=": "ro.product.bootimage.device=m3q",
        "ro.product.bootimage.name=": "ro.product.bootimage.name=m3qxxx",
        "ro.product.bootimage.model=": "ro.product.bootimage.model=SM-S948B",
        "ro.bootimage.build.fingerprint=": f"ro.bootimage.build.fingerprint={sam_fp}",
        "ro.product.odm.brand=": "ro.product.odm.brand=samsung",
        "ro.product.odm.manufacturer=": "ro.product.odm.manufacturer=samsung",
        "ro.product.odm.device=": "ro.product.odm.device=m3q",
        "ro.product.odm.name=": "ro.product.odm.name=m3qxxx",
        "ro.product.odm.model=": "ro.product.odm.model=SM-S948B",
        "ro.odm.build.fingerprint=": f"ro.odm.build.fingerprint={sam_fp}",
        "ro.odm.build.date=": "ro.odm.build.date=Thu Dec  3 11:20:13 KST 2026",
        "ro.odm.build.date.utc=": "ro.odm.build.date.utc=1796264413",
        "ro.odm.build.id=": "ro.odm.build.id=CP2A.260605.016",
        "ro.odm.build.version.incremental=": "ro.odm.build.version.incremental=S948BXXS7BZL3",
        "ro.odm.build.version.release=": "ro.odm.build.version.release=17",
        "ro.odm.build.version.release_or_codename=": "ro.odm.build.version.release_or_codename=17",
        "ro.odm.build.version.sdk=": "ro.odm.build.version.sdk=37",
        "ro.product.board=": "ro.product.board=m3q",
        "nfc.product.support.esim=": "nfc.product.support.esim=0",
        "ro.telephony.sim_slots.count=": "ro.telephony.sim_slots.count=2",
    }
    drop_prefixes = (
        "import /proc/tkv",
        "ro.tkv_name=",
        "ro.product.otad.support=",
        "ro.tr_build.bom=",
        "ro.tran.odm.version=",
        "import /mnt/vendor/tr_manifest/build.prop",
    )
    for prop_path in (sr / "vendor/build.prop", sr / "odm/etc/build.prop"):
        if not prop_path.is_file():
            continue
        new_lines = []
        for line in read_text(prop_path).splitlines():
            if line.strip().startswith(drop_prefixes):
                continue
            replaced = False
            for k, v in id_map.items():
                if line.startswith(k):
                    new_lines.append(v)
                    replaced = True
                    break
            if not replaced:
                new_lines.append(line)
        write_text_atomic(prop_path, "\n".join(new_lines) + "\n")

    odm_bp = sr / "odm/etc/build.prop"
    if odm_bp.is_file():
        for line, prefix in (
            ("ro.product.brand=samsung", "ro.product.brand="),
            ("ro.product.manufacturer=samsung", "ro.product.manufacturer="),
            ("ro.product.device=m3q", "ro.product.device="),
            ("ro.vendor.audio.usndantitouch=false", "ro.vendor.audio.usndantitouch="),
            ("ro.product.name=m3qxxx", "ro.product.name="),
            ("ro.product.name_for_attestation=m3qxxx", "ro.product.name_for_attestation="),
            ("ro.product.model=SM-S948B", "ro.product.model="),
            ("ro.build.product=m3q", "ro.build.product="),
            ("ro.build.id=CP2A.260605.016", "ro.build.id="),
            ("ro.build.display.id=CP2A.260605.016.S948BXXS7BZL3", "ro.build.display.id="),
            ("ro.build.version.incremental=S948BXXS7BZL3", "ro.build.version.incremental="),
            ("ro.build.date=Thu Dec  3 11:20:13 KST 2026", "ro.build.date="),
            ("ro.build.date.utc=1796264413", "ro.build.date.utc="),
            ("ro.build.version.release_or_codename=17", "ro.build.version.release_or_codename="),
            ("ro.build.version.base_os=samsung/m3qxxx/m3q:17/CP2A.260605.016/S948BXXU5BZJA_OXM5BZJA:user/release-keys", "ro.build.version.base_os="),
            ("ro.odm.tr_nfc.feature.support=1", "ro.odm.tr_nfc.feature.support="),
            ("ro.bootloader=S948BXXS7BZL3", "ro.bootloader="),
            (f"ro.build.fingerprint={sam_fp}", "ro.build.fingerprint="),
            ("ro.product.system_dlkm.brand=samsung", "ro.product.system_dlkm.brand="),
            ("ro.product.system_dlkm.manufacturer=samsung", "ro.product.system_dlkm.manufacturer="),
            ("ro.product.system_dlkm.device=m3q", "ro.product.system_dlkm.device="),
            ("ro.product.system_dlkm.name=m3qxxx", "ro.product.system_dlkm.name="),
            ("ro.product.system_dlkm.model=SM-S948B", "ro.product.system_dlkm.model="),
            (f"ro.system_dlkm.build.fingerprint={sam_fp}", "ro.system_dlkm.build.fingerprint="),
            ("ro.product.bootimage.brand=samsung", "ro.product.bootimage.brand="),
            ("ro.product.bootimage.manufacturer=samsung", "ro.product.bootimage.manufacturer="),
            ("ro.product.bootimage.device=m3q", "ro.product.bootimage.device="),
            ("ro.product.bootimage.name=m3qxxx", "ro.product.bootimage.name="),
            ("ro.product.bootimage.model=SM-S948B", "ro.product.bootimage.model="),
            (f"ro.bootimage.build.fingerprint={sam_fp}", "ro.bootimage.build.fingerprint="),
            ("ro.product.vendor_dlkm.brand=samsung", "ro.product.vendor_dlkm.brand="),
            ("ro.product.vendor_dlkm.manufacturer=samsung", "ro.product.vendor_dlkm.manufacturer="),
            ("ro.product.vendor_dlkm.device=m3q", "ro.product.vendor_dlkm.device="),
            ("ro.product.vendor_dlkm.name=m3qxxx", "ro.product.vendor_dlkm.name="),
            ("ro.product.vendor_dlkm.model=SM-S948B", "ro.product.vendor_dlkm.model="),
            (f"ro.vendor_dlkm.build.fingerprint={sam_fp}", "ro.vendor_dlkm.build.fingerprint="),
            ("ro.vendor_dlkm.build.id=CP2A.260605.016", "ro.vendor_dlkm.build.id="),
            ("ro.vendor_dlkm.build.version.incremental=S948BXXS7BZL3", "ro.vendor_dlkm.build.version.incremental="),
            ("ro.vendor_dlkm.build.date=Thu Dec  3 11:20:13 KST 2026", "ro.vendor_dlkm.build.date="),
            ("ro.vendor_dlkm.build.date.utc=1796264413", "ro.vendor_dlkm.build.date.utc="),
            ("ro.vendor_dlkm.build.version.release=17", "ro.vendor_dlkm.build.version.release="),
            ("ro.vendor_dlkm.build.version.release_or_codename=17", "ro.vendor_dlkm.build.version.release_or_codename="),
            ("ro.vendor_dlkm.build.version.sdk=37", "ro.vendor_dlkm.build.version.sdk="),
            ("ro.vendor_dlkm.build.version.sdk_full=37.0", "ro.vendor_dlkm.build.version.sdk_full="),
            ("ro.product.odm_dlkm.brand=samsung", "ro.product.odm_dlkm.brand="),
            ("ro.product.odm_dlkm.manufacturer=samsung", "ro.product.odm_dlkm.manufacturer="),
            ("ro.product.odm_dlkm.device=m3q", "ro.product.odm_dlkm.device="),
            ("ro.product.odm_dlkm.name=m3qxxx", "ro.product.odm_dlkm.name="),
            ("ro.product.odm_dlkm.model=SM-S948B", "ro.product.odm_dlkm.model="),
            (f"ro.odm_dlkm.build.fingerprint={sam_fp}", "ro.odm_dlkm.build.fingerprint="),
            ("ro.odm_dlkm.build.id=CP2A.260605.016", "ro.odm_dlkm.build.id="),
            ("ro.odm_dlkm.build.version.incremental=S948BXXS7BZL3", "ro.odm_dlkm.build.version.incremental="),
            ("ro.odm_dlkm.build.date=Thu Dec  3 11:20:13 KST 2026", "ro.odm_dlkm.build.date="),
            ("ro.odm_dlkm.build.date.utc=1796264413", "ro.odm_dlkm.build.date.utc="),
            ("ro.odm_dlkm.build.version.release=17", "ro.odm_dlkm.build.version.release="),
            ("ro.odm_dlkm.build.version.release_or_codename=17", "ro.odm_dlkm.build.version.release_or_codename="),
            ("ro.odm_dlkm.build.version.sdk=37", "ro.odm_dlkm.build.version.sdk="),
            ("ro.odm_dlkm.build.version.sdk_full=37.0", "ro.odm_dlkm.build.version.sdk_full="),
        ):
            ensure_config_line(odm_bp, line, prefix)
    fstab_p = sr / "vendor/etc/fstab.mt6895"
    if fstab_p.is_file():
        ft_lines = read_text(fstab_p).splitlines()
        ft_new = [("# " + l if "tr_manifest" in l and not l.lstrip().startswith("#") else l) for l in ft_lines]
        if ft_new != ft_lines:
            write_text_atomic(fstab_p, "\n".join(ft_new) + "\n")
            print("[fstab.mt6895] commented out tr_manifest mount lines")

    print("[identity] removed tr_manifest import and enforced full SM-S948B / samsung / m3q identity")

    # Floating feature fixes: torch brightness, single-camera IDs, remove S Pen & Privacy Display
    _ff_p = pr / "system/system/etc/floating_feature.xml"
    if _ff_p.is_file():
        _ff_t = read_text(_ff_p)
        _ff_reps = [
            ("<SEC_FLOATING_FEATURE_CAMERA_SUPPORT_TORCH_BRIGHTNESS_LEVEL>TRUE</SEC_FLOATING_FEATURE_CAMERA_SUPPORT_TORCH_BRIGHTNESS_LEVEL>",
             "<SEC_FLOATING_FEATURE_CAMERA_SUPPORT_TORCH_BRIGHTNESS_LEVEL>FALSE</SEC_FLOATING_FEATURE_CAMERA_SUPPORT_TORCH_BRIGHTNESS_LEVEL>"),
            ("<SEC_FLOATING_FEATURE_CAMERA_SUPPORT_LOGICAL_CAMERA>true</SEC_FLOATING_FEATURE_CAMERA_SUPPORT_LOGICAL_CAMERA>",
             "<SEC_FLOATING_FEATURE_CAMERA_SUPPORT_LOGICAL_CAMERA>false</SEC_FLOATING_FEATURE_CAMERA_SUPPORT_LOGICAL_CAMERA>"),
            ("<SEC_FLOATING_FEATURE_CAMERA_CONFIG_CAMID_TELE2>54</SEC_FLOATING_FEATURE_CAMERA_CONFIG_CAMID_TELE2>",
             "<SEC_FLOATING_FEATURE_CAMERA_CONFIG_CAMID_TELE2>-1</SEC_FLOATING_FEATURE_CAMERA_CONFIG_CAMID_TELE2>"),
            ("<SEC_FLOATING_FEATURE_CAMERA_CONFIG_CAMID_TELE_STANDARD_CROP>52</SEC_FLOATING_FEATURE_CAMERA_CONFIG_CAMID_TELE_STANDARD_CROP>",
             "<SEC_FLOATING_FEATURE_CAMERA_CONFIG_CAMID_TELE_STANDARD_CROP>-1</SEC_FLOATING_FEATURE_CAMERA_CONFIG_CAMID_TELE_STANDARD_CROP>"),
            ("<SEC_FLOATING_FEATURE_CAMERA_CONFIG_CAMID_UW>58</SEC_FLOATING_FEATURE_CAMERA_CONFIG_CAMID_UW>",
             "<SEC_FLOATING_FEATURE_CAMERA_CONFIG_CAMID_UW>-1</SEC_FLOATING_FEATURE_CAMERA_CONFIG_CAMID_UW>"),
            ("<SEC_FLOATING_FEATURE_CAMERA_CONFIG_CAMID_WIDE>56</SEC_FLOATING_FEATURE_CAMERA_CONFIG_CAMID_WIDE>",
             "<SEC_FLOATING_FEATURE_CAMERA_CONFIG_CAMID_WIDE>-1</SEC_FLOATING_FEATURE_CAMERA_CONFIG_CAMID_WIDE>"),
            ("<SEC_FLOATING_FEATURE_CAMERA_SUPPORT_PRIVACY_TOGGLE>TRUE</SEC_FLOATING_FEATURE_CAMERA_SUPPORT_PRIVACY_TOGGLE>",
             "<SEC_FLOATING_FEATURE_CAMERA_SUPPORT_PRIVACY_TOGGLE>FALSE</SEC_FLOATING_FEATURE_CAMERA_SUPPORT_PRIVACY_TOGGLE>"),
            ("<SEC_FLOATING_FEATURE_SECURITY_SUPPORT_KNOX_MATRIX_AI_PRIVACY>TRUE</SEC_FLOATING_FEATURE_SECURITY_SUPPORT_KNOX_MATRIX_AI_PRIVACY>",
             "<SEC_FLOATING_FEATURE_SECURITY_SUPPORT_KNOX_MATRIX_AI_PRIVACY>FALSE</SEC_FLOATING_FEATURE_SECURITY_SUPPORT_KNOX_MATRIX_AI_PRIVACY>"),
            (",logical_rear_camera:camera_id=20", ""),
            (",physical_camera_tele:camera_id=52", ""),
            (",physical_camera_tele2:camera_id=54", ""),
        ]
        _ff_t2 = _ff_t
        for _a, _b in _ff_reps:
            _ff_t2 = _ff_t2.replace(_a, _b)
        for _tag in (
            "SEC_FLOATING_FEATURE_COMMON_CONFIG_SPEN_SENSITIVITY_ADJUSTMENT",
            "SEC_FLOATING_FEATURE_FRAMEWORK_CONFIG_SPEN_GARAGE_SPEC",
            "SEC_FLOATING_FEATURE_FRAMEWORK_CONFIG_SPEN_VERSION",
            "SEC_FLOATING_FEATURE_LCD_CONFIG_PRIVACY_DISPLAY",
        ):
            _ff_t2 = re.sub(rf"^\s*<{_tag}>.*?</{_tag}>\r?\n", "", _ff_t2, flags=re.M)
        if _ff_t2 != _ff_t:
            write_text_atomic(_ff_p, _ff_t2)
            print("[floating_feature.xml] updated camera/spen/privacy/torch flags")

    # Disable seamless zoom and multi-lens flags in camera-feature.xml for X6871
    _cf_p = pr / "system/system/cameradata/camera-feature.xml"
    if _cf_p.is_file():
        _cf_t = read_text(_cf_p)
        _cf_t2 = _cf_t.replace('seamless-zoom-support="true"', 'seamless-zoom-support="false"')
        _cf_t2 = _cf_t2.replace('physical-zoom-supported="true"', 'physical-zoom-supported="false"')
        for _cf_flag in (
            "SUPPORT_SEAMLESS_ZOOM", "SUPPORT_PORTRAIT_SEAMLESS_ZOOM", "SUPPORT_FOOD_SEAMLESS_ZOOM",
            "SUPPORT_HYPER_LAPSE_SEAMLESS_ZOOM", "SUPPORT_BACK_WIDE_NORMAL_DUAL_PORTRAIT",
            "SUPPORT_BACK_SECOND_TELE_CAMERA", "SUPPORT_BACK_PORTRAIT_SECOND_TELE_DUAL",
            "SUPPORT_BACK_WIDE_NORMAL_DUAL_PORTRAIT_VIDEO", "SUPPORT_BACK_PORTRAIT_VIDEO_TELE_DUAL",
            "SUPPORT_BACK_WIDE_PRO", "SUPPORT_BACK_TELE_PRO", "SUPPORT_BACK_SECOND_TELE_PRO",
            "SUPPORT_SINGLE_TAKE_MULTI_CAMERA", "SUPPORT_SLOW_MOTION_MULTI_LENS", "SUPPORT_DUAL_BOKEH_EFFECT",
            "SUPPORT_PRO_VIDEO_WIDE_LENS_60FPS", "SUPPORT_PRO_VIDEO_WIDE_LENS_120FPS",
            "SUPPORT_PRO_VIDEO_TELE_LENS_60FPS", "SUPPORT_PRO_VIDEO_SECOND_TELE_LENS_60FPS",
            "SUPPORT_WIDE_LENS_CORRECTION", "SUPPORT_FLASH_IN_WIDE_LENS",
            "SUPPORT_ZOOM_SHORTCUT_WITH_LENS_BUTTON", "SUPPORT_ZOOM_MAP_VIEW",
            "SUPPORT_LIVE_FOCUS_BACK_CAMERA_ANGLE_CHANGE_BY_ZOOM",
        ):
            _cf_t2 = re.sub(rf'(<local\s+name="{_cf_flag}"\s+value=")true(")', r'\g<1>false\g<2>', _cf_t2)
        if _cf_t2 != _cf_t:
            write_text_atomic(_cf_p, _cf_t2)
            print("[camera-feature.xml] disabled seamless-zoom and multi-lens flags")

    # Set 8GB ZRAM natively in vendor/etc/fstab.enableswap
    _zram_fstab = sr / "vendor/etc/fstab.enableswap"
    if _zram_fstab.is_file():
        _zt = read_text(_zram_fstab)
        _zt2 = _zt.replace("zramsize=55%", "zramsize=8589934592")
        if _zt2 != _zt:
            write_text_atomic(_zram_fstab, _zt2)
            print("[fstab.enableswap] set zramsize=8589934592 (8GB)")

    # Remove crashing/unneeded bloat APKs and ODM NFC XMLs
    for _rm_dir in (
        pr / "system/system/priv-app/GpuWatchApp",
        pr / "system/system/priv-app/AirCommand",
        pr / "system/system/app/FactoryAirCommandManager",
    ):
        if _rm_dir.exists():
            shutil.rmtree(_rm_dir)
            print(f"[bloat] removed {_rm_dir.name}")
    _odm_perm = sr / "odm/etc/permissions"
    if _odm_perm.is_dir():
        for _nfc_xml in _odm_perm.glob("*nfc*"):
            _nfc_xml.unlink()
            print(f"[odm/nfc] removed {_nfc_xml.name}")

    # Keep imsservice.apk intact (platform-signed sharedUserId=android.uid.system + protected-broadcasts);
    # com.sec.imsservice is disabled via x6871_postboot.sh.

    # Install Stock TranssionCamera + native libs + camera helper jars
    _tcam_local = Path(__file__).resolve().parent / "transsion_camera"
    _tcam_dump = _tcam_local if _tcam_local.is_dir() else (Path(__file__).resolve().parents[1] / "Stock-X6871-Deep-Dump/02_CAMERA")
    _tcam_apk_src = _tcam_dump / "TranssionCamera/TranssionCamera.apk"
    if _tcam_apk_src.is_file():
        _tcam_dir = pr / "system/system/app/TranssionCamera"
        _tcam_lib_dir = _tcam_dir / "lib/arm64"
        _tcam_lib_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(_tcam_apk_src, _tcam_dir / "TranssionCamera.apk")
        os.chmod(_tcam_dir / "TranssionCamera.apk", 0o644)
        for _so in (_tcam_dump / "tr_product_lib64").glob("*.so"):
            shutil.copy2(_so, _tcam_lib_dir / _so.name)
            os.chmod(_tcam_lib_dir / _so.name, 0o644)
            ensure_config_line(sfc, rf"/system/app/TranssionCamera/lib/arm64/{re.escape(_so.name)} u:object_r:system_file:s0", f"/system/app/TranssionCamera/lib/arm64/{re.escape(_so.name)} ")
            ensure_config_line(sfs, f"system/system/app/TranssionCamera/lib/arm64/{_so.name} 0 0 0644", f"system/system/app/TranssionCamera/lib/arm64/{_so.name} ")
        ensure_config_line(sfc, r"/system/app/TranssionCamera(/.*)? u:object_r:system_file:s0", r"/system/app/TranssionCamera(/.*)? ")
        ensure_config_line(sfs, "system/system/app/TranssionCamera 0 0 0755", "system/system/app/TranssionCamera ")
        ensure_config_line(sfs, "system/system/app/TranssionCamera/TranssionCamera.apk 0 0 0644", "system/system/app/TranssionCamera/TranssionCamera.apk ")
        ensure_config_line(sfs, "system/system/app/TranssionCamera/lib 0 0 0755", "system/system/app/TranssionCamera/lib ")
        ensure_config_line(sfs, "system/system/app/TranssionCamera/lib/arm64 0 0 0755", "system/system/app/TranssionCamera/lib/arm64 ")
        for _jar in ("camadapter.jar", "batterytempwarnforcamera.jar"):
            _jsrc = _tcam_dump / _jar
            if _jsrc.is_file():
                _jdst = pr / "system/system/framework" / _jar
                shutil.copy2(_jsrc, _jdst)
                os.chmod(_jdst, 0o644)
                ensure_config_line(sfc, rf"/system/framework/{re.escape(_jar)} u:object_r:system_file:s0", f"/system/framework/{re.escape(_jar)} ")
                ensure_config_line(sfs, f"system/system/framework/{_jar} 0 0 0644", f"system/system/framework/{_jar} ")
        _tcam_ovl_src = _tcam_dump / "TranCamera_Overlay_X6871_OP_ui5.apk"
        if _tcam_ovl_src.is_file():
            _tcam_ovl_dir = pr / "product/overlay"
            _tcam_ovl_dir.mkdir(parents=True, exist_ok=True)
            _tcam_ovl_dst = _tcam_ovl_dir / "TranCamera_Overlay_X6871_OP_ui5.apk"
            shutil.copy2(_tcam_ovl_src, _tcam_ovl_dst)
            os.chmod(_tcam_ovl_dst, 0o644)
            _pfc = pr / "config/product_file_contexts"
            _pfs = pr / "config/product_fs_config"
            if _pfc.is_file():
                ensure_config_line(_pfc, r"/product/overlay/TranCamera_Overlay_X6871_OP_ui5\.apk u:object_r:system_file:s0", r"/product/overlay/TranCamera_Overlay_X6871_OP_ui5\.apk ")
            if _pfs.is_file():
                ensure_config_line(_pfs, "product/overlay/TranCamera_Overlay_X6871_OP_ui5.apk 0 0 0644", "product/overlay/TranCamera_Overlay_X6871_OP_ui5.apk ")
        print("[TranssionCamera] installed Stock TranssionCamera + overlay + tr_product_lib64 + helper jars")

    # Patch libvkmanager.so AServiceManager_getService() calls -> mov x0, xzr
    # Avoids 30s hang waiting for ISehVaultKeeper/default while keeping getInstance() valid for DmcService.
    _vk_p = pr / "system/system/lib64/libvkmanager.so"
    if _vk_p.is_file():
        _vk_b = bytearray(_vk_p.read_bytes())
        _vk_mov0 = bytes.fromhex("e0031faa")
        _vk_cnt = 0
        for _vk_off, _vk_orig in (
            (0x4984, "ef080094"), (0x4D98, "ea070094"), (0x5254, "bb060094"),
            (0x5504, "0f060094"), (0x5A70, "b4040094"), (0x5E3C, "c1030094"),
            (0x6048, "3e030094"), (0x634C, "7d020094"), (0x6578, "f2010094"),
            (0x6784, "6f010094"), (0x69A4, "e7000094"),
        ):
            if bytes(_vk_b[_vk_off : _vk_off + 4]) == bytes.fromhex(_vk_orig):
                _vk_b[_vk_off : _vk_off + 4] = _vk_mov0
                _vk_cnt += 1
        if _vk_cnt:
            _vk_tmp = _vk_p.with_name(_vk_p.name + ".tmp_ephs")
            _vk_tmp.write_bytes(bytes(_vk_b))
            os.replace(_vk_tmp, _vk_p)
            os.chmod(_vk_p, 0o644)
            print(f"[libvkmanager.so] patched {_vk_cnt} AServiceManager_getService calls -> nullptr")

    # Patch SecNfc.apk SamsungExtension.isJdmProductOrKernelDriverExist()Z -> true
    _nfc_p = pr / "system/system/priv-app/SecNfc/SecNfc.apk"
    if _nfc_p.is_file():
        import hashlib, zlib
        _nb = bytearray(_nfc_p.read_bytes())
        _eocd = _nb.rfind(b"PK\x05\x06")
        if _eocd != -1:
            _cd_sz, _cd_off = struct.unpack_from("<II", _nb, _eocd + 12)
            _p = _cd_off
            while _p < _cd_off + _cd_sz:
                _comp = struct.unpack_from("<H", _nb, _p + 10)[0]
                _crc, _csz, _usz = struct.unpack_from("<III", _nb, _p + 16)
                _nl, _el, _cl = struct.unpack_from("<HHH", _nb, _p + 28)
                _lh = struct.unpack_from("<I", _nb, _p + 42)[0]
                _nm = _nb[_p + 46 : _p + 46 + _nl].decode("utf-8", errors="replace")
                if _nm == "classes.dex" and _comp == 0 and _csz == _usz:
                    _lnl, _lel = struct.unpack_from("<HH", _nb, _lh + 26)
                    _ds = _lh + 30 + _lnl + _lel
                    _dex = bytearray(_nb[_ds : _ds + _usz])
                    if bytes(_dex[0x1475AE : 0x1475B0]) == bytes.fromhex("1203"):
                        _dex[0x1475AE : 0x1475B0] = bytes.fromhex("1213")
                        _dex[12:32] = hashlib.sha1(_dex[32:]).digest()
                        struct.pack_into("<I", _dex, 8, zlib.adler32(_dex[12:]) & 0xFFFFFFFF)
                        _ncrc = zlib.crc32(_dex) & 0xFFFFFFFF
                        _nb[_ds : _ds + _usz] = _dex
                        struct.pack_into("<I", _nb, _lh + 14, _ncrc)
                        struct.pack_into("<I", _nb, _p + 16, _ncrc)
                        _nfc_tmp = _nfc_p.with_name(_nfc_p.name + ".tmp_ephs")
                        _nfc_tmp.write_bytes(bytes(_nb))
                        os.replace(_nfc_tmp, _nfc_p)
                        os.chmod(_nfc_p, 0o644)
                        print(f"[SecNfc.apk] patched isJdmProductOrKernelDriverExist()Z -> true (CRC 0x{_crc:08x} -> 0x{_ncrc:08x})")
                    break
                _p += 46 + _nl + _el + _cl

    # Also copy OneUI dax_param.bin into vendor/firmware if present
    dax_bin_src = pvr / "firmware/dax_param.bin"
    if dax_bin_src.is_file():
        v_fw_dir = sr / "vendor/firmware"
        v_fw_dir.mkdir(parents=True, exist_ok=True)
        copy_unlink(dax_bin_src, v_fw_dir / "dax_param.bin", 0o644)
        ensure_config_line(vfc, r"/(vendor|system/vendor)/firmware/dax_param\.bin u:object_r:vendor_firmware_file:s0", r"/(vendor|system/vendor)/firmware/dax_param\.bin")
        ensure_config_line(vfs, "vendor/firmware/dax_param.bin 0 0 0644", "vendor/firmware/dax_param.bin")
        print("[dolby] installed OneUI vendor/firmware/dax_param.bin")

    # Patch TelephonyUI.apk classes3.dex in-place: always include NR_ONLY (23 = 5G only) in Lj7/a;.a
    tui_apk = pr / "system/system/priv-app/TelephonyUI/TelephonyUI.apk"
    if tui_apk.is_file():
        import hashlib as _hl, struct as _st, zlib as _zl
        tbuf = bytearray(tui_apk.read_bytes())
        teocd = tbuf.rfind(b"PK\x05\x06")
        if teocd != -1:
            tcd_sz, tcd_off = _st.unpack_from("<II", tbuf, teocd + 12)
            tp = tcd_off
            while tp < tcd_off + tcd_sz:
                tcomp = _st.unpack_from("<H", tbuf, tp + 10)[0]
                tcrc, tcsz, tusz = _st.unpack_from("<III", tbuf, tp + 16)
                tnl, tel, tcl = _st.unpack_from("<HHH", tbuf, tp + 28)
                tlh = _st.unpack_from("<I", tbuf, tp + 42)[0]
                tnm = tbuf[tp + 46 : tp + 46 + tnl].decode("utf-8", errors="replace")
                if tnm == "classes3.dex" and tcomp == 0 and tcsz == tusz:
                    tlnl, tlel = _st.unpack_from("<HH", tbuf, tlh + 26)
                    tds = tlh + 30 + tlnl + tlel
                    tdex = bytearray(tbuf[tds : tds + tusz])
                    expected = bytes.fromhex("130018005221dd9c71205aed10000a00380017005522e09c38021300")
                    if bytes(tdex[0x442CC2 : 0x442CC2 + len(expected)]) == expected:
                        tdex[0x442CC2 + 16 : 0x442CC2 + 20] = b"\x00\x00\x00\x00"
                        tdex[0x442CC2 + 24 : 0x442CC2 + 28] = b"\x00\x00\x00\x00"
                        tdex[12:32] = _hl.sha1(tdex[32:]).digest()
                        _st.pack_into("<I", tdex, 8, _zl.adler32(tdex[12:]) & 0xFFFFFFFF)
                        tncrc = _zl.crc32(tdex) & 0xFFFFFFFF
                        tbuf[tds : tds + tusz] = tdex
                        _st.pack_into("<I", tbuf, tlh + 14, tncrc)
                        _st.pack_into("<I", tbuf, tp + 16, tncrc)
                        tui_tmp = tui_apk.with_name(tui_apk.name + ".tmp_ephs")
                        tui_tmp.write_bytes(bytes(tbuf))
                        os.replace(tui_tmp, tui_apk)
                        os.chmod(tui_apk, 0o644)
                        tui_oat = pr / "system/system/priv-app/TelephonyUI/oat/arm64"
                        if tui_oat.is_dir():
                            for op in tui_oat.iterdir():
                                if op.is_file():
                                    op.unlink()
                        print(f"[TelephonyUI.apk] patched Lj7/a;.a to always expose 5G only (NR_ONLY=23) (CRC 0x{tcrc:08x} -> 0x{tncrc:08x})")
                    break
                tp += 46 + tnl + tel + tcl

    # Install Stock MTK ImsService (com.mediatek.ims) + mediatek framework jars + libimsma*.so
    # so VoLTE/VoNR/Calling works globally on MTK modem (ro.vendor.md_auto_setup_ims=1).
    ims_dir = work_dir / "ims_assets"
    if ims_dir.is_dir():
        se_fc = pr / "config/system_ext_file_contexts"
        se_fs = pr / "config/system_ext_fs_config"
        ims_app_dir = pr / "system_ext/priv-app/ImsService"
        ims_app_dir.mkdir(parents=True, exist_ok=True)
        volte_dex_p = ims_dir / "volte_icon_classes2.dex"
        volte_dex_b = volte_dex_p.read_bytes() if volte_dex_p.is_file() else None
        ims_patched = _patch_ims_apk((ims_dir / "ImsService.apk").read_bytes(), volte_dex_b)
        ims_dst = ims_app_dir / "ImsService.apk"
        if ims_dst.exists() or ims_dst.is_symlink():
            ims_dst.unlink()
        ims_dst.write_bytes(ims_patched)
        os.chmod(ims_dst, 0o644)
        ensure_config_line(se_fc, r"/system_ext/priv-app/ImsService(/.*)? u:object_r:system_file:s0", r"/system_ext/priv-app/ImsService")
        ensure_config_line(se_fs, "system_ext/priv-app/ImsService 0 0 0755", "system_ext/priv-app/ImsService")
        ensure_config_line(se_fs, "system_ext/priv-app/ImsService/ImsService.apk 0 0 0644", "system_ext/priv-app/ImsService/ImsService.apk")

        aspa_p = pr / "system/system/etc/sysconfig/allowed-system-preload-apps.xml"
        if aspa_p.is_file():
            aspa_txt = read_text(aspa_p)
            aspa_txt = aspa_txt.replace('    <allowed-system-preload package="com.wssyncmldm"/>\n', "")
            aspa_txt = aspa_txt.replace('    <allowed-system-preload package="com.sec.android.soagent"/>\n', "")
            if "com.mediatek.ims" not in aspa_txt and "</config>" in aspa_txt:
                aspa_txt = aspa_txt.replace("</config>", '    <allowed-system-preload package="com.mediatek.ims"/>\n</config>')
            write_text_atomic(aspa_p, aspa_txt)

        # ImsPreference.isSmsOverIpSupported() is enabled via ISehRadioNetworkIndication::imsPreferenceChanged
        # in seh_radio_sim_hal.cpp so telephony-common.jar stays stock and matches boot-telephony-common.*.
        seapp_p = pr / "system/system/etc/selinux/plat_seapp_contexts"
        if seapp_p.is_file():
            ensure_config_line(seapp_p, "user=_app isPrivApp=true name=com.mediatek.ims domain=radio type=radio_data_file", "user=_app isPrivApp=true name=com.mediatek.ims")

        sc_dir = pr / "system_ext/etc/sysconfig"
        sc_dir.mkdir(parents=True, exist_ok=True)
        copy_unlink(ims_dir / "com.mediatek.ims.config.xml", sc_dir / "com.mediatek.ims.config.xml", 0o644)
        ensure_config_line(se_fc, r"/system_ext/etc/sysconfig/com\.mediatek\.ims\.config\.xml u:object_r:system_file:s0", r"/system_ext/etc/sysconfig/com\.mediatek\.ims\.config\.xml")
        ensure_config_line(se_fs, "system_ext/etc/sysconfig/com.mediatek.ims.config.xml 0 0 0644", "system_ext/etc/sysconfig/com.mediatek.ims.config.xml")

        se_perm = pr / "system_ext/etc/permissions"
        se_perm.mkdir(parents=True, exist_ok=True)
        copy_unlink(ims_dir / "system-ext-permissions-mediatek.xml", se_perm / "system-ext-permissions-mediatek.xml", 0o644)
        ensure_config_line(se_fc, r"/system_ext/etc/permissions/system-ext-permissions-mediatek\.xml u:object_r:system_file:s0", r"/system_ext/etc/permissions/system-ext-permissions-mediatek\.xml")
        ensure_config_line(se_fs, "system_ext/etc/permissions/system-ext-permissions-mediatek.xml 0 0 0644", "system_ext/etc/permissions/system-ext-permissions-mediatek.xml")

        sys_perm = pr / "system/system/etc/permissions"
        sys_perm.mkdir(parents=True, exist_ok=True)
        copy_unlink(ims_dir / "privapp-permissions-mediatek.xml", sys_perm / "privapp-permissions-mediatek.xml", 0o644)
        ensure_config_line(pfc, r"/system/etc/permissions/privapp-permissions-mediatek\.xml u:object_r:system_file:s0", r"/system/etc/permissions/privapp-permissions-mediatek\.xml")
        ensure_config_line(sfc, r"/system/system/etc/permissions/privapp-permissions-mediatek\.xml u:object_r:system_file:s0", r"/system/system/etc/permissions/privapp-permissions-mediatek\.xml")
        ensure_config_line(sfs, "system/system/etc/permissions/privapp-permissions-mediatek.xml 0 0 0644", "system/system/etc/permissions/privapp-permissions-mediatek.xml")

        se_fw = pr / "system_ext/framework"
        se_fw.mkdir(parents=True, exist_ok=True)
        for jfile in sorted((ims_dir / "framework").glob("*.jar")):
            copy_unlink(jfile, se_fw / jfile.name, 0o644)
            esc_j = jfile.name.replace(".", r"\.")
            ensure_config_line(se_fc, rf"/system_ext/framework/{esc_j} u:object_r:system_file:s0", rf"/system_ext/framework/{esc_j}")
            ensure_config_line(se_fs, f"system_ext/framework/{jfile.name} 0 0 0644", f"system_ext/framework/{jfile.name}")

        se_lib = pr / "system_ext/lib64"
        se_lib.mkdir(parents=True, exist_ok=True)
        for lfile in sorted((ims_dir / "lib64").glob("*.so")):
            copy_unlink(lfile, se_lib / lfile.name, 0o644)
            esc_l = lfile.name.replace(".", r"\.")
            ensure_config_line(se_fc, rf"/system_ext/lib64/{esc_l} u:object_r:system_lib_file:s0", rf"/system_ext/lib64/{esc_l}")
            ensure_config_line(se_fs, f"system_ext/lib64/{lfile.name} 0 0 0644", f"system_ext/lib64/{lfile.name}")

        bcp_p = pr / "system/system/etc/classpaths/bootclasspath.pb"
        bcp_mtk_p = ims_dir / "stock_bcp_mediatek.bin"
        if bcp_p.is_file() and bcp_mtk_p.is_file():
            bcp_raw = bcp_p.read_bytes()
            if b"mediatek-ims-base.jar" not in bcp_raw:
                anchor = b"/apex/com.android.i18n/javalib/core-icu4j.jar"
                aidx = bcp_raw.find(anchor)
                if aidx != -1 and aidx >= 4:
                    ins_at = aidx - 4
                    new_bcp = bcp_raw[:ins_at] + bcp_mtk_p.read_bytes() + bcp_raw[ins_at:]
                    bcp_tmp = bcp_p.with_name("bootclasspath.pb.tmp_ephs")
                    bcp_tmp.write_bytes(new_bcp)
                    os.replace(bcp_tmp, bcp_p)
                    os.chmod(bcp_p, 0o644)
                    print("[ims] injected Stock mediatek-*.jar entries into bootclasspath.pb")

        # Patch CarrierConfig.apk res/xml/vendor.xml so ImsResolver binds com.mediatek.ims globally
        cc_apk = pr / "system_ext/priv-app/CarrierConfig/CarrierConfig.apk"
        if cc_apk.is_file():
            import struct as _st, zipfile as _zf
            def _enc_u8(s: str) -> bytes:
                b = s.encode("utf-8")
                u16 = len(s.encode("utf-16-le")) // 2
                u8 = len(b)
                out = bytearray()
                for n in (u16, u8):
                    if n >= 0x80:
                        out.append(((n >> 8) & 0x7F) | 0x80)
                        out.append(n & 0xFF)
                    else:
                        out.append(n)
                out.extend(b)
                out.append(0)
                return bytes(out)
            def _dec_u8(buf: bytes, pos: int):
                b0 = buf[pos]; pos += 1
                if b0 & 0x80: pos += 1
                b1 = buf[pos]; pos += 1
                u8l = ((b1 & 0x7F) << 8) | buf[pos] if (b1 & 0x80) else b1
                if b1 & 0x80: pos += 1
                return buf[pos : pos + u8l].decode("utf-8"), pos + u8l + 1

            with _zf.ZipFile(cc_apk, "r") as zin:
                vxml_orig = zin.read("res/xml/vendor.xml")
                entries = [(info, zin.read(info.filename)) for info in zin.infolist()]

            sp_type, sp_hdr, sp_size, sp_cnt, style_cnt, flags, str_start, style_start = _st.unpack_from("<HHIIIIII", vxml_orig, 8)
            if sp_type == 0x0001 and (flags & 0x100) and style_cnt == 0:
                offs = list(_st.unpack_from(f"<{sp_cnt}I", vxml_orig, 36))
                base = 8 + str_start
                strs = []
                for o in offs:
                    s, _ = _dec_u8(vxml_orig, base + o)
                    strs.append("com.mediatek.ims" if s == "com.sec.imsservice" else s)
                def _es(s: str) -> int:
                    if s in strs: return strs.index(s)
                    strs.append(s)
                    return len(strs) - 1
                i_cc = _es("carrier_config")
                i_st = _es("string")
                i_bt = _es("boolean")
                i_na = _es("name")
                i_va = _es("value")
                i_mtk = _es("com.mediatek.ims")
                sks = [(_es(k), i_mtk) for k in ("config_ims_package_override_string", "config_ims_mmtel_package_override_string", "config_ims_rcs_package_override_string")]
                bks = [(_es(k), True) for k in ("carrier_volte_available_bool", "carrier_vt_available_bool", "carrier_wfc_ims_available_bool", "carrier_vonr_available_bool")]
                noffs, sblob = [], bytearray()
                for s in strs:
                    noffs.append(len(sblob))
                    sblob.extend(_enc_u8(s))
                while len(sblob) % 4:
                    sblob.append(0)
                nstr_start = 28 + 4 * len(strs)
                nsp_size = nstr_start + len(sblob)
                sp_chunk = _st.pack("<HHIIIIII", 0x0001, 28, nsp_size, len(strs), 0, flags, nstr_start, 0) + _st.pack(f"<{len(strs)}I", *noffs) + bytes(sblob)
                def _se(ni, attrs):
                    sz = 36 + 20 * len(attrs)
                    b = bytearray(_st.pack("<HHIIIIIHHHHHH", 0x0102, 0x0010, sz, 1, 0xFFFFFFFF, 0xFFFFFFFF, ni, 0x0014, 0x0014, len(attrs), 0, 0, 0))
                    for an, ar, at, ad in attrs:
                        b.extend(_st.pack("<IIIHBBI", 0xFFFFFFFF, an, ar, 8, 0, at, ad))
                    return bytes(b)
                def _ee(ni): return _st.pack("<HHIIIII", 0x0103, 0x0010, 0x0018, 1, 0xFFFFFFFF, 0xFFFFFFFF, ni)
                def _te(si): return _st.pack("<HHIIIIHBBI", 0x0104, 0x0010, 0x001C, 1, 0xFFFFFFFF, si, 8, 0, 0, 0)
                inj = bytearray(_se(i_cc, []))
                for ki, vi in sks:
                    inj.extend(_se(i_st, [(i_na, ki, 0x03, ki)])); inj.extend(_te(vi)); inj.extend(_ee(i_st))
                for ki, bv in bks:
                    inj.extend(_se(i_bt, [(i_na, ki, 0x03, ki), (i_va, 0xFFFFFFFF, 0x12, 1 if bv else 0)])); inj.extend(_ee(i_bt))
                inj.extend(_ee(i_cc))
                rstart = 8 + sp_size
                pos, ins = rstart, None
                while pos < len(vxml_orig):
                    ct, _, csz = _st.unpack_from("<HHI", vxml_orig, pos)
                    if ct == 0x0102:
                        ins = pos + csz
                        break
                    pos += csz
                if ins is not None:
                    rest = vxml_orig[rstart:ins] + bytes(inj) + vxml_orig[ins:]
                    vxml_new = _st.pack("<HHI", 0x0003, 0x0008, 8 + len(sp_chunk) + len(rest)) + sp_chunk + rest
                    import io as _io_cc
                    cc_tmp = cc_apk.with_name("CarrierConfig.apk.tmp_ephs")
                    cc_buf = _io_cc.BytesIO()
                    with _zf.ZipFile(cc_buf, "w") as zout:
                        for info, content in entries:
                            ni = _zf.ZipInfo(info.filename, info.date_time)
                            ni.compress_type = info.compress_type
                            ni.external_attr = info.external_attr
                            zout.writestr(ni, vxml_new if info.filename == "res/xml/vendor.xml" else content)
                    cc_tmp.write_bytes(_sign_apk_v2(cc_buf.getvalue()))
                    os.replace(cc_tmp, cc_apk)
                    os.chmod(cc_apk, 0o644)
                    cc_oat = pr / "system_ext/priv-app/CarrierConfig/oat/arm64"
                    if cc_oat.is_dir():
                        for op in cc_oat.iterdir():
                            if op.is_file():
                                op.unlink()
                    print("[ims] patched CarrierConfig.apk res/xml/vendor.xml -> com.mediatek.ims + VoLTE/VoNR/VT/WFC")
        print("[ims] installed Stock MTK ImsService.apk + mediatek-*.jar + libimsma*.so")

    # Patch vendor/overlay/FrameworkResOverlay/FrameworkResOverlay.apk power_profile.xml (1000 -> 5000 mAh)
    fwo_apk = sr / "vendor/overlay/FrameworkResOverlay/FrameworkResOverlay.apk"
    if fwo_apk.is_file():
        import io as _io, zipfile as _zf2
        fwo_buf = _io.BytesIO()
        patched_fwo = False
        with _zf2.ZipFile(fwo_apk, "r") as zin, _zf2.ZipFile(fwo_buf, "w") as zout:
            for info in zin.infolist():
                if info.filename.startswith("META-INF/"):
                    continue
                data = zin.read(info.filename)
                if info.filename == "res/xml/power_profile.xml" and b"\x04\x041000\x00" in data:
                    data = data.replace(b"\x04\x041000\x00", b"\x04\x045000\x00", 1)
                    patched_fwo = True
                ni = _zf2.ZipInfo(info.filename, info.date_time)
                ni.compress_type = info.compress_type
                ni.external_attr = info.external_attr
                zout.writestr(ni, data)
        if patched_fwo:
            fwo_tmp = fwo_apk.with_name("FrameworkResOverlay.apk.tmp_ephs")
            fwo_tmp.write_bytes(_sign_apk_v2(fwo_buf.getvalue()))
            os.replace(fwo_tmp, fwo_apk)
            os.chmod(fwo_apk, 0o644)
            print("[vendor/overlay] patched FrameworkResOverlay.apk battery.capacity 1000 -> 5000 mAh")

    # Build and install X6871OneUI9PowerOverlay.apk into system_ext/overlay to override
    # m3qxxx's 0..1275 / 2600-nit brightness tables with X6871's 10..255 / 5..550-nit curves.
    fwk_apk = pr / "system/system/framework/framework-res.apk"
    pwr_xml = Path(__file__).resolve().parent / "power_profile.xml"
    pwr_script = Path(__file__).resolve().parent / "build_power_overlay.py"
    pwr_prebuilt = Path(__file__).resolve().parent / "X6871OneUI9PowerOverlay.apk"
    if pwr_prebuilt.is_file() or (fwk_apk.is_file() and pwr_xml.is_file() and pwr_script.is_file()):
        pwr_ovl = pr / "system_ext/overlay/X6871OneUI9PowerOverlay.apk"
        pwr_ovl.parent.mkdir(parents=True, exist_ok=True)
        if pwr_prebuilt.is_file():
            shutil.copy2(pwr_prebuilt, pwr_ovl)
        else:
            subprocess.run(
                [sys.executable, str(pwr_script), str(fwk_apk), str(pwr_xml), str(pwr_ovl)],
                check=True,
            )
        os.chmod(pwr_ovl, 0o644)
        se_fc = pr / "config/system_ext_file_contexts"
        se_fs = pr / "config/system_ext_fs_config"
        if se_fc.is_file():
            ensure_config_line(
                se_fc,
                r"/system_ext/overlay/X6871OneUI9PowerOverlay\.apk u:object_r:vendor_overlay_file:s0",
                r"/system_ext/overlay/X6871OneUI9PowerOverlay\.apk",
            )
        if se_fs.is_file():
            ensure_config_line(
                se_fs,
                "system_ext/overlay/X6871OneUI9PowerOverlay.apk 0 0 0644",
                "system_ext/overlay/X6871OneUI9PowerOverlay.apk",
            )
        print("[display] built + installed system_ext/overlay/X6871OneUI9PowerOverlay.apk")

    print("APPLY_SNAP_DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
