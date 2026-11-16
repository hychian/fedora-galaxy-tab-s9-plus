#!/usr/bin/env python3
"""holes.py DIR — count broken (two-colour) pixel rows in the plain area of
the gsklive window, per captured frame. 0 = clean."""
import sys, glob
from PIL import Image
from collections import Counter
for f in sorted(glob.glob(sys.argv[1] + "/*.png")):
    im = Image.open(f).convert("RGB"); w, h = im.size
    px = im.load(); bad = 0
    for y in range(int(__import__("os").environ.get("Y0", "120")), 1450):
        c = Counter(px[x, y] for x in range(700, 2200, 2))
        top = c.most_common(2)
        if len(top) == 2 and top[1][1] > 0.08 * 750 and top[0][1] > 0.08 * 750: bad += 1
    print(f.rsplit("/", 1)[1], "broken rows:", bad)
