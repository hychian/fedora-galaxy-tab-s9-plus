#!/usr/bin/env python3
"""switchholes.py DIR — per frame, dark pixels inside the stadium shape of each
orange (active) switch track. 0 = intact switches."""
import sys, glob
import numpy as np
from PIL import Image
from scipy import ndimage
tot = []
for f in sorted(glob.glob(sys.argv[1] + "/*.png"), key=lambda f: int(f.split(".")[-2])):
    a = np.asarray(Image.open(f).convert("RGB")).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    orange = (r > 150) & (g < 120) & (b < 70) & (r - g > 80)
    lab, n = ndimage.label(orange)
    holes = 0; switches = 0
    for sl in ndimage.find_objects(lab):
        h = sl[0].stop - sl[0].start; w = sl[1].stop - sl[1].start
        if not (30 <= h <= 90 and 1.3 * h <= w <= 2.6 * h):
            continue
        switches += 1
        y, x = np.mgrid[sl[0], sl[1]]
        cy = sl[0].start + h / 2 - 0.5; rad = h / 2 - 3
        lx = sl[1].start + h / 2; rx = sl[1].stop - h / 2
        cxs = np.clip(x, lx, rx)
        inside = (x - cxs) ** 2 + (y - cy) ** 2 <= rad ** 2
        lum = (0.3 * r[sl] + 0.59 * g[sl] + 0.11 * b[sl])
        sat = (np.maximum(np.maximum(r[sl], g[sl]), b[sl]) - np.minimum(np.minimum(r[sl], g[sl]), b[sl]))
        holes += int(((lum < 90) & (sat < 25) & inside).sum())
    tot.append(holes)
    print(f.rsplit("/", 1)[1], "switches", switches, "hole px", holes)
print("frames with holes:", sum(1 for t in tot if t > 0), "of", len(tot), " total px:", sum(tot))
