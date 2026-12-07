# SM-X810 (Galaxy Tab S9+ Wi-Fi) hardware status

State of the development build (`ubuntu-26.04-sm-x810-dev`, Ubuntu 26.04 /
GNOME 50 / Linux 7.2.9, branch `gts9p-port`) as of **2026-11-15** (Wi-Fi
confirmed with update `00b6910`; dual-boot switching, DisplayPort and the
S Pen's pressure, buttons and battery reported by the owner the same day), on
the owner's tablet (board-id 04, panel rev E, One UI 7 bootloader
`X810XXS5CYG1`). It runs in dual boot beside One UI.

The **Fedora** column is the Fedora 45 / GNOME 51 (Mutter 51.1) phase 1 image
([fedora-plan.md](fedora-plan.md)), first booted on **2026-12-01** and now on
the tablet in Ubuntu's place. The Ubuntu column is the last Ubuntu build and
no longer changes. A Fedora ❔ means not yet checked on Fedora, whatever
Ubuntu managed; **Fedora:** in the notes covers Fedora only.

Everything here was observed on this tablet or read in its own logs (see
[porting-log.md](porting-log.md)). Where the X910 has a feature working but
the S9+ has not been checked, it is listed as **untested**, not inherited.
Every component of the X910's hardware matrix (removed from this repository
when it became S9+-only; see git history) has a row here; the few that do not exist on the S9+ are listed at the end.

| Mark | Meaning                                                                                     |
| ---- | ------------------------------------------------------------------------------------------- |
| ✅    | **Working**: the owner used it, or the logs show it working                                 |
| 🟡   | **Partial**: works, with a known limitation                                                 |
| ❔    | **Untested**: the driver and configuration are in place, but nobody has tried it on the S9+ |
| ❌    | **Not working**                                                                             |
| ⏸    | **Not ported**: deliberately disabled until it is brought up                                |

## Boot and system

