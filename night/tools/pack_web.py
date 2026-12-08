"""Copy a bake output folder into night/web/assets for the page (issue #100; scenes issue #104).

usage: python -X utf8 night/tools/pack_web.py night/bake/<run> [scene (default attic)]
- attic:  attic.gltf + .bin -> assets/attic.json (buffer embedded, tools/gltf2json.py); images, lm_moon.png, lm_lamp.png, lm.json -> assets/
- cellar: the same from cellar.gltf -> assets/cellar/ (own folder: both exports use generic image names such as diff.jpg)
Only the scene's own files are cleared first: packing the attic removes the files directly in assets/ (not its sub-folders),
packing the cellar replaces assets/cellar/ only.
Prints each file's size and the total; fails if a file is over 15 MB (artifact limit)."""
import sys, os, json, shutil, subprocess
src = sys.argv[1]; scene = sys.argv[2] if len(sys.argv) > 2 else "attic"
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(os.path.dirname(here))
assets = os.path.join(root, "night", "web", "assets")
dst = assets if scene == "attic" else os.path.join(assets, scene)
gltf = os.path.join(src, scene + ".gltf"); assert os.path.exists(gltf), gltf
if scene == "attic":
    if os.path.isdir(dst):
        for f in os.listdir(dst):
            if os.path.isfile(os.path.join(dst, f)): os.remove(os.path.join(dst, f))
elif os.path.isdir(dst): shutil.rmtree(dst)
os.makedirs(dst, exist_ok=True)
g = json.load(open(gltf, encoding="utf-8"))
files = [im["uri"] for im in g.get("images", []) if "uri" in im] + ["lm_moon.png", "lm_lamp.png", "lm.json"]
for f in files: shutil.copy2(os.path.join(src, f), os.path.join(dst, f))
subprocess.run([sys.executable, "-X", "utf8", os.path.join(root, "tools", "gltf2json.py"), gltf, os.path.join(dst, scene + ".json")], check=True)
tot = 0; mine = [f for f in sorted(os.listdir(dst)) if os.path.isfile(os.path.join(dst, f))]
for f in mine:
    s = os.path.getsize(os.path.join(dst, f)); tot += s
    flag = "  <-- over 15 MB" if s > 15e6 else ""
    print(f"{s / 1e6:7.2f} MB  {f}{flag}")
    assert s <= 15e6, f
print(f"total {tot / 1e6:.1f} MB in {len(mine)} files ({scene})")
