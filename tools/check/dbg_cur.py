import sys, base64, json
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge"); pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.goto("http://localhost:8772/round2-threejs.html"); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    pg.evaluate('__r2.set({cam:{p:[-.5,1.45,2.1],look:[-2,1.6,2.1]},mode:"grid",tone:"olive",t:0,seed:0})')
    js = sys.argv[1]
    print(pg.evaluate(js))
    pg.evaluate('__r2.set({})')
    d = pg.evaluate("document.getElementById('c').toDataURL('image/png')"); open("out/bed/dbg.png", "wb").write(base64.b64decode(d.split(",")[1]))
    b.close()
