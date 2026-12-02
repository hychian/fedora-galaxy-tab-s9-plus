#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Build the Fedora installation for the Galaxy Tab S9+ Wi-Fi (SM-X810):
# root filesystem, boot set and the TWRP install ZIP: Fedora Workstation with
# this port's RPMs (scripts/build-rpms.sh: gts9p-kernel, gts9p-device,
# pd-mapper), Galaxy Companion and the tablet's firmware copied in.  The boot
# set comes from the gts9p-kernel the image installed.
#
# Runs as an ordinary user: mkosi runs as root inside a user namespace, and
# the ext4 image is made from its tarball, so file owners survive.
#
# Environment:
#   PORT_DIR        workspace (default: the directory above this repository)
#   FIRMWARE_TREE   the tablet's usr/lib/firmware and usr/share/qcom, made by
#                   scripts/gts9p/extract-firmware-tree.sh
#                   (default $PORT_DIR/work/build/fedora/firmware-tree)
#
# The output carries the owner's firmware and is for that tablet only.
set -euo pipefail

repo=$(cd "$(dirname "$0")/.." && pwd)
port=${PORT_DIR:-$(cd "$repo/.." && pwd)}
base=$port/work/build
firmware_tree=${FIRMWARE_TREE:-$base/fedora/firmware-tree}
vbmeta=$port/flash/vbmeta.img
out=$base/out/gts9p-fedora
rpms=$base/out/gts9p-rpms
stage=$base/build/gts9p-fedora-stage
rootfs_label=UBTS9U_UFS

die() { echo "build-fedora: $*" >&2; exit 1; }

[ -d "$firmware_tree/usr/lib/firmware" ] || die "no usr/lib/firmware in $firmware_tree"
[ -f "$rpms/repodata/repomd.xml" ] || die "no local RPM repository in $rpms: run scripts/build-rpms.sh"
ls "$rpms"/gts9p-kernel-*.rpm "$rpms"/gts9p-device-*.rpm >/dev/null 2>&1 ||
	die "no gts9p-kernel or gts9p-device in $rpms: run scripts/build-rpms.sh"
[ "$(sha256sum < "$vbmeta" | cut -d' ' -f1)" = \
  "$(awk '$2=="vbmeta.img"{print $1}' "$port/flash/SHA256SUMS")" ] || die "flash/vbmeta.img hash"
companion=$repo/external/galaxy-companion
[ -z "$(git -C "$companion" status --porcelain -- packaging/galaxy-companion/usr)" ] \
	|| die "uncommitted Galaxy Companion changes: commit them first"

case "$stage" in "$base"/build/*) rm -rf -- "$stage" ;; *) die "unsafe stage path $stage" ;; esac
mkdir -p "$stage" "$out"

# --- extra trees ------------------------------------------------------------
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
	--extra-tree "$firmware_tree:/" \
	--extra-tree "$ctree:/" \
	build
tarball=$(ls "$out"/rootfs.tar* | head -n 1)
[ -f "$tarball" ] || die "mkosi produced no tarball"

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
python3 "$repo/scripts/make-twrp-zip.py" "$out/bundle" "$out/fedora-45-sm-x810-$commit.zip" \
	--update-binary "$stage/fedora-update-binary" \
	--rootfs "$out/rootfs.img" \
	--label "Fedora 45 for SM-X810 (dev, kernel ${kver%-dirty}, $commit)"
( cd "$out" && sha256sum "fedora-45-sm-x810-$commit.zip" rootfs.img > SHA256SUMS )
cat "$out/SHA256SUMS"
