import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch(channel="msedge", args=['--use-angle=swiftshader','--enable-unsafe-swiftshader']); pg=b.new_page()
    msgs=[]; pg.on('console',lambda m: msgs.append(m.type+': '+m.text[:600])); pg.on('pageerror',lambda e: msgs.append('PAGEERR '+str(e)[:600]))
    pg.goto(sys.argv[1]); pg.wait_for_timeout(25000)
    for m in msgs:
        if 'error' in m.lower() or 'ERR' in m: print(m)
    print('state', pg.evaluate("JSON.stringify(window.__r2 && {ready:__r2.ready,error:__r2.error})"))
    b.close()
