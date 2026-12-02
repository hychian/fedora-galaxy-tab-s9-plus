# gts9p-keep-twrp (Magisk module)

One UI's `vendor_flash_recovery` service (`/vendor/etc/init/vendor_flash_recovery.rc`)
runs `/vendor/bin/install-recovery.sh` at every boot. When the recovery
partition is not the stock recovery it rebuilds the stock one from `boot` and
`/vendor/recovery-from-boot.p`, overwriting TWRP. This module replaces that
script with a no-op (same label, `vendor_install_recovery_exec`), so TWRP
stays. Nothing is written to any partition; removing the module in Magisk
restores the stock behaviour.

Build: `scripts/gts9p/build-magisk-keep-twrp.sh` → `work/build/out/gts9p-keep-twrp.zip`.
Install: Magisk → Modules → Install from storage, then reboot.
Check after a reboot (`adb shell`, root): `logcat -b all -d | grep install_recovery`
shows `gts9p-keep-twrp: leaving the recovery partition alone`.
