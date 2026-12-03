"""Round 3 item 4 (chair throw), 2026-12-02: the throw folded over the reading chair's room-side arm, draped by Blender cloth over the
real chair (Poly Haven modern_arm_chair_01, placed exactly as the page places it: x .78, turned 90 deg). Re-runnable, no add-ons.

usage: blender.exe --background --factory-startup --python chairthrow.py -- [out.glb] [report.txt]

Frame: everything is in the page's chair group 'ch' (three.js, chair-local: front +x, the throw's arm at +z), written with
B(): three (x, y, z) = Blender (x, -z, y); the glTF exporter's +Y-up turns it back. The page adds node 'chair_throw' to ch as is.
Its inner edge (4 rows) is pinned: tucked between seat cushion and arm. The sheet starts 2 cm above the old hand-made throw's path (over the arm, hanging outside it), falls 70 frames under gravity onto the
chair mesh (collider), then gets 9 mm thickness outward (the simulated surface is the side touching the chair).
Report: tris, bytes, and the inner surface's distance to the chair (contact)."""
import bpy, bmesh, sys, os, math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..")
OUT = argv[0] if argv else os.path.join(ROOT, "assets", "blender", "chair_throw.glb")
REPORT = argv[1] if len(argv) > 1 else None
LOG = []
def log(*a): s = " ".join(str(x) for x in a); LOG.append(s); print("[ct]", s, flush=True)
B = lambda x, y, z: (x, -z, y)

bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene; SC.render.fps = 24
bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "assets", "polyhaven", "models", "modern_arm_chair_01", "modern_arm_chair_01_1k.gltf"))
M = Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Scale(.78, 4)
chairs = [o for o in SC.objects if o.type == "MESH"]
for o in chairs:
    o.data.transform(M @ o.matrix_world); o.matrix_world = Matrix.Identity(4); o.parent = None
for o in [o for o in SC.objects if o.type != "MESH"]: bpy.data.objects.remove(o)
for o in chairs:
    m = o.modifiers.new("col", "COLLISION"); o.collision.thickness_outer = .001; o.collision.cloth_friction = 40; o.collision.damping = .5

# the old throw's path across the arm (z, y in chair-local three), raised 2 cm; the hang a little outside the arm
PATH = [(.212, .50), (.243, .556), (.287, .584), (.329, .566), (.345, .50), (.352, .39), (.357, .28)]  # ends 11 cm higher than the first run (which slid to y .067, longer than the old .16 hang)
X0, X1, NU, NV = -.19, .09, 28, 60
def path_pt(t):  # arc-length parametrised polyline
    L = [0]
    for a, b in zip(PATH, PATH[1:]): L.append(L[-1] + math.dist(a, b))
    s = t * L[-1]
    for i in range(len(PATH) - 1):
        if s <= L[i + 1] or i == len(PATH) - 2:
            f = (s - L[i]) / (L[i + 1] - L[i]); a, b = PATH[i], PATH[i + 1]; return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, L[-1]
verts, uvs, faces = [], [], []
for j in range(NV + 1):
    v = j / NV; z, y, LEN = path_pt(v); h = max(0, (v - .45) / .55)
    for i in range(NU + 1):
        u = i / NU; x = X0 + (X1 - X0) * u
        z2 = z + .012 * h * h * math.sin(u * 15.7 + 1.2)  # a few soft folds started in the hang; the sim settles them
        verts.append(B(x, y, z2)); uvs.append((u, v))
for j in range(NV):
    for i in range(NU):
        a = j * (NU + 1) + i; faces.append([a, a + 1, a + NU + 2, a + NU + 1])
me = bpy.data.meshes.new("chair_throw"); me.from_pydata(verts, [], faces); me.update()
th = bpy.data.objects.new("chair_throw", me); SC.collection.objects.link(th)
uvl = me.uv_layers.new(name="UVMap")
for p in me.polygons:
    for li in p.loop_indices: uvl.data[li].uv = uvs[me.loops[li].vertex_index]
# normals away from the chair: the top of the arm faces up (Blender +Z)
top = min(range(len(verts)), key=lambda k: -verts[k][2])
bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
nz = sum(p.normal.z * p.area for p in me.polygons if p.center.z > .54)
if nz < 0: me.flip_normals()
# the inner edge is tucked between the seat cushion and the arm (held there by the cushion): its first rows are pinned, the rest drapes
vg = th.vertex_groups.new(name="tuck"); vg.add([j * (NU + 1) + i for j in range(4) for i in range(NU + 1)], 1.0, "REPLACE")
log("sheet", len(verts), "verts", f"{X1 - X0:.2f} x {path_pt(1)[2]:.2f} m")
cl = th.modifiers.new("cloth", "CLOTH"); s = cl.settings
s.quality = 10; s.mass = .3; s.air_damping = 2; s.tension_stiffness = 15; s.compression_stiffness = 15; s.shear_stiffness = 5; s.bending_stiffness = .6
s.vertex_group_mass = "tuck"; s.pin_stiffness = 1; s.tension_damping = 5; s.compression_damping = 5; s.bending_damping = .5
cs = cl.collision_settings; cs.collision_quality = 5; cs.distance_min = .002; cs.use_self_collision = False
NF = 70; cl.point_cache.frame_start = 1; cl.point_cache.frame_end = NF
for f in range(1, NF + 1): SC.frame_set(f)
dg = bpy.context.evaluated_depsgraph_get(); nm = bpy.data.meshes.new_from_object(th.evaluated_get(dg), depsgraph=dg)
th.modifiers.clear(); old = th.data; th.data = nm; bpy.data.meshes.remove(old)

# contact: inner surface (the simulated sheet) distance to the chair mesh
bm = bmesh.new()
for o in chairs:
    t = bmesh.new(); t.from_mesh(o.data); t.transform(o.matrix_world); tm = bpy.data.meshes.new("t"); t.to_mesh(tm); t.free(); bm.from_mesh(tm); bpy.data.meshes.remove(tm)
tree = BVHTree.FromBMesh(bm); bm.free()
d = sorted((tree.find_nearest(v.co)[3], v.co.z) for v in th.data.vertices)
ds = [x[0] for x in d]; N = len(ds)
log("inner surface -> chair distance mm p0/p5/p25/p50", [round(ds[int(N * q)] * 1000, 1) for q in (0, .05, .25, .5)],
    "| verts within 4 mm:", sum(x < .004 for x in ds), "of", N)
lo = min(v.co.z for v in th.data.vertices); log("lowest y", round(lo, 3))
so = th.modifiers.new("sol", "SOLIDIFY"); so.thickness = .009; so.offset = 1; so.use_rim = True; so.use_even_offset = False
dg = bpy.context.evaluated_depsgraph_get(); nm = bpy.data.meshes.new_from_object(th.evaluated_get(dg), depsgraph=dg)
th.modifiers.clear(); old = th.data; th.data = nm; bpy.data.meshes.remove(old)
for p in th.data.polygons: p.use_smooth = True
th.data.calc_loop_triangles(); log("chair_throw tris", len(th.data.loop_triangles))
assert min(v.co.z for v in th.data.vertices) > .05, "throw fell to the floor"

bpy.ops.object.select_all(action="DESELECT"); th.select_set(True)
for o in chairs: bpy.data.objects.remove(o)
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_materials="NONE", export_normals=True, export_texcoords=True)
log("file bytes", os.path.getsize(OUT), "|", OUT)
if REPORT: open(REPORT, "w", encoding="utf-8").write("\n".join(LOG) + "\n")
