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

These steps install a prebuilt image from the
[latest release](https://github.com/kat1ewolf/ubuntu-galaxy-tab-s9-plus/releases/latest).
To build one yourself, see [Building from scratch](docs/building.md).

> [!WARNING]
> **Everything Android keeps in `userdata` is erased**: its apps, its
> settings and its files. Android's system itself is not touched. Back up
> anything you want to keep first. As always: I'm not responsible for bricked
> devices, missing recovery partitions, nuclear wars or you getting fired
> because you forgot to boot back into Android for the alarm.

You can put Fedora on the whole tablet, or beside Android (dual boot). Both
use the same installation ZIP; dual boot first splits the storage.

### Before you start

1. **An unlocked bootloader.** One UI 8 and later remove the *OEM unlocking*
   switch, so unlock while still on One UI 7 or earlier and only then update.
   With a screen lock set, the Download Mode key combination stops at a teal
   *Reboot Device - D2* screen that never shows up over USB: remove the
   screen lock first.
2. **Root with Magisk**, only for dual boot.
3. From the [latest release](https://github.com/kat1ewolf/ubuntu-galaxy-tab-s9-plus/releases/latest),
   download:
   - `fedora-45-sm-x810-<version>.zip`, the installation ZIP;
   - `vbmeta-disabled-gts9p.tar`, an empty vbmeta that turns off Android
     Verified Boot;
   - for dual boot only: `split-ufs-sm-x810-android50.zip`,
     `gts9p-keep-twrp.zip` (a Magisk module) and the
     [Galaxy Companion Dualboot APK](https://github.com/kat1ewolf/galaxy-companion/releases/latest).
4. **TWRP for the S9+** (`gts9p`): the `TWRP-gts9p-V2` release of
   [rainbowdashh's device tree](https://github.com/rainbowdashh/android_device_samsung_gts9p/releases),
   as an Odin tar for the AP slot.

### Flash TWRP and vbmeta

1. Power off. Hold **Volume Up + Volume Down** and plug in the USB cable;
   press Volume Up to enter Download Mode.
2. Flash the TWRP tar in the **AP** slot with Odin (auto-reboot off), or
   `heimdall flash --RECOVERY recovery.img` on Linux.
3. Return to Download Mode and flash `vbmeta-disabled-gts9p.tar` in **AP**
   the same way.
4. Leave Download Mode with **Volume Down + Power** until the screen goes
   dark, then at once **Volume Up + Power** to start TWRP.

**Don't let One UI start before TWRP has.** One UI writes its own recovery
back over TWRP at every boot. If that happens, flash TWRP again (vbmeta
doesn't need it). For dual boot, the Magisk module below stops it.

### Fedora on the whole tablet

1. In TWRP, flash the installation ZIP from a microSD card, a USB stick or
   with ADB sideload (Advanced → ADB Sideload, then
   `adb sideload fedora-45-sm-x810-<version>.zip`). **Don't flash it from
   internal storage**: that is what it erases.
2. Reboot.

### Fedora beside Android

The split gives Android 50 % of the storage and Fedora the rest.

1. In TWRP, flash `split-ufs-sm-x810-android50.zip`. It shortens Android's
   `userdata`, creates `linuxroot` after it, and recreates Android's data so
   Android can make fresh encryption keys.
2. Reboot to recovery (Reboot → Recovery).
3. Wipe → **Format Data**.
4. Flash the installation ZIP (as above, not from internal storage).
5. Reboot. Fedora starts.

Android starts fresh the next time you switch to it. Set it up, install the
Magisk app again, then:

- install `gts9p-keep-twrp.zip` from Magisk → Modules → Install from
  storage, so that One UI stops replacing TWRP;
- install the Galaxy Companion Dualboot APK and grant it root.

### The first boot

The first boot labels every file for SELinux and restarts once by itself.
Then GNOME's setup asks for the language, Wi-Fi and your account. The S Pen
and the on-screen keyboard work from the start.

### Switching systems

- **From Fedora:** the Dual boot tile in Quick Settings, or Galaxy Companion
  → Dualboot. *Restart now* switches at once; *On next restart* switches the
  next time you restart. The same page restarts into Recovery or Download
  Mode.
- **From Android:** open the Galaxy Companion Dualboot app and choose
  **Restart** for Fedora, or use its quick-settings tile.

## Updating

- **Fedora's own packages** update as on any Fedora: GNOME Software, or
  `sudo dnf upgrade`.
- **The port's packages** (the kernel, drivers, device files, Galaxy
  Companion) come as RPM files with each release. Download them and install
  them with `sudo dnf install ./*.rpm`. Your files and settings stay.

Flashing a new installation ZIP **erases Fedora**. Use it only for a clean
installation.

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
| [Building from scratch](docs/building.md)            | Building the installation image yourself, from the sources and your tablet's firmware                           |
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

