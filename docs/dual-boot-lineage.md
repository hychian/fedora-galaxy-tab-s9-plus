# Dual boot with LineageOS

Fedora beside LineageOS 23.2 (the unofficial `gts9pwifi` build) instead of
One UI. The mechanism is the same as with One UI (Galaxy Companion's
[dual boot](../external/galaxy-companion/docs/dual-boot.md)): each system has
its own copy of `boot`, `init_boot`, `vendor_boot` and `dtbo`, a switch
writes the other copy and restarts, and nothing else is shared.

Status: **designed and checked off-device, not yet tried on the tablet.**

## What each side writes

| Partition | Fedora (install ZIP, dnf kernel updates, switch) | LineageOS (ROM ZIP from recovery) | LineageOS kernel ZIP (Aegis) |
|---|---|---|---|
| `boot`, `vendor_boot`, `dtbo` | yes | yes | yes |
| `init_boot` | yes | yes | **no** |
| `vbmeta` | only when verification is on (flags 0/1) | always, its own signed image, flags 3 | no |
| `vbmeta_system` | never | yes | no |
| `super` (system, vendor, `vendor_dlkm`…) | never | yes | `vendor_dlkm`, `system_dlkm` |
| `userdata`, `metadata` | never (only the split ZIP, once) | never (Format Data, once) | no |
| `linuxroot` | yes (install ZIP) | never | no |
| `recovery` | never | never (the ZIP carries `recovery.img` but its updater-script does not write it) | no |

Checked on the 2026-12-07 build: its `updater-script` writes `boot`,
`dtbo`, `init_boot`, `vbmeta`, `vbmeta_system`, `vendor_boot` and the
dynamic partitions, and its `vbmeta.img` has AVB flags 3.

## The one shared partition: vbmeta

LineageOS's `/data` uses metadata encryption with hardware-wrapped keys
(`metadata_encryption=aes-256-xts:wrappedkey_v0` in its fstab). The keys
depend on the verified-boot state, which includes the key that signed
`vbmeta`. LineageOS's `vbmeta` is signed with its own key and has flags 3
(verification and hashtree off); the port's `vbmeta` is unsigned with
flags 2. Replacing one with the other changes the verified-boot key, and
LineageOS can no longer unwrap its data keys: it would need Format Data.

Linux only needs verification off, which flags 3 already gives. So:

- The install ZIP keeps any `vbmeta` with flags 2 **or 3** byte for byte
  (`scripts/gts9p/make-installers.py`, regression test
  `scripts/test-installer-vbmeta.sh`). The 1.0.0 release ZIP kept only
  flags 2 and would have replaced LineageOS's `vbmeta`.
- Do **not** flash `vbmeta-disabled-gts9p.tar` on a tablet running
  LineageOS: its `vbmeta` is already disabled.
- LineageOS updates rewrite `vbmeta` with the same key and flags each time,
  so its data survives its own updates as usual.

Hypothesis still to confirm on the tablet: that ABL starts Fedora with
LineageOS's flags-3 `vbmeta`. Verification-disabled is the only flag the
port depends on, so it is expected to.

Seen on the tablet (2026-12-08): with the port's flags-2 `vbmeta` in place,
LineageOS 23.2 (20261207) booted from its saved boot set and unlocked its
`/data` (metadata encryption, user 0 `RUNNING_UNLOCKED`, apps intact). The
order in which `/data` and that `vbmeta` were written is unknown (no root,
the tablet clock was wrong), so this does not show that swapping `vbmeta`
under existing data is harmless; the installer keeps flags 3 regardless.

## Setting it up

From a tablet with LineageOS (or nothing) and OrangeFox or TWRP. Fedora's
ZIP goes on the microSD card or through ADB sideload, never on internal
storage.

1. **Split the storage** (only if `linuxroot` does not exist yet): flash
   `split-ufs-sm-x810-android50.zip`, reboot to recovery, Format Data.
   This erases LineageOS's data, once.
2. **Install LineageOS** (its ZIP), boot it once and set it up. Install
   Magisk (or another root) so the Dualboot app can work.
3. **Install Fedora**: back in recovery, flash the install ZIP with the
   vbmeta fix. While the partitions still hold LineageOS's images it saves
   them as the Android set inside the new Fedora root, keeps `vbmeta`, then
   writes Fedora's boot images. Reboot: Fedora starts.
4. **On LineageOS**: install the Galaxy Companion Dualboot APK and open it
   with root. It checks that the kernel on `boot` is the running LineageOS
   kernel and saves its set; then *Restart* switches to Fedora.

The LineageOS kernel is uncompressed with its `Linux version` banner in the
image (checked on the 2026-12-07 ROM and Aegis kernels), so the app can
verify it even without `magiskboot`.

## Updating either system safely

| Update | Safe? | Why |
|---|---|---|
| `dnf upgrade` on Fedora (kernel included) | yes | Writes the boot partitions and Fedora's saved set; LineageOS's set is untouched |
| LineageOS ROM ZIP from recovery | yes | Writes its full boot set and `super`; boot LineageOS once afterwards so the Dualboot app saves the new set |
| LineageOS kernel ZIP (Aegis) | **only after booting LineageOS** | It does not write `init_boot`. Flashed while Fedora's images are in the partitions it leaves a mixed set that starts neither system; reflash the ROM ZIP to recover |
| Kernel update on Fedora after *Switch on next restart* to LineageOS | harmless | The kernel install writes Fedora's images back, so the next restart is Fedora again; LineageOS's set stays saved. Switch again |
| Stock firmware with Odin | **no** | A full firmware with PIT re-partitions the UFS and removes `linuxroot` |
| LineageOS developer option *Update recovery* | keep off | It would replace OrangeFox/TWRP, the way back if a boot set is broken |

## Recovery from a bad boot set

The recovery partition is never written by either system. From it, the
saved sets are plain files on `linuxroot` (`/var/lib/gts9u-boot-sets/`),
and either system can be restored by writing its four images back
(`scripts/gts9p/twrp-boot-set.sh flash DIR` from a PC), or by reflashing the
LineageOS ROM ZIP.
