#!/system/bin/sh
# android-wmi-capture.sh — run on One UI as root (Magisk), connected to the
# 5 GHz network. Restarts Wi-Fi and saves qcacld's WMI command/event logs
# (debugfs), its effective ini config and the kernel log to
# /sdcard/wmi-capture. MAC addresses and quoted names are scrubbed.
out=/sdcard/wmi-capture; rm -rf $out; mkdir -p $out
mount -t debugfs none /sys/kernel/debug 2>/dev/null
find /sys/kernel/debug -maxdepth 3 \( -iname "*wmi*" -o -iname "*wlan*" -o -iname "*qca*" -o -iname "*hdd*" \) > $out/debugfs-tree.txt 2>&1
svc wifi disable; sleep 30
svc wifi enable; sleep 45            # power-up, init, reconnect to 5 GHz
dmesg > $out/dmesg.txt
for f in $(find /sys/kernel/debug -maxdepth 4 -type f \( -name "wmi_*log*" -o -name "filtered_wmi_*" -o -name "wmi_enable" -o -name "wmi_log_size" \) 2>/dev/null); do
  n=$(echo "$f" | sed 's|/sys/kernel/debug/||; s|/|_|g')
  timeout 10 cat "$f" > "$out/$n.txt" 2>&1
done
for f in $(find /sys/kernel/debug -maxdepth 4 -type f \( -iname "*config*" -o -iname "*ini*" \) 2>/dev/null | grep -iE "wlan|hdd|qca" ); do
  n=$(echo "$f" | sed 's|/sys/kernel/debug/||; s|/|_|g')
  timeout 10 cat "$f" > "$out/$n.txt" 2>&1
done
for f in $out/*.txt; do
  sed -i -E 's/([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}/xx:xx:xx:xx:xx:xx/g; s/SSID[^,]*/SSID <removed>/g; s/"[^"]*"/"<removed>"/g' "$f"
done
echo "done: $(ls $out | wc -l) files in $out"
ls -la $out
