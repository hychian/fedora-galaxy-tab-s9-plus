# libcamera for the SM-X810 cameras (HI1337 front and rear, HI847 ultra-wide
# on Qualcomm CAMSS): the commit the Ubuntu port validated (0.7.2 plus 53
# commits: the GPU software ISP) with its sixteen patches (packaging/libcamera)
# and the tablet's tuning files.  Only the simple pipeline and its IPA.
# Replaces Fedora's libcamera, libcamera-ipa and libcamera-tools; Epoch 1 so
# Fedora's builds never replace it.
%global commit 62d4bfc450798cbd57722fa349a245b93b11d1cd
%global shortcommit %(c=%{commit}; echo ${c:0:7})

Name:    libcamera
Epoch:   1
Version: 0.7.2^53.g%{shortcommit}
Release: 1.gts9p6%{?dist}
Summary: A library to support complex camera ISPs
License: LGPL-2.1-or-later
URL:     http://libcamera.org/

Source0: https://gitlab.freedesktop.org/camera/libcamera/-/archive/%{commit}/%{name}-%{commit}.tar.bz2
Source1: 70-libcamera.rules
Source2: hi1337-gts9u.yaml
Source3: hi847.yaml
Source4: hi1337-gts9u-front.yaml
Patch1:  0001-libipa-add-hynix-hi1337-hi847-gain-helpers.patch
Patch2:  0002-simple-software-autofocus.patch
Patch3:  0003-software-isp-preserve-full-field-of-view.patch
Patch4:  0004-simple-reset-qcom-camss-links-before-configure.patch
Patch5:  0005-release-gpu-context-on-camera-stop.patch
Patch6:  0006-center-gpu-metering-and-track-focus.patch
Patch7:  0007-reduce-noise-in-software-focus-metric.patch
Patch8:  0008-tuned-tone-saturation-and-lens-shading.patch
Patch9:  0009-hold-focus-until-the-scene-changes.patch
Patch10: 0010-bound-white-balance-gains.patch
Patch11: 0011-lens-distortion-correction.patch
Patch12: 0012-faster-focus-scan.patch
Patch13: 0013-faster-exposure-control.patch
Patch14: 0014-denoise-and-highlight-recovery.patch
Patch15: 0015-steadier-faster-autofocus-statistics.patch
Patch16: 0016-precise-focus-metric.patch

BuildRequires: gcc-c++
BuildRequires: meson
BuildRequires: ninja-build
BuildRequires: openssl
BuildRequires: pkgconfig(glib-2.0)
BuildRequires: gnutls-devel
BuildRequires: libatomic
BuildRequires: pkgconfig(libdw)
BuildRequires: libevent-devel
BuildRequires: libjpeg-turbo-devel
BuildRequires: libtiff-devel
BuildRequires: libyaml-devel
BuildRequires: pkgconfig(libdrm)
BuildRequires: pkgconfig(egl)
BuildRequires: pkgconfig(glesv2)
BuildRequires: python3-jinja2
BuildRequires: python3-ply
BuildRequires: python3-pyyaml
BuildRequires: systemd-devel
Requires:      %{name}-ipa%{?_isa} = %{epoch}:%{version}-%{release}

%description
libcamera with the simple pipeline, the simple IPA and the GPU software ISP,
for the Samsung Galaxy Tab S9+ cameras.

%package     devel
Summary:     Development package for %{name}
Requires:    %{name}%{?_isa} = %{epoch}:%{version}-%{release}

%description devel
Files for development with %{name}.

%package     ipa
Summary:     ISP Image Processing Algorithm Plugins for %{name}
License:     LGPL-2.1-or-later AND BSD-2-Clause
Requires:    %{name}%{?_isa} = %{epoch}:%{version}-%{release}

%description ipa
The simple IPA, with the Galaxy Tab S9+ tuning files.

%package     tools
Summary:     Tools for %{name}
License:     LGPL-2.1-or-later AND BSD-3-Clause
Requires:    %{name}%{?_isa} = %{epoch}:%{version}-%{release}

%description tools
The cam command line tool.

%prep
%autosetup -p1 -n %{name}-%{commit}

%build
export CFLAGS="%{optflags} -Wno-deprecated-declarations"
export CXXFLAGS="%{optflags} -Wno-deprecated-declarations --param=max-devirt-targets=1"
%meson \
    -Dpipelines=simple -Dipas=simple -Dsoftisp-gpu=enabled \
    -Dgstreamer=disabled -Dcam=enabled -Dcam-output-kms=disabled \
    -Dcam-output-sdl2=disabled -Dqcam=disabled -Ddocumentation=disabled \
    -Dtest=false -Dlc-compliance=disabled -Dpycamera=disabled \
    -Dv4l2=disabled -Dtracing=disabled -Dlibunwind=disabled
%meson_build

# Stripping invalidates the IPA signatures: re-sign after it, as Fedora does.
%define __spec_install_post \
    %{?__debug_package:%{__debug_install_post}} \
    %{__arch_install_post} \
    %{__os_install_post} \
    %{builddir}/%{name}-%{commit}/src/ipa/ipa-sign-install.sh %{builddir}/%{name}-%{commit}/%{_vpath_builddir}/src/ipa-priv-key.pem %{buildroot}/%{_libdir}/libcamera/ipa/ipa_*.so \
%{nil}

%install
%meson_install
install -D -m 644 %{SOURCE1} %{buildroot}%{_udevrulesdir}/70-libcamera.rules
install -D -m 644 %{SOURCE2} %{buildroot}%{_datadir}/libcamera/ipa/simple/hi1337-gts9u.yaml
install -D -m 644 %{SOURCE3} %{buildroot}%{_datadir}/libcamera/ipa/simple/hi847.yaml
install -D -m 644 %{SOURCE4} %{buildroot}%{_datadir}/libcamera/ipa/simple/hi1337-gts9u-front.yaml

%files
%license COPYING.rst LICENSES/LGPL-2.1-or-later.txt
%{_libdir}/libcamera*.so.0.7
%{_libdir}/libcamera*.so.0.7.2
%{_udevrulesdir}/70-libcamera.rules

%files devel
%{_includedir}/%{name}/
%{_libdir}/libcamera*.so
%{_libdir}/pkgconfig/libcamera-base.pc
%{_libdir}/pkgconfig/libcamera.pc

%files ipa
%{_datadir}/libcamera/
%{_libdir}/libcamera/
%{_libexecdir}/libcamera/

%files tools
%license LICENSES/GPL-2.0-only.txt
%{_bindir}/cam
%{_bindir}/libcamera-bug-report

%changelog
* Sun Dec 06 2026 Galaxy Tab S9+ port - 1:0.7.2^53.g62d4bfc-1.gts9p6
- The focus metric keeps fractional precision, so focus can be found in
  dim scenes.

* Sun Dec 06 2026 Galaxy Tab S9+ port - 1:0.7.2^53.g62d4bfc-1.gts9p5
- Statistics every other frame instead of every fourth, and autofocus
  waits for the exposure to settle, so focus scans finish and pick the
  right position.

* Sun Dec 06 2026 Galaxy Tab S9+ port - 1:0.7.2^53.g62d4bfc-1.gts9p4
- Correct lens distortion on the front and ultra-wide cameras; the front
  camera gets its own tuning file.
- Faster focus scan, faster exposure changes, noise reduction that also
  hides stuck pixels, and blown highlights fade to white instead of green.

* Wed Dec 02 2026 Galaxy Tab S9+ port - 1:0.7.2^53.g62d4bfc-1.gts9p1
- The Ubuntu port's libcamera build for the SM-X810, from Fedora's spec.
