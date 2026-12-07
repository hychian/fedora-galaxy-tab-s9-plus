#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Build the Fedora installation for the Galaxy Tab S9+ Wi-Fi (SM-X810):
# root filesystem, boot set and the TWRP install ZIP: Fedora Workstation with
# this port's RPMs (scripts/build-rpms.sh: gts9p-kernel, gts9p-device,
# pd-mapper, galaxy-companion) and the tablet's firmware copied in.  The boot
# set comes from the gts9p-kernel the image installed.
#
# Runs as an ordinary user: mkosi runs as root inside a user namespace, and
# the ext4 image is made from its tarball, so file owners survive.
#
# Environment:
#   PORT_DIR        workspace (default: the directory above this repository)
#   FIRMWARE_TREE   the tablet's usr/lib/firmware and usr/share/qcom, made by
#                   scripts/gts9p/make-firmware-tree.py
#                   (default $PORT_DIR/work/build/fedora/firmware-tree, or
#                   firmware-tree-public with PUBLIC=1)
#   PUBLIC=1        a public release image: the firmware tree must be made
#                   with make-firmware-tree.py --public (no unit's sensor
#                   calibration: each tablet reads its own at first boot), and
#                   the packages are the signed ones published to the dnf
#                   repository (scripts/publish-packages.py's copy of them)
#   RELEASE_VERSION the version in the ZIP's name and label (default: VERSION)
#
# Without PUBLIC=1 the output carries the owner's calibration and is for that
# tablet only.
set -euo pipefail

repo=$(cd "$(dirname "$0")/.." && pwd)
port=${PORT_DIR:-$(cd "$repo/.." && pwd)}
base=$port/work/build
public=${PUBLIC:-0}
version=${RELEASE_VERSION:-$(cat "$repo/VERSION")}
vbmeta=$port/flash/vbmeta.img
if [ "$public" = 1 ]; then
	firmware_tree=${FIRMWARE_TREE:-$base/fedora/firmware-tree-public}
	out=$base/out/gts9p-fedora-public
	rpms=$port/work/publish/fedora-45-aarch64
else
	firmware_tree=${FIRMWARE_TREE:-$base/fedora/firmware-tree}
	out=$base/out/gts9p-fedora
	rpms=$base/out/gts9p-rpms
fi
stage=$base/build/gts9p-fedora-stage
rootfs_label=UBTS9U_UFS

die() { echo "build-fedora: $*" >&2; exit 1; }

[ -d "$firmware_tree/usr/lib/firmware" ] || die "no usr/lib/firmware in $firmware_tree"
sensor_registry=usr/share/qcom/sm8550/Samsung/gts9uwifi/sensors/registry
if [ "$public" = 1 ]; then
	[ ! -e "$firmware_tree/$sensor_registry/sns_reg_config" ] ||
		die "$firmware_tree holds a unit's sensor registry: make it with make-firmware-tree.py --public"
	ls "$rpms"/*.rpm >/dev/null 2>&1 || die "no published RPMs in $rpms: run scripts/publish-packages.py"
	# Every package must carry the repository's signature.
	keydb=$(mktemp -d)
	rpmkeys --dbpath "$keydb" --import "$repo/packaging/gts9p/usr/share/gts9p/RPM-GPG-KEY-gts9p"
	for p in "$rpms"/*.rpm; do
		rpmkeys --dbpath "$keydb" --checksig "$p" | grep -q 'signatures OK' || { rm -rf "$keydb"; die "$p is not signed"; }
	done
	rm -rf "$keydb"
else
	[ -f "$rpms/repodata/repomd.xml" ] || die "no local RPM repository in $rpms: run scripts/build-rpms.sh"
fi
ls "$rpms"/gts9p-kernel-*.rpm "$rpms"/gts9p-device-*.rpm >/dev/null 2>&1 ||
	die "no gts9p-kernel or gts9p-device in $rpms: run scripts/build-rpms.sh"
[ "$(sha256sum < "$vbmeta" | cut -d' ' -f1)" = \
  "$(awk '$2=="vbmeta.img"{print $1}' "$port/flash/SHA256SUMS")" ] || die "flash/vbmeta.img hash"

case "$stage" in "$base"/build/*) rm -rf -- "$stage" ;; *) die "unsafe stage path $stage" ;; esac
mkdir -p "$stage" "$out"

# --- extra trees ------------------------------------------------------------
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
	--extra-tree "$firmware_tree:/" \
	build
tarball=$(ls "$out"/rootfs.tar* | head -n 1)
[ -f "$tarball" ] || die "mkosi produced no tarball"
if [ "$public" = 1 ] && tar -tf "$tarball" | grep -q "^\./$sensor_registry/."; then
	die "the public image holds a sensor registry"
fi

# ext4 straight from the tarball: mke2fs reads owners, modes and xattrs from
# the tar headers, so no root and no namespace are needed.  check-image.py
# refuses a tarball without owners and rewrites file capabilities as v2.
rm -f "$out/rootfs.img" "$out/initramfs.img"
zstd -dqf "$tarball" -o "$stage/rootfs.tar"
# The boot set of the kernel package the image installed.
kver=$(tar -tf "$stage/rootfs.tar" | sed -n 's|^\./usr/lib/modules/\([^/]*\)/android/SHA256SUMS$|\1|p')
[ "$(echo "$kver" | wc -w)" = 1 ] || die "expected one kernel boot set in the image, got: $kver"
rm -rf "$out/bundle"
mkdir -p "$out/bundle"
tar -xf "$stage/rootfs.tar" -C "$out/bundle" --strip-components=6 "./usr/lib/modules/$kver/android"
tarsize=$(stat -c %s "$stage/rootfs.tar")
# Whole MiB: the installer writes and verifies the image in 1 MiB blocks.
truncate -s "$(( (tarsize * 115 / 100 + 1073741824) / 1048576 * 1048576 ))" "$out/rootfs.img"
mke2fs -q -t ext4 -L "$rootfs_label" -d "$stage/rootfs.tar" "$out/rootfs.img"
python3 -I "$repo/rootfs/check-image.py" "$stage/rootfs.tar" "$out/rootfs.img"
rm -f "$stage/rootfs.tar"
e2fsck -fn "$out/rootfs.img" >/dev/null || die "e2fsck reports problems in rootfs.img"

# --- boot set -------------------------------------------------------------------
( cd "$out/bundle" && sha256sum -c --quiet SHA256SUMS ) || die "the kernel package's boot set is inconsistent"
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
if [ "$public" = 1 ]; then
	zip=fedora-45-sm-x810-$version.zip
	label="Fedora 45 for SM-X810 $version (kernel ${kver%-dirty}, $commit)"
else
	zip=fedora-45-sm-x810-$commit.zip
	label="Fedora 45 for SM-X810 (dev, kernel ${kver%-dirty}, $commit)"
fi
python3 "$repo/scripts/make-twrp-zip.py" "$out/bundle" "$out/$zip" \
	--update-binary "$stage/fedora-update-binary" \
	--rootfs "$out/rootfs.img" \
	--label "$label"
( cd "$out" && sha256sum "$zip" rootfs.img > SHA256SUMS )
cat "$out/SHA256SUMS"
