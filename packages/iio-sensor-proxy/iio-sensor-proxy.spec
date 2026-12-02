# Fedora's iio-sensor-proxy 3.9 (3.9-3.fc45), rebuilt with Qualcomm SSC
# support: the SM-X810's accelerometer, compass and light sensor are in the
# ADSP, reached through libssc, not IIO devices.  Epoch 1 so Fedora's builds
# (Epoch 0, without SSC) never replace it.  Patches from packaging/sensors.
Name:           iio-sensor-proxy
Epoch:          1
Version:        3.9
Release:        3.gts9p1%{?dist}
Summary:        IIO accelerometer sensor to input device proxy

License:        GPL-3.0-or-later
URL:            https://gitlab.freedesktop.org/hadess/iio-sensor-proxy
Source0:        %{url}/-/archive/%{version}/%{name}-%{version}.tar.bz2
# A client that claims a sensor while SSC discovery is still running.
Patch0:         fix-early-ssc-claim-race.patch
# Watchers that read the properties during SSC discovery (Mutter) must hear
# about the accelerometer too, not only clients that claimed it.
Patch1:         announce-sensors-after-ssc-discovery.patch

BuildRequires:  meson
BuildRequires:  gcc
BuildRequires:  pkgconfig(udev)
BuildRequires:  pkgconfig(systemd)
BuildRequires:  pkgconfig(gio-2.0)
BuildRequires:  pkgconfig(gudev-1.0)
BuildRequires:  pkgconfig(polkit-gobject-1)
BuildRequires:  pkgconfig(libssc)
BuildRequires:  systemd
%{?systemd_requires}

%description
%{summary}, with Qualcomm Sensor Core (SSC) support.

%prep
%autosetup -p1

%build
%meson -Dgtk_doc=false -Dgtk-tests=false -Dssc-support=enabled
%meson_build

%install
%meson_install

%post
%systemd_post %{name}.service

%preun
%systemd_preun %{name}.service

%postun
%systemd_postun_with_restart %{name}.service

%files
%license COPYING
%doc README.md
%{_bindir}/monitor-sensor
%{_libexecdir}/%{name}
%{_unitdir}/%{name}.service
%{_udevrulesdir}/*-%{name}.rules
%{_datadir}/dbus-1/system.d/net.hadess.SensorProxy.conf
%{_datadir}/polkit-1/actions/net.hadess.SensorProxy.policy

%changelog
* Tue Dec 01 2026 Galaxy Tab S9+ port - 1:3.9-3.gts9p1
- Fedora's 3.9-3 with -Dssc-support=enabled and the Ubuntu port's two SSC
  patches; no docs subpackage.
