#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Build the SM-X810 Ubuntu installation: boot set, root filesystem and the
# two TWRP ZIPs (UFS split and Ubuntu install), from the published SM-X910
# v2.0.0 release plus this tree's kernel and the owner's tablet firmware.
#
#   - boot.img: this tree's kernel + the gts9pwifi DTB (appended route).
#   - vendor_boot.img: the gts9pwifi DTB and the release command line, with
#     an empty vendor ramdisk (the X910's fragment is WCN7850 Bluetooth
#     firmware; Bluetooth is disabled on the X810 for now).
#   - init_boot.img: the release ramdisk, repackaged; it must come out
#     byte-identical to the release image, which the script checks.
#   - dtbo.img: the deliberately invalid image of the appended-DTB route.
#   - vbmeta.img: the disabled vbmeta already flashed with Heimdall
#     (flash/vbmeta.img); the S9+ installer never rewrites one with flags 2.
#   - rootfs.img: scripts/gts9p/patch-release-rootfs.py on a reflink copy.
#
# Nothing here talks to the tablet.  The output carries the owner's firmware
# and is for that tablet only; keep it out of any public release.
#
# Environment:
#   PORT_DIR      workspace (default: two levels above this repository)
#   RELEASE_DIR   extracted v2.0.0 release ZIP (default $PORT_DIR/work/ultra-release)
#   ANDROID_PERCENT  share of userdata left to Android by the split ZIP (default 50)
set -euo pipefail

repo=$(cd "$(dirname "$0")/../.." && pwd)
port=${PORT_DIR:-$(cd "$repo/.." && pwd)}
release=${RELEASE_DIR:-$port/work/ultra-release}
base=$port/work/build
kernel_out=$base/out/kernel-gts9uwifi
out=$base/out/gts9p-ubuntu
firmware=$port/device-info/info/firmware
vbmeta=$port/flash/vbmeta.img
percent=${ANDROID_PERCENT:-50}
rootfs_label=UBTS9U_UFS

die() { echo "build-ubuntu-bundle: $*" >&2; exit 1; }

# --- inputs ---------------------------------------------------------------
( cd "$release" && sha256sum --quiet -c SHA256SUMS ) || die "release boot images do not match SHA256SUMS"
read -r rootfs_sha rootfs_size _ _ < "$release/ROOTFS-IMAGE"
[ "$(stat -c %s "$release/rootfs.img")" = "$rootfs_size" ] || die "release rootfs.img size"
echo "checking the release rootfs.img hash..."
[ "$(sha256sum < "$release/rootfs.img" | cut -d' ' -f1)" = "$rootfs_sha" ] || die "release rootfs.img hash"
[ "$(sha256sum < "$vbmeta" | cut -d' ' -f1)" = \
  "$(awk '$2=="vbmeta.img"{print $1}' "$port/flash/SHA256SUMS")" ] || die "flash/vbmeta.img hash"
release_kver=$(cat "$kernel_out/kernel.release")
modules=$kernel_out/modules-root/usr/lib/modules/$release_kver
[ -f "$modules/modules.dep" ] || die "no built modules in $modules (BUILD_WIFI_MODULES=1)"
for f in firmware-mnt.tar vendor-firmware.tar vendor-gpu-firmware.tar; do
	[ -f "$firmware/$f" ] || die "missing tablet firmware $firmware/$f"
done

mkdir -p "$out"
tmp=$(mktemp -d "$base/build/gts9p-ubuntu.XXXXXX")
trap 'rm -rf -- "$tmp"' EXIT

# --- the release ramdisk and command line ---------------------------------
python3 -I - "$release/init_boot.img" "$tmp/initramfs.lz4" \
	"$release/vendor_boot.img" "$tmp/release-cmdline.txt" <<'EOF'
