# Installing the S9+ development build (M3, dual boot)

Built by `scripts/gts9p/build-ubuntu-bundle.sh` into
`work/build/out/gts9p-ubuntu/`:

| File | What it does |
|---|---|
| `split-ufs-sm-x810-android50.zip` | Shortens `userdata` (GPT 34) and creates `linuxroot` (GPT 35) after it, then recreates Android's data as empty f2fs. `ANDROID_PERCENT` picks the split at build time |
| `ubuntu-26.04-sm-x810-dev.zip` | Writes `rootfs.img` into `linuxroot`, saves the Android and Ubuntu boot sets inside it, and writes boot, init_boot, vendor_boot and dtbo. It keeps the existing vbmeta (AVB flags 2) |

The rootfs carries the owner's tablet firmware. It is for that tablet only;
do not publish it.

## What this build is

The X910 v2.0.0 Ubuntu 26.04 image with S9+ changes (see
`patch-release-rootfs.py`): this tree's kernel, signed modules and gts9pwifi
DTB, the tablet's own ADSP/CDSP/GPU firmware, S9+ speaker-protection tuning,
and panel cold-boot recovery that accepts id `80 00 05`.

Since this page was first written, the S9+ build has gained touch, Wi-Fi,
Bluetooth, sound, cameras, fingerprint and a Galaxy Companion profile; see
hardware-status.md. Still expected on the first boot, and **not** bugs:

- **A black screen for a few seconds after the Samsung logo**, until the
  panel recovery cycle has run. On the X910 this interval is expected too.
- The filesystem is grown to fill `linuxroot`.

## Updates

Once installed, every change arrives as
`ubuntu-26.04-sm-x810-dev-update-<commit>.zip`: the boot set plus the
changed rootfs files. It keeps the account and data. Sideload it from TWRP
(Advanced → ADB Sideload). `/usr/lib/gts9p-port.json` on the tablet names
the commit that is installed.

## Procedure

Prerequisites: TWRP and the disabled vbmeta are flashed (M1).

1. **Restore Android's own boot set first.** The installer saves whatever is
   in the boot partitions as the Android boot set, and after the diagnostic
   they hold the diagnostic. From TWRP:

   ```sh
   cd ~/Code/port/ubuntu-galaxy-tab-s9-ultra
   ANDROID_BACKUP_DIR=~/Code/port/android-boot-set \
     scripts/gts9p/twrp-boot-set.sh flash ~/Code/port/android-boot-set
   ```

2. **Split the UFS.** On TWRP: Advanced → ADB Sideload, then on the PC:
   `adb sideload work/build/out/gts9p-ubuntu/split-ufs-sm-x810-android50.zip`.
   This erases Android's user data.
3. Reboot to TWRP (Reboot → Recovery), then **Wipe → Format Data**.
4. **Install Ubuntu.** Advanced → ADB Sideload again, then
   `adb sideload work/build/out/gts9p-ubuntu/ubuntu-26.04-sm-x810-dev.zip`.
   Writing and verifying 5.3 GiB takes several minutes. A microSD or USB
   drive (exFAT) works too. Never use internal storage.
5. Reboot to system. The first boot expands the filesystem to fill
   `linuxroot`.

## Switching back to Android

With the Galaxy Companion S9+ profile (update `eb38935` or later), use its
Dualboot page or Quick Settings button on Ubuntu, and the Dualboot app on
Android (galaxy-companion.md). Until the owner confirms that route, and
whenever a switch leaves the tablet unbootable, use TWRP:

```sh
ANDROID_BACKUP_DIR=~/Code/port/android-boot-set \
  scripts/gts9p/twrp-boot-set.sh flash ~/Code/port/android-boot-set
```

Ubuntu stays in `linuxroot`. To return, flash
`work/build/out/gts9p-ubuntu/bundle` the same way. Ubuntu also keeps both
sets in `/var/lib/gts9u-boot-sets/`.
