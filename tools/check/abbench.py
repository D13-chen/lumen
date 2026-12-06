"""Interleaved A/B walk bench (round 3, 2026-12-02): one Python process, one Edge, pages loaded A B A B ... (fresh page each turn).
Per turn: walk mode, spawn pose, bench(120) as in walk.py for grid/blinds/leaves; also 'window grid' as a reference.
Reports per side the median of the per-turn medians, and B - A. Rule: |B-A| <= 0.3 ms = noise; > 0.3 ms = B's cost.
usage: python -X utf8 abbench.py <out.txt> <urlA> <urlB> [rounds=5]"""
import os, sys, json, statistics, time
from playwright.sync_api import sync_playwright
out, A, B = sys.argv[1:4]; R = int(sys.argv[4]) if len(sys.argv) > 4 else 5
WIN = {"p": [-.6, 1.45, 2.1], "look": [-2, 1.5, 2.1]}
res = {"A": [], "B": []}; errs = []; log = []
with sync_playwright() as p:
    b = p.chromium.launch(channel=os.environ.get("LUMEN_BROWSER", "msedge" if os.name == "nt" else "chrome"))
    for r in range(R):
        for side, url in (("A", A), ("B", B)):
            pg = b.new_page(viewport={"width": 1280, "height": 720})
            pg.on("pageerror", lambda e, s=side: errs.append(f"{s} {str(e)[:200]}"))
            pg.on("console", lambda m, s=side: m.type == "error" and errs.append(f"{s} {m.text[:200]}"))
            pg.on("response", lambda x, s=side: x.status >= 400 and errs.append(f"{s} HTTP {x.status} {x.url}"))
            pg.goto(url); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
            if pg.evaluate("__r2.error"): errs.append(f"{side} r2 error {pg.evaluate('__r2.error')}")
            # same as walk.py: 1 s pause, default ints. A rAF-polled wait_for_function after entering walk mode added ~1 ms to every
            # spawn bench (measured 2026-12-02: 8.3-8.8 vs 7.3-7.8 on the same file), so walk-mode entry is waited with a plain sleep
            pg.click("#walkBtn"); time.sleep(1); assert pg.evaluate("__r2.walkState().on")
            pg.evaluate("__r2.walkPose(null)")
            d = {}
            for m in ("grid", "blinds", "leaves"):
                pg.evaluate(f"__r2.set({{mode:'{m}',t:0,seed:0}})")
                d[m] = pg.evaluate("__r2.bench(120)")["median"]
            pg.evaluate(f"__r2.set({{cam:{json.dumps(WIN)},mode:'grid',t:0,seed:0}})"); pg.evaluate("__r2.bench(30)")
            d["window"] = pg.evaluate("__r2.bench(120)")["median"]
            res[side].append(d); log.append(f"round{r + 1} {side} spawn {d['grid']}/{d['blinds']}/{d['leaves']} window {d['window']}"); print(log[-1], flush=True)
            pg.close()
    b.close()
med = {s: {k: statistics.median(x[k] for x in res[s]) for k in ("grid", "blinds", "leaves", "window")} for s in res}
for s in ("A", "B"): log.append(f"{s} median spawn " + "/".join(f"{med[s][k]:.2f}" for k in ("grid", "blinds", "leaves")) + f" window {med[s]['window']:.2f}")
dl = {k: med["B"][k] - med["A"][k] for k in ("grid", "blinds", "leaves", "window")}
log.append("B-A spawn " + "/".join(f"{dl[k]:+.2f}" for k in ("grid", "blinds", "leaves")) + f" window {dl['window']:+.2f}")
mx = max(dl[k] for k in ("grid", "blinds", "leaves"))
log.append("verdict " + ("noise (<= 0.3 ms)" if mx <= .3 else f"B costs more (max +{mx:.2f} ms)"))
log.append("B spawn max median " + f"{max(med['B'][k] for k in ('grid', 'blinds', 'leaves')):.2f}" + (" <= 8" if max(med['B'][k] for k in ('grid', 'blinds', 'leaves')) <= 8 else " > 8"))
log.append("errors: " + (str(errs) if errs else "[]"))
open(out, "w", encoding="utf-8").write("\n".join(log) + "\n"); print("\n".join(log[-6:]))
