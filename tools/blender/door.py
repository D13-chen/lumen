"""Issue #56 (2026-12-07): the room door and its casing, modelled in Blender like the wardrobe. Re-runnable, no add-ons.

usage: blender.exe --background --factory-startup --python door.py -- [out.glb] [report.txt]

The page's hand-made door was ~25 thin boxes (leaf, raised panels, four beads per panel, stop strips, casing) whose touching faces flickered
into bright dashes at a distance, and read as one flat slab up close. Here every part is a bevelled board joined into two meshes:
  door_leaf    frame and two panels, as a solid-wood door is made: 11 cm stiles (grain vertical), 11 cm top rail, 15 cm lock rail, 21 cm
               bottom rail (grain horizontal), all 1.5 cm proud of the wall with 3 mm rounded edges; each panel set 7 mm back with a 14 mm
               chamfered field, so the light breaks on four facets round it.
  door_casing  7.5 cm legs with a backband (1.6 cm, 8 mm prouder) on the outer edge, a head that stands 4 mm prouder still and runs over
               the legs, and plinth blocks at the floor where the skirting stops.
Three.js frame (x, y, z) = Blender (x, -z, y), as wardrobe.py. UV0 = metres along each board's grain; the page copies it to uv1 / PBR.wood.s.
The leaf spans x -.2..6, y .02..2.04 (as the page's BED.door, threshold and hinges)."""
import bpy, bmesh, sys, os, math

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = argv[0] if argv else os.path.join(HERE, "..", "..", "assets", "blender", "door.glb")
REPORT = argv[1] if len(argv) > 1 else None
LOG = []
def log(*a): s = " ".join(str(x) for x in a); LOG.append(s); print("[door]", s, flush=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene
B = lambda x, y, z: (x, -z, y)

def link(o): SC.collection.objects.link(o); return o
def recalc(o):
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()
def box_obj(name, a, b):
    (x0, y0, z0), (x1, y1, z1) = a, b
    P = [B(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    bm = bmesh.new(); vs = [bm.verts.new(p) for p in P]
    bmesh.ops.convex_hull(bm, input=vs); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me)); recalc(o); return o
def bake(o):
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
    o.modifiers.clear(); old = o.data; o.data = me; bpy.data.meshes.remove(old); return o
def tris(o): o.data.calc_loop_triangles(); return len(o.data.loop_triangles)
def bevel(o, w, seg):
    m = o.modifiers.new("bev", "BEVEL"); m.width = w; m.segments = seg; m.limit_method = "NONE"; m.harden_normals = False; bake(o)
def smooth(o, deg=40):
    for p in o.data.polygons: p.use_smooth = True
    try: o.data.set_sharp_from_angle(angle=math.radians(deg))
    except AttributeError: pass
def grain_uv(o, axis):  # u = metres along the grain (three axis), v = across it; end grain gets the other two axes
    me = o.data; uvl = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        n = p.normal; tn = (abs(n.x), abs(n.z), abs(n.y)); na = max(range(3), key=lambda k: tn[k])
        for li in p.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co; t = (v.x, v.z, -v.y)
            if na == axis: u, w = [t[k] for k in range(3) if k != axis]
            else: u = t[axis]; w = t[3 - axis - na]
            uvl.data[li].uv = (u, w)
def board(name, a, b, axis, bw=.003, seg=3):
    o = box_obj(name, a, b); bevel(o, bw, seg); grain_uv(o, axis); return o
def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); o = bpy.context.view_layer.objects.active; o.name = o.data.name = name
    bpy.ops.object.select_all(action="DESELECT"); return o

X0, X1, YB, Y1, ZW = -.2, .6, .02, 2.04, 5.6
# ---------------------------------------------------------------- leaf (face z ZW-.02, back ZW-.005)
FZ, BZ = ZW - .02, ZW - .005
ST, TR, LR, BR = .11, .11, .15, .21
LY = 1.0  # lock rail centred at the handle height
parts = [board("stile", (X0, YB, FZ), (X0 + ST, Y1, BZ), 1), board("stile", (X1 - ST, YB, FZ), (X1, Y1, BZ), 1)]
for y0, y1 in ((YB, YB + BR), (LY - LR / 2, LY + LR / 2), (Y1 - TR, Y1)):
    parts.append(board("rail", (X0 + ST - .002, y0, FZ), (X1 - ST + .002, y1, BZ), 0))
for p0, p1 in ((YB + BR, LY - LR / 2), (LY + LR / 2, Y1 - TR)):  # panels: 8 mm, 7 mm behind the face, 8 mm into the frame; chamfered field
    pn = box_obj("panel", (X0 + ST - .008, p0 - .008, FZ + .007), (X1 - ST + .008, p1 + .008, BZ + .001)); bevel(pn, .014, 1)
    grain_uv(pn, 1); parts.append(pn)
leaf = join(parts, "door_leaf"); smooth(leaf, 35); log("door_leaf tris", tris(leaf))

# ---------------------------------------------------------------- casing
CW, G = .075, .003  # casing width, gap round the leaf
cs = []
for xa, xb in ((X0 - G - CW, X0 - G), (X1 + G, X1 + G + CW)):
    cs.append(board("leg", (xa, .12, ZW - .022), (xb, Y1 + G + .002, ZW), 1))
    ob = (xa, xa + .016) if xa < X0 else (xb - .016, xb)  # backband on the outer edge
    cs.append(board("band", (ob[0], .12, ZW - .03), (ob[1], Y1 + G + .002, ZW - .004), 1, .004))
    pa, pb = (xa - .004, xb) if xa < X0 else (xa, xb + .004)  # widen outward only: inward it would cut 1 mm into the leaf
    cs.append(board("plinth", (pa, 0, ZW - .036), (pb, .12, ZW), 1, .004))
cs.append(board("head", (X0 - G - CW - .012, Y1 + G, ZW - .034), (X1 + G + CW + .012, Y1 + G + CW + .01, ZW), 0, .004))
cs.append(board("cap", (X0 - G - CW - .018, Y1 + G + CW + .01, ZW - .04), (X1 + G + CW + .018, Y1 + G + CW + .03, ZW), 0, .005))
casing = join(cs, "door_casing"); smooth(casing, 35); log("door_casing tris", tris(casing))

bpy.context.view_layer.update()
for o in (leaf, casing):
    ws = [o.matrix_world @ v.co for v in o.data.vertices]
    log(o.name, "x", round(min(w.x for w in ws), 4), round(max(w.x for w in ws), 4), "y(three)", round(min(w.z for w in ws), 4), round(max(w.z for w in ws), 4),
        "z(three)", round(min(-w.y for w in ws), 4), round(max(-w.y for w in ws), 4))
log("total tris", tris(leaf) + tris(casing))

bpy.ops.object.select_all(action="SELECT")
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_materials="NONE", export_normals=True, export_texcoords=True)
log("file bytes", os.path.getsize(OUT), "|", OUT)
if REPORT: open(REPORT, "w", encoding="utf-8").write("\n".join(LOG) + "\n")
