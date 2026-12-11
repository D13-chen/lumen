"""Yuzu's bedroom ("Before Sunset", scene 1): build the room in Blender 5.3 headless
(architecture + Poly Haven CC0 props/textures + Blender cloth/furniture GLB generators),
light it with golden-hour sunset sun/sky/fill, save sunset/src/bedroom.blend, and
optionally render 3 preview stills.

usage:
  blender.exe -b --factory-startup -P tools/build_bedroom.py -- [preview_dir] [samples]

Frame: Blender Z-up, metres, floor z = 0.
Room interior: x -2.0..2.0 (4.0 m), y 0.0..4.8 (4.8 m), z 0.0..2.6 (2.6 m).
- Back wall (y = 0): west-facing window x -1.0..0.6, z 0.8..2.2 (boolean cutout), glass_win.
- Front wall (y = 4.8): door (x ~1.10..1.90, z 0..2.04, boolean cutout) + shelf (x -1.0..0, z 0.95)
  holding tin_box, tin_lid (open 100 deg), key_small.
- Dynamic/key objects: drawer, curtain_closed, curtain_open, tin_lid, tin_box, key_small,
  bed_frame, bed_mattress, bed_duvet, door_leaf, glass_win.
- Lights: sun, sky_fill; World: sunset_sky.
- Architectural shell objects start with 'room_' (excluded from interior bbox check)."""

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

X0, X1 = -2.0, 2.0
Y0, Y1 = 0.0, 4.8
H, WALL = 2.6, 0.2
WIN = (-1.0, 0.8, 0.6, 2.2)        # back wall (y=0) window x0, z0, x1, z1
DOOR_HOLE = (1.10, -0.08, 1.90, 2.04)  # front wall (y=4.8) door opening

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

M_WALL = pbr("wall_plaster", "plastered_wall_04", 0.55, tint_for("plastered_wall_04", (0.60, 0.55, 0.47)), rough_mul=1.05, bump=0.55)
M_CEIL = pbr("ceil_plaster", "plastered_wall_04", 0.55, tint_for("plastered_wall_04", (0.68, 0.65, 0.60)), rough_mul=1.1, bump=0.4)
M_FLOOR = pbr("floor_wood", "old_wooden_floor_02", 0.55, tint_for("old_wooden_floor_02", (0.21, 0.18, 0.15), max_gain=3.5, sat=0.35), bump=0.8, sat=0.35)
M_TRIM = pbr("wood_trim", TEX_WOOD, 1.1, (0.58, 0.56, 0.55), bump=0.75, sat=0.55)
M_DOOR = pbr("wood_door", TEX_WOOD, 0.9, (0.60, 0.58, 0.56), bump=0.7, use_uv=True, sat=0.55)
M_DOOR_CASING = pbr("wood_door_casing", TEX_WOOD, 0.9, (0.55, 0.54, 0.53), bump=0.75, use_uv=True, sat=0.55)
M_WOOD_BED = pbr("wood_bed", TEX_WOOD, 1.0, (0.56, 0.55, 0.54), bump=0.7, use_uv=True, sat=0.55)
M_WOOD_HEAD = pbr("wood_headboard", TEX_WOOD, 1.0, (0.58, 0.56, 0.55), bump=0.7, sat=0.55)
M_WOOD_WR = pbr("wood_wardrobe", TEX_WOOD, 0.95, (0.55, 0.54, 0.54), bump=0.7, use_uv=True, sat=0.55)
M_WOOD_WR_BOX = pbr("wood_wardrobe_box", TEX_WOOD, 0.95, (0.55, 0.54, 0.54), bump=0.7, sat=0.55)
M_PLY = pbr("wood_ply", TEX_PLY, 1.0, (0.80, 0.68, 0.54), bump=0.55)
M_WOOD_NS = pbr("wood_nightstand", TEX_WOOD, 1.2, (0.58, 0.56, 0.54), bump=0.65, sat=0.55)
M_SHELF = pbr("wood_shelf", TEX_WOOD, 1.1, (0.58, 0.57, 0.56), bump=0.7, sat=0.35)

# Fabrics (all mean linear brightness >= 0.13, distinct from wall texture)
M_CURTAIN = pbr("curtain_linen", TEX_LINEN, 3.0, tint_for(TEX_LINEN, (0.42, 0.35, 0.26)), rough_mul=1.1, bump=0.5, use_uv=True)
M_SHEET = pbr("bed_sheet", TEX_LINEN, 2.8, tint_for(TEX_LINEN, (0.70, 0.69, 0.66)), rough_mul=1.1, bump=0.35, use_uv=True)
M_DUVET = pbr("bed_duvet", TEX_LINEN, 2.4, tint_for(TEX_LINEN, (0.66, 0.655, 0.63)), rough_mul=1.15, bump=0.4, use_uv=True)
M_CUSHION = pbr("bed_cushion", "knitted_fleece", 2.6, tint_for("knitted_fleece", (0.38, 0.19, 0.12)), rough_mul=1.1, bump=0.6, use_uv=True)
M_RUG = pbr("rug_fabric", "dirty_carpet", 0.85, tint_for("dirty_carpet", (0.34, 0.24, 0.18)), rough_mul=1.1, bump=0.75)
M_SHADE = pbr("lamp_shade", TEX_LINEN, 3.2, tint_for(TEX_LINEN, (0.74, 0.68, 0.56)), rough_mul=1.1, bump=0.3, use_uv=True)
M_COAT1 = pbr("coat_camel", "knitted_fleece", 2.5, tint_for("knitted_fleece", (0.36, 0.25, 0.17)), rough_mul=1.1, bump=0.55, use_uv=True)
M_COAT2 = pbr("coat_slate", TEX_LINEN, 2.8, tint_for(TEX_LINEN, (0.16, 0.19, 0.26)), rough_mul=1.1, bump=0.45, use_uv=True)
M_COAT3 = pbr("coat_plum", "knitted_fleece", 2.6, tint_for("knitted_fleece", (0.29, 0.15, 0.17)), rough_mul=1.1, bump=0.55, use_uv=True)
M_TOWEL = pbr("laundry_towel", "knitted_fleece", 3.0, tint_for("knitted_fleece", (0.56, 0.48, 0.38)), rough_mul=1.15, bump=0.65, use_uv=True)
M_SHIRT = pbr("laundry_shirt", TEX_LINEN, 3.0, tint_for(TEX_LINEN, (0.42, 0.22, 0.16)), rough_mul=1.1, bump=0.4, use_uv=True)
M_BOX_CLOTH = pbr("box_cloth", "knitted_fleece", 3.0, tint_for("knitted_fleece", (0.46, 0.30, 0.20)), rough_mul=1.1, bump=0.6)

