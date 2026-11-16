#!/bin/sh
# bdf-test.sh NAME...  (root, runtime only; part of tools/gts9p/wifi, see docs/gts9p/wifi.md)
# Env: FWSRC=dir with amss.bin/m3.bin/regdb.bin (default: installed set),
#      KEEP=1 keep the candidate loaded, REBOOT_ON_CRASH=1,
#      BSSID_PREFIX=aa:bb:cc:dd:ee  your AP's BSSIDs to report in scans (never commit it)
# For each ~/wlt/cand/NAME.bin: HSP.1.1 with that one-entry board-2.bin via
# firmware_class.path. Records crash/up, scan signals and link. After a crash
# the path goes back to default at once and ath11k's own recovery reloads the
# good firmware: the endpoint is never unbound while it is in RDDM.
W=${WLT:-/home/${SUDO_USER:-$USER}/wlt}; res=$W/results.txt
drv=/sys/bus/pci/drivers/ath11k_pci; param=/sys/module/firmware_class/parameters/path
dev=0000:01:00.0; def=/usr/lib/firmware/ath11k/WCN6855/hw2.1
kl() { journalctl -k --since "$1" --no-pager 2>/dev/null; }
rebind() { [ -e "$drv/$dev" ] && printf %s "$dev" > "$drv/unbind"; sleep 1; printf %s "$dev" > "$drv/bind"; }
freedump() { for d in /sys/class/devcoredump/devcd*; do [ -e "$d/data" ] && echo 1 > "$d/data"; done 2>/dev/null; }
wait_up() { i=0; while [ $i -lt "$1" ]; do [ -e /sys/class/net/wlp1s0 ] && return 0; sleep 1; i=$((i+1)); done; return 1; }
say() { echo "$*" >> $res; sync $res; }
for n in "$@"; do
  root=$W/fw-$n; d=$root/ath11k/WCN6855/hw2.1; rm -rf "$root"; mkdir -p "$d"
  for f in amss.bin m3.bin regdb.bin; do if [ -n "$FWSRC" ] && [ -e "$FWSRC/$f" ]; then cp "$FWSRC/$f" "$d/"; else cp "$def/$f" "$d/"; fi; done
  cp "$W/cand/$n.bin" "$d/board-2.bin"; sync
  freedump; start=$(date '+%Y-%m-%d %H:%M:%S'); say "== $n (start $start)"
  printf %s "$root" > "$param"; rebind
  state=timeout; i=0
  while [ $i -lt 40 ]; do
    if kl "$start" | grep -q "firmware crashed"; then state=crash; break; fi
    if [ -e /sys/class/net/wlp1s0 ] && [ $i -ge 12 ]; then state=up; break; fi
    sleep 1; i=$((i+1))
  done
  [ $state = up ] && kl "$start" | grep -q "firmware crashed" && state=crash
  say "   result: $state"
  kl "$start" | grep ath11k | grep -viE "AER|PCIe Bus|error status|Timeout|BAR |enabling|MSI vectors|wcn6855 hw" | grep -iE "board|bdf|crash|fail|warn|err|fw_version" | head -6 | sed 's/^.*ath11k_pci [^ ]* /   log: /' >> $res
  if [ $state = up ]; then
    sleep 3; s=; for t in 1 2 3 4 5 6; do s=$(iw dev wlp1s0 scan 2>/dev/null) && break; sleep 2; done
    echo "$s" | awk -v pre="$BSSID_PREFIX" '/^BSS /{b=substr($2,1,17)} /freq:/{f=$2} /signal:/{g=$2} /SSID:/{ if (pre != "" && index(b, pre) == 1) print "   scan " f " MHz " g " dBm"}' | sort -u >> $res
    i=0; while [ $i -lt 30 ] && ! iw dev wlp1s0 link | grep -q Connected; do sleep 1; i=$((i+1)); done
    sleep 6; iw dev wlp1s0 station dump | grep -E "^\s+signal:|bitrate" | tr -s '\t ' ' ' | sed 's/^/   link/' >> $res
    if [ -n "$KEEP" ]; then say "   kept loaded (KEEP set)"; exit 0; fi
    echo > "$param"; rebind; wait_up 40 && say "   restored default" || say "   restore: no wlp1s0 yet"
  else
    echo > "$param"; say "   path reset; ath11k cannot recover from a crash during BDF download"
    if [ -n "$REBOOT_ON_CRASH" ]; then say "   rebooting (clean) $(date +%T)"; sync; systemctl reboot; fi
    exit 0
  fi
  sync
done
