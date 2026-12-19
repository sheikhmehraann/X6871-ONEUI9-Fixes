# X6871 OneUI 9 Fixes

Minimal boot fixes for porting Samsung Galaxy M07 / A07x (`SM-M076B`, `a07x`)
OneUI 9.0 (`M076BXXS5CZK4`, Android 17, SDK 37, `CP2A.260605.016`) onto the
Infinix GT 20 Pro (`Infinix-X6871`, MT6895, stock
`X6871-16.3.0.155SP22(IN009PF001AZ)`, GKI 6.12.38).

No donor APKs or JARs are modified.

## Root Cause of Logo Panic

Booting the unmodified OneUI (`system`, `system_ext`, `product`) images with
stock X6871 (`vendor`, `odm`) panicked at the logo in `console-ramoops-0`:

```
init: /system/bin/secilc: Failed to resolve typeattributeset statement at /system_ext/etc/selinux/mapping/202504.cil:536
init: /system/bin/secilc: Failed to resolve AST
init: /system/bin/secilc: Failed to compile cildb: -2
init: /system/bin/secilc exited with status 254
init: InitFatalReboot: signal 6
Kernel panic - not syncing: Attempted to kill init! exitcode=0x00000600
```

OneUI's `system_ext/etc/selinux/mapping/202504.cil` references 461
Samsung-specific `_202504` attributes that do not match stock X6871 vendor.
Omitting and emptying that mapping file lets `secilc -M true -m -G -N -c 33`
compile cleanly into `odm/etc/selinux/precompiled_sepolicy`.

## Summary of Fixes

See `New-Fixes/README.md` for every changed file and value.