# Metals / enamel / glass / backing
M_TIN = flat("tin_enamel", (0.30, 0.10, 0.08), rough=0.32, metal=0.50)  # dark enamel red, linear lum > 0.13
M_BRASS = flat("brass", (0.68, 0.50, 0.22), rough=0.30, metal=0.85)
M_BRONZE = flat("bronze_dark", (0.15, 0.13, 0.11), rough=0.42, metal=0.70)
M_GLASS = flat("glass", (0.80, 0.85, 0.90), rough=0.05, metal=0.0)
M_HALL_BACK = flat("hall_back", (0.04, 0.035, 0.03), rough=0.95, metal=0.0)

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

# ---------------------------------------------------------------- 1. Architecture (shell named room_*)
box("room_floor", (X0 - WALL, Y0 - WALL, -0.06), (X1 + WALL, Y1 + WALL, 0.0), M_FLOOR, 0)
box("room_ceil", (X0 - WALL, Y0 - WALL, H), (X1 + WALL, Y1 + WALL, H + 0.12), M_CEIL, 0)
box("room_wall_l", (X0 - WALL, Y0 - WALL, -0.06), (X0, Y1 + WALL, H + 0.02), M_WALL, 0)
box("room_wall_r", (X1, Y0 - WALL, -0.06), (X1 + WALL, Y1 + WALL, H + 0.02), M_WALL, 0)

endwall = [(X0, -0.06), (X1, -0.06), (X1, H + 0.02), (X0, H + 0.02)]
wallxz("room_wall_back", endwall, Y0 - WALL, Y0, [WIN], M_WALL)
wallxz("room_wall_front", endwall, Y1, Y1 + WALL, [DOOR_HOLE], M_WALL)

# Skirting boards
box("room_skirt_l", (X0, Y0, 0.0), (X0 + 0.018, Y1, 0.095), M_TRIM, 0.003)
box("room_skirt_r", (X1 - 0.018, Y0, 0.0), (X1, Y1, 0.095), M_TRIM, 0.003)
box("room_skirt_back", (X0, Y0, 0.0), (X1, Y0 + 0.018, 0.095), M_TRIM, 0.003)
box("room_skirt_front", (X0, Y1 - 0.018, 0.0), (1.00, Y1, 0.095), M_TRIM, 0.003)

# Back-wall window: reveal, sill, wooden frame, centre mullion, glass_win
wx0, wz0, wx1, wz1 = WIN
wyi, wyo = Y0, Y0 - WALL
box("room_win_rev_l", (wx0 - 0.001, wyo, wz0), (wx0 + 0.028, wyi, wz1), M_TRIM, 0.003)
box("room_win_rev_r", (wx1 - 0.028, wyo, wz0), (wx1 + 0.001, wyi, wz1), M_TRIM, 0.003)
box("room_win_rev_t", (wx0, wyo, wz1 - 0.028), (wx1, wyi, wz1 + 0.001), M_TRIM, 0.003)
box("room_win_sill", (wx0 - 0.06, wyo + 0.05, wz0 - 0.036), (wx1 + 0.06, wyi + 0.055, wz0 + 0.01), M_TRIM, 0.005)
fy0, fy1 = wyo + 0.05, wyo + 0.11
wmx = (wx0 + wx1) / 2.0
for nm, mn, mx in (
    ("room_win_fr_l", (wx0, fy0, wz0), (wx0 + 0.045, fy1, wz1)),
    ("room_win_fr_r", (wx1 - 0.045, fy0, wz0), (wx1, fy1, wz1)),
    ("room_win_fr_b", (wx0, fy0, wz0), (wx1, fy1, wz0 + 0.045)),
    ("room_win_fr_t", (wx0, fy0, wz1 - 0.045), (wx1, fy1, wz1)),
    ("room_win_mul_v", (wmx - 0.016, fy0, wz0), (wmx + 0.016, fy1, wz1)),
    ("room_win_mul_h", (wx0, fy0, 1.76), (wx1, fy1, 1.79)),
):
    box(nm, mn, mx, M_TRIM, 0.004)
box("glass_win", (wx0, fy0 + 0.027, wz0), (wx1, fy0 + 0.033, wz1), M_GLASS, 0)

# Door opening jamb lining, threshold & hallway backplate (stops outside sky leaking behind closed door)
dx0, _, dx1, dz1 = DOOR_HOLE
box("room_door_jamb_l", (dx0, Y1, 0.0), (dx0 + 0.022, Y1 + WALL, dz1), M_TRIM, 0.003)
box("room_door_jamb_r", (dx1 - 0.022, Y1, 0.0), (dx1, Y1 + WALL, dz1), M_TRIM, 0.003)
box("room_door_jamb_t", (dx0, Y1, dz1 - 0.022), (dx1, Y1 + WALL, dz1), M_TRIM, 0.003)
box("room_door_thresh", (dx0, Y1 - 0.015, 0.0), (dx1, Y1 + WALL, 0.022), M_TRIM, 0.004)
box("room_door_back", (dx0 - 0.02, Y1 + WALL - 0.02, 0.0), (dx1 + 0.02, Y1 + WALL + 0.01, dz1 + 0.02), M_HALL_BACK, 0)

# Curtain rod & brackets above window (y = 0.12, z = 2.30)
ROD_Y, ROD_Z = 0.12, 2.30
rod = cylinder_obj("curtain_rod", 0.012, 2.24, (-0.20, ROD_Y, ROD_Z), (0, math.pi / 2, 0), 20, M_BRASS)
fin_l = cylinder_obj("curtain_fin_l", 0.020, 0.024, (-1.33, ROD_Y, ROD_Z), (0, math.pi / 2, 0), 16, M_BRASS)
fin_r = cylinder_obj("curtain_fin_r", 0.020, 0.024, (0.93, ROD_Y, ROD_Z), (0, math.pi / 2, 0), 16, M_BRASS)
brk_l = box("curtain_brk_l", (-1.28, 0.0, ROD_Z - 0.018), (-1.255, ROD_Y + 0.015, ROD_Z + 0.018), M_BRONZE, 0.003)
brk_r = box("curtain_brk_r", (0.855, 0.0, ROD_Z - 0.018), (0.88, ROD_Y + 0.015, ROD_Z + 0.018), M_BRONZE, 0.003)

# Rug on floor (x -1.2..0.3, y 1.0..3.0)
box("rug", (-1.2, 1.0, 0.0), (0.3, 3.0, 0.008), M_RUG, 0.004)

