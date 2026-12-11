"""Play through the sunset bedroom ("柚子的房間") and living room ("客廳") scenes on desktop and phone.

usage: python -X utf8 tools/livetest.py [url] [outdir]
Default URL is http://localhost:8792/#test (served from sunset/web).
Desktop (1280x760, msedge): real W walk, mouse drag, teleport via __tp + real KeyE interactions.
Phone (390x844, touch emulation): real CDP joystick walk, touch look-drag, teleport via __tp + real CDP touch on #act.
Prints one PASS/FAIL line per check and a final VERDICT PASS|FAIL a/b."""
import sys, os, time, json, math
from playwright.sync_api import sync_playwright

RAW_URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8792/#test"
URL = RAW_URL if "#test" in RAW_URL else RAW_URL.split("#", 1)[0] + "#test"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "bake", "live")
os.makedirs(OUT, exist_ok=True)

res = []
errors = []


def rec(name, ok, **kw):
    ok = bool(ok)
    res.append(ok)
    print(("PASS " if ok else "FAIL ") + name, json.dumps(kw, ensure_ascii=False) if kw else "", flush=True)


def wait_for(f, expr, t, arg=None, step=0.15):
    t0 = time.time()
    while time.time() - t0 < t:
        try:
            ok = f.evaluate(expr, arg) if arg is not None else f.evaluate(expr)
            if ok:
                return time.time() - t0
        except Exception:
            pass
        time.sleep(step)
    return None


def game_frame(page, t=180):
    end = time.time() + t
    while time.time() < end:
        for f in page.frames:
            if "/_f/" in f.url or f.url.startswith("http://localhost"):
                try:
                    if f.evaluate("!!document.querySelector('#go')"):
                        return f
                except Exception:
                    pass
        time.sleep(0.5)
    page.screenshot(path=f"{OUT}/fail_frame.png")
    print("frames:", [x.url[:80] for x in page.frames], flush=True)
    raise RuntimeError("game frame not found")


def ready(f, t=180):
    return wait_for(f, "!!(window.__S && window.__S().ready)", t, step=0.3)


def state(f):
    return f.evaluate("window.__S()")


def watch(page):
    page.on("console", lambda m: errors.append(m.text + " @ " + str((m.location or {}).get("url", ""))) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))


def dist2d(a, b):
    return math.hypot(b["x"] - a["x"], b["y"] - a["y"])


def tp_aim(f, px, py, tx, ty, tz=None):
    yaw = math.atan2(px - tx, ty - py)
    if tz is None:
        f.evaluate("([x, y, yaw]) => window.__tp(x, y, yaw)", [px, py, yaw])
    else:
        dh = math.hypot(tx - px, ty - py)
        pitch = max(-1.2, min(1.2, math.atan2(tz - 1.45, max(dh, 1e-4))))
        f.evaluate("([x, y, yaw, pitch]) => window.__tp(x, y, yaw, pitch)", [px, py, yaw, pitch])


def wait_focus(f, expected=None, t=2.5):
    if expected:
        expr = "(sub) => { const s = window.__S(); const a = document.querySelector('#act'); return !!(s && s.label && s.label.includes(sub) && a && a.classList.contains('on')); }"
        return wait_for(f, expr, t, arg=expected, step=0.1)
    expr = "(() => { const s = window.__S(); const a = document.querySelector('#act'); return !!(s && s.label && a && a.classList.contains('on')); })()"
    return wait_for(f, expr, t, step=0.1)


def is_flex(f, sel):
    return bool(f.evaluate("(s) => { const el = document.querySelector(s); return !!el && getComputedStyle(el).display === 'flex'; }", sel))


def exit_lock(f):
    try:
        f.evaluate("() => { if (document.pointerLockElement) document.exitPointerLock(); }")
    except Exception:
        pass


# Walkable Blender positions: (stand_x, stand_y, target_x, target_y)
SPOTS = {
    "note":    (-0.25, 2.15,  1.2,  2.15),
    "curtain": (-0.2,  1.55, -0.2,  0.55),
    "tin":     (-0.6,  3.62, -0.6,  4.62),
    "drawer":  ( 0.25, 1.12,  1.35, 1.12),
    "door":    ( 1.6,  3.55,  1.6,  4.55),
}

LIVING_START = {"x": 2.1, "y": 5.2}
# Walkable Blender positions in living room: (stand_x, stand_y, target_x, target_y, target_z)
LIVING_SPOTS = {
    "postcard":  ( 1.45, 2.82,  0.72, 2.82, 0.55),
    "lamp":      (-1.20, 1.40, -1.90, 2.00, 1.15),
    "tv":        ( 1.45, 3.00,  2.25, 3.00, 0.95),
    "roof_key":  ( 1.45, 3.30,  2.31, 3.30, 0.35),
    "roof_door": (-2.10, 5.55, -1.85, 5.90, 1.20),
}


