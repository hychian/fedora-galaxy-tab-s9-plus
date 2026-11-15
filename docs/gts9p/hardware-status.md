# SM-X810 (Galaxy Tab S9+ Wi-Fi) hardware status

State of the development build (`ubuntu-26.04-sm-x810-dev`, Ubuntu 26.04 /
GNOME 50 / Linux 7.2.9, branch `gts9p-port`) as of **2026-11-14** (cameras and fingerprint updated the same day), on the
owner's tablet (board-id 04, panel rev E, One UI 7 bootloader
`X810XXS5CYG1`). It runs in dual boot beside One UI.

Everything here was observed on this tablet or read in its own logs (see
[porting-log.md](porting-log.md)). Where the X910 has a feature working but
the S9+ has not been checked, it is listed as **untested**, not inherited.

| Mark | Meaning |
|---|---|
| ✅ | **Working**: the owner used it, or the logs show it working |
| 🟡 | **Partial**: works, with a known limitation |
| ❔ | **Untested**: the driver and configuration are in place, but nobody has tried it on the S9+ |
| ❌ | **Not working** |
| ⏸ | **Not ported**: deliberately disabled until it is brought up |

## Boot and system

| Component | State | Notes |
|---|---|---|
| Mainline boot chain (ABL accepts kernel + gts9pwifi DTB) | ✅ | Appended-DTB route, legacy-LZ4 `init_boot`, same as the X910 |
| Dual boot beside One UI | ✅ | Split ZIP (50/50) and install ZIP by sideload. Android is restored with a TWRP boot-set flash |
| Switching systems from the UI | ❔ | Galaxy Companion's S9+ profile ([galaxy-companion.md](galaxy-companion.md)): Dualboot page and Quick Settings button on Ubuntu, the Dualboot app (built with the S9+ profile) on Android. Until confirmed, TWRP and `twrp-boot-set.sh` |
| Internal UFS, root on `linuxroot` | ✅ | Filesystem grows on first boot |
| Update ZIPs (keep account and data) | ✅ | Overlay ZIPs sideloaded many times |
| GNOME desktop, GDM, first-run wizard | ✅ | Account created with the S Pen and the on-screen keyboard |
| Reboot / power off | ✅ | |
| Suspend (idle timeout, power button, power menu) | ✅ | Deep suspend; ten cycles in a row exited cleanly |
| Wake (power button, volume keys, S Pen) | ✅ | One press every time, 2-3 s to a lit screen by any method. A press on an idle-blanked display wakes it instead of suspending. Taking the S Pen out also wakes the tablet. The rear camera's focus motor clicks on resume |
| Double-tap to wake | ⏸ | Deferred by the owner. Needs the FTS1BA90A's low-power gesture mode (stock `enable_settings_aot`) |
| Media playback with the screen off | ⏸ | Deferred by the owner. Needs the power button to blank instead of suspend, plus a sleep inhibitor while audio plays |
| Stability | 🟡 | One unexplained hard hang when dark mode was chosen in the first-run wizard. It has not recurred |

## Display and graphics

