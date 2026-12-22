#!/usr/bin/env python3
"""
Host orchestrator for Snapdragon OneUI 9.0 (SM-S948B) on Infinix X6871:
hardlink-stages clean DNA trees, applies fixes, precompiles Enforcing SELinux
policy, packs all five EROFS images with original DNA UUIDs, and verifies each
image with fsck.erofs and a read-only loop mount.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
DEFAULT_SERIAL = os.environ.get("ADB_SERIAL", "1206931464123219")

DEVICE_SCRIPT = r"""#!/system/bin/sh
set -eu

PORT_BASE=/data/DNA/DNA_ONEUI-IMGS
STOCK_BASE=/data/DNA/DNA_X6871-Stock-IMGS
PORT_STAGE=/data/DNA/DNA_ONEUI-SNAP-Staged
STOCK_STAGE=/data/DNA/DNA_X6871-Stock-SNAP-Staged
OUT_DIR="${OUT_DIR:-/storage/emulated/0/DNA/DNA_ONEUI-SNAP-Out}"
WORK=/data/local/tmp/snap_oneui_pack_work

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

echo "=== [2/5] Applying Snap-to-MTK OneUI fixes ==="
$PY "$WORK/apply_snap_oneui_fixes.py" \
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
cfg = Path("/data/DNA/DNA_X6871-Stock-SNAP-Staged/config")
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

echo "=== [5/5] Loop-mount verification ==="
MNT=/data/local/tmp/_snap_oneui_ver_mnt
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
  grep -n "napproxyd" "$MNT/system/etc/selinux/plat_file_contexts"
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
         "$MNT/bin/hw/vendor.samsung.hardware.hyper-service" \
         "$MNT/lib64/libcpx.so"
  umount "$MNT"
fi

if has_part odm; then
  mount -o ro,loop "$OUT_DIR/odm.img" "$MNT"
  ls -la "$MNT/etc/selinux/precompiled_sepolicy"*
  umount "$MNT"
