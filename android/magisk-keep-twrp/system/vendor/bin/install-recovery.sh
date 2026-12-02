#!/vendor/bin/sh
# Replaced by the gts9p-keep-twrp Magisk module.  The stock script checks the
# recovery partition at every boot and, when it is not the stock recovery
# (e.g. TWRP), rebuilds the stock one from boot and recovery-from-boot.p.
# This one leaves recovery alone.
log -t install_recovery "gts9p-keep-twrp: leaving the recovery partition alone"
exit 0
