"""Issue #10 regression gate: phone 375x812 real button click (#walkBtn) into walk mode.

Checks two things without ever using __r2.set({walk:true}):
1. Normal phone load (375x812 DPR 3 touch): #walkBtn starts disabled while loading, unlocks to '走動模式',
   real pg.click('#walkBtn') enters walk mode, and bed / armchair / side table are all present, opaque,
   have envMap, and actually draw solid pixels (verified by toggling visibility against background).
2. Partial-failure race: one unrelated prop (ceramic_vase_02) returns 404 while bed/chair/table take 2.5 s.
   The button must NOT unlock before bed/chair/table finish loading, and pbrEnvCapture must still run.

usage: python -X utf8 walkbtn.py [outdir] [url]"""
import asyncio, base64, io, json, math, os, sys
import numpy as np
from PIL import Image
from playwright.async_api import async_playwright

OUT = sys.argv[1] if len(sys.argv) > 1 else "out/walkbtn"
URL = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8772/round2-threejs.html"
CH = os.environ.get("LUMEN_BROWSER", "msedge" if os.name == "nt" else "chrome")
os.makedirs(OUT, exist_ok=True)


def look_pose(p, look):
    dx, dy, dz = look[0] - p[0], look[1] - p[1], look[2] - p[2]
    d = math.sqrt(dx * dx + dy * dy + dz * dz)
    return {"p": p, "yaw": math.atan2(-dx, -dz), "pitch": math.asin(max(-1.0, min(1.0, dy / d)))}


BED_POSE = look_pose([-0.6, 1.45, 2.2], [0.85, 0.50, 3.45])
CHAIR_POSE = look_pose([0.2, 1.45, 2.2], [-1.45, 0.50, 3.60])


async def grab(pg):
    d = await pg.evaluate("document.getElementById('c').toDataURL('image/png')")
    return np.asarray(Image.open(io.BytesIO(base64.b64decode(d.split(",")[1]))).convert("RGB"), dtype=np.int16)


def diff_px(a, b, tol=8):
    return int((np.abs(a - b).max(axis=2) > tol).sum())


async def check_solid_px(pg, pose, group_js, out_png=None):
    await pg.evaluate(f"__r2.walkPose({json.dumps(pose)})")
    await asyncio.sleep(0.45)
    a = await grab(pg)
    if out_png:
        Image.fromarray(a.astype(np.uint8)).save(out_png)
    cnt = await pg.evaluate(f"(() => {{ const ms = {group_js}; for (const m of ms) m.visible = false; __r2.walkPose({json.dumps(pose)}); return ms.length; }})()")
    await asyncio.sleep(0.35)
    b = await grab(pg)
    await pg.evaluate(f"(() => {{ const ms = {group_js}; for (const m of ms) m.visible = true; __r2.walkPose({json.dumps(pose)}); }})()")
    return cnt, diff_px(a, b)


BED_JS = "__r2._bed.g.children.filter(o => o.isMesh && ['bed_frame','bed_mattress','bed_duvet','bed_pillow1','bed_pillow2'].includes(o.name))"
CHAIR_JS = "(__r2.pbr.ph.modern_arm_chair_01 || [])"
TABLE_JS = "(__r2.pbr.ph.side_table_01 || [])"

INSPECT_JS = """() => {
  const bed = __r2._bed.g.children.filter(o => o.isMesh && ['bed_frame','bed_mattress','bed_duvet','bed_pillow1','bed_pillow2'].includes(o.name));
  const chair = __r2.pbr.ph.modern_arm_chair_01 || [];
  const table = __r2.pbr.ph.side_table_01 || [];
  const ok = ms => ms.length > 0 && ms.every(o => o.visible && !o.material.transparent && o.material.opacity === 1 && !!o.material.envMap);
  return {
    walkOn: __r2.walkState().on,
    hasEnv: !!__r2.pbr.env,
    bedN: bed.length, bedOk: ok(bed),
    chairN: chair.length, chairOk: ok(chair),
    tableN: table.length, tableOk: ok(table),
  };
}"""


