"""#79 grab gate (2026-12-07): the walk mode's pick-up / set-down / throw system.

Checks, on the desktop page (mouse) and a phone-sized touch page:
- the full list of things (#81: 22, #83: 29, #85: 36), so a registration lost to a stray comment fails here;
- each thing set on the floor and back on its own spot (underside within 3 mm both times);
- a big thing (the backpack) set against the front wall and the mug held with the walker's nose at that wall both stay inside it;
- every thing starts where it was built (underside on its surface, within 3 mm);
- pick up + set down on a known surface (floor y 0, the nightstand A top y .52 where the mug stood): underside within 3 mm;
- taking the top book off nightstand B drops the reading glasses onto the next book's top (.604) within 3 mm;
- a throw from the middle of the room toward each wall ends at rest inside the room, below 1.2 m;
- real input: a mouse click on the mug picks it up, a click on the open floor at the centre sets it down (within 3 mm of 0);
  on the touch page a tap picks up the phone, the "丟出去" button throws it, and it lands inside the room;
- leaving walk mode while holding something puts it back where it last rested;
- no page errors.
usage: python -X utf8 grab.py [outdir] [url]
"""
import sys, os, json, math
from playwright.sync_api import sync_playwright
out = sys.argv[1] if len(sys.argv) > 1 else "out/grab"; os.makedirs(out, exist_ok=True)
url = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8772/round2-threejs.html"
ROOM = [-1.95, .02, 1.98, 5.58]
NAMES = ["phone", "mug", "key", "nsbook", "glasses", "clock", "ring", "glass", "bedbook", "saucer", "teacup", "plate", "slipperL", "slipperR",
         "backpack", "succulent", "budvase", "candle", "frame", "vase", "plant", "wbasket",
         "pillow1", "pillow2", "bedthrow", "sweater", "chairthrow", "coat", "tote",  # #83 cloth
         "notebook", "pencil", "tshirtA", "tshirtB", "tshirtC", "shirt", "towel"]  # #85 in drawers, in the laundry basket
ROUND = ["teacup", "plate", "glass", "ring", "bedbook", "slipperL", "slipperR", "backpack", "succulent", "budvase", "candle", "frame", "vase", "plant", "wbasket", "saucer", "pillow1", "pillow2", "sweater", "bedthrow", "chairthrow", "coat", "tote", "shirt", "towel"]
TOL = {"pillow1": .05, "pillow2": .02}  # built tilted (pillow1 leans 15 deg on the headboard) and 5 mm into the sheet; set back down they sit on it
START = {"phone": .52, "mug": .52, "nsbook": .604, "clock": .52}
PLACE = [("mug", [1.3, 0, 1.0], 0), ("phone", [1.63, .52, 2.11], .52), ("key", [1.45, 0, 1.25], 0), ("clock", [1.2, 0, .75], 0)]
THROW = [("key", -math.pi / 2), ("mug", math.pi / 2), ("clock", 0), ("phone", math.pi)]  # yaw: 0 looks toward -z (window wall side)
errs, res = [], []
def pose(p, look):
    d = [look[i] - p[i] for i in range(3)]; n = math.sqrt(sum(v * v for v in d)); d = [v / n for v in d]
    return {"p": p, "yaw": math.atan2(-d[0], -d[2]), "pitch": math.asin(d[1])}
def rec(name, ok, **kw):
    r = {"check": name, "pass": bool(ok), **kw}; res.append(r); print(json.dumps(r, ensure_ascii=False))
def setup(pg, click):
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.on("console", lambda m: m.type == "error" and errs.append(m.text[:300]))
    pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    click("#walkBtn"); pg.wait_for_function("__r2.walkState().on"); pg.wait_for_timeout(800)
def idle(pg):
    pg.wait_for_function("!__r2.grab.busy()", timeout=8000); pg.wait_for_timeout(50)
