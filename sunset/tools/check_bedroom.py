"""Verify sunset/src/bedroom.blend against scene build requirements.

usage:
  blender.exe -b src/bedroom.blend -P tools/check_bedroom.py

Checks (prints PASS/FAIL for each; exits 1 if any check fails):
1. Required mesh objects, lights (sun, sky_fill), and world (sunset_sky) exist.
2. Every non-glass, non-room_ MESH object's world bbox lies inside x -2.05..2.05, y -0.05..4.85, z -0.05..2.65.
3. Sun ray from window center (-0.2, 0.05, 1.5) along sun forward direction hits y = 4.78 with x in -1.0..0 and z in 0.3..1.4.
4. No material node tree contains Noise/Wave/Musgrave/Voronoi texture nodes.
5. Every non-glass MESH object has at least one material."""

import bpy, sys
from mathutils import Vector

bpy.context.view_layer.update()
SC = bpy.context.scene
failed = []

def report(idx, label, ok, detail=""):
    tag = "PASS" if ok else "FAIL"
    print(f"[{tag}] {idx}. {label}" + (f" :: {detail}" if detail else ""), flush=True)
    if not ok:
        failed.append(idx)

# 1. Required objects, lights, world
REQ_MESHES = [
    "drawer", "curtain_closed", "curtain_open", "tin_lid", "tin_box", "key_small",
    "bed_frame", "bed_mattress", "bed_duvet", "door_leaf", "glass_win",
]
REQ_LIGHTS = ["sun", "sky_fill"]
missing = []
for nm in REQ_MESHES:
    o = bpy.data.objects.get(nm)
    if o is None or o.type != "MESH":
        missing.append(f"MESH:{nm}")
for nm in REQ_LIGHTS:
    o = bpy.data.objects.get(nm)
    if o is None or o.type != "LIGHT":
        missing.append(f"LIGHT:{nm}")
wname = SC.world.name if SC.world else None
if wname != "sunset_sky":
    missing.append(f"WORLD:sunset_sky (got {wname})")
report(1, "required objects, lights, and world", len(missing) == 0,
       "all present" if not missing else "missing " + ", ".join(missing))

# 2. Interior MESH world-space bbox inside room bounds
BMIN = Vector((-2.05, -0.05, -0.05))
BMAX = Vector((2.05, 4.85, 2.65))
oob = []
checked_meshes = 0
for o in bpy.data.objects:
    if o.type != "MESH":
        continue
    if o.name.startswith("glass_") or o.name.startswith("room_"):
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
        oob.append(f"{o.name} mn=({mn.x:.3f},{mn.y:.3f},{mn.z:.3f}) mx=({mx.x:.3f},{mx.y:.3f},{mx.z:.3f})")
report(2, "interior mesh bboxes inside room", len(oob) == 0,
       f"checked {checked_meshes} meshes" if not oob else "; ".join(oob[:10]))

# 3. Sun direction ray from (-0.2, 0.05, 1.5) to front wall y = 4.78
sun = bpy.data.objects.get("sun")
sun_ok = False
sun_detail = "sun object missing"
if sun is not None and sun.type == "LIGHT":
    d = (sun.matrix_world.to_quaternion() @ Vector((0.0, 0.0, -1.0))).normalized()
    if d.y > 1e-6:
        p0 = Vector((-0.2, 0.05, 1.5))
        t = (4.78 - p0.y) / d.y
        hit = p0 + d * t
        sun_ok = (-1.0 <= hit.x <= 0.0) and (0.3 <= hit.z <= 1.4)
        sun_detail = f"dir=({d.x:.4f},{d.y:.4f},{d.z:.4f}) hit=({hit.x:.3f},{hit.y:.3f},{hit.z:.3f})"
    else:
        sun_detail = f"sun does not point toward +y: dir=({d.x:.4f},{d.y:.4f},{d.z:.4f})"
report(3, "sun ray hits front wall target zone", sun_ok, sun_detail)

# 4. No procedural Noise/Wave/Musgrave/Voronoi nodes in any material
BAD_TYPES = {"TEX_NOISE", "TEX_WAVE", "TEX_MUSGRAVE", "TEX_VORONOI"}
BAD_IDS = {"ShaderNodeTexNoise", "ShaderNodeTexWave", "ShaderNodeTexMusgrave", "ShaderNodeTexVoronoi"}
bad_nodes = []
for m in bpy.data.materials:
    if not m.use_nodes or not m.node_tree:
        continue
    for n in m.node_tree.nodes:
        if n.type in BAD_TYPES or n.bl_idname in BAD_IDS:
            bad_nodes.append(f"{m.name}:{n.name}({n.type})")
report(4, "no procedural Noise/Wave/Musgrave/Voronoi nodes", len(bad_nodes) == 0,
       f"checked {len(bpy.data.materials)} materials" if not bad_nodes else ", ".join(bad_nodes[:10]))

# 5. Every non-glass MESH object has at least one material
no_mat = []
mat_checked = 0
for o in bpy.data.objects:
    if o.type != "MESH":
        continue
    if o.name.startswith("glass_") or "glass" in o.name.lower():
        continue
    mat_checked += 1
    if not any(m is not None for m in o.data.materials):
        no_mat.append(o.name)
report(5, "every non-glass mesh has a material", len(no_mat) == 0,
       f"checked {mat_checked} meshes" if not no_mat else ", ".join(no_mat[:10]))

if failed:
    print(f"VERDICT: FAIL (checks {failed})", flush=True)
    sys.exit(1)
print("VERDICT: PASS (all 5 checks)", flush=True)
