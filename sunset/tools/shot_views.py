"""Render three fixed views of a baked room in the real web page (Playwright/Edge).

usage: python -X utf8 tools/shot_views.py <bake dir> [prefix T1] [--exp N]
<bake dir> may be relative to sunset/. Builds bake/view/ (next to the bake dir), serves it
on :8793, opens http://localhost:8793/#test, and saves renders/<prefix>-1-window.png,
-2-bed.png and -3-shelf.png. Prints SHOTS OK on success."""
import sys, os, math, time, shutil, subprocess
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
SUNSET = os.path.dirname(HERE)
args = sys.argv[1:]
exp = None
if "--exp" in args:
    i = args.index("--exp")
    assert i + 1 < len(args), "usage: shot_views.py <bake dir> [prefix] [--exp N]"
    exp = args[i + 1]
    args = args[:i] + args[i + 2:]
assert args, "usage: shot_views.py <bake dir> [prefix] [--exp N]"
bake = os.path.abspath(args[0] if os.path.isabs(args[0]) else os.path.join(SUNSET, args[0]))
prefix = args[1] if len(args) > 1 else "T1"
view = os.path.join(os.path.dirname(bake), "view")
renders = os.path.join(SUNSET, "renders")
os.makedirs(renders, exist_ok=True)

# ---- build bake/view/: page + packed assets ------------------------------- pure build
if os.path.isdir(view): shutil.rmtree(view)
os.makedirs(view, exist_ok=True)
shutil.copy2(os.path.join(SUNSET, "web", "index.html"), os.path.join(view, "index.html"))
subprocess.run([sys.executable, "-X", "utf8", os.path.join(HERE, "pack_web.py"), bake, "bedroom", view], check=True)

PORT = 8793
URL = f"http://localhost:{PORT}/#test" + (f"&exp={exp}" if exp is not None else "")
errors = []

def wait_for(f, expr, t):
    t0 = time.time()
    while time.time() - t0 < t:
        try:
            if f.evaluate(expr): return time.time() - t0
        except Exception: pass
        time.sleep(.3)
    return None

def game_frame(page, t=120):
    end = time.time() + t
    while time.time() < end:
        for fr in page.frames:
            if "/_f/" in fr.url or fr.url.startswith("http://localhost"):
                try:
                    if fr.evaluate("!!document.querySelector('#go')"): return fr
                except Exception: pass
        time.sleep(.5)
    raise RuntimeError("game frame not found")

def goto_retry(page, url, t=30):
    end = time.time() + t
    while time.time() < end:
        try:
            page.goto(url, wait_until="commit", timeout=10000); return
        except Exception: time.sleep(.5)
    raise RuntimeError("server not reachable")

def tp(f, x, y, yaw):
    f.evaluate("a => window.__tp(a[0], a[1], a[2])", [x, y, yaw])

def clear(f, t=8):
    """Wait until the start veil, overlays and toast are all out of the way."""
    end = time.time() + t
    while time.time() < end:
        try:
            st = f.evaluate("""() => [
                getComputedStyle(document.querySelector('#black')).display,
                getComputedStyle(document.querySelector('#ov')).display,
                getComputedStyle(document.querySelector('#card')).display,
                document.querySelector('#toast').classList.contains('on')]""")
            if st[0] == "none" and st[1] == "none" and st[2] == "none" and not st[3]: return
        except Exception: pass
        time.sleep(.2)

def shot(f, pg, name):
    time.sleep(1.0)
    clear(f)
    path = os.path.join(renders, name)
    pg.screenshot(path=path)
    assert os.path.getsize(path) > 0, path
    print("saved", path, flush=True)

def fail(msg):
    print(msg)
    for e in errors[:20]: print("  console:", e)
    raise SystemExit(1)

server = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--directory", view])
try:
    with sync_playwright() as p:
        br = p.chromium.launch(channel="msedge", headless=False, args=["--disable-blink-features=AutomationControlled"])
        pg = br.new_page(viewport={"width": 1280, "height": 760})
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append(str(e)))
        goto_retry(pg, URL)
        f = game_frame(pg)
        if wait_for(f, "!!(window.__S && window.__S().ready)", 150) is None:
            fail("ready never became true")
        f.click("#black"); time.sleep(1.0)

        # 1) 進門看窗（窗簾關著）
        tp(f, 1.6, 4.2, math.pi)
        shot(f, pg, f"{prefix}-1-window.png")

        # 2) 拉開窗簾：傳送到窗簾前，等焦點出現再按 E
        tp(f, -.2, 1.3, math.pi)
        end = time.time() + 6
        while time.time() < end:
            try:
                if f.evaluate("window.__S().label") == "窗簾": break
            except Exception: pass
            time.sleep(.2)
        pg.keyboard.press("KeyE")
        end = time.time() + 12; opened = False
        while time.time() < end:
            try:
                if (f.evaluate("window.__S().lamp") or 0) >= 0.95: opened = True; break
            except Exception: pass
            time.sleep(.25)
        if not opened: fail("curtain did not open (lamp < 0.95)")
        time.sleep(1.0)

        # 3) 看床（被子皺摺在中央）
        tp(f, -.8, 2.1, -math.pi / 2)
        shot(f, pg, f"{prefix}-2-bed.png")

        # 4) 看前牆層板光斑
        tp(f, -.4, 2.6, 0)
        shot(f, pg, f"{prefix}-3-shelf.png")

        br.close()
    print("SHOTS OK")
finally:
    server.terminate()
    try: server.wait(timeout=5)
    except Exception: server.kill()
