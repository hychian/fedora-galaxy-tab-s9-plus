#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Extract the hardware description and vendor files of a stock Samsung
# Galaxy Tab S9+ Wi-Fi (SM-X810, gts9pwifi) firmware into a work directory,
# for analysis only.  Nothing here is flashed or shipped.
#
# Usage: extract-stock-firmware.sh FIRMWARE_DIR OUT_DIR
#   FIRMWARE_DIR holds the AP_*.tar.md5 / BL_*.tar.md5 / CSC_*.tar.md5 files
#   (or directories with their already-unpacked *.lz4 members).
#
# Produces in OUT_DIR:
#   *.img, GTS9PWIFI_*.pit        boot images, dtbo, vbmeta and partition table
#   dtbo/dtboNN.{dtb,dts}         stock board overlays (one per board-id)
#   dtb/dtbNN.{dtb,dts}           stock SoC base DTBs from vendor_boot
#   merged-gts9p-bNN.{dtb,dts}    base DTB with each board overlay applied
#   merged-gts9p-bNN.flat         textual flattening for diffs (fdt-flat.py)
#   nonhlos/                      contents of NON-HLOS.bin (DSP firmware)
#   fs/{vendor,vendor_dlkm,odm}/  extracted EROFS partitions from super
#
# Host tools: lz4 simg2img lpunpack fsck.erofs dtc fdtoverlay
#             unpack_bootimg mcopy python3
set -euo pipefail

fw=$(cd "$1" && pwd)
out=$2
here=$(cd "$(dirname "$0")" && pwd)

for tool in lz4 simg2img lpunpack fsck.erofs dtc fdtoverlay unpack_bootimg \
	mcopy python3 tar; do
	command -v "$tool" >/dev/null || { echo "missing host tool: $tool" >&2; exit 1; }
done

mkdir -p "$out"
out=$(cd "$out" && pwd)
cd "$out"

# Find one member: prefer an unpacked directory, otherwise read it out of the
# Odin tar without unpacking the rest (the AP tar is ~17 GiB).
member() {
	local prefix=$1 name=$2 dest=$3 dir tarball
	dir=$(find "$fw" -maxdepth 1 -type d -name "${prefix}_*" | head -n1)
	if [ -n "$dir" ] && [ -f "$dir/$name.lz4" ]; then
		lz4 -dqf "$dir/$name.lz4" "$dest"
		return
	fi
	tarball=$(find "$fw" -maxdepth 1 -type f -name "${prefix}_*.tar.md5" | head -n1)
	[ -n "$tarball" ] || { echo "no $prefix firmware in $fw" >&2; exit 1; }
	tar -xOf "$tarball" "$name.lz4" | lz4 -dqf - "$dest"
}

for img in boot dtbo init_boot vendor_boot recovery; do
	[ -f "$img.img" ] || member AP "$img.img" "$img.img"
done
[ -f vbmeta.img ] || member BL vbmeta.img vbmeta.img
[ -f NON-HLOS.bin ] || member BL NON-HLOS.bin NON-HLOS.bin

pit=$(find "$fw" -maxdepth 2 -name '*.pit' | head -n1)
if [ -n "$pit" ]; then
	cp -f "$pit" .
else
	csc=$(find "$fw" -maxdepth 1 -type f -name 'CSC_*.tar.md5' | head -n1)
	[ -z "$csc" ] || tar -xf "$csc" --wildcards '*.pit'
fi

# --- device trees ----------------------------------------------------------
mkdir -p dtbo dtb
python3 -I - dtbo.img dtbo <<'EOF'
import struct, sys
d = open(sys.argv[1], 'rb').read()
magic, total, hsz, esz, cnt, off, _, _ = struct.unpack_from('>8I', d, 0)
assert magic == 0xd7b7ab1e, 'not an Android DT table'
for i in range(cnt):
    sz, o = struct.unpack_from('>2I', d, off + i * esz)
    open(f'{sys.argv[2]}/dtbo{i:02d}.dtb', 'wb').write(d[o:o + sz])
EOF
rm -rf un_vendor_boot
unpack_bootimg --boot_img vendor_boot.img --out un_vendor_boot >/dev/null
python3 -I - un_vendor_boot/dtb dtb <<'EOF'
import struct, sys
d = open(sys.argv[1], 'rb').read(); i = n = 0
while i + 8 <= len(d) and struct.unpack_from('>I', d, i)[0] == 0xd00dfeed:
    sz = struct.unpack_from('>I', d, i + 4)[0]
    open(f'{sys.argv[2]}/dtb{n:02d}.dtb', 'wb').write(d[i:i + sz]); i += sz; n += 1
EOF
for f in dtbo/*.dtb dtb/*.dtb; do
	dtc -q -I dtb -O dts -o "${f%.dtb}.dts" "$f"
done

# dtb00 is "Kalama v2 SoC", the retail SM8550 silicon.  Apply every board
# overlay to it so peripherals appear at their real /soc/... paths.
for o in dtbo/*.dtb; do
	board=$(sed -n 's/.*board-id,\([0-9]*\)).*/\1/p' "${o%.dtb}.dts" | head -n1)
	merged=merged-gts9p-b$board
	fdtoverlay -i dtb/dtb00.dtb -o "$merged.dtb" "$o"
	dtc -q -I dtb -O dts -o "$merged.dts" "$merged.dtb"
	python3 -I "$here/fdt-flat.py" "$merged.dtb" | sort > "$merged.flat"
done

# --- DSP firmware (FAT image) ----------------------------------------------
rm -rf nonhlos && mkdir nonhlos
mcopy -s -n -i NON-HLOS.bin ::/ nonhlos/

# --- vendor partitions from super ------------------------------------------
if [ ! -d fs/vendor/etc ]; then
	member AP super.img super.sparse.img
	simg2img super.sparse.img super.raw.img
	rm -f super.sparse.img
	mkdir -p super
	lpunpack -p vendor -p vendor_dlkm -p odm super.raw.img super/
	rm -f super.raw.img
	for p in vendor vendor_dlkm odm; do
		mkdir -p "fs/$p"
		fsck.erofs --extract="fs/$p" "super/$p.img" >/dev/null
	done
fi

echo "extracted into $out"
sha256sum dtbo.img vendor_boot.img boot.img vbmeta.img NON-HLOS.bin