import struct, sys
ib = open(sys.argv[1], 'rb').read()
assert ib[:8] == b'ANDROID!' and struct.unpack_from('<I', ib, 40)[0] == 4
size = struct.unpack_from('<I', ib, 12)[0]
open(sys.argv[2], 'wb').write(ib[4096:4096 + size])
vb = open(sys.argv[3], 'rb').read()
assert vb[:8] == b'VNDRBOOT'
open(sys.argv[4], 'w').write(vb[28:28 + 2048].rstrip(b'\0').decode() + '\n')
EOF
cmp -s "$tmp/release-cmdline.txt" <(tr '\n' ' ' < "$repo/configs/vendor_boot/cmdline.txt" | sed 's/[[:space:]]*$//'; echo) \
	|| die "configs/vendor_boot/cmdline.txt differs from the release vendor_boot"
grep -q "root=LABEL=$rootfs_label " "$tmp/release-cmdline.txt" || die "unexpected root= in the release"

# --- boot set -------------------------------------------------------------
rm -rf "$out/bundle"
# hci_qca is built in and probes before the root filesystem is mounted, so
# the QCA6490 Bluetooth firmware rides in the vendor_boot ramdisk, as the
# X910's WCN7850 firmware does in its release.
mkdir -p "$tmp/vendor-overlay/usr/lib/firmware/qca"
tar -xf "$firmware/vendor-firmware.tar" -C "$tmp/vendor-overlay/usr/lib/firmware/qca" \
	--wildcards 'hpbtfw21.tlv' 'hpnv21*'
