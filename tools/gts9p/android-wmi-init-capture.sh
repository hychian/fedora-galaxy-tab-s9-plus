#!/system/bin/sh
# android-wmi-init-capture.sh — run on One UI as root. Captures qcacld's WMI
# command log through a full chip power-up: waits for cnss idle shutdown,
# clears the log, polls it continuously while Wi-Fi starts, then saves the
# snapshots (to be merged on the PC). Output: /sdcard/wmi-init/
out=/sdcard/wmi-init; tmp=/data/local/tmp/wmi-init; rm -rf $out $tmp; mkdir -p $out $tmp
mount -t debugfs none /sys/kernel/debug 2>/dev/null
W=/sys/kernel/debug/qca6490/WMI_SOC0_PDEV0
[ -e $W/wmi_command_log ] || { echo "no WMI log in debugfs"; exit 1; }
mark=$(cat /proc/uptime | cut -d' ' -f1)
svc wifi disable
echo "waiting for the chip to power down (up to 120 s)..."
i=0; while [ $i -lt 120 ]; do
  last=$(dmesg | grep "Doing idle shutdown" | tail -1 | sed -E 's/^\[ *([0-9]+)\..*/\1/')
  [ -n "$last" ] && [ "$last" -gt "${mark%.*}" ] && break
  sleep 1; i=$((i+1))
done
[ $i -ge 120 ] && echo "WARNING: no idle shutdown seen; turn off 'Wi-Fi scanning' in Location settings and rerun" | tee $out/warning.txt
sleep 3
echo 0 > $W/wmi_command_log; echo 0 > $W/wmi_event_log
( n=0; end=$(( $(date +%s) + 25 )); now=0
  while [ $now -lt $end ]; do
    cat $W/wmi_command_log > $tmp/c$n.txt; n=$((n+1))
    [ $((n % 50)) -eq 0 ] && now=$(date +%s)
  done; echo $n > $tmp/count ) &
poll=$!
sleep 0.5; svc wifi enable
wait $poll
echo "snapshots: $(cat $tmp/count)"
cat $W/wmi_event_log > $out/wmi_event_log.txt
dmesg > $out/dmesg.txt
sed -i -E 's/([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}/xx:xx:xx:xx:xx:xx/g; s/"[^"]*"/"<removed>"/g' $out/dmesg.txt
tar -C /data/local/tmp -czf $out/snapshots.tgz wmi-init
rm -rf $tmp
echo "done:"; ls -la $out
