"""Issue #15 (2026-12-05): the laundry in the woven basket by the wardrobe for round2-threejs.html, cloth-simulated in Blender in a
collider that matches the page's basket (lathe r .15 at the floor -> .17 at y .38, rim tube r .176 / .009 at y .40, centre x -.45, z 5.3).
Re-runnable, factory startup, no add-ons, fixed seeds.

usage: blender.exe --background --factory-startup --python laundry.py -- <out.glb> [report.txt]

Frame: written in the page's (three.js) frame with B(): three (x, y, z) = Blender (x, -z, y); the glTF exporter's +Y-up turns it back.
The page adds every node as is in world frame.

Nodes:
  laundry_towel  a hand towel: inner end on the pile, crosses the rim on the room side and hangs down the outside; 6 mm thick.
  laundry_shirt  a T-shirt-sized sheet dropped in crumpled on top; its corners catch on the rim; 3 mm thick.
Replaces the page's flat cushion lid, the tube 'towel' and the jagged sheet. The pile under them is a hidden dome collider (y .35 at the
centre); the basket is not filled to the bottom.
Report: tris, lowest point, how far out past the rim, contact."""
import bpy, bmesh, sys, os, math, random
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..")
OUT = argv[0] if argv else os.path.join(ROOT, "assets", "blender", "laundry.glb")
REPORT = argv[1] if len(argv) > 1 else None
LOG = []
def log(*a): s = " ".join(str(x) for x in a); LOG.append(s); print("[ly]", s, flush=True)
B = lambda x, y, z: (x, -z, y)

bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene; SC.render.fps = 24
def link(o): SC.collection.objects.link(o); return o
def bake(o):
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
    o.modifiers.clear(); old = o.data; o.data = me; bpy.data.meshes.remove(old); return o
def tris(o): o.data.calc_loop_triangles(); return len(o.data.loop_triangles)
def collider(o, fr=40, th=.003):
    o.modifiers.new("col", "COLLISION"); o.collision.thickness_outer = th; o.collision.cloth_friction = fr; o.collision.damping = .5
def mesh_obj(name, verts, faces, uvs=None):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update(); o = link(bpy.data.objects.new(name, me))
    if uvs:
        uvl = me.uv_layers.new(name="UVMap")
        for p in me.polygons:
            for li in p.loop_indices: uvl.data[li].uv = uvs[me.loops[li].vertex_index]
    return o
