#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""bdf.py — Qualcomm QCA6490/WCN6855 board data (BDF) helpers for ath11k.

A BDF here is a 32-bit ARM ELF with one .data segment (the payload) at file
offset 0x400, 0xE344 bytes. The payload checksum is the u16 at payload offset
0x0A, chosen so that the XOR of all payload u16 words is 0xFFFF. ath11k loads
board data from board-2.bin (magic + BOARD IEs of NAME/DATA sub-IEs).

  bdf.py entries BOARD2                 list board names and data hashes
  bdf.py extract BOARD2 NAME OUT.elf    write one entry's data
  bdf.py regions A.elf B.elf [GAP]      payload regions where A and B differ
  bdf.py splice BASE.elf DONOR.elf OUT.elf SPEC...
        copy DONOR's bytes into BASE: SPEC is r<N> (region N of the diff),
        0xOFF (one byte) or 0xOFF:LEN; then fix the checksum
  bdf.py setbyte IN.elf OUT.elf 0xOFF=0xVAL ...   set payload bytes, fix checksum
  bdf.py fix IN.elf OUT.elf             recompute the checksum
  bdf.py board2 NAME IN.elf OUT.bin     one-entry board-2.bin for NAME
  bdf.py check IN.elf                   print checksum state
Offsets are payload offsets. The S9+ board name is in BOARD_NAME.
"""
import hashlib, struct, sys

OFF, LEN, CSUM = 0x400, 0xE344, 0x0A
BOARD_NAME = ("bus=pci,vendor=17cb,device=1103,subsystem-vendor=17cb,"
              "subsystem-device=0108,qmi-chip-id=18,qmi-board-id=255")


def xor16(b):
    x = 0
    for (w,) in struct.iter_unpack("<H", b[OFF:OFF + LEN]):
        x ^= w
    return x


def fix(elf):
    b = bytearray(elf)
    b[OFF + CSUM:OFF + CSUM + 2] = b"\0\0"
    struct.pack_into("<H", b, OFF + CSUM, xor16(b) ^ 0xFFFF)
    return bytes(b)


def ie(i, d):
    return struct.pack("<II", i, len(d)) + d + b"\0" * (-len(d) % 4)


def board2(name, elf):
    m = b"QCA-ATH11K-BOARD\0"
    m += b"\0" * (-len(m) % 4)
    return m + ie(0, ie(0, name.encode()) + ie(1, elf))


def entries(blob):
    m = b"QCA-ATH11K-BOARD\0"
    assert blob.startswith(m), "bad board-2.bin magic"
    p, out = len(m) + (-len(m) % 4), []
    while p + 8 <= len(blob):
        i, ln = struct.unpack_from("<II", blob, p)
        body = blob[p + 8:p + 8 + ln]
        p += 8 + ln + (-ln % 4)
        q, names, data = 0, [], None
        while q + 8 <= len(body):
            j, sl = struct.unpack_from("<II", body, q)
            v = body[q + 8:q + 8 + sl]
            q += 8 + sl + (-sl % 4)
            if j == 0:
                names.append(v.decode())
            else:
                data = v
        out.append((names, data))
    return out


def regions(a, b, gap=16):
    pa, pb = a[OFF:OFF + LEN], b[OFF:OFF + LEN]
    diff = [i for i in range(LEN) if pa[i] != pb[i]]
    reg, s, p = [], None, None
    for i in diff:
        if s is None:
            s = i
        elif i - p > gap:
            reg.append((s, p + 1)); s = i
        p = i
    if s is not None:
        reg.append((s, p + 1))
    return reg


def main(a):
    rd = lambda f: open(f, "rb").read()
    cmd = a[0] if a else "-h"
    if cmd == "entries":
        for names, data in entries(rd(a[1])):
            print(hashlib.sha1(data).hexdigest()[:8], len(data), names[0], f"(+{len(names)-1} names)" if len(names) > 1 else "")
    elif cmd == "extract":
        for names, data in entries(rd(a[1])):
            if a[2] in names:
                open(a[3], "wb").write(data); return
        sys.exit("no such board name")
    elif cmd == "regions":
        for k, (s, e) in enumerate(regions(rd(a[1]), rd(a[2]), int(a[3]) if len(a) > 3 else 16)):
            print(f"r{k} 0x{s:x} {e - s}")
    elif cmd == "splice":
        base, donor = bytearray(rd(a[1])), rd(a[2]); reg = regions(bytes(base), donor)
        for spec in a[4:]:
            if spec.startswith("r"):
                s, e = reg[int(spec[1:])]
            elif ":" in spec:
                s, n = spec.split(":"); s = int(s, 0); e = s + int(n, 0)
            else:
                s = int(spec, 0); e = s + 1
            base[OFF + s:OFF + e] = donor[OFF + s:OFF + e]
        open(a[3], "wb").write(fix(bytes(base)))
    elif cmd == "setbyte":
        b = bytearray(rd(a[1]))
        for kv in a[3:]:
            k, v = kv.split("="); b[OFF + int(k, 0)] = int(v, 0)
        open(a[2], "wb").write(fix(bytes(b)))
    elif cmd == "fix":
        open(a[2], "wb").write(fix(rd(a[1])))
    elif cmd == "board2":
        open(a[3], "wb").write(board2(a[1], rd(a[2])))
    elif cmd == "check":
        b = rd(a[1]); print(f"xor16=0x{xor16(b):04x} ({'ok' if xor16(b) == 0xFFFF else 'BAD'}), stored 0x{struct.unpack_from('<H', b, OFF + CSUM)[0]:04x}")
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
