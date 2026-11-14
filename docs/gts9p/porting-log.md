# Tab S9+ porting log

Chronological record. Each entry separates measured facts from hypotheses,
following `AGENTS.md`.

## 2026-11-13: baseline and stock analysis

Inputs supplied by the owner:

- Tablet: SM-X810, One UI 7 / Android 15, kernel 5.15.153, bootloader
  unlocked, Magisk root, no TWRP installed yet.
- Firmware `X810XXS6EZI2` (One UI 8 / Android 16, `OS16`). This is **newer**
  than the tablet's. It is used only as a data source and must not be flashed.
- `TWRP-gts9p-V2.img`, the Ultra release ZIP v2.0.0, the postmarketOS
  reference repository, and the `android_kernel_samsung_sm8550-q5q` GKI tree.
  That tree has no vendor display or touch drivers.

Facts (from the firmware, not from the tablet):

- Same PIT layout and partition sizes as the X910, and identical reserved
  memory and splash region.
- Board overlays exist for board-ids 00, 02 and 04 (`GTS9PWIFI PROJECT`).
- Differences: AMSA24VU05 2800×1752 panel (same ANA38407 DDIC and GPIOs), STM
  FTS1BA90A touchscreen at 0x49, QCA6490 (WCN6855 family) Wi-Fi/BT instead
  of WCN7850, no keyboard booster, 4400 mV float voltage, one front camera.
  Details are in hardware-delta.md.
- The panel's complete Samsung command data ships as
  `vendor/firmware/GTS9P_ANA38407_AMSA24VU05.dat`, so no kernel source
  download is needed for the panel.
- Mainline v7.2.9 has `pwrseq-qcom-wcn` with WCN6855, ath11k WCN6855 hw2.0
  and hw2.1, and hci_qca WCN6855. It has no FTS5/FTS1BA90A touch support. The
  `stmfts` FTS5 series (LKML, 2026-03, v2 WIP) targets the Pixel 3.

Prepared, not flashed: `twrp-gts9p-V2.tar` and `vbmeta-disabled-gts9p.tar`
(hashes in flashing.md).

Blocked on the tablet: board revision, live FDT and installed firmware
versions, via `scripts/gts9p/collect-device-info.sh`.
