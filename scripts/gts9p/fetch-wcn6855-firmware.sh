#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Fetch the linux-firmware ath11k WCN6855 hw2.0 target firmware at a pinned
# tag and verify it.  hw2.1 (the Galaxy Tab S9+ QCA6490) uses the same files
# upstream (linux-firmware WHENCE links hw2.1 -> hw2.0).
#
# Why not the tablet's own: its Android target firmware (WLAN.HSP.2.0.c11)
# booted under ath11k but crashed into RDDM ~1.4 s after the interface came
# up, every 15-70 s, also with a clean Gen2 link (docs/gts9p/porting-log.md).
# ath11k is developed against the WLAN.HSP.1.1 line shipped here.
#
# Usage: fetch-wcn6855-firmware.sh DEST_DIR
set -euo pipefail

tag=20261019
dest=${1:?usage: $0 DEST_DIR}
base="https://git.kernel.org/pub/scm/linux/kernel/git/firmware/linux-firmware.git/plain/ath11k/WCN6855/hw2.0"

declare -A sha=(
	[amss.bin]=e12b23ddc4b8d2d2a10a651a5d6fdcd00f60fcae884d2cf5dad17627211fcdfd
	[m3.bin]=0c590881870d0e6e98fc7d393ce05690e09287933b1b535e935bf5d98b77713f
	[regdb.bin]=e1b774b1feda4cab01f5a26089124059539fc31544ac34129dce45c8ff26d645
	[board-2.bin]=3a92de58509ee13d417241a6b17be446fa3b0fa938c4cbd8492b1be25ae0f4a7
	[Notice.txt]=770720d03de70ff503c6d9bb6f6932fc7833d078647fe8352c6d5d49d44bbc5f
)

mkdir -p "$dest"
for f in "${!sha[@]}"; do
	if [ ! -f "$dest/$f" ] || \
	   [ "$(sha256sum < "$dest/$f" | cut -d' ' -f1)" != "${sha[$f]}" ]; then
		curl -fsSL -A 'linux-firmware-fetch' -o "$dest/$f.part" "$base/$f?h=$tag"
		mv "$dest/$f.part" "$dest/$f"
	fi
	[ "$(sha256sum < "$dest/$f" | cut -d' ' -f1)" = "${sha[$f]}" ] || {
		echo "fetch-wcn6855-firmware: $f does not match the pinned hash" >&2
		exit 1
	}
done

# The newer "nfa765" usecase build, WLAN.HSP.1.1-04866.5 (linux-firmware
# commit b56c03b6, 2026-03-25).  It accepts Samsung's front-end calibration
# (bdwlang.elf) that 03125 crashes on, which is what makes 5 GHz work
# (docs/gts9p/porting-log.md, 2026-11-15).  Same regdb and Notice as above.
nfa_commit=b56c03b621391558627e3aafe5a8dc32d3997680
declare -A nfa_sha=(
	[amss.bin]=8cb5e63877c7cfdc5002a7d28bc5d7f7d20368183e6f93b12c977bfd0351c7b7
	[m3.bin]=d20460e104b85a7be9cdb5199c4d8b94a9787912e3f920acd845694d4d71f730
)
mkdir -p "$dest/nfa765"
for f in "${!nfa_sha[@]}"; do
	if [ ! -f "$dest/nfa765/$f" ] || \
	   [ "$(sha256sum < "$dest/nfa765/$f" | cut -d' ' -f1)" != "${nfa_sha[$f]}" ]; then
		curl -fsSL -A 'linux-firmware-fetch' -o "$dest/nfa765/$f.part" "$base/nfa765/$f?id=$nfa_commit"
		mv "$dest/nfa765/$f.part" "$dest/nfa765/$f"
	fi
	[ "$(sha256sum < "$dest/nfa765/$f" | cut -d' ' -f1)" = "${nfa_sha[$f]}" ] || {
		echo "fetch-wcn6855-firmware: nfa765/$f does not match the pinned hash" >&2
		exit 1
	}
done
echo "linux-firmware $tag WCN6855 hw2.0 (+ nfa765 $nfa_commit) in $dest"
