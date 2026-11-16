# Wi-Fi on the S9+ (QCA6490 / WCN6855, ath11k)

This is the reference for how S9+ Wi-Fi was made to work. It covers what
ships and why, how the fix was found, and the tools and methods to redo or
extend the work. The day-by-day record is in [porting-log.md](porting-log.md)
(entries of 2026-11-13 to 2026-11-15). This page is the condensed version.

**State (2026-11-15, confirmed by the owner on update `00b6910`):**
- Both bands work.
- 5 GHz receives at −35 dBm, the same as the owner's laptop next to it.
- 5 GHz link rates are 960/1200 Mbit/s: HE-MCS 9/11, 2×2, 80 MHz.
- The owner reports that 5 GHz "works just as well as it does on One UI".

| | Before (reference BDF, HSP.1.1-03125) | Now |
|---|---|---|
| 5 GHz signal | −85 to −89 dBm | −35 dBm |
| 5 GHz link (rx/tx) | MCS 0-2 | HE-MCS 9 / 11, 2×2, 80 MHz |
| 5 GHz TCP to a Wi-Fi laptop | 16-30 Mbit/s | 110-270 down, 40-60 up (latency-bound, see Open items) |
| 2.4 GHz TCP | 91 down / 22 up | 88 down / 60 up |

## 1. What ships

| File in the image | What it is |
|---|---|
| `/usr/lib/firmware/ath11k/WCN6855/hw2.{0,1}/amss.bin`, `m3.bin` | linux-firmware **`hw2.0/nfa765`**: `WLAN.HSP.1.1-04866.5-QCAHSPSWPL_V1_V2_SILICONZ_IOE-1`, commit `b56c03b6` (2026-03-25), pinned by hash in `scripts/gts9p/fetch-wcn6855-firmware.sh` |
| `.../regdb.bin`, `Notice.txt` | linux-firmware tag 20261019, `hw2.0` |
| `.../board-2.bin` | **One entry**, under this unit's board name, holding the **gts9p BDF**: Samsung's `bdwlang.elf` with the reference 5 GHz front-end field and byte `0xcc77 = 0` (see 2). Built by `gts9p_bdf()` in `scripts/gts9p/patch-release-rootfs.py` |
| `.../board.bin` | Samsung's unmodified `bdwlang.elf`. Unused, because ath11k prefers board-2.bin |
| `/usr/lib/firmware/gts9p-wlan-samsung/...` | Samsung's HSP.2.0 set, for `gts9p-wlan-samsung-dump` and for experiments only |

No calibration data enters the repository. The build derives the BDF from
two inputs:
- the tablet's own `vendor-firmware.tar` (`device-info/info/firmware/`);
- the pinned upstream `board-2.bin` entry for this board name.

`gts9p_bdf()` refuses to build if either input does not have the expected
layout, or if the reference field's byte `0xcc77` is not `0x6f`.

The board name ath11k looks up (chip 0x12, board id 0xff):

```
bus=pci,vendor=17cb,device=1103,subsystem-vendor=17cb,subsystem-device=0108,qmi-chip-id=18,qmi-board-id=255
```

## 2. The fix in detail

### The BDF format

A QCA6490 BDF (Samsung's `bdwlang.elf`, or an entry in upstream
`board-2.bin`):
- It is a 32-bit ARM ELF with one `.data` segment, the payload: file offset
  0x400, 0xE344 bytes. All offsets below are payload offsets.
- Payload header: `01000404`, then magic `7f123456` at 0x10.
- Checksum: the u16 at 0x0A, chosen so that the XOR of all u16 words of the
  payload is 0xFFFF. It is the only checksum. Across 48 upstream BDFs, only
  0x0A/0x0B behave like one.

### The 5 GHz front-end field: 0xcc67, 24 bytes

| | 0xcc67 | 0xcc6e | 0xcc72 | 0xcc74-0xcc78 | 0xcc7a | 0xcc7e |
|---|---|---|---|---|---|---|
| Reference | 00 | 10 | 00 | `77 80 00 6f 01` | b6 | 00 |
| Samsung | 01 | 00 | 01 | `00 00 00 00 00` | 36 | 0a |

