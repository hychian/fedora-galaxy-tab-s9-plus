#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Flatten a DTB into 'path<TAB>prop<TAB>value' lines (phandles resolved to
node paths) so two boards' merged stock trees can be diffed textually.
Usage: fdt-flat.py FILE.dtb > out.txt  (pure-Python FDT parser, no libfdt)"""
import struct, sys
d = open(sys.argv[1], 'rb').read()
magic, total, off_struct, off_strings, off_rsv, ver, lcv, bcpu, sz_str, sz_struct = struct.unpack_from('>10I', d, 0)
def s(o): return d[off_strings+o:d.index(b'\0', off_strings+o)].decode()
p = off_struct; stack = []; nodes = {}; order = []
while True:
    tok = struct.unpack_from('>I', d, p)[0]; p += 4
    if tok == 1:
        e = d.index(b'\0', p); name = d[p:e].decode(); p = (e + 4) & ~3
        stack.append(name); path = '/' + '/'.join(x for x in stack if x)
        nodes[path] = {}; order.append(path)
    elif tok == 2: stack.pop()
    elif tok == 3:
        ln, no = struct.unpack_from('>II', d, p); p += 8
        nodes['/' + '/'.join(x for x in stack if x)][s(no)] = d[p:p+ln]; p = (p + ln + 3) & ~3
    elif tok == 4: continue
    elif tok == 9: break
ph = {struct.unpack('>I', v['phandle'])[0]: k for k, v in nodes.items() if 'phandle' in v}
def fmt(name, v):
    if name in ('phandle', 'linux,phandle'): return None
    segs = v[:-1].split(b'\0') if v[-1:] == b'\0' else None
    if segs and all(x and all(32 <= c < 127 for c in x) for x in segs):
        return ' | '.join(x.decode() for x in v[:-1].split(b'\0'))
    if len(v) % 4 == 0 and v:
        cells = struct.unpack('>%dI' % (len(v)//4), v)
        def r(c): return ('&' + ph[c]) if c in ph else hex(c)
        if name.startswith('pinctrl-') or name.endswith('-supply') or name in ('interrupt-parent', 'memory-region'):
            return ' '.join(r(c) for c in cells)
        if (name.endswith('gpio') or name.endswith('gpios') or name == 'gpio') and len(cells) % 3 == 0:
            return ' '.join(r(c) if i % 3 == 0 else hex(c) for i, c in enumerate(cells))
        return ' '.join(hex(c) for c in cells)
    return v.hex()
for path in order:
    if path.startswith(('/__symbols__', '/__fixups__', '/__local_fixups__')): continue
    for k, v in nodes[path].items():
        f = fmt(k, v)
        if f is not None: print(f'{path}\t{k}\t{f}')
