"""Grandfather's workroom under the attic (code name "cellar", issue #104): build the grey-box room in Blender
(architecture by script, props from Poly Haven CC0), light it, save night/src/cellar.blend, optionally render preview stills.

usage: blender.exe --background --factory-startup --python night/tools/build_cellar.py -- [preview_dir] [samples]

Frame: Blender Z-up, metres, floor z 0. Room x -1.9..1.9, y -2.4..2.4, ceiling z 2.45 (plaster walls, plank floor, joists).
The ceiling hatch (from the attic) is at the back-left, x -1.5..-0.8, y -2.2..-1.5, with a ladder up through it; warm light
from the attic lamp falls through it. A high window in the front wall (y +2.4) lets in the cold rainy-night light.
Both are the "moon" layer (lights 'moon' + 'moon_hatch' + sky); the candle on the desk is 'lamp_light' (lamp layer).
Dynamic objects (exported on their own by bake.py): cab_door (origin on its hinge), clock_hour, clock_min (origin at the dial
centre, both pointing at 12 with zero rotation), int_letter. glass_* is not baked."""
import bpy, bmesh, sys, os, math, glob
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__)); NIGHT = os.path.dirname(HERE); REPO = os.path.dirname(NIGHT)
PREV = os.path.join(REPO, argv[0]) if argv else None  # relative to the repo (Blender's cwd is not)
SAMPLES = int(argv[1]) if len(argv) > 1 else 64
PH = os.path.join(REPO, "assets", "polyhaven", "models"); TEX = os.path.join(NIGHT, "src", "tex")
W2, L2, H, WALL = 1.9, 2.4, 2.45, 0.2
HATCH = (-1.5, -2.2, -.8, -1.5)  # x0, y0, x1, y1 of the ceiling opening
WIN = (.15, 1.72, .95, 2.2)     # front-wall window x0, z0, x1, z1

bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene; COL = SC.collection

# ---------------------------------------------------------------- materials (same box-projection scheme as build.py, so bake.py can rebuild UV0)
def img(path, non_color=False):
    im = bpy.data.images.load(path, check_existing=True)
    if non_color: im.colorspace_settings.name = "Non-Color"
    return im
