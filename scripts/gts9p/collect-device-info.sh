#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Read-only collection of hardware facts from a running, Magisk-rooted
# One UI on the Galaxy Tab S9+ Wi-Fi (SM-X810), run from the host over ADB.
#
# It writes nothing to the tablet except a temporary directory under
# /data/local/tmp, which it removes afterwards.  It does not reboot.
#
# Usage: collect-device-info.sh OUT_DIR
#
# Two output trees:
#   OUT_DIR/info/    hardware facts for the port.  Serial numbers and MAC
#                    addresses are scrubbed from the text files.  Safe to share.
#   OUT_DIR/backup/  raw images of the partitions that cannot be recreated
#                    (efs, sec_efs, persist, param, modemst1/2, fsg, steady)
#                    plus the current boot set and vbmeta.  PRIVATE: these
#                    hold device identity and calibration.  Keep them on your
#                    own disk; the port never needs to read them.
#
# Requires: adb in PATH, USB debugging authorised, and Magisk root granted
# to "Shell" (approve the Magisk prompt on the tablet when it appears).
set -euo pipefail

out=${1:?usage: $0 OUT_DIR}
mkdir -p "$out/info" "$out/backup"
info=$(cd "$out/info" && pwd)
backup=$(cd "$out/backup" && pwd)
tmp=/data/local/tmp/gts9p-info

adb get-state >/dev/null 2>&1 || {
	echo 'no ADB device: enable USB debugging and connect the tablet' >&2
	exit 1
}

model=$(adb shell getprop ro.product.model | tr -d '\r')
[ "$model" = SM-X810 ] || {
	echo "refusing: this script is for the SM-X810, found '$model'" >&2
	exit 1
}
if [ "$(adb shell "su -c 'id -u'" | tr -d '\r')" != 0 ]; then
	echo 'root not granted: approve Shell in Magisk, then run again' >&2
	exit 1
fi

serial=$(adb shell getprop ro.serialno | tr -d '\r')

# Everything below runs on the tablet as root, from a pushed script, so that
# no host shell expansion can change what it does.
device_script=$(mktemp)
trap 'rm -f "$device_script"' EXIT
cat > "$device_script" <<'EOF'
#!/system/bin/sh
tmp=$1
mkdir -p "$tmp/info" "$tmp/backup" "$tmp/info/firmware"
i=$tmp/info
scrub() { grep -viE 'serialno|ap_serial|androidboot\.(uid|mac)|wifimac|btmac|imei'; }

getprop | grep -E '^\[(ro\.(product|boot|build|bootloader|hardware|board|soc)|ro\.vendor\.build)' | scrub > $i/getprop.txt
tr ' ' '\n' < /proc/cmdline | scrub > $i/cmdline.txt
scrub < /proc/bootconfig > $i/bootconfig.txt
cat /proc/version > $i/kernel-version.txt
cp /sys/firmware/fdt $i/live-fdt.dtb
tr -d '\0' < /proc/device-tree/model > $i/dt-model.txt
od -An -tx4 /proc/device-tree/qcom,board-id > $i/dt-board-id.txt
od -An -tx4 /proc/device-tree/qcom,msm-id > $i/dt-msm-id.txt

ls -l /dev/block/by-name/ > $i/by-name.txt
for p in boot init_boot vendor_boot dtbo vbmeta recovery userdata super metadata param; do
	d=$(readlink -f /dev/block/by-name/$p)
	echo "$p $d $(blockdev --getsize64 $d) ro=$(blockdev --getro $d)"
done > $i/partition-sizes.txt
cat /proc/partitions > $i/proc-partitions.txt

dmesg > $i/dmesg.txt
cat /proc/last_kmsg > $i/last_kmsg.txt 2>/dev/null

