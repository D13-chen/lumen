"""Copy a bake output folder into a web root's assets/<scene> for the page.

usage: python -X utf8 sunset/tools/pack_web.py <bake dir> [scene (default bedroom)] [webroot (default sunset/web)]
- <scene>.gltf + .bin -> <webroot>/assets/<scene>/<scene>.json (buffer embedded, tools/gltf2json.py at the repo root);
  images, lm_moon.png, lm_lamp.png, lm.json -> the same folder.
Every scene gets its own folder (two exports can use generic image names such as diff.jpg).
Only the scene's own folder is cleared first.
Prints each file's size and the total; fails if a file is over 15 MB (artifact limit)."""
import sys, os, json, shutil, subprocess
src = sys.argv[1]; scene = sys.argv[2] if len(sys.argv) > 2 else "bedroom"
here = os.path.dirname(os.path.abspath(__file__)); sunset = os.path.dirname(here); root = os.path.dirname(sunset)
webroot = sys.argv[3] if len(sys.argv) > 3 else os.path.join(sunset, "web")
assets = os.path.join(webroot, "assets")
dst = os.path.join(assets, scene)
gltf = os.path.join(src, scene + ".gltf"); assert os.path.exists(gltf), gltf
if os.path.isdir(dst): shutil.rmtree(dst)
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
