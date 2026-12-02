# Device files for the Galaxy Tab S9+ Wi-Fi (SM-X810): services, helpers,
# udev rules, ALSA/WirePlumber configuration and the S9+ defaults.  Source:
# packaging/ubuntu-gts9u-device and packaging/gts9p in this repository, staged
# by scripts/gts9p/stage-device-tree.sh (packages/gts9p-device/prepare).
%global debug_package %{nil}

Name:           gts9p-device
Version:        1.0
Release:        %{gts9p_release}%{?dist}
Summary:        Galaxy Tab S9+ Wi-Fi (SM-X810) device support
License:        MIT
BuildArch:      noarch
Source0:        gts9p-device.tar

BuildRequires:  systemd-rpm-macros
Requires:       systemd
Requires:       util-linux
Requires:       e2fsprogs
Requires:       alsa-ucm
Requires:       colord
Requires:       qrtr
Requires:       pd-mapper
# hciconfig, for ubuntu-gts9u-bluetooth-address
Requires:       bluez
Requires:       bluez-deprecated
# The sensor stack (packages/libssc, hexagonrpc, iio-sensor-proxy): Fedora's
# own iio-sensor-proxy has no SSC support.
Requires:       libssc
Requires:       hexagonrpc
Requires:       iio-sensor-proxy >= 1:3.9
# The fingerprint and other GTK helpers
Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita

%description
Services, helpers and configuration that make Fedora run on the Samsung
Galaxy Tab S9+ Wi-Fi (SM-X810): panel cold-boot recovery, ADSP and audio,
power key, sleep, Bluetooth and Wi-Fi addresses, battery and RTC helpers,
and dnf's exclusion of Fedora's kernel and firmware.

%prep
%setup -q -c -T
tar -xf %{SOURCE0}

%install
mkdir -p %{buildroot}
cp -a . %{buildroot}/
# Files and links are ours; of the directories, only the port's own.
(
	cd %{buildroot}
	find . \( -type f -o -type l \) | sed 's|^\.||' | sort | while read -r f; do
		case "$f" in
			/etc/*) echo "%%config(noreplace) \"$f\"" ;;
			*) echo "\"$f\"" ;;
		esac
	done
	find . -mindepth 1 -type d \( -name '*gts9*' -o -name '*galaxy*' \) | sed 's|^\.||' | sort |
		sed 's|^\(.*\)$|%%dir "\1"|'
) > %{_builddir}/gts9p-device.files

%post
# On first installation, enable what the presets enable (an image build
# applies them anyway; a live install needs it here).
if [ "$1" -eq 1 ]; then
	units=$(sed -n 's/^enable //p' %{_prefix}/lib/systemd/system-preset/80-gts9p.preset)
	systemctl --no-reload preset $units >/dev/null 2>&1 || :
	units=$(sed -n 's/^enable //p' %{_prefix}/lib/systemd/user-preset/80-gts9p.preset)
	systemctl --no-reload --global preset $units >/dev/null 2>&1 || :
fi

%files -f %{_builddir}/gts9p-device.files

%changelog
* Tue Dec 01 2026 Galaxy Tab S9+ port - 1.0
- First RPM of the SM-X810 device files (phase 2 of docs/fedora-plan.md).
