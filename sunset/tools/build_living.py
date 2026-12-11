"""The living room ("Before Sunset", scene 2): build the room in Blender 5.3 headless
(architecture by script, props from Poly Haven CC0, door/floor lamp GLB generators),
light it with a low orange sunset, save sunset/src/living.blend, and optionally render
3 preview stills.

usage:
  blender.exe -b --factory-startup -P tools/build_living.py -- [preview_dir] [samples]

Frame: Blender Z-up, metres, floor z = 0.
Room interior: x -2.5..2.5 (5.0 m), y 0.0..6.0 (6.0 m), z 0.0..2.6 (2.6 m).
- Back wall (y = 0): full-height window x -2.0..2.0, z 0.05..2.4 with slim frames.
- Front wall (y = 6): roof door x -2.3..-1.4 (closed) + kitchen bar x 0.55..2.38.
- Right wall (x = 2.5): entry door y 4.8..5.6 (closed) + TV cabinet y 2.4..3.6.
- Left wall (x = -2.5): five framed pictures, frame_1..frame_5.
- Dynamic/clue objects: tv_door (open ~100 deg), roof_key, roof_door, entry_door,
  player_start, dining_chair_1..4, plant_1..3, glass_win.
- Lights: sun (8 deg, orange), sky_fill; World: living_sky. living_lamp is the
  switchable floor-lamp light (the later bake step puts it on the lamp layer).
- Architectural shell objects start with 'room_' (excluded from interior bbox checks)."""

import bpy, bmesh, sys, os, math, glob, json, subprocess, urllib.request
import numpy as np
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__))
SUNSET = os.path.dirname(HERE)
REPO = os.path.dirname(SUNSET)
sys.path.insert(0, HERE)
import light_recipe as LR
PREV = (argv[0] if os.path.isabs(argv[0]) else os.path.join(SUNSET, argv[0])) if argv else None
SAMPLES = int(argv[1]) if len(argv) > 1 else 64
PH = os.path.join(REPO, "assets", "polyhaven", "models")
TEX = os.path.join(SUNSET, "src", "tex")
GLB = os.path.join(SUNSET, "src", "glb")
BLENDER_TOOLS = os.path.join(HERE, "blender")
BLENDER = bpy.app.binary_path

X0, X1 = -2.5, 2.5
Y0, Y1 = 0.0, 6.0
H, WALL = 2.6, 0.2
WIN = (-2.0, 0.05, 2.0, 2.4)             # back wall (y=0) window x0, z0, x1, z1
ROOF_HOLE = (-2.3, -0.08, -1.4, 2.04)    # front wall (y=6) roof door opening
ENTRY_HOLE = (4.8, -0.08, 5.6, 2.04)     # right wall (x=2.5) entry door opening (y0, z0, y1, z1)

# Living-room light: read the shared recipe, then lower the sun and make it more orange.
SUN_ELEVATION_DEG = 8.0
SUN_COLOR = (1.0, 0.47, 0.18)
SKY_FILL_ENERGY = LR.SKY_FILL_ENERGY * 2.0
SKY_FILL_COLOR = (1.0, 0.66, 0.50)

bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene
COL = SC.collection

# ---------------------------------------------------------------- texture fetching (Poly Haven only, fallback to existing)
def ensure_tex(tid, fallback):
    """Ensure sunset/src/tex/<tid>/diff.jpg exists; try downloading from Poly Haven, else fall back."""
    d = os.path.join(TEX, tid)
    if os.path.exists(os.path.join(d, "diff.jpg")):
        return tid
    try:
        ua = {"User-Agent": "aesthetic-research-fetch"}
        def _get(u):
            return urllib.request.urlopen(urllib.request.Request(u, headers=ua), timeout=30).read()
        info = json.loads(_get(f"https://api.polyhaven.com/files/{tid}"))
        os.makedirs(d, exist_ok=True)
        for key, name in (("Diffuse", "diff"), ("nor_gl", "nor"), ("Rough", "rough"), ("AO", "ao")):
            if key not in info:
                continue
            res = "2k" if "2k" in info[key] else ("1k" if "1k" in info[key] else None)
            if not res or "jpg" not in info[key][res]:
                continue
            u = info[key][res]["jpg"]["url"]
            if not u.startswith("https://dl.polyhaven.org/"):
                continue
            out = os.path.join(d, f"{name}.jpg")
            if not os.path.exists(out):
                with open(out, "wb") as fh:
                    fh.write(_get(u))
        if os.path.exists(os.path.join(d, "diff.jpg")):
            print(f"[tex] downloaded {tid}", flush=True)
            return tid
    except Exception as e:
        print(f"[tex] fetch {tid} failed ({e}); fallback -> {fallback}", flush=True)
    return fallback

TEX_LINEN = ensure_tex("rough_linen", "knitted_fleece")
TEX_WOOD = ensure_tex("old_planks_02", "plywood")
TEX_PLY = ensure_tex("plywood", "plank_flooring_04")
TEX_RUG = ensure_tex("quatrefoil_jacquard_fabric", "dirty_carpet")
TEX_CAB = ensure_tex("wood_cabinet_worn_long", "old_planks_02")

# ---------------------------------------------------------------- materials (photo textures only, zero procedural noise/wave)
def img(path, non_color=False):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    return im

_MEAN_LIN_CACHE = {}
def mean_linear_rgb(tex_name, sat=1.0):
    key = (tex_name, round(float(sat), 4))
    if key in _MEAN_LIN_CACHE:
        return _MEAN_LIN_CACHE[key]
    p = os.path.join(TEX, tex_name, "diff.jpg")
    if not os.path.exists(p):
        return (0.5, 0.5, 0.5)
    try:
        im = img(p, False)
        w, h = im.size
        if w == 0 or h == 0:
            return (0.5, 0.5, 0.5)
        px = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(px)
        rgb = px.reshape(-1, 4)[::19, :3]
        lin = np.where(rgb <= 0.04045, rgb / 12.92, np.power(np.clip((rgb + 0.055) / 1.055, 0.0, 2.0), 2.4))
        if sat != 1.0:
            v = lin.max(axis=1, keepdims=True)
            lin = v * (1.0 - sat) + lin * sat
        m = lin.mean(axis=0)
        res = (float(m[0]), float(m[1]), float(m[2]))
    except Exception as e:
        print(f"[tex] mean_linear_rgb({tex_name}) failed: {e}", flush=True)
        res = (0.5, 0.5, 0.5)
    _MEAN_LIN_CACHE[key] = res
    print(f"[tex] {tex_name} (sat={sat}) mean linear RGB = ({res[0]:.3f}, {res[1]:.3f}, {res[2]:.3f})", flush=True)
    return res

