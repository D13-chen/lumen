"""Audit 2026-12-07 item 25: the wool coat on the clothes stand, its body cloth-simulated hanging by its collar loop. Re-runnable, no add-ons,
fixed seeds. Design: docs/設計-大衣Blender-2026-12-07.md

usage: blender.exe --background --factory-startup --python coat.py -- [out.glb] [report.txt]

Frame: the page's coat group `cb` (three.js), written with B(): three (x, y, z) = Blender (x, -z, y). y = 0 at the collar top, the coat
hangs to y -1.0, +z is its front (out along the hook), the stand's pole is behind it at z ~ -.11.
  coat_body  a closed tube (the front buttoned), shoulders and flare as the page's garmentGeo had them, built as worn; only a 3 cm loop at
             the back of the collar is pinned (on the hook's bend), so the shoulders fall in and the body hangs in folds from the hook.
             Collides with the pole, its top ball and the stand's three hooks. Then two flattened sleeves follow the fallen shoulders down
             the sides, the whole is 1 cm thick, and COLOR_0 is its baked self-occlusion (object occlusion, not a light).
  extras.front  the front centre line after the drop: [y, x, z] every 2.5 cm from y -.30 to -.98, for the page's lapels, buttons, pockets.
Env COAT_BEND / COAT_ST / COAT_MASS / COAT_NF override the cloth. Report: tris, pinned, lowest point, pole / hook penetrations, bytes."""
import bpy, bmesh, sys, os, math, random, json
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..")
OUT = argv[0] if argv else os.path.join(ROOT, "assets", "blender", "coat.glb")
REPORT = argv[1] if len(argv) > 1 else None
LOG = []
def log(*a): s = " ".join(str(x) for x in a); LOG.append(s); print("[coat]", s, flush=True)
B = lambda x, y, z: (x, -z, y)
T = lambda v: (v[0], v[2], -v[1])  # Blender -> three
E = lambda k, d: float(os.environ.get(k, d))

bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene; SC.render.fps = 24
def link(o): SC.collection.objects.link(o); return o
def bake(o):
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
    o.modifiers.clear(); old = o.data; o.data = me; bpy.data.meshes.remove(old); return o
def tris(o): o.data.calc_loop_triangles(); return len(o.data.loop_triangles)
def collider(o, th=.004):
    o.modifiers.new("col", "COLLISION"); o.collision.thickness_outer = th; o.collision.cloth_friction = 15; o.collision.damping = .5
def mesh_obj(name, verts, faces, uvs=None):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update(); o = link(bpy.data.objects.new(name, me))
    if uvs:
        uvl = me.uv_layers.new(name="UVMap")
        for p in me.polygons:
            for li in p.loop_indices: uvl.data[li].uv = uvs[me.loops[li].vertex_index]
    return o

# ---------------------------------------------------------------- frame: cb = coG turned -.05 about x; coG at r .11 out along the hook
TILT = .05  # three: P_cb = Rx(+.05) P_coG
def to_cb(x, y, z): c, s = math.cos(TILT), math.sin(TILT); return (x, y * c - z * s, y * s + z * c)
POLE_Z = -.11; Y_OFF = 1.595  # coG sits at world y 1.595

# ---------------------------------------------------------------- the coat body: rings as garmentGeo (no folds), built as worn
L, W, D, FLARE, SH, NECK = 1.0, .2, .085, .2, .16, .045
ZS = E("COAT_ZS", .025)  # hung near the hook's tip, not in its bend: 8 mm off the pole the back started touching it and the whole coat wrapped round it (3 runs)
N, ROWS = 40, 44
verts, uvs, faces = [], [], []
for r in range(ROWS + 1):
    yy = L * r / ROWS
    hw = NECK + (W - NECK) * math.sin(math.pi / 2 * yy / SH) if yy < SH else W * (1 + FLARE * (yy - SH) / (L - SH))
    hd = D * (.55 + .45 * min(1, yy / SH))
    ring = []
    for i in range(N):
        a = i / N * math.pi * 2; ca, sa = math.cos(a), math.sin(a)
        x = hw * math.copysign(abs(ca) ** .5, ca); z = hd * math.copysign(abs(sa) ** .5, sa) + ZS
        ring.append((x, -yy, z))
    per = sum(math.dist((ring[i][0], ring[i][2]), (ring[(i + 1) % N][0], ring[(i + 1) % N][2])) for i in range(N))
    for i, (x, y, z) in enumerate(ring):
        verts.append(B(*to_cb(x, y, z))); uvs.append((per * i / N, yy))
