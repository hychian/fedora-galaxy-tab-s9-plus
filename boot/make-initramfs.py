#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Write the init_boot ramdisk: boot/initramfs/init and a static busybox.

    make-initramfs.py BUSYBOX OUTPUT

The cpio archive (newc) is written directly, owned by root and with a
/dev/console node, so no root privileges are needed to make it; the kernel
needs /dev/console in the ramdisk before init runs.  OUTPUT is compressed
with legacy LZ4, the only format this boot chain unpacks, and must fit the
8 MiB init_boot partition with its boot header and AVB footer.
"""
from pathlib import Path
import os
import stat
import subprocess
import sys

BUDGET = 8388608 - 4096 - 69632


def entry(name, mode, data=b"", rdev=(0, 0), ino=[0]):
    ino[0] += 1
    name_b = name.encode() + b"\0"
    header = "070701" + "".join(f"{v:08X}" for v in (
        ino[0], mode, 0, 0, 1, 0, len(data), 0, 0, rdev[0], rdev[1], len(name_b), 0))
    out = header.encode() + name_b
    out += b"\0" * (-len(out) % 4)
    out += data + b"\0" * (-len(data) % 4)
    return out


def main():
    busybox, output = Path(sys.argv[1]), Path(sys.argv[2])
    init = Path(__file__).resolve().parent / "initramfs/init"
    elf = busybox.read_bytes()
    if b"/ld-linux" in elf[:4096]:
        sys.exit(f"{busybox} is dynamically linked; a static busybox is needed")
    archive = b"".join([
        entry("bin", stat.S_IFDIR | 0o755),
        entry("dev", stat.S_IFDIR | 0o755),
        entry("dev/console", stat.S_IFCHR | 0o600, rdev=(5, 1)),
        entry("proc", stat.S_IFDIR | 0o755),
        entry("sys", stat.S_IFDIR | 0o755),
        entry("run", stat.S_IFDIR | 0o755),
        entry("sysroot", stat.S_IFDIR | 0o755),
        entry("bin/busybox", stat.S_IFREG | 0o755, elf),
        entry("init", stat.S_IFREG | 0o755, init.read_bytes()),
        entry("TRAILER!!!", 0),
    ])
    archive += b"\0" * (-len(archive) % 512)
    compressed = subprocess.run(["lz4", "-l", "-9", "-c"], input=archive,
                                capture_output=True, check=True).stdout
    if len(compressed) > BUDGET:
        sys.exit(f"ramdisk is {len(compressed)} bytes; init_boot allows {BUDGET}")
    output.write_bytes(compressed)
    os.chmod(output, 0o644)
    print(f"initramfs: {len(compressed)} bytes (init_boot budget {BUDGET})")


if __name__ == "__main__":
    main()
