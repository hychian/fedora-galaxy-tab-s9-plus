#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Gather everything a public release publishes into one folder:
#
#   scripts/make-release.sh [VERSION]      default: VERSION
#
# into $PORT_DIR/work/release/v<VERSION>/:
#
#   fedora-45-sm-x810-<VERSION>.zip   the installation ZIP (PUBLIC=1
#                                     scripts/build-fedora.sh, run first)
#   vbmeta-disabled-gts9p.tar         the empty vbmeta, as an Odin tar
#   split-ufs-sm-x810-android50.zip   the dual-boot storage split
#   gts9p-keep-twrp.zip               the Magisk module that keeps TWRP
#   SHA256SUMS                        of all of the above
#   RELEASE-NOTES.md                  the release's description, to edit
#   galaxy-companion/                 the Dualboot APK and its SHA256SUMS, for
#                                     Galaxy Companion's own release (built
#                                     by its scripts/publish-release.sh into
#                                     work/release/dualboot)
#
# It only reads the build outputs and writes the folder; it uploads nothing.
set -euo pipefail

repo=$(cd "$(dirname "$0")/.." && pwd)
port=${PORT_DIR:-$(cd "$repo/.." && pwd)}
version=${1:-$(cat "$repo/VERSION")}
image_dir=$port/work/build/out/gts9p-fedora-public
zip=fedora-45-sm-x810-$version.zip
dest=$port/work/release/v$version
percent=50

die() { echo "make-release: $*" >&2; exit 1; }

[ -f "$image_dir/$zip" ] || die "no $image_dir/$zip: run PUBLIC=1 RELEASE_VERSION=$version scripts/build-fedora.sh"
( cd "$image_dir" && grep " $zip\$" SHA256SUMS | sha256sum -c --quiet ) || die "$zip does not match its SHA256SUMS"
[ -f "$port/flash/vbmeta-disabled-gts9p.tar" ] || die "no flash/vbmeta-disabled-gts9p.tar (docs/flashing.md)"

case "$dest" in "$port"/work/release/v?*) rm -rf -- "$dest" ;; *) die "unsafe destination $dest" ;; esac
mkdir -p "$dest"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

# The vbmeta tar must hold exactly the vbmeta the image build checked.
tar -xf "$port/flash/vbmeta-disabled-gts9p.tar" -C "$tmp" vbmeta.img
[ "$(sha256sum < "$tmp/vbmeta.img" | cut -d' ' -f1)" = \
  "$(awk '$2=="vbmeta.img"{print $1}' "$port/flash/SHA256SUMS")" ] ||
	die "the vbmeta in vbmeta-disabled-gts9p.tar is not flash/vbmeta.img"

cp "$image_dir/$zip" "$dest/"
cp "$port/flash/vbmeta-disabled-gts9p.tar" "$dest/"
python3 "$repo/scripts/gts9p/make-installers.py"
python3 "$repo/scripts/make-repartition-zip.py" "$dest/split-ufs-sm-x810-android$percent.zip" \
	--update-binary "$repo/configs/twrp/gts9p/repartition-update-binary" \
	--android-percent "$percent" \
	--label "SM-X810 UFS split: $percent% Android / $((100 - percent))% Linux"
bash "$repo/scripts/gts9p/build-magisk-keep-twrp.sh" "$dest/gts9p-keep-twrp.zip"

kernel=$(unzip -p "$dest/$zip" BUNDLE-LABEL 2>/dev/null || true)
cat > "$dest/RELEASE-NOTES.md" <<EOF
# Fedora 45 for the Galaxy Tab S9+ Wi-Fi, $version

${kernel:+$kernel

}Fedora 45 Workstation with GNOME 51 for the Samsung Galaxy Tab S9+ Wi-Fi
(SM-X810), on the whole tablet or beside Android. See the
[README](https://github.com/kat1ewolf/fedora-galaxy-tab-s9-plus#installation)
for the installation steps and the
[hardware status](https://github.com/kat1ewolf/fedora-galaxy-tab-s9-plus/blob/main/docs/hardware-status.md)
for what works.

## Files

| File | What it is |
|---|---|
| \`$zip\` | The installation ZIP, flashed from TWRP |
| \`vbmeta-disabled-gts9p.tar\` | An empty vbmeta (Android Verified Boot off), flashed once with Odin or Heimdall |
| \`split-ufs-sm-x810-android$percent.zip\` | Dual boot only: splits the storage, $percent % Android / $((100 - percent)) % Fedora |
| \`gts9p-keep-twrp.zip\` | Dual boot only: a Magisk module that stops One UI replacing TWRP |
| \`SHA256SUMS\` | Checksums of the files above |

The Galaxy Companion Dualboot app for Android is in
[Galaxy Companion's releases](https://github.com/kat1ewolf/galaxy-companion/releases/latest).

## Updates

Once installed, everything updates with \`sudo dnf upgrade\` or GNOME
Software, from the port's signed repository
(<https://kat1ewolf.github.io/gts9p-fedora-packages/>). Flashing a new ZIP
erases Fedora: use it only for a clean installation.

## Known issues

See the README's [known issues](https://github.com/kat1ewolf/fedora-galaxy-tab-s9-plus#known-issues).
EOF

( cd "$dest" && sha256sum "$zip" vbmeta-disabled-gts9p.tar "split-ufs-sm-x810-android$percent.zip" \
	gts9p-keep-twrp.zip > SHA256SUMS )
dualboot=$port/work/release/dualboot
if ls "$dualboot"/galaxy-companion-dualboot_*.apk >/dev/null 2>&1; then
	( cd "$dualboot" && sha256sum -c --quiet SHA256SUMS ) || die "the Dualboot APK does not match its SHA256SUMS"
	mkdir -p "$dest/galaxy-companion"
	cp "$dualboot"/galaxy-companion-dualboot_*.apk "$dualboot/SHA256SUMS" "$dest/galaxy-companion/"
else
	echo "make-release: no Dualboot APK in $dualboot (Galaxy Companion's scripts/publish-release.sh)" >&2
fi
echo "make-release: $dest"
ls -laR "$dest"
