#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Build the signed qcom_stats module (CONFIG_QCOM_STATS=m): the SoC's sleep
# statistics (CX collapse, AOSS, DDR) in debugfs/qcom_stats, which the sleep
# measurements read (docs/sleep.md).  The Ubuntu image took it from the X910
# release; the Fedora kernel package only carries what this build makes.
#
#   build-qcom-stats.sh KERNEL_SOURCE KERNEL_BUILD OUTPUT_DIR
set -euo pipefail

if [ "$#" -ne 3 ]; then
	echo "usage: $0 KERNEL_SOURCE KERNEL_BUILD OUTPUT_DIR" >&2
	exit 2
fi
source_tree=$(realpath "$1")
object_tree=$(realpath "$2")
output_dir=$(realpath -m "$3")
grep -qx 'CONFIG_QCOM_STATS=m' "$object_tree/.config"
test -s "$object_tree/Module.symvers"
test -s "$object_tree/certs/signing_key.pem"
test -s "$object_tree/certs/signing_key.x509"
test -f "$source_tree/drivers/soc/qcom/qcom_stats.c"
if [ -x /usr/lib/llvm-22/bin/clang ]; then
	export PATH=/usr/lib/llvm-22/bin:$PATH
fi
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
ln -s "$source_tree/drivers/soc/qcom/qcom_stats.c" "$stage/qcom_stats.c"
printf 'obj-m := qcom_stats.o\n' > "$stage/Makefile"
make -C "$source_tree" O="$object_tree" ARCH=arm64 LLVM=1 M="$stage" modules
llvm-strip --strip-debug "$stage/qcom_stats.ko"
"$object_tree/scripts/sign-file" sha512 \
	"$object_tree/certs/signing_key.pem" \
	"$object_tree/certs/signing_key.x509" "$stage/qcom_stats.ko"
modinfo -F signer "$stage/qcom_stats.ko" | grep -q .
test "$(modinfo -F vermagic "$stage/qcom_stats.ko" | cut -d' ' -f1)" = \
	"$(make -s -C "$source_tree" O="$object_tree" ARCH=arm64 LLVM=1 kernelrelease)"
install -d "$output_dir"
install -m 0644 "$stage/qcom_stats.ko" "$output_dir/qcom_stats.ko"
