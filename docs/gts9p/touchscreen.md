# S9+ touchscreen: STM FTS1BA90A

The Galaxy Tab S9+ (SM-X810) touch controller is an STMicroelectronics
FTS1BA90A at I²C `0xa90000` (`i2c4`), address `0x49`. It has IRQ GPIO25
(level low), io L12B 1.8 V and analogue L14B. Module `ST27001600L1`; firmware
`0x0016` on the owner's unit, booted from the chip's own flash. Linux never
writes firmware to it.

## Why a new driver

Mainline `stmfts` speaks the FTS4 protocol (Samsung TM2 boards). The
2026 "Input: support for STM FTS5" series (David Heidelberg, v8 of
2026-09-25, Pixel 3 and Xiaomi Mi 8) adds FTS5. Samsung drives this chip
with a third host protocol: the same reset and scan-mode commands as FTS5,
but Samsung's own 16-byte event format and different read commands. So
`kernel/drivers/stm_fts1ba90a.c` is a small dedicated driver.

## Where the protocol comes from

The shipped stock module `vendor_dlkm/lib/modules/stm_ts_fts1b90a.ko`
(X810, not stripped) was disassembled with `llvm-objdump -dr`. Functions
read: `fts_systemreset`, `fts_wait_for_ready`, `fts_read_chip_id`,
`fts_reinit`, `fts_set_scanmode` and `fts_interrupt_handler`.

| Operation | Bytes | Stock function |
|---|---|---|
| System reset | write `FA 20 00 00 24 81` (HW register 0x20000024 = 0x81) | `fts_systemreset` |
| Wait for ready | read cmd `0x60`, 16 bytes; ready when `ev[0] & 0x3c == 0x08` and `ev[1] == 0`; `0xf3` = error; every 20 ms, 151 tries | `fts_wait_for_ready` |
| Chip id | read cmd `0x22`, 5 bytes | `fts_read_chip_id` |
| Clear event stack | write `62` | `fts_reinit` (`fts_command(0x62)`) |
| Scan on | write `A0 00 <mode>` | `fts_set_scanmode` |
| First event | read cmd `0x60`, 16 bytes | `fts_interrupt_handler` |
| Remaining events | count = `ev[7] & 0x3f` (max 31), read cmd `0x61`, count × 16 bytes | `fts_interrupt_handler` |

The stock reset path retries up to three times. The stock scan mode comes
from driver state that could not be resolved statically. The driver uses
`0x01` (mutual multi-touch), the value the FTS5 series settled on after
`0xff` broke the Mi 8.

Coordinate event (`ev[0] & 3 == 0`), Samsung's common `sec_ts` layout:

| Byte | Content |
|---|---|
| 0 | bits 1:0 event id, bits 5:2 touch id (< 10), bits 7:6 action (1 press, 2 move, 3 release) |
| 1, 2, 3 | X = `ev[1] << 4 \| ev[3] >> 4`, Y = `ev[2] << 4 \| ev[3] & 0xf` |
| 4, 5 | major, minor |
| 6 | bits 5:0 z, bits 7:6 touch type bits 3:2 |
| 7 | bits 5:0 remaining events, bits 7:6 touch type bits 1:0 (5 = palm) |

Coordinates are native portrait, 1752 × 2800 (stock `sec,max_coords`). The
DTS applies the X910 GT9916's transform (same bus and IRQ):
`touchscreen-inverted-x` and `touchscreen-swapped-x-y`. This is the first
thing to check on the tablet.

## Not done

Samsung's extras (FOD, cover/charger/noise modes, grip zones, sponge
low-power gestures, calibration and factory tests) and suspend/resume
low-power mode.