def grid_obj(name, nu, nv, f):  # f(u, v) -> three (x, y, z); UV = (u, v)
    verts, uvs, faces = [], [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            u, v = i / nu, j / nv; verts.append(B(*f(u, v))); uvs.append((u, v))
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i; faces.append([a, a + 1, a + nu + 2, a + nu + 1])
    return mesh_obj(name, verts, faces, uvs)
def normals_up(o):
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()
    if sum(p.normal.z * p.area for p in o.data.polygons) < 0: o.data.flip_normals()
def simulate(o, nf, **kw):
    cl = o.modifiers.new("cloth", "CLOTH"); s = cl.settings
    s.quality = kw.get("quality", 10); s.mass = kw.get("mass", .2); s.air_damping = 2
    s.tension_stiffness = s.compression_stiffness = kw.get("stretch", 15); s.shear_stiffness = kw.get("shear", 5); s.bending_stiffness = kw.get("bend", .3)
    s.tension_damping = s.compression_damping = 5; s.bending_damping = .5
    if "pin" in kw: s.vertex_group_mass = kw["pin"]; s.pin_stiffness = 1
    cs = cl.collision_settings; cs.collision_quality = kw.get("cq", 5); cs.distance_min = kw.get("dmin", .002)
    cs.use_self_collision = True; cs.self_distance_min = kw.get("sdist", .003); cs.self_friction = 10
    cl.point_cache.frame_start = 1; cl.point_cache.frame_end = nf
    for f in range(1, nf + 1): SC.frame_set(f)
    bake(o)
def contact(o, target_objs, label):
    bm = bmesh.new()
    for t in target_objs: bm.from_mesh(t.data)
    tree = BVHTree.FromBMesh(bm); bm.free()
    ds = sorted(tree.find_nearest(v.co)[3] for v in o.data.vertices); N = len(ds)
    log(label, "surface -> colliders mm p0/p5/p25/p50", [round(ds[int(N * q)] * 1000, 1) for q in (0, .05, .25, .5)], "| within 4 mm:", sum(x < .004 for x in ds), "of", N)
def solidify(o, t):
    so = o.modifiers.new("sol", "SOLIDIFY"); so.thickness = t; so.offset = 1; so.use_rim = True; so.use_even_offset = False; bake(o)
    for p in o.data.polygons: p.use_smooth = True
def orient(o, want):  # flip each face so its normal agrees with want(centre) (Blender frame): cloth collision treats the back side as inside
    bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update(); bad = [f for f in bm.faces if f.normal.dot(want(f.calc_center_median())) < 0]
    bmesh.ops.reverse_faces(bm, faces=bad); bm.to_mesh(o.data); bm.free(); o.data.update(); return len(bad)
def sstep(x, a, b): t = min(max((x - a) / (b - a), 0), 1); return t * t * (3 - 2 * t)
def bumps(seed, n, amp):
    r = random.Random(seed); bs = [(r.random(), r.random(), r.uniform(.08, .2), r.uniform(-amp, amp)) for _ in range(n)]
    return lambda u, v: sum(h * math.exp(-((u - a) ** 2 + (v - b) ** 2) / (s * s)) for a, b, s, h in bs)

# ---------------------------------------------------------------- colliders (three frame -> B)
BX, BZ = -.45, 5.3
def wall_r(y): return .15 + .02 * min(y, .38) / .38
NS = 48; V, F = [], []
YS = [0, .05, .1, .15, .2, .25, .3, .34, .38, .4]
for k, dr in enumerate((0, .01)):  # inner wall (normals in) and outer wall (normals out), 1 cm apart; the rim torus closes the top
    for j, y in enumerate(YS):
        for i in range(NS):
            a = 2 * math.pi * i / NS; r = wall_r(y) + dr; V.append(B(BX + r * math.cos(a), y, BZ + r * math.sin(a)))
    o0 = k * len(YS) * NS
    for j in range(len(YS) - 1):
        for i in range(NS): F.append([o0 + j * NS + i, o0 + j * NS + (i + 1) % NS, o0 + (j + 1) * NS + (i + 1) % NS, o0 + (j + 1) * NS + i])
V.append(B(BX, .002, BZ)); F += [[len(V) - 1, (i + 1) % NS, i] for i in range(NS)]
basket = mesh_obj("basket", V, F); NIN = len(YS) * NS
AX = Vector(B(BX, 0, BZ))
def bwant(c):
    if c.z < .004: return Vector((0, 0, 1))
    d = Vector((AX.x - c.x, AX.y - c.y, 0)); return d if d.length < wall_r(c.z) + .005 else -d
log("basket faces flipped", orient(basket, bwant)); collider(basket, fr=40)
bpy.ops.mesh.primitive_torus_add(major_radius=.176, minor_radius=.009, major_segments=48, minor_segments=8, location=B(BX, .4, BZ)); rim = bpy.context.active_object; rim.name = "rim"
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True); collider(rim, fr=60)
def dome_y(r): return .35 - .05 * (r / .17) ** 2
V, F = [B(BX, dome_y(0), BZ)], []
RS = [.02 * k for k in range(1, 10)]  # to r .18 (into the wall)
for j, r in enumerate(RS):
    for i in range(NS): a = 2 * math.pi * i / NS; V.append(B(BX + r * math.cos(a), dome_y(r), BZ + r * math.sin(a)))
F += [[0, 1 + i, 1 + (i + 1) % NS] for i in range(NS)]
for j in range(len(RS) - 1):
    for i in range(NS): F.append([1 + j * NS + i, 1 + (j + 1) * NS + i, 1 + (j + 1) * NS + (i + 1) % NS, 1 + j * NS + (i + 1) % NS])
pile = mesh_obj("pile", V, F); orient(pile, lambda c: Vector((0, 0, 1))); collider(pile, fr=80)
bpy.ops.mesh.primitive_plane_add(size=4, location=B(BX, 0, BZ)); floor = bpy.context.active_object; floor.name = "floor"; collider(floor)
COLS = [basket, rim, pile, floor]

