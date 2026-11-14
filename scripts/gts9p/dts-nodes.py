#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Print nodes (with full path and properties) from a decompiled dts whose
compatible matches a regex.  Usage: dts-nodes.py FILE REGEX"""
import re, sys
lines = open(sys.argv[1]).read().splitlines()
pat = re.compile(sys.argv[2])
stack = []          # (name, start_line)
nodes = []
for i, l in enumerate(lines):
    s = l.strip()
    if s.endswith('{'):
        stack.append((s[:-1].strip(), i))
    elif s.startswith('};'):
        name, st = stack.pop()
        nodes.append(('/'.join(n for n, _ in stack) + '/' + name, st, i))
for path, st, en in sorted(nodes, key=lambda n: n[1]):
    body = lines[st+1:en]
    depth = 0; own = []
    for b in body:
        t = b.strip()
        if t.endswith('{'): depth += 1; continue
        if t.startswith('};'): depth -= 1; continue
        if depth == 0: own.append(t)
    comp = ' '.join(x for x in own if x.startswith('compatible'))
    if pat.search(comp):
        print(f'## {path}  (line {st+1})')
        for x in own: print('   ', x[:200])
