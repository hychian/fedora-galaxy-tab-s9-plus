#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Build the Fedora installation for the Galaxy Tab S9+ Wi-Fi (SM-X810):
# root filesystem, boot set and the TWRP install ZIP.  Phase 1 of
# docs/fedora-plan.md: a Fedora Workstation image with this tree's kernel,
# the tablet's firmware and the device files copied in unpackaged.
#
# Runs as an ordinary user: mkosi runs as root inside a user namespace, and
# the ext4 image is made from its tarball, so file owners survive.
#
# Environment:
#   PORT_DIR        workspace (default: the directory above this repository)
#   KERNEL_OUT_DIR  kernel build output (default $PORT_DIR/work/build/out/kernel-gts9uwifi)
#   FIRMWARE_TREE   directory holding usr/lib/firmware for the tablet
#                   (default $PORT_DIR/work/build/fedora/firmware-tree)
#
# The output carries the owner's firmware and is for that tablet only.
set -euo pipefail

repo=$(cd "$(dirname "$0")/.." && pwd)
port=${PORT_DIR:-$(cd "$repo/.." && pwd)}
base=$port/work/build
kernel_out=${KERNEL_OUT_DIR:-$base/out/kernel-gts9uwifi}
firmware_tree=${FIRMWARE_TREE:-$base/fedora/firmware-tree}
device_fw=$port/device-info/info/firmware
vbmeta=$port/flash/vbmeta.img
out=$base/out/gts9p-fedora
rpms=$base/out/gts9p-rpms
stage=$base/build/gts9p-fedora-stage
rootfs_label=UBTS9U_UFS

die() { echo "build-fedora: $*" >&2; exit 1; }

kver=$(cat "$kernel_out/kernel.release")
[ -f "$kernel_out/modules-root/usr/lib/modules/$kver/modules.dep" ] || die "no modules for $kver in $kernel_out"
[ -f "$kernel_out/Image.gz" ] || die "no Image.gz in $kernel_out"
[ -d "$firmware_tree/usr/lib/firmware" ] || die "no usr/lib/firmware in $firmware_tree"
[ -f "$rpms/repodata/repomd.xml" ] || die "no local RPM repository in $rpms: run scripts/build-rpms.sh"
[ -f "$device_fw/vendor-firmware.tar" ] || die "missing tablet firmware $device_fw/vendor-firmware.tar"
[ "$(sha256sum < "$vbmeta" | cut -d' ' -f1)" = \
  "$(awk '$2=="vbmeta.img"{print $1}' "$port/flash/SHA256SUMS")" ] || die "flash/vbmeta.img hash"
companion=$repo/external/galaxy-companion
[ -z "$(git -C "$companion" status --porcelain -- packaging/galaxy-companion/usr)" ] \
	|| die "uncommitted Galaxy Companion changes: commit them first"