# Front wall shelf (x -1.0..0.0, top z = 0.95, depth 0.22, thick 0.03) + 2 brackets
SH_Z = 0.95
box("shelf_front", (-1.0, Y1 - 0.22, SH_Z - 0.03), (0.0, Y1, SH_Z), M_SHELF, 0.004)
for tag, bx in (("l", -0.84), ("r", -0.16)):
    # L-bracket: vertical wall arm + horizontal shelf arm + angled diagonal brace
    box(f"shelf_brk_v_{tag}", (bx - 0.012, Y1 - 0.018, SH_Z - 0.17), (bx + 0.012, Y1, SH_Z - 0.03), M_BRONZE, 0.002)
    box(f"shelf_brk_h_{tag}", (bx - 0.012, Y1 - 0.18, SH_Z - 0.048), (bx + 0.012, Y1, SH_Z - 0.03), M_BRONZE, 0.002)
    b_pts = [(Y1 - 0.16, SH_Z - 0.046), (Y1 - 0.135, SH_Z - 0.046), (Y1 - 0.016, SH_Z - 0.142), (Y1 - 0.016, SH_Z - 0.162)]
    bv = [(bx - 0.008, py, pz) for py, pz in b_pts] + [(bx + 0.008, py, pz) for py, pz in b_pts]
    bf = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    mesh_obj(f"shelf_brk_d_{tag}", bv, bf, M_BRONZE)

# Tin box (x -0.60, y 4.65, on shelf z 0.95..1.03, size 0.18 x 0.12 x 0.08, hollow with bevel)
TIN_CX, TIN_CY, TIN_Z0 = -0.60, 4.65, SH_Z
TIN_W, TIN_D, TIN_H, TIN_T = 0.18, 0.12, 0.08, 0.005
tx0, tx1 = TIN_CX - TIN_W / 2, TIN_CX + TIN_W / 2
ty0, ty1 = TIN_CY - TIN_D / 2, TIN_CY + TIN_D / 2
tz0, tz1 = TIN_Z0, TIN_Z0 + TIN_H
tin_parts = [
    box("tb_bot", (tx0, ty0, tz0), (tx1, ty1, tz0 + TIN_T + 0.001), M_TIN, 0.002),
    box("tb_f", (tx0, ty0, tz0), (tx1, ty0 + TIN_T, tz1), M_TIN, 0.002),
    box("tb_b", (tx0, ty1 - TIN_T, tz0), (tx1, ty1, tz1), M_TIN, 0.002),
    box("tb_l", (tx0, ty0, tz0), (tx0 + TIN_T, ty1, tz1), M_TIN, 0.002),
    box("tb_r", (tx1 - TIN_T, ty0, tz0), (tx1, ty1, tz1), M_TIN, 0.002),
]

# Tin lid (independent object, origin at back-edge hinge (TIN_CX, ty1, tz1), opened 100 deg backward)
lw, ld, lh, lip = TIN_W + 0.006, TIN_D + 0.006, 0.009, 0.009
lid_parts = [
    box("tl_top", (-lw / 2, -ld + 0.003, 0.0), (lw / 2, 0.003, lh), M_TIN, 0.002),
    box("tl_f", (-lw / 2, -ld + 0.003, -lip), (lw / 2, -ld + 0.008, 0.002), M_TIN, 0.0015),
    box("tl_b", (-lw / 2, -0.002, -lip), (lw / 2, 0.003, 0.002), M_TIN, 0.0015),
    box("tl_l", (-lw / 2, -ld + 0.003, -lip), (-lw / 2 + 0.005, 0.003, 0.002), M_TIN, 0.0015),
    box("tl_r", (lw / 2 - 0.005, -ld + 0.003, -lip), (lw / 2, 0.003, 0.002), M_TIN, 0.0015),
]

apply_all()
join("curtain_rod", [rod, fin_l, fin_r, brk_l, brk_r])
join("tin_box", tin_parts)
tin_lid = join("tin_lid", lid_parts)
tin_lid.location = Vector((TIN_CX, ty1, tz1))
tin_lid.rotation_euler = (-math.radians(100), 0.0, 0.0)

# Small brass key inside tin_box
def build_key_small(loc, rotz_deg=26.0):
    parts = []
    # Bow (ring)
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.010, minor_radius=0.0022, major_segments=20, minor_segments=10,
        location=(-0.022, 0.0, 0.0)
    )
    bow = bpy.context.active_object
    bow.name = "key_bow"
    bow.scale = (1.15, 0.90, 0.65)
    bpy.ops.object.select_all(action="DESELECT")
    bow.select_set(True)
    bpy.context.view_layer.objects.active = bow
    bpy.ops.object.transform_apply(scale=True)
    bow.data.materials.append(M_BRASS)
    parts.append(bow)
    # Shaft
    shaft = cylinder_obj("key_shaft", 0.0020, 0.044, (0.008, 0.0, 0.0), (0, math.pi / 2, 0), 14, M_BRASS)
    bake_xform(shaft)
    parts.append(shaft)
    # Collar
    col = cylinder_obj("key_collar", 0.0034, 0.004, (-0.008, 0.0, 0.0), (0, math.pi / 2, 0), 14, M_BRASS)
    bake_xform(col)
    parts.append(col)
    # Two bit teeth
    t1 = box("key_t1", (0.017, -0.009, -0.0014), (0.021, 0.0, 0.0014), M_BRASS, 0.0004)
    t2 = box("key_t2", (0.024, -0.011, -0.0014), (0.029, 0.0, 0.0014), M_BRASS, 0.0004)
    apply_all()
    parts.extend([t1, t2])
    k = join("key_small", parts)
    k.location = Vector(loc)
    k.rotation_euler.z = math.radians(rotz_deg)
    return k

build_key_small((TIN_CX + 0.008, TIN_CY - 0.004, tz0 + TIN_T + 0.0038), 26.0)

# ---------------------------------------------------------------- 2. GLB generator helper (cached in src/glb/)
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

# ---------------------------------------------------------------- 3. Bed (bed.glb -> x 0.0..2.0, y 1.4..2.9, head at right wall)
_bed_glb = os.path.join(GLB, "bed.glb")
_bed_py = os.path.join(BLENDER_TOOLS, "bed.py")
if os.path.exists(_bed_glb) and os.path.exists(_bed_py) and os.path.getmtime(_bed_py) > os.path.getmtime(_bed_glb):
    os.remove(_bed_glb)
bed_objs = import_glb("bed")
bed_by_name = {}
for o in bed_objs:
    if o.type == "MESH":
        bake_xform(o)
        # Strip any Blender .001 suffix just in case
        base_nm = o.name.split(".")[0]
        o.name = base_nm
        bed_by_name[base_nm] = o
    else:
        bpy.data.objects.remove(o)

b_frame = bed_by_name["bed_frame"]
b_mat = bed_by_name["bed_mattress"]
b_duv = bed_by_name["bed_duvet"]
b_p1 = bed_by_name["bed_pillow1"]
b_p2 = bed_by_name["bed_pillow2"]
b_cush = bed_by_name["bed_cushion"]

set_mat(b_frame, M_WOOD_BED)
set_mat(b_mat, M_SHEET)
set_mat(b_duv, M_DUVET)
set_mat(b_p1, M_SHEET)
set_mat(b_p2, M_SHEET)
set_mat(b_cush, M_CUSHION)

