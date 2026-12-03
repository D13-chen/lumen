"""Coat-stand base check (round 3 clip fix 3, 2026-12-02). Stand parts = meshes whose bounding box lies within r .3 m of the pole axis
(x 1.74, z 5.3) and reaches below y .3 (legs, feet, pole), so the same script measures builds with or without named meshes.
Prints, in mm:
  floor  - per part, the lowest vertex y (negative = sunk into the floor), and per foot-touching part the share of its bottom ring on y 0;
  clear  - from every stand vertex below y .45, 24 horizontal rays to all other meshes: the nearest hit (wall, skirting, furniture) and what;
  inside - stand vertices inside another (non-stand) mesh (the nearest surface along any of 5 axis rays is met from its back; vertices lying on the floor plane, |y| < .5 mm, count as contact, not inside) and stand vertices below the floor (y < -0.5 mm).
usage: python -X utf8 standgap.py [url]"""
import sys, json
from playwright.sync_api import sync_playwright
url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8772/round2-threejs.html"
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge"); pg = b.new_page(viewport={"width": 640, "height": 360})
    pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    pg.click("#walkBtn"); pg.wait_for_function("__r2.walkState().on")
    r = pg.evaluate("""() => { const T = __r2._three; let root = __r2._bed.g; while (root.parent) root = root.parent; root.updateMatrixWorld(true);
      const all = [], st = []; root.traverse(o => { if (!o.isMesh || !o.visible) return; all.push(o); const bb = new T.Box3().setFromObject(o);
        const r = Math.max(Math.hypot(bb.min.x - 1.74, bb.min.z - 5.3), Math.hypot(bb.max.x - 1.74, bb.max.z - 5.3), Math.hypot(bb.min.x - 1.74, bb.max.z - 5.3), Math.hypot(bb.max.x - 1.74, bb.min.z - 5.3));
        if (r < .3 && bb.min.y < .3) st.push(o); });
      const oth = all.filter(o => !st.includes(o)); for (const o of oth) if (o.material && !Array.isArray(o.material)) o.material.side = T.DoubleSide;
      const rc = new T.Raycaster(), parts = [], v = new T.Vector3(); let best = [9, '', null], ins = 0, insAt = [], below = 0, nv = 0;
      for (const m of st){ const P = m.geometry.attributes.position; let lo = 9; const ys = [];
        for (let i = 0; i < P.count; i++){ v.fromBufferAttribute(P, i).applyMatrix4(m.matrixWorld); lo = Math.min(lo, v.y); ys.push(v.y); nv++;
          if (v.y < -.0005) below++;
          if (v.y < .45){ for (let k = 0; k < 24; k++){ const a = k / 24 * Math.PI * 2; rc.set(v, new T.Vector3(Math.cos(a), 0, Math.sin(a))); rc.far = 1;
              const h = rc.intersectObjects(oth, false)[0]; if (h && h.distance < best[0]) best = [h.distance, (h.object.name || h.object.geometry.type) + ' ' + (h.object.parent && h.object.parent.name || ''), [+h.point.x.toFixed(3), +h.point.y.toFixed(3), +h.point.z.toFixed(3)]]; }
            rc.far = .5; if (v.y > .0005) for (const d of [[1,0,0],[-1,0,0],[0,0,1],[0,0,-1],[0,1,0]]){ const D = new T.Vector3(...d); rc.set(v, D); const h = rc.intersectObjects(oth, false)[0];
              if (h && h.face && h.face.normal.clone().transformDirection(h.object.matrixWorld).dot(D) > 0){ ins++; insAt.push([m.name || m.geometry.type, +v.y.toFixed(4), h.object.name || h.object.geometry.type, d.join('')]); break; } } rc.far = Infinity; } }
        const onFloor = ys.filter(y => Math.abs(y - lo) < .0005).length;
        parts.push({ name: m.name || m.geometry.type, lowest_mm: +(lo * 1000).toFixed(1), verts_at_lowest: onFloor, verts: P.count }); }
      return { parts, clear_mm: +(best[0] * 1000).toFixed(1), clear_to: best[1], clear_at: best[2], inside: ins, inside_at: insAt.filter((x, i) => i % Math.max(1, Math.floor(insAt.length / 8)) === 0).slice(0, 8), below_floor: below, stand_verts: nv }; }""")
    b.close()
print(json.dumps(r, ensure_ascii=False, indent=1))
