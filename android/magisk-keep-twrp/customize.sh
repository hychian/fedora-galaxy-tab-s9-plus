# Magisk installs this module's files; the replacement script needs the label
# and mode of the one it replaces, so init can still run its service.
set_perm_recursive "$MODPATH" 0 0 0755 0644
set_perm "$MODPATH/system/vendor/bin/install-recovery.sh" 0 2000 0755 u:object_r:vendor_install_recovery_exec:s0
ui_print "- One UI will no longer restore its stock recovery over TWRP"