for f in /sys/class/sec/tsp/*; do
	case "$f" in *cmd*|*raw*|*dump*) continue ;; esac
	[ -f "$f" ] && echo "$f: $(head -c 200 "$f" 2>/dev/null)"
done > $i/sec-tsp.txt
for d in /sys/bus/i2c/devices/*; do echo "$d $(cat $d/name 2>/dev/null)"; done > $i/i2c-devices.txt
for d in /sys/bus/pci/devices/*; do
	echo "$d $(cat $d/vendor) $(cat $d/device) $(cat $d/subsystem_vendor) $(cat $d/subsystem_device)"
done > $i/pci-devices.txt
{ cat /proc/asound/cards; ls /proc/asound; } > $i/asound.txt 2>&1
grep -viE 'serial' /sys/class/power_supply/battery/uevent > $i/battery-uevent.txt 2>/dev/null
lsmod > $i/lsmod.txt 2>/dev/null

cd /vendor/firmware && tar -cf $i/firmware/vendor-firmware.tar \
	qca6490 GTS9P_ANA38407_AMSA24VU05.dat tsp_stm wez01_gts9p.bin \
	hpbtfw21.tlv hpnv21* keyboard_stm cs35l45* 2>/dev/null
cd /vendor/firmware_mnt/image && tar -cf $i/firmware/firmware-mnt.tar adsp* cdsp* 2>/dev/null
cd /vendor/etc && tar -cf $i/firmware/vendor-etc-sensors.tar sensors 2>/dev/null
# The sensor registry One UI generated on this unit (light-sensor factory
# calibration included), read only: the S9+ light sensor needs its entries
# (scripts/gts9p/s9p-light-registry.py).  Per-unit data: keep it private.
cd /mnt/vendor/persist && tar -cf $i/firmware/persist-sensors.tar sensors 2>/dev/null
cd /
sha256sum /vendor/firmware/qca6490/* /vendor/firmware/*.dat \
	/vendor/firmware/tsp_stm/* /vendor/firmware_mnt/image/adsp.mdt \
	> $i/firmware/sha256.txt 2>/dev/null

for p in efs sec_efs persist param modemst1 modemst2 fsg steady vbmeta \
	boot init_boot vendor_boot dtbo recovery; do
	[ -e /dev/block/by-name/$p ] && dd if=/dev/block/by-name/$p of=$tmp/backup/$p.img bs=1048576 2>/dev/null
done
chmod -R a+rX $tmp
EOF

echo "collecting from $model (takes a minute or two)"
adb push "$device_script" /data/local/tmp/gts9p-collect.sh >/dev/null
adb shell "su -c 'rm -rf $tmp; sh /data/local/tmp/gts9p-collect.sh $tmp'"

adb pull "$tmp/info/." "$info/" >/dev/null
adb pull "$tmp/backup/." "$backup/" >/dev/null
adb shell "su -c 'rm -rf $tmp /data/local/tmp/gts9p-collect.sh'"

# Scrub what the device-side filter cannot see: the serial anywhere in text,
# and /chosen in the live device tree.
if [ -n "$serial" ]; then
	# grep exits 1 when nothing matches; that is the good case, not an error.
	{ grep -rlI -- "$serial" "$info" 2>/dev/null || true; } | while read -r f; do
		sed -i "s/$serial/SERIAL/g" "$f"
	done
fi
if command -v dtc >/dev/null; then
	dtc -q -I dtb -O dts "$info/live-fdt.dtb" \
		| grep -viE 'serialno|ap_serial|androidboot\.(uid|mac)|mac-address' \
		> "$info/live-fdt.dts"
	[ -z "$serial" ] || sed -i "s/$serial/SERIAL/g" "$info/live-fdt.dts"
	dtc -q -I dts -O dtb -o "$info/live-fdt.dtb" "$info/live-fdt.dts"
else
	rm -f "$info/live-fdt.dtb"
	echo 'dtc not found: live device tree not kept (it would carry the serial)' >&2
fi

(cd "$backup" && sha256sum ./*.img > SHA256SUMS)
chmod -R go-rwx "$backup"
echo "facts:   $info"
echo "backup:  $backup  (private, keep it safe)"
cat "$info/dt-model.txt"; echo
