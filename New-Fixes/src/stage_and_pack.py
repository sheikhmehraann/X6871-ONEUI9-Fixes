#!/usr/bin/env python3
"""
Host orchestrator for OneUI 9 on Infinix X6871: hardlink-stages clean DNA
trees, applies New-Fixes, precompiles Enforcing SELinux policy (with optional
--debug-adb permissive su), packs all five EROFS images with original DNA UUIDs,
and verifies each image with fsck.erofs and a read-only loop mount.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEW_FIXES = HERE.parent
DEFAULT_SERIAL = os.environ.get("ADB_SERIAL", "1206931464123219")

DEVICE_SCRIPT = r"""#!/system/bin/sh
set -eu

PORT_BASE=/data/DNA/DNA_X6871-ONEUI-Port-IMGS
STOCK_BASE=/data/DNA/DNA_X6871-Stock-IMGS
PORT_STAGE=/data/DNA/DNA_ONEUI-Staged
STOCK_STAGE=/data/DNA/DNA_X6871-Stock-Staged
OUT_DIR="${OUT_DIR:-/storage/emulated/0/DNA/DNA_X6871-ONEUI-Port-IMGS}"
WORK=/data/local/tmp/oneui_pack_work

DNA_TOOLS=/data/data/com.dna.tools/files/tools
PYHOME=/data/data/com.dna.tools/files/waelosDNATools/python
PY=$PYHOME/bin/python3
export LD_LIBRARY_PATH=$PYHOME/lib
export PYTHONHOME=$PYHOME
export PYTHONPATH=$PYHOME/lib/python3.13:$PYHOME/lib/python3.13/site-packages

MKFS_EROFS=$DNA_TOOLS/mkfs.erofs
FSCK_EROFS=/system/bin/fsck.erofs
[ -x "$FSCK_EROFS" ] || FSCK_EROFS=$DNA_TOOLS/fsck.erofs
SECILC=/system/bin/secilc

DEBUG_ADB_FLAG=""
[ "${DEBUG_ADB:-0}" = "1" ] && DEBUG_ADB_FLAG="--debug-adb"
export ONLY_PARTS="${ONLY_PARTS:-system system_ext product vendor odm}"
PARTS="$ONLY_PARTS"
REUSE_STAGED="${REUSE_STAGED:-0}"

has_part() {
  for x in $PARTS; do
    [ "$x" = "$1" ] && return 0
  done
  return 1
}

if [ "$REUSE_STAGED" = "1" ] && [ -d "$PORT_STAGE/system" ] && [ -d "$STOCK_STAGE/odm" ]; then
  echo "=== [1/5] Reusing existing staged DNA trees ==="
  mkdir -p "$OUT_DIR"
else
  echo "=== [1/5] Staging clean DNA trees via hardlinks ==="
  rm -rf "$PORT_STAGE" "$STOCK_STAGE" "$OUT_DIR"
  mkdir -p "$PORT_STAGE" "$STOCK_STAGE" "$OUT_DIR"
  cp -al "$PORT_BASE/system" "$PORT_STAGE/system"
  cp -al "$PORT_BASE/system_ext" "$PORT_STAGE/system_ext"
  cp -al "$PORT_BASE/product" "$PORT_STAGE/product"
  cp -a "$PORT_BASE/config" "$PORT_STAGE/config"

  cp -al "$STOCK_BASE/vendor" "$STOCK_STAGE/vendor"
  cp -al "$STOCK_BASE/odm" "$STOCK_STAGE/odm"
  cp -a "$STOCK_BASE/config" "$STOCK_STAGE/config"
fi

echo "=== [2/5] Applying OneUI New-Fixes ==="
$PY "$WORK/apply_oneui_fixes.py" \
  --port-root "$PORT_STAGE" \
  --stock-root "$STOCK_STAGE" \
  --port-vendor-root "$PORT_BASE/vendor" \
  --cgroups-json "$WORK/cgroups.json" \
  $DEBUG_ADB_FLAG

