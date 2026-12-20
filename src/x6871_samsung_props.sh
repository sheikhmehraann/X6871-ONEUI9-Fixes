#!/system/bin/sh
R=/data/adb/ksu/bin/resetprop
[ -x "$R" ] || exit 0
"$R" ro.product.name m3qxxx
"$R" ro.product.name_for_attestation m3qxxx
"$R" ro.build.fingerprint samsung/m3qxxx/m3q:17/CP2A.260605.016/S948BXXS7BZL3:user/release-keys
"$R" ro.build.version.base_os samsung/m3qxxx/m3q:17/CP2A.260605.016/S948BXXU5BZJA_OXM5BZJA:user/release-keys
"$R" --delete ro.tr_build.bom
"$R" ro.product.system_dlkm.brand samsung
"$R" ro.product.system_dlkm.device m3q
"$R" ro.product.system_dlkm.manufacturer samsung
"$R" ro.product.system_dlkm.model SM-S948B
"$R" ro.product.system_dlkm.name m3qxxx
"$R" ro.system_dlkm.build.date "Thu Dec  3 11:20:13 KST 2026"
"$R" ro.system_dlkm.build.date.utc 1796264413
"$R" ro.system_dlkm.build.fingerprint samsung/m3qxxx/m3q:17/CP2A.260605.016/S948BXXS7BZL3:user/release-keys
"$R" ro.system_dlkm.build.id CP2A.260605.016
"$R" ro.odm_dlkm.build.date "Thu Dec  3 11:20:13 KST 2026"
"$R" ro.odm_dlkm.build.date.utc 1796264413
"$R" ro.odm_dlkm.build.id CP2A.260605.016
"$R" ro.vendor_dlkm.build.date "Thu Dec  3 11:20:13 KST 2026"
"$R" ro.vendor_dlkm.build.date.utc 1796264413
"$R" ro.vendor_dlkm.build.id CP2A.260605.016
