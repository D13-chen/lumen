"""Poke-through probe (round 3, 2026-12-02): rays shot at an 'outer' mesh that should cover an 'inner' one. A ray that meets inner first
while outer lies further along the same ray = inner pokes through outer there; depth = how far (mm) inner sits outside outer.
Meshes are found by name anywhere in the scene (e.g. bed_duvet, bed_throw, bed_sweater).
usage: python -X utf8 clip.py <url> <inner> <outer> <dir x,y,z> <origin-plane spec> ...
  spec: 'x=-1;y=.2:.56:.01;z=2.74:4.06:.02'  (one fixed coordinate = where rays start, two ranges = the grid)
prints: rays, hits on outer, poke-throughs, max / p95 depth mm."""
import sys, json
from playwright.sync_api import sync_playwright
url, inner, outer, d, spec = sys.argv[1:6]
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge"); pg = b.new_page(viewport={"width": 640, "height": 360})
    pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    pg.click("#walkBtn"); pg.wait_for_function("__r2.walkState().on")
    r = pg.evaluate("""([inner, outer, d, spec]) => { const T = __r2._three, root = __r2._bed.g; root.updateMatrixWorld(true);
      let sc = root; while (sc.parent) sc = sc.parent; const I = [], O = []; sc.traverse(o => { if (o.isMesh && o.name === inner) I.push(o); if (o.isMesh && o.name === outer) O.push(o); });
      if (!I.length || !O.length) return { err: 'mesh not found ' + I.length + ' ' + O.length };
      const dir = new T.Vector3(...d).normalize(), rc = new T.Raycaster(); const ax = {}, fx = {};
      for (const part of spec.split(';')){ const [k, v] = part.split('='); if (v.includes(':')){ const [a, b, s] = v.split(':').map(Number); const L = []; for (let t = a; t <= b + 1e-9; t += s) L.push(t); ax[k] = L; } else fx[k] = +v; }
      const [k1, k2] = Object.keys(ax), k0 = Object.keys(fx)[0]; let n = 0, hitO = 0; const dep = [], where = [];
      for (const a of ax[k1]) for (const c of ax[k2]){ const o = { [k0]: fx[k0], [k1]: a, [k2]: c }; rc.set(new T.Vector3(o.x, o.y, o.z), dir); n++;
        const hi = rc.intersectObjects(I, false)[0], ho = rc.intersectObjects(O, false)[0]; if (!ho) continue; hitO++;
        if (hi && hi.distance < ho.distance - 1e-4){ dep.push((ho.distance - hi.distance) * 1000); where.push([+o.x.toFixed(3), +o.y.toFixed(3), +o.z.toFixed(3)]); } }
      dep.sort((a, b) => a - b); return { n, hitO, poke: dep.length, max: dep.length ? +dep[dep.length - 1].toFixed(1) : 0, p95: dep.length ? +dep[Math.floor(dep.length * .95)].toFixed(1) : 0, where: where.slice(0, 8) }; }""",
      [inner, outer, [float(v) for v in d.split(",")], spec])
    b.close()
print(json.dumps(r, ensure_ascii=False))
