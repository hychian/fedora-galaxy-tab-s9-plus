#!/bin/bash
# SPDX-License-Identifier: MIT
#
# carry_android_set (configs/twrp/ubuntu-update-binary) without a tablet: the
# function is extracted and run with mount, booting_ubuntu and the recovery's
# /tmp replaced by a fake old root filesystem.  No root needed.
#
#   scripts/test-carry-android-set.sh [SHELL]    default: mksh, else sh
set -u
repo=$(cd "$(dirname "$0")/.." && pwd)
shell=${1:-$(command -v mksh || command -v sh)}
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
failures=0
pass() { echo "  PASS  $1"; }
fail() { echo "  FAIL  $1"; failures=$((failures + 1)); }

sed -n '/^carry_android_set() {/,/^}/p' "$repo/configs/twrp/ubuntu-update-binary" > "$w/func.sh"
grep -q '^carry_android_set' "$w/func.sh" || { echo "function not found"; exit 1; }

# $1 = booting Linux (0/1), $2 = number of images in the old Android set
run() {
	rm -rf "$w/old" "$w/tmp"
	mkdir -p "$w/old/var/lib/gts9u-boot-sets/android" "$w/tmp"
	i=0
	for part in boot init_boot vendor_boot dtbo; do
		[ "$i" -lt "$2" ] && head -c 4096 /dev/urandom > "$w/old/var/lib/gts9u-boot-sets/android/$part.img"
		i=$((i + 1))
	done
	echo "One UI 7" > "$w/old/var/lib/gts9u-boot-sets/android/name.txt"
	cat > "$w/run.sh" <<SH
BOOT_SETS_DIR=/var/lib/gts9u-boot-sets
DATA_TARGET=/dev/fake
CARRIED_ANDROID=$w/tmp/gts9u-android-set
ui_print() { echo "ui: \$*"; }
booting_ubuntu() { [ "$1" -eq 1 ]; }
mount() { [ -d "$w/old" ] || return 1; mkdir -p "$w/tmp/gts9u-old-root"; rmdir "$w/tmp/gts9u-old-root"; ln -s "$w/old" "$w/tmp/gts9u-old-root"; }
umount() { rm -f "$w/tmp/gts9u-old-root"; }
df() { echo "Filesystem 1K-blocks Used Available"; echo "tmpfs 1000000 0 900000"; }
mkdir() { case "\$*" in *gts9u-old-root*) return 0 ;; esac; command mkdir "\$@"; }
$(sed "s|old=/tmp/gts9u-old-root|old=$w/tmp/gts9u-old-root|" "$w/func.sh")
carry_android_set
SH
	"$shell" "$w/run.sh"
}

echo "== booting Linux, complete Android set"
out=$(run 1 4)
if [ -f "$w/tmp/gts9u-android-set/dtbo.img" ] &&
   cmp -s "$w/old/var/lib/gts9u-boot-sets/android/boot.img" "$w/tmp/gts9u-android-set/boot.img" &&
   [ "$(cat "$w/tmp/gts9u-android-set/name.txt")" = "One UI 7" ]; then
	pass "the set and its name are carried"
else
	fail "the set was not carried: $out"
fi

echo "== booting Linux, incomplete Android set"
run 1 3 >/dev/null
[ ! -e "$w/tmp/gts9u-android-set" ] && pass "an incomplete set is not carried" || fail "an incomplete set was carried"

echo "== booting Android"
run 0 4 >/dev/null
[ ! -e "$w/tmp/gts9u-android-set" ] && pass "nothing is carried when Android's images are in place" || fail "a set was carried while booting Android"

[ "$failures" -eq 0 ] && echo "all passed" || { echo "$failures failed"; exit 1; }
