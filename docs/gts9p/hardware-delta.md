# Galaxy Tab S9+ Wi-Fi (SM-X810) versus Tab S9 Ultra Wi-Fi (SM-X910)

What differs between the S9+ and the tablet this port was built for, and what
that means for each component. Everything in the evidence column comes from
the stock firmware `X810XXS6EZI2` (One UI 8, Android 16, 2026-09 patch).
Nothing in this file has been tested on S9+ hardware yet.

How the evidence was produced:
`scripts/gts9p/extract-stock-firmware.sh` unpacks the firmware. The base SoC
DTB (`Kalama v2`) is merged with each S9+ board overlay through `fdtoverlay`.
The merged tree is then flattened with `scripts/gts9p/fdt-flat.py` and diffed
against the same merge of a stock Ultra overlay. The Ultra overlay is the
`SM-X916B` board-id 03 one, from the `android_device_samsung_gts9u` TWRP tree.
The stock X910 Wi-Fi overlay is not in this workspace. The 5G Ultra differs
from it only in cellular and RF parts, so those parts were left out of the
comparison.

## Identity

| | Ultra (X910) | S9+ (X810) |
|---|---|---|
| Samsung project | `GTS9UWIFI` | `GTS9PWIFI` |
| SoC | SM8550 (Kalama v2) | same |
| `qcom,msm-id` | `0x218 0x20000 0x207 0x20000 0x207 0x10000 0x218 0x10000` | same |
| `qcom,board-id` | `<0x10008 0x03>` (mainline DTS) | stock: `<0x10008 0x00>`, `0x02`, `0x04` (hw_rev 0–1, 2–3, 4–0x20) |
| Partition table | userdata = 34, `vbmeta` on a separate LUN | **identical**. PIT `GTS9PWIFI_EUR_OPEN.pit`: same numbers and sizes for boot / init_boot / vendor_boot / dtbo / vbmeta / userdata |
| Boot image sizes | boot 96 MiB, init_boot 8 MiB, vendor_boot 96 MiB, dtbo 16 MiB, vbmeta 128 KiB | **identical** |
| Boot header | v4, kernel in `boot`, ramdisk in `init_boot`, DTB in `vendor_boot` | **identical** (stock vendor_boot carries 4 SoC DTBs, cmdline matches) |
| Reserved memory | Samsung carveouts listed in the mainline DTS | **identical**: every `/reserved-memory` node matches, including `splash_region` at `0xb8000000`/`0x2b00000` |

The board-id the ABL compares against depends on the board revision of each
unit. The mainline DTS has to name the S9+ revision. The owner's tablet will
report it in `/proc/device-tree/model` (see `docs/gts9p/device-info.md`).

## Component by component

Legend: **same**: the Ultra's mainline description and driver should apply
unchanged. **adapt**: same driver with different data. **new**: needs code
that this port does not have.