def tint_for(tex_name, target_lin, max_gain=2.0, sat=1.0):
    m = mean_linear_rgb(tex_name, sat=sat)
    return tuple(min(max_gain, max(0.05, target_lin[i] / max(m[i], 0.05))) for i in range(3))

def pbr(name, tex, scale=1.0, tint=None, rough_mul=1.0, bump=1.0, use_uv=False, sat=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, Lk = nt.nodes, nt.links
    bs = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    Lk.new(tc.outputs["UV" if use_uv else "Object"], mp.inputs["Vector"])

    def tx(kind, nc):
        p = os.path.join(TEX, tex, kind + ".jpg")
        if not os.path.exists(p):
            return None
        t = N.new("ShaderNodeTexImage")
        t.image = img(p, nc)
        if use_uv:
            t.projection = "FLAT"
        else:
            t.projection = "BOX"
            t.projection_blend = 0.25
        Lk.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t

    d = tx("diff", False)
    if d:
        col_out = d.outputs["Color"]
        if sat != 1.0:
            hsv = N.new("ShaderNodeHueSaturation")
            hsv.inputs["Saturation"].default_value = sat
            Lk.new(col_out, hsv.inputs["Color"])
            col_out = hsv.outputs["Color"]
        if tint:
            mx = N.new("ShaderNodeMix")
            mx.data_type = "RGBA"
            mx.blend_type = "MULTIPLY"
            mx.clamp_result = False
            mx.inputs["Factor"].default_value = 1.0
            Lk.new(col_out, mx.inputs[6])
            mx.inputs[7].default_value = (*tint, 1.0)
            Lk.new(mx.outputs[2], bs.inputs["Base Color"])
        else:
            Lk.new(col_out, bs.inputs["Base Color"])
    elif tint:
        bs.inputs["Base Color"].default_value = (*tint, 1.0)

    r = tx("rough", True)
    if r:
        mt = N.new("ShaderNodeMath")
        mt.operation = "MULTIPLY"
        mt.inputs[1].default_value = rough_mul
        Lk.new(r.outputs["Color"], mt.inputs[0])
        Lk.new(mt.outputs[0], bs.inputs["Roughness"])
    else:
        bs.inputs["Roughness"].default_value = 0.75 * rough_mul

    n = tx("nor", True)
    if n:
        nm = N.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = bump
        Lk.new(n.outputs["Color"], nm.inputs["Color"])
        Lk.new(nm.outputs["Normal"], bs.inputs["Normal"])
    return m

def flat(name, c, rough=0.6, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*c, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m

# Walls ~ sRGB 203,196,182 (linear 0.600/0.556/0.468), warm beige, no grey-green cast.
M_WALL = pbr("wall_plaster", "plastered_wall_04", 0.55, tint_for("plastered_wall_04", (0.600, 0.556, 0.468)), rough_mul=1.05, bump=0.55)
M_CEIL = pbr("ceil_plaster", "plastered_wall_04", 0.55, tint_for("plastered_wall_04", (0.70, 0.67, 0.62)), rough_mul=1.1, bump=0.4)
M_FLOOR = pbr("floor_wood", "old_wooden_floor_02", 0.55, tint_for("old_wooden_floor_02", (0.22, 0.18, 0.15), max_gain=3.5, sat=0.35), bump=0.8, sat=0.35)
M_TRIM = pbr("wood_trim", TEX_WOOD, 1.1, (0.58, 0.56, 0.55), bump=0.75, sat=0.55)
M_DOOR = pbr("wood_door", TEX_WOOD, 0.9, (0.60, 0.58, 0.56), bump=0.7, use_uv=True, sat=0.55)
M_DOOR_CASING = pbr("wood_door_casing", TEX_WOOD, 0.9, (0.55, 0.54, 0.53), bump=0.75, use_uv=True, sat=0.55)
M_BAR = pbr("bar_wood", TEX_CAB, 0.9, tint_for(TEX_CAB, (0.42, 0.35, 0.28)), bump=0.7, sat=0.6)
M_COUNTER = pbr("bar_counter", TEX_CAB, 1.5, tint_for(TEX_CAB, (0.50, 0.43, 0.35)), bump=0.55, sat=0.5)
M_SHELF = pbr("wood_shelf", TEX_WOOD, 1.1, (0.58, 0.57, 0.56), bump=0.7, sat=0.55)

# Fabrics: mean linear brightness >= 0.13, distinct from the wall.
M_RUG = pbr("rug_fabric", TEX_RUG, 0.9, tint_for(TEX_RUG, (0.30, 0.20, 0.14)), rough_mul=1.1, bump=0.75, sat=0.55)
M_SHADE = pbr("lamp_shade", TEX_LINEN, 3.2, tint_for(TEX_LINEN, (0.74, 0.68, 0.56)), rough_mul=1.1, bump=0.3, use_uv=True)
M_BOX_CLOTH = pbr("box_cloth", "knitted_fleece", 3.0, tint_for("knitted_fleece", (0.46, 0.30, 0.20)), rough_mul=1.1, bump=0.6)

# Metals / enamel / glass / paper
M_BRASS = flat("brass", (0.68, 0.50, 0.22), rough=0.30, metal=0.85)
M_BRONZE = flat("bronze_dark", (0.15, 0.13, 0.11), rough=0.42, metal=0.70)
M_GLASS = flat("glass", (0.80, 0.85, 0.90), rough=0.05, metal=0.0)
M_HALL_BACK = flat("hall_back", (0.045, 0.035, 0.028), rough=0.95, metal=0.0)
M_PAPER = flat("postcard_paper", (0.82, 0.80, 0.74), rough=0.90, metal=0.0)

# ---------------------------------------------------------------- geometry & transform helpers
def link(o):
    COL.objects.link(o)
    return o

def recalc_normals(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()

def mesh_obj(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = link(bpy.data.objects.new(name, me))
    recalc_normals(o)
    if mat:
        o.data.materials.append(mat)
    return o

def box(name, mn, mx, mat, bev=0.005):
    (x0, y0, z0), (x1, y1, z1) = mn, mx
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = mesh_obj(name, v, f, mat)
    if bev > 0:
        b = o.modifiers.new("bev", "BEVEL")
        b.width = bev
        b.segments = 2
        b.limit_method = "ANGLE"
    return o

def prism(name, pts2d, y0, y1, mat):
    n = len(pts2d)
    v = [(x, y0, z) for x, z in pts2d] + [(x, y1, z) for x, z in pts2d]
    f = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [
        (i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)
    ]
    return mesh_obj(name, v, f, mat)

def wallxz(name, poly, y0, y1, holes, mat):
    o = prism(name, poly, y0, y1, mat)
    for i, (hx0, hz0, hx1, hz1) in enumerate(holes):
        c = box(f"{name}_cut{i}", (hx0, y0 - 0.1, hz0), (hx1, y1 + 0.1, hz1), None, 0)
        b = o.modifiers.new(f"hole{i}", "BOOLEAN")
        b.object = c
        b.operation = "DIFFERENCE"
        b.solver = "EXACT"
        c.hide_render = True
        c.hide_viewport = True
    return o

def apply_all():
    bpy.context.view_layer.update()
    for o in list(COL.objects):
        if o.type != "MESH" or not o.modifiers:
            continue
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        for m in list(o.modifiers):
            try:
                bpy.ops.object.modifier_apply(modifier=m.name)
            except Exception as e:
                print("apply fail", o.name, m.name, e, flush=True)
    for o in list(COL.objects):
        if "_cut" in o.name:
            bpy.data.objects.remove(o)

def join(name, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    res = bpy.context.view_layer.objects.active
    res.name = name
    return res

def set_mat(o, mat):
    o.data.materials.clear()
    o.data.materials.append(mat)

def world_bbox(objs):
    bpy.context.view_layer.update()
    pts = []
    for o in objs:
        if o.type != "MESH":
            continue
        mw = o.matrix_world
        if len(o.data.vertices):
            pts.extend(mw @ v.co for v in o.data.vertices)
        else:
            pts.extend(mw @ Vector(c) for c in o.bound_box)
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx

def descendant_meshes(root):
    ms = [o for o in root.children_recursive if o.type == "MESH"]
    if root.type == "MESH":
        ms.insert(0, root)
    return ms

def unparent_keep_all(objs):
    bpy.context.view_layer.update()
    mws = [(o, o.matrix_world.copy()) for o in objs]
    for o, mw in mws:
        o.parent = None
        o.matrix_world = mw

def bake_xform(o):
    """Apply object world matrix directly into mesh vertices and reset transform to identity."""
    bpy.context.view_layer.update()
    mw = o.matrix_world.copy()
    o.parent = None
    o.data.transform(mw)
    o.matrix_world = Matrix.Identity(4)
    o.rotation_mode = "XYZ"

def clamp_root_to_room(root, margin=0.015, z_floor=True):
    ms = descendant_meshes(root)
    if not ms:
        return
    mn, mx = world_bbox(ms)
    dx = dy = dz = 0.0
    if mn.x < X0 + margin:
        dx = (X0 + margin) - mn.x
    elif mx.x > X1 - margin:
        dx = (X1 - margin) - mx.x
    if mn.y < Y0 + margin:
        dy = (Y0 + margin) - mn.y
    elif mx.y > Y1 - margin:
        dy = (Y1 - margin) - mx.y
    if z_floor and mn.z < 0.0:
        dz = -mn.z
    elif mx.z > H - margin:
        dz = (H - margin) - mx.z
    if dx or dy or dz:
        root.location += Vector((dx, dy, dz))
        bpy.context.view_layer.update()

def top_at(x, y, z_from=1.6):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    hit, p, n, i, o, m = SC.ray_cast(dg, Vector((x, y, z_from)), Vector((0, 0, -1)))
    return p.z if hit else 0.0

def cylinder_obj(name, r, depth, loc, rot=(0, 0, 0), seg=20, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=depth)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = link(bpy.data.objects.new(name, me))
    o.location = loc
    o.rotation_euler = rot
    if mat:
        o.data.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    return o

def slab(name, center, w, d, t, rotz_deg, mat, bev=0.001):
    """Thin card/board lying in the XY plane, origin at its centre."""
    cx, cy, cz = center
    hw, hd, ht = w / 2.0, d / 2.0, t / 2.0
    v = [(-hw, -hd, -ht), (hw, -hd, -ht), (hw, hd, -ht), (-hw, hd, -ht),
         (-hw, -hd, ht), (hw, -hd, ht), (hw, hd, ht), (-hw, hd, ht)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = mesh_obj(name, v, f, mat)
    o.location = Vector(center)
    o.rotation_euler.z = math.radians(rotz_deg)
    if bev > 0:
        b = o.modifiers.new("bev", "BEVEL")
        b.width = bev
        b.segments = 2
        b.limit_method = "ANGLE"
    return o

# ---------------------------------------------------------------- GLB generator helper (cached in src/glb/)
def ensure_glb(name):
    os.makedirs(GLB, exist_ok=True)
    out = os.path.join(GLB, f"{name}.glb")
    if not os.path.exists(out):
        script = os.path.join(BLENDER_TOOLS, f"{name}.py")
        print(f"[glb] generating {name}.glb via {script} ...", flush=True)
        subprocess.run([BLENDER, "-b", "--factory-startup", "-P", script, "--", out], check=True)
    else:
        print(f"[glb] cached {out}", flush=True)
    return out

def import_glb(name):
    path = ensure_glb(name)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    return new

# ---------------------------------------------------------------- 1. Architecture (shell named room_*)
box("room_floor", (X0 - WALL, Y0 - WALL, -0.06), (X1 + WALL, Y1 + WALL, 0.0), M_FLOOR, 0)
box("room_ceil", (X0 - WALL, Y0 - WALL, H), (X1 + WALL, Y1 + WALL, H + 0.12), M_CEIL, 0)
box("room_wall_l", (X0 - WALL, Y0 - WALL, -0.06), (X0, Y1 + WALL, H + 0.02), M_WALL, 0)

wal_r = box("room_wall_r", (X1, Y0 - WALL, -0.06), (X1 + WALL, Y1 + WALL, H + 0.02), M_WALL, 0)
ey0, ez0, ey1, ez1 = ENTRY_HOLE
rcut = box("room_wall_r_cut", (X1 - 0.1, ey0, ez0), (X1 + WALL + 0.1, ey1, ez1), None, 0)
b = wal_r.modifiers.new("entry_hole", "BOOLEAN")
b.object = rcut
b.operation = "DIFFERENCE"
b.solver = "EXACT"
rcut.hide_render = True
rcut.hide_viewport = True

endwall = [(X0, -0.06), (X1, -0.06), (X1, H + 0.02), (X0, H + 0.02)]
wallxz("room_wall_back", endwall, Y0 - WALL, Y0, [WIN], M_WALL)
wallxz("room_wall_front", endwall, Y1, Y1 + WALL, [ROOF_HOLE], M_WALL)

# Skirting boards (front wall split round the roof door, right wall round the entry door)
box("room_skirt_l", (X0, Y0, 0.0), (X0 + 0.018, Y1, 0.095), M_TRIM, 0.003)
box("room_skirt_r0", (X1 - 0.018, Y0, 0.0), (X1, 4.8, 0.095), M_TRIM, 0.003)
box("room_skirt_r1", (X1 - 0.018, 5.6, 0.0), (X1, Y1, 0.095), M_TRIM, 0.003)
box("room_skirt_f0", (X0, Y1 - 0.018, 0.0), (-2.3, Y1, 0.095), M_TRIM, 0.003)
box("room_skirt_f1", (-1.4, Y1 - 0.018, 0.0), (X1, Y1, 0.095), M_TRIM, 0.003)

# Back-wall floor-to-ceiling window: reveal, slim frame, mullions, transom, glass_win
wx0, wz0, wx1, wz1 = WIN
wyi, wyo = Y0, Y0 - WALL
box("room_win_rev_l", (wx0 - 0.001, wyo, wz0), (wx0 + 0.028, wyi, wz1), M_TRIM, 0.003)
box("room_win_rev_r", (wx1 - 0.028, wyo, wz0), (wx1 + 0.001, wyi, wz1), M_TRIM, 0.003)
box("room_win_rev_t", (wx0, wyo, wz1 - 0.028), (wx1, wyi, wz1 + 0.001), M_TRIM, 0.003)
box("room_win_sill", (wx0 - 0.06, wyo + 0.05, wz0 - 0.036), (wx1 + 0.06, wyi + 0.055, wz0 + 0.01), M_TRIM, 0.005)
fy0, fy1 = wyo + 0.05, wyo + 0.11
frame_boxes = [
    ("room_win_fr_l", (wx0, fy0, wz0), (wx0 + 0.034, fy1, wz1)),
    ("room_win_fr_r", (wx1 - 0.034, fy0, wz0), (wx1, fy1, wz1)),
    ("room_win_fr_b", (wx0, fy0, wz0), (wx1, fy1, wz0 + 0.034)),
    ("room_win_fr_t", (wx0, fy0, wz1 - 0.034), (wx1, fy1, wz1)),
    ("room_win_mul_h", (wx0, fy0, 1.62), (wx1, fy1, 1.65)),
]
for k, mx in enumerate((-1.2, -0.4, 0.4, 1.2)):
    frame_boxes.append((f"room_win_mul_v{k}", (mx - 0.013, fy0, wz0), (mx + 0.013, fy1, wz1)))
for nm, mn, mx in frame_boxes:
    box(nm, mn, mx, M_TRIM, 0.003)
box("glass_win", (wx0, fy0 + 0.027, wz0), (wx1, fy0 + 0.033, wz1), M_GLASS, 0)

# Roof door opening lining / threshold / dark backplate (front wall y=6)
dx0, _, dx1, dz1 = ROOF_HOLE
box("room_roof_jamb_l", (dx0, Y1, 0.0), (dx0 + 0.022, Y1 + WALL, dz1), M_TRIM, 0.003)
box("room_roof_jamb_r", (dx1 - 0.022, Y1, 0.0), (dx1, Y1 + WALL, dz1), M_TRIM, 0.003)
box("room_roof_jamb_t", (dx0, Y1, dz1 - 0.022), (dx1, Y1 + WALL, dz1), M_TRIM, 0.003)
box("room_roof_thresh", (dx0, Y1 - 0.015, 0.0), (dx1, Y1 + WALL, 0.022), M_TRIM, 0.004)
box("room_roof_back", (dx0 - 0.02, Y1 + WALL - 0.02, 0.0), (dx1 + 0.02, Y1 + WALL + 0.01, dz1 + 0.02), M_HALL_BACK, 0)

# Entry door opening lining / threshold / dark backplate (right wall x=2.5)
box("room_entry_jamb_0", (X1, ey0, 0.0), (X1 + WALL, ey0 + 0.022, dz1), M_TRIM, 0.003)
box("room_entry_jamb_1", (X1, ey1 - 0.022, 0.0), (X1 + WALL, ey1, dz1), M_TRIM, 0.003)
box("room_entry_jamb_t", (X1, ey0, dz1 - 0.022), (X1 + WALL, ey1, dz1), M_TRIM, 0.003)
box("room_entry_thresh", (X1 - 0.015, ey0, 0.0), (X1 + WALL, ey1, 0.022), M_TRIM, 0.004)
box("room_entry_back", (X1 + WALL - 0.02, ey0 - 0.02, 0.0), (X1 + WALL + 0.01, ey1 + 0.02, dz1 + 0.02), M_HALL_BACK, 0)

apply_all()

# ---------------------------------------------------------------- 2. Doors (door.glb -> roof_door & entry_door, both closed)
def place_door(name, rotz_deg, hole_axis, flush, center_other):
    objs = import_glb("door")
    root = bpy.data.objects.new(f"{name}_root", None)
    link(root)
    for o in objs:
        if o.parent is None:
            o.parent = root
    root.rotation_euler.z = math.radians(rotz_deg)
    bpy.context.view_layer.update()
    meshes = [o for o in objs if o.type == "MESH"]
    for o in meshes:
        o.name = o.name.split(".")[0]
    casing = next(o for o in meshes if "casing" in o.name)
    leaf = next(o for o in meshes if "leaf" in o.name)
    c_mn, c_mx = world_bbox([casing])
    if hole_axis == "y":   # front wall: back flush with y=6, centred on the hole in x
        root.location += Vector(((center_other - (c_mn.x + c_mx.x) / 2.0), (flush - c_mx.y), -c_mn.z))
    else:                  # right wall: back flush with x=2.5, centred on the hole in y
        root.location += Vector(((flush - c_mx.x), (center_other - (c_mn.y + c_mx.y) / 2.0), -c_mn.z))
    bpy.context.view_layer.update()
    unparent_keep_all(meshes)
    for o in list(objs):
        if o.type != "MESH" and o.name in bpy.data.objects:
            bpy.data.objects.remove(o)
    bpy.data.objects.remove(root)
    set_mat(leaf, M_DOOR)
    set_mat(casing, M_DOOR_CASING)
    leaf.name = name
    casing.name = f"{name}_casing"
    mn, mx = world_bbox([leaf])
    print(f"[door] {name} x=({mn.x:.3f}..{mx.x:.3f}) y=({mn.y:.3f}..{mx.y:.3f}) z=({mn.z:.3f}..{mx.z:.3f})", flush=True)
    return leaf

def add_handle(leaf, name, axis):
    lf_mn, lf_mx = world_bbox([leaf])
    if axis == "y":  # faces -Y: plate on y-min face, lever runs along x
        x0 = lf_mn.x + 0.055
        parts = [
            box(f"{name}_plate", (x0, lf_mn.y - 0.008, 0.93), (x0 + 0.040, lf_mn.y + 0.001, 1.07), M_BRASS, 0.002),
            box(f"{name}_neck", (x0 + 0.013, lf_mn.y - 0.048, 0.992), (x0 + 0.027, lf_mn.y - 0.006, 1.008), M_BRASS, 0.002),
            box(f"{name}_lever", (x0 + 0.013, lf_mn.y - 0.056, 0.991), (x0 + 0.130, lf_mn.y - 0.042, 1.009), M_BRASS, 0.003),
        ]
    else:            # faces -X: plate on x-min face, lever runs along y
        cy = lf_mx.y - 0.095
        parts = [
            box(f"{name}_plate", (lf_mn.x - 0.008, cy - 0.040, 0.93), (lf_mn.x + 0.001, cy + 0.040, 1.07), M_BRASS, 0.002),
            box(f"{name}_neck", (lf_mn.x - 0.048, cy - 0.007, 0.992), (lf_mn.x - 0.006, cy + 0.007, 1.008), M_BRASS, 0.002),
            box(f"{name}_lever", (lf_mn.x - 0.056, cy - 0.130, 0.991), (lf_mn.x - 0.042, cy - 0.003, 1.009), M_BRASS, 0.003),
        ]
    apply_all()
    join(name, parts)

roof_door = place_door("roof_door", 180.0, "y", Y1, -1.85)
add_handle(roof_door, "roof_door_handle", "y")
entry_door = place_door("entry_door", 90.0, "x", X1 - 0.005, 5.2)
add_handle(entry_door, "entry_door_handle", "x")

# ---------------------------------------------------------------- 3. Floor lamp (floor_lamp.glb -> -1.9, 2.0) + living_lamp light later
fl_objs = import_glb("floor_lamp")
fl_meshes = []
for o in fl_objs:
    if o.type == "MESH":
        bake_xform(o)
        o.name = o.name.split(".")[0]
        fl_meshes.append(o)
    else:
        bpy.data.objects.remove(o)
fl_mn, fl_mx = world_bbox(fl_meshes)
fl_shift = Vector((-1.9 - (fl_mn.x + fl_mx.x) / 2.0, 2.0 - (fl_mn.y + fl_mx.y) / 2.0, -fl_mn.z))
for o in fl_meshes:
    o.data.transform(Matrix.Translation(fl_shift))
    o.data.update()
    if "base" in o.name:
        set_mat(o, M_BRONZE)
    elif "brass" in o.name:
        set_mat(o, M_BRASS)
    else:
        set_mat(o, M_SHADE)
fl_shade = next((o for o in fl_meshes if "shade" in o.name), None)
bpy.context.view_layer.update()
lamp_pos = Vector((0, 0, 0))
if fl_shade:
    smn, smx = world_bbox([fl_shade])
    lamp_pos = (smn + smx) / 2.0

# ---------------------------------------------------------------- 4. Poly Haven props
def ph_path(mid):
    cands = glob.glob(os.path.join(PH, mid, "*_1k.gltf")) or glob.glob(os.path.join(PH, mid, "*.gltf"))
    return cands[0] if cands else None

def ph(mid, loc, rotz=0.0, scale=1.0, name=None, fit_max=None, clamp=True):
    g = ph_path(mid)
    if not g:
        raise FileNotFoundError(f"Poly Haven model not found: {mid} in {PH}")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=g)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    root = bpy.data.objects.new(name or mid, None)
    link(root)
    for o in new:
        if o.parent is None:
            o.parent = root
    bpy.context.view_layer.update()
    ms = [o for o in new if o.type == "MESH"]
    mn, mx = world_bbox(ms)
    sz = mx - mn
    c = (mn + mx) / 2.0
    for o in new:
        if o.parent is root:
            o.location -= Vector((c.x, c.y, mn.z))
    root.rotation_euler.z = math.radians(rotz)
    if fit_max is not None:
        bpy.context.view_layer.update()
        rmn, rmx = world_bbox(ms)
        rsz = rmx - rmn
        ratios = [fit_max[k] / max(rsz[k], 1e-4) for k in range(3) if fit_max[k] is not None]
        if ratios:
            scale = min(scale, min(ratios))
    root.scale = (scale,) * 3
    root.location = Vector(loc)
    bpy.context.view_layer.update()
    if clamp:
        clamp_root_to_room(root, margin=0.015, z_floor=(loc[2] <= 0.01))
    root["ph"] = mid
    root["meshes"] = [o.name for o in ms]
    root["raw_size"] = [round(sz.x, 3), round(sz.y, 3), round(sz.z, 3)]
    print(f"[ph] {root.name} ({mid}) meshes={root['meshes']} raw={root['raw_size']} scale={scale:.3f}", flush=True)
    return root

def fix_picture_frame(root, want_normal=None):
    """Strip *_glass faces/slots so Cycles bake does not shadow artwork; ensure artwork normals & sRGB albedo."""
    bpy.context.view_layer.update()
    for o in descendant_meshes(root):
        mats = list(o.data.materials)
        glass_idx = {i for i, m in enumerate(mats) if m and "glass" in m.name.lower()}
        art_idx = {i for i, m in enumerate(mats) if m and "artwork" in m.name.lower()}
        if glass_idx or (art_idx and want_normal is not None):
            bm = bmesh.new()
            bm.from_mesh(o.data)
            if glass_idx:
                kill = [f for f in bm.faces if f.material_index in glass_idx]
                if kill:
                    bmesh.ops.delete(bm, geom=kill, context="FACES")
            if art_idx and want_normal is not None:
                bm.faces.ensure_lookup_table()
                bm.normal_update()
                nmw = o.matrix_world.to_3x3().inverted().transposed()
                for f in bm.faces:
                    if f.material_index in art_idx and (nmw @ f.normal).dot(want_normal) < 0.0:
                        f.normal_flip()
            bm.to_mesh(o.data)
            bm.free()
            o.data.update()
        if glass_idx:
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            for i in sorted(glass_idx, reverse=True):
                o.active_material_index = i
                bpy.ops.object.material_slot_remove()
        for m in o.data.materials:
            if not m or not m.use_nodes or not m.node_tree:
                continue
            nt = m.node_tree
            bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            for n in nt.nodes:
                if n.type == "TEX_IMAGE" and n.image:
                    nm_l = n.image.name.lower()
                    if "diff" in nm_l and "nor" not in nm_l and "rough" not in nm_l:
                        n.image.colorspace_settings.name = "sRGB"
            if bs and "artwork" in m.name.lower():
                for sock_name, val in (("Metallic", 0.0), ("Roughness", 0.65), ("Alpha", 1.0), ("Transmission Weight", 0.0)):
                    if sock_name in bs.inputs:
                        for lk in list(bs.inputs[sock_name].links):
                            nt.links.remove(lk)
                        bs.inputs[sock_name].default_value = val

# 4a. Sofa (centre -0.6, 3.0, facing +X) + coffee table (0.75, 3.0) + postcard
ph("sofa_02", (-0.6, 3.0, 0.0), rotz=90.0, scale=1.0, name="sofa", fit_max=(0.85, 1.85, 0.90), clamp=True)
ct = ph("modern_coffee_table_01", (0.75, 3.0, 0.0), rotz=0.0, scale=1.0, name="coffee_table", fit_max=(0.65, 1.25, 0.50), clamp=True)
ct_top = top_at(0.75, 3.0, 0.6)
slab("postcard", (0.72, 2.82, ct_top + 0.0018), 0.15, 0.10, 0.0028, 18.0, M_PAPER, 0.0008)

# 4b. TV cabinet against right wall (front face ~x=2.25, y 2.4..3.6, facing -X)
tv = ph("modern_wooden_cabinet", (2.25, 3.0, 0.0), rotz=-90.0, scale=1.0, name="tv_cabinet", fit_max=(0.55, 1.2, 0.80), clamp=False)
tv_ms = descendant_meshes(tv)
tmn, tmx = world_bbox(tv_ms)
tv.location.x += (X1 - 0.005) - tmx.x
bpy.context.view_layer.update()
tv_ms = descendant_meshes(tv)
tv_body = next(o for o in tv_ms if "body" in o.name.lower())
tv_door_src = next(o for o in tv_ms if o.name.lower().endswith("door_l"))
bake_xform(tv_door_src)
dmn, dmx = world_bbox([tv_door_src])
hinge = Vector(((dmn.x + dmx.x) / 2.0, dmx.y, 0.0))
tv_door_src.data.transform(Matrix.Translation(-hinge))
tv_door_src.location = hinge
tv_door_src.rotation_mode = "XYZ"
tv_door_src.rotation_euler.z = math.radians(-100.0)
tv_door_src.name = "tv_door"
bpy.context.view_layer.update()
bmn, bmx = world_bbox([tv_body])
cab_top = bmx.z
print(f"[cabinet] body x=({bmn.x:.3f}..{bmx.x:.3f}) y=({bmn.y:.3f}..{bmx.y:.3f}) top={cab_top:.3f}", flush=True)
ph("ceramic_vase_01", (2.28, 2.75, cab_top), rotz=12.0, scale=0.9, name="ceramic_vase", fit_max=(0.24, 0.24, 0.42), clamp=True)

# 4c. Left-wall pictures: exactly five, frame_1..frame_5, bottoms 1.4..1.9, y 1.5..4.5
def place_frame(name, mid, y, z_bottom, size):
    if not ph_path(mid):
        print(f"[frame] missing {mid}; skipped {name}", flush=True)
        return None
    pic = ph(mid, (X0 + 0.25, y, z_bottom), rotz=90.0, scale=1.0, name=name, fit_max=(0.14, size, size), clamp=False)
    pms = descendant_meshes(pic)
    pmn, pmx = world_bbox(pms)
    pic.location.x += (X0 + 0.005) - pmn.x
    bpy.context.view_layer.update()
    fix_picture_frame(pic, Vector((1.0, 0.0, 0.0)))
    return pic

place_frame("frame_1", "hanging_picture_frame_02", 1.75, 1.50, 0.45)
place_frame("frame_2", "hanging_picture_frame_01", 2.30, 1.62, 0.52)
place_frame("frame_3", "hanging_picture_frame_03", 2.95, 1.42, 0.42)
place_frame("frame_4", "hanging_picture_frame_02", 3.60, 1.70, 0.56)
place_frame("frame_5", "hanging_picture_frame_01", 4.25, 1.55, 0.38)

# 4d. Plants: exactly three (plant_1 window, plant_2 sofa, plant_3 bar top)
ph("potted_plant_01", (-2.0, 0.6, 0.0), rotz=25.0, scale=0.90, name="plant_1", fit_max=(0.55, 0.55, 1.20), clamp=True)
ph("potted_plant_02", (-2.1, 4.2, 0.0), rotz=-20.0, scale=0.95, name="plant_2", fit_max=(0.55, 0.55, 1.30), clamp=True)

# 4e. Dining table (-1.0, 4.75) + exactly four chairs, dining_chair_1.._4
dt = ph("dining_table", (-1.0, 4.75, 0.0), rotz=0.0, scale=1.0, name="dining_table", fit_max=(1.78, 1.00, 0.76), clamp=True)
for nm, cxy, rz in (("dining_chair_1", (-1.45, 3.95), 180.0),
                    ("dining_chair_2", (-0.55, 3.95), 180.0),
                    ("dining_chair_3", (-1.45, 5.55), 0.0),
                    ("dining_chair_4", (-0.55, 5.55), 0.0)):
    ph("dining_chair_02", (cxy[0], cxy[1], 0.0), rotz=rz, scale=1.0, name=nm, fit_max=(0.60, 0.60, 1.00), clamp=True)

# 4f. Kitchen bar along the front wall (x 0.55..2.38, y 5.40..5.99, top 0.94)
BX0, BX1, BY0, BY1, BH = 0.55, 2.38, 5.40, 5.99, 0.94
bar_parts = [
    box("bar_toe", (BX0 + 0.05, BY0 + 0.06, 0.0), (BX1 - 0.05, BY1 - 0.012, 0.08), M_BAR, 0.004),
    box("bar_carcass", (BX0 + 0.012, BY0 + 0.012, 0.08), (BX1 - 0.012, BY1 - 0.012, 0.895), M_BAR, 0.006),
]
apply_all()
bar_handles = []
for i, (xa, xb) in enumerate(((BX0 + 0.05, BX0 + 0.63), (BX0 + 0.66, BX0 + 1.25), (BX0 + 1.28, BX1 - 0.05))):
    bar_parts.append(box(f"bar_door{i}", (xa, BY0 - 0.018, 0.14), (xb, BY0 + 0.002, 0.82), M_BAR, 0.005))
    bar_handles.append(cylinder_obj(f"bar_knob{i}", 0.012, 0.030, (xb - 0.065, BY0 - 0.032, 0.69), (math.pi / 2.0, 0.0, 0.0), 16, M_BRASS))
apply_all()
join("kitchen_bar", bar_parts)
for o in bar_handles:
    bake_xform(o)
join("kitchen_bar_handles", bar_handles)
box("bar_counter", (BX0 - 0.025, BY0 - 0.035, BH - 0.045), (BX1 + 0.015, BY1, BH), M_COUNTER, 0.006)
box("bar_backsplash", (BX0, BY1 - 0.022, BH), (BX1, BY1, BH + 0.22), M_COUNTER, 0.004)
bar_top = top_at(1.50, 5.70, 1.4)
print(f"[bar] top={bar_top:.3f}", flush=True)
ph("potted_plant_04", (1.8, 5.58, bar_top), rotz=-15.0, scale=0.90, name="plant_3", fit_max=(0.40, 0.40, 0.80), clamp=True)

# 4g. Rug in the seating zone (Poly Haven cloth), 2 cardboard boxes by the entry door
box("rug", (-1.7, 2.0, 0.0), (1.5, 3.9, 0.012), M_RUG, 0.004)
ph("cardboard_box_01", (2.08, 4.56, 0.0), rotz=8.0, scale=1.0, name="moving_box_1", fit_max=(0.42, 0.42, 0.40), clamp=True)
ph("cardboard_box_01", (1.62, 4.25, 0.0), rotz=-22.0, scale=0.92, name="moving_box_2", fit_max=(0.36, 0.36, 0.36), clamp=True)

# ---------------------------------------------------------------- 5. Brass key inside the TV cabinet (roof_key)
def build_roof_key(loc, rotz_deg=16.0):
    parts = []
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.012, minor_radius=0.0028, major_segments=22, minor_segments=10,
        location=(-0.028, 0.0, 0.0)
    )
    bow = bpy.context.active_object
    bow.name = "roof_key_bow"
    bow.scale = (1.15, 0.92, 0.68)
    bpy.ops.object.select_all(action="DESELECT")
    bow.select_set(True)
    bpy.context.view_layer.objects.active = bow
    bpy.ops.object.transform_apply(scale=True)
    bow.data.materials.append(M_BRASS)
    parts.append(bow)
    shaft = cylinder_obj("roof_key_shaft", 0.0024, 0.054, (0.012, 0.0, 0.0), (0, math.pi / 2, 0), 14, M_BRASS)
    bake_xform(shaft)
    parts.append(shaft)
    collar = cylinder_obj("roof_key_collar", 0.0040, 0.005, (-0.011, 0.0, 0.0), (0, math.pi / 2, 0), 16, M_BRASS)
    bake_xform(collar)
    parts.append(collar)
    t1 = box("roof_key_t1", (0.021, -0.011, -0.0016), (0.026, 0.0, 0.0016), M_BRASS, 0.0005)
    t2 = box("roof_key_t2", (0.031, -0.013, -0.0016), (0.037, 0.0, 0.0016), M_BRASS, 0.0005)
    apply_all()
    parts.extend([t1, t2])
    k = join("roof_key", parts)
    k.location = Vector(loc)
    k.rotation_euler.z = math.radians(rotz_deg)
    return k

build_roof_key((2.31, 3.30, cab_top - 0.285), 16.0)
bpy.context.view_layer.update()

# ---------------------------------------------------------------- 6. Final material & glass hygiene
for o in bpy.data.objects:
    if o.type != "MESH":
        continue
    if o.name.startswith("glass_") or "glass" in o.name.lower():
        if o.name == "glass_win":
            o.hide_render = True
        continue
    if not o.data.materials or all(m is None for m in o.data.materials):
        set_mat(o, M_TRIM)

# ---------------------------------------------------------------- 7. Lights and low orange world
w = bpy.data.worlds.new("sunset_sky")
SC.world = w
w.use_nodes = True
wn, wlk = w.node_tree.nodes, w.node_tree.links
bg = wn["Background"]
bg.inputs["Strength"].default_value = LR.WORLD_STRENGTH
wtc = wn.new("ShaderNodeTexCoord")
wsep = wn.new("ShaderNodeSeparateXYZ")
wmap = wn.new("ShaderNodeMapRange")
wmap.clamp = True
wmap.inputs["From Min"].default_value = -0.10
wmap.inputs["From Max"].default_value = 0.90
wmap.inputs["To Min"].default_value = 0.0
wmap.inputs["To Max"].default_value = 1.0
wramp = wn.new("ShaderNodeValToRGB")
cr = wramp.color_ramp
cr.elements[0].position = 0.00
cr.elements[0].color = (0.52, 0.20, 0.10, 1.0)
cr.elements[1].position = 1.00
cr.elements[1].color = (0.22, 0.15, 0.28, 1.0)
for pos, col in (
    (0.10, (1.00, 0.36, 0.11, 1.0)),  # deeper orange horizon (17:15)
    (0.32, (1.00, 0.44, 0.26, 1.0)),  # hot peach-pink mid-sky
    (0.68, (0.52, 0.28, 0.34, 1.0)),  # dusky rose upper sky
):
    e = cr.elements.new(pos)
    e.color = col
wlk.new(wtc.outputs["Generated"], wsep.inputs["Vector"])
wlk.new(wsep.outputs["Z"], wmap.inputs["Value"])
wlk.new(wmap.outputs["Result"], wramp.inputs["Fac"])
wlk.new(wramp.outputs["Color"], bg.inputs["Color"])

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
link(sun)
sun.data.energy = LR.SUN_ENERGY
sun.data.color = SUN_COLOR
sun.data.angle = LR.SUN_ANGLE
e = math.radians(SUN_ELEVATION_DEG)
a = math.radians(LR.SUN_AZIMUTH_DEG)
dv = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), -math.sin(e))).normalized()
sun.rotation_euler = (-dv).to_track_quat("Z", "Y").to_euler()

sf = bpy.data.objects.new("sky_fill", bpy.data.lights.new("sky_fill", "AREA"))
link(sf)
sf.data.energy = SKY_FILL_ENERGY
sf.data.color = SKY_FILL_COLOR
sf.data.shape = "RECTANGLE"
sf.data.size = 3.6
sf.data.size_y = 2.1
sf.location = (0.0, 0.25, 1.35)
sf.rotation_euler = (math.pi / 2.0, 0.0, 0.0)  # local -Z points along +Y into the room

living_lamp = bpy.data.objects.new("living_lamp", bpy.data.lights.new("living_lamp", "POINT"))
link(living_lamp)
living_lamp.data.energy = 25.0
living_lamp.data.color = (1.0, 0.62, 0.34)
living_lamp.data.shadow_soft_size = 0.02
living_lamp.location = lamp_pos

bpy.context.view_layer.update()
sun_dir = (sun.matrix_world.to_quaternion() @ Vector((0, 0, -1))).normalized()
gap = Vector((0.0, 0.10, 1.40))
gap_floor = gap + sun_dir * (gap.z / -sun_dir.z)
gap_front = gap + sun_dir * ((5.95 - gap.y) / sun_dir.y)
print(f"[light] sun dir={tuple(round(v, 4) for v in sun_dir)} elev={SUN_ELEVATION_DEG} color={SUN_COLOR} "
      f"window->floor=({gap_floor.x:.3f}, {gap_floor.y:.3f}) window->front=({gap_front.x:.3f}, {gap_front.z:.3f})", flush=True)

# player start: (2.1, 5.2) facing -X (empty's -Y forward rotated -90 deg)
ps = bpy.data.objects.new("player_start", None)
link(ps)
ps.empty_display_type = "PLAIN_AXES"
ps.empty_display_size = 0.30
ps.location = Vector((2.1, 5.2, 0.0))
ps.rotation_euler = (0.0, 0.0, math.radians(-90.0))
ps["facing"] = "-X"

# ---------------------------------------------------------------- 8. Render settings & save
SC.render.engine = "CYCLES"
try:
    pr = bpy.context.preferences.addons["cycles"].preferences
    pr.compute_device_type = "CUDA"
    pr.get_devices()
    has_gpu = any(d.type == "CUDA" for d in pr.devices)
    for d in pr.devices:
        d.use = d.type == "CUDA"
    SC.cycles.device = "GPU" if has_gpu else "CPU"
except Exception:
    SC.cycles.device = "CPU"
SC.cycles.samples = SAMPLES
SC.cycles.use_denoising = True
SC.cycles.max_bounces = 6
SC.view_settings.view_transform = "AgX"
SC.view_settings.look = "AgX - Medium High Contrast"
SC.view_settings.exposure = 0.85

os.makedirs(os.path.join(SUNSET, "src"), exist_ok=True)
out_blend = os.path.join(SUNSET, "src", "living.blend")
bpy.ops.wm.save_as_mainfile(filepath=out_blend)
print(f"[build_living] saved {out_blend}; objects={len(bpy.data.objects)}", flush=True)

# ---------------------------------------------------------------- 9. Optional 3 preview renders
if PREV:
    os.makedirs(PREV, exist_ok=True)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    link(cam)
    SC.camera = cam
    cam.data.lens = 22
    SC.render.resolution_x, SC.render.resolution_y = 960, 540
    VIEWS = {
        "a_window": ((1.70, 4.95, 1.55), (-0.50, 0.20, 1.15)),
        "b_sofa": ((2.05, 1.55, 1.45), (-0.70, 3.05, 0.75)),
        "c_dining": ((0.85, 3.35, 1.50), (-1.80, 4.85, 1.25)),
    }
    for nm, (p, t) in VIEWS.items():
        cam.location = p
        cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
        SC.render.filepath = os.path.join(PREV, f"{nm}.png")
        bpy.ops.render.render(write_still=True)
    print(f"[build_living] previews saved to {PREV}", flush=True)
