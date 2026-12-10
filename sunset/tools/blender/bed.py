"""Round 3 item 4: the bed for round2-threejs.html, built in Blender 4.5 (factory startup, no add-ons). Re-runnable: starts from an empty
scene, fixed seeds, writes assets/blender/bed.glb (+Y up, metres, geometry + UVs only; the page assigns its own materials by node name).

usage: blender.exe --background --factory-startup --python bed.py -- <out.glb> [report.txt]

Coordinates: everything below is written in the page's (three.js) frame and converted with B(): three (x, y, z) = Blender (x, -z, y),
which the glTF exporter's +Y-up conversion turns back into (x, y, z) (checked with a smoke box, 2026-12-02).

Nodes (the page looks them up by name):
  bed_frame     solid-wood frame: 4 legs 6 cm square (32 cm tall) + 4 rails 2.5 cm thick (y .16-.32), inset to the mattress footprint, each part bevelled 4-5 mm; UV0 = metres along the grain
                (u = the part's long axis: legs vertical, side rails along x, end rails along z) -> page copies it to uv1 / PBR.wood.s
  bed_mattress  18 cm mattress (y .32-.50), all edges rounded 6 cm (bevel, 5 segments); UV0 = box projection, 1 unit = 2 m
  bed_duvet     cloth simulation: a flat sheet whose top (inside the mattress footprint) is pinned to the page's .545 + wr(x, z), so
                everything the page lays on it still fits; the 30 cm overhang falls over the mattress edge and the frame rail under
                gravity (corners fold by themselves); a collider shaped like the throw's inner face keeps its side folds inside the throw. Decimated after the sim, then solidified 3 cm downward (as the page did)
  bed_pillow1/2 pillows: a flat pillowcase inflated by cloth pressure (no gravity), then a head-sized sphere pressed into it -> dent
  bed_cushion   the square cushion, inflated the same way, no dent
"""
import bpy, bmesh, sys, os, math
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bedwr import wr, XA, XB, ZA, ZB, TOP, FOLD_S

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else os.path.join(os.path.dirname(__file__), "..", "..", "assets", "blender", "bed.glb")
REPORT = argv[1] if len(argv) > 1 else None
LOG = []
def log(*a): s = " ".join(str(x) for x in a); LOG.append(s); print("[bed]", s, flush=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene; SC.render.fps = 24
B = lambda x, y, z: (x, -z, y)

def link(o): SC.collection.objects.link(o); return o
def mesh_obj(name, verts, faces):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update(); return link(bpy.data.objects.new(name, me))
def box_obj(name, a, b):  # three-frame corners a, b -> axis-aligned box object (origin at world 0)
    (x0, y0, z0), (x1, y1, z1) = a, b
    P = [B(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    bm = bmesh.new(); vs = [bm.verts.new(p) for p in P]; bm.verts.ensure_lookup_table()
    bmesh.ops.convex_hull(bm, input=vs); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me)); recalc(o); return o
def recalc(o):
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()
def bake(o):  # evaluated mesh (modifiers / sim at the current frame) -> plain mesh data, modifiers cleared
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
    o.modifiers.clear(); old = o.data; o.data = me; bpy.data.meshes.remove(old); return o
def tris(o): o.data.calc_loop_triangles(); return len(o.data.loop_triangles)
def decimate(o, target):
    n = tris(o)
    if n > target: m = o.modifiers.new("dec", "DECIMATE"); m.ratio = target / n; bake(o)
    return tris(o)
def bevel(o, w, seg):
    m = o.modifiers.new("bev", "BEVEL"); m.width = w; m.segments = seg; m.limit_method = "NONE"; m.harden_normals = False; bake(o)
def smooth(o, deg=35):
    for p in o.data.polygons: p.use_smooth = True
    try: o.data.set_sharp_from_angle(angle=math.radians(deg))
    except AttributeError: pass

# ---------------------------------------------------------------- frame
def grain_uv(o, axis):  # axis: 0 = three x, 1 = three y (vertical), 2 = three z. u = metres along the grain, v = across it
    me = o.data; uvl = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        n = p.normal; tn = (abs(n.x), abs(n.z), abs(n.y))  # normal in three axes
        na = max(range(3), key=lambda k: tn[k])
        for li in p.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co; t = (v.x, v.z, -v.y)
            if na == axis: u, w = [t[k] for k in range(3) if k != axis]  # end grain: the two other axes
            else: u = t[axis]; w = t[3 - axis - na]
            uvl.data[li].uv = (u, w)
parts = []
LEG = [(-.075, -.015), (1.88, 1.94)], [(2.625, 2.685), (4.115, 4.175)]
for xr in LEG[0]:
    for zr in LEG[1]:
        o = box_obj("leg", (xr[0], 0, zr[0]), (xr[1], .32, zr[1])); bevel(o, .005, 2); grain_uv(o, 1); parts.append(o)
for z0 in (2.631, 4.144):  # side rails, along x, outer face 6 mm inside the legs'
    o = box_obj("rail_side", (-.015, .16, z0), (1.88, .32, z0 + .025)); bevel(o, .004, 2); grain_uv(o, 0); parts.append(o)
for x0 in (-.069, 1.889):  # end rails, along z
    o = box_obj("rail_end", (x0, .16, 2.685), (x0 + .025, .32, 4.115)); bevel(o, .004, 2); grain_uv(o, 2); parts.append(o)
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]; bpy.ops.object.join(); frame = bpy.context.view_layer.objects.active; frame.name = "bed_frame"
bpy.ops.object.select_all(action="DESELECT"); smooth(frame, 40)
log("bed_frame tris", tris(frame))

