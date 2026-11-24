#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Turn a copy of the SM-X910 release rootfs.img into an SM-X810 one.

Works without root: every change goes through `debugfs -w` on the image, and
every changed file is read back and compared (content, owner, mode) before
the script reports success.  `e2fsck -fn` must pass at the end.

What changes, and why (docs/gts9p/porting-log.md):

  - /usr/lib/modules/<release>: replaced by the modules of the kernel this
    bundle boots.  Same source and config as the release, but each build
    signs its modules with its own throw-away key.
  - /usr/lib/firmware/qcom/sm8550/{adsp,cdsp}*: the X910's split images are
    removed and the tablet's own (NON-HLOS, One UI 7) are written.  The
    segment layouts differ (b00-b51 against b00-b50), so the sets are
    replaced whole, never merged.
  - /usr/lib/firmware/qcom/a740_zap.*: the GPU zap shader is signed per
    build; the tablet's own installed copy is used.
  - /usr/lib/firmware/cs35l45-dsp1-spk-prot{.bin,-calib.bin}: speaker
    protection tuning is board-specific.  The X910's must never drive the
    X810's speakers.  The .wmfw program is identical on both and stays.
  - /usr/libexec/ubuntu-gts9u-panel-coldboot-recover: accepts any 80 00 xx
    panel id (the X810's AMSA24VU05 answers 80 00 05).
  - /usr/libexec/ubuntu-gts9u-usb-host-resume: recreates the USB host after
    that cycle, which otherwise leaves xHCI dead (Host System Error).
  - /usr/lib/gts9p-port.json: what this image was built from.

The firmware comes from the owner's tablet (collect-device-info.sh) and is
not redistributable: the output image is for that tablet only.
"""

import argparse
import hashlib
import json
import os
import struct
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import tempfile

FW = PurePosixPath("/usr/lib/firmware")
DSP_DIR = FW / "qcom/sm8550"
# Device-package scripts that differ from the X910 release.
OVERLAY_SCRIPTS = (
    "usr/libexec/ubuntu-gts9u-panel-coldboot-recover",
    "usr/libexec/ubuntu-gts9u-usb-host-resume",
    "usr/libexec/gts9p-wlan-samsung-dump",
    "usr/libexec/gts9p-wifi-regdom",
    "usr/libexec/ubuntu-gts9u-camera-relays",
    "usr/libexec/ubuntu-gts9u-camera-udev-refresh",
    "usr/libexec/ubuntu-gts9u-powerkey",
    "usr/libexec/ubuntu-gts9u-fingerprint-secure",
    "usr/libexec/ubuntu-gts9u-fingerprint-provision",
    "usr/libexec/ubuntu-gts9u-fingerprint-cleanup",
    "usr/lib/systemd/user-environment-generators/60-gts9p-turnip-flushall",
    "usr/libexec/gts9p-panel-color-profile",
    # Device fixes the X910 shipped after v2.0.0 (the S9+ base): failed-resume
    # marker and light-sleep fallback, RTC recovery, extension recovery and
    # the fingerprint check.
    "usr/lib/systemd/system-sleep/ubuntu-gts9u-storage-health",
    "usr/lib/systemd/system-sleep/ubuntu-gts9u-ath12k-sleep",
    "usr/libexec/ubuntu-gts9u-sleep-mode",
    "usr/libexec/ubuntu-gts9u-rtc-time",
    "usr/libexec/ubuntu-gts9u-extension-failure",
    "usr/bin/gts9u-fingerprint-check",
    # Samsung's RAM log from before each boot: reset reason and the kernel
    # messages a death in suspend logs after the disk is gone.
    "usr/libexec/gts9p-save-boot-log",
    # Releases the boot-time power votes and powers the rear HI847 off in
    # sleep, from a timer once boot has settled (porting log 2026-11-23).
    "usr/libexec/gts9p-sleep-power",
)
# Non-executable device-package files the S9+ adds.
OVERLAY_FILES = (
    "usr/lib/udev/rules.d/62-gts9p-sensor-mount-matrix.rules",
    "usr/lib/udev/rules.d/62-gts9p-wifi-regdom.rules",
    "usr/share/alsa/ucm2/conf.d/sm8550/Samsung-Galaxy-Tab-S9-Plus.conf",
    "usr/share/alsa/ucm2/Qualcomm/sm8550/GTS9P/HiFi.conf",
    "usr/lib/systemd/system/ubuntu-gts9u-camera-relays.service",
    # Type=simple since after v2.0.0: as a oneshot under multi-user.target
    # it held the target for 30-70 s, and power-profiles-daemon (After=
    # multi-user.target) with it, so GNOME Shell's activation request timed
    # out and the Quick Settings power-mode button was missing.
    "usr/lib/systemd/system/ubuntu-gts9u-sensors-resume.service",
    "etc/xdg/autostart/gts9p-panel-color-profile.desktop",
    "usr/share/gnome-shell/extensions/gts9u-fingerprint-overlay@agcarbajo/geometry.js",
    "usr/share/gnome-shell/extensions/gts9u-fingerprint-overlay@agcarbajo/extension.js",
    "usr/lib/systemd/system/ubuntu-gts9u-sleep-mode.service",
    "usr/lib/systemd/system/ubuntu-gts9u-console-hold.service",
    "usr/lib/systemd/system/NetworkManager-wait-online.service.d/10-gts9u-timeout.conf",
    "usr/lib/systemd/user/org.gnome.Shell@.service.d/90-gts9u-extension-recovery.conf",
    "usr/lib/systemd/system/gts9p-save-boot-log.service",
    "usr/lib/systemd/system/gts9p-sleep-power.service",
    "usr/lib/systemd/system/gts9p-sleep-power.timer",
)
# Units the device package's postinst enables after v2.0.0, as (target, unit).
# The clean image gets the .wants symlinks here; the update ZIP gets the same
# list as --enable-unit (build-ubuntu-bundle.sh, --print-enable-units).
OVERLAY_ENABLE = (
    ("multi-user.target", "ubuntu-gts9u-sleep-mode.service"),
    ("sysinit.target", "ubuntu-gts9u-console-hold.service"),
    ("multi-user.target", "gts9p-save-boot-log.service"),
    ("timers.target", "gts9p-sleep-power.timer"),
)


# ath11k's board name for this unit (M4 step 1: chip 0x12, board id 0xff).
BOARD_NAME = ("bus=pci,vendor=17cb,device=1103,subsystem-vendor=17cb,"
              "subsystem-device=0108,qmi-chip-id=18,qmi-board-id=255")


def board2(name: str, data: bytes) -> bytes:
    """A one-entry ath11k board-2.bin: magic, then one BOARD IE holding a
    NAME and a DATA sub-IE (drivers/net/wireless/ath/ath11k/hw.h)."""
    def ie(ie_id: int, payload: bytes) -> bytes:
        pad = (-len(payload)) % 4
        return struct.pack("<II", ie_id, len(payload)) + payload + b"\0" * pad
    magic = b"QCA-ATH11K-BOARD\0"
    magic += b"\0" * ((-len(magic)) % 4)
    return magic + ie(0, ie(0, name.encode()) + ie(1, data))


def board2_entries(blob: bytes) -> dict[str, bytes]:
    """name -> data for every BOARD IE of an ath11k board-2.bin."""
    magic = b"QCA-ATH11K-BOARD\0"
    if not blob.startswith(magic):
        sys.exit("board-2.bin: bad magic")
    pos = len(magic) + (-len(magic)) % 4
    out: dict[str, bytes] = {}
    while pos + 8 <= len(blob):
        ie_id, ln = struct.unpack_from("<II", blob, pos)
        body = blob[pos + 8:pos + 8 + ln]
        pos += 8 + ln + (-ln) % 4
        if ie_id != 0:
            continue
        q, names, data = 0, [], None
        while q + 8 <= len(body):
            sid, sl = struct.unpack_from("<II", body, q)
            v = body[q + 8:q + 8 + sl]
            q += 8 + sl + (-sl) % 4
            if sid == 0:
                names.append(v.decode())
            elif sid == 1:
                data = v
        for n in names:
            out.setdefault(n, data)
    return out


# Qualcomm BDF payload (the ELF's single .data segment) and its checksum:
# the XOR of all u16 words is 0xffff, the word at payload offset 0x0a
# makes it so.
BDF_OFF, BDF_LEN, BDF_CSUM = 0x400, 0xE344, 0x0A
# The 5 GHz front-end field (porting log 2026-11-15): Samsung's version
# switches the external front-end path on, which receives well but whose
# transmit fails under ath11k; the reference version transmits.  Byte
# 0xcc77 inside it (reference 0x6f) set to 0 gives Samsung-level 5 GHz
# receive with the reference transmit path.
FEM_FIELD = (0xCC67, 24)
FEM_RX_BYTE = 0xCC77


def gts9p_bdf(samsung: bytes, reference: bytes) -> bytes:
    """Samsung's bdwlang.elf with the reference 5 GHz front-end field and
    the receive-gain byte cleared, checksum fixed."""
    for name, b in (("bdwlang.elf", samsung), ("reference BDF", reference)):
        if len(b) < BDF_OFF + BDF_LEN or b[BDF_OFF + 0x10:BDF_OFF + 0x14] != bytes.fromhex("7f123456"):
            sys.exit(f"{name}: not the expected QCA6490 BDF layout")
    a, n = FEM_FIELD
    if reference[BDF_OFF + FEM_RX_BYTE] != 0x6F:
        sys.exit("reference BDF: unexpected front-end field")
    out = bytearray(samsung)
    p = BDF_OFF
    out[p + a:p + a + n] = reference[p + a:p + a + n]
    out[p + FEM_RX_BYTE] = 0
    out[p + BDF_CSUM:p + BDF_CSUM + 2] = b"\0\0"
    x = 0
    for (w,) in struct.iter_unpack("<H", bytes(out[p:p + BDF_LEN])):
        x ^= w
    struct.pack_into("<H", out, p + BDF_CSUM, x ^ 0xFFFF)
    return bytes(out)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def debugfs(image: Path, commands: list[str], write: bool) -> str:
    with tempfile.NamedTemporaryFile("w", suffix=".cmds", delete=False) as f:
        f.write("\n".join(commands) + "\n")
        name = f.name
    try:
        args = ["debugfs"] + (["-w"] if write else []) + ["-f", name, str(image)]
        res = subprocess.run(args, capture_output=True, text=True)
    finally:
        os.unlink(name)
    if res.returncode != 0:
        sys.exit(f"debugfs failed ({res.returncode}): {res.stderr[-2000:]}")
    return res.stdout + res.stderr


def missing_dirs(image: Path, dirs: list[PurePosixPath]) -> list[PurePosixPath]:
    """The directories in `dirs` that the image does not have yet.

    debugfs 1.47.4's mkdir of an existing directory says "already exists"
    but has by then allocated an inode and a block that nothing links: the
    image fails e2fsck.  So only missing directories are created.
    """
    if not dirs:
        return []
    out = debugfs(image, [f"stat {d}" for d in dirs], write=False)
    # Errors go to stderr as "<path>: File not found by ext2_lookup ...".
    marker = ": File not found by ext2_lookup"
    missing = {PurePosixPath(line.split(marker, 1)[0].strip())
               for line in out.splitlines() if marker in line}
    return [d for d in dirs if d in missing]


def listing(image: Path, directory: PurePosixPath) -> list[str]:
    out = debugfs(image, [f"ls -p {directory}"], write=False)
    names = []
    for line in out.splitlines():
        # /inode/mode/uid/gid/name/size/
        parts = line.split("/")
        if len(parts) >= 7 and parts[5] not in (".", ".."):
            names.append(parts[5])
    return names


def extract(tar: Path, dest: Path) -> Path:
    dest.mkdir(parents=True)
    with tarfile.open(tar) as archive:
        archive.extractall(dest, filter="data")
    return dest


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--image", type=Path, required=True,
                    help="copy of the release rootfs.img, modified in place")
    ap.add_argument("--modules", type=Path, required=True,
                    help="built .../usr/lib/modules/<release> directory")
    ap.add_argument("--firmware-dir", type=Path, required=True,
                    help="device-info/info/firmware from collect-device-info.sh")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument("--wlan-firmware", type=Path, default=None,
                    help="directory with amss.bin/m3.bin/regdb.bin for ath11k "
                    "(fetch-wcn6855-firmware.sh); default: the tablet's own")
    ap.add_argument("--extra-tree", type=Path, action="append", default=[],
                    help="directory of files to install at the same paths "
                    "(regular files only; symlinks are left as they are)")
    ap.add_argument("--overlay-out", type=Path, default=None,
                    help="also copy every written file here, for an overlay update ZIP")
    ap.add_argument("--provenance", type=json.loads, default={},
                    help="JSON object recorded in /usr/lib/gts9p-port.json")
    ap.add_argument("--print-enable-units", action="store_true",
                    help="print OVERLAY_ENABLE as TARGET:UNIT lines and exit")
    if "--print-enable-units" in sys.argv[1:]:
        for target, unit in OVERLAY_ENABLE:
            print(f"{target}:{unit}")
        return
    args = ap.parse_args()

    release = args.modules.name
    mod_root = PurePosixPath("/usr/lib/modules") / release
    if not listing(args.image, mod_root):
        sys.exit(f"{mod_root} is not in the image: kernel release mismatch")

    with tempfile.TemporaryDirectory() as tmpd:
        tmp = Path(tmpd)
        fw_mnt = extract(args.firmware_dir / "firmware-mnt.tar", tmp / "mnt")
        vendor = extract(args.firmware_dir / "vendor-firmware.tar", tmp / "vendor")
        gpu = extract(args.firmware_dir / "vendor-gpu-firmware.tar", tmp / "gpu")

        writes: list[tuple[Path, PurePosixPath, int]] = []
        removes: list[PurePosixPath] = []
        mkdirs: list[PurePosixPath] = []

        for src in sorted(args.modules.rglob("*")):
            rel = src.relative_to(args.modules).as_posix()
            if src.is_dir():
                mkdirs.append(mod_root / rel)
            elif src.is_file():
                writes.append((src, mod_root / rel, 0o644))

        old_dsp = [n for n in listing(args.image, DSP_DIR)
                   if n.startswith(("adsp", "cdsp"))]
        if not old_dsp:
            sys.exit("no adsp/cdsp firmware found in the image")
        removes += [DSP_DIR / n for n in old_dsp]
        new_dsp = sorted(p for p in fw_mnt.iterdir()
                         if p.is_file() and p.name.startswith(("adsp", "cdsp")))
        if not any(p.name == "adsp.mdt" for p in new_dsp):
            sys.exit("the tablet firmware has no adsp.mdt")
        writes += [(p, DSP_DIR / p.name, 0o644) for p in new_dsp]

        for name in ("a740_zap.mdt", "a740_zap.b00", "a740_zap.b01", "a740_zap.b02"):
            writes.append((gpu / name, FW / "qcom" / name, 0o644))
        for name in ("cs35l45-dsp1-spk-prot.bin", "cs35l45-dsp1-spk-prot-calib.bin"):
            writes.append((vendor / name, FW / name, 0o644))

        # Wi-Fi: QCA6490 = WCN6855 (ath11k).  ath11k looks in hw2.0 or hw2.1
        # depending on the chip's revision (this unit: hw2.1); both get the
        # tablet's own target firmware.
        #
        # Board data: ath11k reported board_id 0xff and soc_id 0x400c1211
        # (M4 step 1).  The stock cnss2.ko only formats "bdwlan.elf" or
        # "bdwlang.elf" for an unprogrammed board id, and soc 0x....12xx is
        # the GF part (hci_qca chose hpnv21g.bin for the same chip), so the
        # stock choice is bdwlang.elf.  ath11k takes an ELF BDF as board.bin.
        #
        # Target firmware: linux-firmware's WLAN.HSP.1.1 (--wlan-firmware),
        # because the tablet's Android WLAN.HSP.2.0 crash-looped under
        # ath11k (M4 step 2).  The calibration stays Samsung's own.
        if args.wlan_firmware:
            # board-2.bin carries an exact entry for this unit
            # (subsystem 17cb:0108, qmi-chip-id 18, board-id 255): Qualcomm's
            # reference calibration.  HSP.1.1 crashed on Samsung's
            # HSP.2.0-era bdwlang.elf the moment it was downloaded (M4
            # step 4), and ath11k prefers board-2.bin over board.bin.
            # 2026-11-15: the nfa765 build WLAN.HSP.1.1-04866.5 with
            # Samsung's calibration, its 5 GHz front-end field taken from
            # the reference entry (gts9p_bdf).  5 GHz goes from about
            # -85 dBm and 16-30 Mbit/s to -35 dBm and 960-1200 Mbit/s
            # link rates; 2.4 GHz keeps Samsung's better transmit.
            ref = board2_entries((args.wlan_firmware / "board-2.bin").read_bytes()).get(BOARD_NAME)
            if ref is None:
                sys.exit("upstream board-2.bin has no entry for this board name")
            hybrid_b2 = tmp / "gts9p-board-2.bin"
            hybrid_b2.write_bytes(board2(BOARD_NAME, gts9p_bdf(
                (vendor / "qca6490" / "bdwlang.elf").read_bytes(), ref)))
            nfa = args.wlan_firmware / "nfa765"
            target = [(nfa / "amss.bin", "amss.bin"), (nfa / "m3.bin", "m3.bin"),
                      (args.wlan_firmware / "regdb.bin", "regdb.bin"),
                      (hybrid_b2, "board-2.bin")]
        else:
            target = [(vendor / "qca6490" / s, d) for s, d in
                      (("amss20.bin", "amss.bin"), ("m3.bin", "m3.bin"),
                       ("regdb.bin", "regdb.bin"))]
        target.append((vendor / "qca6490" / "bdwlang.elf", "board.bin"))
        # The tablet's own HSP.2.0 set with Samsung's calibration, kept apart
        # for gts9p-wlan-samsung-dump (a one-shot firmware_class.path switch
        # that captures the HSP.2.0 crash dump).  Its board-2.bin holds
        # bdwlang.elf under this unit's name, so the default path's
        # reference board-2.bin cannot shadow it.
        samsung_b2 = tmp / "samsung-board-2.bin"
        samsung_b2.write_bytes(board2(BOARD_NAME,
                                      (vendor / "qca6490" / "bdwlang.elf").read_bytes()))
        for hw in ("hw2.0", "hw2.1"):
            base = FW / "gts9p-wlan-samsung/ath11k/WCN6855" / hw
            for src, dst_name in ((vendor / "qca6490" / "amss20.bin", "amss.bin"),
                                  (vendor / "qca6490" / "m3.bin", "m3.bin"),
                                  (vendor / "qca6490" / "regdb.bin", "regdb.bin"),
                                  (samsung_b2, "board-2.bin")):
                writes.append((src, base / dst_name, 0o644))
        if args.wlan_firmware:
            # linux-firmware's licence notice travels with its files.
            writes.append((args.wlan_firmware / "Notice.txt",
                           FW / "ath11k/WCN6855/hw2.0/Notice.txt", 0o644))
        for hw in ("hw2.0", "hw2.1"):
            for src, dst_name in target:
                writes.append((src, FW / "ath11k/WCN6855" / hw / dst_name, 0o644))
        # Bluetooth: hci_qca picks hpnv21.b<board id> or hpnv21g.* itself.
        for p in sorted(vendor.iterdir()):
            if p.is_file() and p.name.startswith(("hpbtfw21", "hpnv21")):
                writes.append((p, FW / "qca" / p.name, 0o644))

        for script in OVERLAY_SCRIPTS:
            writes.append((args.repo / "packaging/ubuntu-gts9u-device" / script,
                           PurePosixPath("/") / script, 0o755))
        for rule in OVERLAY_FILES:
            writes.append((args.repo / "packaging/ubuntu-gts9u-device" / rule,
                           PurePosixPath("/") / rule, 0o644))
        # Built artefacts to install over the release (e.g. the rebuilt
        # libfprint), laid out at their final paths.
        for tree in args.extra_tree:
            for src in sorted(tree.rglob("*")):
                if src.is_file() and not src.is_symlink():
                    mode = 0o755 if os.access(src, os.X_OK) else 0o644
                    writes.append((src, PurePosixPath("/") /
                                   src.relative_to(tree).as_posix(), mode))

        # S9+-only files (packaging/gts9p, not part of the shared package).
        gts9p_tree = args.repo / "packaging/gts9p"
        for src in sorted(gts9p_tree.rglob("*")):
            if src.is_file() and src.name != "README.md":
                mode = 0o755 if os.access(src, os.X_OK) else 0o644
                writes.append((src, PurePosixPath("/") /
                               src.relative_to(gts9p_tree).as_posix(), mode))

        marker = tmp / "gts9p-port.json"
        provenance = dict(args.provenance)
        provenance.update(board="samsung,gts9pwifi", kernel_release=release)
        marker.write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n")
        writes.append((marker, PurePosixPath("/usr/lib/gts9p-port.json"), 0o644))

        # The S9+ light sensor (Capella VEML3328): its registry entries from
        # this unit's own One UI registry, added to the X910 sensor tree
        # (s9p-light-registry.py).  Without them the DSP starts no light
        # driver and automatic brightness has nothing to read.
        persist_sensors = args.firmware_dir / "persist-sensors.tar"
        if persist_sensors.is_file():
            tree = PurePosixPath("/usr/share/qcom/sm8550/Samsung/gts9uwifi")
            base = tmp / "sns_reg_config"
            debugfs(args.image, [f"dump {tree}/sensors/registry/sns_reg_config {base}"],
                    write=False)
            if not base.is_file():
                sys.exit("the image has no sensor registry cache to extend")
            light = tmp / "s9p-light"
            subprocess.run([sys.executable, "-I",
                            str(args.repo / "scripts/gts9p/s9p-light-registry.py"),
                            str(persist_sensors),
                            str(args.firmware_dir / "vendor-etc-sensors.tar"),
                            str(base), str(light)], check=True)
            for src in sorted(light.rglob("*")):
                if src.is_file():
                    writes.append((src, tree / src.relative_to(light).as_posix(), 0o644))
        else:
            print("no persist-sensors.tar: the light sensor stays without a driver",
                  file=sys.stderr)

        for src, _, _ in writes:
            if not src.is_file():
                sys.exit(f"missing input {src}")

        # Sound: the S9+ card ("Samsung-Galaxy-Tab-S9-Plus" in the DTS) has
        # the X910's DAI links (four CS35L45 on PRIMARY MI2S, DMICs on the
        # VA macro), so it loads the X910's AudioReach topology under its
        # own name.
        tplg = tmp / "s9plus-tplg.bin"
        debugfs(args.image, [f"dump {DSP_DIR}/Samsung-Galaxy-Tab-S9-Ultra-tplg.bin {tplg}"],
                write=False)
        if not tplg.is_file() or tplg.stat().st_size == 0:
            sys.exit("the image has no X910 topology to reuse")
        writes.append((tplg, DSP_DIR / "Samsung-Galaxy-Tab-S9-Plus-tplg.bin", 0o644))

        # Every parent of every target, outermost first; debugfs reports
        # existing ones as "already exists", which is tolerated below.
        for _, dest, _ in writes:
            for parent in reversed(dest.parents):
                if len(parent.parts) > 2 and parent not in mkdirs:
                    mkdirs.append(parent)
        mkdirs.sort(key=lambda d: len(d.parts))
        mkdirs = missing_dirs(args.image, mkdirs)

        if args.overlay_out:
            for src, dest, mode in writes:
                target = args.overlay_out / dest.relative_to("/")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(src.read_bytes())
                target.chmod(mode)

        cmds = [f"rm {p}" for p in removes]
        cmds += [f"mkdir {d}" for d in mkdirs]
        for src, dest, mode in writes:
            cmds += [f"cd {dest.parent}", f"rm {dest.name}",
                     f"write {src} {dest.name}",
                     f"sif {dest.name} uid 0", f"sif {dest.name} gid 0",
                     f"sif {dest.name} mode 0{0o100000 | mode:o}"]
        # systemd ignores a regular file in a .wants directory; activation
        # is a symlink to the unit, as systemctl enable would make it.
        sysdir = PurePosixPath("/usr/lib/systemd/system")
        written = {dest for _, dest, _ in writes}
        links = []
        for target, unit in OVERLAY_ENABLE:
            if sysdir / unit not in written:
                sys.exit(f"{unit} is enabled but not in the overlay")
            wants = sysdir / f"{target}.wants"
            for d in missing_dirs(args.image, [wants]):
                cmds.append(f"mkdir {d}")
            cmds += [f"cd {wants}", f"rm {unit}", f"symlink {unit} ../{unit}"]
            links.append((wants / unit, f"../{unit}"))
        out = debugfs(args.image, cmds, write=True)
        # Only these are expected: rm of a file that is not there yet, and
        # mkdir of a directory that already exists.  A failed cd must never
        # be tolerated: the following write would land in the wrong place.
        allowed = ("rm: File not found by ext2_lookup",
                   "ext2fs_mkdir2: Ext2 directory already exists",
                   "mkdir: Ext2 directory already exists",
                   "mkdir: Ext2 file already exists")
        for line in out.splitlines():
            if line.startswith("debugfs ") or line.startswith("debugfs:") or not line.strip():
                continue
            if any(line.startswith(a) for a in allowed):
                continue
            # debugfs prints "Allocated inode: N" for each write
            if line.startswith("Allocated inode"):
                continue
            sys.exit(f"debugfs reported: {line}")

        # Read everything back.
        check = tmp / "check"
        check.mkdir()
        dumps = []
        for i, (_, dest, _) in enumerate(writes):
            dumps.append(f"dump {dest} {check / str(i)}")
        debugfs(args.image, dumps, write=False)
        stats = debugfs(args.image, [f"stat {dest}" for _, dest, _ in writes],
                        write=False)
        for i, (src, dest, mode) in enumerate(writes):
            got = check / str(i)
            if not got.is_file() or sha256(got) != sha256(src):
                sys.exit(f"read-back mismatch: {dest}")
        owners = [l for l in stats.splitlines() if l.startswith("User:")]
        modes = [l for l in stats.splitlines() if "Mode:" in l]
        if len(owners) != len(writes) or any(
                not (o.split()[1] == "0" and o.split()[3] == "0") for o in owners):
            sys.exit("an inode did not come back owned by root:root")
        for (_, dest, mode), line in zip(writes, modes):
            if f"Mode:  0{mode:o}" not in line and f"Mode: 0{mode:o}" not in line:
                sys.exit(f"wrong mode on {dest}: {line.strip()}")
        for link, dest in links:
            st = debugfs(args.image, [f"stat {link}"], write=False)
            if "Type: symlink" not in st or f'Fast link dest: "{dest}"' not in st:
                sys.exit(f"activation symlink {link} not as expected:\n{st[-600:]}")
        left = set(listing(args.image, DSP_DIR))
        stale = sorted(n for n in left if n.startswith(("adsp", "cdsp"))
                       and n not in {p.name for p in new_dsp})
        if stale:
            sys.exit(f"X910 DSP files left behind: {stale}")

    fsck = subprocess.run(["e2fsck", "-fn", str(args.image)],
                          capture_output=True, text=True)
    if fsck.returncode != 0:
        sys.exit(f"e2fsck -fn failed ({fsck.returncode}):\n{fsck.stdout[-3000:]}")
    print(f"patched {len(writes)} files, removed {len(removes)} X910 DSP files; "
          "read-back and e2fsck clean")


if __name__ == "__main__":
    main()
