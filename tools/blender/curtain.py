"""Round 3 item 7b (curtains), 2026-12-02: one curtain panel draped by Blender cloth. Re-runnable, no add-ons.

usage: blender.exe --background --factory-startup --python curtain.py -- [out.glb] [report.txt]

The page's curtain is a unit-wide pleated panel in its own frame (three.js: x = depth off the rod line, y .04..2.6 up, z 0..1 across),
used twice (the right one mirrored by a negative z scale) and scaled along z as it opens and closes; the tie-back gathers it at y 1.0 by moving
vertices (curTie). This script keeps that frame and contract and only replaces the shape: the page's pleat formula is the starting sheet, its top
row is pinned (the rings on the rod), and gravity drapes the rest for 60 frames: the pleats relax and widen toward the hem, the hem swings a
little, each fold gets its own irregularity. Colliders: the wall plane (local x -.13; the wall is 14 cm behind the rod line) and the floor.
Written with B(): three (x, y, z) = Blender (x, -z, y); the glTF exporter's +Y-up turns it back. UV as the page's PlaneGeometry: u = z, v = (y - .04) / 2.56.
Report: tris, bytes, the panel's x range (pleat depth) and lowest y."""
import bpy, bmesh, sys, os, math

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = argv[0] if argv else os.path.join(HERE, "..", "..", "assets", "blender", "curtain.glb")
REPORT = argv[1] if len(argv) > 1 else None
LOG = []
def log(*a): s = " ".join(str(x) for x in a); LOG.append(s); print("[cu]", s, flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene; SC.render.fps = 24
B = lambda x, y, z: (x, -z, y)
def link(o): SC.collection.objects.link(o); return o

BEND = float(argv[2]) if len(argv) > 2 and argv[2] else 5
NU, NV = 96, 40  # across (z), down (y): pleats need ~6 columns per fold (16 folds)
verts, uvs, faces, pin = [], [], [], []
for j in range(NV + 1):
    y = .04 + 2.56 * j / NV
    for i in range(NU + 1):
        u = i / NU
        f = u * math.pi * 16 + .55 * math.sin(u * 9.1 + .7) + .25 * math.sin(u * 23 + 2)  # the page's curtainGeo pleats
        a = .028 * (1 + .5 * (1 - y / 2.6)) * (.8 + .35 * math.sin(u * 13.7 + 1.9)); s = math.sin(f)
        x = a * math.copysign(abs(s) ** .8, s) + .008 * math.sin(u * 4.4 + y * .9) * (1 - y / 2.6)
        if j == NV: pin.append(len(verts))
        verts.append(B(x, y, u)); uvs.append((u, (y - .04) / 2.56))
for j in range(NV):
    for i in range(NU):
        a = j * (NU + 1) + i; faces.append([a, a + 1, a + NU + 2, a + NU + 1])
me = bpy.data.meshes.new("curtain"); me.from_pydata(verts, [], faces); me.update()
cu = link(bpy.data.objects.new("curtain", me))
uvl = me.uv_layers.new(name="UVMap")
for p in me.polygons:
    for li in p.loop_indices: uvl.data[li].uv = uvs[me.loops[li].vertex_index]
vg = cu.vertex_groups.new(name="rod"); vg.add(pin, 1.0, "REPLACE")
# The page's pleat formula only gives the rod's gathered top row. The cloth itself starts as a flat sheet of the same fabric (the top row's
# arc length, "fullness"), hanging straight; over frames 1-30 a shape key slides its top row into the gathered pleats (the rings pushed
# along the rod; pinned vertices follow shape keys), then it settles to frame NF: the folds form, run down and open out toward the hem.
top = [verts[NV * (NU + 1) + i] for i in range(NU + 1)]
FULL = sum(math.dist(top[i - 1], top[i]) for i in range(1, NU + 1)); off = (FULL - 1) / 2
flat = [B(0.0, .04 + 2.56 * (k // (NU + 1)) / NV, (k % (NU + 1)) / NU * FULL - off) for k in range(len(verts))]
for k, v in enumerate(me.vertices): v.co = flat[k]
cu.shape_key_add(name="Basis"); g = cu.shape_key_add(name="gather")
for k in range(len(verts)): g.data[k].co = verts[k]
g.value = 0; g.keyframe_insert("value", frame=1); g.value = 1; g.keyframe_insert("value", frame=30)
log("sheet", len(verts), "verts, pinned", len(pin))

def plane(name, loc, rot):
    bpy.ops.mesh.primitive_plane_add(size=6, location=loc, rotation=rot); o = bpy.context.active_object; o.name = name
    o.modifiers.new("col", "COLLISION"); o.collision.thickness_outer = .002; o.collision.cloth_friction = 5; return o
wall = plane("wall", (-.13, 0, 1.3), (0, math.pi / 2, 0)); floor = plane("floor", (0, 0, 0), (0, 0, 0))

cl = cu.modifiers.new("cloth", "CLOTH"); s = cl.settings
s.quality = 8; s.mass = .25; s.air_damping = 3; s.tension_stiffness = 40; s.compression_stiffness = 40; s.shear_stiffness = 10; s.bending_stiffness = BEND
s.vertex_group_mass = "rod"; s.pin_stiffness = 1; s.tension_damping = 10; s.compression_damping = 10; s.bending_damping = 1
cs = cl.collision_settings; cs.collision_quality = 3; cs.distance_min = .003; cs.use_self_collision = False
NF = int(argv[3]) if len(argv) > 3 else 110; cl.point_cache.frame_start = 1; cl.point_cache.frame_end = NF
for f in range(1, NF + 1): SC.frame_set(f)
dg = bpy.context.evaluated_depsgraph_get(); nm = bpy.data.meshes.new_from_object(cu.evaluated_get(dg), depsgraph=dg)
cu.modifiers.clear(); cu.vertex_groups.clear(); cu.shape_key_clear(); old = cu.data; cu.data = nm; bpy.data.meshes.remove(old)
for o in (wall, floor): bpy.data.objects.remove(o)
for p in cu.data.polygons: p.use_smooth = True
# back into the page's unit frame, row by row: each row (vertex order is kept by the sim) is rescaled in z to 0..1, so both edges stay straight
# as in curtainGeo() (the closed pair meets along its full height; a whole-panel rescale left the gathered top 6 cm short at each end) while
# the folds keep their drape: depth, spacing and the way they open toward the hem.
zs0 = [-v.co.y for v in cu.data.vertices]; log("drape z before rescale", round(min(zs0), 4), round(max(zs0), 4))
for j in range(NV + 1):
    row = cu.data.vertices[j * (NU + 1):(j + 1) * (NU + 1)]; z0, z1 = min(-v.co.y for v in row), max(-v.co.y for v in row)
    for v in row: v.co.y = -((-v.co.y - z0) / (z1 - z0))

V = cu.data.vertices
xs = [v.co.x for v in V]; ys = [v.co.z for v in V]; zs = [-v.co.y for v in V]
log("x (pleat depth) min/max", round(min(xs), 4), round(max(xs), 4), "| y min/max", round(min(ys), 4), round(max(ys), 4), "| z min/max", round(min(zs), 4), round(max(zs), 4))
hem = [V[i].co for i in range(NU + 1)]; log("hem y min/max", round(min(c.z for c in hem), 4), round(max(c.z for c in hem), 4))
cu.data.calc_loop_triangles(); log("fullness", round(FULL, 3), "bend", BEND)
for yy in (2.5, 1.8, 1.0, .3, .04):
    row = [v.co for v in V if abs(v.co.z - yy) < .04]
    if row: log("y~", yy, "x range", round(min(c.x for c in row), 3), round(max(c.x for c in row), 3), "z range", round(min(-c.y for c in row), 3), round(max(-c.y for c in row), 3))
log("curtain tris", len(cu.data.loop_triangles))
assert min(ys) > .0 and max(ys) < 2.62 and min(xs) > -.135, "curtain left its frame"

bpy.ops.object.select_all(action="DESELECT"); cu.select_set(True)
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_materials="NONE", export_normals=True, export_texcoords=True)
log("file bytes", os.path.getsize(OUT), "|", OUT)
if REPORT: open(REPORT, "w", encoding="utf-8").write("\n".join(LOG) + "\n")
