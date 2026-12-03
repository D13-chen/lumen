"""Bedroom close-ups for before/after sheets (2026-12-02 round 2): coat stand (the user's phone angle, portrait), bed, throw, wardrobe
with its door open, curtains. usage: python -X utf8 closeup.py <outdir> <prefix> [name filter]
"""
import sys, base64, json, os
from playwright.sync_api import sync_playwright
out, pre = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
url = os.environ.get("R2URL", "http://localhost:8772/round2-threejs.html")  # R2URL: shoot another build (e.g. the previous release) with the same views
V = [  # (name, viewport, cam, ints)
    ("衣帽架-手機", (390, 844), {"p": [-.45, 1.45, 3.95], "look": [1.74, 1.0, 5.3]}, {}),
    ("衣帽架-近", (1280, 900), {"p": [.85, 1.35, 4.35], "look": [1.75, 1.15, 5.3]}, {}),
    ("衣帽架-底座", (1280, 900), {"p": [1.25, .32, 4.75], "look": [1.76, .06, 5.32]}, {}),  # clip fix 3: feet on the floor, by the skirting
    ("床-床尾", (1280, 900), {"p": [-.85, 1.45, 3.4], "look": [1.0, .55, 3.4]}, {}),
    ("床-側面", (1280, 900), {"p": [-.4, 1.25, 1.9], "look": [.6, .45, 3.6]}, {}),
    ("衣櫃-打開", (1280, 900), {"p": [-.55, 1.45, 3.75], "look": [-1.05, 1.2, 5.3]}, {"door": 1}),
    ("窗簾-拉上", (1280, 900), {"p": [-.2, 1.45, 2.1], "look": [-2, 1.4, 2.1]}, {"curtain": 1}),
    ("窗簾-斜看", (1280, 900), {"p": [-.9, 1.5, 3.3], "look": [-1.9, 1.2, 2.3]}, {"curtain": 1}),
    ("窗簾-拉開", (1280, 900), {"p": [-.9, 1.5, 3.3], "look": [-1.9, 1.2, 2.3]}, {}),
    ("綁帶-全開", (1280, 900), {"p": [-1.25, 1.22, 1.3], "look": [-1.88, 1.0, .74]}, {"curtain": 0}), # clip fix 1: tie-back open / half / closed
    ("綁帶-半開", (1280, 900), {"p": [-1.25, 1.22, 1.3], "look": [-1.88, 1.0, .74]}, {"curtain": 0.5}),
    ("綁帶-全關", (1280, 900), {"p": [-1.25, 1.22, 1.3], "look": [-1.88, 1.0, .74]}, {"curtain": 1}),
    ("綁帶-側全開", (1280, 900), {"p": [-1.35, 1.1, .2], "look": [-1.97, .9, .5]}, {"curtain": 0}), # hook side: the cord hangs on its hook once the curtain is released
    ("綁帶-側半開", (1280, 900), {"p": [-1.35, 1.1, .2], "look": [-1.97, .9, .5]}, {"curtain": 0.5}),
    ("綁帶-側全關", (1280, 900), {"p": [-1.35, 1.1, .2], "look": [-1.97, .9, .5]}, {"curtain": 1}),
    ("綁帶-右全開", (1280, 900), {"p": [-1.25, 1.22, 2.8], "look": [-1.88, 1.0, 3.36]}, {"curtain": 0}),
    # round 3 (2026-12-02): bedside, bedding, rug
    ("床頭櫃A", (1280, 900), {"p": [1.05, 1.0, 2.75], "look": [1.8, .56, 2.3]}, {}),
    ("床頭櫃B", (1280, 900), {"p": [1.0, 1.0, 4.95], "look": [1.75, .58, 4.55]}, {}),
    ("床-毛衣角", (1280, 900), {"p": [.0, 1.15, 5.0], "look": [.6, .42, 4.1]}, {}),
    ("床-折角", (1280, 900), {"p": [.55, 1.45, 4.85], "look": [1.05, .52, 3.95]}, {}),
    ("地毯", (1280, 900), {"p": [.35, 1.75, 5.35], "look": [.1, 0, 3.3]}, {}),
    ("床頭櫃A-抽屜", (1280, 900), {"p": [1.05, 1.0, 2.75], "look": [1.8, .56, 2.3]}, {"drawer": 1}),
    ("衣櫃-上層", (1280, 900), {"p": [-.55, 1.6, 4.0], "look": [-1.05, 1.75, 5.3]}, {"door": 1}),
    ("衣櫃-抽屜", (1280, 900), {"p": [-.75, 1.2, 4.05], "look": [-1.05, .3, 5.3]}, {"door": 1, "wdrawer": 1}),
    ("衣櫃-門影", (1280, 900), {"p": [.3, 1.3, 3.6], "look": [-1.1, .6, 4.9]}, {"door": 1}),
    ("閱讀角", (1280, 900), {"p": [-.45, 1.35, 2.6], "look": [-1.55, .5, 3.6]}, {}),
    ("閱讀角-茶几", (1280, 900), {"p": [-.85, 1.15, 2.55], "look": [-1.6, .5, 3.3]}, {}),
    # round 3 batch 3: walls, ceiling, floor
    # round 3 item 4 (Blender bed): pillows, foot of the bed with the throw
    ("床-枕頭", (1280, 900), {"p": [.75, 1.05, 3.3], "look": [1.7, .58, 3.3]}, {}),
    ("床-床尾毯", (1280, 900), {"p": [-.75, .75, 2.4], "look": [-.1, .35, 3.4]}, {}),
    ("床底", (1280, 720), {"p": [-.95, .42, 3.4], "look": [.5, .08, 3.4]}, {}),  # under-bed contact gate view (bedgate.py)
    ("床頭-畫框", (1280, 900), {"p": [.55, 1.5, 3.3], "look": [2.0, 1.42, 3.3]}, {}),
    ("開關", (1280, 900), {"p": [.42, 1.45, 4.75], "look": [.42, 1.2, 5.6]}, {}),
    ("吊燈-關", (1280, 900), {"p": [-.9, 1.5, 1.0], "look": [.1, 1.6, 3.4]}, {}),
    ("吊燈-開", (1280, 900), {"p": [-.9, 1.5, 1.0], "look": [.1, 1.6, 3.4]}, {"pendant": 1}),
    ("全景-吊燈開", (1280, 900), {"p": [.15, 1.45, 5.2], "look": [.3, 1.1, 2.0]}, {"pendant": 1}),
    ("書-翻開", (1280, 900), {"p": [-1.1, 1.25, 3.2], "look": [-1.546, .62, 3.551]}, {"book": 1}),
    ("書-闔上", (1280, 900), {"p": [-1.1, 1.25, 3.2], "look": [-1.546, .62, 3.551]}, {}),
    ("書-貼合近", (1280, 900), {"p": [-1.25, .64, 3.3], "look": [-1.546, .55, 3.62]}, {}),  # clip fix 2: eye level with the arm
    ("書-翻開近", (1280, 900), {"p": [-1.25, .64, 3.3], "look": [-1.546, .55, 3.62]}, {"book": 1}),
    ("落地燈", (1280, 900), {"p": [-.75, 1.35, 3.6], "look": [-1.8, 1.0, 4.5]}, {}),  # item 6: the Blender floor lamp
    ("落地燈-底座", (1280, 900), {"p": [-1.55, .95, 4.3], "look": [-1.8, .0, 4.52]}, {}),  # item 9: AO under its base
    ("衣櫃-底", (1280, 900), {"p": [-.75, .9, 4.3], "look": [-1.3, .0, 5.0]}, {}),  # item 9: wardrobe foot contact (walk AO)
    ("床頭燈-開", (1280, 900), {"p": [1.25, .95, 2.75], "look": [1.79, .85, 2.19]}, {"lamp": 1, "curtain": 1}),  # item 6: bedside shade lit (curtains drawn)
    ("床頭燈-關", (1280, 900), {"p": [1.25, .95, 2.75], "look": [1.79, .85, 2.19]}, {}),  # item 6: bedside shade off, its rolled rims
    ("小物-鬧鐘", (1280, 900), {"p": [1.0, 1.0, 4.4], "look": [1.66, .56, 4.62]}, {}),  # item 8: alarm_clock_01 on nightstand B
    ("小物-相框", (1280, 900), {"p": [1.0, 1.0, 2.5], "look": [1.85, .62, 2.3]}, {}),  # item 8: standing frame on nightstand A
    ("小物-盆栽", (1280, 900), {"p": [.9, 1.05, 1.0], "look": [.42, .6, .24]}, {}),  # item 8: potted_plant_04 on the sideboard
    ("小物-衣櫃頂", (1280, 900), {"p": [-.3, 1.6, 3.9], "look": [-1.15, 2.1, 5.3]}, {}),  # item 8: basket + vase on the wardrobe
    ("牆-踢腳", (1280, 900), {"p": [1.0, .7, 4.9], "look": [1.99, .1, 5.2]}, {}),  # item 5: skirting crease and wall tone
    ("椅毯-近", (1280, 900), {"p": [-.75, .8, 3.85], "look": [-1.34, .38, 4.2]}, {}),  # item 4: the Blender cloth throw
    ("窗台", (1280, 900), {"p": [-1.0, 1.35, 2.1], "look": [-1.95, .95, 2.1]}, {}),
    ("窗簾綁帶", (1280, 900), {"p": [-.9, 1.3, 1.3], "look": [-1.86, 1.0, .76]}, {}),
    ("地板色差", (1280, 900), {"p": [.3, 1.6, 4.6], "look": [-.2, 0, 2.4]}, {}),
    ("洗衣籃與背包", (1280, 900), {"p": [.35, 1.4, 4.0], "look": [.35, .3, 5.45]}, {}),
    ("植物", (1280, 900), {"p": [-.55, 1.3, 3.85], "look": [-1.42, .4, 4.74]}, {}),
    # round 3 batch 5: sideboard, blinds tilt (blinds mode), near leaves (leaves mode)
    ("邊櫃-開", (1280, 900), {"p": [.8, 1.3, 1.35], "look": [.8, .3, .45]}, {"sideboard": 1}),
    ("邊櫃-關", (1280, 900), {"p": [.8, 1.3, 1.35], "look": [.8, .3, .45]}, {}),
    ("百葉-開", (1280, 900), {"p": [-.2, 1.5, 2.0], "look": [-1.9, 1.5, 2.1], "mode": "blinds"}, {}),
    ("百葉-調暗", (1280, 900), {"p": [-.2, 1.5, 2.0], "look": [-1.9, 1.5, 2.1], "mode": "blinds"}, {"blinds": 1}),
    ("百葉-光斑開", (1280, 900), {"p": [.8, 1.4, 2.4], "look": [.8, 1.0, 0], "mode": "blinds"}, {}),
    ("百葉-光斑暗", (1280, 900), {"p": [.8, 1.4, 2.4], "look": [.8, 1.0, 0], "mode": "blinds"}, {"blinds": 1}),
    ("窗外-近葉", (1280, 900), {"p": [-1.2, 1.5, 2.1], "look": [-2.6, 1.8, 2.1], "mode": "leaves"}, {}),
]
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    for name, (w, h), cam, ints in V:
        md = cam.get("mode", "grid"); cam = {q: v for q, v in cam.items() if q != "mode"}
        if len(sys.argv) > 3 and sys.argv[3] not in name: continue
        pg = b.new_page(viewport={"width": w, "height": h})
        pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
        pg.on("console", lambda m: m.type in ("error", "warning") and "GPU stall" not in m.text and errs.append(m.text[:300]))
        pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
        pg.click("#walkBtn"); pg.wait_for_function("__r2.walkState().on")
        have = pg.evaluate("Object.keys(__r2.intState())")  # an older build lacks newer interactions: leave them out
        all4 = {k: v for k, v in {**{k: 0 for k in have}, **ints}.items() if k in have}
        pg.evaluate(f"__r2.set({{ints:{json.dumps(all4)}}})")
        pg.evaluate(f"__r2.set({{cam:{json.dumps(cam)},mode:'{md}',tone:'olive',t:0,seed:0}})"); pg.wait_for_timeout(700)
        pg.evaluate(f"__r2.set({{cam:{json.dumps(cam)},mode:'{md}',tone:'olive',t:0,seed:0}})")
        d = pg.evaluate("document.getElementById('c').toDataURL('image/png')")
        fn = f"{out}/{pre}-{name}.png"; open(fn, "wb").write(base64.b64decode(d.split(",")[1])); print("saved", fn)
        pg.close()
    b.close()
print("errors:", errs or "[]")
