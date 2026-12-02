#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Zip android/magisk-keep-twrp as a Magisk module:
#   build-magisk-keep-twrp.sh [OUT.zip]   default $PORT_DIR/work/build/out/gts9p-keep-twrp.zip
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
port=${PORT_DIR:-$(dirname "$repo")}
out=${1:-$port/work/build/out/gts9p-keep-twrp.zip}
src=$repo/android/magisk-keep-twrp
mkdir -p "$(dirname "$out")"
rm -f "$out"
(cd "$src" && zip -q -X -r "$out" module.prop customize.sh META-INF system)
unzip -l "$out"
sha256sum "$out"