- **Samsung's version** switches on an external 5 GHz front-end path. It
  receives very well, but under ath11k its transmit fails with any firmware:
  most data frames are never ACKed, the WPA handshake times out and DHCP
  fails. Only management frames get through, because of their 15 retries.
  Stock One UI, with the same firmware and BDF, transmits fine. The missing
  host-side piece was not found (see 5).
- **The reference version** transmits. In the reference BDF its 5 GHz receive
  is weak.
- **Byte 0xcc77** in the reference version, `0x6f` → `0x00`, alone gives
  Samsung-level receive. The other 8 differing bytes alone change nothing.
  0xcc77 is most likely a receive-gain or LNA-bypass threshold.

The gts9p BDF is therefore:
- Samsung's `bdwlang.elf`, which keeps Samsung's 2.4 GHz and everything else;
- plus the reference bytes at 0xcc67..0xcc7e;
- plus 0xcc77 = 0x00, and the checksum fixed.

With `tools/gts9p/wifi/bdf.py`:

```sh
bdf.py extract board-2.bin "<board name>" ref.elf
bdf.py splice bdwlang.elf ref.elf step1.elf 0xcc67:24
bdf.py setbyte step1.elf gts9p.elf 0xcc77=0
bdf.py board2 "<board name>" gts9p.elf board-2.bin
```

### Why this firmware

- **HSP.1.1-03125** (the earlier linux-firmware default) crashes into RDDM
  0.35 s after `fw_version` on Samsung's BDF. It also crashes on *any*
  edited BDF, even a 3-byte splice that matches other valid upstream files.
- **HSP.1.1-04866.5** (`nfa765`) accepts Samsung's BDF and spliced BDFs.
  That made both the bisection and the fix possible.
- **Samsung's own HSP.2.0.c11-00358** crashes under ath11k on
  `WMI_VDEV_SET_WMM_PARAMS` (see 4).

## 3. If this needs redoing

**The firmware is updated** (new linux-firmware nfa765 or main build):
1. Fetch it into a directory on the tablet.
2. Test it at runtime with `bdf-test.sh` and `FWSRC=` (see 6), together with
   the current gts9p `board-2.bin`.
3. Check: no crash; the 5 GHz scan near −35 dBm; then `band-test.sh` with
   `tx failed` a few percent at most; then iperf3.
4. Pin the new commit and hashes in `fetch-wcn6855-firmware.sh`.

**The tablet's `bdwlang.elf` changes** (a new One UI release):
- `gts9p_bdf()` checks the layout but not that the field still sits at
  0xcc67.
- Diff old against new with `bdf.py regions`. If the front-end bytes moved
  or changed, find the field again with the bisection in step 3 of the
  recipe below.

**Another unit or model with a QCA6490/WCN6855 and an external FEM:**
1. Get ath11k up with the reference entry first. That needs the power-up
   (`xo-clk-gpios`, PCIe Gen2 cap, see development-notes) and the board name
   from ath11k's log.
2. Try the vendor BDF on a tolerant firmware (04866.5 or newer). If it
   receives well but does not transmit on 5 GHz, it is this same problem.
3. Find the front-end field with `bdf-bisect.py`. Base = reference, donor =
   vendor BDF, metric = 5 GHz scan RSSI. Expect one region. For the S9+ it
   took 16 tests of about 1 minute each.
4. Bisect that region byte by byte (`--bytes`).
5. Test transmit for each candidate with `band-test.sh`. The metric is
   `tx failed` against `tx packets` in `iw station dump`.
6. Build: vendor BDF + reference field + receive byte.

## 4. Samsung's HSP.2.0 under ath11k (not shipped)

Kept for reference; nothing here is needed for the fix. The test patch is
`docs/gts9p/wip/ath11k-hsp20-experiments.patch`, against
`drivers/net/wireless/ath/ath11k` of the pinned v7.2.9 tree.
- **Trigger:** with NetworkManager stopped and the interface down, there is
  no crash. `ip link set up` alone crashes it about 11 s later.
