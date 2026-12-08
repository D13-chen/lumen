"""M3 interaction test (2026-12-02): real mouse clicks and real touch taps on the bedroom's interactive objects in walk mode.
For each object: aim the camera at it, read where its anchor lands on the page, check the proximity hint, press it with a real
mouse click (desktop page) or a touchscreen tap (touch page), wait for the 0..1 state to reach 1, count changed pixels,
press again, check it returns to 0 and the image returns to the start. Also: a drag across an object must not toggle it, and
after everything is switched on, leaving walk mode must give the same fixed frame as before (0 px leak).
usage: python -X utf8 interact.py [outdir]
"""
import sys, base64, io, json
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
out = sys.argv[1] if len(sys.argv) > 1 else "out/interact"
import os; os.makedirs(out, exist_ok=True)
url = "http://localhost:8772/round2-threejs.html"
AIM = {
    "lamp":    {"p": [1.0, 1.45, 1.85], "look": [1.79, .85, 2.19]},
    "curtain": {"p": [-.6, 1.45, 2.1], "look": [-1.86, 1.5, 2.1]},
    "door":    {"p": [-.55, 1.45, 3.5], "look": [-1.05, 1.1, 5.0]},
    "drawer":  {"p": [.95, 1.45, 1.6], "look": [1.53, .39, 2.275]},
    "wdrawer": {"p": [-.7, 1.3, 3.95], "look": [-1.055, .2, 5.04], "pre": {"door": 1}},  # round 3: inside the wardrobe, door opened first
    "pendant": {"p": [.42, 1.45, 4.75], "look": [.42, 1.2, 5.59]},  # round 3: wall switch by the way in, works the ceiling pendant
    "book":    {"p": [-.85, 1.45, 3.25], "look": [-1.546, .6, 3.551]},  # round 3: book face down on the armchair arm
    "sideboard": {"p": [.8, 1.45, 1.6], "look": [.8, .3, .45]},  # round 3 batch 5: sideboard doors open onto dishes, linen, boxes
    "blinds":  {"p": [-.75, 1.5, 2.4], "look": [-1.93, 1.75, 2.92], "mode": "blinds"},  # round 3 batch 5: tilt wand, blinds mode only
}
errs = []
def grab(pg):
    d = pg.evaluate("document.getElementById('c').toDataURL('image/png')")
    return np.asarray(Image.open(io.BytesIO(base64.b64decode(d.split(",")[1]))).convert("RGB")).astype(np.int16)
def changed(a, b, tol=6): return int((np.abs(a - b).max(axis=2) > tol).sum())
MODE = ["grid"]  # the mode the current check runs in (blinds for the wand)
def settle(pg): pg.evaluate(f"__r2.set({{mode:'{MODE[0]}',tone:'olive',t:0,seed:0}})")
def wait_state(pg, k, v):
    try: pg.wait_for_function(f"__r2.intState()['{k}'].s === {v}", timeout=5000)
    except Exception: print("TIMEOUT", k, v, pg.evaluate("JSON.stringify([__r2.intState(), __r2.walkState()])")); raise
