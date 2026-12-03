"""Walk-mode check (M1): desktop keys/drag + collision, phone touch (CDP multi-touch), sandboxed-iframe fallback, bench.
usage: python -X utf8 walk.py [url]   (server: python -m http.server 8772 in calibration/; Edge via channel="msedge")
"""
import sys, time, json
from playwright.sync_api import sync_playwright
url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8772/round2-threejs.html"
VIEWS = {  # worst cases for the haze march / overdraw
    "spawn": None,
    "window": {"p": [-.6, 1.45, 2.1], "look": [-2, 1.5, 2.1]},
    "beam": {"p": [-.9, 1.45, 1.9], "look": [.3, .9, .3]},
    "back": {"p": [.4, 1.45, 3.0], "look": [.4, 1.2, 0]},
    # 2026-12-02 bedroom: facing the bed with the lamp lit, and the beam with the curtains drawn (their shadow casters + glow)
    "bed-lit": {"p": [-.85, 1.45, 3.4], "look": [2, .75, 3.4], "ints": {"lamp": 1, "curtain": 1, "door": 1, "drawer": 1}},
    "beam-shut": {"p": [-.9, 1.45, 1.9], "look": [.3, .9, .3], "ints": {"lamp": 1, "curtain": 1, "door": 0, "drawer": 0}},
}
errs = []
def hook(pg, tag):
    pg.on("pageerror", lambda e: errs.append(f"{tag} pageerror: {str(e)[:300]}"))
    pg.on("console", lambda m: m.type in ("error", "warning") and "GPU stall" not in m.text and errs.append(f"{tag} {m.type}: {m.text[:300]}"))
    pg.on("response", lambda r: r.status >= 400 and errs.append(f"{tag} HTTP {r.status} {r.url}"))