- **Bisection with skip switches:** skipping `WMI_VDEV_SET_WMM_PARAMS`, and
  only that, stops the crash. The values do not matter (defaults crash too),
  and neither does the state: deferred until `vdev up` (as qcacld does), it
  still crashes there.
- **Not a format problem:** qcacld builds the command identically.
  `send_process_update_edca_param_cmd_tlv` uses TLV tag 0xc7 for the outer
  and the inner blocks, inner length 0x18, and the same field order.
- **The fault:** the firmware faults at the same instruction every time,
  `ExIPC: Exception recieved tid=1a inst=17be7d0 cause=7003` (a data TLB
  miss), read from the devcoredump.
- **The IOVA window is not the cause:** stock tells the firmware
  `iova 0xa0000000 size 0x10010000`. Limiting ath11k's DMA addresses to
  below 0xb0000000 (`gts_iova_window=1`) moved the segments there, but
  WMM still crashed.
- **With WMM never sent** (`gts_skip_wmm=1`), HSP.2.0 runs. 2.4 GHz gives
  93/66 Mbit/s. 5 GHz has the same front-end transmit problem as any
  firmware with Samsung's field.
- **The 11ax MU-EDCA variant** of the WMM command also crashes it.

Module switches in the patch:

| Switch | Effect |
|---|---|
| `gts_skip_vdev=<ids>`, `gts_skip_ps`, `gts_skip_wmm` | Skip WMI commands |
| `gts_no_he` | No HE capabilities on 5 GHz (6 GHz needs HE, or cfg80211 refuses to register) |
| `gts_tpc_5g=<dBm>` | Send `VDEV_SET_TPC_POWER` on 5 GHz as stock does |
| `gts_replay=<mask>` | Replay stock pdev (1) / vdev (2) / SMPS (4) / coex (8) settings |
| `gts_iova_window` (ath11k_pci) | DMA limit 0xafffffff |

The patch also enables `CONFIG_ATH11K_DEBUG` through a define, enables
cold-boot calibration for WCN6855 (with restart), and defers WMM and
MU-EDCA to `vdev up`.

## 5. What was ruled out for 5 GHz transmit

Each was tested on the tablet; details in the porting log.