# Align frame + mattress + duvet as a rigid assembly; head (+X) against right wall headboard (x = 1.96)
f_mn, f_mx = world_bbox([b_frame])
m_mn, m_mx = world_bbox([b_mat])
bed_s = min(1.94 / max(m_mx.x - m_mn.x, 1e-4), 1.48 / max(m_mx.y - m_mn.y, 1e-4))
pivot = Vector((f_mx.x, (m_mn.y + m_mx.y) / 2.0, f_mn.z))
target_pivot = Vector((1.96, 2.15, 0.0))
M_bed = Matrix.Translation(target_pivot) @ Matrix.Scale(bed_s, 4) @ Matrix.Translation(-pivot)
for o in (b_frame, b_mat, b_duv):
    o.data.transform(M_bed)
    o.data.update()
recalc_normals(b_duv)

m_mn2, m_mx2 = world_bbox([b_mat])
mat_top = m_mx2.z
print(f"[bed] mattress x=({m_mn2.x:.3f}..{m_mx2.x:.3f}) y=({m_mn2.y:.3f}..{m_mx2.y:.3f}) top={mat_top:.3f} scale={bed_s:.3f}", flush=True)

# Wooden headboard flush against right wall behind the bed
hb = box("bed_headboard", (1.96, m_mn2.y - 0.01, 0.22), (1.995, m_mx2.y + 0.01, 1.02), M_WOOD_HEAD, 0.008)
apply_all()

# Place pillows & cushion on top of the mattress at the headboard end (centered at origin in bed.glb)
def place_pillow(o, loc_xy, rot_euler_deg, scale_f, z_sink=0.004):
    o.data.transform(Matrix.Scale(scale_f, 4))
    o.rotation_mode = "XYZ"
    o.rotation_euler = tuple(math.radians(a) for a in rot_euler_deg)
    bpy.context.view_layer.update()
    pmn, pmx = world_bbox([o])
    cx = (pmn.x + pmx.x) / 2.0
    cy = (pmn.y + pmx.y) / 2.0
    o.location = Vector((loc_xy[0] - cx, loc_xy[1] - cy, mat_top - pmn.z - z_sink))
    bake_xform(o)
    recalc_normals(o)

place_pillow(b_p1, (1.71, 1.78), (0.0, -14.0, 4.0), bed_s, 0.004)
place_pillow(b_p2, (1.72, 2.52), (0.0, -16.0, -5.0), bed_s, 0.004)
place_pillow(b_cush, (1.49, 2.15), (0.0, -32.0, 10.0), bed_s, 0.004)

# ---------------------------------------------------------------- 4. Door (door.glb -> front wall y = 4.8, x ~1.10..1.90)
door_objs = import_glb("door")
door_root = bpy.data.objects.new("door_root", None)
link(door_root)
door_meshes = []
for o in door_objs:
    if o.parent is None:
        o.parent = door_root
    if o.type == "MESH":
        o.name = o.name.split(".")[0]
        door_meshes.append(o)
door_root.rotation_euler.z = math.pi  # face -Y into the room
bpy.context.view_layer.update()
d_casing = next(o for o in door_meshes if "casing" in o.name)
d_leaf = next(o for o in door_meshes if "leaf" in o.name)
c_mn, c_mx = world_bbox([d_casing])
# Place right casing edge at x = 1.995, casing back flush with y = 4.80, bottom at z = 0
door_root.location += Vector((1.995 - c_mx.x, Y1 - c_mx.y, -c_mn.z))
bpy.context.view_layer.update()
unparent_keep_all(door_meshes)
for o in list(door_objs):
    if o.type != "MESH" and o.name in bpy.data.objects:
        bpy.data.objects.remove(o)
bpy.data.objects.remove(door_root)
set_mat(d_leaf, M_DOOR)
set_mat(d_casing, M_DOOR_CASING)
lf_mn, lf_mx = world_bbox([d_leaf])
print(f"[door] leaf x=({lf_mn.x:.3f}..{lf_mx.x:.3f}) y=({lf_mn.y:.3f}..{lf_mx.y:.3f}) z=({lf_mn.z:.3f}..{lf_mx.z:.3f})", flush=True)

# Brass door lever handle on the room side (-Y) of door_leaf
dh_parts = [
    box("dh_plate", (lf_mn.x + 0.055, lf_mn.y - 0.008, 0.93), (lf_mn.x + 0.095, lf_mn.y + 0.001, 1.07), M_BRASS, 0.002),
    box("dh_neck", (lf_mn.x + 0.068, lf_mn.y - 0.048, 0.992), (lf_mn.x + 0.082, lf_mn.y - 0.006, 1.008), M_BRASS, 0.002),
    box("dh_lever", (lf_mn.x + 0.068, lf_mn.y - 0.056, 0.991), (lf_mn.x + 0.185, lf_mn.y - 0.042, 1.009), M_BRASS, 0.003),
]
apply_all()
join("door_handle", dh_parts)

# ---------------------------------------------------------------- 5. Wardrobe (wardrobe.glb -> left wall y 3.0..4.2, right door open 50 deg)
wr_objs = import_glb("wardrobe")
wr_root = bpy.data.objects.new("wr_root", None)
link(wr_root)
wr_meshes = {}
for o in wr_objs:
    if o.parent is None:
        o.parent = wr_root
    if o.type == "MESH":
        o.name = o.name.split(".")[0]
        wr_meshes[o.name] = o
wr_root.rotation_euler.z = -math.pi / 2.0  # back against left wall (-X), front facing +X
bpy.context.view_layer.update()
w_body = wr_meshes["wardrobe_body"]
wb_mn, wb_mx = world_bbox([w_body])
wr_root.location += Vector(((X0 + 0.005) - wb_mn.x, 3.00 - wb_mn.y, -wb_mn.z))
bpy.context.view_layer.update()

# Open right door ~50 deg outward into the room
w_dR = wr_meshes["wardrobe_door_R"]
w_dR.rotation_mode = "XYZ"
w_dR.rotation_euler.z -= math.radians(50)
bpy.context.view_layer.update()

# Assign materials & unparent cleanly
for nm, o in wr_meshes.items():
    set_mat(o, M_BRASS if "handle" in nm else M_WOOD_WR)
unparent_keep_all(list(wr_meshes.values()))
for o in list(wr_objs):
    if o.type != "MESH" and o.name in bpy.data.objects:
        bpy.data.objects.remove(o)
bpy.data.objects.remove(wr_root)

wb_mn, wb_mx = world_bbox([w_body])
print(f"[wardrobe] body x=({wb_mn.x:.3f}..{wb_mx.x:.3f}) y=({wb_mn.y:.3f}..{wb_mx.y:.3f}) z=({wb_mn.z:.3f}..{wb_mx.z:.3f})", flush=True)

