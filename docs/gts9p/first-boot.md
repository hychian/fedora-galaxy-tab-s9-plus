# First S9+ boot: the RAM-only diagnostic (M2)

## What it is

A kernel and initramfs that boot on the tablet **without touching any
storage**. They don't mount, write or format a filesystem. They answer
three questions:

1. Does Samsung's bootloader (ABL) on the X810 accept the mainline kernel and
   the `gts9pwifi` device tree?
2. Do the basic SoC blocks come up: UFS, USB, PMIC, display?
3. Can we reach the tablet: a serial shell and a network link over USB?

Built by `scripts/gts9p/build-diag-bundle.sh` from:

- the port's kernel, built by `scripts/build-mainline-kernel.sh`, which now
  also emits `sm8550-samsung-gts9pwifi.dtb`;
- the Ubuntu `busybox-static` arm64 package, verified against the signed
  resolute `Packages` index;
- `scripts/gts9p/diag-initramfs/init`.

The kernel command line is verbose and has no `root=`. It sets `panic=0`, so
a crash stays on screen instead of reboot-looping.

## Prerequisites

1. `collect-device-info.sh` has run and its backup is safe (device-info.md).
2. Android data is backed up. Flashing the disabled vbmeta makes One UI
   require Format Data.
3. TWRP and the disabled vbmeta are flashed (flashing.md), and TWRP works
   with ADB.

## Procedure (do not run until asked)

From the PC, with the tablet in TWRP and connected by USB:

```sh
cd ~/Code/port/ubuntu-galaxy-tab-s9-ultra
# 1. Save One UI's boot set (needed to go back; the flash step refuses without it)
scripts/gts9p/twrp-boot-set.sh backup ~/Code/port/android-boot-set
# 2. Write the diagnostic set (verified by read-back)
ANDROID_BACKUP_DIR=~/Code/port/android-boot-set \
  scripts/gts9p/twrp-boot-set.sh flash ~/Code/port/work/build/out/gts9p-diag
# 3. Reboot to system from TWRP
adb reboot
```

## What to look for

- **Screen.** First the Samsung logo and the unlocked-bootloader warning.
  After that, either kernel messages and `gts9p-diag:` lines on the panel
  (the panel driver works), or the logo stays (the display isn't up yet; the
  test still continues over USB).
- **PC.** Within about a minute, `ip link` should show a new USB network
  interface, and a serial device `/dev/ttyACM0` should appear. Then:

  ```sh
  sudo ip addr add 172.16.42.2/24 dev <the new usbX/enpXXX interface>
  sudo ip link set <iface> up
  telnet 172.16.42.1        # or: busybox microcom /dev/ttyACM0
  cat /diag/report.txt
  ```

## Getting back

Hold **Power + Volume Down** until the screen goes dark (forced restart).
Immediately switch to **Power + Volume Up** to enter TWRP. Then:

```sh
scripts/gts9p/twrp-boot-set.sh last-kmsg ~/Code/port/diag-logs/run1
ANDROID_BACKUP_DIR=~/Code/port/android-boot-set \
  scripts/gts9p/twrp-boot-set.sh flash ~/Code/port/android-boot-set
```

`last_kmsg` holds the ABL's log of the failed or successful attempt, and the
kernel log if Linux got far enough. On the X910 this was the decisive
evidence for every boot problem.

## Possible outcomes and what each means

| Observed | Meaning | Next |
|---|---|---|
| Straight back to the logo, or Odin / Download Mode | ABL rejected the boot set | last_kmsg `[ ABL ]` lines name the reason |
| Linux text, then a reset after a few seconds | SoC firmware fault (on the X910: carveouts, NoC error) | last_kmsg + kernel log |
| Black or logo screen, but USB network appears | boots; display needs work | read report.txt over telnet |
| `gts9p-diag:` lines on screen and USB works | M2 passed | M3 (Ubuntu install) |

## Run 1 (2026-11-13) and the panel follow-up

Run 1 matched the third row: black screen, working USB network. Details are
in porting-log.md. The follow-up test is a platform suspend cycle, run from
the USB shell, because that is what revives the X910 panel after a cold boot:

```sh
dmesg | grep -iE 'ana38407|dsi|dpu'
echo 0 > /sys/module/suspend/parameters/pm_test_delay
echo platform > /sys/power/pm_test
echo mem > /sys/power/state
echo none > /sys/power/pm_test
dmesg | grep -i 'ana38407 panel id'
```

Bundles built after run 1 carry this as `/diag/panel-recover.sh`.
