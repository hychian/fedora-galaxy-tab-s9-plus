#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Save, flash and restore the four boot partitions (boot, init_boot,
# vendor_boot, dtbo) of a Galaxy Tab S9+ (SM-X810) running TWRP, from the PC
# over ADB.  Only these four partitions are ever written.
#
#   twrp-boot-set.sh backup  DIR   read the current set into DIR (with SHA256SUMS)
#   twrp-boot-set.sh flash   DIR   write DIR/{boot,init_boot,vendor_boot,dtbo}.img
#   twrp-boot-set.sh last-kmsg DIR save /proc/last_kmsg and pstore into DIR
#
# "flash" refuses to run unless a verified backup of the current Android set
# exists in ANDROID_BACKUP_DIR (default ./android-boot-set), checks every
# image's size against its partition, writes with fsync, then reads each
# partition back and compares the full hash.  Restoring Android is simply
# "flash ANDROID_BACKUP_DIR".
set -euo pipefail

cmd=${1:-}
dir=${2:-}
parts="boot init_boot vendor_boot dtbo"

die() { echo "error: $*" >&2; exit 1; }
[ -n "$cmd" ] && [ -n "$dir" ] || die "usage: $0 backup|flash|last-kmsg DIR"

adb get-state >/dev/null 2>&1 || die 'no ADB device'
# TWRP runs as root with /sbin tools; One UI does not have twrp in PATH.
adb shell 'command -v twrp >/dev/null' || die 'the tablet is not in TWRP'
device=$(adb shell getprop ro.product.device | tr -d '\r')
case "$device" in
	gts9p|gts9pwifi) ;;
	*) die "refusing: TWRP reports device '$device', expected gts9p" ;;
esac

part_path() { adb shell "readlink -f /dev/block/by-name/$1" | tr -d '\r'; }
part_size() { adb shell "blockdev --getsize64 $(part_path "$1")" | tr -d '\r'; }
remote_sha() { adb shell "sha256sum $1" | tr -d '\r' | cut -d' ' -f1; }

case "$cmd" in
backup)
	mkdir -p "$dir"
	for p in $parts; do
		path=$(part_path "$p")
		adb shell "dd if=$path of=/tmp/$p.img bs=1M 2>/dev/null"
		adb pull "/tmp/$p.img" "$dir/$p.img" >/dev/null
		[ "$(sha256sum "$dir/$p.img" | cut -d' ' -f1)" = "$(remote_sha "$path")" ] \
			|| die "$p: backup does not match the partition"
		adb shell "rm -f /tmp/$p.img"
		echo "saved $p ($(stat -c %s "$dir/$p.img") bytes)"
	done
	(cd "$dir" && sha256sum boot.img init_boot.img vendor_boot.img dtbo.img > SHA256SUMS)
	echo "backup complete: $dir"
	;;
flash)
	backup=${ANDROID_BACKUP_DIR:-./android-boot-set}
	[ -f "$backup/SHA256SUMS" ] || die "no Android backup in $backup; run '$0 backup $backup' first"
	(cd "$backup" && sha256sum -c --quiet SHA256SUMS) || die "Android backup in $backup is damaged"
	for p in $parts; do
		[ -f "$dir/$p.img" ] || die "missing $dir/$p.img"
		want=$(part_size "$p")
		have=$(stat -c %s "$dir/$p.img")
		[ "$have" -le "$want" ] || die "$p.img is $have bytes, partition is $want"
	done
	for p in $parts; do
		path=$(part_path "$p")
		adb push "$dir/$p.img" "/tmp/$p.img" >/dev/null
		local_sha=$(sha256sum "$dir/$p.img" | cut -d' ' -f1)
		[ "$(remote_sha /tmp/$p.img)" = "$local_sha" ] || die "$p: transfer corrupted"
		adb shell "dd if=/tmp/$p.img of=$path bs=1M conv=fsync 2>/dev/null && sync"
		size=$(stat -c %s "$dir/$p.img")
		back=$(adb shell "dd if=$path bs=1M count=$(( (size + 1048575) / 1048576 )) 2>/dev/null | head -c $size | sha256sum" | tr -d '\r' | cut -d' ' -f1)
		[ "$back" = "$local_sha" ] || die "$p: read-back mismatch; restore with '$0 flash $backup'"
		adb shell "rm -f /tmp/$p.img"
		echo "wrote and verified $p"
	done
	echo "all four partitions written and verified"
	;;
last-kmsg)
	mkdir -p "$dir"
	adb shell 'cat /proc/last_kmsg 2>/dev/null' > "$dir/last_kmsg.txt" || true
	adb shell 'for f in /sys/fs/pstore/*; do [ -f "$f" ] && { echo "== $f"; cat "$f"; }; done 2>/dev/null' \
		> "$dir/pstore.txt" || true
	echo "saved $(wc -l < "$dir/last_kmsg.txt") lines of last_kmsg to $dir"
	;;
*)
	die "unknown command $cmd"
	;;
esac
