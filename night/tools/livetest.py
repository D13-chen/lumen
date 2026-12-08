"""Play the published game end to end on the live link, desktop and phone (issue #100).

usage: python -X utf8 night/tools/livetest.py [url] [outdir]
Default URL is a local http.server on night/web (8791); the claude.ai link did not open its game frame for this script (cause not confirmed).
Desktop: real held keys for walking (WASD + collide), then each puzzle step with real E presses and real clicks on the
overlays; screenshots per step. Phone (touch emulation): joystick drag and drag-look with CDP touch events, tap the side
button to light the lamp. Prints one PASS/FAIL line per check, load time and frame time.
延伸到地窖結局（issue #104）。"""
import sys, os, time, json
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8791/"
OUT = sys.argv[2] if len(sys.argv) > 2 else "night/bake/live"
os.makedirs(OUT, exist_ok=True)
res = []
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
    time.sleep(3.5); lab = at(6, -.2, 1.2)
    rec("attic: descend prompt", lab == "走下活門", label=lab)
    pg.keyboard.press("e"); secs = wait_for("__night.stage === 'cellar'", 120)
    rec("descends to cellar", secs is not None, seconds=round(secs, 1) if secs is not None else None)
    time.sleep(2.5); pg.screenshot(path=f"{OUT}/d9_cellar_in.png")
    lab = at(0, .75, -.3); pg.keyboard.press("e"); time.sleep(.8)
    pg.screenshot(path=f"{OUT}/d10_candle.png"); rec("desktop: candle lit", S()["candle"], label=lab)
    lab = at(1, .75, -.3); pg.keyboard.press("e"); time.sleep(.8)
    op = f.evaluate("document.querySelector('#ov').style.display"); src = f.evaluate("document.querySelector('#ovimg').src")
    pg.screenshot(path=f"{OUT}/d11_photo.png")
    rec("desktop: photo overlay opens", op == "flex" and src.startswith("data:image"), label=lab)
    f.click("#ov"); time.sleep(.6)
    lab = at(2, -.85, -1.2); pg.keyboard.press("e"); time.sleep(.8)
    cp = f.evaluate("document.querySelector('#clockp').style.display")
    pg.screenshot(path=f"{OUT}/d12_clock.png"); rec("desktop: clock panel opens", cp == "flex", label=lab)
    f.click("#clockp .ok"); time.sleep(.5)
    rec("wrong time rejected", (not S()["cab"]) and f.evaluate("document.querySelector('#clockp').style.display") == "flex")
    for _ in range(3): f.click("#clockp .hu"); time.sleep(.15)
    for _ in range(2): f.click("#clockp .mu"); time.sleep(.15)
    hv = f.evaluate("document.querySelector('#clockp .hv').textContent").strip()
    mv = f.evaluate("document.querySelector('#clockp .mv').textContent").strip()
    ha = f.evaluate("__night.scene.getObjectByName('clock_hour').rotation.z")
    ma = f.evaluate("__night.scene.getObjectByName('clock_min').rotation.z")
    rec("desktop: clock shows 3:10", hv == "3" and mv == "10" and abs(ha + 1.658) <= .02 and abs(ma + 1.047) <= .02,
        hv=hv, mv=mv, hour=round(ha, 3), minute=round(ma, 3))
    f.click("#clockp .ok"); time.sleep(5)
    pg.screenshot(path=f"{OUT}/d13_cabinet.png"); rec("desktop: cabinet opens", S()["cab"])
    lab = at(3, -.7, -.6); pg.keyboard.press("e"); time.sleep(.8)
    op = f.evaluate("document.querySelector('#ov').style.display")
    pg.screenshot(path=f"{OUT}/d14_letter.png")
    rec("desktop: letter taken", S()["letter"] and op == "flex", label=lab)
    time.sleep(.6); f.click("#ov"); time.sleep(12); pg.screenshot(path=f"{OUT}/d15_finale.png")
    op = float(f.evaluate("getComputedStyle(document.querySelector('#end')).opacity"))
    h2 = (f.evaluate("document.querySelector('#end h2').textContent") or "").strip()
    rec("desktop: cellar finale", op > .9 and h2 == "完", opacity=round(op, 2), h2=h2)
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
    def tap_el(sel):
        r = f.evaluate(f"(() => {{ const r = document.querySelector('{sel}').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
        pg.touchscreen.tap(r[0] + fo[0], r[1] + fo[1]); time.sleep(.4)
    def mat(i, x, z):
        f.evaluate(f"""(() => {{ const N = __night, it = N.ITEMS[{i}].p; N.P.x = {x}; N.P.z = {z};
          const dx = it.x - N.P.x, dy = it.y - N.P.eye, dz = it.z - N.P.z; N.P.yaw = Math.atan2(-dx, -dz); N.P.pitch = Math.atan2(dy, Math.hypot(dx, dz)); }})()""")
        time.sleep(.8)
    S = lambda: f.evaluate("JSON.parse(JSON.stringify(window.__night.S))")
    mat(0, .4, -1.95); tap_el("#act"); time.sleep(3); pg.screenshot(path=f"{OUT}/m1_lamp.png")
    rec("phone: tap side button lights the lamp", S()["lamp"])
    mat(1, .05, -1.95); tap_el("#act"); time.sleep(.5); pg.screenshot(path=f"{OUT}/m2_note.png")
    rec("phone: note opens", f.evaluate("document.querySelector('#ov').style.display") == "flex")
    tap_el("#ov .close"); rec("phone: tap closes the overlay", f.evaluate("document.querySelector('#ov').style.display") == "none")
    mat(2, -.6, -2.0); tap_el("#act"); time.sleep(.5); pg.screenshot(path=f"{OUT}/m3_chart.png"); tap_el("#ov .close")
    mat(3, -.3, -1.95); tap_el("#act"); time.sleep(4.5); pg.screenshot(path=f"{OUT}/m4_radio.png")
    rec("phone: radio on, dots shown", S()["radio"] and len(f.evaluate("document.querySelector('#morse').textContent").strip()) > 0)
    mat(4, -.75, .55); tap_el("#act"); time.sleep(.5)
    for i, dgt in enumerate((4, 0, 7)):
        for _ in range(dgt): tap_el(f"#lock .wheel:nth-child({i + 1}) button:first-child")
    pg.screenshot(path=f"{OUT}/m5_lock.png"); tap_el("#lock .ok"); time.sleep(4.5)
    rec("phone: lock opens with 407 (tapped wheels)", S()["open"])
    mat(5, -.75, .55); tap_el("#act"); time.sleep(.5); rec("phone: key picked up", S()["key"])
    mat(6, -.2, 1.2); tap_el("#act"); time.sleep(3); pg.screenshot(path=f"{OUT}/m6_trap.png"); rec("phone: trapdoor opens", S()["trap"])
    time.sleep(3.5); mat(6, -.2, 1.2); tap_el("#act")
    secs = wait_for("__night.stage === 'cellar'", 120)
    rec("phone: descends to cellar", secs is not None, seconds=round(secs, 1) if secs is not None else None)
    time.sleep(2.5); pg.screenshot(path=f"{OUT}/m8_cellar_in.png")
    mat(0, .75, -.3); tap_el("#act"); time.sleep(.8)
    pg.screenshot(path=f"{OUT}/m9_candle.png"); rec("phone: candle lit", S()["candle"])
    mat(1, .75, -.3); tap_el("#act"); time.sleep(.8)
    op = f.evaluate("document.querySelector('#ov').style.display"); src = f.evaluate("document.querySelector('#ovimg').src")
    pg.screenshot(path=f"{OUT}/m10_photo.png"); rec("phone: photo overlay opens", op == "flex" and src.startswith("data:image"))
    time.sleep(.6); tap_el("#ov .close")
    mat(2, -.85, -1.2); tap_el("#act"); time.sleep(.8)
    cp = f.evaluate("document.querySelector('#clockp').style.display")
    pg.screenshot(path=f"{OUT}/m11_clock.png"); rec("phone: clock panel opens", cp == "flex")
    tap_el("#clockp .ok"); time.sleep(.5)
    rec("phone: wrong time rejected", (not S()["cab"]) and f.evaluate("document.querySelector('#clockp').style.display") == "flex")
    for _ in range(3): tap_el("#clockp .hu")
    for _ in range(2): tap_el("#clockp .mu")
    hv = f.evaluate("document.querySelector('#clockp .hv').textContent").strip()
    mv = f.evaluate("document.querySelector('#clockp .mv').textContent").strip()
    ha = f.evaluate("__night.scene.getObjectByName('clock_hour').rotation.z")
    ma = f.evaluate("__night.scene.getObjectByName('clock_min').rotation.z")
    rec("phone: clock shows 3:10", hv == "3" and mv == "10" and abs(ha + 1.658) <= .02 and abs(ma + 1.047) <= .02, hv=hv, mv=mv)
    tap_el("#clockp .ok"); time.sleep(5)
    pg.screenshot(path=f"{OUT}/m12_cabinet.png"); rec("phone: cabinet opens", S()["cab"])
    mat(3, -.7, -.6); tap_el("#act"); time.sleep(.8)
    op = f.evaluate("document.querySelector('#ov').style.display")
    pg.screenshot(path=f"{OUT}/m13_letter.png"); rec("phone: letter taken", S()["letter"] and op == "flex")
    time.sleep(.6); tap_el("#ov .close"); time.sleep(12); pg.screenshot(path=f"{OUT}/m14_finale.png")
    op = float(f.evaluate("getComputedStyle(document.querySelector('#end')).opacity"))
    h2 = (f.evaluate("document.querySelector('#end h2').textContent") or "").strip()
    rec("phone: cellar finale", op > .9 and h2 == "完", opacity=round(op, 2), h2=h2)
    rec("phone frame time (ms, median)", True, ms=round(frame_ms(f), 2))
    br.close()
print("VERDICT", "PASS" if all(res) else "FAIL", f"{sum(res)}/{len(res)}")
