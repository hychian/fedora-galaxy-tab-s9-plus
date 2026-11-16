#!/system/bin/sh
# android-wifi-capture.sh — run on One UI as root (Magisk). Restarts Wi-Fi so the
# QCA6490 powers up again, then saves cnss2's kernel and IPC logs to
# /sdcard/wifi-capture. Contains no MAC addresses or network names on purpose:
# the MAC and SSID lines are filtered out.
out=/sdcard/wifi-capture; rm -rf $out; mkdir -p $out
mount -t debugfs none /sys/kernel/debug 2>/dev/null
ls /sys/kernel/debug/ipc_logging > $out/ipc-logs-available.txt 2>&1
svc wifi disable; sleep 30          # let the driver shut the chip down
dmesg > $out/dmesg-before.txt
svc wifi enable; sleep 40           # power-up, BDF download, connect
dmesg > $out/dmesg-after.txt
for d in /sys/kernel/debug/ipc_logging/cnss*; do
  [ -d "$d" ] || continue
  timeout 5 cat "$d/log" > "$out/ipc-$(basename $d).txt" 2>&1
done
for p in /sys/module/cnss2/parameters/*; do echo "$p=$(cat $p 2>/dev/null)"; done > $out/cnss2-params.txt
dumpsys wifi | grep -iE "rssi|chain|frequency|link ?speed|tx.?link|rx.?link" | head -40 > $out/dumpsys-wifi.txt
ls -la /data/vendor/conn /data/vendor/wifi /mnt/vendor/efs/wifi > $out/wifi-dirs.txt 2>&1
for f in /data/vendor/conn/.ant.info /mnt/vendor/efs/wifi/.ant.info /data/vendor/wifi/.ant.info; do
  [ -e "$f" ] && echo "$f: $(cat $f)" >> $out/ant.txt
done
# scrub MAC addresses and quoted SSIDs
for f in $out/*.txt; do
  sed -i -E 's/([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}/xx:xx:xx:xx:xx:xx/g; s/SSID[^,]*/SSID <removed>/g; s/"[^"]*"/"<removed>"/g' "$f"
done
echo "done: $(ls $out | wc -l) files in $out"
