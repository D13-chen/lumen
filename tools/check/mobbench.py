"""Round 3 item 10 (2026-12-02): phone-tier walk number. Edge emulating a phone (390x844 CSS px, DPR 3, touch, coarse pointer) so the page
takes its phone path (PBR.tier '512'); on this PC's GPU, so it is a proxy for the phone path's cost, not a phone's frame time.
Reports the tier the page chose, bytes fetched under assets/, and the walk bench (spawn grid/blinds/leaves, median of 120 frames) per round.
usage: python -X utf8 mobbench.py <out.txt> [url] [rounds=3]"""
import os, sys, time, statistics
from playwright.sync_api import sync_playwright
out = sys.argv[1]; url = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8772/round2-threejs.html"; R = int(sys.argv[3]) if len(sys.argv) > 3 else 3
log, errs, rows = [], [], []
with sync_playwright() as p:
    b = p.chromium.launch(channel=os.environ.get("LUMEN_BROWSER", "msedge" if os.name == "nt" else "chrome"))
    for r in range(R):
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True, has_touch=True)
        pg = ctx.new_page(); got = {}
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.on("console", lambda m: m.type == "error" and errs.append(m.text[:200]))
        def resp(x):
            if "/assets/" in x.url and x.status < 400:
                try: got[x.url] = len(x.body())
                except Exception: pass
            elif x.status >= 400: errs.append(f"HTTP {x.status} {x.url}")
        pg.on("response", resp)
        pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=120000)
        tier = "512" if any("_512.jpg" in u for u in got) else "1k"  # PBR is module-scoped: read the tier off the maps it fetched
        n1k = sum(1 for u in got if "_1k.jpg" in u or "/1k/" in u)
        pg.click("#walkBtn"); time.sleep(1); pg.evaluate("__r2.walkPose(null)"); d = {}
        for m in ("grid", "blinds", "leaves"):
            pg.evaluate(f"__r2.set({{mode:'{m}',t:0,seed:0}})"); d[m] = pg.evaluate("__r2.bench(120)")["median"]
        cv = pg.evaluate("(()=>{const c=document.querySelector('canvas');return [c.width,c.height]})()")
        rows.append(d); log.append(f"round{r + 1} tier {tier} canvas {cv} assets {len(got)} files {sum(got.values()):,} bytes (1k maps {n1k}) spawn {d['grid']}/{d['blinds']}/{d['leaves']}"); print(log[-1], flush=True)
        ctx.close()
    b.close()
log.append("median spawn " + "/".join(f"{statistics.median(x[k] for x in rows):.2f}" for k in ("grid", "blinds", "leaves")))
log.append("errors: " + (str(errs) if errs else "[]"))
open(out, "w", encoding="utf-8").write("\n".join(log) + "\n"); print("\n".join(log[-2:]))
