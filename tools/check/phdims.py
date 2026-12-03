"""World-space bounding boxes (metres) of every Poly Haven model in the walk scene, per model and per glTF mesh/material,
plus a downward ray grid over the chair to find seat and arm heights. usage: python -X utf8 phdims.py [url]"""
import sys, json
from playwright.sync_api import sync_playwright
url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8772/round2-threejs.html"
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge"); pg = b.new_page(viewport={"width": 1280, "height": 720})
    pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    pg.click("#walkBtn"); pg.wait_for_function("__r2.walkState().on")
    r = pg.evaluate("""(async () => { const T = await import('three'); const out = {}, f = v => v.toArray().map(x => +x.toFixed(3));
      for (const [k, os] of Object.entries(__r2.pbr.ph)){ const all = new T.Box3(); const parts = {};
        for (const o of os){ o.updateWorldMatrix(true, false); const bb = new T.Box3().setFromObject(o); all.union(bb);
          const key = o.name + '[' + o.material.userData.ph.mat + ']'; parts[key] = { min: f(bb.min), max: f(bb.max) }; }
        out[k] = { min: f(all.min), max: f(all.max), size: f(all.getSize(new T.Vector3())), parts }; }
      const ch = __r2.pbr.ph['modern_arm_chair_01']; if (ch){ const rc = new T.Raycaster(), bb = new T.Box3(); ch.forEach(o => bb.expandByObject(o)); const c = bb.getCenter(new T.Vector3());
        const hy = []; for (let i = -4; i <= 4; i++) for (let j = -4; j <= 4; j++){ const x = c.x + i * (bb.max.x - bb.min.x) / 9, z = c.z + j * (bb.max.z - bb.min.z) / 9;
          rc.set(new T.Vector3(x, 2, z), new T.Vector3(0, -1, 0)); const h = rc.intersectObjects(ch, false)[0]; if (h) hy.push([+x.toFixed(2), +z.toFixed(2), +h.point.y.toFixed(3), h.object.material.userData.ph.mat]); }
        out.chairRays = hy; }
      return out; })()""")
    b.close()
for k, v in r.items():
    if k == "chairRays": continue
    print(k, "min", v["min"], "max", v["max"], "size", v["size"])
    for n, q in v["parts"].items(): print("   ", n, q["min"], q["max"])
if "chairRays" in r:
    from collections import defaultdict
    by = defaultdict(list)
    for x, z, y, m in r["chairRays"]: by[m].append(y)
    for m, ys in by.items(): ys.sort(); print("chair ray hits", m, "n", len(ys), "min", ys[0], "median", ys[len(ys) // 2], "max", ys[-1])