def play_bedroom(f, tag, act_fn, close_card_fn, flip_ov_fn, close_ov_fn):
    has_tp = f.evaluate("typeof window.__tp === 'function'")
    if not has_tp:
        print(f"PAGEBUG: {tag} window.__tp missing on {URL}", flush=True)
        rec(f"{tag} __tp hook", False)
        return False

    # 1. Read note
    tp_aim(f, *SPOTS["note"])
    wait_focus(f, "紙條")
    pre = state(f)["label"]
    act_fn()
    wait_for(f, "(() => { const s = window.__S(); const c = document.querySelector('#card'); return !!(s && s.note && c && getComputedStyle(c).display === 'flex'); })()", 2.5, step=0.1)
    st = state(f)
    card_open = is_flex(f, "#card")
    rec(f"{tag} note", bool(st["note"]) and card_open, label=pre, note=st["note"], card=card_open)
    if card_open:
        close_card_fn()
        wait_for(f, "(() => { const c = document.querySelector('#card'); return !c || getComputedStyle(c).display === 'none'; })()", 2.0, step=0.1)

    # 2. Try tin before curtain -> blocked ("太暗")
    tp_aim(f, *SPOTS["tin"])
    wait_focus(f, "太暗")
    pre = state(f)["label"]
    act_fn()
    time.sleep(0.35)
    st = state(f)
    rec(f"{tag} tin blocked (dark)", ("太暗" in pre) and (not st["tin"]) and (not st["key"]), label=pre, tin=st["tin"])

    # 3. Try drawer before key -> blocked ("上鎖")
    tp_aim(f, *SPOTS["drawer"])
    wait_focus(f, "上鎖")
    pre = state(f)["label"]
    act_fn()
    time.sleep(0.35)
    st = state(f)
    rec(f"{tag} drawer blocked (locked)", ("上鎖" in pre) and (not st["drawer"]), label=pre, drawer=st["drawer"])

    # 4. Open curtain -> curtain=True and lamp >= 0.95
    tp_aim(f, *SPOTS["curtain"])
    wait_focus(f, "窗簾")
    pre = state(f)["label"]
    act_fn()
    wait_for(f, "(() => { const s = window.__S(); return !!(s && s.curtain && s.lamp >= 0.95); })()", 4.5, step=0.15)
    st = state(f)
    rec(f"{tag} curtain", bool(st["curtain"]) and st["lamp"] >= 0.95, label=pre, curtain=st["curtain"], lamp=round(st["lamp"], 3))

    # 5. Open tin -> tin=True and key=True
    tp_aim(f, *SPOTS["tin"])
    wait_focus(f, "鐵盒")
    pre = state(f)["label"]
    act_fn()
    wait_for(f, "(() => { const s = window.__S(); return !!(s && s.tin && s.key); })()", 2.5, step=0.1)
    st = state(f)
    rec(f"{tag} tin + key", bool(st["tin"]) and bool(st["key"]), label=pre, tin=st["tin"], key=st["key"])

    # 6. Try door before polaroid -> blocked (done=False)
    tp_aim(f, *SPOTS["door"])
    wait_focus(f)
    pre = state(f)["label"]
    act_fn()
    time.sleep(0.35)
    st = state(f)
    rec(f"{tag} door blocked (no clue)", bool(pre) and (not st["done"]), label=pre, done=st["done"])

    # 7. Open drawer with key -> drawer=True and #ov opens
    tp_aim(f, *SPOTS["drawer"])
    wait_focus(f, "抽屜")
    pre = state(f)["label"]
    act_fn()
    wait_for(f, "(() => { const s = window.__S(); const o = document.querySelector('#ov'); return !!(s && s.drawer && o && getComputedStyle(o).display === 'flex'); })()", 2.5, step=0.1)
    st = state(f)
    ov_open = is_flex(f, "#ov")
    rec(f"{tag} drawer", bool(st["drawer"]) and ov_open, label=pre, drawer=st["drawer"], ov=ov_open)

    # 8. Flip polaroid -> polaroid=True, then close #ov
    if ov_open:
        flip_ov_fn()
    wait_for(f, "!!(window.__S && window.__S().polaroid)", 2.0, step=0.1)
    st = state(f)
    rec(f"{tag} polaroid", bool(st["polaroid"]), polaroid=st["polaroid"])
    if is_flex(f, "#ov"):
        close_ov_fn()
        wait_for(f, "(() => { const o = document.querySelector('#ov'); return !o || getComputedStyle(o).display === 'none'; })()", 2.0, step=0.1)

    # 9. Open door -> transition into living room
    tp_aim(f, *SPOTS["door"])
    wait_focus(f, "離開房間")
    pre = state(f)["label"]
    act_fn()
    rec(f"{tag} bedroom door", "離開房間" in pre, label=pre)
    return True