| Component | Ubuntu | Fedora | Notes |
| --- | --- | --- | --- |
| Mainline boot chain (ABL accepts kernel + gts9pwifi DTB) | ✅ | ✅ | Android boot header v4, appended DTB, legacy-LZ4 `init_boot`, same as the X910. The X910 DTB stays byte-identical to its release<br>**Fedora:** Same boot images; busybox `init_boot` ramdisk hands over to systemd |
| Internal UFS, root on `linuxroot` | ✅ | ✅ | Every LUN and partition label matches the PIT. Filesystem grows on first boot<br>**Fedora:** Grew to 228 GB on first boot |
| Dual boot beside One UI | ✅ | ✅ | Split ZIP (50/50) and install ZIP by sideload. TWRP and `twrp-boot-set.sh` remain the fallback for restoring Android's boot set<br>**Fedora:** Switching to Android and back works, and TWRP stays with the gts9p-keep-twrp Magisk module (owner, 2026-12-03) |
| Switching systems from the UI | ✅ | ✅ | Confirmed by the owner. Galaxy Companion's Dualboot page / Quick Settings button on Ubuntu, and the Dualboot app (debug build with the S9+ profile) on Android ([galaxy-companion.md](galaxy-companion.md))<br>**Fedora:** Works from Galaxy Companion (owner, 2026-12-03) |
| Update ZIPs (keep account and data) | ✅ | ⏸ | Overlay ZIPs sideloaded many times<br>**Fedora:** No Fedora update ZIP yet |
| microSD | ❔ | ❔ |  |
| GNOME desktop, GDM, first-run wizard | ✅ | ✅ | Account created with the S Pen and the on-screen keyboard<br>**Fedora:** Account created in GNOME Initial Setup; dark mode and Appearance work since the DSPP kernel fix (`b8f09a5`). First boot hung on `systemd-firstboot`'s hidden prompt until it was masked (`364673a`) |
| Galaxy Companion (S9+ profile) | ✅<br> | ✅ | Support duel-booting, battery stats, s pen stats, and everything else works well enough<br>**Fedora:** Every page works (owner, 2026-12-01); an RPM since phase 4, its extensions declare GNOME 51 |
| Reboot / power off | ✅ | ✅ | **Fedora:** Reboot and power off work (owner, 2026-12-03) |
| Suspend (idle timeout, power button, power menu) | 🟡 | ✅ | Light sleep (s2idle) only, with CX collapse for the whole sleep. 60 of 60 light sleeps passed the 2026-11-25 stress test, and every long test sleep since has resumed. Deep sleep hung on its 4th try and is off; Galaxy Companion → Developer can allow it. Drain is roughly 0.6–1.4 %/h depending on the night, still above Android's. Details in [sleep.md](sleep.md)<br>**Fedora:** A longer suspend works (owner, 2026-12-03) |
| Quick Settings power-mode button | ✅ | ✅ | Confirmed by the owner on `9126159`/`798afba`. Was missing when the session started before power-profiles-daemon, which waited behind the v2.0.0 oneshot SSC recovery (`After=multi-user.target`); the `Type=simple` unit is now overlaid<br>**Fedora:** Shows Performance too: Fedora uses `tuned-ppd`, which offers it without a platform profile. Whether Power Saver still turns CPU boost off is not checked |
| Quick Settings auto-rotate button | ✅ | ✅ | Present across the owner's boots since `9126159`. Its earlier disappearance was never captured; check live if it returns<br>**Fedora:** iio-sensor-proxy reports an accelerometer, and the owner uses rotation (2026-12-02) |
| Wake (power button, volume keys, S Pen) | 🟡 | ✅ | One press every time, 2-3 s to a lit screen by any method. A press on an idle-blanked display wakes it instead of suspending. Taking the S Pen out also wakes the tablet. The rear camera's focus motor clicks on resume. It's a bit problematic again<br>**Fedora:** Power button, volume keys and S Pen wake the tablet (owner, 2026-12-03) |
| Double-tap to wake | ⏸ | ⏸ | Will get to eventually. Needs the FTS1BA90A's low-power gesture mode (stock `enable_settings_aot`) |
| Media playback with the screen off | ⏸ | ⏸ | Will get to eventually. Needs the power button to blank instead of suspend, plus a sleep inhibitor while audio plays |
| CPU frequency scaling | ❔ | ✅ | Same kernel configuration as the X910 (`qcom-cpufreq-hw` with built-in L3 interconnect, `schedutil`), not checked on the S9+. The RAM diagnostic logged `cpu7: Voltage update failed freq=3360000`, not yet compared with the X910<br>**Fedora:** qcom-cpufreq-hw with schedutil on all three clusters (0.3–2.0, 0.5–2.8, 0.6–3.0 GHz), frequencies moving (2026-12-03) |
| Stability | 🟡 | 🟡 | One unexplained hard hang when dark mode was chosen in the first-run wizard, and one unexplained reset during a Wi-Fi firmware experiment. Neither has recurred. Don't trust this with anything important.<br>**Fedora:** Before the DSPP fix: two resets on opening Appearance / choosing dark mode, and a gnome-shell SIGSEGV in Mutter 51 (`meta_onscreen_native_get_buffer_age`) after rejected page flips. None since. One reset during the boot panel cycle (not reproduced) |
| Updating without TWRP | ❌ | ✅ | **Fedora:** `dnf` upgrades of gts9p-kernel write `boot` (and the rest of the boot set) from the running system with checks and a backup; used for the SELinux kernel (2026-12-02) |
| Storage encryption (LUKS) | ⏸ | ⏸ | Planned for later, with the Fedora move. The kernel has dm-crypt and the UFS inline crypto engine (key slots in `/sys/block/sda/queue/crypto`). Needs an unlock prompt in the initramfs (unl0kr touch keyboard, or the keyboard cover) and installer support. No TPM-style automatic unlock on this hardware |

## Display and graphics

