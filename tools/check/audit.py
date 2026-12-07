"""step 4 close-up audit: every grab item from standing and seated height, the furniture from standing, seated and crouched. usage: audit.py outdir"""
import sys, base64, json, math, io, os
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
FUR = {"床": ([.9, .45, 3.4], 1.9), "床頭櫃A": ([1.75, .35, 2.27], 1.0), "床頭櫃B": ([1.75, .35, 4.52], 1.0), "衣櫃": ([-1.05, 1.0, 5.3], 1.7),
       "扶手椅": ([-1.42, .5, 3.88], 1.2), "邊櫃": ([.8, .4, .3], 1.3), "房門": ([.2, 1.0, 5.55], 1.6), "窗": ([-1.95, 1.4, 2.9], 1.6),
       "洗衣籃": ([-.45, .3, 5.3], .9), "衣帽架": ([1.66, 1.0, 5.3], 1.4), "小圓桌": ([-1.58, .5, 3.15], 1.0)}
def cam(c, d, eye, az):
    dx, dz = 0 - c[0], 3.0 - c[2]; a = math.atan2(dz, dx) + az
    p = [c[0] + math.cos(a) * d, eye, c[2] + math.sin(a) * d]; p[0] = min(1.92, max(-1.88, p[0])); p[2] = min(5.5, max(.08, p[2]))
    return {"p": p, "look": c}
font = ImageFont.truetype("C:/Windows/Fonts/msjh.ttc", 22)
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge"); pg = b.new_page(viewport={"width": 1280, "height": 800}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.goto("http://localhost:8773/round2-threejs.html"); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    pg.click("#walkBtn"); pg.wait_for_function("__r2.walkState().on"); pg.wait_for_timeout(5000)
    shots = []
    for n in pg.evaluate("__r2.grab.list()"):
        s = pg.evaluate(f"__r2.grab.state('{n}')"); c = [s["p"][0], (s["base"] + s["top"]) / 2, s["p"][2]]
        r = max(.12, s["top"] - s["base"], s["bb"][2] - s["bb"][0], s["bb"][3] - s["bb"][1])
        shots += [(f"{n}-站", cam(c, .5 + r * 1.6, 1.45, 0)), (f"{n}-坐", cam(c, .35 + r * 1.3, max(c[1] + .25, .8), .5))]
    for n, (c, d) in FUR.items():
        shots += [(f"{n}-站", cam(c, d, 1.5, 0)), (f"{n}-坐", cam(c, d * .8, 1.1, .45)), (f"{n}-蹲", cam(c, d * .7, .55, -.45))]
    tiles = []
    for name, cm in shots:
        for _ in range(2): pg.evaluate(f"__r2.set({{cam:{json.dumps(cm)},mode:'grid',tone:'olive',t:0,seed:0}})"); pg.wait_for_timeout(250)
        d = pg.evaluate("document.getElementById('c').toDataURL('image/jpeg', .9)"); im = Image.open(io.BytesIO(base64.b64decode(d.split(",")[1]))).convert("RGB")
        im.save(f"{out}/{name}.jpg"); t = im.resize((480, int(480 * im.height / im.width))); ImageDraw.Draw(t).text((8, 6), name, fill=(255, 230, 120), font=font); tiles.append(t)
    w, h = tiles[0].size
    for k in range(0, len(tiles), 12):
        sh = Image.new("RGB", (w * 4, h * 3)); [sh.paste(t, (i % 4 * w, i // 4 * h)) for i, t in enumerate(tiles[k:k + 12])]; sh.save(f"{out}/_sheet{k // 12:02d}.jpg", quality=85)
    print(len(shots), "shots", "errors", errs); b.close()