def run(pg, kind, res):
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.on("console", lambda m: m.type in ("error", "warning") and "GPU stall" not in m.text and errs.append(m.text[:300]))
    pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    settle(pg); fixed0 = grab(pg)
    if kind == "touch": pg.tap("#walkBtn")
    else: pg.click("#walkBtn")
    pg.wait_for_function("__r2.walkState().on")
    for k, cam in AIM.items():
        pre = cam.get("pre", {}); MODE[0] = cam.get("mode", "grid"); cam = {q: v for q, v in cam.items() if q not in ("pre", "mode")}
        if pre: pg.evaluate(f"__r2.set({{ints:{json.dumps(pre)}}})")
        pg.evaluate(f"__r2.set({{cam:{json.dumps(cam)},mode:'{MODE[0]}',tone:'olive',t:0,seed:0}})")
        pg.wait_for_timeout(150); settle(pg)
        # the pose must be one a walker can stand at: collide() must leave it where it is
        ws = pg.evaluate("__r2.walkState()"); pg.evaluate(f"__r2.walkPose({{p:{json.dumps(ws['p'])},yaw:{ws['yaw']},pitch:{ws['pitch']}}})")
        reach = pg.evaluate("__r2.walkState()")["p"] == ws["p"]; settle(pg)
        sc = pg.evaluate(f"__r2.intScreen('{k}')"); x, y = sc["x"], sc["y"] + 10  # a little under the anchor point, still on the object
        a = grab(pg); r = {"kind": kind, "obj": k, "reachable": reach, "at": [round(x), round(y)], "hint": sc["hint"]}
        if kind == "mouse":
            pg.mouse.move(x, y); pg.wait_for_timeout(50); r["cursor"] = pg.evaluate("getComputedStyle(document.getElementById('c')).cursor")
            # drag across it first: must not toggle
            pg.mouse.down(); pg.mouse.move(x + 40, y, steps=5); pg.mouse.move(x, y, steps=5); pg.mouse.up(); pg.wait_for_timeout(300)
            r["drag_toggled"] = pg.evaluate(f"__r2.intState()['{k}'].to") != 0
            pg.evaluate(f"__r2.set({{cam:{json.dumps(cam)},mode:'{MODE[0]}',tone:'olive',t:0,seed:0}})"); settle(pg); a = grab(pg)
            pg.mouse.click(x, y)
        else: pg.touchscreen.tap(x, y)
        wait_state(pg, k, 1); settle(pg); b = grab(pg); r["px_on"] = changed(a, b)
        Image.fromarray(np.concatenate([a, b], 1).astype(np.uint8)).save(f"{out}/{kind}-{k}.png")
        sc2 = pg.evaluate(f"__r2.intScreen('{k}')"); moved = abs(sc2["x"] - sc["x"]) + abs(sc2["y"] - sc["y"]) > 2
        x, y = sc2["x"], sc2["y"] + (0 if moved else 10)  # #85: the open drawer's front has moved out and its anchor with it; seen edge-on it is a thin strip, so press the anchor itself
        for dx, dy in [(0, 0), (0, -8), (0, -16), (-10, -8), (10, -8), (0, 8), (-14, 0), (14, 0), (0, -24)]:  # #95 the centre action button may cover that point: the nearest spot a click there closes it
            if pg.evaluate(f"__r2.pickAt({x + dx}, {y + dy})").get("int") == k: x, y = x + dx, y + dy; break
        if kind == "mouse": pg.mouse.click(x, y)
        else: pg.touchscreen.tap(x, y)
        wait_state(pg, k, 0); settle(pg); c = grab(pg); r["px_back"] = changed(a, c, 8)  # #93: the walk style quantizes to 40 levels (a step is 6.4/255), so a value on a step edge may flip by one step
        r["pass"] = (r["reachable"] and bool(r["hint"]) and r["px_on"] > 500 and r["px_back"] == 0 and not r.get("drag_toggled", False)
                     and (kind != "mouse" or r["cursor"] == "pointer"))
        res.append(r); print(json.dumps(r, ensure_ascii=False))
        if pre: pg.evaluate(f"__r2.set({{ints:{json.dumps({q: 0 for q in pre})}}})")
        MODE[0] = "grid"
    # leak: everything on, then back to the fixed frame
    pg.evaluate("__r2.set({ints:{lamp:1,curtain:1,door:1,drawer:1,wdrawer:1,pendant:1,book:1,sideboard:1,blinds:1}})"); settle(pg)
    pg.evaluate("__r2.set({walk:false,mode:'grid',tone:'olive',t:0,seed:0})"); settle(pg); fixed1 = grab(pg)
    # a leak is any pixel off by more than 1/255; 1-LSB flicker happens between identical frames (2026-12-02: 2 of 9 runs, 2-9 px, moved between two resettles)
    lk = {"kind": kind, "obj": "fixed-frame-leak", "px": changed(fixed0, fixed1, 1), "px_lsb": changed(fixed0, fixed1, 0), "pass": changed(fixed0, fixed1, 1) == 0}
    if lk["px_lsb"]:  # diagnostics: where, how big, and does it persist after another settle?
        d = np.abs(fixed0 - fixed1).max(axis=2); ys, xs = np.nonzero(d); lk["where"] = [[int(x), int(y), int(d[y, x])] for y, x in zip(ys[:8], xs[:8])]
        settle(pg); lk["px_resettle"] = changed(fixed0, grab(pg), 0); settle(pg); lk["px_again"] = changed(fixed0, grab(pg), 0)
    res.append(lk); print(json.dumps(lk, ensure_ascii=False))
    pg.evaluate("__r2.set({ints:{lamp:0,curtain:0,door:0,drawer:0,wdrawer:0,pendant:0,book:0,sideboard:0,blinds:0}})")
res = []
with sync_playwright() as p:
    br = p.chromium.launch(channel=os.environ.get("LUMEN_BROWSER", "msedge" if os.name == "nt" else "chrome"))
    run(br.new_page(viewport={"width": 1280, "height": 900}), "mouse", res)
    ctx = br.new_context(viewport={"width": 844, "height": 390}, has_touch=True, is_mobile=True, device_scale_factor=2)
    run(ctx.new_page(), "touch", res)
    br.close()
json.dump(res, open(f"{out}/result.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("errors:", errs or "[]")
print("ALL PASS" if all(r["pass"] for r in res) and not errs else "FAIL")
