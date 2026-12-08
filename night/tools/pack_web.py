"""Copy a bake output folder into night/web/assets for the page (issue #100).

usage: python -X utf8 night/tools/pack_web.py night/bake/<run>
- attic.gltf + attic.bin -> assets/attic.json (buffer embedded, tools/gltf2json.py)
- every image the glTF uses, lm_moon.png, lm_lamp.png, lm.json -> assets/
Prints each file's size and the total; fails if a file is over 15 MB (artifact limit)."""
import sys, os, json, shutil, subprocess
src = sys.argv[1]; here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(os.path.dirname(here))
dst = os.path.join(root, "night", "web", "assets")
if os.path.isdir(dst): shutil.rmtree(dst)
os.makedirs(dst)
g = json.load(open(os.path.join(src, "attic.gltf"), encoding="utf-8"))
files = [im["uri"] for im in g.get("images", []) if "uri" in im] + ["lm_moon.png", "lm_lamp.png", "lm.json"]
for f in files: shutil.copy2(os.path.join(src, f), os.path.join(dst, f))
subprocess.run([sys.executable, "-X", "utf8", os.path.join(root, "tools", "gltf2json.py"), os.path.join(src, "attic.gltf"), os.path.join(dst, "attic.json")], check=True)
tot = 0
for f in sorted(os.listdir(dst)):
    s = os.path.getsize(os.path.join(dst, f)); tot += s
    flag = "  <-- over 15 MB" if s > 15e6 else ""
    print(f"{s / 1e6:7.2f} MB  {f}{flag}")
    assert s <= 15e6, f
print(f"total {tot / 1e6:.1f} MB in {len(os.listdir(dst))} files")
