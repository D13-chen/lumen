"""Realistic pilot (2026-12-02): the 4 fixed views of the bedside / window corner, before vs after, as one sheet.
usage: python -X utf8 pilot4.py <out.png> <before-url> <after-url> [label-before] [label-after]
Each view is shot in walk mode at 1280x720 (internal ~954x537), lamp off, curtains open, t=0, seed=0.
"""
import sys, base64, io, json
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
out, U0, U1 = sys.argv[1], sys.argv[2], sys.argv[3]
L0 = sys.argv[4] if len(sys.argv) > 4 else "前"; L1 = sys.argv[5] if len(sys.argv) > 5 else "後"
V = [
    ("床頭正面", {"p": [-.55, 1.4, 3.4], "look": [1.95, .65, 3.4]}),
    ("床頭櫃近拍", {"p": [1.05, 1.0, 2.75], "look": [1.8, .56, 2.3]}),
    ("窗邊與扶手椅", {"p": [.35, 1.45, 1.7], "look": [-1.55, .75, 3.35]}),
    ("門口斜看", {"p": [.75, 1.55, 5.3], "look": [.1, .7, 2.6]}),
]
errs = []
def shoot(b, url):
    pg = b.new_page(viewport={"width": 1280, "height": 720})
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.on("console", lambda m: m.type in ("error", "warning") and "GPU stall" not in m.text and errs.append(m.text[:300]))
    pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    if pg.evaluate("__r2.error"): errs.append("r2 error: " + str(pg.evaluate("__r2.error")))
    pg.click("#walkBtn"); pg.wait_for_function("__r2.walkState().on")
    have = pg.evaluate("Object.keys(__r2.intState())")
    pg.evaluate(f"__r2.set({{ints:{json.dumps({k: 0 for k in have})}}})")
    ims = []
    for name, cam in V:
        for _ in range(2):
            pg.evaluate(f"__r2.set({{cam:{json.dumps(cam)},mode:'grid',tone:'olive',t:0,seed:0}})"); pg.wait_for_timeout(500)
        d = pg.evaluate("document.getElementById('c').toDataURL('image/png')")
        ims.append(Image.open(io.BytesIO(base64.b64decode(d.split(",")[1]))).convert("RGB"))
    pg.close(); return ims
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    A, B = shoot(b, U0), shoot(b, U1)
    b.close()
w, h = A[0].size; pad = 34
sheet = Image.new("RGB", (2 * w, len(V) * (h + pad)), (24, 22, 20)); dr = ImageDraw.Draw(sheet)
try: font = ImageFont.truetype("C:/Windows/Fonts/msjh.ttc", 22)
except Exception: font = ImageFont.load_default()
for i, (name, _) in enumerate(V):
    y = i * (h + pad)
    dr.text((8, y + 5), f"{name}｜{L0}", fill=(230, 225, 215), font=font); dr.text((w + 8, y + 5), f"{name}｜{L1}", fill=(230, 225, 215), font=font)
    sheet.paste(A[i], (0, y + pad)); sheet.paste(B[i], (w, y + pad))
    A[i].save(out.replace(".png", f"-{i}a.png")); B[i].save(out.replace(".png", f"-{i}b.png"))
sheet.save(out); print("saved", out, sheet.size)
print("errors:", errs or "[]")