chmod 0644 "$tmp/vendor-overlay/usr/lib/firmware/qca"/*
UBUNTU_WORKDIR=$base KERNEL_OUT_DIR=$kernel_out \
INITRAMFS_OVERLAY_DIR=$tmp/vendor-overlay \
KERNEL_DTB=$kernel_out/sm8550-samsung-gts9pwifi.dtb \
INITRAMFS=$tmp/initramfs.lz4 CMDLINE_FILE=$repo/configs/vendor_boot/cmdline.txt \
BUNDLE_OUT_DIR=$out/bundle \
	bash "$repo/scripts/build-android-v4-bundle.sh"
# The image must be the release one.  Only the AVB metadata after it may
# differ, by the avbtool release string (the host's is 1.4.0, the release's
# 1.3.0): the payload up to the footer's original_image_size is compared.
payload=$(python3 -I -c 'import struct,sys; d=open(sys.argv[1],"rb").read(); print(struct.unpack_from(">Q", d, len(d)-64+12)[0])' "$release/init_boot.img")
cmp -s -n "$payload" "$out/bundle/init_boot.img" "$release/init_boot.img" \
	|| die "init_boot.img does not reproduce the release image"
# The flashed image is 4096 bytes (avbtool --padding_size 4096); AVB reads
# only what its header declares, and the ZIP format wants the partition size.
install -m 0644 "$vbmeta" "$out/bundle/vbmeta.img"
truncate -s 131072 "$out/bundle/vbmeta.img"
( cd "$out/bundle" && sha256sum boot.img init_boot.img vendor_boot.img dtbo.img vbmeta.img > SHA256SUMS )

# --- root filesystem ------------------------------------------------------
wlan_fw=$port/work/dl/linux-firmware-wcn6855/pinned
bash "$repo/scripts/gts9p/fetch-wcn6855-firmware.sh" "$wlan_fw"
rm -f "$out/rootfs.img"
cp --reflink=auto "$release/rootfs.img" "$out/rootfs.img"
# Optional rebuilt libfprint (scripts/build-libfprint-el721.sh): only its
# shared libraries go in; the release's symlinks already point at them.
extra=()
if [ -n "${LIBFPRINT_DEB:-}" ]; then
	[ -f "$LIBFPRINT_DEB" ] || die "LIBFPRINT_DEB not found: $LIBFPRINT_DEB"
	mkdir -p "$tmp/libfprint-deb" "$tmp/libfprint"
	bsdtar -xf "$LIBFPRINT_DEB" -C "$tmp/libfprint-deb"
	bsdtar -xf "$tmp/libfprint-deb"/data.tar.* -C "$tmp/libfprint-deb"
	install -D -m 0644 "$tmp/libfprint-deb/usr/lib/aarch64-linux-gnu/libfprint-2.so.2.0.0" \
		"$tmp/libfprint/usr/lib/aarch64-linux-gnu/libfprint-2.so.2.0.0"
	# libfprint-2-2 depends on its exact libfprint-2-tod1 build: keep the pair.
	tod_deb=$(dirname "$LIBFPRINT_DEB")/$(basename "$LIBFPRINT_DEB" | sed 's/^libfprint-2-2_/libfprint-2-tod1_/')
	[ -f "$tod_deb" ] || die "missing the matching $tod_deb"
	mkdir -p "$tmp/libfprint-tod-deb"
	bsdtar -xf "$tod_deb" -C "$tmp/libfprint-tod-deb"
	bsdtar -xf "$tmp/libfprint-tod-deb"/data.tar.* -C "$tmp/libfprint-tod-deb"
	install -D -m 0644 "$tmp/libfprint-tod-deb/usr/lib/aarch64-linux-gnu/libfprint-2-tod.so.1" \
		"$tmp/libfprint/usr/lib/aarch64-linux-gnu/libfprint-2-tod.so.1"
	extra=(--extra-tree "$tmp/libfprint")
fi
# Optional rebuilt iio-sensor-proxy (scripts/build-sensor-packages.sh): only
# the daemon goes in, over the release's own 3.9 build of the same source.
if [ -n "${ISP_DEB:-}" ]; then
	[ -f "$ISP_DEB" ] || die "ISP_DEB not found: $ISP_DEB"
	rm -rf "$tmp/isp-deb" "$tmp/isp"
	mkdir -p "$tmp/isp-deb"
	bsdtar -xf "$ISP_DEB" -C "$tmp/isp-deb"
	bsdtar -xf "$tmp/isp-deb"/data.tar.* -C "$tmp/isp-deb"
	install -D -m 0755 "$tmp/isp-deb/usr/libexec/iio-sensor-proxy" "$tmp/isp/usr/libexec/iio-sensor-proxy"
	extra+=(--extra-tree "$tmp/isp")
fi
# Optional adbd for Galaxy Companion's Developer settings
# (scripts/build-gts9u-adbd.sh): the rebuilt daemon and the archive's runtime
# libraries it needs, unpacked like libfprint.  The overlay installs regular
# files only, so a library symlink becomes a copy of the file it names.
if [ -n "${ADBD_DEBS:-}" ]; then
	[ -f "$ADBD_DEBS/gts9u-adbd.SHA256SUMS" ] || die "no gts9u-adbd.SHA256SUMS in $ADBD_DEBS"
	( cd "$ADBD_DEBS" && sha256sum -c --quiet gts9u-adbd.SHA256SUMS ) \
		|| die "gts9u-adbd packages do not match their SHA256SUMS"
	rm -rf "$tmp/adbd-deb" "$tmp/adbd"
	mkdir -p "$tmp/adbd"
	while read -r _sum deb; do
		d=$tmp/adbd-deb/$(basename "$deb" .deb)
		mkdir -p "$d"
		bsdtar -xf "$ADBD_DEBS/$deb" -C "$d"
		bsdtar -xf "$d"/data.tar.* -C "$tmp/adbd"
	done < "$ADBD_DEBS/gts9u-adbd.SHA256SUMS"
	while read -r link; do
		target=$(readlink -f "$link" || true)
		if [ -n "$target" ] && [ -f "$target" ] && [ "${target#"$tmp/adbd"/}" != "$target" ]; then
			cp --remove-destination -- "$target" "$link"
		else
			rm -f -- "$link"   # points outside the tree: nothing to copy
		fi
	done < <(find "$tmp/adbd" -type l)
	[ -x "$tmp/adbd/usr/libexec/gts9u-adbd/adbd" ] || die "gts9u-adbd has no daemon"
	extra+=(--extra-tree "$tmp/adbd")
fi
# Galaxy Companion as committed in external/galaxy-companion (the gts9p
# branch: the S9+ profile, the Battery page, S Pen information).  Only its
# installed tree (usr/), never DEBIAN/; the release's 1.0.0 package is the
# same version, so this replaces its files in place.
companion=$repo/external/galaxy-companion
[ -z "$(git -C "$companion" status --porcelain -- packaging/galaxy-companion/usr)" ] \
	|| die "uncommitted Galaxy Companion changes: commit them first"
rm -rf "$tmp/companion"
mkdir -p "$tmp/companion"
git -C "$companion" archive HEAD packaging/galaxy-companion/usr | tar -x -C "$tmp/companion"
# Git does not keep the modes: apply the package build's own rules
# (scripts/build-companion-package.sh), or the helpers lose their x bit.
ctree=$tmp/companion/packaging/galaxy-companion
find "$ctree" -type f -exec chmod 0644 {} +
chmod 0755 "$ctree/usr/bin/galaxy-companion" "$ctree/usr/bin/gts9u-update"
find "$ctree/usr/libexec" -type f -exec chmod 0755 {} +
extra+=(--extra-tree "$tmp/companion/packaging/galaxy-companion")
companion_commit=$(git -C "$companion" rev-parse --short HEAD)
python3 -I "$repo/scripts/gts9p/patch-release-rootfs.py" "${extra[@]}" \
	--image "$out/rootfs.img" --modules "$modules" --firmware-dir "$firmware" \
	--repo "$repo" --overlay-out "$tmp/rootfs-overlay" --wlan-firmware "$wlan_fw" \
	--provenance "{\"base\": \"ubuntu-26.04-sm-x910-v2.0.0 rootfs.img $rootfs_sha\", \"repo_commit\": \"$(git -C "$repo" rev-parse --short HEAD)\", \"galaxy_companion_commit\": \"$companion_commit\", \"boot_sha256\": \"$(sha256sum < "$out/bundle/boot.img" | cut -d' ' -f1)\"}"

# --- ZIPs -----------------------------------------------------------------
python3 "$repo/scripts/gts9p/make-installers.py"
kver=${release_kver%-dirty}
python3 "$repo/scripts/make-twrp-zip.py" "$out/bundle" "$out/ubuntu-26.04-sm-x810-dev.zip" \
	--update-binary "$repo/configs/twrp/gts9p/ubuntu-update-binary" \
	--rootfs "$out/rootfs.img" \
	--label "Ubuntu 26.04 LTS for SM-X810 (dev, mainline $kver, X910 v2.0.0 base)"
python3 "$repo/scripts/make-repartition-zip.py" "$out/split-ufs-sm-x810-android$percent.zip" \
	--update-binary "$repo/configs/twrp/gts9p/repartition-update-binary" \
	--android-percent "$percent" \
	--label "SM-X810 UFS split: $percent% Android / $((100 - percent))% Linux"

# Overlay update for an installed system: the boot set plus every file the
# rootfs patch writes (modules, firmware, scripts); no filesystem is
# rewritten.  Files the patch removes stay removed on an installed system
# because the full image never had them.
rm -rf "$out/overlay"
cp -a "$tmp/rootfs-overlay" "$out/overlay"
# Keep the six newest earlier updates next to the new one: when an update
# breaks the boot, one of them is the way back from TWRP.  A rebuild of the
# same commit replaces its own ZIP.
update_zip=$out/ubuntu-26.04-sm-x810-dev-update-$(git -C "$repo" rev-parse --short HEAD).zip
rm -f -- "$update_zip"
ls -1t "$out"/ubuntu-26.04-sm-x810-dev-update-*.zip 2>/dev/null | tail -n +7 |
	while IFS= read -r old; do rm -f -- "$old"; done
enable=()
while read -r spec; do enable+=(--enable-unit "$spec"); done \
	< <(python3 -I "$repo/scripts/gts9p/patch-release-rootfs.py" --print-enable-units)
[ "${#enable[@]}" -gt 0 ] || die "no units to enable in the update"
python3 "$repo/scripts/make-twrp-zip.py" "$out/bundle" "$update_zip" \
	--update-binary "$repo/configs/twrp/gts9p/ubuntu-update-binary" \
	--rootfs-overlay "$out/overlay" \
	"${enable[@]}" \
	--label "Ubuntu 26.04 SM-X810 dev update ($(git -C "$repo" rev-parse --short HEAD))"

( cd "$out" && sha256sum ./*.zip bundle/*.img rootfs.img > SHA256SUMS )
echo "S9+ Ubuntu build in $out"
cat "$out/SHA256SUMS"
