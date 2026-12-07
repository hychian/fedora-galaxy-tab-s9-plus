# Agent instructions

## Project scope

This repository builds Fedora 45 arm64 with GNOME 51 on Wayland for the
Samsung Galaxy Tab S9+ Wi-Fi (`SM-X810`, `gts9pwifi`), with a mainline Linux
kernel booted through Android boot images. It started as a port of the Tab
S9 Ultra (`SM-X910`) Ubuntu port, so many file and unit names still carry
the old prefixes (`gts9u`, `ubuntu-gts9u-*`, the `gts9uwifi` sensor tree, the
`UBTS9U_UFS` root label); they are names, not a statement about the
distribution. Hyprland support is a later goal. It is not Ubuntu Touch
despite any parent-directory name.

Keep changes within the existing architecture:

- `kernel/`: kernel configuration, DTS, drivers and patches.
- `packages/`: RPM specs (one directory per package, with an optional
  `prepare` script that makes its sources).
- `packaging/`: the files those packages install. `packaging/gts9p/` is the
  S9+ tree; `packaging/ubuntu-gts9u-device/` holds files shared with the
  original port, and `gts9p-device` installs both (S9+ files win).
  `packaging/libcamera/` holds the libcamera patches and tuning files;
  `packaging/publish/` the package browser of the dnf repository.
- `rootfs/`: the mkosi definition of the image.
- `scripts/`: build, publishing and test tooling (`scripts/gts9p/` for this
  board).
- `docs/`: current status, engineering conclusions and validation evidence.
- `work/` and `artifacts/`: generated or temporary data, never the definitive
  source of a fix.

Do not modify the postmarketOS reference port. Do not update the base kernel,
distribution or another foundational component incidentally while fixing an
unrelated issue.

## Required reading

Before changing code, read:

1. `README.md`
2. `docs/development-notes.md` and `docs/README.md`
3. `docs/hardware-status.md`
4. the documentation for the affected component
5. relevant recent entries in `docs/porting-log.md`

`docs/reference/` holds the original port's documents. They still describe
the shared SoC, userspace and boot chain, but the S9+ documents win where
they disagree. Newer evidence supersedes older hypotheses. Check the current
code before reusing a historical conclusion or diagnostic image.

Run `git status` before editing. Preserve all existing tracked and untracked
work, including the owner's uncommitted edits: stage only your own changes
(never `git commit -a`). Do not clean, reset, switch over changes, commit or
push unless explicitly requested.

## Engineering method

For each issue:

1. Record the baseline.
2. Reproduce one concrete failure.
3. Capture only the logs and measurements needed to follow the complete path.
4. Identify the cause before modifying code.
5. Add a regression test when possible.
6. Apply the smallest generic fix at the responsible layer.
7. Repeat the original reproduction exactly.
8. Check related regressions and persistence.

Always distinguish measured facts, hypotheses, simulated results,
owner-confirmed physical behaviour and tests still pending. Compilation,
enumeration, driver binding and package installation are not physical
validation.

## Build environment

The build host is an ordinary Linux PC (the owner's runs CachyOS); see
`docs/building.md` for the tools.

- **RPMs:** `scripts/build-rpms.sh PKG...` builds in a rootless podman
  Fedora 45 aarch64 container into `work/build/out/gts9p-rpms`. Several
  packages take their release number from the commit and refuse to build
  from uncommitted files: commit first. Builds under qemu are slow (libcamera
  about 45 minutes).
- **Kernel:** `scripts/build-mainline-kernel.sh` (clang, `LLVM=1`), packaged
  as `gts9p-kernel` with its boot set.
- **Image:** `scripts/build-fedora.sh` (mkosi in a user namespace, then
  ext4 and the TWRP ZIP). `PUBLIC=1` builds a release image (below).

Do not edit a script while a build that runs it is in progress. Never assume
a library or build dependency is available; inspect a build script's inputs
before reusing it.

The settings application is Galaxy Companion, a separate repository pinned
here as the `external/galaxy-companion` submodule: run
`git submodule update --init` after cloning, change Galaxy Companion only in
its own repository and then move the pin, and build its RPM with
`scripts/build-rpms.sh galaxy-companion`.

## Kernel and boot invariants

The device uses Android boot header v4, with no bootloader to configure:

- `boot`: kernel;
- `init_boot`: initramfs (busybox, hands over to systemd);
- `vendor_boot`: DTB, cmdline and vendor ramdisk (with the Bluetooth
  firmware, because `hci_qca` probes before the root filesystem);
- `dtbo`: deliberately not a DT table, so ABL uses the appended DTB.

Preserve: `APPEND_DTB_TO_KERNEL=1`; `DISABLE_RUNTIME_DTBO=1`; the legacy-LZ4
initramfs within the `init_boot` size budget; DTS changes update
`vendor_boot`, not only the appended DTB; kernel and modules come from the
same build. Equal `uname -r` or vermagic does not prove two builds have
compatible modules.

`gts9p-kernel` writes the boot partitions from its `%post`
(`gts9p-kernel-install`): it checks every image, saves the current content to
`/var/lib/gts9p-kernel/previous`, writes synchronously, reads back and
restores on a mismatch, then updates Linux's saved dual-boot set. New kernel
behaviour ships default-off and is tested live before it becomes default.

Never modify `vbmeta`, `super`, recovery, PIT, EFS, persist, modem or
calibration partitions. Reading them read-only is fine.

## Packaging and updates

A live-tablet change is diagnostic only until represented in this
repository. Every fix must reach both clean installations (the image) and
installed systems (an RPM update):

- Package services, helpers, patches and configuration explicitly; a
  rootfs-only customisation is not an update path.
- Bump the release when package contents change; packages that replace
  Fedora's (libcamera, fprintd, libfprint, iio-sensor-proxy,
  pipewire-plugin-libcamera) carry an Epoch so Fedora's never replace them.
