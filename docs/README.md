# Ubuntu on the Galaxy Tab S9+ Wi-Fi (SM-X810, `gts9pwifi`)

This port started from the Tab S9 Ultra (SM-X910) Ubuntu port. Both tablets
use the same SM8550 SoC and nearly the same board. The repository is now
S9+-only: the Ultra's board files were removed (they remain in git history),
and its documents that still apply to the shared hardware are kept in
[reference/](reference/README.md).

| Document | Contents |
|---|---|
| [development-notes.md](development-notes.md) | **Start here in a new session**: working agreement, workspace, build commands, host and tablet traps, settled conclusions, what not to repeat |
| [hardware-status.md](hardware-status.md) | **What works on the S9+ today**: working / partial / untested / not working / not ported, and the owner's deferred list |
| [hardware-delta.md](hardware-delta.md) | Every hardware difference from the Ultra, with stock-firmware evidence |
| [plan.md](plan.md) | Milestones and the order of work |
| [device-info.md](device-info.md) | Read-only data and backups collected from the tablet before anything was flashed |
| [flashing.md](flashing.md) | TWRP and vbmeta for the S9+, and putting TWRP back after One UI replaces it |
| [first-boot.md](first-boot.md) | The RAM-only diagnostic boot (M2) |
| [install.md](install.md) | Installing Ubuntu in dual boot, update ZIPs, switching back to Android |
| [touchscreen.md](touchscreen.md) | FTS1BA90A protocol recovered from the stock module, and the new driver |
| [wifi.md](wifi.md) | **Wi-Fi reference**: what ships, the 5 GHz front-end fix in the BDF, how to redo it, test tools and safety rules, what was ruled out, capturing stock Android |
| [galaxy-companion.md](galaxy-companion.md) | Galaxy Companion's S9+ profile, Battery and S Pen pages, and the Dualboot APK |
| [sleep.md](sleep.md) | **Sleep status**: light/deep sleep, what makes the SoC sleep, battery drain and its known causes, the resets in sleep, what is missing |
| [porting-log.md](porting-log.md) | Chronological engineering record for this board |
| [Roadmap.md](Roadmap.md) | The owner's goals, in order of importance |
| [fedora-plan.md](fedora-plan.md) | **Draft**: moving from Ubuntu to Fedora with GNOME |
| [reference/](reference/README.md) | The Ultra port's documents on the shared SoC, userspace and boot chain |

Scripts specific to this board live in `scripts/gts9p/`.

## Current status

Summary only; [hardware-status.md](hardware-status.md) has the detail.

| Area | State |
|---|---|
| Boot chain, dual boot beside One UI 7 | **works** (split ZIP, install ZIP, update ZIPs by sideload) |
| Switching systems from the UI | **works** (Galaxy Companion's Dualboot page on Ubuntu, the Dualboot app on Android) |
| Panel, brightness, GPU (freedreno), rotation | **work** |
| USB-C DisplayPort out | **works** (USB-C to HDMI adapter and a USB-C monitor) |
| Touchscreen (new FTS1BA90A driver), S Pen (pressure, buttons, battery) | **work** |
| Wi-Fi | **works** on 2.4 and 5 GHz, as well as on One UI (Samsung calibration, [wifi.md](wifi.md)) |
| Bluetooth, A2DP | **work** |
| Speakers, microphones | **work** (speakers capped, no Samsung tuning) |
| Battery, charging, charge limit | **work**; PPS fast charging untested (no PPS adapter) |
| Cameras (front, rear main, rear ultra-wide) | **live**; tuning and autofocus deferred |
| Suspend/resume, power-button wake | **work** in light sleep; deep sleep off ([sleep.md](sleep.md)) |
| Fingerprint (under-display EL721) | **works**: enrolment and unlock |
| Vibration, flashlight | **work** |
| Galaxy Companion S9+ profile (Battery and S Pen pages, dual-boot switching) | dual-boot switching **works**; Battery and S Pen pages not yet reported individually |

Nothing on this board is marked working until it has been observed on the
physical tablet, following the rule in `AGENTS.md`.

## Deferred

The owner's deferred list is kept in one place, at the end of
[hardware-status.md](hardware-status.md).
