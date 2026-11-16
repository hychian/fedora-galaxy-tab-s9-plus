import sys, glob
from PIL import Image
import numpy as np
from scipy import ndimage
def strip(d, out, n=8):
    fs = sorted(glob.glob(d + "/*.png"), key=lambda f: int(f.split(".")[-2]))[4::4][:n]
    cols = []
    for f in fs:
        im = Image.open(f).convert("RGB"); a = np.asarray(im).astype(int)
        orange = (a[...,0] > 150) & (a[...,1] < 120) & (a[...,2] < 70)
        xs = np.where(orange.sum(0) > 20)[0]
        x0 = int(np.median(xs)) if len(xs) else im.width - 150
        cols.append(im.crop((x0 - 90, 60, x0 + 90, 1700)).resize((120, 1093)))
    sheet = Image.new("RGB", (120 * len(cols), 1093))
    for i, c in enumerate(cols): sheet.paste(c, (i * 120, 0))
    sheet.save(out)
strip(sys.argv[1], sys.argv[2])
