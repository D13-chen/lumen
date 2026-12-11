"""Verify sunset/src/living.blend against the living-room build requirements.

usage:
  blender.exe -b src/living.blend --python-exit-code 1 -P tools/check_living.py

Checks (prints PASS/FAIL for each; exits 1 if any check fails):
1. Exactly three objects named plant_* (plant_1..plant_3).
2. Exactly five objects named frame_* (frame_1..frame_5).
3. Exactly four parentless dining_chair_* prop roots (dining_chair_1..dining_chair_4).
   The imported GLB child meshes also carry the model name "dining_chair_02",
   so only the parentless prop roots count as chairs.
4. No object other than those four chairs and their descendants has "chair" or
   "stool" in its name.
5. Required clue/interaction objects exist: postcard, tv_door, roof_key,
   roof_door, entry_door, living_lamp, player_start.
6. Every interior MESH object's world bbox lies inside the room box
   x -2.5..2.5, y 0..6.0, z 0..2.6, with 5 cm tolerance. The room_* shell and
   glass_* are excluded (they sit inside the wall thickness, as check_bedroom.py).
"""

import bpy, sys
from mathutils import Vector

bpy.context.view_layer.update()

failed = []

def report(idx, label, ok, detail=""):
    tag = "PASS" if ok else "FAIL"
    print(f"[{tag}] {idx}. {label}" + (f" :: {detail}" if detail else ""), flush=True)
    if not ok:
        failed.append(idx)

def prefixed(prefix):
    return sorted((o for o in bpy.data.objects if o.name.startswith(prefix)), key=lambda o: o.name)

# 1. Exactly three plants
plants = prefixed("plant_")
report(1, "exactly 3 plant_* objects", len(plants) == 3,
       f"found {len(plants)}: {[o.name for o in plants]}")

# 2. Exactly five framed pictures
frames = prefixed("frame_")
report(2, "exactly 5 frame_* objects", len(frames) == 5,
       f"found {len(frames)}: {[o.name for o in frames]}")

# 3. Exactly four dining chairs (prop roots only; GLB child meshes share the model name)
chair_roots = [o for o in bpy.data.objects
               if o.name.startswith("dining_chair_") and o.parent is None]
chair_roots.sort(key=lambda o: o.name)
chair_names = [o.name for o in chair_roots]
want_chairs = ["dining_chair_1", "dining_chair_2", "dining_chair_3", "dining_chair_4"]
report(3, "exactly 4 dining_chair_* prop roots",
       len(chair_roots) == 4 and chair_names == want_chairs,
       f"found {len(chair_roots)}: {chair_names}")

# 4. No other chair/stool objects
allowed = set()
for r in chair_roots:
    allowed.add(r.name)
    allowed.update(c.name for c in r.children_recursive)
extras = []
for o in bpy.data.objects:
    low = o.name.lower()
    if ("chair" in low or "stool" in low) and o.name not in allowed:
        extras.append(o.name)
report(4, "no other chair/stool objects", len(extras) == 0,
       "only the 4 dining chairs" if not extras else "unexpected " + ", ".join(extras[:10]))

# 5. Required clue / interaction objects
REQ = ["postcard", "tv_door", "roof_key", "roof_door", "entry_door",
       "living_lamp", "player_start"]
missing = [n for n in REQ if bpy.data.objects.get(n) is None]
report(5, "required clue/interaction objects present", len(missing) == 0,
       "all present" if not missing else "missing " + ", ".join(missing))

# 6. Interior MESH world-space bbox inside room bounds with 5 cm tolerance
MARGIN = 0.05
BMIN = Vector((-2.5 - MARGIN, 0.0 - MARGIN, 0.0 - MARGIN))
BMAX = Vector((2.5 + MARGIN, 6.0 + MARGIN, 2.6 + MARGIN))
oob = []
checked_meshes = 0
for o in bpy.data.objects:
    if o.type != "MESH":
        continue
    if o.name.startswith("room_") or o.name.startswith("glass_"):
        continue
    checked_meshes += 1
    mw = o.matrix_world
    if len(o.data.vertices):
        pts = [mw @ v.co for v in o.data.vertices]
    else:
        pts = [mw @ Vector(c) for c in o.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    if (mn.x < BMIN.x or mx.x > BMAX.x or
        mn.y < BMIN.y or mx.y > BMAX.y or
        mn.z < BMIN.z or mx.z > BMAX.z):
        oob.append(f"{o.name} mn=({mn.x:.3f},{mn.y:.3f},{mn.z:.3f}) "
                   f"mx=({mx.x:.3f},{mx.y:.3f},{mx.z:.3f})")
report(6, "interior mesh bboxes inside room (+/-5 cm)", len(oob) == 0,
       f"checked {checked_meshes} meshes" if not oob else "; ".join(oob[:10]))

if failed:
    print(f"VERDICT: FAIL (checks {failed})", flush=True)
    sys.exit(1)
print("VERDICT: PASS (all 6 checks)", flush=True)
