"""Issue #58 (2026-12-07): the canvas tote on the wall peg by the door, cloth-simulated in Blender. Re-runnable, no add-ons, fixed seeds.

usage: blender.exe --background --factory-startup --python tote.py -- [out.glb] [report.txt]

Frame: the page's tote group `tg` (three.js), written with B(): three (x, y, z) = Blender (x, -z, y). The page adds the node to tg, so it
keeps the peg, the tilt and the straps (JS ribbons from the strap roots up to the hook tip at (0, .252, 0)).
  tote_body  a 25 x 34 cm canvas bag hanging empty: simulated as one sheet (its two panels lie against each other), then 1.5 cm thick.
             The strap roots (x +-.07, as the page's ribbons) are pinned 40% in toward the hook, as the converging straps pull them, so the
             mouth gathers there; the rest of the hem is a weak goal (.05), so the outer corners droop. Env TOTE_BEND/RIM/PULL/ST override. COLOR_0 = baked self-occlusion
             (ambient rays against the bag and the wall), used by the page like walkAo: object occlusion, not a light.
Report: tris, pinned count, lowest point, width at three heights, occlusion range."""
import bpy, bmesh, sys, os, math, random
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..")
OUT = argv[0] if argv else os.path.join(ROOT, "assets", "blender", "tote.glb")
REPORT = argv[1] if len(argv) > 1 else None
LOG = []
def log(*a): s = " ".join(str(x) for x in a); LOG.append(s); print("[tote]", s, flush=True)
B = lambda x, y, z: (x, -z, y)
T = lambda v: (v[0], v[2], -v[1])  # Blender -> three

bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene; SC.render.fps = 24
def link(o): SC.collection.objects.link(o); return o
def bake(o):
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
    o.modifiers.clear(); old = o.data; o.data = me; bpy.data.meshes.remove(old); return o
def tris(o): o.data.calc_loop_triangles(); return len(o.data.loop_triangles)
def collider(o, fr=20, th=.003):
    o.modifiers.new("col", "COLLISION"); o.collision.thickness_outer = th; o.collision.cloth_friction = fr; o.collision.damping = .5

# ---------------------------------------------------------------- the bag
W, H, NV = .125, .34, 34
# An empty tote hanging on a peg is two panels lying against each other, so it is simulated as one sheet (no self-collision to blow
# up) and given its depth afterwards. A tube with a sewn or fanned bottom crumpled under self-collision, or held itself as a rigid box.
NX = 26; verts, uvs, faces = [], [], []; rz = random.Random(11)  # +-2 mm out of plane: a perfectly flat sheet never buckles
for j in range(NV + 1):
    for i in range(NX + 1):
        x, y = -W + 2 * W * i / NX, -H * j / NV; verts.append(B(x, y, rz.uniform(-.002, .002))); uvs.append((x + W, -y))
for j in range(NV):
    for i in range(NX):
        a = j * (NX + 1) + i; faces.append([a, a + 1, a + NX + 2, a + NX + 1])
me = bpy.data.meshes.new("tote_body"); me.from_pydata(verts, [], faces); me.update()
body = link(bpy.data.objects.new("tote_body", me))
uvl = me.uv_layers.new(name="UVMap")
for p in me.polygons:
    for li in p.loop_indices: uvl.data[li].uv = uvs[me.loops[li].vertex_index]
bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()

# pin the strap roots: rim vertices within 13 mm of x +-.07, drawn 40% in toward the hook as the converging straps pull them (the drag folds)
pin = body.vertex_groups.new(name="pin"); npin = 0
for v in me.vertices:
    x, y, z = T(v.co)
    if y > -.012 and abs(abs(x) - .07) < .013:
        v.co = Vector(B(x * float(os.environ.get("TOTE_PULL", .6)), y + .006, z)); pin.add([v.index], 1.0, "REPLACE"); npin += 1
    elif y > -.012: pin.add([v.index], float(os.environ.get('TOTE_RIM', .05)), "REPLACE")  # the hemmed mouth: a goal, so it sags but keeps its width
log("pinned", npin)