def play_living(f, tag, act_fn, close_card_fn, click_lock_ok_fn):
    # 1. Wait for scene == 'living' and loading == false (up to 60s), check near start
    w = wait_for(f, "(() => { const s = window.__S(); return !!(s && s.scene === 'living' && !s.loading); })()", 60.0, step=0.2)
    st = state(f)
    d = dist2d(st["pos"], LIVING_START)
    entered = (w is not None) and st["scene"] == "living" and (not st["loading"]) and d < 0.6
    rec(f"{tag} enter living", entered, scene=st["scene"], loading=st["loading"], dist=round(d, 3), seconds=round(w, 1) if w is not None else None)
    if not entered:
        return

    # 2. Read postcard -> #card opens -> close; postcard == True
    tp_aim(f, *LIVING_SPOTS["postcard"])
    wait_focus(f, "明信片")
    pre = state(f)["label"]
    act_fn()
    wait_for(f, "(() => { const s = window.__S(); const c = document.querySelector('#card'); return !!(s && s.postcard && c && getComputedStyle(c).display === 'flex'); })()", 2.5, step=0.1)
    st = state(f)
    card_open = is_flex(f, "#card")
    if card_open:
        close_card_fn()
        wait_for(f, "(() => { const c = document.querySelector('#card'); return !c || getComputedStyle(c).display === 'none'; })()", 2.0, step=0.1)
    card_closed = not is_flex(f, "#card")
    rec(f"{tag} living postcard", bool(st["postcard"]) and card_open and card_closed, label=pre, postcard=st["postcard"], card=card_open, closed=card_closed)

    # 3. Floor lamp -> on (True), then off (False)
    tp_aim(f, *LIVING_SPOTS["lamp"])
    wait_focus(f, "開立燈")
    pre_on = state(f)["label"]
    act_fn()
    wait_for(f, "(() => { const s = window.__S(); return !!(s && s.lamp >= 0.99); })()", 2.5, step=0.1)
    st_on = state(f)
    lamp_on = st_on["lamp"] >= 0.95
    rec(f"{tag} living lamp on", lamp_on, label=pre_on, lamp=bool(lamp_on), kLamp=round(st_on["lamp"], 3))

    wait_focus(f, "關立燈")
    pre_off = state(f)["label"]
    act_fn()
    wait_for(f, "(() => { const s = window.__S(); return !!(s && s.lamp <= 0.01); })()", 2.5, step=0.1)
    st_off = state(f)
    lamp_off = st_off["lamp"] <= 0.05
    rec(f"{tag} living lamp off", lamp_off, label=pre_off, lamp=bool(not lamp_off), kLamp=round(st_off["lamp"], 3))

    # 4. TV cabinet lock: #lock opens -> wrong code (1,2,3) -> right code (3,5,4)
    tp_aim(f, *LIVING_SPOTS["tv"])
    wait_focus(f, "電視櫃")
    pre = state(f)["label"]
    act_fn()
    wait_for(f, "(() => { const el = document.querySelector('#lock'); return !!(el && getComputedStyle(el).display === 'flex'); })()", 2.5, step=0.1)
    lock_ui = is_flex(f, "#lock")
    rec(f"{tag} living lock overlay", lock_ui, label=pre, lock=lock_ui)
    if lock_ui:
        time.sleep(0.2)
        f.evaluate("() => window.__code(1, 2, 3)")
        click_lock_ok_fn()
        wait_for(f, "(() => { const s = window.__S(); return !!(s && s.wrong >= 1); })()", 2.5, step=0.1)
        st = state(f)
        rec(f"{tag} living lock wrong", st["wrong"] == 1 and (not st["lockOpen"]), wrong=st["wrong"], lockOpen=st["lockOpen"])
        wait_for(f, "(() => { const el = document.querySelector('#lock'); return !el || !el.classList.contains('shake'); })()", 1.5, step=0.1)

        f.evaluate("() => window.__code(3, 5, 4)")
        click_lock_ok_fn()
        wait_for(f, "(() => { const s = window.__S(); const el = document.querySelector('#lock'); return !!(s && s.lockOpen && (!el || getComputedStyle(el).display === 'none')); })()", 2.5, step=0.1)
        exit_lock(f)
        st = state(f)
        lock_closed = not is_flex(f, "#lock")
        rec(f"{tag} living lock solved", bool(st["lockOpen"]) and lock_closed, lockOpen=st["lockOpen"], closed=lock_closed)

    # 5. Take roof_key -> roofKey == True; open roof_door -> done == True & #end visible with "待續"
    time.sleep(0.7)
    tp_aim(f, *LIVING_SPOTS["roof_key"])
    wait_focus(f, "頂樓鑰匙")
    pre = state(f)["label"]
    act_fn()
    wait_for(f, "!!(window.__S && window.__S().roofKey)", 2.5, step=0.1)
    st = state(f)
    rec(f"{tag} living roof key", bool(st["roofKey"]), label=pre, roofKey=st["roofKey"])

    tp_aim(f, *LIVING_SPOTS["roof_door"])
    wait_focus(f, "頂樓的門")
    pre = state(f)["label"]
    act_fn()
    end_expr = "(() => { const s = window.__S(); const e = document.querySelector('#end'); if (!s || !s.done || !e) return false; const cs = getComputedStyle(e); return parseFloat(cs.opacity) >= 0.9 && cs.pointerEvents === 'auto'; })()"
    wait_for(f, end_expr, 6.0, step=0.15)
    st = state(f)
    end_vis = bool(f.evaluate(end_expr))
    end_text = f.evaluate("(() => { const e = document.querySelector('#end'); return e ? e.textContent.trim() : ''; })()")
    rec(f"{tag} living roof door + end", bool(st["done"]) and end_vis and ("待續" in end_text), label=pre, done=st["done"], end=end_vis, text=end_text)


