#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Build this port's RPMs (packages/*/*.spec) for Fedora aarch64 in a rootless
# podman container, and publish them as a local repository that
# scripts/build-fedora.sh installs from.
#
#   scripts/build-rpms.sh [PACKAGE...]     default: every directory in packages/
#
# Environment: PORT_DIR (default: the directory above this repository),
# FEDORA_RELEASE (default 45).
set -euo pipefail

repo=$(cd "$(dirname "$0")/.." && pwd)
port=${PORT_DIR:-$(cd "$repo/.." && pwd)}
release=${FEDORA_RELEASE:-45}
out=$port/work/build/out/gts9p-rpms
cache=$port/work/build/fedora/rpm-sources
image=registry.fedoraproject.org/fedora:$release

mkdir -p "$out" "$cache"
if [ $# -eq 0 ]; then
	set -- $(cd "$repo/packages" && ls -d */ | tr -d /)
fi

for pkg in "$@"; do
	spec=$repo/packages/$pkg/$pkg.spec
	[ -f "$spec" ] || { echo "build-rpms: no $spec" >&2; exit 1; }
	echo "== $pkg"
	podman run --rm --arch arm64 \
		-v "$repo/packages/$pkg:/src:ro,z" -v "$cache:/sources:z" -v "$out:/out:z" \
		"$image" bash -euo pipefail -c '
			dnf5 -q -y install rpm-build rpmdevtools "dnf5-command(builddep)" >/dev/null
			top=$HOME/rpmbuild; mkdir -p "$top"/SOURCES "$top"/SPECS
			cp /src/* "$top/SOURCES/"; cp /src/*.spec "$top/SPECS/"
			[ -f /src/sources.sha256 ] || { echo "no sources.sha256" >&2; exit 1; }
			spec=$(ls "$top"/SPECS/*.spec)
			spectool -g -C /sources "$spec" >/dev/null
			# Every downloaded source must match its pinned hash.
			(cd /sources && sha256sum -c --quiet /src/sources.sha256)
			while read -r _ f; do cp "/sources/$f" "$top/SOURCES/"; done < /src/sources.sha256
			dnf5 -q -y builddep "$spec" >/dev/null
			rpmbuild -bb "$spec"
			cp "$top"/RPMS/*/*.rpm /out/
		'
done

podman run --rm --arch arm64 -v "$out:/out:z" "$image" bash -euo pipefail -c '
	dnf5 -q -y install createrepo_c >/dev/null
	createrepo_c -q /out'
ls -1 "$out"/*.rpm