def st(pg, n): return pg.evaluate(f"__r2.grab.state('{n}')")
def in_room(s): return ROOM[0] - .01 <= s["p"][0] <= ROOM[2] + .01 and ROOM[1] - .01 <= s["p"][2] <= ROOM[3] + .01 and s["base"] < 1.2 and s["base"] > -.005
with sync_playwright() as p:
    br = p.chromium.launch(channel=os.environ.get("LUMEN_BROWSER", "msedge" if os.name == "nt" else "chrome"))
    # ---- desktop page
    pg = br.new_page(viewport={"width": 1280, "height": 800}); setup(pg, pg.click); ev = pg.evaluate
    names = ev("__r2.grab.list()"); rec("registered", sorted(names) == sorted(NAMES), missing=sorted(set(NAMES) - set(names)), extra=sorted(set(names) - set(NAMES)))
    for n in ROUND:  # floor and back (things carrying others are left out: what they carried falls off, so their spot is taken)
        s0 = st(pg, n); t = ev(f"__r2.grab.placeAt('{n}', [1.3, 0, 1.2])"); idle(pg); s1 = st(pg, n)
        t2 = ev(f"__r2.grab.placeAt('{n}', [{s0['p'][0]}, {(s0['base'] + s0['top']) / 2}, {s0['p'][2]}])"); idle(pg); s2 = st(pg, n)  # aimed from its middle: a tilted pillow's lowest point is below the sheet
        rec(f"floor and back {n}", t is not None and t2 is not None and abs(s1["base"]) <= .003 and abs(s2["base"] - max(0, s0["base"])) <= TOL.get(n, .003), start=s0["base"], floor=s1["base"], back=s2["base"], moved=[round(a - b, 3) for a, b in zip(s2["p"], s0["p"])])
    # #85 drawers: out, back in, and it slides with the drawer; a key set in the open drawer goes with it too; the laundry basket takes a key
    ev("__r2.set({ints:{drawer:1}})"); s0 = st(pg, "notebook")
    ev("__r2.grab.placeAt('notebook', [1.3, 0, 1.2])"); idle(pg); s1 = st(pg, "notebook")
    ev(f"__r2.grab.placeAt('notebook', [{s0['p'][0]}, {(s0['base'] + s0['top']) / 2}, {s0['p'][2]}])"); idle(pg); s2 = st(pg, "notebook")
    ev("__r2.set({ints:{drawer:0}})"); s3 = st(pg, "notebook")
    rec("notebook out of the drawer and back in", s0["inside"] and not s1["inside"] and abs(s1["base"]) <= .003 and s2["inside"] and abs(s2["base"] - s0["base"]) <= .003 and abs(s3["p"][0] - s2["p"][0] - .22) < .005,
        start=s0["p"], floor=s1["base"], back=s2["p"], closed=s3["p"])
    ev("__r2.set({ints:{drawer:1}})"); k0 = st(pg, "key")
    ev(f"__r2.grab.placeAt('key', [{s0['p'][0] + .06}, .4, {s0['p'][2] - .05}])"); idle(pg); k1 = st(pg, "key"); ev("__r2.set({ints:{drawer:0}})"); k2 = st(pg, "key")
    rec("key set in the open drawer slides with it", k1["inside"] and .33 < k1["base"] < .4 and abs(k2["p"][0] - k1["p"][0] - .22) < .005, open=k1["p"], closed=k2["p"])
    ev("__r2.set({ints:{drawer:1}})"); ev(f"__r2.grab.placeAt('key', [{k0['p'][0]}, {k0['base']}, {k0['p'][2]}])"); idle(pg); ev("__r2.set({ints:{drawer:0}})")
    ev("__r2.grab.placeAt('key', [-.45, .5, 5.3])"); idle(pg); s = st(pg, "key")
    rec("key dropped into the laundry basket", .25 < s["base"] < .42 and math.hypot(s["p"][0] + .45, s["p"][2] - 5.3) < .17, p=s["p"], base=s["base"])
    ev(f"__r2.grab.placeAt('key', [{k0['p'][0]}, {k0['base']}, {k0['p'][2]}])"); idle(pg)
    t = ev("__r2.grab.placeAt('backpack', [1.6, 0, 5.57])"); idle(pg); s = st(pg, "backpack")
    rec("backpack against the wall stays out of it", t is not None and s["bb"][3] <= 5.6 + .005 and abs(s["base"]) <= .003, bb=s["bb"], base=s["base"])
    ev("__r2.walkPose(" + json.dumps({"p": [.3, 1.45, 5.5], "yaw": math.pi, "pitch": -.2}) + ")"); ev("__r2.grab.pick('mug')"); idle(pg); s = st(pg, "mug")
    rec("held at the wall stays in the room", s["held"] and s["bb"][3] <= 5.6 + .005, bb=s["bb"], eye=ev("__r2.walkState().p"))
    ev("__r2.grab.placeAt('mug', [1.63, .52, 2.11])"); idle(pg)
    for n, y in START.items(): s = st(pg, n); rec(f"start {n}", abs(s["base"] - y) <= .003, base=s["base"], want=y)
    g0 = st(pg, "glasses")
    ev("__r2.walkPose(" + json.dumps(pose([1.0, 1.45, 4.9], [1.75, .55, 4.55])) + ")")
    ok = ev("__r2.grab.pick('nsbook')"); idle(pg); g1 = st(pg, "glasses")
    rec("glasses drop onto the next book", ok and g0["base"] > .615 and abs(g1["base"] - .604) <= .003 and not g1["anim"], before=g0["base"], after=g1["base"])
    t = ev("__r2.grab.placeAt('nsbook', [1.0, 0, 1.3])"); idle(pg); s = st(pg, "nsbook")
    rec("place nsbook on the floor", t is not None and abs(s["base"]) <= .003 and not s["held"], target=t, base=s["base"])
    for n, q, y in PLACE:
        t = ev(f"__r2.grab.placeAt('{n}', {json.dumps(q)})"); idle(pg); s = st(pg, n)
        rec(f"place {n}", t is not None and abs(s["base"] - y) <= .003 and not s["held"], target=t, base=s["base"], want=y)
    for n, yaw in THROW:
        ev("__r2.walkPose(" + json.dumps({"p": [.6, 1.45, 2.0], "yaw": yaw, "pitch": .1}) + ")")
        ok = ev(f"__r2.grab.throw('{n}')"); idle(pg); s = st(pg, n)
        rec(f"throw {n}", ok and in_room(s) and not s["anim"], p=s["p"], base=s["base"])
    # real mouse: click the mug (wherever it landed), then the open floor at the centre dot
    m = st(pg, "mug")["p"]
    ev("__r2.walkPose(" + json.dumps(pose([m[0] + .5 if m[0] < 1.2 else m[0] - .6, 1.45, m[2] + .6 if m[2] < 4.8 else m[2] - .6], [m[0], .04, m[2]])) + ")"); pg.wait_for_timeout(300)
    sc = ev("__r2.grab.screen('mug')"); pg.mouse.move(sc["x"], sc["y"]); pg.wait_for_timeout(50)
    cur = ev("getComputedStyle(document.getElementById('c')).cursor"); hint = ev("__r2.hl().act")  # #95 the prompt is the centre action button
    pg.mouse.click(sc["x"], sc["y"]); idle(pg); s = st(pg, "mug")
    rec("mouse click picks the mug", s["held"] and cur == "pointer" and "拿起" in hint, cursor=cur, hint=hint)
    pg.screenshot(path=f"{out}/held-mug.png")
    ev("__r2.walkPose(" + json.dumps(pose([.9, 1.45, 1.9], [1.3, 0, 1.0])) + ")"); pg.wait_for_timeout(300)
    pg.mouse.click(640, 400); idle(pg); s = st(pg, "mug")
    rec("mouse click sets it on the floor", not s["held"] and abs(s["base"]) <= .003, p=s["p"], base=s["base"])
    # #87 sit on the bed and in the armchair (real clicks); a move key stands you up where you were; the room door is locked and springs back
    def wf(pg, expr, ms=5000):
        try: pg.wait_for_function(expr, timeout=ms); return True
        except Exception: return False
    for k, cam, eye in [("sitbed", pose([.8, 1.45, 4.75], [.8, .45, 4.0]), 1.12), ("sitchair", pose([-.7, 1.45, 3.6], [-1.4, .45, 3.89]), 1.1)]:
        ev("__r2.walkPose(" + json.dumps(cam) + ")"); pg.wait_for_timeout(300); w0 = ev("__r2.walkState()")
        sc = ev(f"__r2.intScreen('{k}')"); pg.mouse.click(sc["x"], sc["y"] + 6)
        ok1 = wf(pg, f"__r2.intState()['{k}'].s === 1"); w1 = ev("__r2.walkState()")
        pg.keyboard.down("KeyW"); pg.wait_for_timeout(100); pg.keyboard.up("KeyW")
        ok2 = wf(pg, f"__r2.intState()['{k}'].s === 0"); pg.wait_for_timeout(100); w2 = ev("__r2.walkState()")
        rec(f"sit {k}, a move key stands you up", ok1 and ok2 and "坐" in sc["hint"] and abs(w1["p"][1] - eye) < .005 and max(abs(a - b) for a, b in zip(w0["p"], w2["p"])) < 1e-3,
            hint=sc["hint"], seated=w1["p"], before=w0["p"], after=w2["p"])
    ev("__r2.walkPose(" + json.dumps(pose([.4, 1.45, 4.7], [.475, 1.0, 5.52])) + ")"); pg.wait_for_timeout(300)
    sc = ev("__r2.intScreen('roomdoor')"); pg.mouse.click(sc["x"], sc["y"] + 6)
    ok1 = wf(pg, "__r2.intState().roomdoor.to === 1 || document.getElementById('hint').textContent.includes('鎖')", 1500)
    ok2 = wf(pg, "document.getElementById('hint').textContent.includes('鎖')", 3000); ok3 = wf(pg, "__r2.intState().roomdoor.s === 0", 3000)
    rec("the room door is locked: the lever springs back", ok1 and ok2 and ok3 and "門把" in sc["hint"], hint=sc["hint"], state=ev("__r2.intState().roomdoor"))
    # #89 how things move (sampled every frame after a real click): the drawer reaches its stop, knocks back 2-5 %, settles at 1;
    # the wardrobe door rises without a dip and is past 55 % at 40 % of the time (fast start, slow stop)
    for k, cam in [("drawer", pose([.95, 1.45, 1.6], [1.53, .39, 2.275])), ("door", pose([-.55, 1.45, 3.5], [-1.05, 1.1, 5.0]))]:
        ev("__r2.walkPose(" + json.dumps(cam) + ")"); pg.wait_for_timeout(300); sc = ev(f"__r2.intScreen('{k}')")
        ev(f"window._smp = []; (function f(){{ _smp.push(__r2.intState()['{k}'].e); if (_smp.length < 110) requestAnimationFrame(f); }})()")
        pg.mouse.click(sc["x"], sc["y"] + 10); pg.wait_for_timeout(2200); e = ev("_smp"); e = e[next(i for i, v in enumerate(e) if v > 0) - 1:]
        if k == "drawer":
            pk = next(i for i, v in enumerate(e) if v >= .995) if max(e) >= .995 else None; dip = 1 - min(e[pk:]) if pk is not None else 0
            rec("drawer knocks on its stop", pk is not None and .02 <= dip <= .05 and e[-1] == 1 and all(b >= a for a, b in zip(e[:pk], e[1:pk + 1])), dip=round(dip, 3), frames=len(e))
        else:
            n = next(i for i, v in enumerate(e) if v == 1)
            rec("wardrobe door slows to a stop", all(b >= a for a, b in zip(e, e[1:])) and e[int(n * .4)] > .55, at40=e[int(n * .4)], frames=n)
        ev(f"__r2.set({{ints:{{{k}:0}}}})")
    # #89 the faint rim is on what the hint names, and gone in hand
    m = st(pg, "mug")["p"]; ev("__r2.walkPose(" + json.dumps(pose([m[0] - .5, 1.45, m[2] - .5], [m[0], m[1] + .05, m[2]])) + ")"); pg.wait_for_timeout(300); h0 = ev("__r2.hl()")
    ev("__r2.grab.pick('mug')"); idle(pg); h1 = ev("__r2.hl()"); ev(f"__r2.grab.placeAt('mug', {json.dumps(m)})"); idle(pg)
    rec("rim on what the hint names, none in hand", h0["obj"] == "mug" and h0["ov"] > 0 and h1["obj"] is None and h1["ov"] == 0, aimed=h0, held=h1)
    # #95 the centre button: aimed a little beside the mug (the centre ray misses it), E and a click on the button both act on what it names
    ev("__r2.walkPose(" + json.dumps(pose([m[0] - .5, 1.45, m[2] - .5], [m[0] + .07, m[1] + .05, m[2] - .07])) + ")"); pg.wait_for_timeout(300); b0 = ev("__r2.hl()")
    vis = ev("getComputedStyle(document.getElementById('act')).display"); pg.keyboard.press("KeyE"); idle(pg); e1 = st(pg, "mug")["held"]
    pg.wait_for_timeout(200); b1 = ev("__r2.hl()"); pg.click("#act"); idle(pg); e2 = st(pg, "mug")
    rec("centre button: E picks what it names, a click sets it down", b0["act"] == "拿起杯子" and vis != "none" and e1 and b1["act"] == "放下" and not e2["held"], before=b0, display=vis, after=b1, mug=e2["p"])
    ev(f"__r2.grab.placeAt('mug', {json.dumps(m)})"); idle(pg)
    # sitting, then leaving walk mode: the next visit starts standing
    ev("__r2.set({ints:{sitbed:1}})"); pg.click("#walkExit"); pg.wait_for_timeout(200); pg.click("#walkBtn"); pg.wait_for_function("__r2.walkState().on"); w = ev("__r2.walkState()")
    rec("exit while seated: back standing", ev("__r2.intState().sitbed.s") == 0 and abs(w["p"][1] - 1.45) < .005, p=w["p"])
    # leaving walk mode with something in hand puts it back
    r0 = st(pg, "glasses"); ev("__r2.grab.pick('glasses')"); idle(pg); pg.click("#walkExit"); pg.wait_for_timeout(200); r1 = st(pg, "glasses")
    rec("exit puts the held thing back", not r1["held"] and max(abs(a - b) for a, b in zip(r0["p"], r1["p"])) < 1e-3, before=r0["p"], after=r1["p"])
    pg.click("#walkBtn"); pg.wait_for_function("__r2.walkState().on"); ev("__r2.set({ints:{drawer:1}})"); r0 = st(pg, "pencil")
    ev("__r2.grab.pick('pencil')"); idle(pg); pg.click("#walkExit"); pg.wait_for_timeout(200); r1 = st(pg, "pencil")
    rec("exit puts a thing from the drawer back in it", r1["inside"] and not r1["held"] and max(abs(a - b) for a, b in zip(r0["p"], r1["p"])) < 1e-3, before=r0["p"], after=r1["p"])
    # ---- touch page
    ctx = br.new_context(viewport={"width": 844, "height": 390}, has_touch=True, is_mobile=True, device_scale_factor=2)
    tp = ctx.new_page(); setup(tp, tp.tap); ev = tp.evaluate
    ev("__r2.walkPose(" + json.dumps(pose([1.0, 1.45, 1.9], [1.66, .52, 2.36])) + ")"); tp.wait_for_timeout(300)
    sc = ev("__r2.grab.screen('phone')"); tp.touchscreen.tap(sc["x"], sc["y"]); idle(tp); s = st(tp, "phone")
    vis = ev("getComputedStyle(document.getElementById('toss')).display")
    rec("tap picks the phone, the throw button shows", s["held"] and vis == "block", display=vis)
    ev("__r2.walkPose(" + json.dumps({"p": [.6, 1.45, 2.0], "yaw": math.pi / 2, "pitch": .1}) + ")"); tp.wait_for_timeout(100)
    tp.tap("#toss"); tp.wait_for_timeout(100); idle(tp); s = st(tp, "phone")
    vis = ev("getComputedStyle(document.getElementById('toss')).display")
    rec("the button throws it into the room", not s["held"] and in_room(s) and vis == "none", p=s["p"], base=s["base"])
    # #89 the action button does what the hint says: pick up what is aimed at, then set it down at the centre
    m = st(tp, "mug")["p"]; ev("__r2.walkPose(" + json.dumps(pose([m[0] - .5, 1.45, m[2] - .5], [m[0], m[1] + .05, m[2]])) + ")"); tp.wait_for_timeout(300)
    a0 = ev("__r2.hl()")["act"]; tp.tap("#act"); idle(tp); s1 = st(tp, "mug"); a1 = ev("__r2.hl()")["act"]
    ev("__r2.walkPose(" + json.dumps(pose([.9, 1.45, 1.9], [1.3, 0, 1.0])) + ")"); tp.wait_for_timeout(300); tp.tap("#act"); idle(tp); s2 = st(tp, "mug")
    rec("action button: pick up, then set down", a0 == "拿起杯子" and s1["held"] and a1 == "放下" and not s2["held"] and abs(s2["base"]) <= .003, before=a0, holding=a1, base=s2["base"])
    br.close()
json.dump(res, open(f"{out}/result.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("errors:", errs or "[]")
print("ALL PASS" if all(r["pass"] for r in res) and not errs else "FAIL")
