#!/bin/sh
# band-test.sh — (root) switch to the 5 GHz NetworkManager profile, log link
# and station stats every 2 s for 60 s to $WLT/5g.log, switch back. If the
# gateway is then unreachable, restore the default firmware path and rebind.
# Env: PROFILE_5G / PROFILE_2G (default: the wireless profiles whose name
# does / does not contain "5g"), ANT, TXP (optional experiments).
W=${WLT:-/home/${SUDO_USER:-$USER}/wlt}; L=$W/5g.log; : > $L; chown "${SUDO_USER:-root}" $L
gw=$(ip -4 route show default dev wlp1s0 | awk '{print $3; exit}')
g5=${PROFILE_5G:-$(nmcli -t -f NAME,TYPE con show | grep wireless | cut -d: -f1 | grep -i 5g | head -1)}
g2=${PROFILE_2G:-$(nmcli -t -f NAME,TYPE con show | grep wireless | cut -d: -f1 | grep -vi 5g | head -1)}
if [ -n "$ANT" ]; then
  ph=phy$(iw dev wlp1s0 info | awk '/wiphy/{print $2}')
  nmcli dev disconnect wlp1s0 >/dev/null 2>&1; ip link set wlp1s0 down
  echo "set antenna $ANT: $(iw phy $ph set antenna $ANT 2>&1 && echo ok)" >> $L
  ip link set wlp1s0 up; iw phy $ph info | grep -i "Configured Antennas" >> $L
fi
[ -n "$TXP" ] && echo "txpower $TXP: $(iw dev wlp1s0 set txpower fixed $TXP 2>&1 && echo ok)" >> $L
nmcli con up "$g5" >/dev/null 2>&1 &
for i in $(seq 30); do sleep 2; { date +%T; iw dev wlp1s0 link | grep -E "freq|signal|bitrate"; iw dev wlp1s0 station dump | grep -E "^\s+signal:|rx packets|tx packets|tx retries|tx failed"; ip -4 -br addr show wlp1s0; } >> $L 2>&1; sync; done
[ -n "$TXP" ] && iw dev wlp1s0 set txpower auto
nmcli con up "$g2" >/dev/null 2>&1
ok=; for i in $(seq 20); do ping -c1 -W2 "$gw" >/dev/null 2>&1 && { ok=1; break; }; sleep 3; done
if [ -z "$ok" ]; then
  echo "watchdog: gateway unreachable, restoring default firmware" >> $L
  echo > /sys/module/firmware_class/parameters/path
  printf %s 0000:01:00.0 > /sys/bus/pci/drivers/ath11k_pci/unbind; sleep 1
  printf %s 0000:01:00.0 > /sys/bus/pci/drivers/ath11k_pci/bind
fi
echo DONE >> $L
