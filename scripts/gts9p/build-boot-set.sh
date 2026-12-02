#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Build the SM-X810 boot set for Fedora: boot, init_boot, vendor_boot and dtbo
# (Android boot header v4), into OUTDIR.
#
#   build-boot-set.sh KERNEL_OUT_DIR OUTDIR
#
# init_boot is boot/initramfs with Fedora's static busybox, taken from the
# Fedora release's busybox RPM.  vendor_boot carries the tablet's Bluetooth
# firmware (hci_qca probes before the root filesystem is mounted), so the
# result holds the owner's firmware and stays private.
#
# Environment: PORT_DIR, FEDORA_RELEASE (default 45).
set -euo pipefail

repo=$(cd "$(dirname "$0")/../.." && pwd)
port=${PORT_DIR:-$(cd "$repo/.." && pwd)}
base=$port/work/build
kernel_out=${1:?usage: build-boot-set.sh KERNEL_OUT_DIR OUTDIR}
out=${2:?usage: build-boot-set.sh KERNEL_OUT_DIR OUTDIR}
release=${FEDORA_RELEASE:-45}
device_fw=$port/device-info/info/firmware

die() { echo "build-boot-set: $*" >&2; exit 1; }
[ -f "$kernel_out/Image.gz" ] || die "no Image.gz in $kernel_out"
[ -f "$device_fw/vendor-firmware.tar" ] || die "missing tablet firmware $device_fw/vendor-firmware.tar"
[ ! -e "$out" ] || die "$out exists"
work=$(mktemp -d "$base/build/boot-set.XXXXXX")
trap 'rm -rf "$work"' EXIT

# Fedora's busybox (static, musl).
podman run --rm --arch arm64 -v "$work:/out:z" "registry.fedoraproject.org/fedora:$release" \
	bash -euo pipefail -c 'dnf5 -q -y install cpio >/dev/null && cd /out && dnf5 -q download busybox >/dev/null && rpm2cpio busybox-*.rpm |
		cpio -id --quiet ./usr/bin/busybox && rpm -qp --qf "%{NVRA}\n" busybox-*.rpm > busybox.nvra'
echo "build-boot-set: $(cat "$work/busybox.nvra")"
python3 -I "$repo/boot/make-initramfs.py" "$work/usr/bin/busybox" "$work/initramfs.img"

mkdir -p "$work/vendor-overlay/usr/lib/firmware/qca"
tar -xf "$device_fw/vendor-firmware.tar" -C "$work/vendor-overlay/usr/lib/firmware/qca" \
	--wildcards 'hpbtfw21.tlv' 'hpnv21*'
chmod 0644 "$work/vendor-overlay/usr/lib/firmware/qca"/*

UBUNTU_WORKDIR=$base KERNEL_OUT_DIR=$kernel_out \
INITRAMFS_OVERLAY_DIR=$work/vendor-overlay \
KERNEL_DTB=$kernel_out/sm8550-samsung-gts9pwifi.dtb \
INITRAMFS=$work/initramfs.img CMDLINE_FILE=$repo/configs/vendor_boot/cmdline.txt \
BUNDLE_OUT_DIR=$out \
	bash "$repo/scripts/build-android-v4-bundle.sh"
( cd "$out" && sha256sum boot.img init_boot.img vendor_boot.img dtbo.img > SHA256SUMS )