# ---------------------------------------------------------------- mattress
mat = box_obj("bed_mattress", (-.07, .32, 2.63), (1.92, .5, 4.17)); bevel(mat, .06, 5); smooth(mat, 60)
me = mat.data; uvl = me.uv_layers.new(name="UVMap")
for p in me.polygons:
    n = p.normal; na = max(range(3), key=lambda k: abs(n[k]))
    for li in p.loop_indices:
        v = me.vertices[me.loops[li].vertex_index].co; a, b = [v[k] for k in range(3) if k != na]; uvl.data[li].uv = (a / 2, b / 2)
log("bed_mattress tris", tris(mat))

# ---------------------------------------------------------------- duvet (cloth)
def rbox_collider(name, a, b, r):
    o = box_obj(name, a, b); bevel(o, r, 4); o.modifiers.new("col", "COLLISION"); o.collision.thickness_outer = .004; o.collision.cloth_friction = 20; return o
T = .032  # plump down duvet thickness; solidified inward (-1), so colliders grow by T + 5 mm clearance without exceeding TOP
C = T + .005
c_mat = rbox_collider("col_mattress", (-.07 - C, .32, 2.63 - C), (1.92 + C, .5 + T - .005, 4.17 + C), .06 + T)
c_rail = rbox_collider("col_rail", (-.075 - C, .08, 2.625 - C), (1.94 + C, .32, 4.175 + C), .012)
# (#28: the throw is now folded on top, so the collider that kept the duvet's foot folds inside the old hanging throw is gone)
D, STEP = .3, .022
x0, x1, z0, z1 = XA - D, XB, ZA - D, ZB + D
nx, nz = round((x1 - x0) / STEP), round((z1 - z0) / STEP)
verts, uvs, idx, pin = [], [], {}, []
for j in range(nz + 1):
    for i in range(nx + 1):
        x = x0 + (x1 - x0) * i / nx; z = z0 + (z1 - z0) * j / nz
        ex, ez = max(x, XA), min(max(z, ZA), ZB)
        # (#28: no folded-back corner any more: the page's flap read as a paper triangle on the duvet)
        inside = x >= XA and ZA <= z <= ZB
        if inside:
            edge = min(x - XA, z - ZA, ZB - z)
            te = min(1.0, max(0.0, edge / .14)); te = te * te * (3.0 - 2.0 * te)
            th = min(1.0, max(0.0, (XB - x) / .12)); th = .25 + .75 * (th * th * (3.0 - 2.0 * th))
            fold = (.016 * math.sin(4.6 * x + 3.4 * z + .4)
                    + .011 * math.sin(7.2 * x - 5.1 * z + 1.7)
                    + .008 * math.cos(2.8 * x + 6.8 * z - .9))
            y = TOP + max(0.0, (wr(ex, ez) + fold * te) * th)
        else:
            d_out = math.hypot(max(0.0, XA - x), max(0.0, ZA - z, z - ZB))
            so_ = min(1.0, d_out / D)
            wave = (.016 * math.sin(x * 7.5 + z * 5.2 + .6)
                    + .010 * math.sin(x * 13.0 - z * 9.5 + 1.8)
                    + .007 * math.cos(x * 4.2 + z * 11.0))
            y = TOP + (so_ * so_) * wave
        idx[(i, j)] = len(verts); verts.append(B(x, y, z)); uvs.append((i / nx, 1 - j / nz))
        if inside and min(x - XA, z - ZA, ZB - z) > .09: pin.append(idx[(i, j)])
