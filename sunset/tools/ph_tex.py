"""Fetch Poly Haven textures (CC0) as 2k jpg (diffuse, normal GL, roughness) into sunset/src/tex/<id>/. Only api.polyhaven.com / dl.polyhaven.org.
usage: python -X utf8 sunset/tools/ph_tex.py id [id ...]"""
import sys, os, json, urllib.request
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "tex")
UA = {"User-Agent": "aesthetic-research-fetch"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90).read()
RES = os.environ.get("RES", "2k")
for tid in sys.argv[1:]:
    f = json.loads(get(f"https://api.polyhaven.com/files/{tid}")); d = os.path.join(ROOT, tid); os.makedirs(d, exist_ok=True); n = 0
    for key, name in (("Diffuse", "diff"), ("nor_gl", "nor"), ("Rough", "rough"), ("AO", "ao")):
        if key not in f or RES not in f[key]: continue
        u = f[key][RES]["jpg"]["url"]; assert u.startswith("https://dl.polyhaven.org/"), u
        out = os.path.join(d, f"{name}.jpg")
        if not os.path.exists(out): open(out, "wb").write(get(u)); n += 1
    print(tid, "new", n, "bytes", sum(os.path.getsize(os.path.join(d, x)) for x in os.listdir(d)))
