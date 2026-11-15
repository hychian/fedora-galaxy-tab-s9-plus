#!/bin/sh
# modtest.sh FWDIR TAG — (root) swap in $WLT/mod/ath11k{,_pci}.ko (test builds),
# firmware from FWDIR, log to $WLT/modtest.log. Env: MP / PMP extra ath11k /
# ath11k_pci parameters, DBG debug_mask, NONM=1 stop NetworkManager, UP=1 bring
# the interface up by hand. Reboots on a firmware crash; when kept loaded, a
# watchdog reboots if the gateway is unreachable after 150 s.
W=${WLT:-/home/${SUDO_USER:-$USER}/wlt}; L=$W/modtest.log; P=/sys/module/firmware_class/parameters/path
say() { echo "$(date +%T) $*" >> $L; sync; }
start=$(date '+%Y-%m-%d %H:%M:%S'); say "== $2 fw=$1"
gw=$(ip -4 route show default | awk '{print $3; exit}')
[ -n "$NONM" ] && { systemctl stop NetworkManager wpa_supplicant; say "NetworkManager stopped"; }
modprobe -r ath11k_pci ath11k 2>>$L; sleep 1
printf %s "$1" > $P
insmod $W/mod/ath11k.ko ${DBG:+debug_mask=$DBG} $MP 2>>$L; say "params: $MP"; insmod $W/mod/ath11k_pci.ko $PMP 2>>$L
state=timeout; i=0
while [ $i -lt 120 ]; do
  if journalctl -k --since "$start" | grep -q "firmware crashed"; then state=crash; break; fi
  if [ -z "$NONM" ] && [ -e /sys/class/net/wlp1s0 ] && [ $i -ge 15 ]; then state=up; break; fi
  if [ -n "$UP" ] && [ $i -eq 10 ] && [ -e /sys/class/net/wlp1s0 ]; then say "ip link set up"; ip link set wlp1s0 up 2>>$L; fi
  if [ -n "$NONM" ] && [ $i -ge 45 ]; then state=up; break; fi
  sleep 1; i=$((i+1))
done
say "result: $state after ${i}s"
[ $state = crash ] && sleep 8
journalctl -k --since "$start" --no-pager > $W/klog-$2.txt; chown "${SUDO_USER:-root}" $W/klog-$2.txt
for d in /sys/class/devcoredump/devcd*; do [ -e "$d/data" ] && cat "$d/data" > $W/dump-$2.bin && chown "${SUDO_USER:-root}" $W/dump-$2.bin && say "coredump saved ($(stat -c %s $W/dump-$2.bin) bytes)"; done
journalctl -k --since "$start" --no-pager | grep -iE "ath11k" | grep -viE "AER|PCIe Bus|error status|BAR |MSI vectors|enabling" | sed 's/^.*kernel: //' | head -20 >> $L
if [ $state = up ] && [ -z "$NONM" ]; then
  say "kept loaded (watchdog: reboot if $gw unreachable after 150 s)"
  ( sleep 150; ok=; for i in 1 2 3 4 5 6 7 8 9 10; do ping -c1 -W2 "$gw" >/dev/null 2>&1 && { ok=1; break; }; sleep 3; done
    if [ -z "$ok" ]; then say "watchdog: no gateway, rebooting"; sync; systemctl reboot; else say "watchdog: gateway ok"; fi ) &
  exit 0
fi
[ $state = up ] && say "no crash in 45 s with the interface down"
echo > $P; say "restoring stock modules"
if [ $state = crash ]; then say "rebooting $(date +%T)"; sync; systemctl reboot; exit 0; fi
modprobe -r ath11k_pci ath11k; modprobe ath11k_pci; say "stock reloaded"
[ -n "$NONM" ] && systemctl start NetworkManager
