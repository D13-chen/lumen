"""Diagnose lightmap ("lm") UV islands and texel density on bedroom cloth objects.

usage:
  blender.exe -b src/bedroom.blend -P tools/diag_uv.py -- [res=1024] [scene=bedroom]

Runs tools/bake.py's exact preprocessing, UV unwrap, and atlas packer with the `diag` flag
(no Cycles bake or glTF export) and reports face count, lm island count, per-island 3D/UV area,
total atlas islands, and texel density (texels/m) for bed_pillow1, bed_pillow2, bed_cushion, bed_duvet.
"""
import os, sys, runpy, tempfile

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
scene = "bedroom"
res = 1024
for a in argv:
    if a.startswith("scene="):
        scene = a.split("=", 1)[1]
    elif a.startswith("res="):
        res = int(a.split("=", 1)[1])
    elif a.isdigit():
        res = int(a)

here = os.path.dirname(os.path.abspath(__file__))
bake_py = os.path.join(here, "bake.py")
sys.argv = [bake_py, "--", tempfile.gettempdir(), str(res), "16", "diag", f"scene={scene}"]
try:
    runpy.run_path(bake_py, run_name="__main__")
except SystemExit as e:
    if e.code not in (0, None):
        raise
