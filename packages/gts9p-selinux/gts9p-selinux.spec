# SELinux policy module for the Galaxy Tab S9+ (SM-X810) port: rules and file
# labels for Fedora's confined daemons working with this hardware (fprintd
# with the EL721 driver, iio-sensor-proxy with SSC, NetworkManager).  Source:
# packaging/selinux.
%global selinuxtype targeted
%global modulename gts9p

Name:           gts9p-selinux
Version:        1.0
Release:        %{gts9p_release}%{?dist}
Summary:        SELinux policy module for the Galaxy Tab S9+ port
License:        MIT
BuildArch:      noarch
Source0:        gts9p.te
Source1:        gts9p.fc
Source2:        gts9p-selinux-enforce.service

BuildRequires:  make
BuildRequires:  selinux-policy-devel
BuildRequires:  systemd-rpm-macros
Requires:       selinux-policy-%{selinuxtype}
Requires(post): selinux-policy-%{selinuxtype}
Requires(post): policycoreutils
%{?selinux_requires}

%description
Policy rules and file contexts that let Fedora's confined fprintd,
iio-sensor-proxy and NetworkManager work with the Galaxy Tab S9+ hardware
under an enforcing SELinux.

%prep
%setup -q -c -T
cp %{SOURCE0} %{SOURCE1} %{SOURCE2} .

%build
make -f %{_datadir}/selinux/devel/Makefile %{modulename}.pp
bzip2 -9 %{modulename}.pp

%install
install -D -m 0644 %{modulename}.pp.bz2 %{buildroot}%{_datadir}/selinux/packages/%{selinuxtype}/%{modulename}.pp.bz2
install -D -m 0644 gts9p-selinux-enforce.service %{buildroot}%{_unitdir}/gts9p-selinux-enforce.service
mkdir -p %{buildroot}%{_sharedstatedir}/gts9p-selinux

%pre
%selinux_relabel_pre -s %{selinuxtype}

%post
%systemd_post gts9p-selinux-enforce.service
%selinux_modules_install -s %{selinuxtype} %{_datadir}/selinux/packages/%{selinuxtype}/%{modulename}.pp.bz2

%preun
%systemd_preun gts9p-selinux-enforce.service

%postun
if [ $1 -eq 0 ]; then
	%selinux_modules_uninstall -s %{selinuxtype} %{modulename}
fi

%posttrans
%selinux_relabel_post -s %{selinuxtype}
# Labels for what exists now (the runtime directories, devices).
restorecon -R /run/gts9u-fingerprint /run/gts9u-fingerprint-ui /var/lib/gts9u-fingerprint \
	/var/lib/ubuntu-gts9u/fingerprint /dev/tee0 /dev/k250a >/dev/null 2>&1 || :

%files
%{_unitdir}/gts9p-selinux-enforce.service
%dir %{_sharedstatedir}/gts9p-selinux
%ghost %{_sharedstatedir}/gts9p-selinux/enforce-after-relabel
%{_datadir}/selinux/packages/%{selinuxtype}/%{modulename}.pp.bz2
%ghost %verify(not md5 size mode mtime) %{_sharedstatedir}/selinux/%{selinuxtype}/active/modules/200/%{modulename}

%changelog
* Thu Dec 03 2026 Galaxy Tab S9+ port - 1.0
- First module, from the denials of a permissive run (phase 5 of docs/fedora-plan.md).
