# TWRP and vbmeta for the S9+

## The files

Both are Odin tars that go in the **AP** slot. They are built in the
workspace's `flash/` folder:

| File | Contents | SHA-256 |
|---|---|---|
| `twrp-gts9p-V2.tar` | `recovery.img` = `TWRP-gts9p-V2.img` (rainbowdashh, built from `android_device_samsung_gts9p`) | `d61d9a89eb47210e955dd86b560f687005111e6b35fb9d2fe09ea8e05ca26711` |
| `vbmeta-disabled-gts9p.tar` | `vbmeta.img`: empty, `flags=2`, made with `avbtool make_vbmeta_image --flags 2 --padding_size 4096` | `159989814a741ee2906c7c2bcd50fa3702a6b4d21e1fdafc5a7f4cbea8e8d5c8` |

The vbmeta is the same kind the Ultra port documents as working: the ABL logs
`AUTHENTICATE fail but allow Vbmeta binary` on an unlocked bootloader.
Patching Samsung's signed vbmeta does **not** work on these ABLs.

To regenerate both:

```sh
avbtool make_vbmeta_image --flags 2 --padding_size 4096 --output vbmeta.img
tar -H ustar -cf vbmeta-disabled-gts9p.tar vbmeta.img
cp TWRP-gts9p-V2.img recovery.img
tar -H ustar -cf twrp-gts9p-V2.tar recovery.img
```

## Consequences, in advance

- **Changing vbmeta makes One UI unable to decrypt `/data`.** It asks for
  recovery, and the only way forward is **Format Data**. Back up everything
  from Android first. The dual-boot split recreates `userdata` anyway.
- Do **not** flash the downloaded One UI 8 firmware (`X810XXS6EZI2`). It is
  used here only as a source of data. One UI 8 removes the OEM-unlocking
  switch.
- After flashing TWRP, boot **straight into recovery**. If One UI boots
  first, it restores the stock recovery.

## Procedure (for M1; do not run until asked)

1. Run `collect-device-info.sh` first (device-info.md) and keep its backup.
2. Download Mode: power off, then hold Volume Up + Volume Down and plug in
   USB. Press Volume Up to continue.
3. Flash `twrp-gts9p-V2.tar` in AP. Then return to Download Mode and flash
   `vbmeta-disabled-gts9p.tar` in AP. Disable auto-reboot in Odin, or use
   `heimdall flash --RECOVERY recovery.img` / `--VBMETA vbmeta.img` on Linux.
4. Leave Download Mode with Volume Down + Power until the screen goes dark,
   then immediately Volume Up + Power to land in TWRP.
