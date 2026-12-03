"""Round 3 (2026-12-02): Poly Haven model material audit.
usage: python -X utf8 phaudit.py <outdir> [url]
Prints each converted mesh's material state (albedo/roughness/normal colorSpace, glTF metalness it had, env map, patch ran),
then, in one fixed camera per model, the mean luminance (Rec.709, 0-255) of the model's pixels with its own Poly Haven material
vs the same mesh painted with the hand-made walnut's albedo (ALB.walnut) under the same light. Pixels = where a black paint changes the frame.
Saves <outdir>/audit-<model>-{own,walnut}.png."""
import sys, os, json, base64, io, numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
out = sys.argv[1]; url = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8772/round2-threejs.html"; os.makedirs(out, exist_ok=True)
CAM = {"p": [-.45, 1.35, 2.6], "look": [-1.55, .5, 3.6]}
errs = []
def lum(b): a = np.asarray(Image.open(io.BytesIO(b)).convert("RGB"), float); return .2126 * a[..., 0] + .7152 * a[..., 1] + .0722 * a[..., 2]
with sync_playwright() as p:
    br = p.chromium.launch(channel="msedge"); pg = br.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.on("console", lambda m: m.type in ("error", "warning") and "GPU stall" not in m.text and errs.append(m.text[:300]))
    pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    pg.click("#walkBtn"); pg.wait_for_function("__r2.walkState().on")
    have = pg.evaluate("Object.keys(__r2.intState())"); pg.evaluate(f"__r2.set({{ints:{json.dumps({k: 0 for k in have})}}})")
    def shot():
        for _ in range(2): pg.evaluate(f"__r2.set({{cam:{json.dumps(CAM)},mode:'grid',tone:'olive',t:0,seed:0}})"); pg.wait_for_timeout(500)
        return base64.b64decode(pg.evaluate("document.getElementById('c').toDataURL('image/png')").split(",")[1])
    shot()
    diag = pg.evaluate("""__r2.pbr.mats.filter(m => m.userData.ph).map(m => Object.assign({}, m.userData.ph, { metalNow: m.metalness, env: !!m.envMap, patched: !!m.userData.patched,
      tint: m.color.getHexString(), mapNow: m.map && m.map.colorSpace }))""")
    for d in diag: print("mat", json.dumps(d, ensure_ascii=False))
    print("calWood patched", pg.evaluate("!!__r2.pbr.calWood.userData.patched"), "env", pg.evaluate("!!__r2.pbr.calWood.envMap"))
    # per model, then per glTF material of that model (so a dark-by-design cushion does not hide how the wood parts sit)
    groups = pg.evaluate("Object.entries(__r2.pbr.ph).flatMap(([k, os]) => [[k, ''], ...[...new Set(os.map(o => o.material.userData.ph.mat))].map(m => [k, m])])")
    for name, mat in groups:
        sel = f"__r2.pbr.ph['{name}'].filter(o => !'{mat}' || (o.userData.own || o.material).userData.ph.mat === '{mat}')"
        own = shot()
        pg.evaluate(f"""(async () => {{ const T = await import('three'); window.__blk = window.__blk || new T.MeshBasicMaterial({{ color: 0 }});
          for (const o of {sel}) {{ o.userData.own = o.material; o.material = __blk; }} }})()""")
        blk = shot()
        pg.evaluate(f"for (const o of {sel}) o.material = __r2.pbr.calWood")
        wal = shot()
        pg.evaluate(f"for (const o of {sel}) o.material = o.userData.own")
        if mat: name = f"{name}[{mat}]"
        Lo, Lb, Lw = lum(own), lum(blk), lum(wal); m = np.abs(Lo - Lb) > 2
        open(f"{out}/audit-{name}-own.png", "wb").write(own); open(f"{out}/audit-{name}-walnut.png", "wb").write(wal)
        print(f"model {name}: px {int(m.sum())} own {Lo[m].mean():.2f} walnut-albedo {Lw[m].mean():.2f} ratio {Lo[m].mean() / Lw[m].mean():.3f}")
    br.close()
print("errors:", errs or "[]")