faces = []
for j in range(nz):
    for i in range(nx):
        q = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
        if all(k in idx for k in q): faces.append([idx[k] for k in q])
duv = mesh_obj("bed_duvet", verts, faces)
if duv.data.polygons[0].normal.z < 0: duv.data.flip_normals()
uvl = duv.data.uv_layers.new(name="UVMap")
for p in duv.data.polygons:
    for li in p.loop_indices: uvl.data[li].uv = uvs[duv.data.loops[li].vertex_index]
vg = duv.vertex_groups.new(name="pin"); vg.add(pin, 1.0, "REPLACE")
cl = duv.modifiers.new("cloth", "CLOTH"); s = cl.settings
s.quality = 10; s.mass = .55; s.air_damping = 1.8; s.tension_stiffness = 18; s.compression_stiffness = 18; s.shear_stiffness = 6; s.bending_stiffness = 2.5
s.tension_damping = 6; s.compression_damping = 6; s.bending_damping = .6; s.vertex_group_mass = "pin"; s.pin_stiffness = 1
cs = cl.collision_settings; cs.collision_quality = 5; cs.distance_min = .004; cs.use_self_collision = False
NF = 90; cl.point_cache.frame_start = 1; cl.point_cache.frame_end = NF
log("duvet sim verts", len(verts), "pinned", len(pin), "frames", NF)
for f in range(1, NF + 1): SC.frame_set(f)
bake(duv); duv.vertex_groups.clear()
zs = sorted(v.co.z for v in duv.data.vertices); N = len(zs)
log("duvet sim y percentiles 0/1/5/50/100%", [round(zs[min(N - 1, int(N * q))], 3) for q in (0, .01, .05, .5, 1)], "below .1:", sum(z < .1 for z in zs))
log("bed_duvet tris after sim", tris(duv))
sm = duv.modifiers.new("sm", "SMOOTH"); sm.factor = .5; sm.iterations = 2; sm.vertex_group = ""; bake(duv)
def relax_spikes(o, it=40):  # #40: a few sim folds stood up as thin vertical fins (one read as a paper sheet mid-bed); relax only those
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table(); bm.normal_update()
    nb = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]; P = [v.co.copy() for v in bm.verts]
    dev = lambda i: (P[i] - sum((P[k] for k in nb[i]), P[i] * 0) / len(nb[i])).length if nb[i] else 0
    d0 = [dev(i) for i in range(len(P))]; M = .08  # fins: faces standing near vertical on the bed's top, away from the edges where the duvet hangs
    ins = lambda c: XA + M <= c.x <= XB - M and ZA + M <= -c.y <= ZB - M
    sharp = lambda B: [e for e in B.edges if len(e.link_faces) == 2 and e.link_faces[0].normal.angle(e.link_faces[1].normal) > 1.4]  # pinched pleats (no self-collision)
    steep = sharp(bm); bad = {v.index for e in steep for v in e.verts}; n0 = len(steep)
    for _ in range(2): bad |= {k for i in bad for k in nb[i]}
    for _ in range(it):
        Q = {i: sum((P[k] for k in nb[i]), P[i] * 0) / len(nb[i]) for i in bad if len(nb[i]) >= 3}  # boundary verts (< 3 edges) stay
        for i, q in Q.items(): P[i] = P[i].lerp(q, .5)
    for v in bm.verts: v.co = P[v.index]
    bm.to_mesh(o.data); bm.free(); o.data.update()
    d1 = [dev(i) for i in range(len(P))]; bm2 = bmesh.new(); bm2.from_mesh(o.data); bm2.normal_update()
    n1 = len(sharp(bm2)); bm2.free()
    log(o.name, 'pleat relax: edges sharper than 80 deg before', n0, 'after', n1, '| relaxed set', len(bad), '| max dev mm', round(max(d0) * 1000, 1), '->', round(max(d1) * 1000, 1))
