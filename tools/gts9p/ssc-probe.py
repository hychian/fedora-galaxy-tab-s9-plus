#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Talk to the Qualcomm Sensor Core (SSC) directly, for diagnosis.

A self-contained client (QRTR socket, QMI service 400, hand-encoded
protobuf), so that messages libssc does not send can be tried: Samsung's
factory messages (615 screen state, 611 panel brightness) among them.
Runs as a normal user on the tablet.

    ssc-probe.py lookup TYPE...                 SUIDs of datatypes
    ssc-probe.py attrs TYPE                     attribute strings of each SUID
    ssc-probe.py stream TYPE [SECONDS] [OPTS]   enable on-change (514) and print
                                                every 1025 event's floats
OPTS for stream:
    --rate HZ           continuous (513) at HZ instead of on-change
    --screen-on         before enabling, send 615 [2,1,0] to the sensor and
                        615 [3,1] to SSC Core, as One UI does at screen on
    --brightness N      send 611 N (panel brightness) before enabling
    --all-suids         stream every SUID of the type, not only the first

Message layouts are from libssc (ssc-common.proto) and the X910's One UI
traces (docs/reference/light-sensor-reference.md).
"""
import argparse
import os
import select
import socket
import struct
import sys
import time

SSC_SERVICE = 400
QRTR_PORT_CTRL = 0xFFFFFFFE
QRTR_TYPE_NEW_SERVER = 4
QRTR_TYPE_NEW_LOOKUP = 10

SUID_LOOKUP = (0xABABABABABABABAB, 0xABABABABABABABAB)        # (low, high)
SSC_CORE = (0x7766554433221100, 0x1255080808120310)
MSG_SUID_REQ, MSG_SUID_RESP = 512, 768
MSG_ATTR_REQ, MSG_ATTR_RESP = 1, 128
MSG_ENABLE_CONT, MSG_ENABLE_CHANGE, MSG_DISABLE = 513, 514, 10
MSG_EVENT = 1025
MSG_SCREEN, MSG_BRIGHTNESS = 615, 611


# -- protobuf, by hand ------------------------------------------------------

def varint(n):
    out = bytearray()
    n &= (1 << 64) - 1
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def field(num, wire, value):
    key = varint((num << 3) | wire)
    if wire == 0:
        return key + varint(value)
    if wire == 1:
        return key + struct.pack("<Q", value)
    if wire == 5:
        return key + struct.pack("<I", value)
    if wire == 2:
        return key + varint(len(value)) + value
    raise ValueError(wire)


def parse(buf):
    """[(field, wire, value)] of one protobuf message."""
    out, i = [], 0
    while i < len(buf):
        key, i = read_varint(buf, i)
        num, wire = key >> 3, key & 7
        if wire == 0:
            value, i = read_varint(buf, i)
        elif wire == 1:
            value, i = struct.unpack_from("<Q", buf, i)[0], i + 8
        elif wire == 5:
            value, i = buf[i:i + 4], i + 4
        elif wire == 2:
            n, i = read_varint(buf, i)
            value, i = buf[i:i + n], i + n
        else:
            raise ValueError(f"wire type {wire}")
        out.append((num, wire, value))
    return out


def read_varint(buf, i):
    shift = value = 0
    while True:
        b = buf[i]
        i += 1
        value |= (b & 0x7F) << shift
        shift += 7
        if not b & 0x80:
            return value, i


def uid(suid):
    return field(1, 1, suid[0]) + field(2, 1, suid[1])


def request(suid, msg_id, payload=b"", passive=False):
    config = field(1, 0, 1) + field(2, 0, 0)          # APSS, wakeup
    body = (field(2, 2, payload) if payload else b"") + (field(3, 0, 1) if passive else b"")
    return (field(1, 2, uid(suid)) + field(2, 5, msg_id) + field(3, 2, config)
            + field(4, 2, body))


# -- QRTR / QMI -------------------------------------------------------------

class Ssc:
    def __init__(self):
        self.sock = socket.socket(socket.AF_QIPCRTR, socket.SOCK_DGRAM)
        self.node = self.sock.getsockname()[0]
        self.server = self._lookup()
        self.txn = 1

    def _lookup(self):
        pkt = struct.pack("<IIIII", QRTR_TYPE_NEW_LOOKUP, SSC_SERVICE, 0, 0, 0)
        self.sock.sendto(pkt, (self.node, QRTR_PORT_CTRL))
        deadline = time.time() + 3
        while time.time() < deadline:
            r, _, _ = select.select([self.sock], [], [], 0.5)
            if not r:
                continue
            data, addr = self.sock.recvfrom(4096)
            if len(data) >= 20:
                cmd, service, _instance, node, port = struct.unpack_from("<IIIII", data)
                if cmd == QRTR_TYPE_NEW_SERVER and service == SSC_SERVICE:
                    return (node, port)
        sys.exit("SSC service 400 not found on QRTR")

    def send(self, suid, msg_id, payload=b"", passive=False):
        data = request(suid, msg_id, payload, passive)
        tlvs = struct.pack("<BH", 0x01, len(data) + 2) + struct.pack("<H", len(data)) + data
        tlvs += struct.pack("<BHB", 0x10, 1, 1)                     # large reports
        msg = struct.pack("<BHHH", 0, self.txn, 0x20, len(tlvs)) + tlvs
        self.txn = (self.txn + 1) & 0xFFFF or 1
        self.sock.sendto(msg, self.server)

    def receive(self, timeout):
        """[(kind, suid, msg_id, payload)] from one QMI message, or None."""
        r, _, _ = select.select([self.sock], [], [], timeout)
        if not r:
            return None
        data, _addr = self.sock.recvfrom(65536)
        kind, _txn, msg_id, length = struct.unpack_from("<BHHH", data)
        tlvs, i, found = data[7:7 + length], 0, {}
        while i + 3 <= len(tlvs):
            t, n = struct.unpack_from("<BH", tlvs, i)
            found[t] = tlvs[i + 3:i + 3 + n]
            i += 3 + n
        if kind == 2:                                   # response to Control
            result = found.get(0x02, b"\0\0\0\0")
            status, error = struct.unpack_from("<HH", result)
            return [("response", None, msg_id, f"status={status} error={error}")]
        if kind == 4 and msg_id in (0x21, 0x22) and 0x02 in found:
            raw = found[0x02]
            proto = raw[2:2 + struct.unpack_from("<H", raw)[0]]
            out = []
            fields = parse(proto)
            suid = None
            for num, _w, value in fields:
                if num == 1:
                    u = {n: v for n, _w2, v in parse(value)}
                    suid = (u.get(1), u.get(2))
            for num, _w, value in fields:
                if num == 2:
                    body = {n: v for n, _w2, v in parse(value)}
                    mid = struct.unpack("<I", body[1])[0] if isinstance(body.get(1), (bytes, bytearray)) else body.get(1)
                    out.append(("event", suid, mid, body.get(3, b"")))
            return out
        return [("other", None, msg_id, data.hex())]


def lookup(ssc, data_type, wait=3):
    ssc.send(SUID_LOOKUP, MSG_SUID_REQ, field(1, 2, data_type.encode()) + field(2, 0, 0))
    deadline = time.time() + wait
    while time.time() < deadline:
        for kind, suid, mid, payload in ssc.receive(0.5) or []:
            if kind == "event" and mid == MSG_SUID_RESP:
                fields = parse(payload)
                name = next((v.decode() for n, _w, v in fields if n == 1), "")
                if name != data_type:
                    continue
                suids = []
                for n, _w, v in fields:
                    if n == 2:
                        u = {k: val for k, _w2, val in parse(v)}
                        suids.append((u[1], u[2]))
                return suids
    return []


def strings(payload, depth=0):
    """Printable strings anywhere in a protobuf payload (attribute values)."""
    found = []
    try:
        for _n, w, v in parse(payload):
            if w == 2:
                try:
                    text = v.decode()
                    if text.isprintable() and len(text) > 1:
                        found.append(text)
                        continue
                except UnicodeDecodeError:
                    pass
                if depth < 6:
                    found += strings(v, depth + 1)
    except (ValueError, IndexError, struct.error):
        pass
    return found


def floats(payload):
    values = []
    for n, w, v in parse(payload):
        if n == 1 and w == 2:
            values += [struct.unpack_from("<f", v, i)[0] for i in range(0, len(v) - 3, 4)]
        elif n == 1 and w == 5:
            values.append(struct.unpack("<f", v)[0])
    status = next((v for n, w, v in parse(payload) if n == 2 and w == 0), None)
    return values, status


def factory(ints, kind=4):
    return field(1, 0, kind) + field(2, 2, b"".join(struct.pack("<i", x) for x in ints))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("lookup", "attrs", "stream"))
    ap.add_argument("types", nargs="+")
    ap.add_argument("--seconds", type=float, default=10)
    ap.add_argument("--rate", type=float)
    ap.add_argument("--screen-on", action="store_true")
    ap.add_argument("--brightness", type=int)
    ap.add_argument("--all-suids", action="store_true")
    args = ap.parse_args()
    ssc = Ssc()
    fmt = lambda s: f"{s[0]:#018x}/{s[1]:#018x}"

    for data_type in args.types:
        suids = lookup(ssc, data_type)
        print(f"{data_type}: {len(suids)} SUID(s) " + " ".join(fmt(s) for s in suids), flush=True)
        if args.command == "lookup" or not suids:
            continue
        if args.command == "attrs":
            for s in suids:
                ssc.send(s, MSG_ATTR_REQ)
                deadline = time.time() + 3
                while time.time() < deadline:
                    for kind, suid, mid, payload in ssc.receive(0.5) or []:
                        if kind == "event" and mid == MSG_ATTR_RESP and suid == s:
                            print(f"  {fmt(s)}: " + " | ".join(strings(payload)), flush=True)
                            deadline = 0
            continue
        targets = suids if args.all_suids else suids[:1]
        for s in targets:
            if args.screen_on:
                ssc.send(s, MSG_SCREEN, factory([2, 1, 0]))
                ssc.send(SSC_CORE, MSG_SCREEN, factory([3, 1]))
            if args.brightness is not None:
                ssc.send(s, MSG_BRIGHTNESS, factory([args.brightness], kind=2))
            if args.rate:
                ssc.send(s, MSG_ENABLE_CONT, field(1, 5, struct.unpack("<I", struct.pack("<f", args.rate))[0]))
            else:
                ssc.send(s, MSG_ENABLE_CHANGE)
        start = time.time()
        count = 0
        while time.time() - start < args.seconds:
            for kind, suid, mid, payload in ssc.receive(0.5) or []:
                t = time.time() - start
                if kind == "event" and mid == MSG_EVENT and suid in targets:
                    values, status = floats(payload)
                    count += 1
                    print(f"{t:7.2f}s {fmt(suid)} 1025 {['%.2f' % v for v in values]} status={status}", flush=True)
                elif kind == "event":
                    print(f"{t:7.2f}s {fmt(suid) if suid and suid[0] is not None else '?'} msg {mid} "
                          f"{bytes(payload).hex()[:80]}", flush=True)
                else:
                    print(f"{t:7.2f}s {kind} msg {mid:#x} {payload}", flush=True)
        for s in targets:
            ssc.send(s, MSG_DISABLE)
        print(f"{data_type}: {count} measurement(s) in {args.seconds:.0f} s", flush=True)


if __name__ == "__main__":
    main()