| Component | Ubuntu | Fedora | Notes |
| --- | --- | --- | --- |
| Internal panel AMSA24VU05, 2800×1752 | ✅ | ✅ | Needs the X910's cold-boot `pm_test=platform` cycle (id `00 00 00` → `80 00 05`), now automatic<br>**Fedora:** Panel cycle runs automatically |
| Boot logo / splash | 🟡 | ❔ | A few seconds of black after the Samsung logo while the panel recovers. Once, on the first boot, the logo only appeared after a Power press<br>**Fedora:** Boot showed a text log (owner, 2026-12-03): with `console=ttyMSM0` Plymouth forced its details view. `plymouth.ignore-serial-consoles` is on the command line since gts9p-kernel 724; owner to check the splash |
| Brightness control | ✅ | ✅ | DCS 0x51<br>**Fedora:** Owner, 2026-12-01 |
| Night Light | ✅ | ✅ | Confirmed by the owner on update `dd5c9b5` ("completely functional"), with the profile restored by the login helper on its own. The DSI panel has no EDID, so it had no colour profile and Mutter never wrote the CRTC's `GAMMA_LUT`; `gts9p-panel-color-profile` assigns colord's sRGB at login when none is set. The X910 panel probably needs the same (untested)<br>**Fedora:** Owner confirmed on kernel `b8f09a5` (2026-12-01). Mutter 51 sent gamma without ALLOW_MODESET and the kernel wanted a modeset to add DSPPs (`requires full modeset`, every commit -EINVAL). `msm-dpu-reserve-free-dspps.patch` reserves free DSPPs at every modeset |
| Auto-rotation (accelerometer) | ✅ | ✅ | Works in gnome with a button to enable or disable it.<br>**Fedora:** Rotates (owner, 2026-12-02). Sensor stack: packages/libssc, hexagonrpc, iio-sensor-proxy. A reboot during the DSP's rewrite of a registry file once left it empty and the sensors gone; the registry service now restores such files |
| Adreno 740 GPU, hardware rendering | ✅ | ✅ | GNOME About shows the Adreno GPU (freedreno), and the tablet's own zap shader loads<br>**Fedora:** GNOME Shell renders through Mesa 26.2 (libgallium, `/dev/dri/renderD128`; msm 1.13.0); Vulkan via Turnip with `TU_DEBUG=flushall` |
| GTK 4 / libadwaita rendering | ✅ | ✅ | Confirmed by the owner on update `798afba`: no glitches. Two Turnip corruptions of GTK's partial redraws (dashed separators; switch tracks broken into 16×16 blocks) fixed by `TU_DEBUG=flushall` for the S9+ session (`60-gts9p-turnip-flushall`); `sysmem` alone fixed only the first. See the porting log<br>**Fedora:** The squares came back (owner, 2026-12-02): the generator was installed without its execute bit. Fixed in gts9p-device 706 (`TU_DEBUG=flushall` now in the session); confirmed by the owner |
| USB-C DisplayPort out | ✅ | ✅ | Confirmed by the owner on update `5014220` with a USB-C to HDMI adapter and a USB-C monitor. Before it, every AUX read timed out: the first DP detect at ~4 s fails `phy_init` (`gcc_usb3_prim_phy_aux_clk` stuck off before USB is up), msm_dp marked the PHY initialised anyway and the next `phy_exit` underflowed its init count, so the AUX init never ran again that boot. Fixed by `kernel/patches/msm-dp-check-phy-init.patch`<br>**Fedora:** An external display works; its audio not tested (owner, 2026-12-03) |
| Keyboard and trackpad mode for the tablet when connected | ❌ | ❌ |  |

## Input

