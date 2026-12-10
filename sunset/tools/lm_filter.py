"""Denoise and encode the baked lightmaps (issue #100).

usage: python -X utf8 night/tools/lm_filter.py night/bake/<run> [radius=6] [sigma_pos_cm=3]
Reads raw_moon.npy, raw_lamp.npy (float RGBA, Blender pixel order: bottom row first) and the guides raw_pos.npy / raw_nrm.npy.
Filter: 3x3 median (fireflies), then a cross-bilateral filter in atlas space whose weights come from world position and
normal, so it only averages texels of the same surface: islands that sit next to each other in the atlas never mix.
Writes lm_moon.png / lm_lamp.png (v = (x/S)^(1/2.2), flipped to image order) and lm.json {res, moon: S, lamp: S}."""
import sys, os, json
import numpy as np
from PIL import Image

D = sys.argv[1]; R = int(sys.argv[2]) if len(sys.argv) > 2 else 6; SP = (float(sys.argv[3]) if len(sys.argv) > 3 else 3) / 100
pos = np.load(os.path.join(D, "raw_pos.npy"))[..., :3]; nrm = np.load(os.path.join(D, "raw_nrm.npy"))[..., :3]
nrm /= np.maximum(np.linalg.norm(nrm, axis=2, keepdims=True), 1e-6)

def sh(a, dy, dx): return np.roll(np.roll(a, dy, 0), dx, 1)

def filt(px):
    rgb = px[..., :3].astype(np.float32); valid = (px[..., 3] > 0).astype(np.float32)
    rgb = np.median(np.stack([sh(rgb, dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)]), axis=0)
    acc = np.zeros_like(rgb); ws = np.zeros(rgb.shape[:2], np.float32)
    for dy in range(-R, R + 1):
        for dx in range(-R, R + 1):
            if dx * dx + dy * dy > R * R: continue
            p2 = sh(pos, dy, dx); n2 = sh(nrm, dy, dx)
            dp = ((p2 - pos) ** 2).sum(2)
            nd = np.clip((n2 * nrm).sum(2), 0, 1) ** 16
            w = np.exp(-dp / (2 * SP * SP)) * nd * sh(valid, dy, dx) * np.exp(-(dx * dx + dy * dy) / (2 * (R / 2) ** 2))
            acc += sh(rgb, dy, dx) * w[..., None]; ws += w
    out = np.where(ws[..., None] > 1e-6, acc / np.maximum(ws, 1e-6)[..., None], rgb)
    return out, valid > 0

meta = {}
for name in ("moon", "lamp"):
    px = np.load(os.path.join(D, f"raw_{name}.npy")); rgb, valid = filt(px)
    S = float(np.percentile(rgb[valid].max(axis=1), 99.7))
    v = (np.clip(rgb / S, 0, 1) ** (1 / 2.2) * 255 + .5).astype(np.uint8)[::-1]
    Image.fromarray(v, "RGB").save(os.path.join(D, f"lm_{name}.png"), optimize=True)
    meta[name] = S; print(name, "S", round(S, 4), "size", os.path.getsize(os.path.join(D, f"lm_{name}.png")))
meta["res"] = int(pos.shape[0])
json.dump(meta, open(os.path.join(D, "lm.json"), "w"), indent=1)
