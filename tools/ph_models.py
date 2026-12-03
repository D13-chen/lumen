"""Round 3 item 8 (props), 2026-12-02: fetch Poly Haven models (CC0) as 1k glTF into assets/polyhaven/models/<id>/ and make the
512 copies of their maps next to them (PIL, quality 88) for the phone tier (the page swaps _1k.jpg -> _512.jpg). Only api.polyhaven.com /
dl.polyhaven.org. Re-runnable: files already on disk are kept. usage: python -X utf8 tools/ph_models.py id [id ...]"""
import sys, os, json, urllib.request
from PIL import Image
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "polyhaven", "models")
UA = {"User-Agent": "aesthetic-research-fetch"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()
for mid in sys.argv[1:]:
    g = json.loads(get(f"https://api.polyhaven.com/files/{mid}"))["gltf"]["1k"]["gltf"]; d = os.path.join(ROOT, mid); n = 0
    files = {os.path.basename(g["url"]): g["url"], **{p: v["url"] for p, v in g.get("include", {}).items()}}
    for rel, url in files.items():
        assert url.startswith("https://dl.polyhaven.org/"), url
        out = os.path.join(d, rel); os.makedirs(os.path.dirname(out), exist_ok=True)
        if not os.path.exists(out): open(out, "wb").write(get(url)); n += 1
        if out.endswith("_1k.jpg"):
            s = out[:-7] + "_512.jpg"
            if not os.path.exists(s): im = Image.open(out); im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(s, quality=88)
    tot = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(d) for f in fs)
    print(mid, "files", len(files), "new", n, "dir bytes", tot)
