import os, sys
from playwright.sync_api import sync_playwright
ch = os.environ.get("LUMEN_BROWSER", "msedge" if os.name == "nt" else "chrome")
args = [] if os.environ.get("LUMEN_NO_SWIFTSHADER") else ['--use-angle=swiftshader','--enable-unsafe-swiftshader']
with sync_playwright() as p:
    b=p.chromium.launch(channel=ch, args=args); pg=b.new_page()
    msgs=[]; pg.on('console',lambda m: msgs.append(m.type+': '+m.text[:600])); pg.on('pageerror',lambda e: msgs.append('PAGEERR '+str(e)[:600]))
    pg.goto(sys.argv[1], timeout=90000); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=120000); pg.wait_for_timeout(3000)
    for m in msgs:
        if 'error' in m.lower() or 'ERR' in m: print(m)
    print('state', pg.evaluate("JSON.stringify(window.__r2 && {ready:__r2.ready,error:__r2.error})"))
    b.close()
