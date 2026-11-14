# Port plan: Tab S9+ Wi-Fi

The plan has milestones, and each one ends with something the owner checks on
the tablet. Work for the next milestone that needs no hardware continues
while a test is pending.

## Principles

- **One tree, two boards.** Common SM8550/Samsung parts move into a shared
  include. `sm8550-samsung-gts9uwifi.dts` keeps producing the same DTB for the
  Ultra (ABL is sensitive to DTB layout, see `docs/development-notes.md`).
  The S9+ gets `sm8550-samsung-gts9pwifi.dts`.
- **The device is a build parameter**, not a rename. Scripts take
  `DEVICE=gts9uwifi|gts9pwifi` and default to the Ultra.
- **Same boot chain as the Ultra:** appended DTB, non-table `dtbo`, empty
  `flags=2` vbmeta, legacy-LZ4 `init_boot`. The S9+ PIT, partition sizes and
  carveouts are identical (hardware-delta.md).
- **Smallest viable first boot.** Start with no native display and no
  touch/pen/cameras: ABL's preserved splash framebuffer and a USB network
  gadget. Add hardware one milestone at a time.

## Milestones

### M0: preparation (owner, on Android)

1. Run `scripts/gts9p/collect-device-info.sh` (read-only, see
   device-info.md). This gives the board revision, the live device tree, the
   partition sizes, the firmware the tablet actually runs, and a private
   backup of EFS/persist/param.
2. Back up anything wanted from Android. Flashing the disabled vbmeta makes
   Android require **Format Data** (documented on the Ultra).

### M1: TWRP and vbmeta (owner, Download Mode)

Flash `twrp-gts9p-V2.tar` and `vbmeta-disabled-gts9p.tar` with Odin or
Heimdall, and boot straight into TWRP. Confirm that TWRP's touch and ADB
work, and pull `/proc/last_kmsg`. See flashing.md.

### M2: first Linux boot (RAM only, no install)

A boot set (boot/init_boot/vendor_boot/dtbo) whose initramfs never mounts a
root filesystem. It shows the console on the ABL framebuffer and exposes a
USB network gadget and SSH/telnet from the initramfs. Saved Android boot
images make reverting a TWRP restore. This proves that the S9+ ABL accepts
the mainline DTB, and that UFS, USB, PMIC and clocks come up.

### M3: Ubuntu installed, dual boot

Split `userdata` with the S9+ variant of the split ZIP, then install the
rootfs to `linuxroot`. Validate the boot, ssh over USB, the ext4 root and the
Dualboot switch back to One UI.

Status: M2 passed (runs 1 and 2). The M3 build exists: the X910 v2.0.0
rootfs patched for the S9+ plus S9+ installers (install.md). It has not
been installed yet. Until Galaxy Companion has an S9+ profile, the switch
back is a TWRP boot-set flash.

### M4: display and Wi-Fi

- The AMSA24VU05 panel: **works** after the cold-boot platform cycle
  (diagnostic run 2). Brightness control is still to be checked under Ubuntu.
- Wi-Fi/BT: `qcom,wcn6855-pmu`, ath11k (WCN6855 hw2.1), hci_qca
  `qcom,wcn6855-bt`. Firmware is staged from the tablet's own vendor files.

### M5: input

- The touchscreen (STM FTS1BA90A at 0x49): evaluate the 2026 `stmfts` FTS5
  series against the chip; otherwise write a minimal mainline-style driver
  following Samsung's protocol.
- S Pen (W90xx, same driver), keyboard cover (STM32 pogo, no booster on the
  S9+), buttons and lid.

### M6: power and audio

Battery/charger data (4400 mV float, S9+ fuel-gauge tables), suspend/resume,
the four CS35L45 speakers (UCM and topology under an S9+ name), microphones,
and ADSP/sensor firmware from the S9+.

### M7: remaining hardware

USB-C DisplayPort, motion and light sensors, vibrator, GPU checks, then
cameras (one front camera, rear reset GPIO119), fingerprint (EL7xx geometry
for the S9+), and NPU.

### M8: packaging and release

Device packages and installer ZIPs named for gts9p. Galaxy Companion gets a
device profile (in its own repository). Updates must work for existing
installs, and the hardware-status page records evidence from this tablet.

## What the owner will be asked for

Each request lists exact commands, expected output and how to recover:

| When | Request |
|---|---|
| now | run `collect-device-info.sh`, share `info/` (never `backup/`) |
| M1 | flash TWRP + vbmeta, report TWRP touch/ADB, pull `last_kmsg` |
| M2 onwards | flash a test boot set from TWRP, report what the screen shows, pull logs |
