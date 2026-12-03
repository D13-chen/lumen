"""Walk-mode fade check (2026-12-02 round 2): clicking 走動 and 回到定格 must cover the canvas with #fade (opacity ~1 right
after the click) and clear it again (opacity 0 after ~0.8 s), with the cover sized to the canvas; the canvas pixels are not touched.
usage: python -X utf8 fade.py
"""
import json
from playwright.sync_api import sync_playwright
url = "http://localhost:8772/round2-threejs.html"
errs, res = [], []
JS = """() => { const f = document.getElementById('fade'), c = document.getElementById('c'), a = f.getBoundingClientRect(), b = c.getBoundingClientRect();
  return { op: +getComputedStyle(f).opacity, fit: Math.abs(a.left - b.left) + Math.abs(a.top - b.top) + Math.abs(a.width - b.width) + Math.abs(a.height - b.height) }; }"""
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    r0 = pg.evaluate(JS)
    for step, sel in (("enter", "#walkBtn"), ("exit", "#walkExit")):
        pg.click(sel); a = pg.evaluate(JS); pg.wait_for_timeout(800); z = pg.evaluate(JS)
        r = {"step": step, "op_now": round(a["op"], 3), "op_800ms": round(z["op"], 3), "fit_px": round(a["fit"], 1),
             "pass": a["op"] > .8 and z["op"] == 0 and a["fit"] < 2}
        res.append(r); print(json.dumps(r))
    res.insert(0, {"step": "idle", "op": r0["op"], "pass": r0["op"] == 0}); print(json.dumps(res[0]))
    b.close()
print("errors:", errs or "[]")
print("ALL PASS" if all(r["pass"] for r in res) and not errs else "FAIL")
