import io, time, sys
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
sys.path.insert(0, "D:/claude/aesthetic-research/tools")
from measure import stats
url = "http://localhost:8772/round2-threejs.html"
def arr(cv): return np.asarray(Image.open(io.BytesIO(cv.screenshot())).convert("RGB")).astype(int)
def diff(a, b): return round(100 * (np.abs(a - b).max(axis=2) > 8).mean(), 2)
def L50(a):
    im = Image.fromarray(a.astype(np.uint8)); h = round(im.height * 160 / im.width)
    s = np.asarray(im.resize((160, h), Image.Resampling.LANCZOS)); st = stats(s, np.ones(s.shape[:2], bool))
    return round(st["L50"], 3), round(st["hlL"], 3), st["dark"]
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    pg = b.new_page(viewport={"width": 720, "height": 1000})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.on("console", lambda m: m.type in ("error", "warning") and "GPU stall" not in m.text and errs.append(f"{m.type}: {m.text[:300]}"))
    pg.on("response", lambda r: r.status >= 400 and errs.append(f"HTTP {r.status} {r.url}"))
    pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=60000)
    print("gpu:", pg.evaluate("(()=>{const c=document.createElement('canvas').getContext('webgl2');const e=c.getExtension('WEBGL_debug_renderer_info');return c.getParameter(e.UNMASKED_RENDERER_WEBGL)})()"))
    cv = pg.locator("canvas#c")
    # D3D11 capture for bands + elevation sweep
    for t in (0, 15, 45):
        pg.evaluate(f"__r2.set({{mode:'grid',tone:'olive',t:{t},seed:0}})")
        a = arr(cv)
        if t == 0: Image.fromarray(a.astype(np.uint8)).save("d3d-grid.png")
        print(f"grid t={t}: L50/hlL/dark", L50(a))
    # real UI: initial state after reload is anim on
    pg.reload(); pg.wait_for_function("window.__r2 && __r2.ready", timeout=60000)
    time.sleep(3)
    print("initial play label:", pg.inner_text("#play"), "| ft:", pg.inner_text("#ft"), "| raf:", pg.evaluate("__r2.rafStats()"))
    a1 = arr(cv); time.sleep(1.5); a2 = arr(cv); print("anim on, 1.5 s apart diff%:", diff(a1, a2))
    pg.click("#play"); time.sleep(.5); print("after pause label:", pg.inner_text("#play"), "| ft:", pg.inner_text("#ft"))
    p1 = arr(cv); time.sleep(1.5); p2 = arr(cv); print("paused, 1.5 s apart diff%:", diff(p1, p2))
    prev = p2
    for k, v in [("mode", "blinds"), ("mode", "leaves"), ("mode", "grid"), ("tone", "teal"), ("tone", "olive")]:
        pg.click(f".seg[data-k={k}] button[data-v={v}]"); time.sleep(.6)
        cur = arr(cv); pressed = pg.get_attribute(f".seg[data-k={k}] button[data-v={v}]", "aria-pressed")
        print(f"click {k}={v}: aria-pressed={pressed} diff%={diff(prev, cur)}"); prev = cur
    pg.click("#play"); time.sleep(3)
    print("play again label:", pg.inner_text("#play"), "| ft:", pg.inner_text("#ft"), "| raf:", pg.evaluate("__r2.rafStats()"))
    print("errors:", errs or "[]")
    b.close()
