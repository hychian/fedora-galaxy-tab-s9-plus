# Gts9uPresented: tells the fingerprint overlay (gts9u-fingerprint-overlay)
# when a frame has actually been presented, from Mutter's Clutter.  Built
# against Fedora's Mutter API as packaging/gnome-presented-bridge/build.sh
# builds it for Ubuntu's.
%global mutter_api 51
%global mutter_dir %{_libdir}/mutter-%{mutter_api}

Name:           gts9p-presented-bridge
Version:        1.0
Release:        %{gts9p_release}%{?dist}
Summary:        Frame-presented notifications for the SM-X810 fingerprint overlay
License:        MIT
ExclusiveArch:  aarch64
Source0:        gts9p-presented-bridge.tar

BuildRequires:  gcc
BuildRequires:  pkgconfig(mutter-clutter-%{mutter_api})
BuildRequires:  gobject-introspection-devel
Requires:       mutter%{?_isa}

%description
A small GObject library and its typelib, Gts9uPresented-1.0, used by the
Galaxy Tab S9+ fingerprint overlay extension.

%prep
%setup -q -c -T
tar -xf %{SOURCE0}

%build
gcc -std=c11 -fPIC -shared -Wall -Wextra -Werror %{optflags} %{build_ldflags} \
	-Wl,-rpath,%{mutter_dir} -Wl,-soname,libgts9u-presented.so \
	-o libgts9u-presented.so gts9u-presented-watcher.c \
	$(pkg-config --cflags --libs mutter-clutter-%{mutter_api})
GI_TYPELIB_PATH=%{mutter_dir} LD_LIBRARY_PATH=".:%{mutter_dir}" \
g-ir-scanner --quiet --warn-all --namespace=Gts9uPresented --nsversion=1.0 \
	--identifier-prefix=Gts9u --symbol-prefix=gts9u \
	--library=gts9u-presented --library-path=. \
	--add-include-path=%{mutter_dir} \
	--include=Clutter-%{mutter_api} --pkg=mutter-clutter-%{mutter_api} --pkg=gobject-2.0 \
	--output=Gts9uPresented-1.0.gir \
	gts9u-presented-watcher.h gts9u-presented-watcher.c
g-ir-compiler --includedir=%{mutter_dir} Gts9uPresented-1.0.gir -o Gts9uPresented-1.0.typelib

%install
install -Dm0755 libgts9u-presented.so %{buildroot}%{_libdir}/libgts9u-presented.so
install -Dm0644 Gts9uPresented-1.0.typelib %{buildroot}%{_libdir}/girepository-1.0/Gts9uPresented-1.0.typelib

%files
%{_libdir}/libgts9u-presented.so
%{_libdir}/girepository-1.0/Gts9uPresented-1.0.typelib

%changelog
* Wed Dec 02 2026 Galaxy Tab S9+ port - 1.0
- The presented-frame bridge for Mutter 51.