out = []; FAIL = False
# ---------------------------------------------------------------- laundry_towel
# 50 x 20 cm, its long axis from just past the centre toward the front-right diagonal (angle A: -z and +x, so it hangs in profile and leaves the weave on show), lying on
# the pile inside, lifted over the rim (r > .158 at y .43) and sticking straight out; gravity folds the outer part down the basket wall.
# The inner 8 cm lies on the pile from the start and is pinned (friction under the shirt in real life).
A = -.75; D = (math.cos(A), math.sin(A)); P = (-math.sin(A), math.cos(A)); rb = bumps(5, 7, .012)
def towel_pt(u, v):
    s, w = -.1 + .5 * u, (v - .5) * .20; x, z = BX + D[0] * s + P[0] * w, BZ + D[1] * s + P[1] * w; r = math.hypot(s, w)
    lo = dome_y(min(r, .17)) + .012 + abs(rb(u, v)) * (1 - sstep(r, .1, .15))
    return x, lo + (.43 - lo) * sstep(r, .11, .158), z
tw = grid_obj("laundry_towel", 34, 14, towel_pt); normals_up(tw)
pin = tw.vertex_groups.new(name="pin")
for vi, v in enumerate(tw.data.vertices):
    x, z = v.co.x, -v.co.y
    if math.hypot(x - BX, z - BZ) < .08: pin.add([vi], 1.0, "REPLACE")
simulate(tw, 90, mass=.25, bend=.5, stretch=20, pin="pin")
sm = tw.modifiers.new("sm", "SMOOTH"); sm.factor = .5; sm.iterations = 2; bake(tw)
contact(tw, COLS, "laundry_towel")
collider(tw, fr=80); COLS.append(tw)

# ---------------------------------------------------------------- laundry_shirt
# 38 x 34 cm (a folded-over T-shirt), turned .6 rad, dropped crumpled from y .48 just off centre: it bunches against
# the wall, covers the pile and the towel's inner end, and its corners catch on the rim.
rs = bumps(11, 9, .03); TH = .6
def shirt_pt(u, v):
    a, b = (u - .5) * .38, (v - .5) * .34; x = BX + .01 + a * math.cos(TH) - b * math.sin(TH); z = BZ + .015 + a * math.sin(TH) + b * math.cos(TH)
    return x, .48 + abs(rs(u, v)), z
sh = grid_obj("laundry_shirt", 28, 25, shirt_pt); normals_up(sh)
simulate(sh, 110, mass=.15, bend=.15, stretch=15)
sm = sh.modifiers.new("sm", "SMOOTH"); sm.factor = .5; sm.iterations = 2; bake(sh)
contact(sh, COLS, "laundry_shirt")

# ---------------------------------------------------------------- checks, thickness, export
for o, t in ((tw, .006), (sh, .003)):
    ys = [v.co.z for v in o.data.vertices]; rr = [math.hypot(v.co.x - BX, -v.co.y - BZ) for v in o.data.vertices]
    inside_low = sum(1 for y, r in zip(ys, rr) if y < .25 and r < .14)  # fell through the pile
    log(o.name, "lowest y", round(min(ys), 3), "highest y", round(max(ys), 3), "max r from axis", round(max(rr), 3), "| fell through the pile:", inside_low)
    FAIL = FAIL or min(ys) < .02 or inside_low > 0
    solidify(o, t); log(o.name, "tris", tris(o)); out.append(o)
if REPORT: open(REPORT, "w", encoding="utf-8").write("\n".join(LOG) + "\n")
assert not FAIL, "a cloth fell through the pile or to the floor (see the report)"
for o in COLS + out: o.modifiers.clear()
bpy.ops.object.select_all(action="DESELECT")
for o in out: o.select_set(True)
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_materials="NONE", export_normals=True, export_texcoords=True, export_animations=False)
log("file bytes", os.path.getsize(OUT), "|", OUT)
if REPORT: open(REPORT, "w", encoding="utf-8").write("\n".join(LOG) + "\n")
