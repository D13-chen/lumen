import sys, json
import numpy as np
from PIL import Image
import io
from playwright.sync_api import sync_playwright
# motion check + teal + bench (real GPU when noswift)
swift = "swift" in sys.argv
args = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] if swift else []
url = "http://localhost:8772/round2-threejs.html"
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", args=args)
    pg = b.new_page(viewport={"width": 720, "height": 1000})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.on("console", lambda m: m.type == "error" and errs.append(m.text[:300]))
    pg.goto(url)
    pg.wait_for_function("window.__r2 && (window.__r2.ready || window.__r2.error)", timeout=90000)
    print("renderer:", pg.evaluate("(()=>{const c=document.createElement('canvas').getContext('webgl2');const e=c.getExtension('WEBGL_debug_renderer_info');return e?c.getParameter(e.UNMASKED_RENDERER_WEBGL):'?'})()"))
    cv = pg.locator("canvas#c")
    if not swift:
        for m in ["grid", "blinds", "leaves"]:
            pg.evaluate(f"__r2.set({{mode:'{m}',t:0,seed:0}})")
            print("bench", m, pg.evaluate("__r2.bench(120)"))
    else:
        def grab(st):
            pg.evaluate(f"__r2.set({st})")
            return np.asarray(Image.open(io.BytesIO(cv.screenshot())).convert("RGB")).astype(int)
        for m in ["grid", "blinds", "leaves"]:
            a = grab(f"{{mode:'{m}',t:0,seed:0}}"); c = grab(f"{{mode:'{m}',t:3,seed:0}}"); a2 = grab(f"{{mode:'{m}',t:0,seed:0}}")
            d = np.abs(a - c).max(axis=2); d0 = np.abs(a - a2).max(axis=2)
            Image.fromarray(c.astype(np.uint8)).save(f"t3-{m}.png")
            print(f"motion {m}: t0 vs t3 pixels changed >8: {100*(d>8).mean():.2f}%  | t0 vs t0 repeat: {100*(d0>8).mean():.2f}%")
        pg.evaluate("__r2.set({mode:'grid',tone:'teal',t:0,seed:0})")
        cv.screenshot(path="full-grid-teal.png")
    print("errors:", errs)
    b.close()
