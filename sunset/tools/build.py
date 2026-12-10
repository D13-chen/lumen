"""Night attic: build the scene in Blender (architecture by script, props from Poly Haven CC0), light it, save night/src/attic.blend,
and render preview stills (Cycles) for judging the look before the lightmap bake.

usage: blender.exe --background --factory-startup --python night/tools/build.py -- [preview_dir] [samples]

Frame: Blender Z-up, metres. Floor z 0. The attic is x -2.2..2.2 (knee walls 0.9 m), y -3..3 (gable walls), ridge at x 0, z 3.1 (45 deg).
Front gable (y +3) has the window over the desk; the left slope (x < 0) has the skylight the moon shines through onto the bed.
Interactive pieces keep their own objects (names start with 'int_'); glass is 'glass_*' (not baked, the page draws rain on it)."""
import bpy, bmesh, sys, os, math, glob, random
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__)); NIGHT = os.path.dirname(HERE); REPO = os.path.dirname(NIGHT)
PREV = argv[0] if argv else None; SAMPLES = int(argv[1]) if len(argv) > 1 else 96
PH = os.path.join(REPO, "assets", "polyhaven", "models"); TEX = os.path.join(NIGHT, "src", "tex")
W2, L2, KNEE, RIDGE, WALL = 2.2, 3.0, 0.9, 3.1, 0.2
def roof_z(x): return KNEE + (W2 - abs(x))  # inner roof height at x (45 degrees)

bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene; COL = SC.collection
rnd = random.Random(11)

# ---------------------------------------------------------------- materials
def img(path, non_color=False):
    im = bpy.data.images.load(path, check_existing=True)
    if non_color: im.colorspace_settings.name = "Non-Color"
    return im
