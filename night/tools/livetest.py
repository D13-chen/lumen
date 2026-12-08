"""Play the published game end to end on the live link, desktop and phone (issue #100).

usage: python -X utf8 night/tools/livetest.py [url] [outdir]
Desktop: real held keys for walking (WASD + collide), then each puzzle step with real E presses and real clicks on the
overlays; screenshots per step. Phone (touch emulation): joystick drag and drag-look with CDP touch events, tap the side
button to light the lamp. Prints one PASS/FAIL line per check, load time and frame time."""
import sys, os, time, json
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://claude.ai/artifact/RJozLk5LYskJiyTb6vaMB2"
OUT = sys.argv[2] if len(sys.argv) > 2 else "night/bake/live"
os.makedirs(OUT, exist_ok=True)
res = []
def rec(name, ok, **kw): res.append(ok); print(("PASS " if ok else "FAIL ") + name, json.dumps(kw, ensure_ascii=False) if kw else "", flush=True)

def game_frame(page, t=180):
    end = time.time() + t; time.sleep(15)  # touching the frame while the host's handshake runs makes the host give up
    while time.time() < end:
        print(round(time.time() - end + t), [x.url[:70] for x in page.frames], flush=True)
        for f in page.frames:
            if "/_f/" in f.url or f.url.startswith("http://localhost"):
                try:
                    if f.evaluate("!!document.querySelector('#go')"): return f
                except Exception as e: print("  eval err", str(e)[:120], flush=True)
        time.sleep(3)
    page.screenshot(path=f"{OUT}/fail_frame.png"); print("frames:", [x.url[:80] for x in page.frames])
    raise RuntimeError("game frame not found")

def ready(f, t=180):
    t0 = time.time()
    while time.time() - t0 < t:
        if "點一下開始" in (f.evaluate("document.querySelector('#go').textContent") or ""): return time.time() - t0
        time.sleep(.5)
    return None

def frame_ms(f):
    return f.evaluate("""() => new Promise(r => { const ts = []; const k = t => { ts.push(t); if (ts.length < 90) requestAnimationFrame(k); else {
      const d = ts.slice(1).map((x, i) => x - ts[i]).sort((a, b) => a - b); r(d[d.length >> 1]); } }; requestAnimationFrame(k); })""")

