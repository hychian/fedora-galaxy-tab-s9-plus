#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Extract the tablet's own files from the last S9+ Ubuntu root filesystem into
# the firmware tree that scripts/build-fedora.sh copies into the Fedora image:
#
#   usr/lib/firmware                          remoteproc, GPU, Wi-Fi, audio...
#   usr/share/qcom/sm8550/Samsung/gts9uwifi   the DSP sensor registry (with the
#                                             S9+ light sensor entries) and the
#                                             CDSP tree, for hexagonrpcd -R
#
#   extract-firmware-tree.sh ROOTFS.IMG DEST
#
# Both come from this unit's firmware: DEST is private and must not be
# published.  Owners are not kept (debugfs runs unprivileged); files are
# 0644 and directories 0755, and tmpfiles hands the sensor registry to the
# fastrpc user at boot.
set -euo pipefail

image=${1:?usage: extract-firmware-tree.sh ROOTFS.IMG DEST}
dest=${2:?usage: extract-firmware-tree.sh ROOTFS.IMG DEST}
[ ! -e "$dest" ] || { echo "extract-firmware-tree: $dest exists" >&2; exit 1; }

mkdir -p "$dest/usr/lib" "$dest/usr/share"
# rdump cannot chown without root and says so for every file; the copies are
# still made, which the checks below confirm.
debugfs -R "rdump /usr/lib/firmware $dest/usr/lib" "$image" >/dev/null 2>&1 || true
debugfs -R "rdump /usr/share/qcom $dest/usr/share" "$image" >/dev/null 2>&1 || true
for need in usr/lib/firmware/qcom/sm8550/adsp.mdt \
	usr/share/qcom/sm8550/Samsung/gts9uwifi/sensors/registry/sns_reg_config; do
	[ -s "$dest/$need" ] || { echo "extract-firmware-tree: $need missing" >&2; exit 1; }
done
find "$dest" -type d -exec chmod 0755 {} +
find "$dest" -type f -exec chmod 0644 {} +
du -sh "$dest/usr/lib/firmware" "$dest/usr/share/qcom"
