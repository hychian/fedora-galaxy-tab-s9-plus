# Fedora on the Galaxy Tab S9+ Wi-Fi (SM-X810, `gts9pwifi`)

Fedora 45 with GNOME 51 on the Galaxy Tab S9+ Wi-Fi. The documents that still
apply from the port this one started from (the shared SM8550 SoC, userspace
and boot chain) are kept in [reference/](reference/README.md).

| Document | Contents |
|---|---|
| [development-notes.md](development-notes.md) | **Start here in a new session**: working agreement, workspace, build commands, host and tablet traps, settled conclusions, what not to repeat |
| [hardware-status.md](hardware-status.md) | **What works today**: working / partial / untested / not working, with evidence |
| [Roadmap.md](Roadmap.md) | The owner's goals, in order of importance |
| [building.md](building.md) | Building the Fedora installation image from scratch |
| [ci-kernel.md](ci-kernel.md) | The kernel workflow in GitHub Actions, with the firmware from a private release |
| [publishing.md](publishing.md) | Signing the port's RPMs and publishing them to the dnf repository |
| [flashing.md](flashing.md) | TWRP and vbmeta for the S9+, and putting TWRP back after One UI replaces it |
| [dual-boot-lineage.md](dual-boot-lineage.md) | Dual boot beside LineageOS instead of One UI: what each side writes, vbmeta, safe updates |
| [galaxy-companion.md](galaxy-companion.md) | Galaxy Companion's S9+ profile and the Dualboot APK |
| [sleep.md](sleep.md) | **Sleep status**: light/deep sleep, battery drain and its known causes |
| [wifi.md](wifi.md) | **Wi-Fi reference**: what ships, the 5 GHz front-end fix in the BDF, test tools and safety rules |
| [touchscreen.md](touchscreen.md) | FTS1BA90A protocol recovered from the stock module, and the driver |
| [hardware-delta.md](hardware-delta.md) | Every hardware difference from the tablet the port started from, with stock-firmware evidence |
| [desktop-independent.md](desktop-independent.md) | Tablet features that do not depend on GNOME |
| [public-build-notes.md](public-build-notes.md) | What a public image may and may not contain |
| [device-info.md](device-info.md) | Read-only data and backups collected from the tablet before anything was flashed |
| [fedora-plan.md](fedora-plan.md) | How the port moved from Ubuntu to Fedora, phase by phase |
| [porting-log.md](porting-log.md) | Chronological engineering record for this board |
| [plan.md](plan.md), [first-boot.md](first-boot.md), [install.md](install.md) | History: the first milestones, the RAM-only diagnostic boot and the Ubuntu-era install |
| [reference/](reference/README.md) | Documents on the shared SoC, userspace and boot chain from the original port |

Scripts specific to this board live in `scripts/gts9p/`; the package specs in
`packages/`.

## Current status

Summary only; [hardware-status.md](hardware-status.md) has the detail.

| Area | State |
|---|---|
| Boot chain, dual boot beside One UI | **works** (split ZIP, install ZIP); kernel updates through dnf |
| Switching systems from the UI | **works** (Galaxy Companion on Fedora, the Dualboot app on Android) |
| Panel, brightness, Night Light, GPU, rotation, ambient light | **work** |
| USB-C DisplayPort out | **works** |
| Touchscreen, S Pen (writing, dock, BLE, air actions) | **work** |
| Wi-Fi, Bluetooth, Bluetooth audio | **work** |
| Speakers, microphones | **work**; speaker tuning and protection still being validated |
| Battery, charge limit | **work**; PPS fast charging partly |
| Cameras (front, rear main, rear ultra-wide) | **work**: tuned colour, autofocus, lens correction, denoise |
| Suspend/resume | **works** in light sleep; drain above Android ([sleep.md](sleep.md)) |
| Fingerprint (under-display EL721) | **works**: enrolment and unlock |
| Vibration, flashlight, adb | **work** |
| Keyboard cover | not yet |
| Updates | `dnf upgrade` from the signed repository ([publishing.md](publishing.md)) |

Nothing is marked working until it has been observed on the physical tablet.
