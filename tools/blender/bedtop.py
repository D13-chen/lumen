"""Issue #15 (2026-12-05): the cloth on the bed for round2-threejs.html, simulated in Blender on the real bed (assets/blender/bed.glb:
duvet, mattress and frame as colliders). Re-runnable, factory startup, no add-ons, fixed seeds.

usage: blender.exe --background --factory-startup --python bedtop.py -- <out.glb> [report.txt]

Frame: written in the page's (three.js) frame with B(): three (x, y, z) = Blender (x, -z, y); the glTF exporter's +Y-up turns it back.
The page adds every node as is to the bed group (world frame, like bed.glb's frame / mattress / duvet).

Nodes:
  bed_throw    a knit throw tossed over the foot: a rumpled sheet dropped on the duvet, rolls over the foot edge and hangs; 12 mm thick
               (a throw folded in half). Replaces the page's throwGeo (a flat strip with a hand-made roll, read as a plank).
  bed_sweater  (off by default, not shipped: see its section) a sweater dropped on the duvet; BEDTOP_SWEATER=1 builds it.
Report: tris, bytes, and contact (the simulated surface's distance to the duvet)."""
import bpy, bmesh, sys, os, math, random
from mathutils import Vector
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..")
OUT = argv[0] if argv else os.path.join(ROOT, "assets", "blender", "bedtop.glb")
REPORT = argv[1] if len(argv) > 1 else None
LOG = []
def log(*a): s = " ".join(str(x) for x in a); LOG.append(s); print("[bt]", s, flush=True)
B = lambda x, y, z: (x, -z, y)

bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene; SC.render.fps = 24
def link(o): SC.collection.objects.link(o); return o
def bake(o):
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
    o.modifiers.clear(); old = o.data; o.data = me; bpy.data.meshes.remove(old); return o
def tris(o): o.data.calc_loop_triangles(); return len(o.data.loop_triangles)
def decimate(o, target):
    n = tris(o)
    if n > target: m = o.modifiers.new("dec", "DECIMATE"); m.ratio = target / n; bake(o)
    return tris(o)
def collider(o, fr=40, th=.003):
    m = o.modifiers.new("col", "COLLISION"); o.collision.thickness_outer = th; o.collision.cloth_friction = fr; o.collision.damping = .5
def grid_obj(name, nu, nv, f):  # f(u, v) -> three (x, y, z); UV = (u, v)
    verts, uvs, faces = [], [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            u, v = i / nu, j / nv; verts.append(B(*f(u, v))); uvs.append((u, v))
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i; faces.append([a, a + 1, a + nu + 2, a + nu + 1])
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update(); o = link(bpy.data.objects.new(name, me))
    uvl = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        for li in p.loop_indices: uvl.data[li].uv = uvs[me.loops[li].vertex_index]
    return o
def normals_up(o):  # outward = away from the bed: the faces lying on top face up (Blender +Z)
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()
    if sum(p.normal.z * p.area for p in o.data.polygons) < 0: o.data.flip_normals()
def simulate(o, nf, **kw):
    cl = o.modifiers.new("cloth", "CLOTH"); s = cl.settings
    s.quality = kw.get("quality", 10); s.mass = kw.get("mass", .3); s.air_damping = 2
    s.tension_stiffness = s.compression_stiffness = kw.get("stretch", 15); s.shear_stiffness = kw.get("shear", 5); s.bending_stiffness = kw.get("bend", .6)
    s.tension_damping = s.compression_damping = 5; s.bending_damping = .5
    if "pin" in kw: s.vertex_group_mass = kw["pin"]; s.pin_stiffness = 1
    cs = cl.collision_settings; cs.collision_quality = kw.get("cq", 5); cs.distance_min = kw.get("dmin", .002)
    cs.use_self_collision = kw.get("self", False)
    if cs.use_self_collision: cs.self_distance_min = kw.get("sdist", .003); cs.self_friction = 10
    cl.point_cache.frame_start = 1; cl.point_cache.frame_end = nf
    for f in range(1, nf + 1): SC.frame_set(f)
    bake(o)
def contact(o, target_objs, label):
    bm = bmesh.new()
    for t in target_objs:
        b2 = bmesh.new(); b2.from_mesh(t.data); b2.transform(t.matrix_world); tm = bpy.data.meshes.new("t"); b2.to_mesh(tm); b2.free(); bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    tree = BVHTree.FromBMesh(bm); bm.free()
    ds = sorted(tree.find_nearest(o.matrix_world @ v.co)[3] for v in o.data.vertices); N = len(ds)
    log(label, "sim surface -> collider mm p0/p5/p25/p50", [round(ds[int(N * q)] * 1000, 1) for q in (0, .05, .25, .5)], "| within 4 mm:", sum(x < .004 for x in ds), "of", N)
def solidify(o, t, offset=1, vg=None, vf=1.0):
    so = o.modifiers.new("sol", "SOLIDIFY"); so.thickness = t; so.offset = offset; so.use_rim = True; so.use_even_offset = False
    if vg: so.vertex_group = vg; so.thickness_vertex_group = vf
    bake(o)
    for p in o.data.polygons: p.use_smooth = True

# ---------------------------------------------------------------- the bed (colliders)
bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "assets", "blender", "bed.glb"))
bed = {o.name: o for o in SC.objects if o.type == "MESH"}
for o in [o for o in SC.objects if o.type != "MESH"]: bpy.data.objects.remove(o)
for o in bed.values():
    o.data.transform(o.matrix_world); o.matrix_world.identity(); o.parent = None