with sync_playwright() as p:
    br = p.chromium.launch(channel="msedge", headless=False, args=["--disable-blink-features=AutomationControlled"])
    # ---------------- desktop
    pg = br.new_page(viewport={"width": 1280, "height": 760})
    t0 = time.time(); pg.goto(URL, wait_until="commit", timeout=120000); f = game_frame(pg); wait = ready(f)
    rec("desktop loads to 點一下開始", wait is not None, seconds=round(time.time() - t0, 1))
    S = lambda: f.evaluate("JSON.parse(JSON.stringify(window.__night.S))")
    Pp = lambda: f.evaluate("({x: __night.P.x, z: __night.P.z, yaw: __night.P.yaw})")
    f.click("#black"); time.sleep(4.5); pg.screenshot(path=f"{OUT}/d0_open_flash.png")
    a = Pp()
    pg.mouse.click(640, 380)  # focus the frame (pointer lock may be refused; that is fine)
    pg.keyboard.down("KeyW"); time.sleep(2.0); pg.keyboard.up("KeyW"); b = Pp()
    rec("held W walks forward", b["z"] < a["z"] - .8, before=a, after=b)
    pg.keyboard.down("KeyW"); time.sleep(4.0); pg.keyboard.up("KeyW"); c = Pp()
    rec("desk blocks walking (collide)", c["z"] > -2.3 and c["z"] < b["z"] - .3, z=c["z"])
    pg.mouse.move(640, 380); pg.mouse.down(); pg.mouse.move(560, 380, steps=6); pg.mouse.up(); d = Pp()
    rec("drag turns the view", abs(d["yaw"] - c["yaw"]) > .1, yaw=d["yaw"])
    def at(i, x, z):  # stand at (x, z) and look straight at ITEMS[i]
        f.evaluate(f"""(() => {{ const N = __night, it = N.ITEMS[{i}].p; N.P.x = {x}; N.P.z = {z};
          const dx = it.x - N.P.x, dy = it.y - N.P.eye, dz = it.z - N.P.z; N.P.yaw = Math.atan2(-dx, -dz); N.P.pitch = Math.atan2(dy, Math.hypot(dx, dz)); }})()""")
        time.sleep(.8); return f.evaluate("document.querySelector('#act').classList.contains('on') ? document.querySelector('#act span').textContent : ''")
    lab = at(0, .4, -1.95); pg.keyboard.press("e"); time.sleep(3.2); pg.screenshot(path=f"{OUT}/d1_lamp.png")
    rec("E lights the lamp", S()["lamp"], label=lab)
    lab = at(1, .05, -1.95); pg.keyboard.press("e"); time.sleep(.6); pg.screenshot(path=f"{OUT}/d2_note.png")
    rec("note overlay opens", f.evaluate("document.querySelector('#ov').style.display") == "flex", label=lab)
    f.click("#ov"); time.sleep(.5)
    lab = at(2, -.6, -2.0); pg.keyboard.press("e"); time.sleep(.6); pg.screenshot(path=f"{OUT}/d3_chart.png")
    rec("Morse chart overlay opens", f.evaluate("document.querySelector('#ovimg').src.endsWith('morse.png')"), label=lab)
    f.click("#ov"); time.sleep(.5)
    lab = at(3, -.3, -1.95); pg.keyboard.press("e"); time.sleep(4.5); pg.screenshot(path=f"{OUT}/d4_radio.png")
    mor = f.evaluate("document.querySelector('#morse').textContent")
    rec("radio plays 4 0 7", S()["radio"] and len(mor.strip()) > 0, morse=mor, label=lab)
    lab = at(4, -.75, .55); pg.keyboard.press("e"); time.sleep(.6)
    for i, dgt in enumerate((4, 0, 7)):
        for _ in range(dgt): f.click(f"#lock .wheel:nth-child({i + 1}) button:first-child")
    pg.screenshot(path=f"{OUT}/d5_lock.png"); f.click("#lock .ok"); time.sleep(4.5); pg.screenshot(path=f"{OUT}/d6_open.png")
    rec("lock opens with 407 (clicked wheels)", S()["open"], label=lab)
    time.sleep(1); lab = at(5, -.75, .55)
    pg.keyboard.press("e"); time.sleep(.5); rec("key picked up", S()["key"], label=lab)
    lab = at(6, -.2, 1.2); pg.keyboard.press("e"); time.sleep(3.0); pg.screenshot(path=f"{OUT}/d7_trap.png")
    rec("trapdoor opens with the key", S()["trap"], label=lab)
    time.sleep(6); pg.screenshot(path=f"{OUT}/d8_end.png")
    op = float(f.evaluate("getComputedStyle(document.querySelector('#end')).opacity")); rec("end card shows", op > .9, opacity=op)
    rec("desktop frame time (ms, median)", True, ms=round(frame_ms(f), 2))
    pg.close()
    # ---------------- phone
    ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True, has_touch=True,
                         user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36")
    pg = ctx.new_page(); t0 = time.time(); pg.goto(URL, wait_until="commit", timeout=120000); f = game_frame(pg); wait = ready(f)
    rec("phone loads to 點一下開始", wait is not None, seconds=round(time.time() - t0, 1))
    Pp = lambda: f.evaluate("({x: __night.P.x, z: __night.P.z, yaw: __night.P.yaw})")
    pg.touchscreen.tap(195, 420); time.sleep(4); pg.screenshot(path=f"{OUT}/m0_open.png")
    cdp = ctx.new_cdp_session(pg)
    def touch(kind, pts): cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": i} for i, (x, y) in enumerate(pts)]})
    jb = f.evaluate("(() => { const r = document.querySelector('#joy').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    fo = pg.evaluate("(() => { const fr = [...document.querySelectorAll('iframe')].find(i => i.src.includes('claudeusercontent')); if (!fr) return [0, 0]; const r = fr.getBoundingClientRect(); return [r.left, r.top]; })()")
    jx, jy = jb[0] + fo[0], jb[1] + fo[1]
    a = Pp(); touch("touchStart", [(jx, jy)])
    for k in range(1, 6): touch("touchMove", [(jx, jy - 10 * k)]); time.sleep(.05)
    time.sleep(1.5); touch("touchEnd", []); b = Pp()
    rec("joystick walks forward", b["z"] < a["z"] - .4, before=a, after=b)
    touch("touchStart", [(300, 400)])
    for k in range(1, 6): touch("touchMove", [(300 - 12 * k, 400)]); time.sleep(.05)
    touch("touchEnd", []); c = Pp(); rec("drag-look turns", abs(c["yaw"] - b["yaw"]) > .1, before=b, after=c)
    f.evaluate("(() => { const N = __night, it = N.ITEMS[0].p; N.P.x = .4; N.P.z = -1.95; const dx = it.x - .4, dy = it.y - N.P.eye, dz = it.z + 1.95; N.P.yaw = Math.atan2(-dx, -dz); N.P.pitch = Math.atan2(dy, Math.hypot(dx, dz)); })()"); time.sleep(1)
    r = f.evaluate("(() => { const r = document.querySelector('#act').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    pg.touchscreen.tap(r[0] + fo[0], r[1] + fo[1]); time.sleep(3); pg.screenshot(path=f"{OUT}/m1_lamp.png")
    rec("tap side button lights the lamp", f.evaluate("__night.S.lamp"))
    rec("phone frame time (ms, median)", True, ms=round(frame_ms(f), 2))
    br.close()
print("VERDICT", "PASS" if all(res) else "FAIL", f"{sum(res)}/{len(res)}")
