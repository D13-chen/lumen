"""Measure photos with the same stats() as calibration/index.html.

Usage: python -X utf8 measure.py            -> measures the PHOTOS table below
       python -X utf8 measure.py a.jpg b.jpg -> whole frame of each file

Crop and mask rectangles are in the coordinates of the 981x2000 preview of a
1080x2202 phone screenshot (scale 1.1009); they cut away the story UI, music
stickers and hearts so only the photo is measured.
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent / "photos" / "2026-12-01-限動截圖"
S = 1080 / 981

# name: (crop x0,y0,x1,y1 , [mask rects])
PHOTOS = {
    "2026-01-24-漢堡店牆面窗影.jpg": ((0, 270, 981, 1490), [(780, 1385, 935, 1430)]),
    "2026-01-20-人影與門光.jpg": ((0, 210, 981, 1690), [(55, 235, 280, 510), (225, 1465, 320, 1555)]),
    "2026-01-19-走廊與樓梯間.jpg": ((0, 190, 981, 1690), [(195, 1495, 322, 1635)]),
    "2025-08-24-壁畫與窗格光.jpg": ((0, 280, 981, 1690), [(185, 1505, 300, 1585)]),
    "2025-05-03-百葉窗光條.jpg": ((0, 210, 981, 1690), [(65, 1395, 300, 1670)]),
}
MW = 160

# Round-1 bands, copied from calibration/index.html BANDS (lines 487-499).
# The page's 11th band, dL >= .35, is measured on the wall light patch vs. the
# wall shadow region, so it is left out here: whole-frame hlL - shL averages
# only L>.6 and .04<L<.3 pixels, so it is above ~.3 by construction and
# .46-.72 whenever hlL and shL are inside their bands (round-1 renders A/B/C
# give .55/.55/.56); it would pass vacuously.
INF = float("inf")
BANDS = [("L50", .37, .51), ("dark", 17, 31), ("hi", -INF, 7), ("white", -INF, .5),
         ("warm", 16, 37), ("S50", .11, .23), ("hlL", .68, .86), ("hlRB", 10, 75),
         ("shL", .14, .22), ("shRB", None, None)]
SHRB = {"olive": (5, 32), "teal": (-30, -2)}


def stats(rgb, keep):
    r, g, b = (rgb[..., i].astype(np.float64) for i in range(3))
    mx, mn = np.maximum(np.maximum(r, g), b), np.minimum(np.minimum(r, g), b)
    l = (mx + mn) / 510
    r, g, b, mx, mn, l = (a[keep] for a in (r, g, b, mx, mn, l))
    n = l.size
    sh = (l > .04) & (l < .3)
    hl = l > .6
    sv = l > .1
    d = (mx - mn)[sv] / 255
    den = 1 - np.abs(2 * l[sv] - 1)
    S_ = np.where(d == 0, 0, d / np.maximum(den, 1e-9))
    q = lambda a, p: float(np.sort(a)[int(a.size * p)]) if a.size else None
    avg = lambda m: np.array([r[m].mean(), g[m].mean(), b[m].mean()]) if m.any() else None
    Lc = lambda c: (c.max() + c.min()) / 510 if c is not None else None
    hexc = lambda c: "#%02x%02x%02x" % tuple(int(round(v)) for v in c) if c is not None else "—"
    shc, hlc = avg(sh), avg(hl)
    hlL, shL = Lc(hlc), Lc(shc)
    return dict(L50=q(l, .5), L95=q(l, .95), dark=round(100 * (l < .2).mean()),
                hi=round(100 * (l > .85).mean()), white=100 * (l > .97).mean(),
                warm=round(float((r - b).mean())), S50=q(S_, .5),
                hlL=hlL, hlRB=None if hlc is None else hlc[0] - hlc[2], hl=hexc(hlc),
                shL=shL, shRB=None if shc is None else shc[0] - shc[2], sh=hexc(shc),
                dL=None if hlL is None or shL is None else hlL - shL, n=n)


def load(path, crop=None, masks=()):
    im = Image.open(path).convert("RGB")
    if crop:
        box = tuple(round(v * S) for v in crop)
        im = im.crop(box)
        ox, oy = box[0], box[1]
    else:
        ox = oy = 0
    w, h = im.size
    mh = round(h * MW / w)
    small = np.asarray(im.resize((MW, mh), Image.Resampling.LANCZOS))
    keep = np.ones((mh, MW), bool)
    k = MW / w
    for x0, y0, x1, y1 in masks:
        keep[max(0, int((y0 * S - oy) * k)):int((y1 * S - oy) * k) + 1,
             max(0, int((x0 * S - ox) * k)):int((x1 * S - ox) * k) + 1] = False
    return small, keep


def row(name, st):
    f = lambda v, d=2: "—" if v is None else f"{v:.{d}f}"
    return (f"| {name} | {f(st['L50'])} | {f(st['L95'])} | {st['dark']} | {st['hi']} | {f(st['white'],1)} | "
            f"{f(st['S50'])} | {st['warm']} | {f(st['hlL'])} / {f(st['hlRB'],0)} `{st['hl']}` | "
            f"{f(st['shL'])} / {f(st['shRB'],0)} `{st['sh']}` |")


def band_check(st):
    """Return (passes, fails) against round-1 bands; shRB passes if in either tone band."""
    ok, bad = [], []
    for k, lo, hi in BANDS:
        v = st[k]
        if k == "shRB":
            tone = next((t for t, (a, b) in SHRB.items() if v is not None and a <= v <= b), None)
            (ok if tone else bad).append(f"shRB({tone})" if tone else f"shRB {v:.0f}")
            continue
        good = v is not None and lo <= v <= hi
        (ok if good else bad).append(k if good else f"{k} {v:.2f}" if isinstance(v, float) else f"{k} {v}")
    return ok, bad


if __name__ == "__main__":
    print("| 照片 | L50 | L95 | 暗部% | 高光% | 純白% | S50 | warm | 亮部 L / R−B 平均色 | 陰影 L / R−B 平均色 |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    items = [(Path(p), None, ()) for p in sys.argv[1:]] or [(ROOT / k, c, m) for k, (c, m) in PHOTOS.items()]
    results = [(p.stem, stats(*load(p, c, m))) for p, c, m in items]
    for name, st in results:
        print(row(name, st))
    print("\n| 照片 | 整張 ΔL（僅參考） | 第一輪範圍內 | 超出的項目 |")
    print("|---|---|---|---|")
    for name, st in results:
        ok, bad = band_check(st)
        dl = st["dL"]
        print(f"| {name} | {'—' if dl is None else f'{dl:.2f}'} | {len(ok)}/{len(BANDS)} | {'; '.join(bad) or '—'} |")