def pbr(name, tex, scale=1.0, tint=None, rough_mul=1.0, bump=1.0):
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
def flat(name, c, rough=.6, metal=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    return m
M_FLOOR = pbr("floor", "plank_flooring_04", .55, (.8, .7, .62), bump=.8)
M_PLASTER = pbr("plaster", "plastered_wall_04", .6, (.95, .9, .82), bump=.6)
M_BOARDS = pbr("ceilboards", "old_planks_02", .5, (.8, .68, .56), bump=.9)
M_BEAM = pbr("beam", "old_planks_02", .9, (.5, .37, .26), bump=1.0)
M_TRIM = pbr("trim", "old_planks_02", 1.2, (.7, .56, .42))
M_CAB = pbr("cabinet", "old_planks_02", 1.4, (.55, .4, .3), bump=.7)
M_IRON = flat("iron", (.03, .03, .03), .45, 1.0)
M_HAND = flat("hand", (.02, .018, .015), .5)
M_GLASS = flat("glass", (.8, .85, .9), .05)
M_PAPER = flat("paper", (.85, .8, .7), .9)
M_SHAFT = flat("shaft", (.12, .09, .07), .9)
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
def prism(name, pts2d, y0, y1, mat):
    n = len(pts2d); v = [(x, y0, z) for x, z in pts2d] + [(x, y1, z) for x, z in pts2d]
    f = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return mesh_obj(name, v, f, mat)
def wallxz(name, poly, y0, y1, holes, mat):
    o = prism(name, poly, y0, y1, mat)
    for i, (hx0, hz0, hx1, hz1) in enumerate(holes):
        c = box(f"{name}_cut{i}", (hx0, y0 - .1, hz0), (hx1, y1 + .1, hz1), None, 0)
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
        if "_cut" in o.name: bpy.data.objects.remove(o)
def join(name, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); objs[0].name = name; return objs[0]

# ---------------------------------------------------------------- architecture
box("floor", (-W2 - WALL, -L2 - WALL, -.06), (W2 + WALL, L2 + WALL, 0), M_FLOOR, 0)
for s in (1, -1):  # side walls (x), full length; end walls (y) sit between them
    box(f"wall_x{s}", (W2 if s > 0 else -W2 - WALL, -L2 - WALL, 0), (W2 + WALL if s > 0 else -W2, L2 + WALL, H + .02), M_PLASTER, 0)
    box(f"skirt_x{s}", ((W2 - .02) if s > 0 else -W2, -L2, 0), (W2 if s > 0 else -W2 + .02, L2, .1), M_TRIM, .003)
endwall = [(-W2, -.06), (W2, -.06), (W2, H + .02), (-W2, H + .02)]
wallxz("wall_front", endwall, L2, L2 + WALL, [WIN], M_PLASTER)
wallxz("wall_back", endwall, -L2 - WALL, -L2, [], M_PLASTER)
for y, s in ((L2 - .02, 1), (-L2, -1)): box(f"skirt_y{s}", (-W2, y, 0), (W2, y + .02, .1), M_TRIM, .003)
# ceiling boards (the attic floor seen from below) with the hatch opening; the slab runs into the walls
CT = .12; hx0, hy0, hx1, hy1 = HATCH
X0, X1, Y0, Y1 = -W2 - WALL, W2 + WALL, -L2 - WALL, L2 + WALL
box("ceil_a", (X0, Y0, H), (X1, hy0, H + CT), M_BOARDS, 0)
box("ceil_b", (X0, hy1, H), (X1, Y1, H + CT), M_BOARDS, 0)
box("ceil_c", (X0, hy0, H), (hx0, hy1, H + CT), M_BOARDS, 0)
box("ceil_d", (hx1, hy0, H), (X1, hy1, H + CT), M_BOARDS, 0)
# the shaft above the hatch (closed, so no sky leaks in) - the attic's lamp light is an area light at its top
SH = .75
for nm, mn, mx in (("shaft_w", (hx0 - .06, hy0 - .06, H + CT), (hx0, hy1 + .06, H + SH)), ("shaft_e", (hx1, hy0 - .06, H + CT), (hx1 + .06, hy1 + .06, H + SH)),
                   ("shaft_s", (hx0, hy0 - .06, H + CT), (hx1, hy0, H + SH)), ("shaft_n", (hx0, hy1, H + CT), (hx1, hy1 + .06, H + SH)),
                   ("shaft_top", (hx0 - .06, hy0 - .06, H + SH), (hx1 + .06, hy1 + .06, H + SH + .06))):
    box(nm, mn, mx, M_SHAFT, 0)
# hatch lining (the edge of the opening)
for nm, mn, mx in (("hatch_l", (hx0 - .03, hy0, H - .02), (hx0, hy1, H + CT)), ("hatch_r", (hx1, hy0, H - .02), (hx1 + .03, hy1, H + CT)),
                   ("hatch_f", (hx0 - .03, hy0 - .03, H - .02), (hx1 + .03, hy0, H + CT)), ("hatch_b", (hx0 - .03, hy1, H - .02), (hx1 + .03, hy1 + .03, H + CT))):
    box(nm, mn, mx, M_TRIM, .004)
# joists across the room (along x), trimmed round the hatch; a main beam along y
JW, JD = .09, .16
for i in range(8):
    y = -L2 + .3 + i * .6
    if hy0 - JW < y < hy1 + JW:
        box(f"joist{i}a", (-W2, y - JW / 2, H - JD), (hx0 - .03, y + JW / 2, H), M_BEAM, .008)
        box(f"joist{i}b", (hx1 + .03, y - JW / 2, H - JD), (W2, y + JW / 2, H), M_BEAM, .008)
    else: box(f"joist{i}", (-W2, y - JW / 2, H - JD), (W2, y + JW / 2, H), M_BEAM, .008)
for y in (hy0 - .03 - JW / 2, hy1 + .03 + JW / 2): box(f"trimmer{y:.2f}", (-W2, y - JW / 2, H - JD), (W2, y + JW / 2, H), M_BEAM, .008)
box("beam_main", (.35, -L2, H - JD - .14), (.55, L2, H - JD), M_BEAM, .01)
for y in (-1.0, 1.0): box(f"post{y:.0f}", (.38, y - .08, 0), (.52, y + .08, H - JD - .14), M_BEAM, .01)
# high window: reveal, frame, sill, glass
x0, z0, x1, z1 = WIN; yi, yo = L2, L2 + WALL
for nm, mn, mx in (("rev_l", (x0 - .001, yi, z0), (x0 + .03, yo, z1)), ("rev_r", (x1 - .03, yi, z0), (x1 + .001, yo, z1)), ("rev_t", (x0, yi, z1 - .03), (x1, yo, z1 + .001))):
    box(nm, mn, mx, M_TRIM, .003)
box("sill", (x0 - .06, yi - .06, z0 - .04), (x1 + .06, yo - .05, z0 + .01), M_TRIM, .006)
fy0, fy1 = yo - .11, yo - .05
for nm, mn, mx in (("fr_l", (x0, fy0, z0), (x0 + .045, fy1, z1)), ("fr_r", (x1 - .045, fy0, z0), (x1, fy1, z1)), ("fr_b", (x0, fy0, z0), (x1, fy1, z0 + .045)),
                   ("fr_t", (x0, fy0, z1 - .045), (x1, fy1, z1)), ("mul_v", ((x0 + x1) / 2 - .016, fy0, z0), ((x0 + x1) / 2 + .016, fy1, z1))):
    box(nm, mn, mx, M_TRIM, .004)
box("glass_win", (x0, fy0 + .025, z0), (x1, fy0 + .031, z1), M_GLASS, 0)
# ladder from the floor up through the hatch (rails lean toward -y)
LX = (hx0 + hx1) / 2; LB, LT = -.75, hy0 + .12; LZT = H + .55; RAIL = .045
def rail(name, x):
    a = (LB, 0); b = (LT, LZT); d = Vector((b[0] - a[0], b[1] - a[1])).normalized(); nrm = Vector((-d.y, d.x)) * .07
    pts = [(a[0], a[1]), (b[0], b[1]), (b[0] + nrm.x, b[1] + nrm.y), (a[0] + nrm.x, a[1] + nrm.y)]
    v = [(x - RAIL / 2, y, z) for y, z in pts] + [(x + RAIL / 2, y, z) for y, z in pts]
    f = [(0, 1, 2, 3)[::-1], (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    f = [f[0], f[1]] + [t[::-1] for t in f[2:]]
    return mesh_obj(name, v, f, M_TRIM)
rail("ladder_l", LX - .22); rail("ladder_r", LX + .22)
for k in range(9):
    t = (k + 1) * .28 / LZT; z = t * LZT; y = LB + (LT - LB) * t + .035
    if z > H - .05: break
    box(f"rung{k}", (LX - .22, y - .018, z - .018), (LX + .22, y + .018, z + .018), M_TRIM, .004)

# ---------------------------------------------------------------- cabinet (our own: body + a door on its own, hinged at y min)
CX0, CX1, CY0, CY1, CZ = -W2, -W2 + .46, .35, 1.2, 1.75
TH = .025
parts = [box("cab_back", (CX0, CY0, .08), (CX0 + TH, CY1, CZ), M_CAB, .003), box("cab_side0", (CX0, CY0, 0), (CX1 - .02, CY0 + TH, CZ), M_CAB, .004),
         box("cab_side1", (CX0, CY1 - TH, 0), (CX1 - .02, CY1, CZ), M_CAB, .004), box("cab_top", (CX0, CY0 - .02, CZ), (CX1, CY1 + .02, CZ + .035), M_CAB, .006),
         box("cab_bottom", (CX0, CY0, .08), (CX1 - .02, CY1, .08 + TH), M_CAB, .003), box("cab_plinth", (CX0, CY0, 0), (CX1 - .02, CY1, .08), M_CAB, .004),
         box("cab_shelf", (CX0 + TH, CY0 + TH, .95), (CX1 - .04, CY1 - TH, .95 + TH), M_CAB, .003),
         box("cab_shelf2", (CX0 + TH, CY0 + TH, 1.38), (CX1 - .04, CY1 - TH, 1.38 + TH), M_CAB, .003)]
apply_all()
join("cabinet", parts)
DX0, DX1 = CX1 - .02, CX1 + .005  # door slab (closed) in front of the carcass
door = box("cab_door", (DX0, CY0 + .004, .085), (DX1, CY1 - .004, CZ - .004), M_CAB, .004)
pan = box("cab_panel", (DX1, CY0 + .08, .25), (DX1 + .012, CY1 - .08, CZ - .17), M_CAB, .006)
knob = box("cab_knob", (DX1, CY1 - .07, .95), (DX1 + .035, CY1 - .045, 1.0), M_IRON, .006)
apply_all(); join("cab_door", [door, pan, knob])
hinge = Vector((DX1, CY0 + .004, 0))  # origin on the hinge line (vertical axis at the y-min edge): rotate z to open
door = bpy.data.objects["cab_door"]; door.data.transform(__import__("mathutils").Matrix.Translation(-hinge)); door.location = hinge
# the letter on the middle shelf
bpy.ops.mesh.primitive_plane_add(size=1, location=(CX0 + .22, (CY0 + CY1) / 2, .95 + TH + .003)); lt = bpy.context.object; lt.name = "int_letter"
lt.scale = (.16, .23, 1); lt.rotation_euler.z = .12; bpy.ops.object.transform_apply(scale=True); lt.data.materials.append(M_PAPER)
# wall shelf for the clock (front wall, left of the window)
SHX, SHZ = -.85, 1.38
box("clock_shelf", (SHX - .3, L2 - .2, SHZ - .03), (SHX + .3, L2, SHZ), M_TRIM, .006)
for dx in (-.22, .22): box(f"shelf_bracket{dx:+.1f}", (SHX + dx - .015, L2 - .15, SHZ - .17), (SHX + dx + .015, L2, SHZ - .03), M_TRIM, .004)
apply_all()

# ---------------------------------------------------------------- Poly Haven props
def strip_clock_hands(objs):
    """mantel_clock_01 ships with modelled hands at 3:00 (pointing up and right) - they would sit under our own hands
    and give a false clue. Delete the loose parts that lie on the dial face round its centre (|x| < 3.7 cm, z .086..0.139,
    in front of the face plane y > -0.0483 in the import frame, longer than 2 cm). The centre hub and pin stay."""
    for o in objs:
        if o.name != "mantel_clock_01" or o.type != "MESH": continue
        mw = o.matrix_world; bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table(); seen = set(); kill = []
        for v in bm.verts:
            if v.index in seen: continue
            st = [v]; comp = []; seen.add(v.index)
            while st:
                a = st.pop(); comp.append(a)
                for e in a.link_edges:
                    b = e.other_vert(a)
                    if b.index not in seen: seen.add(b.index); st.append(b)
            cs = [mw @ x.co for x in comp]
            ext = max(max(c.x for c in cs) - min(c.x for c in cs), max(c.z for c in cs) - min(c.z for c in cs))
            if all(abs(c.x) < .037 and .086 < c.z < .139 and -.04835 < c.y < -.046 for c in cs) and ext > .02:  # long thin = a hand; the small hub discs stay
                kill += comp
        print("clock hands: deleting", len(kill), "verts")
        bmesh.ops.delete(bm, geom=kill, context="VERTS"); bm.to_mesh(o.data); bm.free()
def ph(mid, loc, rotz=0, scale=1.0, name=None, post=None):
    g = glob.glob(os.path.join(PH, mid, "*.gltf"))[0]
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=g); new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    if post: post(new)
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
    root["ph"] = mid; root["meshes"] = [o.name for o in ms]; root["off"] = list(-Vector((c.x, c.y, mn.z)))
    return root
def top_at(x, y, z_from=3.0):
    dg = bpy.context.evaluated_depsgraph_get(); hit, p, n, i, o, m = SC.ray_cast(dg, Vector((x, y, z_from)), Vector((0, 0, -1)))
    return p.z if hit else 0.0

DESK = (1.5, .85)
ph("SchoolDesk_01", (DESK[0], DESK[1], 0), 90, 1.0, "desk")
dz = top_at(DESK[0] - .05, DESK[1], 1.5); print("desk top", round(dz, 3))
cs = ph("wooden_candlestick", (DESK[0] - .1, DESK[1] + .35, dz), 0, 1.0, "int_candle")
fr = ph("standing_picture_frame_01", (DESK[0] + .05, DESK[1] - .05, dz), 90 + 25, 1.0, "int_frame")
ph("Camera_01", (DESK[0] - .05, DESK[1] - .38, dz), 70, 1.0, "camera")
ph("WoodenChair_01", (DESK[0] - .55, DESK[1] + .62, 0), -90 - 35, 1.0, "chair")
CLK_S = 1.2
ck = ph("mantel_clock_01", (SHX, L2 - .1, SHZ), 0, CLK_S, "int_clock", post=strip_clock_hands)
ph("wooden_crate_01", (1.35, -1.85, 0), 15, 1.0, "crate")
ph("wicker_basket_02", (-1.45, 1.75, 0), -20, 1.0, "basket")
apply_all()

# clock hands: dial centre in the clock's import frame is (0, -.05, .0915); face points -y. Hands are thin plates in front of the
# face (behind the glass at -.054), origin at the centre, pointing to 12 at rotation 0; clockwise seen from the room = +rotation about Blender y.
off = Vector(ck["off"]); dial = ck.matrix_world @ (Vector((0, -.05, .0915)) + off)
print("dial centre", tuple(round(v, 4) for v in dial))
def hand(name, length, width, tail, dy):
    s = CLK_S; L, W, T = length * s, width * s, tail * s
    v = [(-W / 2, 0, -T), (W / 2, 0, -T), (W * .3, 0, L), (-W * .3, 0, L)]
    v = v + [(x, -.0012, z) for x, _, z in v]
    f = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    o = mesh_obj(name, v, f, M_HAND); o.location = dial + Vector((0, -dy * s, 0)); return o
hand("clock_hour", .026, .006, .006, .0012)
hand("clock_min", .040, .004, .008, .0028)

# ---------------------------------------------------------------- lights and world
w = bpy.data.worlds.new("night"); SC.world = w; w.use_nodes = True; bg = w.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (.018, .03, .07, 1); bg.inputs["Strength"].default_value = 12.0
moon = bpy.data.objects.new("moon", bpy.data.lights.new("moon", "SUN")); link(moon)
moon.data.energy = 12.0; moon.data.color = (.38, .52, 1.0); moon.data.angle = math.radians(1.5)
dv = Vector((-.2, -.62, -.76)).normalized(); moon.rotation_euler = (-dv).to_track_quat("Z", "Y").to_euler()  # down through the high window
hl = bpy.data.objects.new("moon_hatch", bpy.data.lights.new("moon_hatch", "AREA")); link(hl)
hl.data.energy = 250; hl.data.color = (1.0, .62, .32); hl.data.shape = "RECTANGLE"; hl.data.size = hx1 - hx0 - .05; hl.data.size_y = hy1 - hy0 - .05
hl.location = ((hx0 + hx1) / 2, (hy0 + hy1) / 2, H + SH - .02)  # area lights point down (-z) by default
fl = bpy.data.objects.new("moon_fill", bpy.data.lights.new("moon_fill", "AREA")); link(fl)  # soft cold skylight spill from the window (moon layer)
fl.data.energy = 45; fl.data.color = (.45, .58, 1.0); fl.data.shape = "RECTANGLE"; fl.data.size = 1.2; fl.data.size_y = .8
fl.location = (.55, 1.9, 2.0); fl.rotation_euler = (math.radians(-65), 0, 0)  # leans back, aimed down-room
fc = bpy.data.objects.new("moon_cab", bpy.data.lights.new("moon_cab", "AREA")); link(fc)  # lights the cabinet front and its interior when open
fc.data.energy = 40; fc.data.color = (.8, .7, .6); fc.data.shape = "RECTANGLE"; fc.data.size = .9; fc.data.size_y = .9
fc.location = (-.3, .5, 2.3); fc.rotation_euler = (0, math.radians(-50), 0)
lamp = bpy.data.objects.new("lamp_light", bpy.data.lights.new("lamp_light", "POINT")); link(lamp)
lamp.data.energy = 20; lamp.data.color = (1.0, .6, .3); lamp.data.shadow_soft_size = .015
cm = [o for o in bpy.data.objects if o.parent is cs and o.type == "MESH"]
ctop = max((o.matrix_world @ Vector(c)).z for o in cm for c in o.bound_box)
lamp.location = cs.location + Vector((0, 0, ctop - cs.location.z + .025)); print("candle top", round(ctop, 3), "flame", tuple(round(v, 3) for v in lamp.location))
for o in bpy.data.objects:
    if o.type == "MESH" and "glass" in o.name.lower(): o.hide_render = True

# ---------------------------------------------------------------- render settings, save
SC.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "CUDA"; pr.get_devices()
for d in pr.devices: d.use = d.type == "CUDA"
SC.cycles.device = "GPU"; SC.cycles.samples = SAMPLES; SC.cycles.use_denoising = True; SC.cycles.max_bounces = 6
SC.view_settings.view_transform = "AgX"; SC.view_settings.look = "AgX - Medium High Contrast"; SC.view_settings.exposure = 2.5
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(NIGHT, "src", "cellar.blend"))
print("saved blend; objects", len(bpy.data.objects))
for o in bpy.data.objects:
    if o.type == "EMPTY" and "ph" in o: print("PROP", o.name, tuple(round(v, 3) for v in o.location))

if PREV:
    os.makedirs(PREV, exist_ok=True)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); link(cam); SC.camera = cam; cam.data.lens = 22
    SC.render.resolution_x, SC.render.resolution_y = 960, 540
    VIEWS = {"a_start": ((-1.15, -.3, 1.55), (.2, 2.4, 1.1)), "b_desk": ((.35, -.2, 1.6), (1.5, 1.0, .85)),
             "c_clock": ((-.7, 1.5, 1.5), (-.85, 2.4, 1.45)), "d_cabinet": ((.5, .2, 1.5), (-1.9, .8, .9))}
    for state, le in (("off", 0), ("on", lamp.data.energy)):
        lamp.data.energy = le
        for nm, (p, t) in VIEWS.items():
            cam.location = p; cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
            SC.render.filepath = os.path.join(PREV, f"{nm}_{state}.png"); bpy.ops.render.render(write_still=True)
    print("previews done")