| Component | Ubuntu | Fedora | Notes |
| --- | --- | --- | --- |
| Touchscreen (STM FTS1BA90A) | ✅ | ✅ | New driver from the stock module's protocol ([touchscreen.md](touchscreen.md)). Multi-touch, scrolling, pinch, correct orientation<br>**Fedora:** Used for Initial Setup |
| S Pen: writing (Wacom W90xx) | ✅ | ✅ | Pointer and drawing. **Pressure and the side button confirmed by the owner**<br>**Fedora:** Owner, 2026-12-01, after the libwacom file fix (`i2c\|056a\|0000`, millimetres) |
| S Pen: docking | ✅ | ✅ | Dock detection in the logs; removing the pen wakes the tablet. Orientation not checked<br>**Fedora:** Works (owner, 2026-12-03) |
| S Pen: battery | ✅ | ✅ | Confirmed by the owner<br>**Fedora:** Works (owner, 2026-12-03) |
| S Pen: BLE pairing | ✅ | ✅ | Pairs without any problems<br>**Fedora:** Works (owner, 2026-12-03); a connect once hung and the pairing helper re-paired (porting log) |
| S Pen: air actions and pointer mode | ✅ | ✅ | Galaxy Companion's `spen-remote` Works<br>**Fedora:** Work (owner, 2026-12-03) |
| Power button | ✅ | ✅ | **Fedora:** Works (owner, 2026-12-03) |
| Volume buttons | ✅ | ✅ | Volume control, and they wake the tablet from suspend<br>**Fedora:** Work (owner, 2026-12-03) |
| USB mouse / keyboards (host mode) | ✅ | ✅ | Also when plugged in before boot (USB host helper after the panel cycle)<br>**Fedora:** Work (owner, 2026-12-03) |
| USB plug-in | 🟡 | ❔ | Devices drop and reconnect a few times when plugged in before they settle, seems to have mostly gone away |
| Apple Magic Keyboard (USB) | ❌ | ❌ | Other keyboards work. `hid-apple` is not in the shipped module set.<br>**Fedora:** Still does not work (owner, 2026-12-03); later |
| Keyboard cover (pogo) | ⏸ | ⏸ | The S9+ has no keyboard booster, so the X910's STM32 driver needs adapting. The S9+ covers are EF-DX810/815/820/825 |
| Cover / lid switch | ❔ | ❔ | On the X910 the cover is reported by the Wacom digitizer (`SW_MACHINE_COVER`, `SW_LID`), not by a Hall sensor. Same driver here; not tried with an S9+ cover |
| Fingerprint (under-display) | ✅ | ✅ | Egis EL721 through Samsung's secure app. Enrolment in GNOME Settings with an on-screen target and the panel brightening under the finger; unlocks the tablet<br>**Fedora:** Packaged (libfprint with EL721, fprintd, gts9p-fingerprint); secure service ready and fprintd finds the reader. The overlay extension loads on GNOME 51. Enrols and unlocks (owner, 2026-12-02), though picky: 17 accepted samples against 25 quality retries (result 39). A first attempt on the boot before the SELinux kernel failed (1 good read in 20, then result 70) |
| Vibration | ✅ | ✅ | Confirmed by the owner<br>**Fedora:** Works (owner, 2026-12-03) |

## Connectivity

