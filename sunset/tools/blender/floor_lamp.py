"""Round 3 item 6 (floor lamp), 2026-12-02: the reading corner's floor lamp, modelled in Blender. Re-runnable, no add-ons.

usage: blender.exe --background --factory-startup --python floor_lamp.py -- [out.glb] [report.txt]

Stands where the page's three-cylinder lamp stood (three.js x -1.8, z 4.5; the window wall is at x -2.0, so the shade keeps <= .18 radius).
Proportions of a real drum floor lamp: overall 1.62 m, a weighted 28 cm base (2.4 cm, chamfered top edge, a felt-pad step under it),
19 mm brass stem with a turned collar and an in-line switch knuckle at 1.02 m, a spider fitting and a tapered fabric drum 32/36 cm x 28 cm,
modelled with 3 mm wall thickness and rolled top and bottom edges, so its rim reads as cloth over a wire ring rather than a zero-thickness cone.
Nodes (the page sets the materials by name): floorlamp_base, floorlamp_brass (stem, collar, knuckle, spider, finial), floorlamp_shade.
Written with B(): three (x, y, z) = Blender (x, -z, y); the glTF exporter's +Y-up turns it back. UV0 on the shade: u around, v up (for the weave)."""
import bpy, bmesh, sys, os, math

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = argv[0] if argv else os.path.join(HERE, "..", "..", "assets", "blender", "floor_lamp.glb")
REPORT = argv[1] if len(argv) > 1 else None
LOG = []
def log(*a): s = " ".join(str(x) for x in a); LOG.append(s); print("[fl]", s, flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene
B = lambda x, y, z: (x, -z, y)
X0, Z0 = -1.8, 4.5

def lathe(name, prof, seg):
    """prof: [(r, y)] bottom to top in three coords around (X0, Z0); quads between rings; r == 0 points collapse to the axis."""
    bm = bmesh.new(); rings = []
    for r, y in prof:
        if r == 0: rings.append([bm.verts.new(B(X0, y, Z0))] * seg); continue
        rings.append([bm.verts.new(B(X0 + r * math.cos(2 * math.pi * k / seg), y, Z0 + r * math.sin(2 * math.pi * k / seg))) for k in range(seg)])
    uvl = bm.loops.layers.uv.new("UVMap")
    for j in range(len(rings) - 1):
        for k in range(seg):
            q = [rings[j][k], rings[j][(k + 1) % seg], rings[j + 1][(k + 1) % seg], rings[j + 1][k]]
            uq = [(k / seg, j), ((k + 1) / seg, j), ((k + 1) / seg, j + 1), (k / seg, j + 1)]
            keep = [(v, u) for i, (v, u) in enumerate(zip(q, uq)) if v not in [w for w, _ in zip(q[:i], uq[:i])]]
            if len(keep) < 3: continue
            try: f = bm.faces.new([v for v, _ in keep])
            except ValueError: continue
            for l, (_, u) in zip(f.loops, keep): l[uvl].uv = (u[0], prof[min(int(u[1]), len(prof) - 1)][1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); SC.collection.objects.link(o)
    for p in me.polygons: p.use_smooth = True
    try: me.set_sharp_from_angle(angle=math.radians(40))
    except AttributeError: pass
    return o
def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); o = bpy.context.view_layer.objects.active; o.name = o.data.name = name; return o
def tris(o): o.data.calc_loop_triangles(); return len(o.data.loop_triangles)

# base: felt step, the weighted disc with a 6 mm chamfer and a soft arris, a low dome where the stem enters
base = lathe("floorlamp_base", [(0, .0), (.125, .0), (.125, .004), (.14, .004), (.14, .016), (.139, .019), (.134, .024), (.128, .025),
                                (.05, .027), (.03, .032), (.02, .034), (0, .034)], 48)
# brass: stem 19 mm (collar at the base, switch knuckle at 1.02, a short neck), the spider ring and its three arms, a finial on top
st = []
st.append(lathe("stem", [(0, .03), (.018, .03), (.018, .045), (.012, .052), (.0095, .056), (.0095, 1.0), (.0125, 1.006), (.0125, 1.034),
                         (.0095, 1.04), (.0095, 1.33), (.0065, 1.335), (.0065, 1.43), (.004, 1.432), (.004, 1.565), (0, 1.565)], 20))
st.append(lathe("knob", [(0, 1.585), (.007, 1.585), (.009, 1.592), (.008, 1.6), (.004, 1.606), (0, 1.607)], 16))  # finial over the top ring
st.append(lathe("ring", [(.155, 1.592), (.158, 1.592), (.158, 1.596), (.155, 1.596), (.155, 1.592)], 48))  # the wire ring inside the top rim
for k in range(3):  # spider arms from the neck to the top ring
    a = 2 * math.pi * k / 3; bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=.0022, radius2=.0022, depth=.152)
    me = bpy.data.meshes.new("arm"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("arm", me); SC.collection.objects.link(o)
    o.rotation_euler = (0, math.pi / 2, -a); o.location = B(X0 + .078 * math.cos(a), 1.594, Z0 + .078 * math.sin(a))
    bpy.context.view_layer.update(); o.data.transform(o.matrix_world); o.matrix_world.identity(); st.append(o)
brass = join(st, "floorlamp_brass")
# shade: tapered drum 32 -> 36 cm, y 1.32..1.60, 3 mm cloth, edges rolled over a wire ring (top and bottom)
R0, R1, YB, YT, T = .18, .16, 1.32, 1.60, .003
sh = []
for j in range(13):
    y = YB + (YT - YB) * j / 12; r = R0 + (R1 - R0) * j / 12; sh.append((r, y))
prof = [(R0 - T - .002, YB + .006), (R0 - T, YB), (R0 + .002, YB - .002), (R0 + .003, YB + .004)] + [(r + T * .5, y) for r, y in sh[1:-1]] \
     + [(R1 + .003, YT - .004), (R1 + .002, YT + .002), (R1 - T, YT), (R1 - T - .002, YT - .006)] + [(r - T * .5, y) for r, y in reversed(sh[1:-1])] \
     + [(R0 - T - .002, YB + .006)]
shade = lathe("floorlamp_shade", prof, 48)
for o in (base, brass, shade): log(o.name, "tris", tris(o))
allv = [o.matrix_world @ v.co for o in (base, brass, shade) for v in o.data.vertices]
log("x", round(min(v.x for v in allv), 4), round(max(v.x for v in allv), 4), "y(three)", round(min(v.z for v in allv), 4), round(max(v.z for v in allv), 4),
    "z(three)", round(min(-v.y for v in allv), 4), round(max(-v.y for v in allv), 4))
assert min(v.x for v in allv) > -1.99, "shade into the wall"
log("total tris", sum(tris(o) for o in (base, brass, shade)))
bpy.ops.object.select_all(action="SELECT")
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_materials="NONE", export_normals=True, export_texcoords=True)
log("file bytes", os.path.getsize(OUT), "|", OUT)
if REPORT: open(REPORT, "w", encoding="utf-8").write("\n".join(LOG) + "\n")
