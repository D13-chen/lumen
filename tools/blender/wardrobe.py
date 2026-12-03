"""Round 3 item 7 (wardrobe), 2026-12-02: the wardrobe's wooden shell and both doors, modelled in Blender. Re-runnable, no add-ons.

usage: blender.exe --background --factory-startup --python wardrobe.py -- [out.glb] [report.txt]

Same footprint as the page's hand-made wardrobe (x -1.95..-.75, front z 5.04, back 5.58, top 2.0; three.js frame, written with B():
three (x, y, z) = Blender (x, -z, y); the glTF exporter's +Y-up turns it back). Geometry + UVs only; the page sets the materials by node name.
  wardrobe_body      2 sides (2 cm), the top (3 cm, 1 cm overhang at the sides, 3 cm at the front) and the bottom panel (y .06-.09);
                     every board bevelled 3 mm. The plinth, back, shelves, rail and drawer stay the page's.
  wardrobe_door_L    fixed left door, node origin at its hinge (x -1.947, z 5.028)
  wardrobe_door_R    opening right door, node origin at its hinge (x -.753, z 5.028): the page puts it in its door group, rotation.y opens it
                     Each door is frame-and-panel, as solid-wood doors are made: 7 cm stiles (grain vertical), 8 cm rails (grain horizontal),
                     2 cm thick, a 1.2 cm panel set 4 mm back, its field chamfered 9 mm (grain vertical).
  wardrobe_handle_L/R  brass bar pull 28 cm, 6 mm bar on two standoffs, child of its door
UV0 = metres along each board's grain (as bed.py's frame); the page copies it to uv1 / PBR.wood.s.
Report: tris per node, file bytes."""
import bpy, bmesh, sys, os, math

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = argv[0] if argv else os.path.join(HERE, "..", "..", "assets", "blender", "wardrobe.glb")
REPORT = argv[1] if len(argv) > 1 else None
LOG = []
def log(*a): s = " ".join(str(x) for x in a); LOG.append(s); print("[wr]", s, flush=True)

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
def board(name, a, b, axis, bw=.003, seg=2):
    o = box_obj(name, a, b); bevel(o, bw, seg); grain_uv(o, axis); return o
def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); o = bpy.context.view_layer.objects.active; o.name = o.data.name = name
    bpy.ops.object.select_all(action="DESELECT"); return o

WX0, WX1, WZ0, WZ1, WY1 = -1.95, -.75, 5.04, 5.58, 2.0
# ---------------------------------------------------------------- shell
sh = [board("side", (WX0, .0, WZ0), (WX0 + .02, WY1 - .03, WZ1), 1), board("side", (WX1 - .02, .0, WZ0), (WX1, WY1 - .03, WZ1), 1),
      board("top", (WX0 - .01, WY1 - .03, WZ0 - .03), (WX1 + .01, WY1, WZ1), 0, .004, 3),
      board("bottom", (WX0 + .02, .06, WZ0), (WX1 - .02, .09, WZ1), 0)]
body = join(sh, "wardrobe_body"); smooth(body); log("wardrobe_body tris", tris(body))

# ---------------------------------------------------------------- doors (built in door-local frame: hinge at 0, door toward +/-x, face at z -.01)
Y0, Y1, ST, RL, TH = .095, WY1 - .035, .07, .08, .02
def door(name, x0, x1, hinge_x, hinge_z):
    L = lambda x: x - hinge_x  # local x
    a, b = sorted((L(x0), L(x1))); z0, z1 = -.01, .01
    parts = [board("stile", (a, Y0, z0), (a + ST, Y1, z1), 1), board("stile", (b - ST, Y0, z0), (b, Y1, z1), 1)]
    ym = (Y0 + Y1) / 2 + .1  # a mid rail a little above centre (two panels, the lower one taller)
    for y in (Y0, Y1 - RL, ym - RL / 2):
        parts.append(board("rail", (a + ST - .001, y, z0), (b - ST + .001, y + RL, z1), 0))
    for p0, p1 in ((Y0 + RL, ym - RL / 2), (ym + RL / 2, Y1 - RL)):  # raised panels: 12 mm, set 4 mm back from the face, 6 mm into the frame
        pn = box_obj("panel", (a + ST - .006, p0 - .006, -.006), (b - ST + .006, p1 + .006, .006)); bevel(pn, .009, 1)  # field chamfer 9 mm, both faces
        grain_uv(pn, 1); parts.append(pn)
    d = join(parts, name); smooth(d, 35)
    d.location = B(hinge_x, 0, hinge_z); return d
# the page's doors: face z WZ0-.022..WZ0-.002, i.e. centred at WZ0-.012; 4 mm gap at x -1.352..-1.348
HZ = WZ0 - .012
dL = door("wardrobe_door_L", WX0 + .003, -1.352, WX0 + .003, HZ)
dR = door("wardrobe_door_R", -1.348, WX1 - .003, WX1 - .003, HZ)
log("door tris L/R", tris(dL), tris(dR))

def handle(name, parent, lx):  # brass bar pull on the door face (-z), centred at y 1.1
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=.006, radius2=.006, depth=.28)  # along Blender z = three y
    for v in bm.verts: v.co = (v.co.x + lx, -(-.01 - .026), v.co.z + 1.1)
    for yy in (1.1 - .11, 1.1 + .11):  # standoffs from the face to the bar
        g = bmesh.new(); bmesh.ops.create_cone(g, cap_ends=True, segments=10, radius1=.0045, radius2=.0045, depth=.026)
        me = bpy.data.meshes.new("s"); g.to_mesh(me); g.free()
        for v in me.vertices: v.co = (v.co.x + lx, v.co.z, v.co.y)  # axis along Blender y
        for v in me.vertices: v.co.y += .01 + .013; v.co.z += yy
        bm.from_mesh(me); bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me)); recalc(o); o.parent = parent
    for p in o.data.polygons: p.use_smooth = True
    try: o.data.set_sharp_from_angle(angle=math.radians(50))
    except AttributeError: pass
    uvl = o.data.uv_layers.new(name="UVMap"); return o
hL = handle("wardrobe_handle_L", dL, (-1.385) - (WX0 + .003))
hR = handle("wardrobe_handle_R", dR, -.565)
log("handle tris", tris(hL), tris(hR))

# sanity: the doors' world bounds
bpy.context.view_layer.update()
for d in (dL, dR):
    ws = [d.matrix_world @ v.co for v in d.data.vertices]
    log(d.name, "x", round(min(w.x for w in ws), 4), round(max(w.x for w in ws), 4), "y(three)", round(min(w.z for w in ws), 4), round(max(w.z for w in ws), 4),
        "z(three)", round(min(-w.y for w in ws), 4), round(max(-w.y for w in ws), 4))
for h in (hL, hR):
    ws = [h.matrix_world @ v.co for v in h.data.vertices]
    log(h.name, "z(three)", round(min(-w.y for w in ws), 4), round(max(-w.y for w in ws), 4), "x", round(min(w.x for w in ws), 4), round(max(w.x for w in ws), 4))
total = sum(tris(o) for o in (body, dL, dR, hL, hR)); log("total tris", total)

bpy.ops.object.select_all(action="SELECT")
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_materials="NONE", export_normals=True, export_texcoords=True)
log("file bytes", os.path.getsize(OUT), "|", OUT)
if REPORT: open(REPORT, "w", encoding="utf-8").write("\n".join(LOG) + "\n")