with sync_playwright() as p:
    br = p.chromium.launch(channel="msedge", headless=False, args=["--disable-blink-features=AutomationControlled"])
    try:
        # ---------------- desktop (1280x760)
        pg = br.new_page(viewport={"width": 1280, "height": 760})
        watch(pg)
        try:
            t0 = time.time()
            pg.goto(URL, wait_until="commit", timeout=120000)
            f = game_frame(pg)
            w = ready(f)
            rec("desktop loads ready", w is not None, seconds=round(time.time() - t0, 1))
            f.click("#black")
            time.sleep(1.0)
            pg.screenshot(path=f"{OUT}/d0_started.png")
            exit_lock(f)
            time.sleep(0.3)

            a = state(f)
            pg.keyboard.down("KeyW")
            time.sleep(1.2)
            pg.keyboard.up("KeyW")
            time.sleep(0.1)
            b = state(f)
            moved = dist2d(a["pos"], b["pos"])
            rec("desktop held W moves", moved > 0.3, dist=round(moved, 2))

            wait_for(f, "getComputedStyle(document.querySelector('#black')).display === 'none'", 6.0, step=0.2)
            exit_lock(f)
            time.sleep(0.15)
            # Horizontal drag changes yaw; downward drag sets pitch ~ -0.47 so low items (drawer) are in view
            pg.mouse.move(640, 300)
            pg.mouse.down()
            pg.mouse.move(520, 405, steps=8)
            pg.mouse.up()
            time.sleep(0.2)
            exit_lock(f)
            c = state(f)
            rec("desktop drag changes yaw", abs(c["yaw"] - b["yaw"]) > 0.1, dyaw=round(c["yaw"] - b["yaw"], 2))

            def desk_act():
                pg.keyboard.press("e")

            def desk_close_card():
                pg.keyboard.press("e")
                wait_for(f, "(() => { const c = document.querySelector('#card'); return !c || getComputedStyle(c).display === 'none'; })()", 1.5, step=0.1)
                exit_lock(f)

            def desk_flip_ov():
                pg.keyboard.press("e")

            def desk_close_ov():
                pg.keyboard.press("e")
                wait_for(f, "(() => { const o = document.querySelector('#ov'); return !o || getComputedStyle(o).display === 'none'; })()", 1.5, step=0.1)
                exit_lock(f)

            def desk_click_lock_ok():
                exit_lock(f)
                f.click("#lockOk")
                time.sleep(0.1)
                exit_lock(f)

            if play_bedroom(f, "desktop", desk_act, desk_close_card, desk_flip_ov, desk_close_ov):
                play_living(f, "desktop", desk_act, desk_close_card, desk_click_lock_ok)
            pg.screenshot(path=f"{OUT}/d1_end.png")
        except Exception as e:
            rec("desktop run error", False, err=str(e))
        finally:
            pg.close()

        # ---------------- phone (390x844, touch emulation)
        ctx = br.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=3,
            is_mobile=True,
            has_touch=True,
            user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36",
        )
        pg = ctx.new_page()
        watch(pg)
        try:
            t0 = time.time()
            pg.goto(URL, wait_until="commit", timeout=120000)
            f = game_frame(pg)
            w = ready(f)
            rec("phone loads ready", w is not None, seconds=round(time.time() - t0, 1))
            pg.touchscreen.tap(195, 420)
            time.sleep(0.5)
            wait_for(f, "getComputedStyle(document.querySelector('#black')).display === 'none'", 6.0, step=0.2)
            pg.screenshot(path=f"{OUT}/m0_started.png")

            cdp = ctx.new_cdp_session(pg)

            def touch(kind, pts):
                cdp.send("Input.dispatchTouchEvent", {
                    "type": kind,
                    "touchPoints": [{"x": x, "y": y, "id": i} for i, (x, y) in enumerate(pts)],
                })

            jb = f.evaluate("(() => { const r = document.querySelector('#joy').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
            a = state(f)
            touch("touchStart", [(jb[0], jb[1])])
            for k in range(1, 6):
                touch("touchMove", [(jb[0], jb[1] - 10 * k)])
                time.sleep(0.05)
            time.sleep(1.2)
            touch("touchEnd", [])
            time.sleep(0.1)
            b = state(f)
            moved = dist2d(a["pos"], b["pos"])
            rec("phone joystick moves", moved > 0.2, dist=round(moved, 2))
            pg.screenshot(path=f"{OUT}/m1_walked.png")

            # Touch look-drag: changes yaw and tilts pitch ~ -0.51 so low items (drawer) are in view
            touch("touchStart", [(240, 220)])
            for k in range(1, 7):
                touch("touchMove", [(240 - 10 * k, 220 + 14 * k)])
                time.sleep(0.04)
            touch("touchEnd", [])
            time.sleep(0.15)
            c = state(f)
            rec("phone look drag changes yaw", abs(c["yaw"] - b["yaw"]) > 0.1, dyaw=round(c["yaw"] - b["yaw"], 2))

            def phone_act():
                pt = f.evaluate("""(() => {
                    const el = document.querySelector('#act');
                    if (!el || !el.classList.contains('on')) return null;
                    const r = el.getBoundingClientRect();
                    return [r.left + r.width / 2, r.top + r.height / 2];
                })()""")
                if pt:
                    touch("touchStart", [(pt[0], pt[1])])
                    time.sleep(0.05)
                    touch("touchEnd", [])

            def phone_close_card():
                time.sleep(0.6)
                pg.touchscreen.tap(195, 420)
                if not wait_for(f, "(() => { const c = document.querySelector('#card'); return !c || getComputedStyle(c).display === 'none'; })()", 1.2, step=0.1):
                    pg.touchscreen.tap(195, 420)

            def phone_flip_ov():
                time.sleep(0.7)
                pg.touchscreen.tap(195, 420)
                if not wait_for(f, "!!(window.__S && window.__S().polaroid)", 1.2, step=0.1):
                    pg.touchscreen.tap(195, 420)

            def phone_close_ov():
                time.sleep(0.7)
                pg.touchscreen.tap(195, 420)
                if not wait_for(f, "(() => { const o = document.querySelector('#ov'); return !o || getComputedStyle(o).display === 'none'; })()", 1.2, step=0.1):
                    pg.touchscreen.tap(195, 420)

            def phone_click_lock_ok():
                pt = f.evaluate("""(() => {
                    const el = document.querySelector('#lockOk');
                    if (!el) return null;
                    const r = el.getBoundingClientRect();
                    return [r.left + r.width / 2, r.top + r.height / 2];
                })()""")
                if pt:
                    touch("touchStart", [(pt[0], pt[1])])
                    time.sleep(0.05)
                    touch("touchEnd", [])

            if play_bedroom(f, "phone", phone_act, phone_close_card, phone_flip_ov, phone_close_ov):
                play_living(f, "phone", phone_act, phone_close_card, phone_click_lock_ok)
            pg.screenshot(path=f"{OUT}/m2_end.png")
        except Exception as e:
            rec("phone run error", False, err=str(e))
        finally:
            ctx.close()
    finally:
        br.close()

rec("no console error", not errors, errors=errors[:5])
print("VERDICT", "PASS" if (res and all(res)) else "FAIL", f"{sum(res)}/{len(res)}", flush=True)