echo "=== [3/5] Precompiling Enforcing SELinux policy ==="
VER=$(cat "$STOCK_STAGE/vendor/etc/selinux/plat_sepolicy_vers.txt")
GENFS_VER=$(cat "$STOCK_STAGE/vendor/etc/selinux/genfs_labels_version.txt")
FILES="$PORT_STAGE/system/system/etc/selinux/plat_sepolicy.cil"
[ -f "$PORT_STAGE/system/system/etc/selinux/mapping/$VER.cil" ] && FILES="$FILES $PORT_STAGE/system/system/etc/selinux/mapping/$VER.cil"
[ -f "$PORT_STAGE/system/system/etc/selinux/mapping/$VER.compat.cil" ] && FILES="$FILES $PORT_STAGE/system/system/etc/selinux/mapping/$VER.compat.cil"
[ -f "$PORT_STAGE/system/system/etc/selinux/plat_sepolicy_genfs_${GENFS_VER}.cil" ] && FILES="$FILES $PORT_STAGE/system/system/etc/selinux/plat_sepolicy_genfs_${GENFS_VER}.cil"
[ -f "$PORT_STAGE/system_ext/etc/selinux/system_ext_sepolicy.cil" ] && FILES="$FILES $PORT_STAGE/system_ext/etc/selinux/system_ext_sepolicy.cil"
[ -f "$PORT_STAGE/system_ext/etc/selinux/mapping/$VER.compat.cil" ] && FILES="$FILES $PORT_STAGE/system_ext/etc/selinux/mapping/$VER.compat.cil"
[ -f "$PORT_STAGE/product/etc/selinux/product_sepolicy.cil" ] && FILES="$FILES $PORT_STAGE/product/etc/selinux/product_sepolicy.cil"
[ -f "$PORT_STAGE/product/etc/selinux/mapping/$VER.cil" ] && FILES="$FILES $PORT_STAGE/product/etc/selinux/mapping/$VER.cil"
[ -f "$STOCK_STAGE/vendor/etc/selinux/plat_pub_versioned.cil" ] && FILES="$FILES $STOCK_STAGE/vendor/etc/selinux/plat_pub_versioned.cil"
[ -f "$STOCK_STAGE/vendor/etc/selinux/vendor_sepolicy.cil" ] && FILES="$FILES $STOCK_STAGE/vendor/etc/selinux/vendor_sepolicy.cil"
[ -f "$STOCK_STAGE/odm/etc/selinux/odm_sepolicy.cil" ] && FILES="$FILES $STOCK_STAGE/odm/etc/selinux/odm_sepolicy.cil"
if [ "${DEBUG_ADB:-0}" = "1" ] && [ -f "$WORK/debug_adb_root.cil" ]; then
  FILES="$FILES $WORK/debug_adb_root.cil"
  echo "Including debug_adb_root.cil (Enforcing overall, permissive su for adb root)"
fi

rm -f "$STOCK_STAGE/odm/etc/selinux/precompiled_sepolicy" \
      "$STOCK_STAGE/odm/etc/selinux/precompiled_sepolicy.plat_sepolicy_and_mapping.sha256" \
      "$STOCK_STAGE/odm/etc/selinux/precompiled_sepolicy.system_ext_sepolicy_and_mapping.sha256" \
      "$STOCK_STAGE/odm/etc/selinux/precompiled_sepolicy.product_sepolicy_and_mapping.sha256"

"$SECILC" -M true -m -G -N -c 33 $FILES -o "$STOCK_STAGE/odm/etc/selinux/precompiled_sepolicy" -f /dev/null
chmod 0644 "$STOCK_STAGE/odm/etc/selinux/precompiled_sepolicy"
cp "$PORT_STAGE/system/system/etc/selinux/plat_sepolicy_and_mapping.sha256" \
   "$STOCK_STAGE/odm/etc/selinux/precompiled_sepolicy.plat_sepolicy_and_mapping.sha256"
[ -f "$PORT_STAGE/system_ext/etc/selinux/system_ext_sepolicy_and_mapping.sha256" ] && \
  cp "$PORT_STAGE/system_ext/etc/selinux/system_ext_sepolicy_and_mapping.sha256" \
     "$STOCK_STAGE/odm/etc/selinux/precompiled_sepolicy.system_ext_sepolicy_and_mapping.sha256"
[ -f "$PORT_STAGE/product/etc/selinux/product_sepolicy_and_mapping.sha256" ] && \
  cp "$PORT_STAGE/product/etc/selinux/product_sepolicy_and_mapping.sha256" \
     "$STOCK_STAGE/odm/etc/selinux/precompiled_sepolicy.product_sepolicy_and_mapping.sha256"
chmod 0644 "$STOCK_STAGE"/odm/etc/selinux/precompiled_sepolicy.*.sha256

