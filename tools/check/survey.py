"""Viewpoint survey for walk mode: renders free-camera views at the walk internal size (16:9, ~640x800 pixels worth) on the real GPU.
usage: python -X utf8 survey.py <outdir> <prefix> [mode] [extra __r2.set JSON] [view indices, e.g. 1,3]
"""
import sys, base64, json
from playwright.sync_api import sync_playwright
out, pre = sys.argv[1], sys.argv[2]; mode = sys.argv[3] if len(sys.argv) > 3 else "grid"
extra = json.loads(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4] else {}
only = {int(i) for i in sys.argv[5].split(",")} if len(sys.argv) > 5 else None
import os; url = os.environ.get("R2URL", "http://localhost:8772/round2-threejs.html")  # R2URL: shoot another build with the same views
V = [
    ("0-定格位置", {"p": [.15, 1.45, 5.2], "look": [.15, 1.31, 0]}),
    ("1-轉身看前牆", {"p": [.2, 1.45, 1.6], "look": [.2, 1.3, 5.6]}),
    ("2-面向窗", {"p": [-.5, 1.45, 2.1], "look": [-2, 1.6, 2.1]}),
    ("3-看天花板", {"p": [-.6, 1.45, 3.0], "look": [-.9, 3.2, 2.2]}),
    ("4-貼近後牆", {"p": [-.7, 1.45, .32], "look": [-.7, 1.3, 0]}),
    ("5-邊櫃旁", {"p": [1.75, 1.45, .95], "look": [.85, .55, .2]}),
    ("6-走進光束", {"p": [-1.3, 1.45, 1.5], "look": [-2, 1.85, 2.5]}),
    ("7-光束裡回看房間", {"p": [-1.5, 1.45, 1.2], "look": [1.5, 1.0, 3.5]}),
    # 2026-12-02 bedroom views (planned in docs/寢室設計.md; bed headboard on the right wall x=2, z 2.6..4.2)
    ("8-床尾看床頭", {"p": [-.85, 1.45, 3.4], "look": [2, .75, 3.4]}),
    ("9-門口看床", {"p": [-.3, 1.45, 5.3], "look": [1.6, .65, 2.9]}),
    ("10-坐床看窗", {"p": [1.1, 1.05, 3.6], "look": [-2, 1.45, 2.1]}),
    ("11-閱讀角", {"p": [-.4, 1.45, 2.2], "look": [-1.7, .75, 4.6]}),
    ("12-床頭櫃近看", {"p": [.9, 1.2, 1.7], "look": [1.75, .55, 2.3]}),
    ("13-衣櫃前牆", {"p": [-.45, 1.45, 2.5], "look": [-1.35, 1.2, 5.6]}),
]
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.on("console", lambda m: m.type in ("error", "warning") and "GPU stall" not in m.text and errs.append(m.text[:300]))
    pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    for i, (name, cam) in enumerate(V):
        if only is not None and i not in only: continue
        o = {"cam": cam, "mode": mode, "tone": "olive", "t": 0, "seed": 0, **extra}
        pg.evaluate(f"__r2.set({json.dumps(o)})")
        d = pg.evaluate("document.getElementById('c').toDataURL('image/png')")
        fn = f"{out}/{pre}-{name}.png"
        open(fn, "wb").write(base64.b64decode(d.split(",")[1])); print("saved", fn, pg.evaluate("__r2.walkState()"))
    print("errors:", errs or "[]"); b.close()