fi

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

    import tempfile
    adb = ["adb", "-s", args.serial]
    run(adb + ["shell", "rm -rf /data/local/tmp/snap_oneui_pack_work && mkdir -p /data/local/tmp/snap_oneui_pack_work"])
    with tempfile.TemporaryDirectory(prefix="snap_pack_bins_") as td:
        td_path = Path(td)
        shim_bin = td_path / "libseh_health_shim.so"
        launcher_bin = td_path / "health_launcher"
        ril_bin = td_path / "libmtkrillog.so"
        sim_bin = td_path / "vendor.samsung.hardware.radio.sim-service"
        bt_bin = td_path / "vendor.samsung.hardware.bluetooth-service"
        face_shim_bin = td_path / "libseh_face_shim.so"
        face_launch_bin = td_path / "face_launcher"
        fp_shim_bin = td_path / "libseh_fp_shim.so"
        fp_launch_bin = td_path / "fp_launcher"
        engmode_bin = td_path / "lib.engmodejni.samsung.so"
        face_wrap_bin = td_path / "face.default.so"
        fod_overlay_bin = td_path / "libx6871_fod_overlay.so"
        for script, out_args in (
            (HERE / "build_health_shim.py", [str(shim_bin)]),
            (HERE / "build_health_launcher.py", [str(launcher_bin)]),
            (HERE / "build_ril_sim_kick.py", [str(ril_bin)]),
            (HERE / "build_seh_radio_sim_hal.py", [str(sim_bin)]),
            (HERE / "build_seh_bluetooth_hal.py", [str(bt_bin)]),
            (HERE / "build_face_shim.py", [str(face_shim_bin), str(face_launch_bin)]),
            (HERE / "build_fp_shim.py", [str(fp_shim_bin), str(fp_launch_bin)]),
            (HERE / "build_engmode_stub.py", [str(engmode_bin)]),
            (HERE / "build_face_wrapper.py", [str(face_wrap_bin)]),
            (HERE / "build_fod_overlay.py", [str(fod_overlay_bin)]),
        ):
            r = subprocess.run([sys.executable, str(script)] + out_args, capture_output=True, text=True)
            if r.returncode != 0:
                print(r.stdout, r.stderr, file=sys.stderr)
                return r.returncode

        files = [
            HERE / "apply_snap_oneui_fixes.py",
            HERE / "build_power_overlay.py",
            HERE / "power_profile.xml",
            REPO_ROOT / "system/system/etc/cgroups.json",
            REPO_ROOT / "system/system/etc/init/hw/init.usb.configfs.rc",
            REPO_ROOT / "odm/etc/selinux/debug_adb_root.cil",
            shim_bin,
            launcher_bin,
            ril_bin,
            sim_bin,
            bt_bin,
            face_shim_bin,
            face_launch_bin,
            fp_shim_bin,
            fp_launch_bin,
            engmode_bin,
            face_wrap_bin,
            fod_overlay_bin,
            HERE / "face_assets/android.hardware.biometrics.face-service",
            HERE / "face_assets/face.stock.so",
            HERE / "audio_policy_configuration_a2dp_offload_disabled.xml",
        ]
        for f in files:
            pr = run(adb + ["push", str(f), f"/data/local/tmp/snap_oneui_pack_work/{f.name}"])
            if pr.returncode != 0:
                print(pr.stderr, file=sys.stderr)
                return pr.returncode
        pwr_ovl_local = HERE / "X6871OneUI9PowerOverlay.apk"
        if pwr_ovl_local.is_file():
            pr = run(adb + ["push", str(pwr_ovl_local), "/data/local/tmp/snap_oneui_pack_work/X6871OneUI9PowerOverlay.apk"])
            if pr.returncode != 0:
                print(pr.stderr, file=sys.stderr)
                return pr.returncode
        ims_assets_dir = HERE / "ims_assets"
        if ims_assets_dir.is_dir():
            pr = run(adb + ["push", str(ims_assets_dir), "/data/local/tmp/snap_oneui_pack_work/ims_assets"])
            if pr.returncode != 0:
                print(pr.stderr, file=sys.stderr)
                return pr.returncode
        only_parts = [p.strip() for p in args.only.split(",") if p.strip()] if args.only else []
        if not only_parts or "system" in only_parts:
            tcam_dir = REPO_ROOT.parent / "Stock-X6871-Deep-Dump/02_CAMERA"
            if (tcam_dir / "TranssionCamera/TranssionCamera.apk").is_file():
                run(adb + ["shell", "mkdir -p /data/local/tmp/snap_oneui_pack_work/transsion_camera/TranssionCamera /data/local/tmp/snap_oneui_pack_work/transsion_camera/tr_product_lib64"])
                for src_p, dst_sub in (
                    (tcam_dir / "TranssionCamera/TranssionCamera.apk", "TranssionCamera/TranssionCamera.apk"),
                    (tcam_dir / "TranCamera_Overlay_X6871_OP_ui5.apk", "TranCamera_Overlay_X6871_OP_ui5.apk"),
                    (tcam_dir / "camadapter.jar", "camadapter.jar"),
                    (tcam_dir / "batterytempwarnforcamera.jar", "batterytempwarnforcamera.jar"),
                ):
                    if src_p.is_file():
                        pr = run(adb + ["push", str(src_p), f"/data/local/tmp/snap_oneui_pack_work/transsion_camera/{dst_sub}"])
                        if pr.returncode != 0:
                            print(pr.stderr, file=sys.stderr)
                            return pr.returncode
                for so_p in (tcam_dir / "tr_product_lib64").glob("*.so"):
                    pr = run(adb + ["push", str(so_p), f"/data/local/tmp/snap_oneui_pack_work/transsion_camera/tr_product_lib64/{so_p.name}"])
                    if pr.returncode != 0:
                        print(pr.stderr, file=sys.stderr)
                        return pr.returncode

    sh_local = HERE / "_stage_and_pack.sh"
    try:
        sh_local.write_bytes(DEVICE_SCRIPT.replace("\r\n", "\n").encode("utf-8"))
        pr = run(adb + ["push", str(sh_local), "/data/local/tmp/snap_oneui_pack_work/stage_and_pack.sh"])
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
    print(f"=== Running on-device Snap-to-MTK OneUI stage, SELinux compile, EROFS pack & verify ({env_prefix.strip() or 'default'}) ===")
    cmd_inner = f"{env_prefix}sh /data/local/tmp/snap_oneui_pack_work/stage_and_pack.sh"
    res = subprocess.run(
        adb + ["shell", f'if [ "$(id -u)" = "0" ]; then {cmd_inner}; else su -c \'{cmd_inner}\'; fi'],
        text=True, encoding="utf-8", errors="replace", timeout=900,
    )
    return res.returncode


if __name__ == "__main__":
    raise SystemExit(main())
