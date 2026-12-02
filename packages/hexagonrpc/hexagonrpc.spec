# FastRPC daemon (hexagonrpcd): serves the ADSP sensor protection domain its
# files (the sensor registry), without which the SSC publishes no sensors.
# Not in Fedora.  Patches from packaging/sensors (the Ubuntu port's,
# unchanged); the units are the ones the Ubuntu build authored (upstream ships
# none), with the board's -R tree from gts9p-device's drop-in.
Name:           hexagonrpc
Version:        0.4.0
Release:        1.gts9p%{?dist}
Summary:        Qualcomm Hexagon FastRPC daemon and library
License:        GPL-3.0-only
URL:            https://github.com/linux-msm/hexagonrpc
Source0:        %{url}/archive/refs/tags/v%{version}.tar.gz#/%{name}-%{version}.tar.gz
Source1:        10-fastrpc.rules
# Samsung's sensor firmware writes its registry cache.
Patch0:         support-samsung-sensor-registry-writes.patch
Patch1:         fix-fwrite-arity.patch
Patch2:         add-apps-std-rename.patch
Patch3:         raise-listener-inbuf-limit.patch

BuildRequires:  gcc
BuildRequires:  meson
BuildRequires:  systemd-rpm-macros
Requires:       %{name}-libs%{?_isa} = %{version}-%{release}

%description
hexagonrpcd answers the Hexagon DSPs' FastRPC requests for files and other
services of the application processor.  On Qualcomm SoCs whose sensors live
in the ADSP it serves the sensor registry to the sensor protection domain.

%package libs
Summary:        Hexagon FastRPC client library

%description libs
libhexagonrpc, the library hexagonrpcd and its clients use.

%prep
%autosetup -p1

%build
%meson
%meson_build

%install
%meson_install
rm -f %{buildroot}%{_libdir}/libhexagonrpc.so
install -Dm0644 %{SOURCE1} %{buildroot}%{_udevrulesdir}/10-fastrpc.rules
install -d %{buildroot}%{_sysusersdir}
echo 'u fastrpc - "FastRPC" /var/lib/fastrpc /usr/sbin/nologin' > %{buildroot}%{_sysusersdir}/hexagonrpc.conf
install -d %{buildroot}%{_unitdir}
cat > %{buildroot}%{_unitdir}/hexagonrpcd-adsp-sensorspd.service <<'UNIT'
[Unit]
Description=HexagonFS daemon for the ADSP sensor protection domain
Documentation=man:hexagonrpcd(1)
# Deep sleep power-collapses the DSP, so this is stopped for the transition
# and restarted afterwards rather than left to fail.
Conflicts=suspend.target
Before=suspend.target

[Service]
Type=simple
# The board-specific -R tree and ordering come from a drop-in.
ExecStart=/usr/bin/hexagonrpcd -f /dev/fastrpc-adsp -d adsp -s
User=fastrpc
Group=fastrpc
Restart=no

[Install]
WantedBy=multi-user.target
UNIT
cat > %{buildroot}%{_unitdir}/hexagonrpcd-adsp-rootpd.service <<'UNIT'
[Unit]
Description=HexagonFS daemon for the ADSP root protection domain
Documentation=man:hexagonrpcd(1)
Conflicts=suspend.target
Before=suspend.target

[Service]
Type=simple
ExecStart=/usr/bin/hexagonrpcd -f /dev/fastrpc-adsp -d adsp
User=fastrpc
Group=fastrpc
Restart=no

[Install]
WantedBy=multi-user.target
UNIT

%post
%systemd_post hexagonrpcd-adsp-sensorspd.service hexagonrpcd-adsp-rootpd.service

%preun
%systemd_preun hexagonrpcd-adsp-sensorspd.service hexagonrpcd-adsp-rootpd.service

%postun
%systemd_postun hexagonrpcd-adsp-sensorspd.service hexagonrpcd-adsp-rootpd.service

%files
%license COPYING
%{_bindir}/hexagonrpcd
%{_libexecdir}/hexagonrpc/
%{_mandir}/man1/hexagonrpcd.1*
%{_udevrulesdir}/10-fastrpc.rules
%{_sysusersdir}/hexagonrpc.conf
%{_unitdir}/hexagonrpcd-adsp-sensorspd.service
%{_unitdir}/hexagonrpcd-adsp-rootpd.service

%files libs
%license COPYING
%{_libdir}/libhexagonrpc.so.*

%changelog
* Tue Dec 01 2026 Galaxy Tab S9+ port - 0.4.0-1.gts9p
- Packaged for the SM-X810 Fedora port with the Ubuntu port's patches.
