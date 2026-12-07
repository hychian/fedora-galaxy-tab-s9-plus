# Building the Fedora image from scratch

This guide builds the same installation ZIP that the
[releases](https://github.com/kat1ewolf/fedora-galaxy-tab-s9-plus/releases)
publish: Fedora 45 Workstation for the Galaxy Tab S9+ Wi-Fi (`SM-X810`),
flashed from TWRP. If you only want to install Fedora, use a release instead
([README](../README.md#installation)).

> [!IMPORTANT]
> The image you build carries **your own tablet's firmware**, read from it
> under One UI. It is for that tablet. Don't publish it.

## What you need

### A Linux PC

The build runs as an ordinary user on an x86-64 or arm64 Linux PC. It is
used on CachyOS (Arch); any current distribution with these works:

| Tool | Used for |
|---|---|
| `git`, `python3`, `curl` | Sources and scripts |
| `clang` ≥ 17, `lld`, `llvm`, `make`, `bc`, `flex`, `bison`, `openssl`, `libelf`, `pahole` | The kernel (built with `LLVM=1`) |
| `podman` (rootless) and `qemu-user-static` with its binfmt handlers for aarch64 | Building the RPMs in a Fedora aarch64 container |
| `mkosi` ≥ 25, `unshare` (util-linux), subordinate IDs for your user in `/etc/subuid` and `/etc/subgid` | The root filesystem |
| `e2fsprogs` ≥ 1.47.1 (`mke2fs -d` reading a tarball), `zstd`, `debugfs` | The ext4 image |
| `mkbootimg`, `avbtool` (Android's mkbootimg and avb tools), `lz4`, `dtc`, `cpio`, `zip`, `unzip`, `bsdtar` | The Android boot images and the TWRP ZIP |
| `adb` | Reading the firmware from the tablet |
| `debootstrap`, `xz`, `sudo` | adbd, which still builds in an Ubuntu chroot (step 7) |

Check the aarch64 binfmt handler with `ls /proc/sys/fs/binfmt_misc/`: it
lists `qemu-aarch64` when it is registered.

Allow about 60 GB of disk space and a few hours for the first build. On an
x86-64 PC the RPMs and the root filesystem are built under qemu emulation,
which is the slow part.

### The tablet, rooted, on One UI

Step 2 reads the firmware from your tablet while it runs One UI with Magisk
root and USB debugging on. That is the same state the
[installation](../README.md#installation) needs, so do it before installing.

## 1. The workspace

The scripts expect one folder holding this repository and everything it
reads (`PORT_DIR`, the repository's parent by default):

```sh
mkdir -p ~/s9p && cd ~/s9p
git clone --recurse-submodules https://github.com/kat1ewolf/fedora-galaxy-tab-s9-plus.git ubuntu-galaxy-tab-s9-ultra
cd ubuntu-galaxy-tab-s9-ultra
git checkout s9p-only
git submodule update --init
```

The folder name `ubuntu-galaxy-tab-s9-ultra` is what the scripts and docs
call it; keep it.

When it is done, the workspace looks like this:

```
~/s9p/
├── ubuntu-galaxy-tab-s9-ultra/      this repository
├── device-info/info/firmware/       your tablet's firmware (step 2)
├── flash/                           vbmeta.img and SHA256SUMS (step 3)
├── ubuntu-26.04-sm-x910-v2.0.0.zip  the Ultra release (step 4)
└── work/                            sources, build trees and outputs
```

All commands below run from `~/s9p/ubuntu-galaxy-tab-s9-ultra`.

## 2. Your tablet's firmware

The DSPs, GPU, Wi-Fi, Bluetooth, sensors and speakers need Samsung's
firmware, which can't be redistributed. Read it from your tablet:

1. On the tablet: Settings → Developer options → USB debugging on. Connect
   the USB cable and allow the PC.
2. In Magisk → Superuser, allow root for **Shell** when the prompt appears.
3. On the PC:

   ```sh
   bash scripts/gts9p/collect-device-info.sh ../device-info
   ```

It only reads. It writes two folders:

- `device-info/info/`: hardware facts and `info/firmware/*.tar`, which the
  build uses.
- `device-info/backup/`: raw copies of the partitions that can't be
  recreated (EFS, persist, modem calibration…). **Keep them safe and
  private.** The build never reads them; they are your way back if
  something goes very wrong.

## 3. The disabled vbmeta

The installer writes an empty `vbmeta` (AVB verification disabled). Make
it and record its hash:

```sh
mkdir -p ../flash && cd ../flash
avbtool make_vbmeta_image --flags 2 --padding_size 4096 --output vbmeta.img
sha256sum vbmeta.img > SHA256SUMS
cd -
```

It should be `159989814a741ee2906c7c2bcd50fa3702a6b4d21e1fdafc5a7f4cbea8e8d5c8`
([flashing.md](flashing.md)).

## 4. The Ultra release

A few shared SM8550 files that step 2 doesn't read (the DSP libraries, the
audio topology) are taken from the Galaxy Tab S9 Ultra port's 2.0.0
image. Download and extract it:

```sh
cd ..
curl -LO https://github.com/agcarbajo/ubuntu-galaxy-tab-s9-ultra/releases/download/v2.0.0/ubuntu-26.04-sm-x910-v2.0.0.zip
mkdir -p work/ultra-release
unzip ubuntu-26.04-sm-x910-v2.0.0.zip -d work/ultra-release
cd ubuntu-galaxy-tab-s9-ultra
```

## 5. The kernel

```sh
export UBUNTU_WORKDIR=$(cd .. && pwd)/work/build
bash scripts/fetch-mainline.sh                 # Linux v7.2.9 into work/build/linux-mainline
KERNEL_SRC=$UBUNTU_WORKDIR/linux-mainline BUILD_WIFI_MODULES=1 \
	bash scripts/build-mainline-kernel.sh      # -> work/build/out/kernel-gts9uwifi
```

The build applies this repository's patches and device tree to a pinned
upstream checkout. Add `KERNEL_CLEAN=1` to build from nothing again.

## 6. The firmware tree

```sh
python3 scripts/gts9p/make-firmware-tree.py \
	../device-info/info/firmware ../work/ultra-release/rootfs.img \
	../work/build/fedora/firmware-tree
```

This puts together what the image copies into `/usr/lib/firmware` and
`/usr/share/qcom`:

- **from your tablet** (step 2): the DSP, GPU, Bluetooth, speaker, keyboard
  cover and Wi-Fi calibration files, and One UI's own sensor registry and
  config files with your tablet's factory calibration;
- **from the Ultra release** (step 4): the compute DSP and sensor DSP
  libraries (the same files as on the S9+'s `dsp` partition), the `socinfo`
  values and the audio topology;
- **from linux-firmware**, downloaded at a pinned version and checked: the
  Wi-Fi target firmware.

The target folder must not exist yet; remove it to build it again.

## 7. adbd

`gts9p-adbd` repackages an adbd built from Ubuntu's sources in an arm64
Ubuntu chroot (the one step that still uses Ubuntu), so it runs as root:

```sh
sudo UBUNTU_WORKDIR=$UBUNTU_WORKDIR bash scripts/build-gts9u-adbd.sh   # -> work/build/out/packages/
```

## 8. The RPMs

The port's own packages build in a rootless Fedora 45 aarch64 container
into a local repository, `work/build/out/gts9p-rpms`. Some build on
others, so build them in this order:

```sh
export KERNEL_OUT_DIR=$UBUNTU_WORKDIR/out/kernel-gts9uwifi
scripts/build-rpms.sh gts9p-qtee-static libssc libcamera
scripts/build-rpms.sh libfprint
scripts/build-rpms.sh fprintd gts9p-fingerprint iio-sensor-proxy hexagonrpc \
	pipewire-plugin-libcamera v4l2-relayd pd-mapper
scripts/build-rpms.sh gts9p-kernel gts9p-selinux gts9p-device gts9p-charger \
	gts9p-presented-bridge gts9p-adbd galaxy-companion
```

Several packages refuse to build from uncommitted changes, and their
release numbers come from the commit, so commit before building.

## 9. The image

```sh
bash scripts/build-fedora.sh
```

mkosi installs Fedora Workstation and the port's RPMs, your firmware tree
is copied in, and the result becomes `rootfs.img` and the TWRP ZIP:

```
work/build/out/gts9p-fedora/fedora-45-sm-x810-<commit>.zip
```

Install it as the [README](../README.md#installation) describes for a
release ZIP. The first boot relabels the files for SELinux, reboots once
and then switches SELinux to enforcing.

## A public release

A release image must not carry your tablet's sensor calibration (the
registry from `persist`): every tablet that installs it reads its own at
first boot (`gts9p-sensor-registry-provision.service`). The rest of the
firmware is the same on every SM-X810 and may ship
([public-build-notes.md](public-build-notes.md)). The packages are the
signed ones in the dnf repository, so publish them first
([publishing.md](publishing.md)).

```sh
python3 scripts/gts9p/make-firmware-tree.py --public \
	../device-info/info/firmware ../work/ultra-release/rootfs.img \
	../work/build/fedora/firmware-tree-public
scripts/publish-packages.py --tablet <your tablet> --push
PUBLIC=1 RELEASE_VERSION=1.0.0 bash scripts/build-fedora.sh
scripts/make-release.sh 1.0.0      # -> work/release/v1.0.0/
```

`build-fedora.sh` refuses a firmware tree or an image that holds a sensor
registry, and any package without the repository's signature.
`make-release.sh` gathers the installation ZIP, the vbmeta tar, the split
ZIP, the Magisk module, their checksums and draft release notes into one
folder; it uploads nothing.

## Updating an installed tablet

You don't need to rebuild the image for changes: build the changed
packages (step 8), copy the RPMs to the tablet and install them with
`sudo dnf install ./<package>.rpm`, then publish them so every tablet gets
them with `dnf upgrade`. Only a new partition layout or a new
base needs the ZIP again, and flashing it erases Fedora.

## When something fails

| Message | Cause |
|---|---|
| `no usr/lib/firmware in …/firmware-tree` | Step 6 has not run |
| `make-firmware-tree: no persist-sensors.tar …` | Step 2 is incomplete: Magisk didn't grant root, or the tablet isn't on One UI |
| `no local RPM repository` / `no gts9p-kernel or gts9p-device` | Step 8 has not run or failed |
| `flash/vbmeta.img hash` | `flash/SHA256SUMS` doesn't match `vbmeta.img`: redo step 3 |
| `missing tablet firmware …/vendor-firmware.tar` | Step 2 has not run, or Magisk didn't grant root to Shell |
| `uncommitted changes …` | A package builds only from committed files: commit first |
| `nothing provides libssc` / `libfprint-devel` | Build order: run the earlier line of step 8 first |
