"""Round 3 item 10 (2026-12-02): what the page loads and what a publish must carry. Reads the page for the textures (phTex names + kinds
actually used), Poly Haven models (phModel / phProp names) and Blender .glb files it loads, then lists per set: files and bytes at 1k (desktop)
and 512 (phones). Publish = page + every file of both tiers. Limits (Artifact tool): <= 15 MB per binary file, <= 255 files and <= 64 MB per
publish. usage: python -X utf8 budget.py [page.html]"""
import sys, os, re, json
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
page = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "calibration", "round2-threejs.html")
s = open(page, encoding="utf-8").read()
sz = lambda p: os.path.getsize(os.path.join(ROOT, p))
rows, pub = [], {}
def add(name, t1k, t512):
    for p in t1k + t512: pub[p] = sz(p)
    rows.append((name, len(t1k), sum(map(sz, t1k)), len(t512), sum(map(sz, t512))))
# textures: phTex('name', 'kind') calls plus the PBR.woods table's f/d entries
tex = set(re.findall(r"phTex\('([\w]+)',\s*'([\w]+)'\)", s))
w = re.search(r"PBR\.wood = PBR\.woods\[.*?\]\s*\|\|\s*PBR\.woods\.(\w+)", s).group(1)
wd = re.search(w + r": \{ f: '(\w+)', d: '(\w+)'", s); tex |= {(wd.group(1), wd.group(2)), (wd.group(1), "nor_gl"), (wd.group(1), "rough")}
for name in sorted({n for n, _ in tex}):
    ks = sorted(k for n, k in tex if n == name)
    add("tex " + name + " (" + ",".join(ks) + ")", [f"assets/polyhaven/textures/{name}/1k/{name}_{k}_1k.jpg" for k in ks],
        [f"assets/polyhaven/textures/{name}/512/{name}_{k}_512.jpg" for k in ks])
small = set(re.findall(r"phProp\('(\w+)'", s))  # PBR.small: small props load their 512 maps on every tier, so the 1k maps are not published
models = sorted(set(re.findall(r"phModel\('(\w+)'", s)) | small)
for m in models:
    d = f"assets/polyhaven/models/{m}/"; g = json.load(open(os.path.join(ROOT, d, f"{m}_1k.json"), encoding="utf-8"))
    base = [d + f"{m}_1k.json"]; im = [d + i["uri"] for i in g.get("images", [])]
    i5 = [p.replace("_1k.jpg", "_512.jpg") for p in im]
    add("model " + m + (" (small: 512 everywhere)" if m in small else ""), base + (i5 if m in small else im), i5)
for gl in sorted(set(re.findall(r"'(assets/blender/\w+\.json)'", s))): add("blender " + gl.split("/")[-1], [gl], [])
print(f"{'set':52} {'1k files':>8} {'1k bytes':>11} {'512 files':>9} {'512 bytes':>10}")
for r in rows: print(f"{r[0]:52} {r[1]:8} {r[2]:11,} {r[3]:9} {r[4]:10,}")
shared = lambda k: [r for r in rows if r[3] == 0]
d1 = sum(r[2] for r in rows); m5 = sum(r[4] if r[3] else r[2] for r in rows)  # a phone loads the 512 maps but the same gltf/bin/glb
print(f"desktop load: {sum(r[1] for r in rows)} files {d1:,} bytes | phone load (512 maps): {m5:,} bytes ({m5 / d1:.0%})")
pb = sum(pub.values()) + os.path.getsize(page); big = max(pub.items(), key=lambda kv: kv[1])
print(f"publish: {len(pub) + 1} files (limit 255) {pb:,} bytes = {pb / 2**20:.2f} MB (limit 64) | largest {big[0]} {big[1]:,} bytes (limit 15 MB)")
print("verdict", "PASS" if len(pub) + 1 <= 255 and pb <= 64 * 2**20 and big[1] <= 15 * 2**20 else "FAIL")
