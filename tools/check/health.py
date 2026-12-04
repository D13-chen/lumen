"""Item 2 (overnight 2026-12-05): realism health check. 12 eye-level views + clue-candidate close-ups at 30 cm, walk mode, olive, t=0.
    python -X utf8 tools/check/health.py [name filter]
Needs the local server on :8773. PNGs go to tools/check/out/health/ (gitignored), contact sheets to docs/過夜證據/health/.
Close-ups: the camera sits 30 cm from the target, on the line from the target toward a known-good earlier view (closeup.py), so it stays in the room.
"""
import sys, os, json, base64, math
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "tools", "check", "out", os.environ.get("HEALTH_OUT", "health")); os.makedirs(RAW, exist_ok=True)
EVID = os.path.join(ROOT, "docs", *os.environ.get("HEALTH_EVID", "過夜證據/health").split("/")); os.makedirs(EVID, exist_ok=True)
URL = "http://localhost:8773/" + os.environ.get("HEALTH_PAGE", "round2-threejs.html")
flt = sys.argv[1] if len(sys.argv) > 1 else None

WIDE = [  # (name, cam) eye height 1.45 unless sitting/lying
    ("W01-門口全景", {"p": [.15, 1.45, 5.2], "look": [.15, 1.31, 0]}),
    ("W02-看前牆", {"p": [.2, 1.45, 1.6], "look": [.2, 1.3, 5.6]}),
    ("W03-面向窗", {"p": [-.5, 1.45, 2.1], "look": [-2, 1.6, 2.1]}),
    ("W04-天花板", {"p": [-.6, 1.45, 3.0], "look": [-.9, 3.2, 2.2]}),
    ("W05-貼近後牆", {"p": [-.7, 1.45, .32], "look": [-.7, 1.3, 0]}),
    ("W06-邊櫃旁", {"p": [1.75, 1.45, .95], "look": [.85, .55, .2]}),
    ("W07-光束裡回看", {"p": [-1.5, 1.45, 1.2], "look": [1.5, 1.0, 3.5]}),
    ("W08-床尾看床頭", {"p": [-.85, 1.45, 3.4], "look": [2, .75, 3.4]}),
    ("W09-門口看床", {"p": [-.3, 1.45, 5.3], "look": [1.6, .65, 2.9]}),
    ("W10-坐床看窗", {"p": [1.1, 1.05, 3.6], "look": [-2, 1.45, 2.1]}),
    ("W11-閱讀角", {"p": [-.4, 1.45, 2.2], "look": [-1.7, .75, 4.6]}),
    ("W12-衣櫃前牆", {"p": [-.45, 1.45, 2.5], "look": [-1.35, 1.2, 5.6]}),
    ("W13-低頭看地板", {"p": [.3, 1.6, 4.6], "look": [-.2, 0, 2.4]}),
]
# close-ups: (name, target, a point the camera backs off toward, ints[, distance m, default .30])
CLOSE = [
    ("C01-鬧鐘", [1.66, .56, 4.62], [1.0, 1.0, 4.4], {}),
    ("C02-直立相框", [1.85, .62, 2.3], [1.0, 1.0, 2.5], {}),
    ("C03-書（闔）", [-1.546, .62, 3.551], [-1.1, 1.25, 3.2], {}),
    ("C04-書（翻開）", [-1.546, .62, 3.551], [-1.1, 1.25, 3.2], {"book": 1}),
    ("C05-床頭畫框", [2.0, 1.42, 3.3], [.55, 1.5, 3.3], {}),
    ("C06-開關", [.84, 1.2, 5.6], [.84, 1.45, 4.75], {}),  # with the door on, the switch is at x .84
    ("C07-邊櫃盆栽", [.42, .6, .24], [.9, 1.05, 1.0], {}),
    ("C08-邊櫃內部", [.8, .3, .45], [.8, 1.3, 1.35], {"sideboard": 1}),
    ("C09-床頭櫃抽屜", [1.8, .56, 2.3], [1.05, 1.0, 2.75], {"drawer": 1}),
    ("C10-衣櫃抽屜", [-1.05, .3, 5.3], [-.75, 1.2, 4.05], {"door": 1, "wdrawer": 1}),
    ("C11-椅上毯子", [-1.35, .5, 3.95], [-.6, 1.1, 3.7], {}, .45),  # whole chair + throw at 45 cm
    ("C12-床角毛衣", [.6, .42, 4.1], [.0, 1.15, 5.0], {}),
    ("C12b-床角毛衣-55cm", [.57, .5, 4.1], [.0, 1.15, 5.0], {}, .55),
    ("C13-窗台", [-1.95, .95, 2.1], [-1.0, 1.35, 2.1], {}),
    ("C14-床頭燈", [1.79, .85, 2.19], [1.25, .95, 2.75], {}),
    ("C15-衣櫃頂籃子", [-1.15, 2.1, 5.3], [-.3, 1.6, 3.9], {}),
    ("C16-洗衣籃", [-.45, .4, 5.3], [-.3, 1.3, 4.4], {}, .75),  # whole basket (issue #15; was 30 cm)
    ("C19-背包", [1.12, .25, 5.42], [.95, 1.1, 4.6], {}, .75),  # whole backpack (issue #15; was 30 cm)
    ("C20-衣帽架外套", [1.63, 1.15, 5.3], [.5, 1.4, 4.3], {}, .8),  # coat + tote whole (issue #15)
    ("C20b-衣帽架-從床邊", [1.6, 1.1, 5.25], [.9, 1.45, 3.6], {}, 1.3),  # how the player sees it from the bed
    ("C22-床上的書", [.56, .6, 3.8], [.1, 1.15, 4.5], {}, .45),  # the book left open face-down on the duvet
    ("C22b-床上的書-書脊", [.56, .6, 3.8], [.08, .68, 2.92], {}, .32),  # low, along the spine: tent profile and page edges
    ("C21-床尾毯子", [.05, .45, 3.4], [-.9, 1.2, 4.5], {}, 1.0),  # the throw over the foot, whole
    ("C21b-床尾毯子垂邊", [-.15, .35, 3.4], [-1.0, .8, 3.2], {}, .6),
    ("C17-枕頭", [1.7, .58, 3.3], [.75, 1.05, 3.3], {}),
    ("C18-窗簾綁帶", [-1.86, 1.0, .76], [-.9, 1.3, 1.3], {}),
]

