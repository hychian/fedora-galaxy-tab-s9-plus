# Ubuntu's v4l2-relayd 0.1.2 (not in Fedora) with the Ubuntu port's three
# patches: publishes the processed libcamera PipeWire sources as ordinary V4L2
# devices (v4l2loopback) for browsers.  One C file, compiled directly as the
# Ubuntu build did; the units come from gts9p-device.
Name:           v4l2-relayd
Version:        0.1.2
Release:        1.gts9p1%{?dist}
Summary:        On-demand V4L2 camera relay
License:        GPL-2.0-only
URL:            https://git.launchpad.net/v4l2-relayd
Source0:        https://archive.ubuntu.com/ubuntu/pool/universe/v/v4l2-relayd/v4l2-relayd_%{version}.orig.tar.xz
Patch1:         0001-recreate-input-after-stream-error.patch
Patch2:         0002-preempt-active-camera-on-handover.patch
Patch3:         0003-stop-splash-without-readers.patch

BuildRequires:  gcc
BuildRequires:  pkgconfig(glib-2.0)
BuildRequires:  pkgconfig(gio-unix-2.0)
BuildRequires:  pkgconfig(gstreamer-1.0)
BuildRequires:  pkgconfig(gstreamer-app-1.0)
BuildRequires:  pkgconfig(gstreamer-video-1.0)
Requires:       pipewire-gstreamer
Requires:       gstreamer1-plugins-base
Requires:       gstreamer1-plugins-good

%description
v4l2-relayd relays a GStreamer source (here the PipeWire camera sources) to
a v4l2loopback device when a client opens it.

%prep
%autosetup -p1 -n v4l2-relayd-%{version}

%build
gcc -std=gnu11 %{optflags} -Wall -Werror \
	-DG_LOG_DOMAIN=\"v4l2_relayd\" -DV4L2_RELAYD_VERSION=\"%{version}\" \
	-o v4l2-relayd src/v4l2-relayd.c %{build_ldflags} \
	$(pkg-config --cflags --libs glib-2.0 gio-unix-2.0 gstreamer-1.0 gstreamer-app-1.0 gstreamer-video-1.0)

%install
install -Dm0755 v4l2-relayd %{buildroot}%{_bindir}/v4l2-relayd

%files
%license LICENSE
%{_bindir}/v4l2-relayd

%changelog
* Wed Dec 02 2026 Galaxy Tab S9+ port - 0.1.2-1.gts9p1
- Ubuntu's 0.1.2 with the Ubuntu port's patches.