# ---------------------------------------------------------------- collider: the wall behind
# (a hidden scarf-and-book bundle as a collider pulled the bag into a 2 cm rope in every setting tried, so the bag hangs empty)
WZ = -.142  # the wall in tg's frame (peg rose at world z 5.6; tg sits 12.2 cm + 2 cm in front of it)
bmw = bmesh.new(); bmesh.ops.create_grid(bmw, x_segments=1, y_segments=1, size=.4)
for v in bmw.verts: v.co = Vector(B(v.co.x, v.co.y - .15, WZ))
mw = bpy.data.meshes.new("wall"); bmw.to_mesh(mw); bmw.free(); wall = link(bpy.data.objects.new("wall", mw)); collider(wall)

# ---------------------------------------------------------------- simulate
cl = body.modifiers.new("cloth", "CLOTH"); s = cl.settings
s.quality = 12; s.mass = .12; s.air_damping = 2
s.tension_stiffness = s.compression_stiffness = float(os.environ.get('TOTE_ST', 80)); s.shear_stiffness = 30; s.bending_stiffness = float(os.environ.get('TOTE_BEND', 1))
s.tension_damping = s.compression_damping = 5; s.bending_damping = .5
s.vertex_group_mass = "pin"; s.pin_stiffness = 1
cs = cl.collision_settings; cs.collision_quality = 5; cs.distance_min = .003
cs.use_self_collision = False; cs.self_distance_min = .003; cs.self_friction = 10
NF = 90; cl.point_cache.frame_start = 1; cl.point_cache.frame_end = NF
for f in range(1, NF + 1): SC.frame_set(f)
bake(body)
ys = [T(v.co)[1] for v in body.data.vertices]; log("lowest y", round(min(ys), 4), "highest", round(max(ys), 4))
for yy in (-.05, -.15, -.25):
    xs = [T(v.co)[0] for v in body.data.vertices if abs(T(v.co)[1] - yy) < .01]; log("width at y", yy, round(max(xs) - min(xs), 3) if xs else None)
# ---------------------------------------------------------------- thickness, then baked occlusion in COLOR_0
so = body.modifiers.new("sol", "SOLIDIFY"); so.thickness = .015; so.offset = 0; so.use_rim = True; bake(body)  # the two panels' 1.5 cm
for p in body.data.polygons: p.use_smooth = True
bmo = bmesh.new(); bmo.from_mesh(body.data); bmo.from_mesh(wall.data); occ = BVHTree.FromBMesh(bmo); bmo.free()
body.data.calc_normals_split() if hasattr(body.data, "calc_normals_split") else None
rnd = random.Random(7); NR = 48
dirs = []
while len(dirs) < NR:
    d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    if .05 < d.length <= 1: dirs.append(d.normalized())
col = body.data.color_attributes.new(name="Color", type="FLOAT_COLOR", domain="POINT")
aos = []
for v in body.data.vertices:
    n = v.normal; hit = tot = 0
    for d in dirs:
        c = d.dot(n)
        if c <= .02: continue
        tot += c
        if occ.ray_cast(v.co + n * .002, d, .12)[0] is not None: hit += c
    ao = 1 - .75 * (hit / tot if tot else 0); aos.append(ao); col.data[v.index].color = (ao, ao, ao, 1)
body.data.color_attributes.active_color = col
aos.sort(); log("occlusion p5/p50/p95", [round(aos[int(len(aos) * q)], 3) for q in (.05, .5, .95)])
log("tote_body tris", tris(body))

bpy.data.objects.remove(wall)
bpy.ops.object.select_all(action="DESELECT"); body.select_set(True)
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
kw = dict(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_materials="NONE", export_normals=True, export_texcoords=True)
try: bpy.ops.export_scene.gltf(**kw, export_vertex_color="ACTIVE")
except TypeError: bpy.ops.export_scene.gltf(**kw, export_colors=True)
log("file bytes", os.path.getsize(OUT), "|", OUT)
if REPORT: open(REPORT, "w", encoding="utf-8").write("\n".join(LOG) + "\n")