# Wardrobe missing interior parts: back panel, plinth, top shelf, lower shelf, brass hanging rail
wr_x0, wr_x1 = wb_mn.x, wb_mx.x - 0.03  # carcass interior depth (top overhangs 3 cm at front)
wr_y0, wr_y1 = wb_mn.y + 0.015, wb_mx.y - 0.015
wr_extras = [
    box("wr_back", (wr_x0, wr_y0, 0.06), (wr_x0 + 0.016, wr_y1, 1.97), M_PLY, 0.002),
    box("wr_plinth", (wr_x0 + 0.01, wr_y0 + 0.01, 0.0), (wr_x1 - 0.01, wr_y1 - 0.01, 0.06), M_WOOD_WR_BOX, 0.003),
    box("wr_shelf_top", (wr_x0 + 0.016, wr_y0 + 0.01, 1.62), (wr_x1 - 0.02, wr_y1 - 0.01, 1.645), M_PLY, 0.003),
    box("wr_shelf_low", (wr_x0 + 0.016, wr_y0 + 0.01, 0.36), (wr_x1 - 0.02, wr_y1 - 0.01, 0.385), M_PLY, 0.003),
]
apply_all()
join("wardrobe_interior", wr_extras)
wr_rail_x = (wr_x0 + wr_x1) / 2.0
wr_rail_z = 1.54
cylinder_obj("wardrobe_rail", 0.013, wr_y1 - wr_y0 - 0.02, (wr_rail_x, (wr_y0 + wr_y1) / 2.0, wr_rail_z), (math.pi / 2, 0, 0), 16, M_BRASS)

# Hanging coats inside the half-empty wardrobe (2-3 coats from coat.glb)
try:
    coat_src_objs = import_glb("coat")
    coat_src = next(o for o in coat_src_objs if o.type == "MESH")
    bake_xform(coat_src)
    for o in coat_src_objs:
        if o is not coat_src and o.name in bpy.data.objects:
            bpy.data.objects.remove(o)
    cmn, cmx = world_bbox([coat_src])
    c_w = max(cmx.x - cmn.x, 1e-4)
    c_h = max(cmx.z - cmn.z, 1e-4)
    coat_scale = min(0.36 / c_w, 0.92 / c_h, 0.92)
    coat_specs = [
        ("wardrobe_coat_1", 3.22, 6.0, M_COAT1),
        ("wardrobe_coat_2", 3.40, -5.0, M_COAT2),
        ("wardrobe_coat_3", 3.86, 4.0, M_COAT3),
    ]
    for cname, cy, rotz_deg, cmat in coat_specs:
        me = coat_src.data.copy()
        co = link(bpy.data.objects.new(cname, me))
        co.scale = (coat_scale,) * 3
        co.rotation_euler.z = math.radians(rotz_deg)
        bpy.context.view_layer.update()
        mn_c, mx_c = world_bbox([co])
        # Hang top just under the rail, centered in wardrobe depth
        co.location = Vector((
            wr_rail_x - (mn_c.x + mx_c.x) / 2.0,
            cy - (mn_c.y + mx_c.y) / 2.0,
            (wr_rail_z - 0.015) - mx_c.z,
        ))
        bake_xform(co)
        set_mat(co, cmat)
    bpy.data.objects.remove(coat_src)
except Exception as e:
    print("[coat] skipped:", e, flush=True)

# ---------------------------------------------------------------- 6. Curtains (curtain.glb -> curtain_closed & curtain_open)
cu_objs = import_glb("curtain")
cu_src = next(o for o in cu_objs if o.type == "MESH")
bake_xform(cu_src)
for o in cu_objs:
    if o is not cu_src and o.name in bpy.data.objects:
        bpy.data.objects.remove(o)

# Soft sine folds down every panel (both closed and open states) so they read as hanging cloth,
# not flat cardboard: ~4 cm amplitude, 15 cm period, deepening a little toward the hem.
CURT_WAVE_HEAD_AMP = 0.028
CURT_WAVE_HEM_GAIN = 0.020
CURT_WAVE_PERIOD = 0.15

def make_curtain_panel(src_obj, name, x_a, x_b, y_rod, z_bot, z_top, depth_scale, mirror=False):
    me = src_obj.data.copy()
    o = link(bpy.data.objects.new(name, me))
    us = [-v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    u0, u1 = min(us), max(us)
    z0, z1 = min(zs), max(zs)
    du = max(u1 - u0, 1e-6)
    dz = max(z1 - z0, 1e-6)
    for v in me.vertices:
        tu = (-v.co.y - u0) / du
        tz = (v.co.z - z0) / dz
        nx = (x_b - tu * (x_b - x_a)) if mirror else (x_a + tu * (x_b - x_a))
        # Gather pleats smoothly near the top header so every panel hugs the rod cleanly (no dark gap or rod clipping)
        if tz > 0.88:
            t = (tz - 0.88) / 0.12
            s = t * t * (3.0 - 2.0 * t)
            eff_scale = depth_scale * (1.0 - s) + 0.20 * s
            y_off = 0.020 * s
        else:
            eff_scale = depth_scale
            y_off = 0.0
        ny = y_rod + v.co.x * eff_scale + y_off
        nz = z_bot + tz * (z_top - z_bot)
        amp = CURT_WAVE_HEAD_AMP + CURT_WAVE_HEM_GAIN * (1.0 - tz)
        ny += amp * math.sin(2.0 * math.pi * nx / CURT_WAVE_PERIOD)
        v.co = Vector((nx, ny, nz))
    me.update()
    if mirror:
        me.flip_normals()
    so = o.modifiers.new("sol", "SOLIDIFY")
    so.thickness = 0.0025
    so.offset = 0.0
    so.use_rim = True
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier="sol")
    for p in o.data.polygons:
        p.use_smooth = True
    set_mat(o, M_CURTAIN)
    return o

# Top edge aligns with the top of the r=0.012 brass rod so no dark gap shows along the rod
CURT_TOP = ROD_Z + 0.012
cc_l = make_curtain_panel(cu_src, "cc_l", -1.25, 0.15, ROD_Y, 0.04, CURT_TOP, 1.0, mirror=False)
cc_r = make_curtain_panel(cu_src, "cc_r", 0.45, 0.85, ROD_Y, 0.04, CURT_TOP, 1.0, mirror=True)
join("curtain_closed", [cc_l, cc_r])

co_l = make_curtain_panel(cu_src, "co_l", -1.25, -0.95, ROD_Y, 0.04, CURT_TOP, 1.65, mirror=False)
co_r = make_curtain_panel(cu_src, "co_r", 0.55, 0.85, ROD_Y, 0.04, CURT_TOP, 1.65, mirror=True)
join("curtain_open", [co_l, co_r])
bpy.data.objects.remove(cu_src)

