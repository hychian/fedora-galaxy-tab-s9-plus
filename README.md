# Ubuntu 26.04 LTS for Samsung Galaxy Tab S9 Plus Wi-Fi
> Image pending

Ubuntu 26.04 LTS arm64 for the Samsung Galaxy Tab S9 Plus Wi-Fi
(`SM-X810`, `gts9pwifi`), with GNOME 50 on Wayland and Linux 7.2.9.

> [!warning]
> As you can see, this project is mostly AI generated, I do test stuff myself though and I use this as a daily driver so I try to ensure stuff works. I do read most of the code. Dont trust this if you really need your tablet to work perfectly, there will be plenty of bugs.

## Hardware compatibility

| Component | Status | Summary |
|---|---:|---|
| Display | ✅ | 120 Hz at native resolution |
| Desktop | ✅ | GNOME 50, Wayland and GDM |
| GPU | ✅ | Adreno 740 hardware acceleration, up to 719 MHz |
| Touchscreen | ✅ | Works with multitouch |
| S Pen writing | ✅ | Hover, pressure, tilt, side button and palm rejection |
| S Pen dock | ✅ | Insertion, orientation and charging |
| S Pen BLE | ✅ | Pairing, battery, air gestures and pointer mode |
| [Galaxy Companion](https://github.com/kat1ewolf/galaxy-companion) | ✅ | Device settings, dual boot |
| Keyboard cover | ❓ | No keyboard to test |
| Cover switch | ❓ | No keyboard to test |
| Power and volume buttons | ✅ | Power, wake and volume controls |
| Wi-Fi | ✅ | Works perfectly,ath11k |
| Bluetooth | ✅ | Controller, audio and S Pen BLE |
| Speakers and microphones | 🟡 | microphone works fine, speaker works but sounds off |
| Vibration / haptics | ✅ | On-screen keyboard, including login and lock screen |
| Motion sensors | 🟡 | Rotation, accelerometer, and compass work, gyroscope doesnt |
| Battery telemetry | 🟡 | Not all telemetry has been tested |
| USB-PD/PPS charging | 🟡 | Works but not fully tested |
| Suspend / resume | 🟡 | Intermittent storage failure after deep sleep |
| microSD | ❓ | Works on upstream but untested |
| USB host | ✅ | HID and storage, powered or unpowered |
| USB-C DisplayPort | 🟡 | External video works, audio untested |
| Cameras and flash | 🟡 | All 3 cameras work, but quality is bad |
| Fingerprint reader | ✅ | Login, enrolment and recognition |
| Ambient light sensor | ❌ | Not added yet |
| NPU | ❓ | Works on upstream but untested |
| Virtual machines | ❓ | In development on upstream but untested |
| Waydroid | ❓ | Works on upstream but untested |
| ADB debugging | ✅ | able to use adb to control tablet |

✅ working on the physical tablet · 🟡 experimental or partially validated ·
❌ unavailable · ❓ not tested 

A more detailed view of all the progress is available at:  [hardware-status.md](docs/hardware-status.md).

## Galaxy Companion
> Image pending

[Galaxy Companion](https://github.com/kat1ewolf/galaxy-companion)
Features:

- full S Pen settings (pairing, gestures and air-pointer mouse mode);
- adjustable vibration feedback for GNOME's on-screen keyboard and optional notification vibration;
- fingerprint enrolment with progress, deletion and recognition tests, using the same fingerprints as Ubuntu Settings and login;
- dual boot to Android, with an optional toggle in quick settings;
- Control the battery by changing the charge limit
- Turn on ADB debugging

## Installation

> [!WARNING]
> This installation guide is work in progress, dont use it until I finish it. Most of it applies to both tablets but I havent published a build yet. You really shouldn't install this yet, I still have a bit to go before I think its ready for anyone to use.

Both ways use the same installation ZIP. The only difference is whether you
split the UFS first.

> [!WARNING]
> Either way, **everything Android keeps in `userdata` is erased**: its apps,
> its settings and its files. Android's system itself is not touched. Back up
> anything you want to keep first. On another note, the project seems really stable so far, but as always: I'm not responsible for bricked devices, missing recovery partitions, nuclear wars or you getting fired because you forgot to boot back into android for the alarm.

### Before you start

1. **An unlocked bootloader.** One UI 8 and later remove the *OEM unlocking*
   switch, so unlock while still on One UI 7 or earlier and only then update
   ([details and the One UI 7 → 8 route](https://github.com/agcarbajo/ubuntu-galaxy-tab-s9-ultra/issues/3)). With a screen lock set, the
   Download Mode key combination stops at a teal *Reboot Device - D2* screen
   that never enumerates over USB: remove the screen lock first.
2. **Root with Magisk** (only if you want dual boot).
3. Get the installation ZIP (`ubuntu-26.04-sm-x910-v<version>.zip`) from the [latest release](https://github.com/agcarbajo/ubuntu-galaxy-tab-s9-ultra/releases/latest). `gts9u-split.zip` and the [new Android Dualboot APK](https://github.com/agcarbajo/galaxy-companion/releases/download/v1.0.0/galaxy-companion-dualboot_1.0.0.apk) are only needed for dual boot.
4. **[TWRP](https://github.com/rainbowdashh/android_device_samsung_gts9u/releases/tag/V2)** and **a `vbmeta` with AVB verification disabled** ([the one published alongside TWRP](https://xdaforums.com/attachments/vbmeta-1-tar.6077784/)). Flash both files in the AP slot using Odin or Heimdall (you will need to reboot again to download mode between flashes).
5. After flashing both files from step 4 reboot to TWRP. **Don't let One UI boot** or TWRP will be overwritten with the stock recovery and you will need to flash the files again.

### Ubuntu on the whole tablet

1. From TWRP just flash the installation ZIP using a microSD, external USB storage or sideload. **Don't flash it from internal storage** as it will get wiped.
2. Reboot and enjoy!

### Ubuntu beside Android

> [!IMPORTANT]
> The default split is 50% of the storage for Android and 50% for Linux. If you want to modify it just change the value of `ANDROID-PERCENT` inside `gts9u-split.zip` to the percentage you want Android to keep (between 5% and 95%).

1. Flash `gts9u-split.zip`. It shortens `userdata`, creates `linuxroot`
   beside it, and recreates Android's data so Android can make fresh encryption
   keys on its next boot.
2. Reboot to TWRP (Reboot > Recovery).
3. Wipe > Format Data.
4. Flash the installation ZIP.
5. Reboot and enjoy! (see below for how to reboot to Android).

### Switching systems

From **Ubuntu**, just use the toggle that you should see on quick settings or from the Galaxy Companion app under the Dualboot tab.

From **Android**, **uninstall the old Dualboot app first**, then install the
[new Galaxy Companion Dualboot APK](https://github.com/agcarbajo/galaxy-companion/releases/download/v1.0.0/galaxy-companion-dualboot_1.0.0.apk)
and grant it root access. Open it and choose **Restart** for Ubuntu 26.04.
The quick-settings tile is also available. Uninstalling the old app does not
remove Ubuntu or its files.

One UI 7 has been tested in dual boot with Ubuntu and it works fine.

## Updating an existing installation

### From 2.0.0 or later (Ubuntu 26.04)

Open **Galaxy Companion → Updates**. It checks for a newer build, downloads it
and installs it after a restart, keeping your files and settings.

### From 1.3.0 (Ubuntu 24.04)

The move to Ubuntu 26.04 is done by the 2.0.0 ZIP. Later versions then arrive
through Galaxy Companion as above.

1. Download the [2.0.0 ZIP](https://github.com/agcarbajo/ubuntu-galaxy-tab-s9-ultra/releases/download/v2.0.0/ubuntu-26.04-sm-x910-v2.0.0.zip).
   In its download folder, extract and install only the two prerequisite packages:

   ```sh
   d=$(mktemp -d)
   unzip -j ubuntu-26.04-sm-x910-v2.0.0.zip 'UPDATE/debs/galaxy-companion_1.0.0_all.deb' 'UPDATE/debs/ubuntu-gts9u-companion_1.0.0_all.deb' -d "$d"
   sudo apt-get install "$d/galaxy-companion_1.0.0_all.deb" "$d/ubuntu-gts9u-companion_1.0.0_all.deb"
   ```

2. Close Tab Companion and open **Galaxy Companion → Updates → Install from a ZIP**.
   Select the same **2.0.0 ZIP**, prepare the update and authenticate. Save your
   work, then select **Restart and install**.
3. Keep the charger connected and allow the migration to finish. It preserves
   your files, settings and shared home, and retains the previous system for
   recovery. The copy needs free space for the existing system plus **24 GiB**.
4. For dual boot, **uninstall the old Android Dualboot app**, install the
   [new APK](https://github.com/agcarbajo/galaxy-companion/releases/download/v1.0.0/galaxy-companion-dualboot_1.0.0.apk)
   and grant root. It returns to the selected Ubuntu 26 installation.

The 1.3.0 updater included the format-2 bridge, but still used Tab Companion's
state and handoff conventions. Install the two packages first to use the
current migration entry point and status handling. This step updates the app,
not Ubuntu or the boot images. The empty transition package is only needed for
this older installation's package-name compatibility; it is already included
inside the ZIP and is not a separate Galaxy Companion release download.

### From 1.2.0 or earlier

The 2.0.0 ZIP only accepts an installation that is already on 1.3.0, so the
steps above do not work directly. First install the published **1.3.0
bridge** with this command, then follow them. It also works on installations
without the Updates page, and asks for confirmation before preparing the
bridge and restarting:

```sh
d=$(mktemp -d) && curl -fL https://raw.githubusercontent.com/agcarbajo/ubuntu-galaxy-tab-s9-ultra/main/scripts/update-to-latest.py -o "$d/update.py" && sudo python3 "$d/update.py" --bridge
```

**Do not flash the TWRP installer to upgrade while preserving data.** It is for
clean installations and replaces Ubuntu's filesystem. See
[system updates](docs/reference/system-updates.md) for details and troubleshooting.

### If Ubuntu no longer boots after an update

Start TWRP and connect ADB. Mount the Ubuntu partition **read-only** to inspect
it (`linuxroot` for a split installation, `userdata` otherwise):

```sh
mkdir -p /u
mount -o ro,noload /dev/block/by-name/linuxroot /u
```

- After migration, `/u/.gts9u-root/selected` identifies the active slot. Its root
  is `/u/.gts9u-root/slots/<id>/root`; inspect its
  `var/lib/galaxy-companion-update/status.json`. The previous system remains
  at `/u`, and its matching boot backup is in
  `/u/.gts9u-root/slots/<id>/backup/`.
- Without a migrated slot, inspect
  `/u/var/lib/galaxy-companion-update/status.json` (or `tab-companion-update`
  on older installations) and the transaction's `backup/` directory.
- Restore **matching root, boot images and modules** together. Check backup
  hashes, partition sizes and complete write readback before restarting.
  Restoring only an old kernel while leaving a new slot selected is not a
  recovery. Never restore the old system's boot set if
  `.gts9u-root/previous-system-removed` exists.

Keep the original installation, slot directory and backups intact while
recovering. See [migration recovery](docs/reference/recovery-26.04-bootloop-20261018.md)
for the boot layout and diagnosis. Do not use the clean installer unless you
intend to erase Ubuntu. If packages need repair, run `sudo dpkg --configure -a`
and `sudo apt-get check` only after booting the correct Ubuntu installation.

## Known issues

- **Fingerprint on other units** is unconfirmed 
  run this and paste its whole output into the issue:
- **Deep suspend** can occasionally leave the internal storage read-only until a restart.
  After the first time, the tablet switches to light sleep by itself.
- **Fast charging** stays at about 15 W with chargers or cables limited to 3 A
- **Speakers** play at a conservative volume: the amplifiers' protection DSP is not enabled yet.
- There are a lot of other issues as this is heavily WIP so ill list them here when im not sleep deprived
## Documentation

| Document                                                  | Contents                                                                                                         |
| --------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| [Boot strategy](docs/reference/boot-strategy.md)                    | Requirements, partitions, the boot chain and recovery                                                            |
| [Dual boot](docs/reference/dual-boot.md)                            | How switching systems works, and what it never touches                                                           |
| [Hardware status](docs/hardware-status.md)          | Evidence, limitations and pending hardware tests                                                                 |
| [Galaxy Companion](docs/galaxy-companion.md)        | The settings application, now in its own repository and pinned here as the `external/galaxy-companion` submodule |
| [System updates](docs/reference/system-updates.md)                  | GitHub and local ZIP updates, current-build repair and the updater for older installations                       |
| [Ubuntu userspace](docs/reference/ubuntu-userspace.md)              | Root filesystem and desktop integration                                                                          |
| [Boot and runtime performance](docs/reference/performance-2.1.0.md) | What the boot spends its time on, measured, and what is being done about it                                      |
| [Fingerprint reader](docs/reference/fingerprint-reader.md)          | Working EL721/UDFPS integration, validation evidence and maintenance constraints                                 |
| [Development notes](docs/development-notes.md)      | Durable technical conclusions and rejected approaches                                                            |
| [Porting log](docs/porting-log.md)                  | Chronological engineering history                                                                                |

## Repository layout

```text
kernel/       Device tree, drivers, patches and kernel configuration
packaging/    Debian packages installed in the Ubuntu image
external/     Galaxy Companion submodule, including the Android Dualboot app
configs/      System configuration, service overlays and the TWRP installers
scripts/      Reproducible build and validation tools
docs/         Detailed documentation and engineering history
artifacts/    Generated release files; not versioned
work/         Scratch space for builds; not versioned
```

## Firmware and licensing
Proprietary Samsung and Qualcomm firmware is not stored in Git. Build helpers
stage it from the owner's tablet or official Samsung firmware and verify pinned
checksums.

The project default license is MIT; per-file SPDX headers take precedence.
Kernel code and patches remain GPL-2.0-only, and the device tree remains
BSD-3-Clause. Imported sources are listed in
[kernel/PROVENANCE.md](kernel/PROVENANCE.md).

Contributions must be reproducible in the repository and validated on physical
hardware before a component is marked as working.

## Credits:
- This project wouldnt have been possible without [agcarbajo's](https://github.com/agcarbajo) port to the ultra
- The air-pointer concept is inspired by [PenMouse S](https://github.com/jojczak/PenMouseS) by [Jakub J](https://github.com/jojczak).