def pbr(name, tex, scale=1.0, tint=None, rough_mul=1.0, bump=1.0):
    """box-projected image material (Object coordinates): no UVs needed on the architecture"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; Lk = nt.links
    bs = N["Principled BSDF"]; tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale, scale, scale)
    Lk.new(tc.outputs["Object"], mp.inputs["Vector"])
    def tx(kind, nc):
        p = os.path.join(TEX, tex, kind + ".jpg")
        if not os.path.exists(p): return None
        t = N.new("ShaderNodeTexImage"); t.image = img(p, nc); t.projection = "BOX"; t.projection_blend = .25; Lk.new(mp.outputs["Vector"], t.inputs["Vector"]); return t
    d = tx("diff", False)
    if d:
        if tint:
            mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs["Factor"].default_value = 1
            Lk.new(d.outputs["Color"], mx.inputs[6]); mx.inputs[7].default_value = (*tint, 1); Lk.new(mx.outputs[2], bs.inputs["Base Color"])
        else: Lk.new(d.outputs["Color"], bs.inputs["Base Color"])
    elif tint: bs.inputs["Base Color"].default_value = (*tint, 1)
    r = tx("rough", True)
    if r:
        mt = N.new("ShaderNodeMath"); mt.operation = "MULTIPLY"; mt.inputs[1].default_value = rough_mul; Lk.new(r.outputs["Color"], mt.inputs[0]); Lk.new(mt.outputs[0], bs.inputs["Roughness"])
    n = tx("nor", True)
    if n:
        nm = N.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = bump; Lk.new(n.outputs["Color"], nm.inputs["Color"]); Lk.new(nm.outputs["Normal"], bs.inputs["Normal"])
    return m
def flat(name, c, rough=.6, metal=0, emit=None, es=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if emit: b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = es
    return m
M_FLOOR = pbr("floor", "old_wooden_floor_02", .55, (.78, .68, .6), bump=.8)  # the texture is a saturated orange: toned down, or moonlight on it reads yellow
M_PLASTER = pbr("plaster", "plastered_wall_04", .6, (1.0, .97, .9), bump=.6)
M_ROOF = pbr("roofboards", "old_planks_02", .5, (.85, .72, .6), bump=.9)
M_BEAM = pbr("beam", "old_planks_02", .9, (.55, .4, .28), bump=1.0)
M_TRIM = pbr("trim", "old_planks_02", 1.2, (.7, .56, .42))
M_RUG = pbr("rug", "dirty_carpet", .9, (1.0, .82, .7))
M_QUILT = pbr("quilt", "quatrefoil_jacquard_fabric", 1.6, (.42, .2, .2), bump=.5)  # burgundy (the red read pink under AgX)
def imgmat(name, path):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; t = N.new("ShaderNodeTexImage"); t.image = img(path)
    b = N["Principled BSDF"]; m.node_tree.links.new(t.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .9; return m
IMG = os.path.join(NIGHT, "src", "img")
M_MORSE = imgmat("morse", os.path.join(IMG, "morse.png")); M_NOTE = imgmat("note", os.path.join(IMG, "note.png"))
BOOKC = [(.32, .08, .06), (.1, .16, .12), (.08, .1, .2), (.45, .32, .14), (.2, .12, .08), (.5, .45, .36), (.14, .07, .1), (.3, .26, .12), (.06, .06, .06)]
M_BOOKS = [pbr(f"book{i}", "fabric_pattern_07", 3.0, c, rough_mul=.9, bump=.3) for i, c in enumerate(BOOKC)]
M_SHEET = pbr("sheet", "fabric_pattern_07", 2.0, (1.0, .96, .9), bump=.4)
M_FLEECE = pbr("fleece", "knitted_fleece", 1.4, (1.0, .55, .32), bump=.7)
M_IRON = flat("iron", (.03, .03, .03), .45, 1.0)
M_GLASS = flat("glass", (.8, .85, .9), .05)
M_PAPER = flat("paper", (.82, .78, .68), .9)
M_DARK = flat("gap", (.01, .008, .006), .9)

# ---------------------------------------------------------------- geometry helpers
def link(o): COL.objects.link(o); return o
def mesh_obj(name, verts, faces, mat):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update(); o = link(bpy.data.objects.new(name, me))
    if mat: o.data.materials.append(mat)
    return o
def box(name, mn, mx, mat, bev=.006):
    (x0, y0, z0), (x1, y1, z1) = mn, mx
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = mesh_obj(name, v, f, mat)
    if bev > 0: b = o.modifiers.new("bev", "BEVEL"); b.width = bev; b.segments = 2; b.limit_method = "ANGLE"
    return o
def prism(name, pts2d, y0, y1, mat, bev=0):
    """extrude an xz polygon along y"""
    n = len(pts2d); v = [(x, y0, z) for x, z in pts2d] + [(x, y1, z) for x, z in pts2d]
    f = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    o = mesh_obj(name, v, f, mat)
    if bev: b = o.modifiers.new("bev", "BEVEL"); b.width = bev; b.segments = 2; b.limit_method = "ANGLE"
    return o
def wallxz(name, poly, y0, y1, holes, mat):
    """a gable wall (polygon in xz) with rectangular holes, thickness y0..y1, via boolean"""
    o = prism(name, poly, y0, y1, mat)
    for i, (hx0, hz0, hx1, hz1) in enumerate(holes):
        c = box(f"{name}_cut{i}", (hx0, y0 - .1, hz0), (hx1, y1 + .1, hz1), None, 0); c.display_type = "WIRE"
        b = o.modifiers.new(f"hole{i}", "BOOLEAN"); b.object = c; b.operation = "DIFFERENCE"; b.solver = "EXACT"; c.hide_render = True; c.hide_viewport = True
    return o
def apply_all():
    for o in list(COL.objects):
        if o.type != "MESH" or not o.modifiers: continue
        bpy.context.view_layer.objects.active = o
        for m in list(o.modifiers):
            try: bpy.ops.object.modifier_apply(modifier=m.name)
            except Exception as e: print("apply fail", o.name, m.name, e)
    for o in list(COL.objects):
        if o.name.endswith(("_cut0", "_cut1", "_cut2")) or "_cut" in o.name: bpy.data.objects.remove(o)

# ---------------------------------------------------------------- architecture
# floor slab and walls run past the interior so no light leaks at the joints
box("floor", (-W2 - WALL, -L2 - WALL, -.06), (W2 + WALL, L2 + WALL, 0), M_FLOOR, 0)
for s in (1, -1):  # knee walls
    box(f"knee{s}", (s * W2 if s > 0 else -W2 - WALL, -L2, 0), (W2 + WALL if s > 0 else -W2, L2, KNEE + .05), M_PLASTER, 0)
    box(f"base_knee{s}", ((W2 - .02) if s > 0 else -W2, -L2, 0), (W2 if s > 0 else -W2 + .02, L2, .09), M_TRIM, .003) if s > 0 else box(f"base_knee{s}", (-W2, -L2, 0), (-W2 + .02, L2, .09), M_TRIM, .003)
gable = [(-W2 - WALL, -.06), (W2 + WALL, -.06), (W2 + WALL, KNEE - WALL), (0, RIDGE + .3), (-W2 - WALL, KNEE - WALL)]
WIN = (-.45, .95, .45, 2.05)  # front window opening x0, z0, x1, z1
wallxz("gable_front", gable, L2, L2 + WALL, [WIN], M_PLASTER)
wallxz("gable_back", gable, -L2 - WALL, -L2, [], M_PLASTER)
for y, s in ((L2 - .02, 1), (-L2, -1)): box(f"base_gable{s}", (-W2, y, 0), (W2, y + .02, .09), M_TRIM, .003)
# roof slabs: boards on the inside, a skylight hole in the left slope
SKY_Y = (-.86, .26); SKY_S = (.75, 1.75)  # along-slope distance from the knee wall top (inner surface), metres
def slope_pt(s, d, y, off=0):
    """point on slope s (+1 right, -1 left): d metres up the slope from the knee wall top, offset 'off' along the outward normal"""
    k = 1 / math.sqrt(2); x = s * (W2 - d * k) + s * off * k; z = KNEE + d * k + off * k
    return (x, y, z)
SL = math.sqrt(2) * W2  # slope length knee -> ridge
def slab(name, s, d0, d1, y0, y1, mat, th=.18):
    p = [slope_pt(s, d0, y0), slope_pt(s, d1, y0), slope_pt(s, d1, y1), slope_pt(s, d0, y1)]
    q = [slope_pt(s, d0, y0, th), slope_pt(s, d1, y0, th), slope_pt(s, d1, y1, th), slope_pt(s, d0, y1, th)]
    f = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    if s > 0: f = [t[::-1] for t in f]
    return mesh_obj(name, p + q, f, mat)
E = .02
slab("roofR", 1, -.1, SL + .25, -L2 - .25, L2 + .25, M_ROOF)
slab("roofL_lo", -1, -.1, SKY_S[0], -L2 - .25, L2 + .25, M_ROOF)
slab("roofL_hi", -1, SKY_S[1], SL + .25, -L2 - .25, L2 + .25, M_ROOF)
slab("roofL_a", -1, SKY_S[0] - E, SKY_S[1] + E, -L2 - .25, SKY_Y[0], M_ROOF)
slab("roofL_b", -1, SKY_S[0] - E, SKY_S[1] + E, SKY_Y[1], L2 + .25, M_ROOF)
# skylight frame (lining of the hole) and glass
for nm, (d0, d1, y0, y1) in {"skyA": (SKY_S[0] - .06, SKY_S[0], SKY_Y[0], SKY_Y[1]), "skyB": (SKY_S[1], SKY_S[1] + .06, SKY_Y[0], SKY_Y[1]),
                             "skyC": (SKY_S[0], SKY_S[1], SKY_Y[0] - .06, SKY_Y[0]), "skyD": (SKY_S[0], SKY_S[1], SKY_Y[1], SKY_Y[1] + .06)}.items():
    slab(nm, -1, d0, d1, y0, y1, M_TRIM, .22)
slab("glass_sky", -1, SKY_S[0], SKY_S[1], SKY_Y[0], SKY_Y[1], M_GLASS, .008).location.z += .0
bpy.data.objects["glass_sky"].location += Vector((-.09, 0, .09))  # set back in the roof, near its outer face
# rafters, collar ties, ridge beam
RW, RD = .075, .15
for i in range(11):
    y = -L2 + .3 + i * .54
    for s in (1, -1):
        if s < 0 and SKY_Y[0] - .1 < y < SKY_Y[1] + .1: continue  # trimmed round the skylight
        a, b = slope_pt(s, -.05, 0, -RD), slope_pt(s, SL - .05, 0, -RD)
        pts = [(a[0], a[2]), (b[0], b[2]), (slope_pt(s, SL - .05, 0)[0], slope_pt(s, SL - .05, 0)[2]), (slope_pt(s, -.05, 0)[0], slope_pt(s, -.05, 0)[2])]
        prism(f"rafter{i}{'R' if s > 0 else 'L'}", pts if s > 0 else pts[::-1], y - RW / 2, y + RW / 2, M_BEAM, .008)
    if i % 2 == 1:
        zc = 2.32; xc = W2 - (zc - KNEE) + .05
        box(f"collar{i}", (-xc, y - .035, zc - .07), (xc, y + .035, zc + .07), M_BEAM, .008)
box("ridge", (-.09, -L2, RIDGE - .2), (.09, L2, RIDGE + .05), M_BEAM, .01)
for y in (SKY_Y[0] - .06, SKY_Y[1] + .06):  # trimmers either side of the skylight
    a, b = slope_pt(-1, -.05, 0, -RD), slope_pt(-1, SL - .05, 0, -RD); c, d = slope_pt(-1, SL - .05, 0), slope_pt(-1, -.05, 0)
    prism(f"trim{y:.2f}", [(a[0], a[2]), (b[0], b[2]), (c[0], c[2]), (d[0], d[2])][::-1], y - RW / 2, y + RW / 2, M_BEAM, .008)
# front window: reveal, frame, mullions, sill, glass
x0, z0, x1, z1 = WIN; yi, yo = L2, L2 + WALL
for nm, mn, mx in (("rev_l", (x0 - .001, yi, z0), (x0 + .03, yo, z1)), ("rev_r", (x1 - .03, yi, z0), (x1 + .001, yo, z1)), ("rev_t", (x0, yi, z1 - .03), (x1, yo, z1 + .001))):
    box(nm, mn, mx, M_TRIM, .003)
box("sill", (x0 - .08, yi - .07, z0 - .04), (x1 + .08, yo - .05, z0 + .01), M_TRIM, .006)
fy0, fy1 = yo - .11, yo - .05
for nm, mn, mx in (("fr_l", (x0, fy0, z0), (x0 + .05, fy1, z1)), ("fr_r", (x1 - .05, fy0, z0), (x1, fy1, z1)), ("fr_b", (x0, fy0, z0), (x1, fy1, z0 + .05)),
                   ("fr_t", (x0, fy0, z1 - .05), (x1, fy1, z1)), ("mul_v", (-.018, fy0, z0), (.018, fy1, z1)), ("mul_h", (x0, fy0, 1.48), (x1, fy1, 1.52))):
    box(nm, mn, mx, M_TRIM, .004)
box("glass_win", (x0, fy0 + .025, z0), (x1, fy0 + .031, z1), M_GLASS, 0)
# trapdoor: an inset panel in the floor with a dark gap round it, and an iron ring
TD = (-1.05, -2.35, -.35, -1.65)
box("trap_gap", (TD[0] - .015, TD[1] - .015, -.005), (TD[2] + .015, TD[3] + .015, .0005), M_DARK, 0)
box("int_trapdoor", (TD[0], TD[1], -.035), (TD[2], TD[3], .002), M_FLOOR, .004)
bpy.ops.mesh.primitive_torus_add(major_radius=.045, minor_radius=.006, location=((TD[0] + TD[2]) / 2, TD[3] - .1, .006)); ring = bpy.context.object; ring.name = "int_trapring"; ring.data.materials.append(M_IRON)
# rug
box("rug", (-.95, -1.35, 0), (.75, .95, .008), M_RUG, .004)

# ---------------------------------------------------------------- Poly Haven props
def ph(mid, loc, rotz=0, scale=1.0, name=None):
    g = glob.glob(os.path.join(PH, mid, "*.gltf"))[0]
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=g); new = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new(name or mid, None); link(root)
    for o in new:
        if o.parent is None: o.parent = root
    bpy.context.view_layer.update()
    ms = [o for o in new if o.type == "MESH"]
    pts = [o.matrix_world @ Vector(c) for o in ms for c in o.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))); mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    c = (mn + mx) / 2
    for o in new:
        if o.parent is root: o.location -= Vector((c.x, c.y, mn.z))
    root.rotation_euler.z = math.radians(rotz); root.scale = (scale,) * 3; root.location = Vector(loc); bpy.context.view_layer.update()
    root["ph"] = mid; root["meshes"] = [o.name for o in ms]
    return root
def top_at(x, y, z_from=3.0):
    dg = bpy.context.evaluated_depsgraph_get(); hit, p, n, i, o, m = SC.ray_cast(dg, Vector((x, y, z_from)), Vector((0, 0, -1)))
    return p.z if hit else 0.0

ph("WoodenTable_03", (0, L2 - .31, 0), 0, 1.0, "desk")
dz = top_at(0, L2 - .3, 1.5)
ph("vintage_radio_transceiver", (-.33, L2 - .32, dz), 8, .9, "int_radio")
ph("vintage_oil_lamp", (.42, L2 - .26, dz), 0, .85, "int_oillamp")
ph("seadogs_compass", (.12, L2 - .45, dz), -20, 1.0, "compass")
ph("old_bed_frame", (1.38, -.55, 0), 0, 1.0, "bed")
ph("painted_wooden_nightstand", (.62, -1.75, 0), 90, 1.0, "nightstand")
ph("wooden_bookshelf_worn", (0, -L2 + .31, 0), 180, 1.0, "bookshelf")
ph("treasure_chest", (-1.5, -.55, 0), 90, .95, "int_chest")
ph("Rockingchair_01", (-1.15, 1.55, 0), 125, 1.0, "rocker")
ph("wooden_crate_01", (-1.72, -2.3, 0), 90, 1.0, "crate")
ph("vintage_suitcase", (1.82, -2.35, 0), -90, .95, "suitcases")
ph("potted_plant_02", (-1.25, 2.55, 0), 30, .9, "plant")
ph("wooden_lantern_01", (-1.45, .35, 0), 20, .9, "lantern")
ph("wicker_basket_01", (.55, 1.05, 0), -15, 1.0, "basket")
ph("fancy_picture_frame_01", (1.1, L2 - .015, 1.2), 0, .8, "frame")
ns = top_at(.62, -1.75, 1.2); ph("mantel_clock_01", (.6, -1.78, ns), 80, .8, "clock")
ph("pull_chain_light_socket", (.0, .25, RIDGE - .2 - .55), 0, 1.0, "socket")
box("cord", (-.004, .246, RIDGE - .2 - .56 + .16), (.004, .254, RIDGE - .2), M_IRON, 0)
# the shelves: find the boards by casting down inside the bookshelf, then fill them (rows of books with gaps, a leaning one, a lying stack)
SHY = -L2 + .31; shelves = []; zf = 2.2
while zf > .1:
    z = top_at(.0, SHY + .05, zf)
    if z <= .02: break
    shelves.append(z); zf = z - .03
print("shelves", [round(z, 3) for z in shelves])
nb = 0
def book(x, z, w, d, h, y, lean=0.0, lie=False):
    global nb; nb += 1; m = rnd.choice(M_BOOKS)
    if lie: o = box(f"book{nb}", (x, y - d / 2, z), (x + h, y + d / 2, z + w), m, .002)
    else:
        o = box(f"book{nb}", (-w / 2, -d / 2, 0), (w / 2, d / 2, h), m, .002); o.location = (x + w / 2, y, z); o.rotation_euler.y = lean
    return o
gaps = sorted(shelves)
for k, z in enumerate(gaps):
    nxt = gaps[k + 1] if k + 1 < len(gaps) else 2.05
    if nxt - z < .16: continue
    x = -.6 + rnd.uniform(0, .08)
    while x < .58:
        r = rnd.random()
        if r < .07 and x < .45:  # a lying stack
            for j in range(rnd.randint(2, 4)): book(x, z + j * .035, .034, rnd.uniform(.15, .2), rnd.uniform(.18, .24), SHY + .06, lie=True)
            x += .27; continue
        if r < .14: x += rnd.uniform(.06, .16); continue  # a gap
        if r < .2 and k == 1 and x < .2: ph("mantel_clock_01", (x + .16, SHY + .07, z), 180, .7, "clock_shelf"); x += .34; continue
        w, h = rnd.uniform(.022, .05), min(rnd.uniform(.17, .29), nxt - z - .03)
        book(x, z, w, rnd.uniform(.15, .21), h, SHY + .05 + rnd.uniform(-.01, .02)); x += w + .002
        if rnd.random() < .05: book(x + .02, z, .03, .17, h * .9, SHY + .06, lean=-.28); x += .1
# a stack of books on the floor by the rocker
for j in range(5): book(-1.72 + rnd.uniform(-.03, .03), j * .04, .04, rnd.uniform(.17, .22), rnd.uniform(.22, .27), 2.05 + rnd.uniform(-.02, .02), lie=True)

# ---------------------------------------------------------------- mattress, sheet, quilt (cloth), pillow
bz = top_at(1.38, -.55, 1.0)
print("bed spring top", round(bz, 3))
mat_ = box("mattress", (1.38 - .43, -.55 - .93, bz), (1.38 + .43, -.55 + .93, bz + .17), M_SHEET, .05)
sub = mat_.modifiers.new("sub", "SUBSURF"); sub.levels = 2; sub.render_levels = 2
apply_all()
mtop = bz + .17
bpy.ops.mesh.primitive_plane_add(size=1, location=(1.38, -.35, mtop + .12)); q = bpy.context.object; q.name = "quilt"
q.scale = (1.35, 1.55, 1); bpy.ops.object.transform_apply(scale=True)
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.subdivide(number_cuts=48); bpy.ops.object.mode_set(mode="OBJECT")
# a few lumps so it doesn't settle as a perfect sheet
for v in q.data.vertices: v.co.z += .02 * math.sin(v.co.x * 9 + 1.3) * math.sin(v.co.y * 5)
q.data.materials.append(M_QUILT)
mc = mat_.modifiers.new("col", "COLLISION"); mat_.collision.thickness_outer = .006
bedo = bpy.data.objects["bed"]
for o in bedo.children:
    if o.type == "MESH": cc = o.modifiers.new("col", "COLLISION"); o.collision.thickness_outer = .006
cl = q.modifiers.new("cloth", "CLOTH"); s = cl.settings; s.quality = 8; s.mass = .5; s.tension_stiffness = s.compression_stiffness = 20; s.bending_stiffness = 2
cl.collision_settings.distance_min = .006; cl.collision_settings.use_self_collision = True; cl.collision_settings.self_distance_min = .006
cl.point_cache.frame_start = 1; cl.point_cache.frame_end = 50
for f in range(1, 51): SC.frame_set(f)
dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(q.evaluated_get(dg), depsgraph=dg); q.modifiers.clear(); old = q.data; q.data = me; bpy.data.meshes.remove(old)
so = q.modifiers.new("sol", "SOLIDIFY"); so.thickness = .025; so.offset = 1
ss = q.modifiers.new("sub", "SUBSURF"); ss.levels = 1; ss.render_levels = 1
for o in [mat_] + [o for o in bedo.children if o.type == "MESH"]:
    for m in list(o.modifiers):
        if m.type == "COLLISION": o.modifiers.remove(m)
SC.frame_set(1)
# pillow: a squashed rounded box
pl = box("pillow", (1.38 - .3, -1.42, mtop), (1.38 + .3, -1.08, mtop + .13), M_SHEET, .05)
sp = pl.modifiers.new("sub", "SUBSURF"); sp.levels = 3; cs = pl.modifiers.new("cast", "CAST"); cs.factor = .35
# a throw over the rocking chair arm: knitted fleece, folded box
th = box("throw", (-1.3, 1.42, .52), (-.98, 1.72, .575), M_FLEECE, .02); th.rotation_euler = (0, .25, math.radians(35))
st = th.modifiers.new("sub", "SUBSURF"); st.levels = 2
# papers on the desk, the Morse chart pinned beside the window, a note on the chest
def sheet(name, mat, loc, w, h, rot):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc); o = bpy.context.object; o.name = name; o.scale = (w, h, 1); o.rotation_euler = rot
    bpy.ops.object.transform_apply(scale=True); o.data.materials.append(mat); return o
sheet("int_note", M_NOTE, (.03, L2 - .4, dz + .002), .2, .142, (0, 0, .1))                       # grandfather's note on the desk
sheet("int_morsechart", M_MORSE, (-.8, L2 - .006, 1.36), .26, .353, (math.pi / 2, 0, 0))   # pinned left of the window
apply_all()

# ---------------------------------------------------------------- lights and world
w = bpy.data.worlds.new("night"); SC.world = w; w.use_nodes = True; bg = w.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (.018, .03, .07, 1); bg.inputs["Strength"].default_value = 12.0
moon = bpy.data.objects.new("moon", bpy.data.lights.new("moon", "SUN")); link(moon)
moon.data.energy = 3.5; moon.data.color = (.38, .52, 1.0); moon.data.angle = math.radians(1.2)
dv = Vector((.88, .15, -.46)).normalized(); moon.rotation_euler = (-dv).to_track_quat("Z", "Y").to_euler()  # low, through the skylight onto the bed
lamp = bpy.data.objects.new("lamp_light", bpy.data.lights.new("lamp_light", "POINT")); link(lamp)
lamp.data.energy = 40; lamp.data.color = (1.0, .56, .26); lamp.data.shadow_soft_size = .02
lroot = bpy.data.objects["int_oillamp"]; lamp.location = lroot.location + Vector((0, 0, .42))  # in the flame (the brass font reaches z +.40)
# the oil lamp's glass chimney and the window/skylight glass are not in the bake (light passes); the page draws them
for o in lroot.children:
    if o.type == "MESH" and any(k in o.name.lower() for k in ("glass", "chimney")): o.name = "glass_chimney"; o.hide_render = True
for o in bpy.data.objects:
    if o.name.startswith("glass_"): o.hide_render = True

# ---------------------------------------------------------------- render settings
SC.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "CUDA"; pr.get_devices()
for d in pr.devices: d.use = d.type == "CUDA"
SC.cycles.device = "GPU"; SC.cycles.samples = SAMPLES; SC.cycles.use_denoising = True; SC.cycles.max_bounces = 6
SC.view_settings.view_transform = "AgX"; SC.view_settings.look = "AgX - Medium High Contrast"; SC.view_settings.exposure = 2.5
os.makedirs(os.path.join(NIGHT, "src"), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(NIGHT, "src", "attic.blend"))
print("saved blend; objects", len(bpy.data.objects))

if PREV:
    os.makedirs(PREV, exist_ok=True)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); link(cam); SC.camera = cam; cam.data.lens = 22
    SC.render.resolution_x, SC.render.resolution_y = 960, 540
    VIEWS = {"a_back_to_window": ((.3, -2.2, 1.55), (0, 3, 1.2)), "b_desk_to_bed": ((-.4, 2.0, 1.55), (.9, -1.2, .6)),
             "c_bed_moon": ((-.7, 1.0, 1.6), (1.3, -.8, .5)), "d_chest": ((.4, .6, 1.55), (-1.5, -.7, .4))}
    for state, le in (("off", 0), ("on", 40)):
        lamp.data.energy = le
        for nm, (p, t) in VIEWS.items():
            cam.location = p; cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
            SC.render.filepath = os.path.join(PREV, f"{nm}_{state}.png"); bpy.ops.render.render(write_still=True)
    print("previews done")
