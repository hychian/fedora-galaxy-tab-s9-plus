#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Read how One UI runs the CS35L45 speaker protection on a Magisk-rooted
# Galaxy Tab S9+ (SM-X810), over adb from the host: what Samsung's driver
# holds in /sys/class/cirrus, and what its firmware controls hold before and
# while audio plays (CAL_R, CAL_STATUS, CAL_CHECKSUM, CAL_SET_STATUS,
# CAL_R_SELECTED, CSPL_TEMPERATURE, the VIMON algorithm), together with the
# amplifier routing.  Fedora's attempt was rejected by the firmware
# (docs/porting-log.md, 2026-12-05); this shows what Samsung writes instead.
#
#   capture-oneui-speaker-protection.sh TINYMIX OUT_DIR
#
# TINYMIX is a static aarch64 tinymix (tinyalsa v2.0.0).  It is pushed to
# /data/local/tmp, used only to read mixer controls, and removed at the end;
# nothing else is written on the tablet.  The output holds this unit's
# speaker calibration: keep it private.
#
# Needs adb, USB debugging, and root for Shell granted in Magisk.  When asked,
# play something on the speakers at a low volume (a video, music) until the
# script says it is done.
set -euo pipefail

tinymix=${1:?usage: $0 TINYMIX OUT_DIR}
out=${2:?usage: $0 TINYMIX OUT_DIR}
mkdir -p "$out"
remote=/data/local/tmp/gts9p-tinymix

sh_root() { adb shell "su -c '$1'"; }

adb get-state >/dev/null
model=$(adb shell getprop ro.product.model | tr -d '\r')
case "$model" in
SM-X810*) ;;
*) echo "expected an SM-X810, got '$model'" >&2; exit 1 ;;
esac
sh_root id | grep -q 'uid=0' || { echo "no root: grant Shell in Magisk" >&2; exit 1; }

adb push "$tinymix" "$remote" >/dev/null
trap 'adb shell "su -c \"rm -f $remote\"" >/dev/null 2>&1 || true' EXIT
sh_root "chmod 0755 $remote"

{
	echo "# $(date -Is)  $(adb shell getprop ro.build.display.id | tr -d '\r')"
	echo "## /sys/class/cirrus"
	sh_root 'for d in /sys/class/cirrus/*; do for f in $d/*; do [ -f $f ] && [ -r $f ] && echo "$f = $(cat $f 2>/dev/null | head -c 200)"; done; done'
	echo "## sound cards"
	sh_root 'cat /proc/asound/cards'
} > "$out/sysfs.txt" 2>&1

card=$(sh_root 'cat /proc/asound/cards' | awk '/^ *[0-9]+ \[/ {print $1; exit}')
echo "card $card"

controls() {
	sh_root "$remote -D $card contents" | tr -d '\r' |
		grep -E 'DSP1 Protection|DSP1 (Firmware|Preload|Boot|Enable)|DACPCM|DSP_RX|ASP_TX|PCM Gain|PCM Volume|BBPE|AMP (Enable|Mute)'
}
controls > "$out/controls-idle.txt"
echo "idle: $(wc -l < "$out/controls-idle.txt") controls saved"

echo ">>> Play something on the speakers now, at a low volume, and keep it playing."
read -r -p ">>> Press Enter once it is playing... " _
for i in 1 2 3; do
	controls > "$out/controls-playing-$i.txt"
	sleep 3
done
sh_root 'for d in /sys/class/cirrus/*; do for f in $d/*; do [ -f $f ] && [ -r $f ] && echo "$f = $(cat $f 2>/dev/null | head -c 200)"; done; done' \
	> "$out/sysfs-playing.txt" 2>&1
echo ">>> Done; you can stop the audio."
grep -hE 'CAL_(R|STATUS|CHECKSUM|SET_STATUS|R_SELECTED|AMBIENT)|PL_TEMPERATURE|ON_CAL_STATE|f204 (VSC|ISC)' \
	"$out/controls-playing-3.txt" || true
echo "saved in $out"
