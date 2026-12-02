# This port's Linux for the Galaxy Tab S9+ Wi-Fi (SM-X810): the modules, and
# the Android boot set (boot, init_boot, vendor_boot, dtbo) that
# gts9p-kernel-install writes to the tablet's boot partitions.  Source: a
# scripts/build-mainline-kernel.sh output, packed by packages/gts9p-kernel/prepare.
#
# The modules are signed: nothing may strip or recompress them.
%global debug_package %{nil}
%global __os_install_post %{nil}
%global __brp_strip %{nil}

Name:           gts9p-kernel
Version:        %{gts9p_kversion}
Release:        %{gts9p_release}%{?dist}
Summary:        Linux %{gts9p_kver} for the Galaxy Tab S9+ Wi-Fi (SM-X810)
License:        GPL-2.0-only
ExclusiveArch:  aarch64
AutoReqProv:    no
Source0:        gts9p-kernel.tar

Requires:       coreutils
Requires:       util-linux
Requires:       systemd
Requires(posttrans): coreutils util-linux systemd

%description
The Linux kernel and modules this port builds for the Samsung Galaxy Tab S9+
Wi-Fi.  The tablet boots from its Android boot partitions; on installation
and upgrade the boot set is checked, the partitions it changes are saved and
then written and read back.  Holds the tablet's Bluetooth firmware in
vendor_boot: for one tablet only.

%prep
%setup -q -c -T
tar -xf %{SOURCE0}

%install
mkdir -p %{buildroot}
cp -a . %{buildroot}/

%posttrans
/usr/libexec/gts9p-kernel-install %{gts9p_kver} || :

%files
%dir /usr/lib/modules/%{gts9p_kver}
/usr/lib/modules/%{gts9p_kver}/*
/usr/libexec/gts9p-kernel-install

%changelog
* Tue Dec 01 2026 Galaxy Tab S9+ port - 7.2.9
- First RPM of the SM-X810 kernel (phase 2 of docs/fedora-plan.md).
