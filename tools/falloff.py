"""How fast the unlit part of a picture darkens with distance from the light.

Usage: python -X utf8 falloff.py               -> the user's photos (measure.PHOTOS crops/masks)
       python -X utf8 falloff.py a.png b.png   -> whole frame of each file
       add --wall x0,y0,x1,y1 (fractions of the frame) to measure only that box

Lit pixels are L > .6 (same as measure.stats). For every other pixel the
distance to the nearest lit pixel is taken (cv2 distance transform), in
fractions of the frame width. Pixels are binned by that distance and the
median L of each bin is printed, then three ratios of bin medians:
b1/b2 (.05-.15 over .15-.30), b2/b3 (.15-.30 over .30-.45) and near/far
(.05-.15 over > .45). 1.0 means the dark part is equally bright everywhere;
bigger means it gets darker away from the light.
"""
import sys
from pathlib import Path
import numpy as np
import cv2
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure  # noqa: E402

W = 320
BINS = [(0, .05), (.05, .15), (.15, .30), (.30, .45), (.45, 9)]
NEAR, FAR = 1, 4


def lightness(path, crop=None, masks=()):
    im = Image.open(path).convert("RGB")
    S = measure.S
    ox = oy = 0
    if crop:
        box = tuple(round(v * S) for v in crop)
        im = im.crop(box)
        ox, oy = box[0], box[1]
    w, h = im.size
    k = W / w
    small = np.asarray(im.resize((W, round(h * k)), Image.Resampling.LANCZOS)).astype(np.float64)
    small = cv2.GaussianBlur(small, (0, 0), 1.2)  # grain and texture out
    L = (small.max(2) + small.min(2)) / 510
    keep = np.ones(L.shape, bool)
    for x0, y0, x1, y1 in masks:
        keep[max(0, int((y0 * S - oy) * k)):int((y1 * S - oy) * k) + 1,
             max(0, int((x0 * S - ox) * k)):int((x1 * S - ox) * k) + 1] = False
    return L, keep


def falloff(L, keep, wall=None):
    lit = L > .6
    d = cv2.distanceTransform((~lit).astype(np.uint8), cv2.DIST_L2, 5) / L.shape[1]
    sel = keep & ~lit
    if wall:
        h, w = L.shape
        x0, y0, x1, y1 = wall
        box = np.zeros_like(sel)
        box[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)] = True
        sel &= box
    meds = []
    for a, b in BINS:
        m = sel & (d >= a) & (d < b)
        meds.append((float(np.median(L[m])), int(m.sum())) if m.sum() >= 30 else (None, int(m.sum())))
    q = lambda i, j: meds[i][0] / meds[j][0] if meds[i][0] and meds[j][0] else None
    return dict(lit=float(lit[keep].mean()), meds=meds, ratios=(q(1, 2), q(2, 3), q(NEAR, FAR)))


def row(name, r):
    cells = " | ".join("—" if v is None else f"{v:.3f} ({n})" for v, n in r["meds"])
    rt = " | ".join("—" if v is None else f"{v:.2f}" for v in r["ratios"])
    return f"| {name} | {100 * r['lit']:.1f}% | {cells} | {rt} |"


if __name__ == "__main__":
    args = sys.argv[1:]
    wall = None
    if "--wall" in args:
        i = args.index("--wall")
        wall = tuple(float(v) for v in args[i + 1].split(","))
        del args[i:i + 2]
    items = [(Path(p), None, ()) for p in args] or \
        [(measure.ROOT / k, c, m) for k, (c, m) in measure.PHOTOS.items()]
    head = " | ".join(f"d {a:.2f}–{b:.2f}" if b < 9 else f"d > {a:.2f}" for a, b in BINS)
    print(f"| 圖 | 亮區占比 | {head} | b1/b2 | b2/b3 | 近/遠 |")
    print("|---|---|" + "---|" * len(BINS) + "---|---|---|")
    for p, c, m in items:
        print(row(p.stem, falloff(*lightness(p, c, m), wall)))
