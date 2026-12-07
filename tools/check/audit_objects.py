import base64, json, os, io
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
V = [
 ("01 床整體", [-.4,1.3,5.2], [.8,.45,3.3]), ("02 枕頭", [.2,1.1,3.3], [1.6,.55,3.3]), ("03 床上的書", [.75,1.0,3.45], [.56,.55,3.8]),
 ("04 毯子毛衣", [.3,1.0,4.9], [.6,.45,4.1]), ("05 床下地毯", [-.5,1.2,2.4], [.6,0,3.4]), ("06 床頭櫃A", [.6,1.2,2.0], [1.75,.45,2.3]),
 ("07 檯燈手機馬克杯", [1.1,1.0,2.15], [1.8,.65,2.3]), ("08 小碟相框", [1.3,.95,2.6], [1.85,.55,2.25]), ("09 床頭櫃B鬧鐘", [.9,1.0,4.3], [1.7,.55,4.6]),
 ("10 床頭板與兩幅畫", [.3,1.5,3.3], [2,1.5,3.3]), ("11 矮櫃", [.3,1.2,1.5], [.3,.45,.2]), ("12 矮櫃上的東西", [.3,1.25,1.0], [.3,.8,.1]),
 ("13 窗", [-.6,1.4,2.2], [-2,1.4,2.0]), ("14 窗台小物", [-1.3,1.15,2.3], [-1.95,.95,2.0]), ("15 窗簾與綁帶", [-.9,1.4,1.4], [-1.9,1.2,.6]),
 ("16 扶手椅", [-.6,1.45,3.9], [-1.6,.7,4.6]), ("17 椅上毯子與書", [-.75,1.15,3.55], [-1.45,.62,3.95]), ("18 小桌茶杯", [-1.0,1.0,2.7], [-1.58,.5,3.15]),
 ("19 立燈", [-.8,1.4,3.9], [-1.8,1.0,4.5]), ("20 虎尾蘭", [-.6,1.2,4.2], [-1.42,.5,4.74]), ("21 衣櫃", [-.5,1.4,3.4], [-1.35,1.1,5.3]),
 ("22 衣櫃上籃子花瓶", [-.7,1.9,4.1], [-1.1,2.1,5.3]), ("23 洗衣籃", [-.3,1.0,4.6], [-.45,.3,5.3]), ("24 門", [.25,1.3,4.3], [.2,1.0,5.6]),
 ("25 大衣衣帽架", [1.2,1.5,4.3], [1.74,1.2,5.45]), ("26 托特包", [1.0,1.4,4.7], [1.32,1.3,5.55]), ("27 背包", [.95,.95,4.75], [1.12,.22,5.45]),
 ("28 開關插座電線", [.8,1.1,4.9], [.9,.7,5.6]), ("29 月曆", [-.4,1.5,4.9], [-.45,1.6,5.6]), ("30 拖鞋", [.2,1.0,3.9], [.55,0,4.5]),
 ("31 軟木板", [-.5,1.7,3.6], [-2,1.8,4.2]), ("32 吊燈", [.2,1.5,2.4], [0,2.9,3.0]), ("33 天花板線板", [0,2.2,3.0], [1.9,3.1,.3]),
 ("34 地板踢腳板", [0,1.3,3.2], [1.2,0,1.2]), ("35 牆面右牆", [-.5,1.5,2.5], [2,1.3,2.5]), ("36 整體-站起來", [.95,1.45,4.62], [0,1.1,0]),
]
out = "audit"; os.makedirs(out, exist_ok=True); errs = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge"); pg = b.new_page(viewport={"width": 1280, "height": 800})
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.goto("http://localhost:8773/round2-threejs.html"); pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=90000)
    pg.click("#walkBtn"); pg.wait_for_function("__r2.walkState().on"); pg.wait_for_timeout(6000)
    for n, P, L in V:
        cam = {"p": P, "look": L}
        for _ in range(2): pg.evaluate(f"__r2.set({{cam:{json.dumps(cam)},mode:'grid',tone:'olive',t:0,seed:0}})"); pg.wait_for_timeout(450)
        d = pg.evaluate("document.getElementById('c').toDataURL('image/jpeg', .9)")
        open(f"{out}/{n}.jpg", "wb").write(base64.b64decode(d.split(",")[1]))
    b.close()
try: F = ImageFont.truetype("C:/Windows/Fonts/msjh.ttc", 22)
except Exception: F = None
for k in range(0, len(V), 6):
    S = Image.new("RGB", (3 * 453, 2 * 283))
    for j, (n, _, _) in enumerate(V[k:k + 6]):
        im = Image.open(f"{out}/{n}.jpg").resize((453, 283)); dr = ImageDraw.Draw(im); dr.rectangle((0, 0, 230, 28), fill=(0, 0, 0)); dr.text((4, 2), n, fill=(255, 255, 0), font=F)
        S.paste(im, ((j % 3) * 453, (j // 3) * 283))
    S.save(f"{out}/sheet{k // 6 + 1}.jpg", quality=85)
print("errors", errs or "[]")
