#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Build this port's RPMs (packages/*/*.spec) for Fedora aarch64 in a rootless
# podman container, and publish them as a local repository that
# scripts/build-fedora.sh installs from.
#
#   scripts/build-rpms.sh [PACKAGE...]     default: every directory in packages/
#
# A package's sources are either downloaded (URLs in the spec, pinned in
# sources.sha256) or made here: an executable packages/<pkg>/prepare is run
# with an empty directory, puts its sources there, and may write a `defines`
# file of "macro value" lines passed to rpmbuild (versions).
#
# Environment: PORT_DIR (default: the directory above this repository),
# FEDORA_RELEASE (default 45), and whatever a prepare script needs
# (gts9p-kernel: KERNEL_OUT_DIR).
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
	local_src=$port/work/build/build/rpm-local/$pkg
	case "$local_src" in "$port"/work/build/build/rpm-local/?*) rm -rf -- "$local_src" ;; esac
	mkdir -p "$local_src"
	if [ -x "$repo/packages/$pkg/prepare" ]; then
		"$repo/packages/$pkg/prepare" "$local_src"
	fi
	podman run --rm --arch arm64 \
		-v "$repo/packages/$pkg:/src:ro,z" -v "$local_src:/local:ro,z" \
		-v "$cache:/sources:z" -v "$out:/out:z" \
		"$image" bash -euo pipefail -c '
			dnf5 -q -y install rpm-build rpmdevtools "dnf5-command(builddep)" >/dev/null
			# Packages built earlier (libssc for iio-sensor-proxy) as a repository.
			if [ -f /out/repodata/repomd.xml ]; then
				printf "[gts9p-local]\nname=gts9p local\nbaseurl=file:///out\ngpgcheck=0\n" \
					> /etc/yum.repos.d/gts9p-local.repo
			fi
			top=$HOME/rpmbuild; mkdir -p "$top"/SOURCES "$top"/SPECS
			cp /src/* "$top/SOURCES/"; cp /src/*.spec "$top/SPECS/"
			spec=$(ls "$top"/SPECS/*.spec)
			defs=()
			if [ -f /local/defines ]; then
				while read -r name value; do defs+=(--define "$name $value"); done < /local/defines
			fi
			if [ -f /src/sources.sha256 ]; then
				spectool "${defs[@]}" -g -C /sources "$spec" >/dev/null
				# Every downloaded source must match its pinned hash.
				(cd /sources && sha256sum -c --quiet /src/sources.sha256)
				while read -r _ f; do cp "/sources/$f" "$top/SOURCES/"; done < /src/sources.sha256
			fi
			find /local -maxdepth 1 -type f ! -name defines -exec cp {} "$top/SOURCES/" \;
			dnf5 -q -y builddep "${defs[@]}" "$spec" >/dev/null
			rpmbuild "${defs[@]}" -bb "$spec"
			cp "$top"/RPMS/*/*.rpm /out/
			dnf5 -q -y install createrepo_c >/dev/null && createrepo_c -q --update /out
		'
	rm -rf -- "$local_src"
done

podman run --rm --arch arm64 -v "$out:/out:z" "$image" bash -euo pipefail -c '
	dnf5 -q -y install createrepo_c >/dev/null
	createrepo_c -q /out'
ls -1 "$out"/*.rpm
