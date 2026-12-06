"""Item 2 add-on: where the per-frame budget goes. Lists the heaviest meshes by triangle count under __r2._bed.g,
then benches the spawn and wall-patch views with each heavy group hidden (desktop and phone emulation).
    python -X utf8 tools/check/health_cost.py      (needs the local server on :8773)
Hiding a mesh is a measurement only: it says what a cheaper version of that object could save, not that it should go.
"""
import json, statistics
from playwright.sync_api import sync_playwright
URL = "http://localhost:8773/round2-threejs.html"
VIEWS = {"spawn": None, "wallpatch": {"p": [.85, 1.45, 4.68], "look": [.2, 1.5, 0]}}
LIST = """(()=>{ const out=[]; __r2._bed.g.traverse(o=>{ if(!o.isMesh||!o.geometry) return; const g=o.geometry;
  const n=(g.index?g.index.count:g.attributes.position.count)/3*(o.isInstancedMesh?o.count:1);
  let p=o, nm=o.name; while(!nm&&p.parent){ p=p.parent; nm=p.name; } out.push({uuid:o.uuid, name:nm||'(unnamed)', tris:Math.round(n)}); });
  return out; })()"""
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    for tag in ["desk", "phone"]:
        ctx = (b.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=3, is_mobile=True, has_touch=True) if tag == "phone"
               else b.new_context(viewport={"width": 1280, "height": 720}))
        pg = ctx.new_page(); pg.goto(URL); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
        pg.click("#walkBtn"); pg.wait_for_function("__r2.walkState().on")
        ms = pg.evaluate(LIST); tot = sum(m["tris"] for m in ms)
        agg = {}
        for m in ms: agg.setdefault(m["name"], [0, []]); agg[m["name"]][0] += m["tris"]; agg[m["name"]][1].append(m["uuid"])
        top = sorted(agg.items(), key=lambda kv: -kv[1][0])[:10]
        if tag == "desk":
            print(f"meshes {len(ms)}, triangles {tot}")
            for nm, (t, u) in top: print(f"  {nm:32s} {t:7d} tris  {len(u)} meshes")
        for vn, cam in VIEWS.items():
            pg.evaluate("__r2.walkPose()") if cam is None else pg.evaluate(f"__r2.set({{cam:{json.dumps(cam)}}})")
            pg.wait_for_timeout(300)
            bench = lambda: statistics.median([pg.evaluate("__r2.bench(90)")["median"] for _ in range(3)])
            base = bench(); print(f"{tag} {vn} all visible: {base:.2f} ms")
            for nm, (t, u) in top[:6]:
                pg.evaluate(f"(()=>{{const s=new Set({json.dumps(u)}); __r2._bed.g.traverse(o=>{{ if(s.has(o.uuid)) o.visible=false; }});}})()")
                v = bench()
                pg.evaluate(f"(()=>{{const s=new Set({json.dumps(u)}); __r2._bed.g.traverse(o=>{{ if(s.has(o.uuid)) o.visible=true; }});}})()")
                print(f"{tag} {vn}   hide {nm:28s} {v:.2f} ms  ({v-base:+.2f})")
        ctx.close()
    b.close()