# a seam column: duplicate the first vertex of each ring for the UV wrap would split the cloth, so the u jump stays (one smeared column)
for r in range(ROWS):
    for i in range(N):
        j = (i + 1) % N; faces.append([r * N + i, r * N + j, (r + 1) * N + j, (r + 1) * N + i])
body = mesh_obj("coat_body", verts, faces, uvs)

# pin: the hanging loop, a 3 cm strip at the back of the collar (top ring, -z side, |x| < .03), moved onto the hook's bend
pin = body.vertex_groups.new(name="pin"); npin = 0
HOOK = to_cb(0, .022, .016)  # the loop rests in the hook's bend: r .10-.11 from the pole, y 1.585-1.595 world
for v in body.data.vertices:
    x, y, z = T(v.co)
    if y > -.001 and z < 0 and abs(x) < .03:
        v.co = Vector(B(x * .5 + HOOK[0], HOOK[1], HOOK[2] + (z - ZS + .047) * .3)); pin.add([v.index], 1.0, "REPLACE"); npin += 1
    elif y > -.001: pin.add([v.index], E("COAT_COLLAR", .3), "REPLACE")  # the collar keeps a loose ring (its interfacing), as a weak goal
log("pinned", npin)

# ---------------------------------------------------------------- colliders: the pole and its top ball, the three hooks
cols = []
def cyl(name, r0, r1, y0, y1):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=r0, radius2=r1, depth=y1 - y0)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = link(bpy.data.objects.new(name, me))
    for v in me.vertices:
        x, y, z = v.co.x, v.co.z + (y0 + y1) / 2, v.co.y  # cone along Blender z = three y
        v.co = Vector(B(*to_cb(x, y, z + POLE_Z)))
    collider(o); cols.append(o); return o