relax_spikes(duv)
n = decimate(duv, 16000); log("bed_duvet tris after decimate", n)
so = duv.modifiers.new("sol", "SOLIDIFY"); so.thickness = T; so.offset = -1; so.use_rim = True; so.use_even_offset = False; bake(duv); recalc(duv); smooth(duv, 70)
log("bed_duvet tris after solidify", tris(duv))
lo = min((duv.matrix_world @ v.co).z for v in duv.data.vertices); log("bed_duvet lowest y", round(lo, 3)); assert lo > .05, "duvet solidify spiked below the floor"
for c in (c_mat, c_rail): bpy.data.objects.remove(c)

# ---------------------------------------------------------------- pillows (pressure cloth, no gravity, a head pressed in)
def subdiv_box(name, w, d, t, step):
    bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.object; o.name = name; o.scale = (w, d, t); bpy.ops.object.transform_apply(scale=True)
    bm = bmesh.new(); bm.from_mesh(o.data)
    for ax, L in ((0, w), (1, d), (2, t)):
        cuts = max(0, round(L / step) - 1)
        if not cuts: continue
        es = [e for e in bm.edges if abs((e.verts[1].co - e.verts[0].co).normalized()[ax]) > .99]
        bmesh.ops.subdivide_edges(bm, edges=es, cuts=cuts, use_grid_fill=True)
    bm.to_mesh(o.data); bm.free(); o.select_set(False); return o
def evz(o):  # evaluated (simulated) vertex z range of o at the current frame
    dg = bpy.context.evaluated_depsgraph_get(); m = o.evaluated_get(dg).to_mesh(); zs = [v.co.z for v in m.vertices]; o.evaluated_get(dg).to_mesh_clear(); return min(zs), max(zs)