def back_off(tgt, toward, d=.30):
    v = [b - a for a, b in zip(tgt, toward)]; n = math.sqrt(sum(x * x for x in v))
    return [round(a + x / n * d, 4) for a, x in zip(tgt, v)]

def sheet(files, dst, cols=3, cw=640):
    ims = [Image.open(f) for f in files]; ch = round(cw * ims[0].height / ims[0].width); lab = 26
    rows = math.ceil(len(ims) / cols); S = Image.new("RGB", (cols * cw, rows * (ch + lab)), (24, 22, 20)); d = ImageDraw.Draw(S)
    try: font = ImageFont.truetype("C:/Windows/Fonts/msjh.ttc", 18)
    except Exception: font = ImageFont.load_default()
    for i, (f, im) in enumerate(zip(files, ims)):
        x, y = (i % cols) * cw, (i // cols) * (ch + lab)
        S.paste(im.resize((cw, ch), Image.LANCZOS), (x, y + lab)); d.text((x + 8, y + 3), os.path.basename(f)[:-4], fill=(235, 228, 215), font=font)
    S.save(dst, quality=86); print("sheet", dst, S.size)

errs = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    pg = b.new_page(viewport={"width": 1280, "height": 720})
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.on("console", lambda m: m.type in ("error", "warning") and "GPU stall" not in m.text and errs.append(m.text[:300]))
    pg.goto(URL); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    pg.click("#walkBtn"); pg.wait_for_function("__r2.walkState().on")
    keys = pg.evaluate("Object.keys(__r2.intState())")
    jobs = [(n, c, {}) for n, c in WIDE] + [(n, {"p": back_off(t, tw, *r[4:]), "look": t}, r[3]) for r in CLOSE for n, t, tw in [r[:3]]]
    wide, close = [], []
    for name, cam, ints in jobs:
        if flt and flt not in name: continue
        allk = {k: ints.get(k, 0) for k in keys}
        pg.evaluate(f"__r2.set({{ints:{json.dumps(allk)}}})")
        o = json.dumps({"cam": cam, "mode": "grid", "tone": "olive", "t": 0, "seed": 0})
        pg.evaluate(f"__r2.set({o})"); pg.wait_for_timeout(500); pg.evaluate(f"__r2.set({o})")
        d = pg.evaluate("document.getElementById('c').toDataURL('image/png')")
        fn = os.path.join(RAW, name + ".png"); open(fn, "wb").write(base64.b64decode(d.split(",")[1]))
        (wide if name.startswith("W") else close).append(fn); print("saved", name, cam["p"])
    b.close()
if not flt:
    sheet(wide, os.path.join(EVID, "全景-13視角.jpg")); sheet(close, os.path.join(EVID, "近看-30cm.jpg"))
print("errors:", errs or "[]")