cyl("pole", .018, .016, .15 - Y_OFF, 1.75 - Y_OFF)
bmb = bmesh.new(); bmesh.ops.create_uvsphere(bmb, u_segments=12, v_segments=8, radius=.025)
for v in bmb.verts: v.co = Vector(B(*to_cb(v.co.x, v.co.z + 1.76 - Y_OFF, v.co.y + POLE_Z)))
mb = bpy.data.meshes.new("ball"); bmb.to_mesh(mb); bmb.free(); ball = link(bpy.data.objects.new("ball", mb)); collider(ball); cols.append(ball)
HOOKS = []
for deg in (215, -50, 70):
    a = math.radians(deg); da = a - math.radians(215)  # in coG's frame: z along the coat's hook, x = (dz, -dx)
    lz, lx = math.cos(da), -math.sin(da)
    pts = [(lx * r, y - Y_OFF, POLE_Z + lz * r) for r, y in ((0, 1.585), (.05, 1.575), (.10, 1.585), (.125, 1.62), (.13, 1.645))]
    HOOKS.append(pts)
    cu = bpy.data.curves.new(f"hook{deg}", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = .0075; cu.bevel_resolution = 2
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for k, p in enumerate(pts): sp.points[k].co = (*B(*to_cb(*p)), 1)
    ho = link(bpy.data.objects.new(f"hook{deg}", cu)); bpy.context.view_layer.objects.active = ho
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(ho.evaluated_get(dg), depsgraph=dg)
    hm = link(bpy.data.objects.new(f"hookm{deg}", me)); bpy.data.objects.remove(ho); cols.append(hm)
    if deg != 215: collider(hm)  # its own hook runs through the collar: as a collider the cloth started inside it and was dragged into a rope on the pole

# ---------------------------------------------------------------- simulate
if os.environ.get("COAT_NOCOL"):
    for c in cols: c.modifiers.clear()
cl = body.modifiers.new("cloth", "CLOTH"); s = cl.settings
s.quality = 12; s.mass = E("COAT_MASS", .35); s.air_damping = 1.5
s.tension_stiffness = s.compression_stiffness = E("COAT_ST", 40); s.shear_stiffness = 15; s.bending_stiffness = E("COAT_BEND", 15)
s.tension_damping = s.compression_damping = 5; s.bending_damping = .5
s.vertex_group_mass = "pin"; s.pin_stiffness = 1
s.use_internal_springs = True; s.internal_spring_max_length = E("COAT_ISL", .2); s.internal_tension_stiffness = s.internal_compression_stiffness = E("COAT_IS", 2)
cs = cl.collision_settings; cs.collision_quality = 4; cs.distance_min = .004
cs.use_self_collision = True; cs.self_distance_min = .004; cs.self_friction = 5
NF = int(E("COAT_NF", 120)); cl.point_cache.frame_start = 1; cl.point_cache.frame_end = NF
for f in range(1, NF + 1):
    SC.frame_set(f)
    if os.environ.get("COAT_DIAG") and f % 15 == 0:
        dg = bpy.context.evaluated_depsgraph_get(); ev = body.evaluated_get(dg).data; Q = [T(v.co) for v in ev.vertices]
        xs = [q[0] for q in Q]; zs = [q[2] for q in Q]; ys = [q[1] for q in Q]
        log("f", f, "x", round(min(xs), 3), round(max(xs), 3), "z", round(min(zs), 3), round(max(zs), 3), "y", round(min(ys), 3), round(max(ys), 3))
bake(body)
P = [T(v.co) for v in body.data.vertices]
log("lowest y", round(min(p[1] for p in P), 4), "highest", round(max(p[1] for p in P), 4))
for yy in (-.1, -.3, -.6, -.9):
    xs = [p[0] for p in P if abs(p[1] - yy) < .015]; log("width at y", yy, round(max(xs) - min(xs), 3) if xs else None)

# penetrations: body vertices inside the pole (radius .017 about its axis) or within 5 mm of a hook's centre line
def pole_axis_dist(p):
    # undo the tilt: p (cb) -> coG
    c, s_ = math.cos(TILT), math.sin(TILT); y = p[1] * c + p[2] * s_; z = -p[1] * s_ + p[2] * c
    return math.hypot(p[0], z - POLE_Z), y
pen = sum(1 for p in P if (lambda d, y: d < .016 and .15 - Y_OFF < y < 1.75 - Y_OFF)(*pole_axis_dist(p)))
def seg_d(p, a, b):
    a, b, p = Vector(a), Vector(b), Vector(p); ab = b - a; t = max(0, min(1, (p - a).dot(ab) / ab.length_squared)); return (a + ab * t - p).length
hp = 0
for pts in HOOKS:
    q = [to_cb(*p) for p in pts]
    hp += sum(1 for p in P if min(seg_d(p, q[k], q[k + 1]) for k in range(len(q) - 1)) < .005)
log("pole penetrations", pen, "hook penetrations", hp)

# the front centre line (ring index N/4 = +z) for the page
front = []
for r in range(ROWS + 1):
    p = P[r * N + N // 4]
    if -.985 <= p[1] <= -.29: front.append([round(p[1], 4), round(p[0], 4), round(p[2], 4)])
log("front rows", len(front))

# ---------------------------------------------------------------- sleeves: flattened tubes down the fallen sides
def side_at(yy, sg):
    pts = [p for p in P if abs(p[1] - yy) < .02]
    q = max(pts, key=lambda p: sg * p[0]); return q
SN, SR = 14, 18
sv, sf, su = [], [], []
for sg in (1, -1):
    base = len(sv)
    path = []
    for k in range(SR + 1):
        t = k / SR; yy = -.06 - .58 * t; q = side_at(yy, sg)
        path.append((q[0] + sg * (.012 + .004 * t), yy, q[2] + .02 + .015 * math.sin(math.pi * t)))
    for k, c in enumerate(path):
        nx = path[min(k + 1, SR)]; pv = path[max(k - 1, 0)]; tan = Vector((nx[0] - pv[0], nx[1] - pv[1], nx[2] - pv[2])).normalized()
        side = Vector((0, 0, 1)).cross(tan).normalized(); up = tan.cross(side).normalized()  # side ~ x, up ~ z (depth)
        rr = .042 * (1 - .12 * k / SR)
        for i in range(SN):
            a = i / SN * math.pi * 2
            off = side * (math.cos(a) * rr * .55) + up * (math.sin(a) * rr)  # flattened across the body (thin in x, deep in z)
            sv.append(B(c[0] + off.x, c[1] + off.y, c[2] + off.z)); su.append((i / SN * .2, k / SR * .62))
    for k in range(SR):
        for i in range(SN):
            j = (i + 1) % SN; sf.append([base + k * SN + i, base + k * SN + j, base + (k + 1) * SN + j, base + (k + 1) * SN + i])
sleeves = mesh_obj("sleeves", sv, sf, su)
bmS = bmesh.new(); bmS.from_mesh(sleeves.data); bmesh.ops.recalc_face_normals(bmS, faces=bmS.faces); bmS.to_mesh(sleeves.data); bmS.free()
so = sleeves.modifiers.new("sol", "SOLIDIFY"); so.thickness = .006; so.offset = 1; bake(sleeves)

# ---------------------------------------------------------------- thickness, join, occlusion in COLOR_0
bmB = bmesh.new(); bmB.from_mesh(body.data); bmesh.ops.recalc_face_normals(bmB, faces=bmB.faces); bmB.to_mesh(body.data); bmB.free()
so = body.modifiers.new("sol", "SOLIDIFY"); so.thickness = .01; so.offset = -1; so.use_rim = True; bake(body)
bpy.ops.object.select_all(action="DESELECT"); body.select_set(True); sleeves.select_set(True); bpy.context.view_layer.objects.active = body
bpy.ops.object.join()
for p in body.data.polygons: p.use_smooth = True
bmo = bmesh.new(); bmo.from_mesh(body.data)
for c in cols: bmo.from_mesh(c.data)
occ = BVHTree.FromBMesh(bmo); bmo.free()
rnd = random.Random(7); dirs = []
while len(dirs) < 40:
    d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    if .05 < d.length <= 1: dirs.append(d.normalized())
col = body.data.color_attributes.new(name="Color", type="FLOAT_COLOR", domain="POINT"); aos = []
for v in body.data.vertices:
    n = v.normal; hit = tot = 0
    for d in dirs:
        c = d.dot(n)
        if c <= .02: continue
        tot += c
        if occ.ray_cast(v.co + n * .002, d, .15)[0] is not None: hit += c
    ao = 1 - .7 * (hit / tot if tot else 0); aos.append(ao); col.data[v.index].color = (ao, ao, ao, 1)
body.data.color_attributes.active_color = col
aos.sort(); log("occlusion p5/p50/p95", [round(aos[int(len(aos) * q)], 3) for q in (.05, .5, .95)])
log("coat_body tris", tris(body))
body["front"] = json.dumps(front)

for c in cols: bpy.data.objects.remove(c)
bpy.ops.object.select_all(action="DESELECT"); body.select_set(True)
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
kw = dict(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_materials="NONE", export_normals=True, export_texcoords=True, export_extras=True)
try: bpy.ops.export_scene.gltf(**kw, export_vertex_color="ACTIVE")
except TypeError: bpy.ops.export_scene.gltf(**kw, export_colors=True)
log("file bytes", os.path.getsize(OUT), "|", OUT)
if REPORT: open(REPORT, "w", encoding="utf-8").write("\n".join(LOG) + "\n")
