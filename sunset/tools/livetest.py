"""Walk and look around the sunset room on a local server, desktop and phone.

usage: python -X utf8 sunset/tools/livetest.py [url] [outdir]
Default URL is a local http.server on sunset/web (8792).
Desktop: real held keys for walking, then a real mouse drag to turn the view. Phone (390x844, touch emulation):
joystick drag with CDP touch events. Prints one PASS/FAIL line per check and a final verdict.
The room assets may not exist yet, so a failed load is a valid failure for this script."""
import sys, os, time, json
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8792/"
OUT = sys.argv[2] if len(sys.argv) > 2 else "sunset/bake/live"
os.makedirs(OUT, exist_ok=True)
res = []
errors = []
def rec(name, ok, **kw): res.append(ok); print(("PASS " if ok else "FAIL ") + name, json.dumps(kw, ensure_ascii=False) if kw else "", flush=True)

def wait_for(expr, t):
    t0 = time.time()
    while time.time() - t0 < t:
        try:
            if f.evaluate(expr): return time.time() - t0
        except Exception: pass
        time.sleep(.5)
    return None

def game_frame(page, t=180):
    end = time.time() + t
    while time.time() < end:
        for f in page.frames:
            if "/_f/" in f.url or f.url.startswith("http://localhost"):
                try:
                    if f.evaluate("!!document.querySelector('#go')"): return f
                except Exception: pass
        time.sleep(1)
    page.screenshot(path=f"{OUT}/fail_frame.png"); print("frames:", [x.url[:80] for x in page.frames])
    raise RuntimeError("game frame not found")

def ready(f, t=180):
    return wait_for("!!(window.__S && window.__S().ready)", t)

def state(f):
    return f.evaluate("window.__S()")

def watch(page):
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))

with sync_playwright() as p:
    br = p.chromium.launch(channel="msedge", headless=False, args=["--disable-blink-features=AutomationControlled"])
    # ---------------- desktop
    pg = br.new_page(viewport={"width": 1280, "height": 760}); watch(pg)
    t0 = time.time(); pg.goto(URL, wait_until="commit", timeout=120000); f = game_frame(pg); wait = ready(f)
    rec("desktop loads ready", wait is not None, seconds=round(time.time() - t0, 1))
    f.click("#black"); time.sleep(1.0); pg.screenshot(path=f"{OUT}/d0_started.png")
    try: f.evaluate("document.exitPointerLock && document.exitPointerLock()")
    except Exception: pass
    time.sleep(.3)
    a = state(f)
    pg.keyboard.down("KeyW"); time.sleep(1.5); pg.keyboard.up("KeyW"); b = state(f)
    moved = abs(b["x"] - a["x"]) + abs(b["z"] - a["z"])
    rec("held W moves (desktop)", moved > .4, before=a, after=b)
    for _ in range(30):
        if f.evaluate("getComputedStyle(document.querySelector('#black')).display") == "none": break
        time.sleep(.2)
    pg.mouse.move(640, 380); pg.mouse.down(); pg.mouse.move(520, 380, steps=6); pg.mouse.up(); time.sleep(.2)
    c = state(f)
    rec("drag changes yaw (desktop)", abs(c["yaw"] - b["yaw"]) > .1, yaw=c["yaw"])
    pg.close()
    # ---------------- phone
    ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True, has_touch=True,
                         user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36")
    pg = ctx.new_page(); watch(pg)
    pg.goto(URL, wait_until="commit", timeout=120000); f = game_frame(pg); ready(f)
    pg.touchscreen.tap(195, 420); time.sleep(.5)
    for _ in range(30):
        if f.evaluate("getComputedStyle(document.querySelector('#black')).display") == "none": break
        time.sleep(.2)
    pg.screenshot(path=f"{OUT}/m0_started.png")
    cdp = ctx.new_cdp_session(pg)
    def touch(kind, pts): cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": i} for i, (x, y) in enumerate(pts)]})
    jb = f.evaluate("(() => { const r = document.querySelector('#joy').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    a = state(f); touch("touchStart", [(jb[0], jb[1])])
    for k in range(1, 6): touch("touchMove", [(jb[0], jb[1] - 10 * k)]); time.sleep(.05)
    time.sleep(1.2); touch("touchEnd", []); b = state(f)
    moved = abs(b["x"] - a["x"]) + abs(b["z"] - a["z"])
    rec("joystick moves (phone 390x844)", moved > .2, before=a, after=b)
    pg.screenshot(path=f"{OUT}/m1_walked.png")
    br.close()
rec("no console error", not errors, errors=errors[:5])
print("VERDICT", "PASS" if all(res) else "FAIL", f"{sum(res)}/{len(res)}")
