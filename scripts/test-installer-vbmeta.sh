#!/bin/sh
# SPDX-License-Identifier: MIT
#
# Regression test for the S9+ installer's vbmeta decision
# (configs/twrp/gts9p/ubuntu-update-binary).  The installer must keep any
# vbmeta whose verification is already disabled -- the port's unsigned flags-2
# image, or LineageOS's own signed flags-3 image -- because replacing it
# changes the verified-boot key and Android loses its data keys.
#
# It runs only the installer's vbmeta block, with blockdev, abort and the
# partition replaced by stand-ins.  Nothing on the host is read or written.
#
#   sh scripts/test-installer-vbmeta.sh
set -eu

repo=$(cd "$(dirname "$0")/.." && pwd)
installer=$repo/configs/twrp/gts9p/ubuntu-update-binary
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

# The block runs from VBMETA_TARGET= to the fi that closes the decision.
awk '/^VBMETA_TARGET=/ { on = 1 } on { print } on && /^fi$/ { exit }' \
	"$installer" > "$tmp/block.sh"
grep -q SKIP_VBMETA "$tmp/block.sh" || { echo "FAIL: vbmeta block not found"; exit 1; }

fails=0
# case: flags(hex) read-only expected
check() {
	flags=$1 ro=$2 want=$3
	# A 256-byte fake vbmeta with the given big-endian flags at offset 120.
	head -c 120 /dev/zero > "$tmp/vbmeta"
	printf "$(echo "$flags" | sed 's/../\\x&/g')" >> "$tmp/vbmeta"
	head -c 132 /dev/zero >> "$tmp/vbmeta"
	got=$(
		resolve_part() { echo "$tmp/vbmeta"; }
		blockdev() { echo "$ro"; }
		abort() { echo abort; exit 0; }
		. "$tmp/block.sh"
		if [ "$SKIP_VBMETA" -eq 1 ]; then echo keep; else echo write; fi
	)
	if [ "$got" = "$want" ]; then
		echo "ok   flags $flags read-only=$ro -> $got"
	else
		echo "FAIL flags $flags read-only=$ro -> $got, expected $want"
		fails=$((fails + 1))
	fi
}

check 00000002 0 keep    # the port's own disabled vbmeta
check 00000003 0 keep    # LineageOS's signed vbmeta, verification off
check 00000002 1 keep
check 00000003 1 keep
check 00000000 0 write   # stock One UI: verification on, must be replaced
check 00000001 0 write   # hashtree off only: verification still on
check 00000000 1 abort   # verification on and cannot write: refuse

[ "$fails" -eq 0 ] || { echo "$fails case(s) failed"; exit 1; }
echo "all vbmeta cases passed"