| Component | Ultra | S9+ evidence | Verdict |
|---|---|---|---|
| Display panel | ANA38407 DDIC, AMSA46AS02, 2960×1848, DSC 2×1480×77 | ANA38407 DDIC, **AMSA24VU05**, **2800×1752**, DSC 2×1400×73, 4 lanes, cmd mode, 267×167 mm. Reset GPIO125, TE GPIO86, tcon-rdy GPIO88, ESD GPIO186 (the same pins as the Ultra). Init commands in `vendor/firmware/GTS9P_ANA38407_AMSA24VU05.dat` | **adapt**: new modes, DSC config and init sequence in the existing `panel-samsung-ana38407.c` |
| Touchscreen | Goodix GT9916 @ i2c `0xa90000` 0x5d | **STM FTS1BA90A** @ same bus `0xa90000`, addr **0x49**. IRQ GPIO25, supplies L12B (io) and L14B (avdd), 1752×2800, firmware `tsp_stm/fts1ba90a_gts9p.bin` | **new**: no mainline driver. Candidates: the `stmfts` FTS5 series (LKML 2026-03, Pixel 3) or a port of Samsung's driver |
| S Pen digitizer | Wacom W90xx @ `0xa8c000` 0x56 | same bus, address and GPIOs. Firmware `wez01_gts9p.bin` | **same** (firmware name differs) |
| Keyboard cover (pogo) | STM32 @ `0x89c000` 0x2a + MAX77816 `kbd_boost` @ `0x990000` | STM32 identical, but **no `kbd_boost`** node. Supported covers EF-DX815/810/825/820 | **adapt**: the S9+ driver path must not require the booster |
| Speakers | 4 × CS35L45 @ `0x998000` 0x30–0x33, reset GPIO42 | **identical** addresses, suffixes and reset | **same** (UCM/topology need S9+ names) |
| Charger / fuel gauge / USB-PD | SM5714 @ `0x9a0000`/`0x9a4000`, SM5440 direct charger | **identical** chips and addresses | **adapt**: float voltage **4400 mV** (Ultra 4440). Fuel-gauge battery tables differ |
| USB-C DP redriver | PS5169 @ `0x890000` 0x28 | identical register values. AUX switch GPIO180/183 identical | **same** |
| Display boost | MAX77816 `display_boost` @ `0x988000` 0x18 | identical | **same** |
| Wi-Fi | **WCN7850** (ath12k, PCI `17cb:1107`) | **QCA6490** (`qcom,cnss-qca6490`, PCIe0) = WCN6855 family, ath11k PCI `17cb:1103`. WLAN_EN GPIO80, BT_EN GPIO81, same supply rails with different voltages. Firmware `vendor/firmware/qca6490/{amss20.bin,m3.bin,bdwlan.elf*,regdb.bin}` | **adapt**: `qcom,wcn6855-pmu` + ath11k instead of `qcom,wcn7850-pmu` + ath12k. Both are mainline |
| Bluetooth | WCN7850 UART (`hmtbtfw20.tlv`) | QCA6490 UART. Firmware `hpbtfw21.tlv`, `hpnv21*.b*` | **adapt**: `qcom,wcn6855-bt` in hci_qca (mainline) |
| Hall / cover | GPIO107 | `hall_ic` node identical | **same** |
| Vibrator | GPIO18 | `dc_vibrator` identical | **same** |
| Fingerprint | EgisTec EL721 UDFPS | `etspi,el7xx` node present, `support-optical-fingerprint` on the panel | **adapt later**: geometry and calibration differ |
| Grip (SAR) sensors | a96t396 main/sub/wifi | main + wifi only | not used by this port |
| Cameras | rear 13 MP + 8 MP UW, front 12 MP + 12 MP UW | the same sensors (HI1337 rear, HI847 UW, HI1337 front) in slots 0/2/1+12 with identical wiring. **One** front camera (no `cam-sensor8`/`eeprom8`/`eeprom51`). Extra MCLK0/3/5 pinctrl. (An earlier "rear reset to GPIO119" note was wrong: the sensor nodes show no such change.) | **adapt**: the X910 nodes minus the front ultra-wide |
| Sensors (SSC) | ADSP sensors with registry from vendor | S9+ `vendor/etc/sensors` and S9+ `adsp*` in NON-HLOS | **adapt**: stage the S9+ files |
| Audio DSP firmware | X910 ADSP | S9+ ADSP in NON-HLOS.bin | **adapt**: stage S9+ firmware |

Fixed GPIO regulators match: pogo VDDO GPIO10, speaker GPIO19 and
`panel_ldo_en` GPIO187 are the same on both boards. The TLMM pin
configurations match for everything except the cameras, the touch IRQ group
and the panel group names.

## What this means for the port

1. **The boot chain should carry over unchanged.** It uses the same partitions,
   sizes, header version, memory carveouts and splash region. The S9+ DTB only
   needs the right `qcom,board-id` second cell.
2. **First boot needs no new drivers.** UFS, USB, PMIC, buttons, cover and
   the ABL framebuffer are the same hardware.
3. **Three real gaps:** the panel data (mechanical work), the Wi-Fi/BT family
   (mainline already supports it) and the touchscreen (needs a driver).

## Battery

Stock `sec-battery` reports a full capacity of 9800 mAh on both units, and
4400 mV float on the S9+. The S9+ fuel gauge `battery_type` is
`0x1130 0x4a59`: 4400 mV, Q-max `0x4a59`. The `simple-battery` node takes the
4400 mV float voltage.

## Notes for later cleanup (both boards)

- **`display_avdd` on TLMM GPIO202.** In the stock X810 *and* X910 trees,
  GPIO202 is `ldo_en` of the a96t396 grip sensor. The panel's 5.5 V AVDD is
  `display_gpio_regulator@1` (`display_panel_avdd`), driven by **PM8550
  GPIO11** and left on by the bootloader (`regulator-boot-on`). The X910
  DTS's `display_avdd` therefore switches the grip-sensor LDO. That is
  harmless, and the X910 display works with it because the real AVDD is
  already on. Correcting it changes the X910 DTB, which ABL is sensitive to,
  so this is recorded rather than changed.