| Component | Ubuntu | Fedora | Notes |
| --- | --- | --- | --- |
| Wi-Fi (QCA6490 / WCN6855, ath11k) | ✅ | ✅ | **Works on both bands**. linux-firmware HSP.1.1-04866.5 (nfa765) with Samsung's calibration and the reference 5 GHz front-end field ([wifi.md](wifi.md)). 5 GHz −35 dBm, link 960/1200 Mbit/s HE-MCS 9/11 2×2 80 MHz; 2.4 GHz TCP 88 down / 60 up. Open: latency with power save (see wifi.md)<br>**Fedora:** SSH over Wi-Fi |
| Wi-Fi identity (MAC address) | ❔ | ✅ | Whether NetworkManager uses Samsung's EFS Wi-Fi address, as on the X910, has not been checked<br>**Fedora:** Samsung's EFS address since `c2bc58a`: the helper's plain `[connection]` default lost to Fedora's `[connection.22-wifi-mac-addr]` (`stable-ssid`), so every network saw a generated address. The DHCP lease moved back to the Ubuntu-era address |
| Bluetooth (QCA6490, hci_qca) | ✅ | ✅ | Toggle, scan and pairing. A2DP audio to a speaker plays<br>**Fedora:** Pairing confirmed by the owner (2026-12-01). Needed `bluez-deprecated` (hciconfig) and a BlueZ restart after the address is set (`d4b1468`) |
| USB host, HID and storage | ✅ | ✅ | Mouse and keyboards; see Input<br>**Fedora:** Mouse, keyboard and a USB stick work (owner, 2026-12-03) |
| USB gadget networking (tablet as USB device) | 🟡 | ❔ | A configfs NCM gadget works under Ubuntu and carried SSH during the Wi-Fi tests, but only when started by hand (`tools/gts9p/wifi/usbnet.sh`). Ubuntu does not set it up |
| adb debugging (USB and wireless) | 🟡 | 🟡 | Works with galaxy companion, off by default but can be enabled in galaxy companion settings. allows connected to the tablet via adb just like on android. Has issues with starting again when rebooted<br>**Fedora:** gts9p-adbd (Ubuntu's authorizing adbd with its runtime libraries bundled): wireless debugging starts from the Developer page, listens on 5555 under enforcing SELinux and answers an unknown computer "unauthorized" until approved (2026-12-03). Approval prompt and USB debugging not yet tried |
| USB Ethernet (RTL8153) | ❔ | ❔ | `r8152` and `ax88179` are in the kernel; no adapter tried |
| USB storage over UAS | ❔ | ❔ |  |
| GPS | ❌ | ❌ | This DOES NOT WORK and probably will be a pain to add so its last priority |

## Audio

| Component | Ubuntu | Fedora | Notes |
| --- | --- | --- | --- |
| Speakers (4× CS35L45) | 🟡 | 🟡 | All four play, with correct left/right and volume control. Capped about 14 dB below full because speaker protection is not loaded. A burst of static on the first sound once, and loud music sometimes sounds thin (no Samsung tuning)<br>**Fedora:** Owner: sound plays. Same limits as Ubuntu assumed (no speaker protection); not compared. PipeWire's AirPlay discovery (`50-raop.conf`, on by default in Fedora) also lists AirPlay receivers on the network, such as a Mac, as speakers<br>**Fedora, 2026-12-05:** the amplifiers run at 16.75 dB (19 dB analog, −2.25 dB digital), more drive than One UI's 10 dB; the owner kept it now that the DSP protection runs. One UI's fuller sound is its own processing (EQ, loudness)<br>**Fedora, tuning (gts9p-device 770/771):** a PipeWire filter graph as the "Speakers" sink (psychoacoustic bass, EQ measured against One UI with a phone, bass compressor, limiter); the raw sink is hidden and held at 100 %. Owner: louder, bass, voices and treble "all good"; midrange within 1 dB of One UI, bass about half of One UI's lift by design. Galaxy Companion → Sound has an equalizer with presets (owner: "pretty good") |
| Speaker DSP protection | ❌ | 🟡 | **Fedora (gts9p-device 765):** each amplifier's Cirrus protection firmware (Samsung's S9+ tuning) runs with the tablet's own factory calibration from `sec_efs:/cirrus` (`gts9p-speaker-protection`); all four report the calibration applied (CAL_SET_STATUS 2), coil-temperature and excursion estimates move with the signal, and it survives sleep. Missing or implausible calibration: no firmware, the old direct routing. Galaxy Companion → Developer shows the state. The amplifier gain stays at 16.75 dB (owner's choice). A boot race with Fedora's mixer-state restore (`alsa-state`) could undo the calibration (all four on the default, seen once on 2026-12-05); the service now waits for that restore |
| Speaker brownout protection (BBPE) | ❌ | 🟡 | **Fedora (gts9p-kernel 772, gts9p-device):** battery (ABPE) and boost (BBPE) brownout prevention on all four amplifiers, with Samsung's settings from its S9+ device tree and One UI's voltage-based boost mode (`kernel/patches/cs35l45-brownout.patch`, per-amp "Brownout Protection Switch", turned on at boot by gts9p-speaker-protection). Registers read back over I2C during playback match the expected values; the calibration still applies; owner: the sound is unchanged. An actual brownout (sagging battery under loud bass) has not been triggered |
| Microphones (DMIC) | ✅ | ✅ | **Fedora:** Recording works (owner, 2026-12-03) |
| Bluetooth audio | ✅ | ✅ | **Fedora:** A Bluetooth speaker works; no headphones to test (owner, 2026-12-03) |
| DisplayPort / HDMI audio | ❔ | ❔ | Video works; audio over DP/HDMI not tried yet |
| USB-C audio | ✅ | ✅ | Works well<br>**Fedora:** Wired headphones work (owner, 2026-12-03) |

## Power