- Units are enabled through `packaging/gts9p/usr/lib/systemd/system-preset/80-gts9p.preset`.

Updates reach tablets through the signed dnf repository
([docs/publishing.md](docs/publishing.md)): build, install on the tablet and
test, then `scripts/publish-packages.py --tablet HOST --push` publishes what
is installed there. Publishing uploads to a public GitHub repository and
signs with the owner's key: only the owner runs it, or an agent with the
owner's explicit go-ahead for that publish. The private signing key never
goes into any repository.

## Public builds

A public image or package must never contain one unit's data: the sensor
registry from `persist`, EFS, MAC addresses, fingerprint calibration, keys or
anything personal. Shared model firmware is allowed
([docs/public-build-notes.md](docs/public-build-notes.md)). The public image
(`PUBLIC=1 scripts/build-fedora.sh`) is built from
`make-firmware-tree.py --public` and the published RPMs; each tablet reads
its own sensor calibration at first boot
(`gts9p-sensor-registry-provision.service`).

Do not hardcode account names, UIDs, IP addresses, home directories or local
build paths in shipped code.

## Tablet access

Use the SSH details supplied for the session. Identify the tablet by host
key, hostname and hardware model, not IP alone; DHCP can change. Do not store
passwords, private keys, biometric data or personal information in code,
documentation, test output or shared logs. Camera images of the owner stay
private.

A temporary suspend inhibitor is acceptable for a bounded long test. Remove
it when finished, and before any sleep test. Do not disable suspend
permanently to hide a failure.

## Safe deployment

Obtain the owner's explicit authorisation before any operation that writes a
partition (a kernel install included) or closes the graphical session, unless
the owner has given a standing permission for that kind of operation in the
current session. Before writing a partition:

1. Verify device model, running OS and SSH identity.
2. Verify battery, free space, writable root and no pending update.
3. Resolve partitions through `/dev/disk/by-partlabel/`; never hardcode `sdX`.
4. Check source hash, destination size, boot header and AVB footer.
5. Save a root-only, hash-verified backup.
6. Write only the required partition with synchronous completion.
7. Read the destination back and compare its complete hash.
8. Update Linux's saved dual-boot set when the boot set changes.
9. Leave Android's saved boot set untouched.

If any step fails, do not reboot. Preserve logs and backups, restore when
safe, and report the failure.

## Test and verification policy

Read every test before running it. Hardware diagnostics may change power,
display or peripheral state. Do not run all `test-*` scripts indiscriminately.

- **Static:** `git diff --check`, `bash -n` on changed shell scripts,
  `python3 -m py_compile` on changed Python.
- **Focused regressions:** the tests documented for the affected component;
  Galaxy Companion's are in its `scripts/test-*.py`.
- **Packages:** build the real changed package, inspect its name, version,
  architecture and dependencies, install it on the tablet with dnf and check
  `rpm -V`. Verify the build actually consumes every modified patch or file.
- **Physical:** after deployment, check the services, the package versions,
  the original reproduction, behaviour after a reboot, and what the owner
  sees, not only logs.

## Documentation and completion

Update current status (`docs/hardware-status.md`) and durable conclusions,
and append chronological evidence to `docs/porting-log.md`: root cause,
source and package changes, versions, tests and results, physical
observations, skipped or blocked checks, and backup locations.

Do not mark a component working while physical validation or required
hardware is still missing.
