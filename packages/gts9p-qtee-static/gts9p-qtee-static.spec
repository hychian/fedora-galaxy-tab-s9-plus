# Qualcomm's QTEE client (libqcomtee) and QCBOR, static, at the commits the
# EL721 fingerprint driver was validated with.  Build-time only: libfprint's
# EL721 driver and the fingerprint secure owner link them in, so the tablet
# needs no private runtime ABI.  The two patches let the driver keep its
# SPCOM allocation (packaging/libfprint/patches).
%global debug_package %{nil}
%global teec_commit 736419e25a2036aac3292a10a93e394a90750ca3
%global qcbor_commit 4ace4620d549f22c1163c5b00d3ae0c0dae1d207

Name:           gts9p-qtee-static
Version:        0
Release:        1.git%{sub %{teec_commit} 1 7}%{?dist}
Summary:        Static Qualcomm QTEE client and QCBOR for the EL721 driver
License:        BSD-3-Clause-Clear AND BSD-3-Clause
URL:            https://github.com/qualcomm/quic-teec
Source0:        https://github.com/qualcomm/quic-teec/archive/%{teec_commit}.tar.gz#/quic-teec-%{teec_commit}.tar.gz
Source1:        https://github.com/laurencelundblade/QCBOR/archive/%{qcbor_commit}.tar.gz#/QCBOR-%{qcbor_commit}.tar.gz
Patch0:         0002-qcomtee-expose-memory-fd.patch
Patch1:         0003-qcomtee-register-dmabuf.patch

BuildRequires:  gcc
BuildRequires:  cmake
BuildRequires:  make

%description
Static libqcomtee and libqcbor with headers, under %{_prefix}/lib/gts9p-qtee,
for building the SM-X810 fingerprint stack.

%prep
%setup -q -c -T -a 0 -a 1
cd quic-teec-%{teec_commit}
%autopatch -p1

%build
prefix=$PWD/stage%{_prefix}/lib/gts9p-qtee
cmake -S QCBOR-%{qcbor_commit} -B build-qcbor -DCMAKE_BUILD_TYPE=Release \
	-DBUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
	-DCMAKE_C_FLAGS="%{optflags}" -DCMAKE_INSTALL_PREFIX=$prefix
cmake --build build-qcbor %{?_smp_mflags}
cmake --install build-qcbor
cmake -S quic-teec-%{teec_commit} -B build-qcomtee -DCMAKE_BUILD_TYPE=Release \
	-DBUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
	-DCMAKE_C_FLAGS="%{optflags}" -DCMAKE_INSTALL_PREFIX=$prefix \
	-DQCBOR_DIR_HINT=$prefix
cmake --build build-qcomtee %{?_smp_mflags}
cmake --install build-qcomtee

%install
mkdir -p %{buildroot}%{_prefix}/lib/gts9p-qtee
cp -a stage%{_prefix}/lib/gts9p-qtee/{include,lib*} %{buildroot}%{_prefix}/lib/gts9p-qtee/
# Only the two static archives and their headers.
find %{buildroot}%{_prefix}/lib/gts9p-qtee -type f \( -name '*.so*' -o -name '*.cmake' \) -delete
find %{buildroot}%{_prefix}/lib/gts9p-qtee -depth -type d -empty -delete
test -f %{buildroot}%{_prefix}/lib/gts9p-qtee/lib*/libqcomtee.a
test -f %{buildroot}%{_prefix}/lib/gts9p-qtee/lib*/libqcbor.a

%files
%license quic-teec-%{teec_commit}/LICENSE.txt
%{_prefix}/lib/gts9p-qtee/

%changelog
* Wed Dec 02 2026 Galaxy Tab S9+ port - 0-1
- Static QTEE client and QCBOR for the SM-X810 fingerprint stack.
