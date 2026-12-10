"""The duvet's top-surface creases from round2-threejs.html (duvetGeo's wr), ported exactly (same mulberry32 seed 151) so the Blender
duvet's pinned top matches what the throw, sweater, flap and book in the page ride on. Self-test: python bedwr.py (values from node)."""
import math

def mulberry32(a):
    st = [a & 0xFFFFFFFF]
    def r():
        a = (st[0] + 0x6D2B79F5) & 0xFFFFFFFF; st[0] = a
        t = ((a ^ (a >> 15)) * (1 | a)) & 0xFFFFFFFF
        t = (((t + (((t ^ (t >> 7)) * (61 | t)) & 0xFFFFFFFF)) & 0xFFFFFFFF) ^ t)
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296
    return r

XA, XB, ZA, ZB, TOP = -.07, 1.28, 2.63, 4.17, .545
FOLD_S = 1.28 + 4.17 - .42
_rnd = mulberry32(151)
R = []
for _ in range(22):
    x = XA + _rnd() * (XB - XA); z = ZA + .1 + _rnd() * (ZB - ZA - .2); a = _rnd() * math.pi; L = .12 + .35 * _rnd(); s = .02 + .035 * _rnd()
    h = (.008 + .016 * _rnd()); h *= -1 if _rnd() < .25 else 1
    R.append((x, z, a, L, s, h))
clamp = lambda v, a, b: min(b, max(a, v))

# issue #28: a down duvet is puffy: the top rises from the edge over PUFF_R (smoothstep) by PUFF_H, plus box-stitched baffles (~32 x 31 cm,
# Q_H deep). pf is added to the creases, so everything that rides on wr (throw sim, book, sweater, flap) follows it
PUFF_H, PUFF_R, Q_H = .035, .22, .012
def pf(x, z):
    t = clamp(min(x - XA, z - ZA, ZB - z) / PUFF_R, 0, 1); q = (math.sin(math.pi * (x - XA) / .32) ** 2 * math.sin(math.pi * (z - ZA) / .31) ** 2) ** .5
    return t * t * (3 - 2 * t) * (PUFF_H + Q_H * q)

def wr(x, z):
    h = .01 * math.sin(5.1 * x + 2.3 * z) * math.sin(3.7 * z - 1.1 * x + 1)
    for rx, rz, a, L, s, rh in R:
        dx, dz = x - rx, z - rz; ca, sa = math.cos(a), math.sin(a); u = dx * ca + dz * sa; v = -dx * sa + dz * ca
        h += rh * math.exp(-(v * v) / (s * s) - (u * u) / (L * L))
    h += .03 * math.exp(-(((z - 3.05) / .22) ** 2)) * clamp((x - XA) / 1.2, 0, 1) - .012 * math.exp(-(((z - 3.75) / .25) ** 2))
    return h * clamp(min(x - XA, z - ZA, ZB - z) / .12, 0, 1) + pf(x, z)

if __name__ == "__main__":
    ref = [0.0568800, 0.0387627, 0.0229739, 0.0507997]  # issue #28: with pf
    got = [wr(*p) for p in [(0.3, 3.0), (0.9, 3.4), (0.5, 3.9), (1.1, 2.8)]]
    assert all(abs(a - b) < 1e-6 for a, b in zip(ref, got)), got
    print("wr port OK", [round(g, 7) for g in got])