| Component | Ubuntu | Fedora | Notes |
| --- | --- | --- | --- |
| Battery percentage, status, current | ✅ | ✅ | SM5714 fuel gauge with the S9+'s own battery model<br>**Fedora:** `sm5714-battery`: capacity, status, current and voltage; UPower shows the percentage (2026-12-03) |
| Battery health and charge cycles | ❌ | ❌ | Not possible yet |
| Charging (fixed USB-PD, 9 V 15 W) | 🟡 | 🟡 | Charges at about +1.9 A. A short, infrequent blink of the desktop charging icon remains on the 15 W adapter (none on the laptop charger). Deferred, Only seems to charge at 8W<br>**Fedora:** As on Ubuntu: fast charging (25 W) only with one particular charger (owner, 2026-12-03)<br>**Fedora, kernel 36 (2026-12-04):** without PPS the tablet asks for 9 V / 2.22 A (20 W, was 15 W); the Framework 240 W adapter negotiates it and the pack takes about 2.9 A (owner, 2026-12-04). Its adjustable mode is SPR AVS (9 V and up, 100 mV steps), which the 2:1 pump cannot use. Charging continues in sleep (owner's Ubuntu-era report of none; measured +3 % in 5 min on two adapters) |
| Charge limit (`charge_control_end_threshold`) | ✅ | ✅ | Holds exactly at the limit (tested at 48 %: Not charging, 0 mA) and resumes when removed. Set from Galaxy Companion's Battery page (50-95 %), not yet tried there<br>**Fedora:** Stops at the limit (owner, 2026-12-03) |
| PPS "super fast" direct charging (SM5440) | ❌ | ❌ | Capped at 4400 mV, 5–90 %, about 2.2 A. Needs a PPS adapter. Off/on switch: `sm5440_direct.fast_charge`, on Galaxy Companion's Battery page; `sm5440_direct.active` reports a running session. Based on s9 ultra reports this likely doesnt work.<br>**Fedora:** works: the Anker 87 W power bank (PPS 3.3–11 V 5 A) charges the pack at about 5.6 A, 24 W. The Anker wall charger (PPS 3 A) was refused because the request was 3.4 A; kernel 36 keeps the request inside the adapter's APDO: the wall charger now fast-charges (owner, 2026-12-04) |
| Power modes (Power Saver / Balanced / Performance) | ❔ | 🟡 | **Fedora:** GNOME's switch drives tuned through tuned-ppd. The stock profiles changed nothing on this tablet except Performance, which pinned every core at maximum. gts9p-device overrides all three (`/etc/tuned/profiles`): Power Saver caps big/prime cores at 1.92/1.98 GHz and the GPU at 475 MHz (no dimming); Balanced is unchanged; Performance keeps schedutil with a 500 µs rate limit and raised minimums. Prime-core benchmark 0.24 s vs 0.19 s. Kernel 37 adds the 3.36 GHz prime OPP: it is in the CPU's own table and listed as a boost frequency, but the hardware stays at 2.9568 GHz when 3.36 is requested (`cpuinfo_cur_freq`; LMh does not fire), so no gain yet |
| Charging safety limits | ❔ | 🟡 | **Fedora, kernel 36:** battery: no charging below 0 C (resume above 3 C), 1 A from 0 to 10 C, reduced from 46 C, stop at 50 C; unreadable temperature stops charging. Pump: only in the normal band, battery 10–42 C to start, stop at 45 C or below 5 C, chip 90 C (then 5 min cool-down), cell 4.40 V, 90 %. Thresholds checked off-device; not exercised physically |
| Charging screen when switched on by the charger | ❌ | 🟡 | **Fedora:** `gts9p-charger` (porting log 2026-12-04): battery bar and percentage, screen off after 2 min, power button on/off, hold to start the system. Works in test boots; a real charger boot (`lpcharge=1`) is not yet tested |
| Charge voltage safety | ✅ | ❔ | 4400 mV (the S9+'s own), never the X910's 4440 |
| Power modes (power-profiles-daemon) | 🟡 | 🟡 | Balanced and Power Saver (placeholder driver; Power Saver turns CPU boost off). No Performance mode: power-profiles-daemon offers it only with a kernel platform profile, which this board does not have<br>**Fedora:** `tuned-ppd`: Balanced, Power Saver and Performance (owner). The CPU boost helper only acts on the X910 (`gts9uwifi`), and the S9+ kernel has no boost frequencies, so Power Saver never changed boost on the S9+, on Ubuntu either |
| Showing battery when shutdown | ❌ | ❌ | When its plugged in and shut down, it boots up instead of showing battery information |

## Sensors and other hardware

| Component | Ubuntu | Fedora | Notes |
| --- | --- | --- | --- |
| Accelerometer | ✅ | ✅ | Through the ADSP sensor stack. Noise at rest ±0.02 m/s² (the Sensors page averages 0.5 s)<br>**Fedora:** Rotation works (owner, 2026-12-02) |
| Gyroscope | ⏸ | 🟡 | Deferred by the owner. libssc has a gyroscope class but its `ssccli` and iio-sensor-proxy do not expose it; needs a package rebuild<br>**Fedora:** `ssccli --sensor gyroscope` reads it; iio-sensor-proxy still does not expose it |
| Compass | ✅ | ✅ | Owner: "works better" on `798afba`. Heading from the SSC rotation vector, averaged over 0.5 s; ±0.05° at rest, settles briefly after movement. On Galaxy Companion's Sensors page<br>**Fedora:** `ssccli` heading readings; Galaxy Companion's Sensors page not checked |
| Magnetometer | ✅ | ✅ | X/Y/Z in µT through the SSC (about 100 µT at rest near the desk); on the Sensors page<br>**Fedora:** `ssccli` X/Y/Z readings |
| Ambient light | ❌ | ✅ | The S9+ SSC has the `auto_brightness` stream (CAPELLA VEML3328) and accepts the enable request, but delivers **no samples**, even with the sensor covered and uncovered (owner, 2026-11-15). libssc selects that stream only on the X910. Next: capture what One UI's sensor HAL sends at start-up (needs an Android session)<br>**Fedora:** Follows the room's light (owner, 2026-12-02); new on Fedora |
| Proximity | ❔ | ❔ | Not known whether the S9+'s SSC firmware instantiates one (the X910's does not)<br>**Fedora:** `ssccli`: unable to initialize (UNKNOWN), as expected if the SSC has none |
| Front camera (HI1337, 0x21) | 🟡 | ✅ | Live picture in GNOME Camera and Firefox. Some noise and edge distortion; the first open once showed a dark frozen frame<br>**Fedora:** The same picture as on Ubuntu (owner, 2026-12-02). Since libcamera gts9p3 (2026-12-06): proper blacks and contrast, One UI's colour matrix, corner shading correction, and bounded white balance, so a scene of one colour no longer turns cyan. Since gts9p6 (2026-12-06): straightened edges (front and ultra-wide), noise reduction that also hides stuck pixels, highlights that fade to white instead of green, quicker exposure; named GTS9P in apps. Good enough (owner, 2026-12-06) |
| Rear main camera (HI1337 + DW9808 focus) | 🟡 | ✅ | Live and sharp once focused. Noise and some coloured pixels<br>**Fedora:** The same as on Ubuntu (owner, 2026-12-02). Since libcamera gts9p3 (2026-12-06): colours, contrast and corners as the front; focus holds after it locks instead of re-checking every 1.5 s. Since gts9p6 (2026-12-06): straightened edges (front and ultra-wide), noise reduction that also hides stuck pixels, highlights that fade to white instead of green, quicker exposure; named GTS9P in apps. Good enough (owner, 2026-12-06); focus scans twice as often, waits for steady exposure, and locks in a dim room (4 of 4 tries) |
| Rear ultra-wide camera (HI847) | 🟡 | ✅ | Live; as the front, with more edge distortion<br>**Fedora:** The same as on Ubuntu (owner, 2026-12-02). Since libcamera gts9p3 (2026-12-06): colours, contrast and corners as the front. Since gts9p6 (2026-12-06): straightened edges (front and ultra-wide), noise reduction that also hides stuck pixels, highlights that fade to white instead of green, quicker exposure; named GTS9P in apps. Good enough (owner, 2026-12-06) |
| Flashlight | ✅ | ✅ | Confirmed by the owner ("works perfectly")<br>**Fedora:** The Quick Settings tile works (owner, 2026-12-03) |
| NPU, Gunyah VMs | ❔ | ❔ |  |
| Hardware safety (thermal throttling, water in port detection) | ❔ | ❔ |  |

## Procrastination list

- Cameras **B, autofocus**: stop the continuous AF's periodic probes once
  it has locked, and refocus only on scene changes. Needs a rebuild of the
  patched libcamera soft IPA.
- Cameras **C, image tuning**: S9+ colour tuning (blue cast, faded colour)
  in the soft-ISP tuning files, adjusted over a few rounds of the owner's
  photos. Noise and lens distortion are largely beyond what the soft ISP
  can do.
- Wi-Fi: latency with power save on both ends (wifi.md, Open items).
- Apple Magic Keyboard over USB.
- USB devices reconnecting a few times on plug-in.
- Short charging-icon blinks on the 15 W adapter.
- `regulatory.db` (`wireless-regdb`) in the image itself. The owner
  installed it with apt.
- Double-tap to wake (FTS1BA90A low-power gesture mode).
- Media playback with the screen off.
