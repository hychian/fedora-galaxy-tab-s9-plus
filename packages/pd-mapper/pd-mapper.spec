# Fedora does not package pd-mapper; this port's ADSP needs it (the kernel's
# own QCOM_PD_MAPPER is a module the image does not carry).
Name:           pd-mapper
Version:        1.1
Release:        1.gts9p%{?dist}
Summary:        Qualcomm protection domain mapper
License:        BSD-3-Clause
URL:            https://github.com/linux-msm/pd-mapper
Source0:        %{url}/archive/refs/tags/v%{version}.tar.gz#/%{name}-%{version}.tar.gz

BuildRequires:  gcc
BuildRequires:  make
BuildRequires:  qrtr-devel
BuildRequires:  xz-devel
BuildRequires:  systemd-rpm-macros

%description
Resolves Qualcomm protection domains for the remote processors' QMI service
registry, from the JSON maps next to their firmware.

%prep
%autosetup

%build
%make_build CFLAGS="%{optflags}" LDFLAGS="%{build_ldflags} -lqrtr -llzma" prefix=%{_prefix}

%install
%make_install prefix=%{_prefix} servicedir=%{_unitdir}

%post
%systemd_post pd-mapper.service

%preun
%systemd_preun pd-mapper.service

%postun
%systemd_postun_with_restart pd-mapper.service

%files
%license LICENSE
%{_bindir}/pd-mapper
%{_unitdir}/pd-mapper.service

%changelog
* Tue Dec 01 2026 Galaxy Tab S9+ port - 1.1-1.gts9p
- Packaged for the SM-X810 Fedora port.