# ---------------------------------------------------------------- 7. Floor lamp (floor_lamp.glb -> front-left corner x -1.68, y 4.48)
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
fl_shift = Vector((-1.68 - (fl_mn.x + fl_mx.x) / 2.0, 4.48 - (fl_mn.y + fl_mx.y) / 2.0, -fl_mn.z))
for o in fl_meshes:
    o.data.transform(Matrix.Translation(fl_shift))
    o.data.update()
    if "base" in o.name:
        set_mat(o, M_BRONZE)
    elif "brass" in o.name:
        set_mat(o, M_BRASS)
    else:
        set_mat(o, M_SHADE)

# ---------------------------------------------------------------- 8. Poly Haven props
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

# 8a. Nightstand (x 1.55..2.0, y 0.90..1.35) + independent 'drawer' (origin at front panel center) + alarm_clock_01
ns_has_drawer = False
ns_root = None
if ph_path("painted_wooden_nightstand"):
    ns_root = ph("painted_wooden_nightstand", (1.77, 1.125, 0.0), rotz=-90.0, scale=1.0,
                 name="nightstand", fit_max=(0.44, 0.45, 0.68), clamp=True)
    ns_ms = descendant_meshes(ns_root)
    dr_cands = [o for o in ns_ms if "drawer" in o.name.lower()]
    if dr_cands:
        # Use the top/first independent drawer mesh from the PH nightstand
        dr = max(dr_cands, key=lambda o: world_bbox([o])[1].z)
        # Flush nightstand right side against right wall
        nmn, nmx = world_bbox(ns_ms)
        ns_root.location.x += (X1 - 0.01) - nmx.x
        bpy.context.view_layer.update()
        bake_xform(dr)
        dr.name = "drawer"
        dmn, dmx = world_bbox([dr])
        # Front face faces -X into the room; set origin at front-panel center
        front_c = Vector((dmn.x, (dmn.y + dmx.y) / 2.0, (dmn.z + dmx.z) / 2.0))
        dr.data.transform(Matrix.Translation(-front_c))
        dr.location = front_c
        ns_has_drawer = True
        print("[nightstand] extracted PH drawer mesh; origin =", tuple(round(v, 3) for v in front_c), flush=True)
    else:
        print("[nightstand] PH model has no separate drawer mesh; building custom wood nightstand + drawer", flush=True)
        for o in [ns_root] + list(ns_root.children_recursive):
            if o.name in bpy.data.objects:
                bpy.data.objects.remove(o)
        ns_root = None

if not ns_has_drawer:
    # Custom bevelled wood nightstand (x 1.56..1.99, y 0.90..1.35, z 0..0.56), front facing -X
    NX0, NX1, NY0, NY1, NH = 1.56, 1.99, 0.90, 1.35, 0.56
    ns_parts = [
        # 4 legs
        box("ns_l0", (NX0 + 0.015, NY0 + 0.015, 0.0), (NX0 + 0.05, NY0 + 0.05, 0.14), M_WOOD_NS, 0.004),
        box("ns_l1", (NX1 - 0.05, NY0 + 0.015, 0.0), (NX1 - 0.015, NY0 + 0.05, 0.14), M_WOOD_NS, 0.004),
        box("ns_l2", (NX0 + 0.015, NY1 - 0.05, 0.0), (NX0 + 0.05, NY1 - 0.015, 0.14), M_WOOD_NS, 0.004),
        box("ns_l3", (NX1 - 0.05, NY1 - 0.05, 0.0), (NX1 - 0.015, NY1 - 0.015, 0.14), M_WOOD_NS, 0.004),
        # Lower shelf, sides, back, mid divider, overhanging top
        box("ns_bot", (NX0 + 0.015, NY0 + 0.015, 0.14), (NX1 - 0.015, NY1 - 0.015, 0.165), M_WOOD_NS, 0.004),
        box("ns_s0", (NX0 + 0.015, NY0 + 0.01, 0.14), (NX1 - 0.01, NY0 + 0.032, NH - 0.025), M_WOOD_NS, 0.003),
        box("ns_s1", (NX0 + 0.015, NY1 - 0.032, 0.14), (NX1 - 0.01, NY1 - 0.01, NH - 0.025), M_WOOD_NS, 0.003),
        box("ns_back", (NX1 - 0.028, NY0 + 0.01, 0.14), (NX1 - 0.01, NY1 - 0.01, NH - 0.025), M_PLY, 0.002),
        box("ns_mid", (NX0 + 0.02, NY0 + 0.03, 0.355), (NX1 - 0.028, NY1 - 0.03, 0.375), M_WOOD_NS, 0.003),
        box("ns_top", (NX0, NY0 - 0.005, NH - 0.025), (NX1, NY1 + 0.005, NH), M_WOOD_NS, 0.006),
    ]
    # Independent drawer (slides out along -X), origin at front panel center
    DR_X0, DR_X1 = NX0 + 0.005, NX1 - 0.04
    DR_Y0, DR_Y1 = NY0 + 0.036, NY1 - 0.036
    DR_Z0, DR_Z1 = 0.380, NH - 0.030
    dr_front_x = DR_X0 + 0.011
    dr_parts = [
        box("dr_front", (DR_X0, NY0 + 0.030, DR_Z0), (DR_X0 + 0.022, NY1 - 0.030, DR_Z1), M_WOOD_NS, 0.004),
        box("dr_bot", (DR_X0 + 0.020, DR_Y0 + 0.005, DR_Z0 + 0.005), (DR_X1, DR_Y1 - 0.005, DR_Z0 + 0.018), M_PLY, 0.002),
        box("dr_l", (DR_X0 + 0.020, DR_Y0, DR_Z0 + 0.005), (DR_X1, DR_Y0 + 0.014, DR_Z1 - 0.012), M_PLY, 0.002),
        box("dr_r", (DR_X0 + 0.020, DR_Y1 - 0.014, DR_Z0 + 0.005), (DR_X1, DR_Y1, DR_Z1 - 0.012), M_PLY, 0.002),
        box("dr_b", (DR_X1 - 0.014, DR_Y0, DR_Z0 + 0.005), (DR_X1, DR_Y1, DR_Z1 - 0.012), M_PLY, 0.002),
    ]
    knob = cylinder_obj("dr_knob", 0.013, 0.022, (DR_X0 - 0.010, (NY0 + NY1) / 2.0, (DR_Z0 + DR_Z1) / 2.0), (0, math.pi / 2, 0), 16, M_BRASS)
    bake_xform(knob)
    dr_parts.append(knob)
    apply_all()
    join("nightstand", ns_parts)
    dr = join("drawer", dr_parts)
    front_c = Vector((dr_front_x, (NY0 + NY1) / 2.0, (DR_Z0 + DR_Z1) / 2.0))
    dr.data.transform(Matrix.Translation(-front_c))
    dr.location = front_c

