# Plan: from Ubuntu to Fedora (draft)

**Status: approved by the owner on 2026-12-01; Phase 0 in progress.**

The goal is Fedora with GNOME as the default desktop, at parity with today's
Ubuntu build. Making the port work with any desktop (Hyprland, KDE) comes
after; Hyprland-specific features are not part of this plan. Encryption is
also later ([hardware-status.md](hardware-status.md)).

## What carries over, and what does not

**Unchanged:**
- the kernel, DTB, patches and boot-image chain (appended DTB, non-table
  dtbo, flags-2 vbmeta, LZ4 `init_boot`)
- the TWRP split ZIP, dual boot and the saved boot sets
- firmware handling: firmware comes from the owner's own tablet and stays out
  of git
- most helper scripts, systemd units, udev rules, UCM and WirePlumber config
- every sleep fix

**Must be rebuilt:**

| Today (Ubuntu) | On Fedora |
|---|---|
| Root filesystem: the X910 v2.0.0 release `rootfs.img`, patched by `patch-release-rootfs.py` | Built from Fedora packages for aarch64 (mkosi, see Phase 0) |
| `init_boot`: the release's initramfs-tools ramdisk, reproduced byte for byte | A dracut initramfs of our own; the 4 initramfs-tools hooks become one dracut module. Budget: under 8 MiB, LZ4 |
| `.deb` packages: `ubuntu-gts9u-device`, `ubuntu-gts9u-companion`, Galaxy Companion | RPM specs |
| Patched Ubuntu packages | Fedora SRPMs with the same patches: mutter, gnome-settings-daemon, fprintd, libfprint (EL721), libcamera, pipewire, the sensor stack, v4l2-relayd, adbd, fastfetch |
| Kernel updates through TWRP update ZIPs | A kernel RPM whose scriptlet writes and verifies the boot partitions, so `dnf upgrade` updates everything ("Updating without TWRP" ❌ → ✅) |
| apt, `gts9u-upgrade`, the 24.04 → 26.04 migration | dnf; the migration code is dropped |
| No mandatory access control | SELinux: permissive first, then a policy module for our helpers, then enforcing |

**GNOME-specific pieces stay:** the shell extensions (fingerprint overlay,
flashlight, haptics, S Pen dock), `gnome-presented-bridge`, and the mutter
and gnome-settings-daemon patches. They will need rebasing to Fedora's GNOME
version.

## Proposed repository layout

The Ubuntu build is finished (its last image is already built), so the
Ubuntu pipeline does not have to keep working: it is removed as each part is
replaced, and new code uses `gts9p` names from the start.

```
kernel/                 unchanged
boot/                   boot images: vendor_boot cmdline, mkbootimg wrappers,
                        the dracut module, the boot-partition writer
rootfs/                 mkosi configuration: package lists, repositories,
                        and only the files that belong to no package
packages/
  gts9p-device/         today's packaging/ubuntu-gts9u-device, as an RPM
  gts9p-kernel/         kernel + modules + boot-image writer
  gts9p-firmware/       a spec that packs the owner's extracted firmware
                        locally; never published
  mutter/ fprintd/ ...  one directory per patched Fedora package: spec delta + patches
installer/              TWRP ZIPs (today configs/twrp and scripts/gts9p/make-installers.py)
tools/                  diagnostics (today scripts/diagnostics and tools/gts9p)
tests/
docs/
external/galaxy-companion   gains an RPM spec in its own repository
```

## Phases

Each phase ends with something the owner checks on the tablet.

**0. Decisions and tools.** Choose the Fedora release, the test route and
where packages are built (open questions below). Set up the build host:
mkosi with a Fedora tools tree, plus mock under qemu-user for aarch64 RPMs.

**1. First Fedora boot.** *Done 2026-12-01; see the porting log.* A plain Fedora GNOME image with our kernel, modules
and firmware, the device files copied in unpackaged, and a dracut
initramfs. Done when it boots to GDM with the panel cold-boot cycle, touch,
Wi-Fi and SSH. SELinux permissive.

**2. Packaging.** *Done 2026-12-01: both installed on the tablet; the image is
built from them. Updates are copied over and installed with dnf until the
tablet can reach the local repository.* `gts9p-device` and `gts9p-kernel` RPMs. The kernel RPM
writes `boot`/`init_boot`/`vendor_boot`, reads them back and keeps the
previous set, with the same checks as today's installer. A local dnf
repository on the build host.

**3. Patched userspace,** most important first. *In progress 2026-12-02: sensors, fingerprint (reader found; enrolment untested), cameras built; extensions loading; gnome-settings-daemon, Mutter and adbd deferred (see the porting log).*
1. the sensor stack (rotation, light sensor)
2. fprintd and libfprint (fingerprint login)
3. the camera stack: libcamera, pipewire, v4l2-relayd
4. mutter, gnome-settings-daemon and the shell extensions
5. adbd and fastfetch

**4. Galaxy Companion.** *Done 2026-12-02: an RPM from the submodule; its extensions on GNOME 51. Its apt-based updater stays unused (the S9+ profile has no port updates).* An RPM spec and Fedora paths in its repository; dual
boot, the Battery, S Pen and Developer pages, and the polkit helpers.

**5. SELinux.** *Done 2026-12-03: enforcing on the tablet with the gts9p-selinux module (packaging/selinux). New images boot permissive once to relabel, then gts9p-selinux-enforce.service switches to enforcing.* Collect denials over normal use, write a policy module, then
switch to enforcing.

**6. Installer.** *Done 2026-12-02: the install ZIP also carries the saved Android set across a reinstall.* The install ZIP writes the Fedora image to `linuxroot` and
saves the Fedora and Android boot sets. The split ZIP is unchanged.

**7. Parity and cleanup.** Walk [hardware-status.md](hardware-status.md) row
by row on Fedora. When the owner has daily-driven it, delete the Ubuntu
pipeline and rename what is left from `gts9u` to `gts9p`.

**After this plan:** desktop-independent work (moving features out of GNOME
extensions into Galaxy Companion or small daemons), Hyprland, encryption.

## Risks

- **`init_boot` is 8 MiB.** dracut images are large. Build with `hostonly`
  and an explicit module list, as `zz-gts9u-prune` does today.
- **Fedora's GNOME is newer than Ubuntu's 50.** The mutter patch and the
  extensions may need real porting, not just rebasing.
- **Fedora will try to install its own kernel and GRUB.** Exclude `kernel*`
  and `grub2*` in dnf, and mask the kernel-install plugins.
- **SELinux labels.** Images built outside the tablet need a relabel at first
  boot, or must be labeled at build time.
- **Panel cold-boot cycle:** the `pm_test=platform` recovery service must run
  as early as on Ubuntu, or the panel stays dark.
- **Firmware licensing:** unchanged. Images with the owner's firmware stay
  private.

## Decisions (owner, 2026-12-01)

1. **Fedora release:** the current stable release, Fedora 45.
2. **Testing:** Ubuntu is not needed. Fedora replaces it in `linuxroot`
   directly; the tablet holds no important data.
3. **Package builds:** local only (rootless podman with a Fedora aarch64
   container, and a local dnf repository). No COPR.
4. **Ubuntu builds:** not kept. The last Ubuntu image is final.
5. **Names:** new packages and files are `gts9p-*` from the start.
