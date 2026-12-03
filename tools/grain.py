"""Does the film grain stay put, and how strong is it?

Usage: python -X utf8 grain.py --box x0,y0,x1,y1 f0.png f1.png f2.png ...

The files are stills of the same frame (same t) rendered with consecutive
grain seeds, in seed order. The box (pixels) should be a flat, unlit patch of
wall, so almost everything that changes between the files is grain.

Printed numbers:
  amp      grain strength: std(A - B) / sqrt(2) in 8-bit levels, median over
           consecutive pairs. The static picture cancels exactly in A - B.
  drift    for each consecutive pair, the normalised cross-correlation of the
           two grain fields over shifts of -4..4 px. A grain field is the file
           minus the mean of all files. Good grain: every value near 0 (the
           zero-shift value is about -1/(n-1) by construction). Grain that
           slides across the screen: one shift stands out (peak and where).
  pattern  the same correlation of each grain field with itself at nonzero
           shifts: good grain is near 0 everywhere; a hash with visible
           structure shows peaks at its repeat distance.
"""
import sys
import numpy as np
from PIL import Image

R = 4


def load(p, box):
    a = np.asarray(Image.open(p).convert("RGB")).astype(np.float64)
    x0, y0, x1, y1 = box
    return a[y0:y1, x0:x1].mean(2)


def ncc(a, b, dx, dy):
    h, w = a.shape
    A = a[R:h - R, R:w - R]
    B = b[R + dy:h - R + dy, R + dx:w - R + dx]
    A, B = A - A.mean(), B - B.mean()
    return float((A * B).sum() / np.sqrt((A * A).sum() * (B * B).sum()))


def table(a, b, skip0=False):
    out = {}
    for dy in range(-R, R + 1):
        for dx in range(-R, R + 1):
            if skip0 and dx == dy == 0:
                continue
            out[(dx, dy)] = ncc(a, b, dx, dy)
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    i = args.index("--box")
    box = tuple(int(v) for v in args[i + 1].split(","))
    files = args[:i] + args[i + 2:]
    F = [load(p, box) for p in files]
    M = np.mean(F, 0)
    G = [f - M for f in F]
    amps = [np.std(F[k] - F[k + 1]) / np.sqrt(2) for k in range(len(F) - 1)]
    print(f"files {len(F)}, box {box}, amp {np.median(amps):.2f} levels (min {min(amps):.2f}, max {max(amps):.2f})")
    worst = 0
    for k in range(len(G) - 1):
        t = table(G[k], G[k + 1])
        (sx, sy), pk = max(t.items(), key=lambda kv: abs(kv[1]))
        worst = max(worst, abs(pk))
        print(f"drift {k}->{k + 1}: peak {pk:+.3f} at shift ({sx:+d},{sy:+d}), zero-shift {t[(0, 0)]:+.3f}")
    print(f"drift worst |peak| {worst:.3f}")
    pw = 0
    for k, g in enumerate(G):
        t = table(g, g, skip0=True)
        (sx, sy), pk = max(t.items(), key=lambda kv: abs(kv[1]))
        pw = max(pw, abs(pk))
    print(f"pattern worst |r| at nonzero shift {pw:.3f} (shift of the last file's peak: ({sx:+d},{sy:+d}))")
