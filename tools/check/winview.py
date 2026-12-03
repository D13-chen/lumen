"""Window-view shots at the user's phone aspect (2340x1080 landscape -> walk UI, internal ~1054x486), 3 poses x modes, plus a bench per pose.
usage: python -X utf8 winview.py <outdir> <prefix> [modes, e.g. grid,leaves] [extra __r2.set JSON] [bench 0/1]
"""
import sys, base64, json
from playwright.sync_api import sync_playwright
out, pre = sys.argv[1], sys.argv[2]
modes = (sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] else "grid,leaves").split(",")
extra = json.loads(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4] else {}
bench = len(sys.argv) > 5 and sys.argv[5] == "1"
url = "http://localhost:8772/round2-threejs.html"
V = [  # the user's three phone screenshots
    ("A-斜看窗", {"p": [.6, 1.45, 4.4], "look": [-1.6, 1.4, 1.3]}),
    ("B-貼窗看外", {"p": [-1.55, 1.45, 1.3], "look": [-2.6, 1.65, 2.6]}),
    ("C-正對窗", {"p": [-1.75, 1.45, 2.4], "look": [-3, 1.55, 2.4]}),
]
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    pg = b.new_page(viewport={"width": 1170, "height": 540})
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.on("console", lambda m: m.type in ("error", "warning") and "GPU stall" not in m.text and errs.append(m.text[:300]))
    pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    pg.click("#walkBtn"); pg.wait_for_timeout(500)
    for m in modes:
        for name, cam in V:
            o = {"cam": cam, "mode": m, "tone": "olive", "t": 0, "seed": 0, **extra}
            pg.evaluate(f"__r2.set({json.dumps(o)})")
            d = pg.evaluate("document.getElementById('c').toDataURL('image/png')")
            fn = f"{out}/{pre}-{m}-{name}.png"
            open(fn, "wb").write(base64.b64decode(d.split(",")[1]))
            print("saved", fn, pg.evaluate("[document.getElementById('c').width, document.getElementById('c').height]"),
                  ("bench " + json.dumps(pg.evaluate("__r2.bench(120)"))) if bench else "")
    print("errors:", (list(dict.fromkeys(errs))[:6]) or "[]"); b.close()