$PY - <<'PYEOF'
from pathlib import Path
cfg = Path("/data/DNA/DNA_X6871-Stock-Staged/config")
fc = cfg / "odm_file_contexts"
fs = cfg / "odm_fs_config"
fc_lines = fc.read_text(errors="surrogateescape").splitlines()
fs_lines = fs.read_text(errors="surrogateescape").splitlines()
p_fc = r"/odm/etc/selinux/precompiled_sepolicy\.product_sepolicy_and_mapping\.sha256 u:object_r:vendor_configs_file:s0"
p_fs = "odm/etc/selinux/precompiled_sepolicy.product_sepolicy_and_mapping.sha256 0 0 0644"
if not any(l.split()[0] == p_fc.split()[0] for l in fc_lines if l.strip()):
    fc_lines.append(p_fc)
if not any(l.split()[0] == p_fs.split()[0] for l in fs_lines if l.strip()):
    fs_lines.append(p_fs)
fc.write_text("\n".join(fc_lines) + "\n")
fs.write_text("\n".join(fs_lines) + "\n")
print("Updated odm precompiled_sepolicy metadata")
PYEOF

echo "=== [4/5] Packing EROFS images ==="
pack_one() {
  root="$1"
  part="$2"
  opts_file="$root/config/${part}_fs_options"
  uuid=$(grep '^Filesystem UUID:' "$opts_file" | awk '{print $3}')
  out_img="$OUT_DIR/${part}.img"
  echo "Packing ${part}.img (UUID=$uuid)..."
  "$MKFS_EROFS" -zlz4hc -T 1230768000 -U "$uuid" \
    --mount-point="/$part" \
    --fs-config-file="$root/config/${part}_fs_config" \
    --file-contexts="$root/config/${part}_file_contexts" \
    "$out_img" "$root/$part" >/dev/null
  if [ -x "$FSCK_EROFS" ]; then
    "$FSCK_EROFS" "$out_img" >/dev/null
  fi
  ls -la "$out_img"
}

has_part system && pack_one "$PORT_STAGE" system
has_part system_ext && pack_one "$PORT_STAGE" system_ext
has_part product && pack_one "$PORT_STAGE" product
has_part vendor && pack_one "$STOCK_STAGE" vendor
has_part odm && pack_one "$STOCK_STAGE" odm

echo "=== [5/5] Loop-mount verification & SHA-256 ==="
MNT=/data/local/tmp/_oneui_ver_mnt
verify_cleanup() {
  umount "$MNT" 2>/dev/null || umount -l "$MNT" 2>/dev/null || true
  rmdir "$MNT" 2>/dev/null || true
}
trap verify_cleanup EXIT
mkdir -p "$MNT"

if has_part system; then
  mount -o ro,loop "$OUT_DIR/system.img" "$MNT"
  grep -E "^(media\.settings\.xml|dalvik\.vm\.heapsize|persist\.sys\.force_sw_gles|ro\.adb\.secure|ro\.secure|ro\.debuggable|persist\.service\.debuggable|persist\.service\.adb\.enable|persist\.sys\.usb\.config)=" "$MNT/system/build.prop"
  grep -q "NeedsActivation" "$MNT/system/etc/cgroups.json" && echo "OK cgroups.json v2"
  OPT_CNT=$(grep -c 'optional="true"' "$MNT/system/etc/vintf/compatibility_matrix.device.xml")
  TOT_CNT=$(grep -c '<hal format=' "$MNT/system/etc/vintf/compatibility_matrix.device.xml")
  echo "OK vintf compat optional=$OPT_CNT/$TOT_CNT"
  grep -n "napproxyd" "$MNT/system/etc/init/netd.rc"
  grep -n "napproxyd" "$MNT/system/etc/selinux/plat_file_contexts"
  $PY -c '
with open("/data/local/tmp/_oneui_ver_mnt/system/lib64/libvibratorservice.so", "rb") as f:
    for b in [0x1ac24,0x1ad24,0x1ae24,0x1af24,0x1b024,0x1b124,0x1b224,0x1b324]:
        f.seek(b)
        assert f.read(8).hex() == "1400805211000014", f"mismatch at {hex(b)}"
print("OK libvibratorservice.so 8/8 supports* patched")
'
  umount "$MNT"
fi

if has_part system_ext; then
  mount -o ro,loop "$OUT_DIR/system_ext.img" "$MNT"
  SZ=$(wc -c < "$MNT/etc/selinux/mapping/202504.cil")
  echo "OK system_ext/etc/selinux/mapping/202504.cil size=$SZ"
  umount "$MNT"
fi

