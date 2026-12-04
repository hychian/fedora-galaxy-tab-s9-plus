# The charging screen: shown instead of the desktop when the tablet is
# switched on by plugging in a charger (Samsung's charger boot).
Name:           gts9p-charger
Version:        1.0
Release:        %{gts9p_release}%{?dist}
Summary:        Charging screen for the Galaxy Tab S9+ (SM-X810) charger boot
License:        MIT
ExclusiveArch:  aarch64
Source0:        gts9p-charger.tar

BuildRequires:  gcc
BuildRequires:  systemd-rpm-macros
BuildRequires:  pkgconfig(libdrm)
BuildRequires:  pkgconfig(cairo)
Requires:       systemd

%description
When the bootloader reports a charger boot, a systemd generator starts
gts9p-charger.target instead of the desktop: a rounded bar filled to the
battery's charge with the percentage, drawn straight to the panel through
DRM. The screen turns off after two minutes; the power button turns it on,
and holding it starts the system.

%prep
%setup -q -c -T
tar -xf %{SOURCE0}

%build
gcc -std=c11 -Wall -Wextra -Werror %{optflags} %{build_ldflags} -o gts9p-charger gts9p-charger.c \
	$(pkg-config --cflags --libs libdrm cairo) -lm

%install
install -Dm0755 gts9p-charger %{buildroot}%{_libexecdir}/gts9p-charger
install -Dm0755 gts9p-charger-generator %{buildroot}%{_systemdgeneratordir}/gts9p-charger-generator
for unit in gts9p-charger.target gts9p-charger.service \
		gts9p-charger-test-continue.timer gts9p-charger-test-continue.service; do
	install -Dm0644 $unit %{buildroot}%{_unitdir}/$unit
done
install -Dm0644 charger.conf %{buildroot}%{_sysconfdir}/gts9p/charger.conf

%files
%{_libexecdir}/gts9p-charger
%{_systemdgeneratordir}/gts9p-charger-generator
%{_unitdir}/gts9p-charger.target
%{_unitdir}/gts9p-charger.service
%{_unitdir}/gts9p-charger-test-continue.timer
%{_unitdir}/gts9p-charger-test-continue.service
%dir %{_sysconfdir}/gts9p
%config(noreplace) %{_sysconfdir}/gts9p/charger.conf

%changelog
* Fri Dec 04 2026 Galaxy Tab S9+ port - 1.0
- The charging screen for the charger boot.