async def main():
    res = {}
    errs = []
    async with async_playwright() as p:
        b = await p.chromium.launch(channel=CH)

        # 1) Normal phone 375x812 click test
        ctx = await b.new_context(viewport={"width": 375, "height": 812}, device_scale_factor=3, is_mobile=True, has_touch=True)
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(f"normal pageerror: {str(e)[:200]}"))
        pg.on("console", lambda m: m.type == "error" and errs.append(f"normal console: {m.text[:200]}"))
        await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
        init_btn = await pg.evaluate("(() => { const b = document.getElementById('walkBtn'); return { disabled: b.disabled, text: b.textContent }; })()")
        await pg.wait_for_function("window.__r2 && !document.getElementById('walkBtn').disabled", timeout=90000)
        ready_btn = await pg.evaluate("(() => { const b = document.getElementById('walkBtn'); return { disabled: b.disabled, text: b.textContent }; })()")
        await pg.click("#walkBtn")
        await asyncio.sleep(0.8)
        st = await pg.evaluate(INSPECT_JS)
        bed_n, bed_px = await check_solid_px(pg, BED_POSE, BED_JS, f"{OUT}/normal-bed.png")
        ch_n, ch_px = await check_solid_px(pg, CHAIR_POSE, CHAIR_JS, f"{OUT}/normal-chair.png")
        tb_n, tb_px = await check_solid_px(pg, CHAIR_POSE, TABLE_JS)
        res["normal"] = {
            "init_btn": init_btn, "ready_btn": ready_btn, **st,
            "bed_px": bed_px, "chair_px": ch_px, "table_px": tb_px,
            "pass": (init_btn["disabled"] and "載入中" in init_btn["text"]
                     and ready_btn["text"] == "走動模式"
                     and st["walkOn"] and st["hasEnv"] and st["bedOk"] and st["chairOk"] and st["tableOk"]
                     and bed_px > 10000 and ch_px > 3000 and tb_px > 1500 and not errs),
        }
        await ctx.close()

        # 2) Partial-failure race: unrelated prop 404 while bed/chair/table are delayed 2.5s
        ctx = await b.new_context(viewport={"width": 375, "height": 812}, device_scale_factor=3, is_mobile=True, has_touch=True)
        pg = await ctx.new_page()

        async def route_race(route):
            u = route.request.url
            if "ceramic_vase_02_1k.json" in u:
                await route.fulfill(status=404, body="not found")
                return
            if any(k in u for k in ("bed.json", "modern_arm_chair_01_1k.json", "side_table_01_1k.json")):
                await asyncio.sleep(2.5)
            await route.continue_()

        await pg.route("**/*", route_race)
        await pg.goto(URL, wait_until="commit", timeout=90000)
        await pg.wait_for_function("window.__r2 && !document.getElementById('walkBtn').disabled", timeout=90000)
        await pg.click("#walkBtn")
        await asyncio.sleep(0.5)
        st2 = await pg.evaluate(INSPECT_JS)
        _, bed_px2 = await check_solid_px(pg, BED_POSE, BED_JS, f"{OUT}/race-bed.png")
        _, ch_px2 = await check_solid_px(pg, CHAIR_POSE, CHAIR_JS, f"{OUT}/race-chair.png")
        _, tb_px2 = await check_solid_px(pg, CHAIR_POSE, TABLE_JS)
        res["race_404"] = {
            **st2, "bed_px": bed_px2, "chair_px": ch_px2, "table_px": tb_px2,
            "pass": (st2["walkOn"] and st2["hasEnv"] and st2["bedOk"] and st2["chairOk"] and st2["tableOk"]
                     and bed_px2 > 10000 and ch_px2 > 3000 and tb_px2 > 1500),
        }
        await ctx.close()
        await b.close()

    res["errors"] = errs
    ok = res["normal"]["pass"] and res["race_404"]["pass"]
    print(json.dumps(res, ensure_ascii=False))
    print("ALL PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


asyncio.run(main())