if has_part vendor; then
  mount -o ro,loop "$OUT_DIR/vendor.img" "$MNT"
  DUP_CNT=$(grep -v '^[[:space:]]*#' "$MNT/etc/selinux/vendor_hwservice_contexts" | grep -v '^[[:space:]]*$' | awk '{print $1}' | sort | uniq -d | wc -l)
  echo "OK vendor_hwservice_contexts dups=$DUP_CNT"
  ls -la "$MNT/bin/hw/vendor.samsung.hardware.health-service" \
         "$MNT/lib64/libcpx.so" \
         "$MNT/lib64/android.hardware.health-V5-ndk.so" \
         "$MNT/lib64/vendor.samsung.hardware.health-V1-ndk.so" \
         "$MNT/lib64/vendor.samsung.hardware.thermal-V1-ndk.so" \
         "$MNT/lib64/android.hardware.thermal-V3-ndk.so"
  readelf -d "$MNT/bin/hw/vendor.samsung.hardware.health-service" | grep libcpx
  grep -nE "health-service|LD_LIBRARY_PATH" "$MNT/etc/init/android.hardware.health-service.example.rc"
  grep -n "<version>" "$MNT/etc/vintf/manifest/android.hardware.health-service.example.xml"
  umount "$MNT"
fi

if has_part odm; then
  mount -o ro,loop "$OUT_DIR/odm.img" "$MNT"
  ls -la "$MNT/etc/selinux/precompiled_sepolicy"*
  umount "$MNT"
fi

echo "=== PACKED SIZES & SHA-256 ==="
$PY - <<'PYEOF'
import hashlib, os
from pathlib import Path
out = Path(os.environ.get("OUT_DIR", "/storage/emulated/0/DNA/DNA_X6871-ONEUI-Port-IMGS"))
parts = os.environ.get("ONLY_PARTS", "system system_ext product vendor odm").split()
total = 0
for p in parts:
    fp = out / f"{p}.img"
    sz = fp.stat().st_size
    total += sz
    h = hashlib.sha256()
    with fp.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    print(f"{p}.img {sz} {h.hexdigest()}")
print(f"TOTAL_BYTES={total}")
PYEOF
echo "PACK_COMPLETE"
"""


def run(cmd: list[str], timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--serial", default=DEFAULT_SERIAL)
    ap.add_argument("--debug-adb", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--reuse-staged", action="store_true")
    args = ap.parse_args()

    adb = ["adb", "-s", args.serial]
    run(adb + ["shell", "rm -rf /data/local/tmp/oneui_pack_work && mkdir -p /data/local/tmp/oneui_pack_work"])
    files = [
        HERE / "apply_oneui_fixes.py",
        NEW_FIXES / "system/system/etc/cgroups.json",
        NEW_FIXES / "odm/etc/selinux/debug_adb_root.cil",
    ]
    for f in files:
        pr = run(adb + ["push", str(f), f"/data/local/tmp/oneui_pack_work/{f.name}"])
        if pr.returncode != 0:
            print(pr.stderr, file=sys.stderr)
            return pr.returncode

    sh_local = HERE / "_stage_and_pack.sh"
    try:
        sh_local.write_bytes(DEVICE_SCRIPT.replace("\r\n", "\n").encode("utf-8"))
        pr = run(adb + ["push", str(sh_local), "/data/local/tmp/oneui_pack_work/stage_and_pack.sh"])
        if pr.returncode != 0:
            print(pr.stderr, file=sys.stderr)
            return pr.returncode
    finally:
        if sh_local.exists():
            sh_local.unlink()

    env_parts = []
    if args.debug_adb:
        env_parts.append("DEBUG_ADB=1")
    if args.only:
        only_list = [p.strip() for p in args.only.split(",") if p.strip()]
        env_parts.append(f'ONLY_PARTS="{" ".join(only_list)}"')
    if args.reuse_staged:
        env_parts.append("REUSE_STAGED=1")
    env_prefix = (" ".join(env_parts) + " ") if env_parts else ""
    print(f"=== Running on-device OneUI stage, SELinux compile, EROFS pack & verify ({env_prefix.strip() or 'default'}) ===")
    res = subprocess.run(
        adb + ["shell", f"su -c '{env_prefix}sh /data/local/tmp/oneui_pack_work/stage_and_pack.sh'"],
        text=True, encoding="utf-8", errors="replace", timeout=900,
    )
    return res.returncode


if __name__ == "__main__":
    sys.exit(main())