ns_top = top_at(1.78, 1.12, 1.2)
ph("alarm_clock_01", (1.76, 1.10, ns_top), rotz=-72.0, scale=1.0, name="alarm_clock", fit_max=(0.16, 0.16, 0.18), clamp=True)

# 8b. Desk & Chair against left wall (x -2.0..-1.4, y 1.0..2.2) + desk lamp + books + clutter
desk_root = ph("SchoolDesk_01", (-1.68, 1.60, 0.0), rotz=-90.0, scale=1.0, name="desk", fit_max=(0.60, 1.20, 0.85), clamp=True)
d_ms = descendant_meshes(desk_root)
d_mn, d_mx = world_bbox(d_ms)
# Flush desk left edge cleanly against left wall
desk_root.location.x += (X0 + 0.02) - d_mn.x
bpy.context.view_layer.update()
d_mn, d_mx = world_bbox(d_ms)
desk_cx = (d_mn.x + d_mx.x) / 2.0
desk_cy = (d_mn.y + d_mx.y) / 2.0
dz = top_at(desk_cx, desk_cy, 1.4)
print(f"[desk] x=({d_mn.x:.3f}..{d_mx.x:.3f}) y=({d_mn.y:.3f}..{d_mx.y:.3f}) top={dz:.3f}", flush=True)

ph("WoodenChair_01", (-1.08, 1.66, 0.0), rotz=112.0, scale=1.0, name="chair", fit_max=(0.56, 0.56, 0.96), clamp=True)
ph("desk_lamp_arm_01", (desk_cx - 0.06, d_mn.y + 0.22, dz), rotz=-50.0, scale=0.85, name="desk_lamp", fit_max=(0.45, 0.45, 0.55), clamp=True)
ph("book_encyclopedia_set_01", (desk_cx - 0.08, d_mx.y - 0.22, dz), rotz=-84.0, scale=0.85, name="desk_books", fit_max=(0.35, 0.42, 0.35), clamp=True)
if ph_path("stationery_supplies"):
    ph("stationery_supplies", (desk_cx + 0.06, desk_cy - 0.04, dz), rotz=18.0, scale=0.9, name="desk_stationery", fit_max=(0.25, 0.25, 0.20), clamp=True)
if ph_path("postcard_set_01"):
    ph("postcard_set_01", (desk_cx + 0.08, desk_cy + 0.18, dz), rotz=-14.0, scale=0.9, name="desk_postcards", fit_max=(0.24, 0.24, 0.06), clamp=True)

# 8c. Potted plant near window corner (x ~-1.75, y ~0.40)
ph("potted_plant_01", (-1.74, 0.40, 0.0), rotz=25.0, scale=0.90, name="plant", fit_max=(0.52, 0.52, 1.15), clamp=True)

# 8d. Hanging picture frame on right wall above bed head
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

pic = ph("hanging_picture_frame_01", (1.96, 2.15, 1.32), rotz=-90.0, scale=0.95, name="wall_picture", fit_max=(0.15, 0.72, 0.72), clamp=False)
p_ms = descendant_meshes(pic)
pmn, pmx = world_bbox(p_ms)
# Ensure its thin axis is along X and flush back against right wall x = 1.995
if (pmx.x - pmn.x) > (pmx.y - pmn.y):
    pic.rotation_euler.z = 0.0
    bpy.context.view_layer.update()
    pmn, pmx = world_bbox(p_ms)
pic.location.x += (X1 - 0.005) - pmx.x
bpy.context.view_layer.update()
fix_picture_frame(pic, Vector((-1.0, 0.0, 0.0)))

# 8e. Optional small frame on front shelf (right end, leaving left/center clear for tin_box & sunlight)
if ph_path("standing_picture_frame_01"):
    sf_pic = ph("standing_picture_frame_01", (-0.18, Y1 - 0.11, SH_Z), rotz=-104.0, scale=0.85, name="shelf_frame", fit_max=(0.18, 0.16, 0.24), clamp=True)
    fix_picture_frame(sf_pic, Vector((0.0, -1.0, 0.0)))

# 8f. Cardboard boxes near door (x 0.3..1.0, y 4.0..4.7): 2 stacked + 1 with item peeking out
b1 = ph("cardboard_box_01", (0.48, 4.46, 0.0), rotz=6.0, scale=1.0, name="box_stack_bot", fit_max=(0.42, 0.42, 0.38), clamp=True)
b1_ms = descendant_meshes(b1)
b1_mn, b1_mx = world_bbox(b1_ms)
b1_ctr_z = top_at((b1_mn.x + b1_mx.x) / 2.0, (b1_mn.y + b1_mx.y) / 2.0, b1_mx.z + 0.1)
b1_stack_z = b1_mx.z - 0.03 if b1_ctr_z < b1_mx.z - 0.04 else b1_mx.z

ph("cardboard_box_01", (0.49, 4.45, b1_stack_z), rotz=-14.0, scale=0.82, name="box_stack_top", fit_max=(0.35, 0.35, 0.32), clamp=True)

b3 = ph("cardboard_box_01", (0.80, 4.24, 0.0), rotz=-20.0, scale=0.92, name="box_open", fit_max=(0.38, 0.38, 0.35), clamp=True)
b3_ms = descendant_meshes(b3)
b3_mn, b3_mx = world_bbox(b3_ms)
b3_cx, b3_cy = (b3_mn.x + b3_mx.x) / 2.0, (b3_mn.y + b3_mx.y) / 2.0
b3_ctr_z = top_at(b3_cx, b3_cy, b3_mx.z + 0.1)
peek_z = max(b3_ctr_z, b3_mx.z - 0.11)
# Rolled cloth + tilted books peeking out of the open box top
cloth_roll = cylinder_obj("box_peek_cloth", 0.052, 0.22, (b3_cx - 0.04, b3_cy + 0.02, peek_z + 0.09),
                          (math.radians(28), math.radians(-18), math.radians(22)), 18, M_BOX_CLOTH)
bake_xform(cloth_roll)
b_peek = ph("book_encyclopedia_set_01", (b3_cx + 0.04, b3_cy - 0.02, peek_z + 0.02), rotz=28.0, scale=0.55,
            name="box_peek_books", fit_max=(0.18, 0.18, 0.22), clamp=True)
b_peek.rotation_euler.x = math.radians(16)
bpy.context.view_layer.update()
clamp_root_to_room(b_peek, margin=0.015, z_floor=True)