def pillow(name, w, d, dent, dent_at=(0, 0), seed_frames=40, pressure=3.5, rest=.04):
    SC.frame_set(1)
    o = subdiv_box(name, w, d, .012, .014)
    cl = o.modifiers.new("cloth", "CLOTH"); s = cl.settings
    s.quality = 10; s.mass = .25; s.air_damping = 3; s.tension_stiffness = 40; s.compression_stiffness = 40; s.shear_stiffness = 15; s.bending_stiffness = .3
    s.use_pressure = True; s.uniform_pressure_force = pressure; s.effector_weights.gravity = 0
    cl.collision_settings.distance_min = .003; cl.collision_settings.use_self_collision = False
    NF = seed_frames + 34; cl.point_cache.frame_start = 1; cl.point_cache.frame_end = NF
    # a floor (parked far below while the case inflates), and for the sleeping pillows a 9 cm head-sized sphere parked high
    bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 0, -1)); pl = bpy.context.object; pl.modifiers.new("c", "COLLISION"); col = [pl]
    if dent is not None:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=.09, segments=32, ring_count=16, location=(dent_at[0], dent_at[1], 1)); sp = bpy.context.object
        sp.modifiers.new("c", "COLLISION"); col.append(sp)
    bpy.ops.object.select_all(action="DESELECT")
    for f in range(1, seed_frames + 1): SC.frame_set(f)
    z0, z1 = evz(o); log(name, "inflated height", round(z1 - z0, 3))
    # resting on the bed: the floor comes up `rest` m under the pillow (flattens its belly as its own weight would), then the head presses in
    pl.location.z = z0 - .002; pl.keyframe_insert("location", frame=seed_frames)
    pl.location.z = z0 + rest; pl.keyframe_insert("location", frame=seed_frames + 14)
    if dent is not None:
        sp.location.z = z1 + .095; sp.keyframe_insert("location", frame=seed_frames + 1)
        sp.location.z = z1 - dent + .09; sp.keyframe_insert("location", frame=seed_frames + 20)
    for f in range(seed_frames + 1, NF + 1): SC.frame_set(f)
    if dent is not None:
        dg = bpy.context.evaluated_depsgraph_get(); m = o.evaluated_get(dg).to_mesh()
        zc = max((v.co.z for v in m.vertices if (v.co.x - dent_at[0]) ** 2 + (v.co.y - dent_at[1]) ** 2 < .03 ** 2), default=float("nan"))
        zt = max(v.co.z for v in m.vertices); o.evaluated_get(dg).to_mesh_clear()
        log(name, "dent depth at centre m", round(zt - zc, 3), "(top", round(zt, 3), "centre", round(zc, 3), ")")
    bake(o)
    for c in col: bpy.data.objects.remove(c)
    sm = o.modifiers.new("sm", "SMOOTH"); sm.factor = .3; sm.iterations = 1; bake(o)
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]; c = sum(bb, Vector()) / 8
    for v in o.data.vertices: v.co -= c
    o.location = (0, 0, 0)
    me = o.data; uvl = me.uv_layers.new(name="UVMap")  # planar from above (the pillowcase print / weave), 1 unit = 1 m
    for p in me.polygons:
        for li in p.loop_indices: v = me.vertices[me.loops[li].vertex_index].co; uvl.data[li].uv = (v.x + .5, v.y + .5)
    n0 = tris(o); n = decimate(o, 3200); recalc(o); smooth(o, 80); dz = max(v.co.z for v in o.data.vertices) - min(v.co.z for v in o.data.vertices)
    log(name, "tris sim", n0, "-> decimated", n, "size m", round(o.dimensions.x, 3), round(o.dimensions.y, 3), round(dz, 3))
    return o
# Blender x = three x (pillow width .44), Blender y = -three z (length .66): the page rotates/places them as before
p1 = pillow("bed_pillow1", .46, .68, .03, (-.03, .06), pressure=6, rest=.025)  # issue #28: fuller (3.5 -> 6, rest .04 -> .025)
p2 = pillow("bed_pillow2", .46, .68, .04, (.02, -.05), pressure=6, rest=.025)
p3 = pillow("bed_cushion", .38, .38, None, pressure=7)

# ---------------------------------------------------------------- export
bpy.ops.object.select_all(action="DESELECT")
keep = [frame, mat, duv, p1, p2, p3]
for o in list(SC.objects):
    if o not in keep: bpy.data.objects.remove(o)
for o in keep: o.select_set(True)
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_apply=True, export_yup=True,
                          export_materials="NONE", export_normals=True, export_texcoords=True, export_animations=False)
total = sum(tris(o) for o in keep)
log("total tris", total, "| file bytes", os.path.getsize(OUT), "|", OUT)
if REPORT: open(REPORT, "w", encoding="utf-8").write("\n".join(LOG) + "\n")
