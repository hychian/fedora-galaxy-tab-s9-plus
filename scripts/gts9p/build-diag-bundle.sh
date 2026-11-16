#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Build the RAM-only first-boot diagnostic for the Galaxy Tab S9+ (SM-X810):
# the mainline kernel with the gts9pwifi DTB and a busybox initramfs that
# never touches a block device (scripts/gts9p/diag-initramfs/init).
#
# Output: boot.img, init_boot.img, vendor_boot.img and dtbo.img in the
# Android v4 layout of scripts/build-android-v4-bundle.sh, plus a TWRP
# flash helper.  Nothing is flashed here.
#
# Inputs (environment):
#   UBUNTU_WORKDIR   build base (as for the other build scripts)
#   KERNEL_OUT_DIR   kernel output with Image.gz and sm8550-samsung-gts9pwifi.dtb
#   BUSYBOX_DEB      busybox-static arm64 .deb from the Ubuntu archive
#   BUSYBOX_SHA256   its expected SHA-256 (from the signed Packages index)
#   BUNDLE_OUT_DIR   where to write the images
set -euo pipefail

repo=$(cd "$(dirname "$0")/../.." && pwd)
base=${UBUNTU_WORKDIR:?set UBUNTU_WORKDIR}
kernel_out=${KERNEL_OUT_DIR:-$base/out/kernel-gts9uwifi}
deb=${BUSYBOX_DEB:?set BUSYBOX_DEB to busybox-static_*_arm64.deb}
deb_sha=${BUSYBOX_SHA256:?set BUSYBOX_SHA256}
out_dir=${BUNDLE_OUT_DIR:-$base/out/gts9p-diag}

echo "$deb_sha  $deb" | sha256sum -c - >/dev/null || {
	echo "busybox package hash mismatch" >&2
	exit 1
}
dtb=$kernel_out/sm8550-samsung-gts9pwifi.dtb
test -f "$dtb" || { echo "missing $dtb" >&2; exit 1; }
[ "$(fdtget "$dtb" / model)" = 'Samsung Galaxy Tab S9+ Wi-Fi' ] || {
	echo "$dtb is not the gts9pwifi tree" >&2
	exit 1
}

tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT

# busybox from the package's data member only; nothing in it is executed.
mkdir "$tmp/deb"
bsdtar -xf "$deb" -C "$tmp/deb" data.tar.zst
bsdtar -xf "$tmp/deb/data.tar.zst" -C "$tmp/deb" ./usr/bin/busybox
file "$tmp/deb/usr/bin/busybox" | grep -q 'ARM aarch64.*statically linked' || {
	echo "busybox is not a static arm64 binary" >&2
	exit 1
}

# newc cpio written directly so it can carry /dev/console without root
# privileges, with fixed metadata so the archive is reproducible.
python3 -I - "$repo/scripts/gts9p/diag-initramfs/init" \
	"$tmp/deb/usr/bin/busybox" "$tmp/initramfs.cpio" <<'EOF'
import sys
init, busybox, out = sys.argv[1:4]
entries = []  # (name, mode, data, rdevmajor, rdevminor)
for d in ('bin', 'dev', 'proc', 'sys', 'tmp', 'run', 'diag', 'etc'):
    entries.append((d, 0o040755, b'', 0, 0))
entries.append(('dev/console', 0o020600, b'', 5, 1))
entries.append(('dev/tty0', 0o020620, b'', 4, 0))
entries.append(('bin/busybox', 0o100755, open(busybox, 'rb').read(), 0, 0))
entries.append(('bin/sh', 0o120777, b'busybox', 0, 0))
entries.append(('init', 0o100755, open(init, 'rb').read(), 0, 0))
entries.append(('etc/profile', 0o100644,
                b'export PATH=/bin\nexport PS1="gts9p-diag# "\n', 0, 0))

def pad(n): return b'\0' * ((4 - n % 4) % 4)
buf = bytearray()
for ino, (name, mode, data, maj, mnr) in enumerate(entries + [('TRAILER!!!', 0, b'', 0, 0)], 1):
    nm = name.encode() + b'\0'
    hdr = '070701' + ''.join('%08X' % v for v in (
        ino, mode, 0, 0, 1, 0, len(data), 0, 0, maj, mnr, len(nm), 0))
    buf += hdr.encode() + nm + pad(110 + len(nm)) + data + pad(len(data))
open(out, 'wb').write(buf)
EOF
lz4 -l -12 -q "$tmp/initramfs.cpio" "$tmp/initramfs.lz4"

# Verbose, never mounts a root, never auto-reboots into a loop.
cat > "$tmp/cmdline.txt" <<'EOF'
rdinit=/init console=tty0 earlycon loglevel=7 ignore_loglevel log_buf_len=4M panic=0 clk_ignore_unused pd_ignore_unused regulator_ignore_unused msm.separate_gpu_kms=1
EOF

UBUNTU_WORKDIR=$base KERNEL_OUT_DIR=$kernel_out KERNEL_DTB=$dtb \
INITRAMFS=$tmp/initramfs.lz4 CMDLINE_FILE=$tmp/cmdline.txt \
BUNDLE_OUT_DIR=$out_dir \
	bash "$repo/scripts/build-android-v4-bundle.sh"

# vbmeta is flashed once through Odin, never from this bundle.
rm -f "$out_dir/vbmeta.img"
( cd "$out_dir" && sha256sum boot.img init_boot.img vendor_boot.img dtbo.img > SHA256SUMS )
install -m 0644 "$tmp/cmdline.txt" "$out_dir/cmdline.txt"
echo "diagnostic bundle in $out_dir"
cat "$out_dir/SHA256SUMS"
