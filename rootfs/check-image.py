#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check the ext4 root filesystem made from mkosi's tarball, and fix file
capabilities.

    check-image.py ROOTFS.TAR ROOTFS.IMG

- File owners: the image is made without root, from the tarball, so its owners
  are only right if mkosi's tarball had them.  A tarball where every file is
  root's means mkosi ran with a single-ID user namespace (no
  systemd-nsresourced on the build host): refuse it.
- File capabilities: written inside a user namespace, they can come out as
  v3 capabilities bound to the namespace's root UID, which do nothing on the
  tablet.  Each one is rewritten in the image as a plain v2 capability.
"""
import struct
import subprocess
import sys
import tarfile
import tempfile

KEY = "SCHILY.xattr.security.capability"
V2, V3 = 0x02000000, 0x03000000


def to_v2(raw):
    magic, = struct.unpack_from("<I", raw)
    rev = magic & 0xFF000000
    if rev == V2 and len(raw) == 20:
        return raw
    if rev == V3 and len(raw) == 24:
        return struct.pack("<I", V2 | (magic & 0xFFFFFF)) + raw[4:20]
    raise ValueError(f"unknown capability format {magic:#x}, {len(raw)} bytes")


def main():
    tar_path, image = sys.argv[1], sys.argv[2]
    owned, caps = 0, []
    with tarfile.open(tar_path) as tar:
        for member in tar:
            if member.uid or member.gid:
                owned += 1
            raw = member.pax_headers.get(KEY)
            if raw is not None:
                if isinstance(raw, str):  # tarfile keeps undecodable bytes as surrogates
                    raw = raw.encode("utf-8", "surrogateescape")
                caps.append(("/" + member.name.removeprefix("./"), raw))
    if owned == 0:
        sys.exit("every file in the tarball is owned by root: mkosi had no full user "
                 "namespace (enable systemd-nsresourced.socket on the build host)")
    print(f"files not owned by root: {owned}")
    with tempfile.NamedTemporaryFile() as value:
        for path, raw in caps:
            value.seek(0)
            value.truncate()
            value.write(to_v2(raw))
            value.flush()
            subprocess.run(["debugfs", "-w", "-R",
                            f"ea_set -f {value.name} {path} security.capability", image],
                           check=True, capture_output=True)
            got = subprocess.run(["debugfs", "-R", f"ea_get -x {path} security.capability", image],
                                 check=True, capture_output=True, text=True).stdout
            data = bytes(int(h, 16) for h in got.split() if len(h) == 2 and
                         all(c in "0123456789abcdefABCDEF" for c in h))
            if data[-20:] != to_v2(raw):
                sys.exit(f"capability of {path} did not read back as v2: {got.strip()}")
    print(f"file capabilities written as v2: {len(caps)}")


if __name__ == "__main__":
    main()
