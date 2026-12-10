"""Measure fixed regions of the three dusk screenshots (mean sRGB, HSV saturation, luma).

usage: python -X utf8 tools/measure_shots.py [prefix=T1] [--json out.json]

Reads renders/<prefix>-1-window.png, <prefix>-2-bed.png, <prefix>-3-shelf.png
(1280x760 game captures). For each box below it reports the mean R,G,B in 0-255
sRGB (plain pixel average, no colour-space conversion), the mean HSV saturation
(0-1, computed per pixel) and luma Y = 0.2126R + 0.7152G + 0.0722B (0-255, from
the mean RGB, no linearisation). Boxes are clamped to the image bounds.
Prints a table, the wall target check and any warnings; optionally writes JSON.
Exits 1 if any of the three images is missing.
"""

import argparse, json, os, sys
import numpy as np
from PIL import Image

SHOTS = {1: "-1-window.png", 2: "-2-bed.png", 3: "-3-shelf.png"}
BOXES = {
    1: {
        "wall_L": (100, 120, 420, 380),
        "floor": (800, 640, 1100, 740),
    },
    2: {
        "wall_L": (150, 150, 450, 400),
        "wall_R": (1100, 150, 1250, 400),
        "duvet": (430, 650, 820, 735),
        "floor": (900, 670, 1200, 740),
        "ceiling": (300, 10, 900, 80),
    },
    3: {
        "wall_L": (300, 80, 430, 330),
        "spot": (500, 540, 740, 620),
        "shelf_wood": (480, 486, 750, 500),
    },
}
WALL_TARGET = (203, 196, 182)
WALL_IMAGE = 2
DUVET_GAP = 12.0
SAT_LIMIT = 0.40


def measure(path, boxes):
    arr = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64)
    h, w = arr.shape[:2]
    out = {}
    for name, (x0, y0, x1, y1) in boxes.items():
        cx0, cy0 = max(0, x0), max(0, y0)
        cx1, cy1 = min(w, x1), min(h, y1)
        if cx1 <= cx0 or cy1 <= cy0:
            raise SystemExit(f"box {name} is outside image bounds: {path}")
        px = arr[cy0:cy1, cx0:cx1]
        rgb = px.reshape(-1, 3).mean(axis=0)
        mx = px.max(axis=2)
        mn = px.min(axis=2)
        sat = float(np.where(mx > 0, (mx - mn) / np.maximum(mx, 1.0), 0.0).mean())
        y = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
        out[name] = {"rgb": [round(float(v), 2) for v in rgb], "s": round(sat, 4), "y": round(float(y), 2)}
    return out


def main():
    ap = argparse.ArgumentParser(description="Measure fixed boxes in the dusk screenshots.")
    ap.add_argument("prefix", nargs="?", default="T1")
    ap.add_argument("--json", dest="json_path")
    a = ap.parse_args()

    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data = {}
    for idx, suffix in SHOTS.items():
        path = os.path.join(base, "renders", a.prefix + suffix)
        if not os.path.isfile(path):
            raise SystemExit(f"missing image: {path}")
        data[idx] = measure(path, BOXES[idx])

    print(f"{'img':<4}{'box':<12}{'R':>8}{'G':>8}{'B':>8}{'S':>8}{'Y':>8}")
    for idx in SHOTS:
        for name, m in data[idx].items():
            r, g, b = m["rgb"]
            print(f"{idx:<4}{name:<12}{r:>8.1f}{g:>8.1f}{b:>8.1f}{m['s']:>8.3f}{m['y']:>8.1f}")

    warnings = []
    beds = data.get(WALL_IMAGE, {})
    walls = [beds[k] for k in ("wall_L", "wall_R") if k in beds]
    if walls:
        wall = np.array([m["rgb"] for m in walls]).mean(axis=0)
        diff = wall - np.array(WALL_TARGET, dtype=np.float64)
        print(f"\nwall target {WALL_TARGET}: measured ({wall[0]:.1f}, {wall[1]:.1f}, {wall[2]:.1f})"
              f" diff ({diff[0]:+.1f}, {diff[1]:+.1f}, {diff[2]:+.1f})")
        wall_y = float(np.mean([m["y"] for m in walls]))
        duvet = beds.get("duvet")
        if duvet is not None:
            gap = duvet["y"] - wall_y
            print(f"duvet Y {duvet['y']:.1f} vs wall Y {wall_y:.1f}: gap {gap:+.1f} (need >= {DUVET_GAP:.1f})")
            if gap < DUVET_GAP:
                warnings.append("DUVET_TOO_CLOSE")
                print("WARNING: DUVET_TOO_CLOSE")

    for idx in SHOTS:
        for name, m in data[idx].items():
            if name in ("floor", "shelf_wood") and m["s"] > SAT_LIMIT:
                if "WOOD_TOO_SATURATED" not in warnings:
                    warnings.append("WOOD_TOO_SATURATED")
                print(f"WARNING: WOOD_TOO_SATURATED img{idx} {name} S={m['s']:.3f} > {SAT_LIMIT:.2f}")
    if not warnings:
        print("warnings: none")

    if a.json_path:
        os.makedirs(os.path.dirname(os.path.abspath(a.json_path)), exist_ok=True)
        with open(a.json_path, "w", encoding="utf-8") as f:
            json.dump({"prefix": a.prefix, "images": data, "wall_target": WALL_TARGET,
                       "warnings": warnings}, f, indent=1)
        print(f"wrote {a.json_path}")


if __name__ == "__main__":
    main()
