#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build the firmware tree that scripts/build-fedora.sh copies into the image.

    make-firmware-tree.py [--public] DEVICE_FIRMWARE ULTRA_ROOTFS DEST

--public leaves out the one thing that belongs to this unit, the sensor
registry from persist (its factory calibration): a public image's tablets
read their own at first boot (gts9p-sensor-registry-provision.service).
Everything else is model firmware, the same on every SM-X810.

DEVICE_FIRMWARE   device-info/info/firmware, as collect-device-info.sh read it
                  from this tablet under One UI
ULTRA_ROOTFS      rootfs.img of the extracted SM-X910 v2.0.0 release
DEST              the new tree (must not exist): usr/lib/firmware and
                  usr/share/qcom/sm8550/Samsung/gts9uwifi

From the tablet (the same files, at the same places, as
gts9p-firmware-provision reads them from the partitions themselves):
the ADSP and CDSP firmware, the GPU zap shader and microcode, the speaker
protection tuning, the Bluetooth firmware, the keyboard cover firmware, the
Wi-Fi calibration, and One UI's own sensor registry and config files.

From the Ultra release (the same files are on the S9+'s `dsp` partition, byte
for byte, 2026-12-04, but collect-device-info.sh does not read that one):
the compute DSP tree, the sensor DSP libraries, the socinfo values and the
AudioReach topology, which the S9+ card loads under its own name.

From linux-firmware (fetch-wcn6855-firmware.sh, pinned): the ath11k target
firmware and the reference board file for the 5 GHz front-end field.

Without --public the result holds this tablet's calibration: keep it private.
"""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
PROVISION = HERE.parent.parent / 'packaging/gts9p/usr/libexec/gts9p-firmware-provision'
ULTRA_TREE = '/usr/share/qcom/sm8550/Samsung/gts9uwifi'
ULTRA_TPLG = '/usr/lib/firmware/qcom/sm8550/Samsung-Galaxy-Tab-S9-Ultra-tplg.bin'


def load_provision():
    loader = importlib.machinery.SourceFileLoader(
        'gts9p_firmware_provision', str(PROVISION))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def untar(archive, dest):
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive) as tar:
        tar.extractall(dest, filter='data')
    return dest


def debugfs_dump(image, path, dest):
    """rdump a directory into dest (as dest/<its name>), or dump one file
    to dest; read-only."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if path.endswith('/'):
        dest.mkdir(parents=True, exist_ok=True)
        command = f'rdump {path.rstrip("/")} {dest}'
    else:
        command = f'dump {path} {dest}'
    # rdump cannot chown without root and says so for every file.
    subprocess.run(['debugfs', '-R', command, str(image)],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def main():
    args = sys.argv[1:]
    public_tree = args[:1] == ['--public']
    if public_tree:
        args = args[1:]
    if len(args) != 3:
        sys.exit(__doc__.split('\n\n')[1])
    firmware, ultra, dest = (Path(a) for a in args)
    if dest.exists():
        sys.exit(f'make-firmware-tree: {dest} exists')
    for name in ('firmware-mnt.tar', 'vendor-firmware.tar', 'vendor-gpu-firmware.tar',
                 'vendor-etc-sensors.tar', 'persist-sensors.tar'):
        if not (firmware / name).is_file():
            sys.exit(f'make-firmware-tree: no {name} in {firmware} (collect-device-info.sh)')
    provision = load_provision()

    with tempfile.TemporaryDirectory() as tmpd:
        tmp = Path(tmpd)
        # The partitions' layout, from the archives.
        apnhlos = tmp / 'apnhlos'
        untar(firmware / 'firmware-mnt.tar', apnhlos / 'image')
        vendor = tmp / 'vendor'
        untar(firmware / 'vendor-firmware.tar', vendor / 'firmware')
        untar(firmware / 'vendor-gpu-firmware.tar', vendor / 'firmware')
        untar(firmware / 'vendor-etc-sensors.tar', vendor / 'etc')
        persist = untar(firmware / 'persist-sensors.tar', tmp / 'persist')
        dsp = tmp / 'dsp'
        debugfs_dump(ultra, f'{ULTRA_TREE}/cdsp/', dsp)
        (dsp / 'adsp').mkdir(parents=True)
        for name in provision.ADSP_SENSOR_LIBS:
            debugfs_dump(ultra, f'{ULTRA_TREE}/dsp/adsp/{name}', dsp / 'adsp' / name)

        wlan = tmp / 'wlan'
        subprocess.run(['bash', str(HERE / 'fetch-wcn6855-firmware.sh'), str(wlan)], check=True)
        public = tmp / 'public'
        public.mkdir()
        shutil.copyfile(wlan / 'board-2.bin', public / 'ath11k-WCN6855-board-2.bin')

        stage = provision.Stage()
        try:
            provision.collect_apnhlos(apnhlos, stage)
            provision.collect_dsp(dsp, stage)
            if not public_tree:
                provision.collect_persist(persist, stage)
            provision.collect_vendor(vendor, stage, public)
        except provision.ProvisionError as error:
            sys.exit(f'make-firmware-tree: {error}')

        # linux-firmware's ath11k target firmware (WLAN.HSP.1.1, nfa765) and
        # its licence notice.
        fw = 'usr/lib/firmware'
        for hw in ('hw2.0', 'hw2.1'):
            base = f'{fw}/ath11k/WCN6855/{hw}'
            for src, name in ((wlan / 'nfa765/amss.bin', 'amss.bin'),
                              (wlan / 'nfa765/m3.bin', 'm3.bin'),
                              (wlan / 'regdb.bin', 'regdb.bin')):
                stage.copy(src, f'{base}/{name}', f'linux-firmware:{name}')
        stage.copy(wlan / 'Notice.txt', f'{fw}/ath11k/WCN6855/hw2.0/Notice.txt',
                   'linux-firmware:Notice.txt')

        # The Ultra's AudioReach topology (linux-firmware's SM8550-HDK one,
        # retargeted): the S9+ card has the same DAI links.
        tplg = tmp / 'tplg.bin'
        debugfs_dump(ultra, ULTRA_TPLG, tplg)
        stage.copy(tplg, f'{fw}/qcom/sm8550/Samsung-Galaxy-Tab-S9-Plus-tplg.bin',
                   'ultra-release:Samsung-Galaxy-Tab-S9-Ultra-tplg.bin')
        debugfs_dump(ultra, f'{ULTRA_TREE}/socinfo/', tmp)   # rdump makes tmp/socinfo
        socinfo = tmp / 'socinfo'
        for p in sorted(socinfo.iterdir()):
            stage.copy(p, f'{provision.SENSOR_TREE}/socinfo/{p.name}', f'ultra-release:socinfo/{p.name}')

        for dest_rel, data in stage.files.items():
            if not data and not dest_rel.endswith('/sensors_registry'):
                sys.exit(f'make-firmware-tree: {dest_rel} came out empty')

        out = dest.with_name(dest.name + '.new')
        shutil.rmtree(out, ignore_errors=True)
        provision.install(stage, out, out / 'provenance.json', check=False)
        (out / 'provenance.json').rename(out / 'usr/share/gts9p-firmware-tree.json')
        for directory, _dirs, files in os.walk(out):
            os.chmod(directory, 0o755)
            for name in files:
                os.chmod(os.path.join(directory, name), 0o644)
        out.rename(dest)
    print(f'make-firmware-tree: {len(stage.files)} files in {dest}')


if __name__ == '__main__':
    main()
