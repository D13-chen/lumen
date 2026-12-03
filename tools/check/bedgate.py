"""Under-bed contact gate (round 3 item 4, 2026-12-02): the floor seen under the bed must be >= 30% darker than open floor beside it.
Input: the closeup.py view '床底' (walk camera, vfov 55, p (-.95,.42,3.4) look (.5,.08,3.4)). Floor points (world y=0) are projected
with that camera; a point counts only if the ray camera->point misses the bed box above the rail bottom (y .16), so 'under' is floor
really visible under the bed. Also prints the image mean and the darkest-25% mean.
usage: python -X utf8 bedgate.py <img> [overlay.png]"""
import sys, numpy as np
from PIL import Image, ImageDraw
P, LOOK = (-.95, .42, 3.4), (.5, .08, 3.4)
def cam(p, look):
    p = np.array(p); f = np.array(look) - p; f /= np.linalg.norm(f); r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); return p, f, r, np.cross(r, f)
def proj(c, X, W, H):
    p, f, r, u = c; d = X - p; z = d @ f; t = np.tan(np.radians(27.5)); return ((d @ r) / z / (t * W / H) + 1) / 2 * W, (1 - (d @ u) / z / t) / 2 * H, z
def hits(p, X, lo, hi):
    d = X - p; t0 = np.zeros(len(X)); t1 = np.full(len(X), .98)
    for k in range(3):
        with np.errstate(divide='ignore', invalid='ignore'): a = (lo[k] - p[k]) / d[:, k]; b = (hi[k] - p[k]) / d[:, k]
        a, b = np.minimum(a, b), np.maximum(a, b); par = np.abs(d[:, k]) < 1e-9; ins = (p[k] >= lo[k]) & (p[k] <= hi[k])
        a = np.where(par, np.where(ins, -np.inf, np.inf), a); b = np.where(par, np.where(ins, np.inf, -np.inf), b); t0 = np.maximum(t0, a); t1 = np.minimum(t1, b)
    return t0 <= t1
def patch(x0, x1, z0, z1, n=80): return np.stack(np.meshgrid(np.linspace(x0, x1, n), np.linspace(z0, z1, n)), -1).reshape(-1, 2)
BEDBOX = (np.array([-.2, .16, 2.6]), np.array([1.96, 1.3, 4.2]))  # bed incl. the throw/duvet hang, from the rail bottom up
REG = [("床底", patch(.1, 1.7, 2.75, 4.05), (255, 0, 0)), ("旁邊空地板", patch(-.75, -.35, 3.0, 3.8), (0, 255, 0))]
im = Image.open(sys.argv[1]); W, H = im.size; a = np.asarray(im.convert("RGB"), float); L = .2126 * a[..., 0] + .7152 * a[..., 1] + .0722 * a[..., 2]
c = cam(P, LOOK); ov = im.convert("RGB").copy(); dr = ImageDraw.Draw(ov); res = {}
for name, xz, col in REG:
    X = np.c_[xz[:, 0], np.zeros(len(xz)), xz[:, 1]]; ok = ~hits(c[0], X, *BEDBOX); u, v, z = proj(c, X, W, H)
    ok &= (z > 0) & (u >= 0) & (u < W) & (v >= 0) & (v < H); pix = set(zip(u[ok].astype(int), v[ok].astype(int)))
    res[name] = (float(np.mean([L[y, x] for x, y in pix])) if pix else float('nan'), len(pix))
    for x, y in pix: dr.point((x, y), fill=col)
if len(sys.argv) > 2: ov.save(sys.argv[2])
s = np.sort(L.ravel()); q = s[: len(s) // 4].mean(); u, o = res["床底"][0], res["旁邊空地板"][0]
print(f"mean {L.mean():.2f} dark25%mean {q:.2f} | 床底 {u:.2f}(n{res['床底'][1]}) 空地 {o:.2f}(n{res['旁邊空地板'][1]}) | 床底/空地 {u / o - 1:+.1%} -> {'PASS' if u / o - 1 <= -.30 else 'FAIL'}")
