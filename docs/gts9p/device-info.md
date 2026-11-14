# Collecting facts from the tablet (read-only)

`scripts/gts9p/collect-device-info.sh` runs on the PC and reads the tablet
over ADB while One UI is running with Magisk root. Nothing on the tablet is
changed except a temporary folder under `/data/local/tmp`, which is removed
at the end. It does not reboot the tablet.

## Before running

1. On the tablet: Settings → Developer options → **USB debugging** on.
2. Connect USB and accept the "Allow USB debugging" prompt.
3. On the PC, `adb devices` must list the tablet as `device`.
4. When the script starts, Magisk asks to grant root to **Shell**: allow it.

## Run

```sh
cd ~/Code/port/ubuntu-galaxy-tab-s9-ultra
scripts/gts9p/collect-device-info.sh ~/Code/port/device-info
```

It takes a minute or two, mostly copying the backup images.

## What it produces

`device-info/info/` is the hardware data the port needs. Serial numbers and
MAC addresses are filtered out of it:

| File | Why |
|---|---|
| `dt-model.txt`, `dt-board-id.txt` | board revision: the ABL matches the DTB on it |
| `live-fdt.dts` | the exact device tree One UI booted with (stock overlay applied) |
| `cmdline.txt`, `bootconfig.txt` | panel ID, boot parameters |
| `partition-sizes.txt`, `by-name.txt` | confirms the installer's size and read-only checks |
| `dmesg.txt`, `last_kmsg.txt` | touch/panel/Wi-Fi probe details and the ABL log of a good boot |
| `i2c-devices.txt`, `pci-devices.txt`, `lsmod.txt` | what is actually present |
| `firmware/` | Wi-Fi, BT, touch, pen, panel data, ADSP/CDSP and sensor files of the installed One UI 7 |

`device-info/backup/` is **private**: efs, sec_efs, persist, param,
modemst1/2, fsg, steady, vbmeta and the current boot images. These partitions
cannot be downloaded again. They identify this tablet, so keep them on your
own disk and do not share them. The port never reads them. They exist only
to restore the tablet if something ever goes wrong.