# 8g. Laundry basket (wicker_basket_01) + cloth laundry (laundry.glb) next to wardrobe (left wall y ~2.62)
bsk = ph("wicker_basket_01", (-1.72, 2.62, 0.0), rotz=-18.0, scale=1.0, name="laundry_basket", fit_max=(0.38, 0.38, 0.42), clamp=True)
bsk_ms = descendant_meshes(bsk)
bk_mn, bk_mx = world_bbox(bsk_ms)
bk_cx, bk_cy = (bk_mn.x + bk_mx.x) / 2.0, (bk_mn.y + bk_mx.y) / 2.0
bk_r = min(bk_mx.x - bk_mn.x, bk_mx.y - bk_mn.y) / 2.0
bk_h = bk_mx.z - bk_mn.z

try:
    ly_objs = import_glb("laundry")
    ly_meshes = []
    for o in ly_objs:
        if o.type == "MESH":
            bake_xform(o)
            o.name = o.name.split(".")[0]
            ly_meshes.append(o)
        else:
            bpy.data.objects.remove(o)
    # In laundry.py, collider basket was centered at Blender (-0.45, -5.30), rim height 0.40, rim radius 0.175
    ly_scale = bk_r / 0.175
    src_rim = Vector((-0.45, -5.30, 0.40))
    dst_rim = Vector((bk_cx, bk_cy, bk_h))
    M_ly = Matrix.Translation(dst_rim) @ Matrix.Scale(ly_scale, 4) @ Matrix.Translation(-src_rim)
    for o in ly_meshes:
        o.data.transform(M_ly)
        o.data.update()
        set_mat(o, M_TOWEL if "towel" in o.name else M_SHIRT)
    # Ensure towel hem never dips below floor
    lmn, lmx = world_bbox(ly_meshes)
    if lmn.z < 0.005:
        for o in ly_meshes:
            o.data.transform(Matrix.Translation((0, 0, 0.005 - lmn.z)))
            o.data.update()
except Exception as e:
    print("[laundry] skipped:", e, flush=True)

apply_all()

# ---------------------------------------------------------------- 9. Final material & glass hygiene
for o in bpy.data.objects:
    if o.type != "MESH":
        continue
    if o.name.startswith("glass_") or "glass" in o.name.lower():
        if o.name == "glass_win":
            o.hide_render = True
        continue
    if not o.data.materials or all(m is None for m in o.data.materials):
        set_mat(o, M_WOOD_NS)

# ---------------------------------------------------------------- 10. Lights and sunset world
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
cr.elements[0].color = (0.45, 0.22, 0.14, 1.0)
cr.elements[1].position = 1.00
cr.elements[1].color = (0.24, 0.18, 0.34, 1.0)
for pos, col in (
    (0.10, (1.00, 0.44, 0.18, 1.0)),  # golden-orange horizon
    (0.32, (0.96, 0.50, 0.40, 1.0)),  # warm peach-pink mid-sky
    (0.68, (0.48, 0.32, 0.44, 1.0)),  # dusky rose-violet upper sky
):
    e = cr.elements.new(pos)
    e.color = col
wlk.new(wtc.outputs["Generated"], wsep.inputs["Vector"])
wlk.new(wsep.outputs["Z"], wmap.inputs["Value"])
wlk.new(wmap.outputs["Result"], wramp.inputs["Fac"])
wlk.new(wramp.outputs["Color"], bg.inputs["Color"])

# Sun light: golden-hour elevation/azimuth from tools/light_recipe.py (shared by every scene).
# 10 deg: open curtains put the sun patch on the shelf tin box (puzzle); the gap sliver crosses the bed edge.
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
link(sun)
sun.data.energy = LR.SUN_ENERGY
sun.data.color = LR.SUN_COLOR
sun.data.angle = LR.SUN_ANGLE
dv = Vector(LR.sun_direction()).normalized()
sun.rotation_euler = (-dv).to_track_quat("Z", "Y").to_euler()

# Window interior area fill light (soft warm-pink light filtering through the curtains)
sf = bpy.data.objects.new("sky_fill", bpy.data.lights.new("sky_fill", "AREA"))
link(sf)
sf.data.energy = LR.SKY_FILL_ENERGY
sf.data.color = LR.SKY_FILL_COLOR
sf.data.shape = "RECTANGLE"
sf.data.size = LR.SKY_FILL_SIZE[0]
sf.data.size_y = LR.SKY_FILL_SIZE[1]
sf.location = (-0.20, 0.25, 1.50)
sf.rotation_euler = (math.pi / 2.0, 0.0, 0.0)  # local -Z points along +Y into the room

bpy.context.view_layer.update()
sun_dir = (sun.matrix_world.to_quaternion() @ Vector((0, 0, -1))).normalized()
t_hit = (4.78 - 0.05) / sun_dir.y
p_hit = Vector((-0.2, 0.05, 1.5)) + sun_dir * t_hit
gap0 = Vector((0.30, 0.05, 1.5))
gap_bed = gap0 + sun_dir * ((gap0.z - 0.60) / -sun_dir.z)
gap_floor = gap0 + sun_dir * (gap0.z / -sun_dir.z)
print(f"[light] sun dir={tuple(round(v, 4) for v in sun_dir)} front-wall hit=({p_hit.x:.3f}, {p_hit.y:.3f}, {p_hit.z:.3f}) "
      f"gap->bed=({gap_bed.x:.3f}, {gap_bed.y:.3f}) gap->floor=({gap_floor.x:.3f}, {gap_floor.y:.3f})", flush=True)

# ---------------------------------------------------------------- 11. Render settings & save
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
SC.view_settings.exposure = 0.8

os.makedirs(os.path.join(SUNSET, "src"), exist_ok=True)
out_blend = os.path.join(SUNSET, "src", "bedroom.blend")
bpy.ops.wm.save_as_mainfile(filepath=out_blend)
print(f"[build_bedroom] saved {out_blend}; objects={len(bpy.data.objects)}", flush=True)

# ---------------------------------------------------------------- 12. Optional 3 preview renders
if PREV:
    os.makedirs(PREV, exist_ok=True)
    # Show open curtains in preview so the sunset beam reaches the front shelf tin_box
    cc = bpy.data.objects.get("curtain_closed")
    if cc:
        cc.hide_render = True
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    link(cam)
    SC.camera = cam
    cam.data.lens = 22
    SC.render.resolution_x, SC.render.resolution_y = 960, 540
    VIEWS = {
        "a_door_to_window": ((1.15, 4.35, 1.50), (-0.30, 0.20, 1.15)),
        "b_bed": ((-1.15, 3.85, 1.45), (1.25, 1.75, 0.72)),
        "c_front_shelf": ((-0.25, 1.50, 1.45), (-0.45, 4.75, 0.98)),
    }
    for nm, (p, t) in VIEWS.items():
        cam.location = p
        cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
        SC.render.filepath = os.path.join(PREV, f"{nm}.png")
        bpy.ops.render.render(write_still=True)
    print(f"[build_bedroom] previews saved to {PREV}", flush=True)
