# PipeWire's libcamera SPA plugin only, from Fedora's PipeWire 1.6.12 source,
# built against this port's libcamera (packages/libcamera) with the Ubuntu
# port's patch.  Replaces Fedora's pipewire-plugin-libcamera (built against
# Fedora's libcamera); Epoch 1 so Fedora's builds never replace it.
%global spaversion 0.2

Name:           pipewire-plugin-libcamera
Epoch:          1
Version:        1.6.12
Release:        1.gts9p1%{?dist}
Summary:        PipeWire libcamera plugin for the Galaxy Tab S9+ cameras
License:        MIT
URL:            https://pipewire.org/
Source0:        https://gitlab.freedesktop.org/pipewire/pipewire/-/archive/%{version}/pipewire-%{version}.tar.gz
# Do not report a video transform the source already applied.
Patch0:         resolute-0001-libcamera-suppress-redundant-video-transform.patch

BuildRequires:  gcc
BuildRequires:  gcc-c++
BuildRequires:  meson
BuildRequires:  pkgconfig(libudev)
BuildRequires:  libcamera-devel >= 1:0.7.2
Requires:       pipewire%{?_isa} >= %{version}
Requires:       libcamera%{?_isa} >= 1:0.7.2

%description
The libcamera SPA plugin of PipeWire, for the Galaxy Tab S9+ cameras.

%prep
%autosetup -p1 -n pipewire-%{version}

%build
# Plain meson: %%meson forces --auto-features=enabled, and this builds one
# plugin with everything else off.
%set_build_flags
meson setup %{_vpath_builddir} --buildtype=plain --prefix=%{_prefix} --libdir=%{_libdir} \
	--wrap-mode=nodownload --auto-features=disabled -Dspa-plugins=enabled -Ddbus=disabled \
	-Dudev=enabled -Dlibcamera=enabled -Dsession-managers=[] -Dexamples=disabled \
	-Dman=disabled -Dtests=disabled -Dflatpak=disabled -Dpipewire-jack=disabled \
	-Dpipewire-v4l2=disabled -Daudiomixer=disabled -Daudioconvert=disabled \
	-Dbluez5-backend-hsp-native=disabled -Dbluez5-backend-hfp-native=disabled \
	-Dcontrol=disabled -Daudiotestsrc=disabled -Dvideoconvert=disabled -Dvideotestsrc=disabled
ninja -C %{_vpath_builddir} %{?_smp_mflags} spa/plugins/libcamera/libspa-libcamera.so

%install
install -Dm0755 %{_vpath_builddir}/spa/plugins/libcamera/libspa-libcamera.so \
	%{buildroot}%{_libdir}/spa-%{spaversion}/libcamera/libspa-libcamera.so

%files
%license COPYING LICENSE
%{_libdir}/spa-%{spaversion}/libcamera/

%changelog
* Wed Dec 02 2026 Galaxy Tab S9+ port - 1:1.6.12-1.gts9p1
- The libcamera SPA plugin for the SM-X810, with the Ubuntu port's patch.
