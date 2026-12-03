"""Book-on-chair contact (round 3 clip fix 2, 2026-12-02): for the book group 'chair_book' at interaction states e = 0..1, every book vertex
(visible meshes only: the invisible click proxy is skipped) is tested against everything else under the chair group (chair model, throw): a ray from 40 cm above the vertex straight down; the first
non-book surface it meets is the support. gap = vertex y - support y (mm, negative = the book is sunk into it). Also: book vertices that are
inside a chair mesh (odd number of crossings along +x) = passing through. Prints per state: min gap, the 5 lowest-gap verts, inside count.
usage: python -X utf8 bookgap.py [url]"""
import sys, json
from playwright.sync_api import sync_playwright
url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8772/round2-threejs.html"
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge"); pg = b.new_page(viewport={"width": 640, "height": 360})
    pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    pg.click("#walkBtn"); pg.wait_for_function("__r2.walkState().on")
    r = pg.evaluate("""() => { const T = __r2._three, BED = __r2._bed; let root = BED.g; while (root.parent) root = root.parent;
      const bk = root.getObjectByName('chair_book'); if (!bk) return { err: 'no chair_book' }; const ch = root.getObjectByName('chair_throw').parent; // the chair group (the book sits in a tilt group under it)
      const book = [], other = []; bk.traverse(o => o.isMesh && o.visible && book.push(o)); ch.traverse(o => { if (o.isMesh && o.visible && o.parent !== bk && !book.includes(o)) other.push(o); }); // invisible click proxies are not the book
      for (const o of other) if (o.material) o.material.side = T.DoubleSide; // count back faces as surfaces too (for the inside test)
      const rc = new T.Raycaster(), dn = new T.Vector3(0, -1, 0), px = new T.Vector3(1, 0, 0), out = [];
      for (const e of [0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1]){ BED.ints.book.apply(e); root.updateMatrixWorld(true);
        const g = [], ins = []; for (const m of book){ const P = m.geometry.attributes.position, v = new T.Vector3();
          for (let i = 0; i < P.count; i++){ v.fromBufferAttribute(P, i).applyMatrix4(m.matrixWorld);
            rc.set(v.clone().add(new T.Vector3(0, .4, 0)), dn); const h = rc.intersectObjects(other, false)[0];
            if (h) g.push([+((v.y - h.point.y) * 1000).toFixed(1), h.object.name || h.object.parent.name, [+v.x.toFixed(3), +v.y.toFixed(3), +v.z.toFixed(3)]]);
            rc.set(v, px); const n = rc.intersectObjects(other, false).length; if (n % 2) ins.push([+v.x.toFixed(3), +v.y.toFixed(3), +v.z.toFixed(3)]); } }
        g.sort((a, b) => a[0] - b[0]); out.push({ e, min: g.length ? g[0][0] : null, low5: g.slice(0, 5), inside: ins.length, insideAt: ins.slice(0, 3) }); }
      BED.ints.book.apply(0); return out; }""")
    b.close()
for row in (r if isinstance(r, list) else [r]): print(json.dumps(row, ensure_ascii=False))