for n in [n for n in bed if n.startswith("bed_pillow") or n == "bed_cushion"]: bpy.data.objects.remove(bed.pop(n))  # placed by the page, far up the bed
log("colliders", sorted(bed))
for o in bed.values(): collider(o, fr=80)
bpy.ops.mesh.primitive_plane_add(size=6, location=(0, -3.4, 0)); floor = SC.objects[-1] if False else bpy.context.active_object; floor.name = "floor"; collider(floor)
duvet = bed["bed_duvet"]
def duvet_top(x, z):  # highest duvet point under (x, z), three frame
    hit = TREE.ray_cast(Vector(B(x, 2, z)), Vector((0, 0, -1)))
    return hit[0].z if hit[0] else .545
_bm = bmesh.new(); _bm.from_mesh(duvet.data); TREE = BVHTree.FromBMesh(_bm); _bm.free()

out = []
# ---------------------------------------------------------------- bed_throw
# across the foot: the inner edge on the duvet at x ~ .32 (clear of the sweater at x > .40), over the foot edge (x -.07, rounded by the
# duvet's 30 cm overhang) and down. The start shape is a rumpled sheet 4 cm above the duvet: its rest lengths include the rumples, so as it
# settles the extra cloth stays as soft ridges and the hang folds by itself. Slight diagonal inner edge (tossed, not laid square).
rnd = random.Random(15)
Z0, Z1 = 2.70, 4.12; TOPL, R, HANG = .52, .12, .24  # over half its weight on top, so friction holds it (the first try, .40 on top / .48 over the edge, slid off)
BUMPS = [(rnd.uniform(-.05, .3), rnd.uniform(Z0 + .1, Z1 - .1), rnd.uniform(.09, .16), rnd.uniform(.2, .4), rnd.uniform(-.6, .6), rnd.uniform(.012, .026) * rnd.choice((1, 1, -.5)))
         for _ in range(10)]
def sstep(x, a, b): t = min(max((x - a) / (b - a), 0), 1); return t * t * (3 - 2 * t)
def throw_pt(u, v):
    z = Z0 + (Z1 - Z0) * u; S = TOPL + math.pi / 2 * R + HANG; s = v * S
    xi = .36 + .05 * (u - .5) + .015 * math.sin(u * 9 + 1)  # inner edge, slightly diagonal and wavy
    xe = -.02  # where the roll over the foot starts
    if s < TOPL:
        x = xi - s / TOPL * (xi - xe); ss = sstep(s, .08, .2)
        y = duvet_top(min(max(x, -.05), 1.2), min(max(z, 2.66), 4.14)) + .006 + .034 * ss  # the pinned inner strip lies on the duvet
        for bx, bz, bs, bl, ba, bh in BUMPS:
            dx, dz = x - bx, z - bz; uu = dx * math.cos(ba) + dz * math.sin(ba); vv = -dx * math.sin(ba) + dz * math.cos(ba)
            y += ss * bh * math.exp(-(vv * vv) / (bs * bs) - (uu * uu) / (bl * bl))
    elif s < TOPL + math.pi / 2 * R:
        a = (s - TOPL) / R; yc = duvet_top(.0, min(max(z, 2.66), 4.14)) + .04 - R; x = xe - R * math.sin(a); y = yc + R * math.cos(a)
    else:
        k = s - TOPL - math.pi / 2 * R; yc = duvet_top(.0, min(max(z, 2.66), 4.14)) + .04 - R
        x = xe - R - .02 * k / HANG - .012 * math.sin(u * 31 + 2) * k / HANG; y = yc - k
    return x, y, z