def st(pg, fr=None): return (fr or pg).evaluate("__r2.walkState()")
def moved(a, b): return round(((a["p"][0] - b["p"][0]) ** 2 + (a["p"][2] - b["p"][2]) ** 2) ** .5, 3)

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    # ---------------- desktop
    pg = b.new_page(viewport={"width": 1280, "height": 720}); hook(pg, "desktop")
    pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    print("gpu:", pg.evaluate("(()=>{const c=document.createElement('canvas').getContext('webgl2');const e=c.getExtension('WEBGL_debug_renderer_info');return c.getParameter(e.UNMASKED_RENDERER_WEBGL)})()"))
    pg.click("#walkBtn"); time.sleep(1)
    s0 = st(pg); print("desktop enter:", json.dumps(s0))
    pg.keyboard.press("w"); time.sleep(.4); st_ = st(pg); print("W tap (press, no hold) moved m:", moved(s0, st_)); s0 = st_
    pg.keyboard.down("w"); time.sleep(1.0); pg.keyboard.up("w"); s1 = st(pg)
    print("W 1.0 s moved m:", moved(s0, s1))
    pg.keyboard.down("ArrowLeft"); time.sleep(.5); pg.keyboard.up("ArrowLeft"); s2 = st(pg)
    print("ArrowLeft 0.5 s moved m:", moved(s1, s2))
    cx, cy = 640, 360
    pg.mouse.move(cx, cy); pg.mouse.down(); pg.mouse.move(cx + 200, cy + 40, steps=8); pg.mouse.up(); s3 = st(pg)
    print("drag +200,+40 px: yaw %.3f -> %.3f, pitch %.3f -> %.3f" % (s2["yaw"], s3["yaw"], s2["pitch"], s3["pitch"]))
    # collision: walk at the back wall / sideboard for 8 s, then at the window wall
    pg.evaluate("__r2.walkPose({p:[.8,1.45,2.0],yaw:0,pitch:0})"); pg.keyboard.down("w"); time.sleep(4); pg.keyboard.up("w")
    print("into sideboard (x .13..1.47, z<.455): z =", st(pg)["p"][2])
    pg.evaluate("__r2.walkPose({p:[-1.0,1.45,2.0],yaw:Math.PI/2,pitch:0})"); pg.keyboard.down("w"); time.sleep(3); pg.keyboard.up("w")
    print("into window wall (x=-2): x =", st(pg)["p"][0])
    pg.evaluate("__r2.walkPose({p:[1.0,1.45,4.0],yaw:-Math.PI*3/4,pitch:0})"); pg.keyboard.down("w"); time.sleep(4); pg.keyboard.up("w")
    print("into right-front corner: p =", st(pg)["p"])
    print("internal size:", pg.evaluate("[document.getElementById('c').width, document.getElementById('c').height]"), "stage class:", pg.get_attribute("#stage", "class"))
    for k, v in VIEWS.items():
        if v: pg.evaluate(f"__r2.set({{cam:{json.dumps(v)},ints:{json.dumps(v.get('ints', {'lamp': 0, 'curtain': 0, 'door': 0, 'drawer': 0}))},mode:'grid',t:0,seed:0}})")
        else: pg.evaluate("__r2.walkPose(null)")
        for m in ("grid", "blinds", "leaves"):
            pg.evaluate(f"__r2.set({{mode:'{m}',t:0,seed:0}})")
            print(f"bench walk {k} {m}", pg.evaluate("__r2.bench(120)"))
    pg.click("#walkExit"); time.sleep(.5)
    print("after exit: canvas", pg.evaluate("[document.getElementById('c').width, document.getElementById('c').height]"), "stage class:", repr(pg.get_attribute("#stage", "class")))
    pg.close()
    # ---------------- phone (landscape, touch)
    ctx = b.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=3, is_mobile=True, has_touch=True)
    pg = ctx.new_page(); hook(pg, "phone")
    pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    pg.tap("#walkBtn"); time.sleep(1)
    cdp = ctx.new_cdp_session(pg)
    jb = pg.evaluate("(()=>{const r=document.getElementById('joy').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2,r.width]})()")
    print("joystick visible box:", [round(v) for v in jb], "| internal:", pg.evaluate("[document.getElementById('c').width, document.getElementById('c').height]"))
    def touch(kind, pts): cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": i} for i, x, y in pts]})
    s0 = st(pg)
    jx, jy = jb[0], jb[1]
    touch("touchStart", [(0, jx, jy)])
    for k in range(1, 6): touch("touchMove", [(0, jx, jy - 10 * k)]); time.sleep(.03)
    time.sleep(1.0); s1 = st(pg)
    # second finger looks while the first still holds the stick
    lx, ly = 600, 200
    touch("touchStart", [(0, jx, jy - 50), (1, lx, ly)])
    for k in range(1, 9): touch("touchMove", [(0, jx, jy - 50), (1, lx - 15 * k, ly)]); time.sleep(.03)
    time.sleep(.5); s2 = st(pg)
    touch("touchEnd", [])
    time.sleep(.5); s3 = st(pg); time.sleep(.5); s4 = st(pg)
    print("phone joystick up 1 s moved m:", moved(s0, s1), "| while 2nd finger looks: yaw %.3f -> %.3f, moved further m: %.3f" % (s1["yaw"], s2["yaw"], moved(s1, s2)))
    print("after release, still m:", moved(s3, s4))
    pg.screenshot(path="out/walk-phone.png")
    ctx.close()
    # ---------------- sandboxed iframe (fullscreen not allowed): fallback + keyboard focus
    pg = b.new_page(viewport={"width": 1000, "height": 700}); hook(pg, "iframe")
    pg.set_content(f'<iframe id="f" sandbox="allow-scripts allow-same-origin" src="{url}" style="width:900px;height:640px;border:0"></iframe>')
    fr = None
    for _ in range(200):
        fr = next((f for f in pg.frames if f.url.startswith(url)), None)
        if fr: break
        time.sleep(.1)
    fr.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    fr.click("#walkBtn"); time.sleep(1)
    print("iframe: fullscreenElement:", fr.evaluate("String(document.fullscreenElement)"), "| stage pos:", fr.evaluate("getComputedStyle(document.getElementById('stage')).position"),
          "| stage box:", fr.evaluate("(()=>{const r=document.getElementById('stage').getBoundingClientRect();return [r.width,r.height]})()"))
    s0 = st(pg, fr); fr.click("canvas#c"); pg.keyboard.down("w"); time.sleep(1); pg.keyboard.up("w"); s1 = st(pg, fr)
    print("iframe W 1 s moved m:", moved(s0, s1))
    pg.close(); b.close()
print("errors:", errs or "[]")
