import os, sys
from playwright.sync_api import sync_playwright
# usage: shotmany.py url out1.png '{state1}' out2.png '{state2}' ...   (SwiftShader, one browser)
url, pairs = sys.argv[1], sys.argv[2:]
ch = os.environ.get("LUMEN_BROWSER", "msedge" if os.name == "nt" else "chrome")
args = [] if os.environ.get("LUMEN_NO_SWIFTSHADER") else ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
with sync_playwright() as p:
    b = p.chromium.launch(channel=ch, args=args)
    pg = b.new_page(viewport={"width": 720, "height": 1000})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.on("console", lambda m: m.type in ("error", "warning") and "GPU stall" not in m.text and errs.append(m.text[:300]))
    pg.goto(url, timeout=90000); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=120000)
    print("error:", pg.evaluate("__r2.error"))
    for out, st in zip(pairs[::2], pairs[1::2]):
        pg.evaluate(f"__r2.set({st})"); pg.locator("canvas#c").screenshot(path=out); print("saved", out)
    print("errors:", errs or "[]"); b.close()