NU, NV = 71, 44  # ~2 cm grid: coarse enough for soft folds (a 1.5 cm grid crinkled at the ridges), no decimation needed
thr = grid_obj("bed_throw", NU, NV, throw_pt); normals_up(thr)
# pin the inner 8 cm strip (fading out by 14 cm): it rests on the duvet from the start, so the 40 % over the edge cannot drag the throw off
# (unpinned, it slid 5-8 cm and the hang reached the floor in two tries)
pin = thr.vertex_groups.new(name="pin"); S_ALL = TOPL + math.pi / 2 * R + HANG
for vi in range(len(thr.data.vertices)):
    w = 1 - sstep((vi // (NU + 1)) / NV * S_ALL, .08, .14)
    if w > 0: pin.add([vi], w, "REPLACE")
log("bed_throw sheet verts", len(thr.data.vertices), f"{Z1 - Z0:.2f} x {TOPL + math.pi / 2 * R + HANG:.2f} m")
simulate(thr, 80, mass=.35, bend=4, stretch=40, shear=10, pin="pin", self=True)
contact(thr, [duvet], "bed_throw")
lo = min(v.co.z for v in thr.data.vertices); log("bed_throw lowest y", round(lo, 3)); FAIL = lo <= .12
xs = [v.co.x for v in thr.data.vertices]; log("bed_throw x range", round(min(xs), 3), round(max(xs), 3))
sm = thr.modifiers.new("sm", "SMOOTH"); sm.factor = .5; sm.iterations = 2; bake(thr); log("bed_throw tris sim", tris(thr))
solidify(thr, .012); log("bed_throw tris", tris(thr)); out.append(thr)

# ---------------------------------------------------------------- bed_sweater
# NOT SHIPPED (2026-12-05, issue #15): three structural attempts did not read as a sweater in the page (flat cutout; inflated blob;
# 13 cm crumpled pile with no visible neck or sleeves), so the page keeps its hand-made sweater. Kept for a later attempt:
# BEDTOP_SWEATER=1 builds it (and adds it to the export).
if os.environ.get("BEDTOP_SWEATER"):
    # a sweater pulled off and dropped: collar toward the headboard (x .77), body across the bed, the hem third turned back over the body, the
    # -z sleeve lying across the chest, the +z sleeve hanging over the room-side edge (z 4.27) to y ~.25. Clear of the page's folded-back duvet
    # corner (x > .84 and z > 3.73). Pattern: one flat layer (the garment, in metres): a body with a scooped neck and two tapered sleeves sewn
    # to its sides; the hem and the -z sleeve start folded over (a 1 cm round crease, 2 cm above), so the layers stack and give relief.
    # The knit's thickness is built after the sim as a closed shell (see below).
    collider(thr, fr=80)  # the sweater's hem lies on the throw
    _bm = bmesh.new()
    for o in (duvet, thr): _bm.from_mesh(o.data)
    TOPT = BVHTree.FromBMesh(_bm); _bm.free()
    def top_at(x, z):
        hit = TOPT.ray_cast(Vector(B(x, 2, z)), Vector((0, 0, -1))); return hit[0].z if hit[0] else None
    W, L, SL, SW = .40, .56, .46, .18
    NA, NB, NL, NS = 20, 28, 23, 9  # 2 cm spacing at the body's sides = the sleeve root rows, so they merge
    PHI = {1: .35, -1: .42}  # sleeve angle off square: +z sleeve swung toward the hem, -z sleeve (folded across the chest) toward the hem, so the neck stays in view
    RC, LF = .01, .41  # fold crease radius; the hem fold line (b)
    Xn, ZC, TH = .77, 3.95, .1
    def neck(a): return .065 * math.cos(math.pi * a / .17) ** 2 if abs(a) < .085 else 0
    rs = random.Random(23)
    SBUMPS = [(rs.uniform(-.18, .18), rs.uniform(.05, .4), rs.uniform(.05, .08), rs.uniform(.1, .2), rs.uniform(-1.5, 1.5), rs.uniform(.012, .025)) for _ in range(0)]  # none: the folds give the relief; body only: rest-length slack on the sleeves made them hang to the floor
    def fold(e):  # distance past a fold line -> (position back along it, lift): a half-circle crease, then flat 2 RC above
        if e <= 0: return e, 0
        if e < math.pi * RC: return RC * math.sin(e / RC), RC * (1 - math.cos(e / RC))
        return -(e - math.pi * RC), 2 * RC
    def sw_world(a, b, lift=0):
        dx, dz = -b, a; c, s = math.cos(TH), math.sin(TH); x, z = Xn + dx * c - dz * s, ZC + dx * s + dz * c
        t = top_at(x, z); y = (t if t is not None else .565) + .008 + lift
        for ba, bb, bs, bl, bang, bh in SBUMPS:
            u = (a - ba) * math.cos(bang) + (b - bb) * math.sin(bang); v = -(a - ba) * math.sin(bang) + (b - bb) * math.cos(bang)
            y += bh * math.exp(-v * v / (bs * bs) - u * u / (bl * bl))
        return B(x, y, z)
    PV, UV, WT, F = [], [], [], []
    def addv(a, b, w, ap=None, bp=None, lift=0): PV.append(sw_world(a if ap is None else ap, b if bp is None else bp, lift)); UV.append(((a + .8) / .9, (b + .3) / .9)); WT.append(w); return len(PV) - 1
    body = {}; PIN = []  # a patch mid-body is pinned (it lies on the duvet from the start): the slack from the rumples cannot drag the sweater off
    for t in range(NB + 1):
        for s in range(NA + 1):
            a = -W / 2 + W * s / NA; b = neck(a) + (L - neck(a)) * t / NB
            fb, fl = fold(b - LF); body[s, t] = addv(a, b, .7 if (t >= NB - 3 or t <= 1) else .55, bp=LF + fb if b > LF else b, lift=fl)
            if abs(a) < .1 and .15 < b < .35: PIN.append(body[s, t])
    for t in range(NB):
        for s in range(NA): F.append([body[s, t], body[s + 1, t], body[s + 1, t + 1], body[s, t + 1]])
    for side in (1, -1):
        idx = {(0, j): body[NA if side > 0 else 0, j] for j in range(NS + 1)}
        for i in range(1, NL + 1):
            l = SL * i / NL; tp = 1 - .3 * l / SL; ph = PHI[side]
            for j in range(NS + 1):
                w = SW * j / NS; a, b = side * (W / 2 + l * math.cos(ph)), SW / 2 + (w - SW / 2) * tp + l * math.sin(ph)
                fa, fl = fold(l * math.cos(ph)) if side < 0 else (0, 0)
                idx[i, j] = addv(a, b, 1.0 if i >= NL - 2 else .9, ap=-W / 2 - fa if side < 0 else a, lift=fl)
        for i in range(NL):
            for j in range(NS):
                q = [idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]]; F.append(q if side > 0 else q[::-1])
    me = bpy.data.meshes.new("bed_sweater"); me.from_pydata(PV, [], F); me.update(); sw = link(bpy.data.objects.new("bed_sweater", me))
    uvl = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        for li in p.loop_indices: uvl.data[li].uv = UV[me.loops[li].vertex_index]
    thg = sw.vertex_groups.new(name="th")
    for vi, w in enumerate(WT): thg.add([vi], w, "REPLACE")
    normals_up(sw); log("bed_sweater pattern verts", len(PV), "faces", len(F))
    swp = sw.vertex_groups.new(name="pin"); swp.add(PIN, 1.0, "REPLACE")
    simulate(sw, 100, mass=.25, bend=2, stretch=30, shear=8, self=True, pin="pin", sdist=.012)  # layers stay one shell apart (below the 1.4-2 cm grid)
    contact(sw, [duvet, thr], "bed_sweater")
    lo = min(v.co.z for v in sw.data.vertices); log("bed_sweater lowest y", round(lo, 3)); FAIL = FAIL or lo <= .1
    FL = [(.84, 3.73), (1.28, 3.75), (.86, 4.17)]  # the page's folded-back corner (flap triangle, x / z)
    def in_tri(x, z):
        (x1, z1), (x2, z2), (x3, z3) = FL; d = (z2 - z3) * (x1 - x3) + (x3 - x2) * (z1 - z3)
        l1 = ((z2 - z3) * (x - x3) + (x3 - x2) * (z - z3)) / d; l2 = ((z3 - z1) * (x - x3) + (x1 - x3) * (z - z3)) / d; return l1 > 0 and l2 > 0 and 1 - l1 - l2 > 0
    nin = sum(in_tri(v.co.x, -v.co.y) for v in sw.data.vertices); log("bed_sweater verts over the folded-back corner", nin); FAIL = FAIL or nin > 0
    xs = [v.co.x for v in sw.data.vertices]; zs = [-v.co.y for v in sw.data.vertices]; log("bed_sweater x", round(min(xs), 3), round(max(xs), 3), "z", round(min(zs), 3), round(max(zs), 3))
    sm = sw.modifiers.new("sm", "SMOOTH"); sm.factor = .5; sm.iterations = 2; bake(sw)
    # knit volume: a sweater is two layers with air between, so it is a soft pad, not a sheet. Thickness = role (body 9 mm, ribs 10, sleeves
    # 12 mm = a flattened tube) x a round edge profile (sqrt of a quarter circle over the 3.5 cm nearest the outline, 5 mm at the very edge).
    # Built as a closed shell grown along the normal with its vertical part mirrored up (n.z -> |n.z|): a folded-over layer then grows up off
    # the layer below instead of into it (Blender's solidify follows the winding, which points down on a folded part). One Catmull-Clark
    # level then rounds the rim and the jagged 2 cm outline.
    _bm = bmesh.new(); _bm.from_mesh(sw.data); bnd = {v.index for e in _bm.edges if e.is_boundary for v in e.verts}; _bm.free()
    kd = KDTree(len(bnd))
    for i in bnd: kd.insert(sw.data.vertices[i].co, i)
    kd.balance(); RR = .035; TW = {}
    for v in sw.data.vertices:
        d = min(kd.find(v.co)[2], RR) / RR; prof = math.sqrt(max(0, 1 - (1 - d) ** 2))
        role = {.55: .75, .7: .85, .9: 1.0, 1.0: 1.0}[round(WT[v.index], 2)]
        TW[v.index] = max(.13, role * prof)
    _bm = bmesh.new(); _bm.from_mesh(sw.data); _bm.normal_update(); uvk = _bm.loops.layers.uv.active
    VUV = {l.vert: l[uvk].uv.copy() for f in _bm.faces for l in f.loops}
    base, rim = list(_bm.verts), [e for e in _bm.edges if e.is_boundary]; top = {}
    for v in base:
        d = Vector((v.normal.x, v.normal.y, abs(v.normal.z))); d = d.normalized() if d.length > 1e-6 else Vector((0, 0, 1))
        top[v] = _bm.verts.new(v.co + d * .012 * TW[v.index])
    BOT = {t: b for b, t in top.items()}
    for f in list(_bm.faces):
        nf = _bm.faces.new([top[v] for v in f.verts])
        for ln, lo_ in zip(nf.loops, f.loops): ln[uvk].uv = lo_[uvk].uv
    for e in rim:
        v0, v1 = e.verts; nf = _bm.faces.new([v0, v1, top[v1], top[v0]])
        for ln in nf.loops: ln[uvk].uv = VUV[ln.vert] if ln.vert in VUV else VUV[BOT[ln.vert]]
    bmesh.ops.recalc_face_normals(_bm, faces=_bm.faces); _bm.to_mesh(sw.data); _bm.free(); sw.data.update()
    sd = sw.modifiers.new("sd", "SUBSURF"); sd.levels = sd.render_levels = 1; bake(sw)
    for p in sw.data.polygons: p.use_smooth = True
    log("bed_sweater pile height mm", round((max(v.co.z for v in sw.data.vertices) - .58) * 1000)); log("bed_sweater tris", tris(sw)); out.append(sw)

# ---------------------------------------------------------------- export
if REPORT: open(REPORT, "w", encoding="utf-8").write("\n".join(LOG) + "\n")
assert not FAIL, "a cloth slid off the bed or lies over the folded-back corner (see the report)"  # before export: a failed build writes no file
for o in bed.values(): o.modifiers.clear()
floor.modifiers.clear(); thr.modifiers.clear()
bpy.ops.object.select_all(action="DESELECT")
for o in out: o.select_set(True)
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_materials="NONE", export_normals=True, export_texcoords=True, export_animations=False)
log("file bytes", os.path.getsize(OUT), "|", OUT)