case "$stage" in "$base"/build/*) rm -rf -- "$stage" ;; *) die "unsafe stage path $stage" ;; esac
mkdir -p "$stage" "$out"

# --- extra trees ------------------------------------------------------------
# Device files: the Ubuntu package's tree without its Debian and
# initramfs-tools parts, and the S9+-only files.  Renamed and packaged as RPMs
# in phase 2.
mkdir -p "$stage/device"
tar -C "$repo/packaging/ubuntu-gts9u-device" -c \
	--exclude=./DEBIAN --exclude=./etc/initramfs-tools --exclude=./usr/share/initramfs-tools . |
	tar -C "$stage/device" -x
tar -C "$repo/packaging/gts9p" -c --exclude=./etc/apt --exclude=./README.md . | tar -C "$stage/device" -x
# git keeps most of these scripts 0644; the Debian build set the modes
# (build-device-package.sh), so set them the same way here.
find "$stage/device" -type d -exec chmod 0755 {} +
find "$stage/device" -type f -exec chmod 0644 {} +
find "$stage/device/usr/libexec" "$stage/device/usr/lib/systemd/system-sleep" -type f -exec chmod 0755 {} +
find "$stage/device/usr/bin" -type f -name 'gts9u-*' -exec chmod 0755 {} +

# Port files for Fedora itself: dnf's exclusions.
grep '^excludepkgs=' "$repo/rootfs/mkosi.sandbox/etc/dnf/dnf.conf" > "$stage/excludes"
install -D -m 0644 "$stage/excludes" "$stage/fedora/usr/lib/gts9p/dnf-excludes.conf"

# Galaxy Companion as committed in the submodule, with the package build's
# modes (git keeps only the x bit).
mkdir -p "$stage/companion-src"
git -C "$companion" archive HEAD packaging/galaxy-companion/usr | tar -x -C "$stage/companion-src"
ctree=$stage/companion-src/packaging/galaxy-companion
find "$ctree" -type f -exec chmod 0644 {} +
chmod 0755 "$ctree/usr/bin/galaxy-companion" "$ctree/usr/bin/gts9u-update"
find "$ctree/usr/libexec" -type f -exec chmod 0755 {} +

# --- root filesystem ----------------------------------------------------------
# mkosi records every file as root's unless it runs as root (archive.py adds
# --owner=root when it is not), so it runs as root inside a user namespace
# mapped over the user's subordinate IDs, with its caches in the workspace.
mkosi_dirs=$base/fedora/mkosi-root
mkdir -p "$mkosi_dirs/cache" "$mkosi_dirs/workspace" "$mkosi_dirs/packages"
unshare --map-users=auto --map-groups=auto --map-root-user --mount \
	mkosi -C "$repo/rootfs" -f \
	--cache-directory "$mkosi_dirs/cache" \
	--workspace-directory "$mkosi_dirs/workspace" \
	--package-cache-directory "$mkosi_dirs/packages" \
	--output-directory "$out" --output rootfs \
	--package-directory "$rpms" \
	--extra-tree "$kernel_out/modules-root:/" \
	--extra-tree "$firmware_tree:/" \
	--extra-tree "$stage/device:/" \
	--extra-tree "$ctree:/" \
	--extra-tree "$stage/fedora:/" \
	build
tarball=$(ls "$out"/rootfs.tar* | head -n 1)
[ -f "$tarball" ] || die "mkosi produced no tarball"

# ext4 straight from the tarball: mke2fs reads owners, modes and xattrs from
# the tar headers, so no root and no namespace are needed.  check-image.py
# refuses a tarball without owners and rewrites file capabilities as v2.
rm -f "$out/rootfs.img" "$out/initramfs.img"
zstd -dqf "$tarball" -o "$stage/rootfs.tar"
tar -xOf "$stage/rootfs.tar" ./usr/bin/busybox > "$stage/busybox"
tarsize=$(stat -c %s "$stage/rootfs.tar")
# Whole MiB: the installer writes and verifies the image in 1 MiB blocks.
truncate -s "$(( (tarsize * 115 / 100 + 1073741824) / 1048576 * 1048576 ))" "$out/rootfs.img"
mke2fs -q -t ext4 -L "$rootfs_label" -d "$stage/rootfs.tar" "$out/rootfs.img"
python3 -I "$repo/rootfs/check-image.py" "$stage/rootfs.tar" "$out/rootfs.img"
rm -f "$stage/rootfs.tar"
e2fsck -fn "$out/rootfs.img" >/dev/null || die "e2fsck reports problems in rootfs.img"
# The init_boot ramdisk: boot/initramfs/init and Fedora's static busybox.
python3 -I "$repo/boot/make-initramfs.py" "$stage/busybox" "$out/initramfs.img"

# --- boot set -------------------------------------------------------------------
# hci_qca is built in and probes before the root filesystem is mounted, so the
# QCA6490 Bluetooth firmware rides in the vendor_boot ramdisk.
mkdir -p "$stage/vendor-overlay/usr/lib/firmware/qca"
tar -xf "$device_fw/vendor-firmware.tar" -C "$stage/vendor-overlay/usr/lib/firmware/qca" \
	--wildcards 'hpbtfw21.tlv' 'hpnv21*'
chmod 0644 "$stage/vendor-overlay/usr/lib/firmware/qca"/*
rm -rf "$out/bundle"
UBUNTU_WORKDIR=$base KERNEL_OUT_DIR=$kernel_out \
INITRAMFS_OVERLAY_DIR=$stage/vendor-overlay \
KERNEL_DTB=$kernel_out/sm8550-samsung-gts9pwifi.dtb \
INITRAMFS=$out/initramfs.img CMDLINE_FILE=$repo/configs/vendor_boot/cmdline.txt \
BUNDLE_OUT_DIR=$out/bundle \
	bash "$repo/scripts/build-android-v4-bundle.sh"
install -m 0644 "$vbmeta" "$out/bundle/vbmeta.img"
truncate -s 131072 "$out/bundle/vbmeta.img"
( cd "$out/bundle" && sha256sum boot.img init_boot.img vendor_boot.img dtbo.img vbmeta.img > SHA256SUMS )

# --- installer ----------------------------------------------------------------
# The S9+ installer, with its messages and its root filesystem check made
# Fedora's.  The dual-boot set names and paths stay as Galaxy Companion reads
# them until its own phase.
python3 "$repo/scripts/gts9p/make-installers.py"
python3 -I - "$repo/configs/twrp/gts9p/ubuntu-update-binary" "$stage/fedora-update-binary" <<'EOF'
import re, sys
src = open(sys.argv[1]).read()
checks = [("grep -q '^ID=ubuntu$'", "grep -q '^ID=fedora$'"),
          ("grep -q '^ID=\"ubuntu\"$'", "grep -q '^ID=\"fedora\"$'")]
for old, new in checks:
    assert src.count(old) == 1, old
    src = src.replace(old, new)
lines = []
for line in src.splitlines(keepends=True):
    if re.match(r'\s*(ui_print|abort) ', line):
        line = line.replace('Ubuntu', 'Fedora')
    lines.append(line)
open(sys.argv[2], 'w').write(''.join(lines))
EOF
commit=$(git -C "$repo" rev-parse --short HEAD)
python3 "$repo/scripts/make-twrp-zip.py" "$out/bundle" "$out/fedora-45-sm-x810-$commit.zip" \
	--update-binary "$stage/fedora-update-binary" \
	--rootfs "$out/rootfs.img" \
	--label "Fedora 45 for SM-X810 (dev, kernel ${kver%-dirty}, $commit)"
( cd "$out" && sha256sum "fedora-45-sm-x810-$commit.zip" rootfs.img > SHA256SUMS )
cat "$out/SHA256SUMS"
