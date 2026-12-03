"""Curtain tie-back vs fabric (round 3 clip fix 1, 2026-12-02). For curtain states e (0 open .. 1 closed), every visible tie-back vertex is
tested against the curtain panels: from the stack's centre at the tie (mean x/z of the panel's vertices within 6 cm of the tie height) a
horizontal ray runs out toward the vertex; the outermost fabric hit within 35 cm is the bundle's surface there.
  clear = |vertex - centre| - |outermost fabric| (mm). Negative = fabric pokes outside the cord there (the cord goes through the curtain).
For the cord left hanging from its hook (curtains closing/closed): nearest fabric along 16 horizontal rays (mm).
Works on builds without names (old: BED.ties; curtains = PlaneGeometry 1 x 2.56). usage: python -X utf8 tiegap.py [url]"""
import sys, json
from playwright.sync_api import sync_playwright
url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8772/round2-threejs.html"
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge"); pg = b.new_page(viewport={"width": 640, "height": 360})
    pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    pg.click("#walkBtn"); pg.wait_for_function("__r2.walkState().on")
    r = pg.evaluate("""() => { const T = __r2._three, BED = __r2._bed; let root = BED.g; while (root.parent) root = root.parent;
      const cur = []; root.traverse(o => { const q = o.geometry && o.geometry.parameters; if (o.isMesh && q && q.width === 1 && q.height === 2.56) cur.push(o); });
      for (const o of cur) o.material.side = T.DoubleSide;
      const tieRoot = root.getObjectByName('curtain_ties') || BED.ties; const ties = []; tieRoot.traverse(o => o.isMesh && o.geometry.type !== 'CylinderGeometry' && ties.push(o));
      const shown = o => { for (let q = o; q; q = q.parent) if (!q.visible) return false; return true; };
      const rc = new T.Raycaster(), v = new T.Vector3(), out = [];
      for (const e of [0, .005, .02, .1, .5, 1]){ BED.ints.curtain.apply(e); root.updateMatrixWorld(true);
        const cen = cur.map(m => { const P = m.geometry.attributes.position; let sx = 0, sz = 0, n = 0, y0 = 0;
          for (let i = 0; i < P.count; i++){ v.fromBufferAttribute(P, i).applyMatrix4(m.matrixWorld); if (Math.abs(v.y - 1.0) < .06){ sx += v.x; sz += v.z; n++; } } return [sx / n, sz / n]; });
        const row = { e, loop: null, hang: null };
        for (const m of ties){ if (!shown(m)) continue; const P = m.geometry.attributes.position; let mn = 9, neg = 0, at = null, mh = 9;
          const hang = (m.name || '').includes('hang');
          for (let i = 0; i < P.count; i++){ v.fromBufferAttribute(P, i).applyMatrix4(m.matrixWorld);
            if (hang){ for (let k = 0; k < 16; k++){ const a = k / 16 * Math.PI * 2; rc.set(v, new T.Vector3(Math.cos(a), 0, Math.sin(a))); rc.far = .5; const h = rc.intersectObjects(cur, false)[0]; if (h) mh = Math.min(mh, h.distance); } continue; }
            const c = cen[v.z < 2 ? cen.findIndex(q => q[1] < 2) : cen.findIndex(q => q[1] >= 2)], C = new T.Vector3(c[0], v.y, c[1]), D = v.clone().sub(C), L = D.length();
            rc.set(C, D.normalize()); rc.far = .35; const hs = rc.intersectObjects(cur, false); const o = hs.length ? hs[hs.length - 1].distance : 0, cl = L - o;
            if (cl < mn){ mn = cl; at = [+v.x.toFixed(3), +v.y.toFixed(3), +v.z.toFixed(3)]; } if (cl < 0) neg++; }
          if (hang) row.hang = { min_mm: +(mh * 1000).toFixed(1) }; else row.loop = { min_clear_mm: +(mn * 1000).toFixed(1), verts_through: neg, verts: P.count, worst_at: at }; }
        out.push(row); }
      BED.ints.curtain.apply(0); return out; }""")
    b.close()
for row in r: print(json.dumps(row, ensure_ascii=False))
