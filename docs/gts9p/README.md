# Ubuntu on the Galaxy Tab S9+ Wi-Fi (SM-X810, `gts9pwifi`)

This branch (`gts9p-port`) adapts the Tab S9 Ultra port to the Tab S9+.
Both tablets use the same SM8550 SoC and nearly the same board, so the plan is
to describe the S9+ as a second board in the same tree, not to fork the
project. A build selects the board, and the Ultra build must stay unchanged.

| Document | Contents |
|---|---|
| [hardware-status.md](hardware-status.md) | **What works on the S9+ today**: working / partial / untested / not working / not ported |
| [hardware-delta.md](hardware-delta.md) | Every hardware difference from the Ultra, with stock-firmware evidence |
| [plan.md](plan.md) | Milestones, order of work and what each one needs from the tablet |
| [device-info.md](device-info.md) | Read-only data and backups to collect from the tablet before anything is flashed |
| [install.md](install.md) | The M3 development build: what it contains and how to install it for dual boot |
| [touchscreen.md](touchscreen.md) | FTS1BA90A protocol recovered from the stock module, and the new driver |
| [flashing.md](flashing.md) | TWRP and vbmeta for the S9+, and the dual-boot install route |
| [porting-log.md](porting-log.md) | Chronological engineering record for this board |

Scripts specific to this board live in `scripts/gts9p/`.

## Current status

| Area | State |
|---|---|
| Stock firmware analysed | done: `X810XXS6EZI2`, see hardware-delta.md |
| Hardware differences identified | done: panel, touchscreen, Wi-Fi/BT family, battery data, cameras |
| Device facts from the owner's tablet | done: board-id 04, panel rev E |
| TWRP + disabled vbmeta | flashed, TWRP works with touch and ADB |
| Board DTS | first version built (gts9pwifi.dtb) |
| First boot on S9+ | run 1: ABL accepts the boot set, USB shell, UFS and DRM probe; **panel black** (see porting-log) |
| Ubuntu install (M3) | **boots to the desktop** in dual boot; S Pen, brightness and USB host (including devices present at boot) work |
| Bluetooth | **works** (pairing; audio needs M6) |
| Wi-Fi (M4) | **works, but slow** (about 1 MB/s; reference calibration, see porting-log) |
| Touchscreen (M5) | driver written, **waiting for the owner's test** |
| Panel (AMSA24VU05) | **works** after the X910's `pm_test=platform` cold-boot cycle (id 80 00 05) |

Nothing on this board is marked working until it has been observed on the
physical tablet, following the rule in `AGENTS.md`.

## Deferred (after the major hardware)

- Apple Magic Keyboard over USB does not work; other USB keyboards do.
  It was retested after the USB host fix and still fails. Next step: a
  journal of plugging it in, then `hid-apple` (`CONFIG_HID_APPLE=m` is not
  in the shipped module set).
- USB devices drop and reconnect a few times when plugged in before staying
  connected.
- One unexplained hard hang when dark mode was chosen in the first-run
  wizard (porting-log, M3 run 1 follow-up). It has not recurred.