| Component | State | Notes |
|---|---|---|
| Internal panel AMSA24VU05, 2800×1752 | ✅ | Needs the X910's cold-boot `pm_test=platform` cycle (id `00 00 00` → `80 00 05`), now automatic |
| Boot logo / splash | 🟡 | A few seconds of black after the Samsung logo while the panel recovers. Once, on the first boot, the logo only appeared after a Power press |
| Brightness control | ✅ | |
| Automatic brightness (light sensor) | ❔ | The sensors stack runs; brightness following room light is untested |
| Auto-rotation (accelerometer) | ✅ | S9+ mount matrix (180° from the X910's) |
| Adreno GPU, hardware rendering | ✅ | GNOME About shows the Adreno GPU (freedreno), and the tablet's own zap shader loads |
| USB-C DisplayPort out | ❔ | |

## Input

| Component | State | Notes |
|---|---|---|
| Touchscreen (STM FTS1BA90A) | ✅ | New driver from the stock module's protocol. Multi-touch, scrolling, pinch, correct orientation |
| S Pen (Wacom W90xx) | ✅ | Pointer and drawing; dock detection in the logs |
| S Pen pressure, buttons, battery | ❔ | |
| Power button | ✅ | |
| Volume buttons | ✅ | Volume control, and they wake the tablet from suspend |
| USB mouse / keyboards (host mode) | ✅ | Also when plugged in before boot (USB host helper after the panel cycle) |
| USB plug-in | 🟡 | Devices drop and reconnect a few times when plugged in before they settle |
| Apple Magic Keyboard (USB) | ❌ | Other keyboards work. `hid-apple` is not in the shipped module set. Deferred by the owner |
| Keyboard cover (pogo) | ⏸ | The S9+ has no keyboard booster, so the X910's STM32 driver needs adapting |
| Lid / Hall sensor | ❔ | |
| Fingerprint (under-display) | ✅ | Egis EL721 through Samsung's secure app. Enrolment in GNOME Settings with an on-screen target and the panel brightening under the finger; unlocks the tablet |
| Vibration | ✅ | Confirmed by the owner |

## Connectivity

| Component | State | Notes |
|---|---|---|
| Wi-Fi (QCA6490 / WCN6855, ath11k) | 🟡 | **Update pending test (2026-11-15):** linux-firmware HSP.1.1-04866.5 (nfa765) with Samsung's calibration and the reference 5 GHz front-end field. Tested by hand: 5 GHz −35 dBm, link 960/1200 Mbit/s HE-MCS 9/11 2×2 80 MHz; 2.4 GHz TCP 88 down / 60 up Mbit/s. 5 GHz TCP to the laptop 110-270 down / 40-60 up so far, limited by latency (power save on both ends, being measured). Before: 5 GHz at −85 dBm and 16-30 Mbit/s |
| Wi-Fi country (regulatory) | ✅ | `/etc/gts9p/wifi-country`, applied at each Wi-Fi bring-up. US doubled throughput |
| Bluetooth (QCA6490, hci_qca) | ✅ | Toggle, scan and pairing. A2DP audio to a speaker plays |
| USB gadget networking (tablet as USB device) | ❔ | Only in the RAM diagnostic; Ubuntu does not set it up |
| microSD | ❔ | |

## Audio

| Component | State | Notes |
|---|---|---|
| Speakers (4× CS35L45) | 🟡 | All four play, with correct left/right and volume control. Capped about 14 dB below full because speaker protection is not loaded. A burst of static on the first sound once, and loud music sometimes sounds thin (no Samsung tuning) |
| Microphones (DMIC) | ✅ | |
| Bluetooth audio | ✅ | |
| USB-C audio / DisplayPort audio | ❔ | |

## Power

| Component | State | Notes |
|---|---|---|
| Battery percentage, status, current | ✅ | SM5714 fuel gauge with the S9+'s own battery model |
| Charging (fixed USB-PD, 9 V 15 W) | 🟡 | Charges at about +1.9 A. A short, infrequent blink of the desktop charging icon remains on the 15 W adapter (none on the laptop charger). Deferred |
| Charge limit (`charge_control_end_threshold`) | ✅ | Holds exactly at the limit (tested at 48 %: Not charging, 0 mA) and resumes when removed. Set from Galaxy Companion's Battery page (50-95 %), not yet tried there |
| PPS "super fast" direct charging (SM5440) | ❔ | Capped at 4400 mV, 5–90 %, about 2.2 A. Needs a PPS adapter. Off/on switch: `sm5440_direct.fast_charge`, on Galaxy Companion's Battery page; `sm5440_direct.active` reports a running session |
| Charge voltage safety | ✅ | 4400 mV (the S9+'s own), never the X910's 4440 |

## Sensors and other hardware

| Component | State | Notes |
|---|---|---|
| Accelerometer | ✅ | Through the ADSP sensor stack |
| Gyroscope, compass | ❔ | |
| Front camera (HI1337, 0x21) | 🟡 | Live picture in GNOME Camera and Firefox. Colours are faded and slightly blue, with noise and some edge distortion; the first open once showed a dark frozen frame |
| Rear main camera (HI1337 + DW9808 focus) | 🟡 | Live and sharp once focused. The continuous AF keeps probing after it locks, so the image breathes and the focus motor clicks. Noise and some coloured pixels |
| Rear ultra-wide camera (HI847) | 🟡 | Live; as the front, with more edge distortion |
| Camera list | ❔ | Six entries were listed (three dead "(V4L2)" duplicates); update `4068ee2` hides the duplicates, not yet confirmed |
| Flashlight | ✅ | Confirmed by the owner ("works perfectly") |
| NPU, Gunyah VMs | ❔ | |

## Deferred list (owner's priorities)

- Cameras **B, autofocus**: stop the continuous AF's periodic probes once
  it has locked, and refocus only on scene changes. Needs a rebuild of the
  patched libcamera soft IPA.
- Cameras **C, image tuning**: S9+ colour tuning (blue cast, faded colour)
  in the soft-ISP tuning files, adjusted over a few rounds of the owner's
  photos. Noise and lens distortion are largely beyond what the soft ISP
  can do.
- Wi-Fi: confirm the 2026-11-15 build on the tablet; 5 GHz TCP throughput and power save.
- Apple Magic Keyboard over USB.
- USB devices reconnecting a few times on plug-in.
- Short charging-icon blinks on the 15 W adapter.
- `regulatory.db` (`wireless-regdb`) in the image itself. The owner
  installed it with apt.
- Double-tap to wake (FTS1BA90A low-power gesture mode).
- Media playback with the screen off.