| Hypothesis | Test | Result |
|---|---|---|
| Firmware version | 03125, 04866.5, HSP.2.0 with front-end BDFs; 04866.5 + reference BDF | The failure follows the BDF field, not the firmware |
| One bad chain | Samsung `.elf1` (chain 0 only), `.elf2` (chain 1 only) | Both fail; `.elf2` cannot even associate |
| HE (11ax) | `gts_no_he` → VHT | Still fails |
| Transmit power | `iw set txpower fixed 800`; `gts_tpc_5g=30` (stock's `VDEV_SET_TPC_POWER`) | No change; the handshake still times out |
| Cold-boot calibration | ath11k cold-boot cal for WCN6855, with and without restart | With restart no change; without restart the firmware crashes |
| RF rails | Compared with stock DT/PDC: S4E 0.968, S4G 1.352, S6G 1.904, S2G 1.012 V, all in HPM | Match stock |
| An amplifier GPIO or supply | Stock DT: only WLAN_EN (GPIO80), XO clock (GPIO204) and the cnss supplies | Nothing else |
| IOVA window | `gts_iova_window` | No change |
| Bluetooth coexistence | `rfkill block bluetooth`; `btcoex_cont_config` only enables debug info | No change |
| Bluetooth NVM | Linux loads `hpnv21g.bin` (no board id); the variants are for other board ids | Not relevant |
| Stock start-up settings | Replay of 31 pdev, 23 vdev, 3 SMPS, 8 coex settings | pdev: harmless, no help; vdev/SMPS: break association |
| `PDEV_FEATURESET` | Decoded with fw-api: roaming/security/hotspot flags | No radio bits |
| Regulatory | `iw reg set 00` | Does not reach the self-managed firmware; untestable this way |
| Antenna mask | `iw phy set antenna` | EOPNOTSUPP even with the interface down |

The host-side difference that lets stock transmit through Samsung's
front-end path was **not** found. Leads never pursued:
- the full `WMI_INIT` resource config (qcacld's log shows only 4 words);
- `PDEV_SET_MAC_CONFIG`, `VDEV_SET_GTX_PARAMS` and `VENDOR_OUI_ACTION`;
- coex configs with their real arguments 3-6.

None is needed with the shipped BDF.

## 6. Methods and tools

### Runtime firmware and BDF swaps, nothing written to the image

- `firmware_class.path` (`/sys/module/firmware_class/parameters/path`) points
  ath11k at a directory laid out as `ath11k/WCN6855/hw2.1/{amss,m3,regdb,board-2}.bin`.
  An unbind/bind of `0000:01:00.0` then loads it.
- A **one-entry board-2.bin** under this unit's board name always wins over
  the default board-2.bin. Use `bdf.py board2`.
- **Test ath11k builds out of tree:**
  - Copy `drivers/net/wireless/ath/ath11k` and the `../*.h` it includes
    (`testmode_i.h`, `spectral_common.h`, ...).
  - Build with `make -C linux-mainline O=work/build/build/linux-gts9uwifi ARCH=arm64 LLVM=1 M=<copy> modules`.
  - Strip with `llvm-strip --strip-debug`.
  - **Sign** with `scripts/sign-file sha512 certs/signing_key.pem certs/signing_key.x509`
    from the build directory. Lockdown is in integrity mode, so unsigned
    modules are refused.
  - Load by hand (`modtest.sh`).

### Safety rules learned the hard way

- **Never unbind/bind ath11k while the firmware is in RDDM** (after
  `firmware crashed: MHI_CB_EE_RDDM`). ath11k does not recover from a crash
  during BDF download. Reboot cleanly instead: the scripts' `REBOOT_ON_CRASH=1`.
- **Any test that leaves a candidate loaded needs a watchdog.** A bad 5 GHz
  link or a single-chain BDF can leave the tablet offline. That happened
  twice and needed the owner to restart it.
  - `modtest.sh` reboots if the gateway is unreachable 150 s after a test.
  - `band-test.sh` restores the default firmware path and rebinds (safe, no
    crash) if the gateway does not answer afterwards.
- Heavy `debug_mask` tracing floods the journal, so lines get lost. Use
  0x40 (QMI) unless WMI tracing is needed, and keep logs in files with
  `sync`.
- `/tmp` on the tablet is protected against root writing user files. Keep
  test files in `~/wlt`.
- **Never** `pkill -f` a pattern that matches your own SSH command line (it
  kills the shell). Use PID files.

### The tablet-side scripts in `tools/gts9p/wifi/`

| Script | Use |
|---|---|
| `bdf.py` | BDF/board-2 helper: entries, extract, regions, splice, setbyte, fix, board2, check |
| `bdf-test.sh NAME...` | Load `$WLT/cand/NAME.bin` as board-2.bin (firmware from `FWSRC`); record up/crash, scan signals for `BSSID_PREFIX`, link; restore or keep (`KEEP=1`) |
| `band-test.sh` | Switch to the 5 GHz NetworkManager profile for 60 s, log `iw link`/`station dump` every 2 s (with watchdog) |
| `modtest.sh FWDIR TAG` | Load test ath11k modules (`$WLT/mod`) with parameters (`MP`, `PMP`, `DBG`); saves the kernel log and devcoredump; reboots on crash; watchdog when kept |
| `bdf-bisect.py` | Minimise the donor regions/bytes that give strong 5 GHz receive; runs unattended |
| `bench.sh` | iperf3 TCP both directions from the PC (`TABLET=`, with `iperf3 -s -D` on the tablet) |
| `usbnet.sh` | USB NCM gadget for SSH over USB (10.55.0.2) when Wi-Fi tests cut the network |

The SSH setup: a ControlMaster connection, with the password supplied once
through `SSH_ASKPASS`. NetworkManager on the PC needs a static profile for
the gadget (10.55.0.1/24, matched on MAC 02:1a:11:00:00:01), or its DHCP
timeout tears the link down.

**Never commit:** network names, BSSIDs, the country, passwords or serials.
The scripts take them from the environment (`BSSID_PREFIX`, `PROFILE_5G`,
...).

### Measuring

- **Receive:** `iw dev wlp1s0 scan` signal for your AP's BSSIDs, and the
  per-chain `signal: X [c0, c1]` in `iw dev wlp1s0 station dump`. The S9+
  has one good antenna per band: chain 1 on 2.4 GHz, chain 0 on 5 GHz.
- **Transmit:** `tx packets` against `tx failed` in the station dump. A
  working link has a few failures per hundred.
- **Throughput:** `bench.sh`. To a laptop that is itself on Wi-Fi, every
  packet crosses the air twice.
- **Latency:** ping the router and the laptop from the tablet. Power save on
  either end adds 30-250 ms.

### Capturing what stock Android does

Run on One UI as root (Magisk). The scripts are in `tools/gts9p/`:
- **`android-wifi-capture.sh`:** restarts Wi-Fi (cnss idle shutdown/restart)
  and saves cnss2's kernel log. This shows the QMI sequence: host
  capabilities with `Calibration done is 1` and feature list 0x7, the
  REGDB/INI/BDF download, and `Host BDF config: HW_XPA: 1 CalDB: 0`.
- **`android-wmi-capture.sh`:** reads qcacld's debugfs WMI logs
  (`/sys/kernel/debug/qca6490/WMI_SOC0_PDEV0/wmi_command_log` and the
  others) and its effective ini (`qca6490_ini_config`).
- **`android-wmi-init-capture.sh`:** the log keeps 1024 entries but prints
  only the last 100, and its directory is re-created at each chip power-up.
  The script waits for `Doing idle shutdown`, clears the log, polls it about
  1000 times during the power-up, and packs the snapshots. Merge them on the
  PC with `sort -u` on time and ID. This gave all 402 commands from
  `WMI_INIT` to connected.

### Reading Qualcomm's interfaces

- **WMI command, parameter and TLV names:** Qualcomm's `wlan-fw-api`
  `fw/wmi_unified.h`, mirrored on android.googlesource.com
  (`kernel/msm-modules/wlan-fw-api`; download with `?format=TEXT`, it is
  base64).
  - Parse `WMI_GRP_ID`, `WMI_CMD_ID` (`WMI_CMD_GRP_START_ID(g) = (g<<12)|1`),
    `WMI_PDEV_PARAM`, `WMI_VDEV_PARAM` and the feature-set bit macros.
  - ath11k's own enums are older. Compile them into a small C program to get
    the real values, since a hand count goes wrong on gaps.
- **QMI messages:** the `*_msg_v01_ei` tables in stock
  `vendor_dlkm/lib/modules/wlan_firmware_service.ko` (`.data` at its file
  offset). Each `qmi_elem_info` is 32 bytes: data_type, elem_len, elem_size,
  array_type, tlv_type, offset, then a relocated pointer. Listing the TLV
  types shows what stock sends, e.g. host capabilities up to 0x2E against
  0x10-0x1C in ath11k.
- **Driver logic:** `llvm-objdump -dr` of `cnss2.ko` or
  `qca_cld3_qca6490.ko`. Find a log string's `.rodata` offset, search for
  the relocation `.rodata+0x...`, and read the surrounding code. This is how
  HW_XPA was found to come from the firmware's BDF-download response (TLV
  0x10 `host_bdf_data`, bit 0), and how qcacld's WMM layout was checked.

## 7. Open items

- **Latency and throughput to the laptop:** tablet → router is 4 ms with
  the tablet's power save off. Tablet ↔ laptop is 27-90 ms with spikes to
  250 ms, mostly the laptop's MT7925 power save. The tablet's power save is
  on by default (NetworkManager). Measure again with the laptop's power save
  off before tuning the tablet's setting (a battery trade-off).
- **AER correctable "Data Link Layer Timeout"** bursts during traffic, and
  L0s enabled although stock says `qcom,no-l0s-supported`. Not harmful so
  far.
- **HSP.2.0:** only if ever needed (section 4).
