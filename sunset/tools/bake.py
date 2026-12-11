"""Bake the attic's lighting into two lightmaps and export the scene for the web page (issue #100).

usage: blender --background src/<scene>.blend --python tools/bake.py -- <outdir> [res] [samples] [nobake] [scene=...]
All outdirs must be absolute paths.
Per-scene settings (room box for culling, dynamic objects, objects baked in a second pass, extra decimation, per-layer lights /
world / hidden objects) are in SCENES; scenes without LAYERS use the old moon/lamp defaults, so "attic" behaves exactly as before.

What it does, in order:
 1. drops glass and hidden helper objects, applies modifiers, decimates the heaviest Poly Haven meshes;
 2. deletes the outside faces of the room shell (never seen, would waste atlas space);
 3. gives our own geometry a real UV0 that matches build.py's box projection (Poly Haven props keep theirs);
 4. makes a second UV "lm" for every mesh, packed into one atlas (smart-project only on our own geometry);
 5. bakes DIFFUSE light (direct + indirect, no albedo) once per LAYERS entry ("moon" and "lamp"): only that layer's
    lights and world are on and its hide objects are hidden. Split objects are hidden while the rest bakes, so what is
    behind them is lit, then baked on their own at their OPEN pose;
 6. saves the raw float layers plus world position/normal guides as .npy (lm_filter.py denoises and encodes them);
 7. simplifies materials (albedo image + tint in extras), joins the static mesh and exports glTF (attic.gltf + images).
The page computes albedo * (moon * kMoon + lamp * kLamp) and tone-maps it."""
import bpy, bmesh, sys, os, json, math, time, re
import numpy as np
from mathutils import Vector

A = sys.argv[sys.argv.index("--") + 1:]
SCENE = next((a.split("=", 1)[1] for a in A if a.startswith("scene=")), "attic"); A = [a for a in A if not a.startswith("scene=")]
DIAG = "diag" in A; A = [a for a in A if a != "diag"]
NOBAKE = "nobake" in A; A = [a for a in A if a != "nobake"]
OUT = os.path.abspath(A[0]); RES = int(A[1]) if len(A) > 1 else 4096; SAMPLES = int(A[2]) if len(A) > 2 else 256
if not DIAG: os.makedirs(OUT, exist_ok=True)
W2, L2, KNEE, WALL = 2.2, 3.0, 0.9, 0.2
def roof_z(x): return KNEE + (W2 - abs(x))
SC = bpy.context.scene
# DYNAMIC: exported as their own nodes (the page moves them); SPLIT: hidden while the rest bakes (so what is behind them is lit
# when they open), then baked on their own; DEC: extra decimation ratios by mesh name; DEC_PREFIX: ratios by name prefix;
# DEC_SUFFIX: also match after stripping a trailing ".001"-style suffix; ROOM: interior box for the outside cull.
# LAYERS: {name: {lights: [...], world: bool, hide: [...]}} (missing: moon = every light but the lamp + world, lamp = lamp only);
# OPEN: bake pose of a split object (number = z rotation, or dict {rot_z/rot_x/rot_y, loc} offset from the export pose).
SCENES = {"attic": {"DYNAMIC": {"treasure_chest_lid", "int_trapdoor", "int_trapring"}, "SPLIT": ["treasure_chest_lid"], "OPEN": {}, "DEC": {}, "ROOM": None},
          "cellar": {"DYNAMIC": {"cab_door", "clock_hour", "clock_min", "int_letter"}, "SPLIT": ["cab_door"], "OPEN": {"cab_door": -1.4},
                     "DEC": {"SchoolDesk_01": .5, "WoodenChair_01": .5, "wicker_basket_02_base": .3, "wicker_basket_02_lid": .3, "Camera_01": .5},
                     "ROOM": (1.9, 2.4, 2.45)},  # half width x, half length y, ceiling z
          "bedroom": {"LAYERS": {"moon": {"lights": ["sky_fill", "sun"], "world": True, "hide": ["curtain_open"]},
                                 "lamp": {"lights": ["sun"], "world": False, "hide": ["curtain_closed"]}},
                      "OPEN": {"drawer": {"loc": (-.28, 0, 0)}, "tin_lid": {"rot_x": -1.75}},
                      "ROOM": (-2, 2, 0, 4.8, 0, 2.6),  # x0, x1, y0, y1, z0, z1
                      "DYNAMIC": {"drawer", "tin_lid", "curtain_closed", "curtain_open"},
                      "SPLIT": ["drawer", "tin_lid"],
                      "DEC": {"potted_plant_01_leaves": .15, "potted_plant_01_pebbles": .05, "potted_plant_01_stem": .5,
                              "potted_plant_01_pot": .5, "curtain_open": .8, "curtain_closed": .8,
                              "desk_lamp_arm_01": .3, "wicker_basket_01": .3, "WoodenChair_01": .4, "alarm_clock_01": .3,
                              "cardboard_box_01": .25},
                      "DEC_PREFIX": {"wardrobe_coat_": .3, "book_encyclopedia_set_01_": .3}, "DEC_SUFFIX": True},
          "living": {"LAYERS": {"moon": {"lights": ["sky_fill", "sun"], "world": True, "hide": []},
                                "lamp": {"lights": ["living_lamp"], "world": False, "hide": []}},
                     "OPEN": {"tv_door": -1.7453},
                     "ROOM": (-2.5, 2.5, 0, 6.0, 0, 2.6),  # x0, x1, y0, y1, z0, z1
                     "DYNAMIC": {"tv_door", "roof_key"},
                     "SPLIT": ["tv_door"],
                     "DEC": {"potted_plant_01_leaves": .15, "potted_plant_01_pebbles": .05, "potted_plant_01_stem": .5,
                             "potted_plant_01_pot": .5, "potted_plant_02_leaves": .15,
                             "potted_plant_04_plant": .15, "potted_plant_04_ground": .2, "potted_plant_04_dirt": .1,
                             "potted_plant_04_pot": .35, "cardboard_box_01": .25, "ceramic_vase_01": .5},
                     "DEC_SUFFIX": True}}
CFG = SCENES[SCENE]
LAMP_NAME = "lamp_light"
def default_layers():
    """attic/cellar (no LAYERS): moon = every light but the lamp + world, lamp = the lamp only, world off"""
    names = [o.name for o in bpy.data.objects if o.type == "LIGHT"]
    return {"moon": {"lights": [n for n in names if n != LAMP_NAME], "world": True, "hide": []},
            "lamp": {"lights": [LAMP_NAME], "world": False, "hide": []}}
LAYERS = CFG.get("LAYERS") or default_layers()
DYNAMIC = CFG.get("DYNAMIC", set())
def log(*a): print("[bake]", *a, flush=True)

# ---------------------------------------------------------------- 1. clean up
for o in list(bpy.data.objects):
    if o.type == "MESH" and (o.name.startswith("glass") or o.hide_render): bpy.data.objects.remove(o)
for o in bpy.data.objects: o.hide_set(False); o.hide_viewport = False
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
bpy.ops.object.select_all(action="DESELECT")
for o in meshes: o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.make_single_user(object=True, obdata=True)
bpy.ops.object.convert(target="MESH")
DEC = {"potted_plant_02_dirt": .06, "treasure_chest_bottom": .3, "treasure_chest_lid": .3, "old_bed_frame": .4, "quilt": .35,
       "mantel_clock_01": .2, "wicker_basket_01": .3, "vintage_radio_transceiver": .5, "pull_chain_light_socket": .25,
       "pull_chain_light_socket_chain": .3, "seadogs_compass": .3, "seadogs_compass_lid": .3, "treasure_chest_lock": .3,
       "vintage_radio_transceiver_cables": .3, "vintage_radio_transceiver_microphone": .3, "vintage_radio_transceiver_antenna": .4,
       "vintage_radio_transceiver_morse_key_base": .4, "pillow": .4, "Rockingchair_01": .6, "potted_plant_02_pot": .5}
DEC.update(CFG.get("DEC", {}))
DEC_PREFIX = CFG.get("DEC_PREFIX", {})
DEC_SUFFIX = CFG.get("DEC_SUFFIX", False)
def dec_ratio(name):
    """exact name first; then (if enabled) the name without a .001-style suffix; then the first matching prefix"""
    if name in DEC: return DEC[name]
    if DEC_SUFFIX:
        base = re.sub(r"\.\d+$", "", name)
        if base in DEC: return DEC[base]
    for p, r in DEC_PREFIX.items():
        if name.startswith(p): return r
    return None
for o in meshes:
    ratio = dec_ratio(o.name)
    if ratio is not None:
        m = o.modifiers.new("dec", "DECIMATE"); m.ratio = ratio
        bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier="dec")

def ours(o): return o.parent is None  # Poly Haven props hang under an empty; our own geometry has no parent

# ---------------------------------------------------------------- 2. cull the outside of the shell
rn = Vector((1, 0, 1)).normalized()
culled = 0
for o in meshes:
    if not ours(o): continue
    bm = bmesh.new(); bm.from_mesh(o.data); mw = o.matrix_world; nmw = mw.to_3x3().inverted().transposed()
    kill = []
    for f in bm.faces:
        c = mw @ f.calc_center_median(); n = (nmw @ f.normal).normalized()
        sx = 1 if c.x > 0 else -1; sy = 1 if c.y > 0 else -1
        if CFG["ROOM"]:  # a plain box room: faces past the walls / floor / ceiling that face away from the room
            room = CFG["ROOM"]
            if len(room) == 6:  # x0, x1, y0, y1, z0, z1
                x0, x1, y0, y1, z0, z1 = room
                out = ((c.x < x0 - .03 and n.x < -.7) or (c.x > x1 + .03 and n.x > .7) or
                       (c.y < y0 - .03 and n.y < -.7) or (c.y > y1 + .03 and n.y > .7) or
                       (c.z < z0 - .03 and n.z < -.7) or (c.z > z1 + .03 and n.z > .7))
            else:
                rx, ry, rz = room
                out = ((abs(c.x) > rx + .03 and n.x * sx > .7) or (abs(c.y) > ry + .03 and n.y * sy > .7) or
                       (c.z < -.03 and n.z < -.7) or (c.z > rz + .03 and n.z > .7))
            if out: kill.append(f)
            continue
        out = (abs(c.y) > L2 + WALL + .02 or
               (abs(c.y) > L2 + .03 and n.y * sy > .7) or
               (abs(c.x) > W2 + .03 and n.x * sx > .7 and c.z < KNEE + .2) or
               (c.z < -.03 and n.z < -.7) or
               (n.dot(Vector((sx * rn.x, 0, rn.z))) > .9 and c.z > roof_z(c.x) + .02))
        if out: kill.append(f)
    culled += len(kill); bmesh.ops.delete(bm, geom=kill, context="FACES"); bm.to_mesh(o.data); bm.free()
log("culled outside faces", culled)
for o in list(meshes):
    if len(o.data.polygons) == 0: meshes.remove(o); bpy.data.objects.remove(o)

# ---------------------------------------------------------------- 3. UV0 for our own box-projected materials
def mat_info(m):
    """(diffuse image path or None, tint, scale or None) of a build.py material"""
    if not m or not m.use_nodes: return None, None, None
    N = m.node_tree.nodes; img = None; scale = None; tint = None
    for n in N:
        if n.type == "MAPPING": scale = n.inputs["Scale"].default_value[0]
        if n.type == "TEX_IMAGE" and n.image and n.image.colorspace_settings.name != "Non-Color" and img is None: img = n.image
        if n.type == "MIX" and n.blend_type == "MULTIPLY": tint = tuple(n.inputs[7].default_value)[:3]
    return img, tint, scale
for o in meshes:
    me = o.data
    if not ours(o): continue
    img, tint, scale = mat_info(o.active_material)
    if scale is None and len(me.uv_layers): continue  # image sheets (note, chart) keep their plane UVs
    s = scale or 1.0
    if not len(me.uv_layers): me.uv_layers.new(name="uv0")
    uv = me.uv_layers[0].data
    for p in me.polygons:
        ax = max(range(3), key=lambda i: abs(p.normal[i]))
        for li in p.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            a, b = [(1, 2), (0, 2), (0, 1)][ax]; uv[li].uv = (v[a] * s, v[b] * s)

# ---------------------------------------------------------------- 4. lightmap UVs
for o in meshes:
    me = o.data
    for ca in list(me.color_attributes): me.color_attributes.remove(ca)
    if len(me.uv_layers): me.uv_layers[0].name = "uv0"  # join merges UV maps by name
    while len(me.uv_layers) > 1: me.uv_layers.remove(me.uv_layers[1])
    if not len(me.uv_layers): me.uv_layers.new(name="uv0")
    lm = me.uv_layers.new(name="lm"); me.uv_layers.active = lm; me.uv_layers[0].active_render = True
from bpy_extras import bmesh_utils
CLOTH_EXACT = {"bed_cushion", "bed_duvet"}
CLOTH_PREFIX = ("bed_pillow", "curtain_", "laundry_", "wardrobe_coat_")
BED_PILLOWS = {"bed_pillow1", "bed_pillow2", "bed_cushion"}
BED_CLOTH = BED_PILLOWS | {"bed_duvet"}
def is_cloth(name):
    base = re.sub(r"\.\d+$", "", name)
    return SCENE == "bedroom" and (base in CLOTH_EXACT or base.startswith(CLOTH_PREFIX))

def cloth_unwrap_mode(name):
    if SCENE != "bedroom": return None
    base = re.sub(r"\.\d+$", "", name)
    if base in BED_PILLOWS: return "pillow"
    if base == "bed_duvet": return "duvet"
    if base.startswith("curtain_"): return "curtain"
    return None

def duvet_ref_local(o, bm=None):
    """Interior reference point inside the mattress (in o's local space) to separate duvet outer vs inner faces."""
    mat_obj = bpy.data.objects.get("bed_mattress")
    if mat_obj and mat_obj.type == "MESH" and len(mat_obj.data.vertices):
        mpts = [mat_obj.matrix_world @ v.co for v in mat_obj.data.vertices]
        ref_w = Vector((0.5 * (min(p.x for p in mpts) + max(p.x for p in mpts)),
                        0.5 * (min(p.y for p in mpts) + max(p.y for p in mpts)),
                        min(p.z for p in mpts) - 0.10))
        return o.matrix_world.inverted() @ ref_w
    verts = bm.verts if bm is not None else o.data.vertices
    xs = [v.co.x for v in verts]; ys = [v.co.y for v in verts]; zs = [v.co.z for v in verts]
    return Vector((max(xs) - 0.25 * (max(xs) - min(xs)), 0.5 * (min(ys) + max(ys)), min(zs) - 0.15))

def unwrap_two_sided_cloth(o, mode):
    """Split each 3D shell into 2 clean seam-bounded disks (top/bottom or outer/inner) and unwrap with LSCM/ABF."""
    bm = bmesh.new(); bm.from_mesh(o.data)
    bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    bm.normal_update()
    for e in bm.edges: e.seam = False
    unvisited = set(bm.faces); shells = []
    while unvisited:
        seed = next(iter(unvisited)); sh = []; st = [seed]; unvisited.remove(seed)
        while st:
            cf = st.pop(); sh.append(cf)
            for e in cf.edges:
                for nf in e.link_faces:
                    if nf in unvisited: unvisited.remove(nf); st.append(nf)
        shells.append(sh)
    ref_loc = duvet_ref_local(o, bm) if mode == "duvet" else None
    curt_ax = (o.matrix_world.to_3x3().inverted() @ Vector((0.0, 1.0, 0.0))).normalized() if mode == "curtain" else None
    for sh in shells:
        if len(sh) < 4: continue
        side = {}
        if mode == "pillow":
            vs = list({v for f in sh for v in f.verts})
            pts = np.array([v.co[:] for v in vs], dtype=np.float64)
            ctr = pts.mean(axis=0); d = pts - ctr
            _, evecs = np.linalg.eigh(d.T @ d)
            ax = Vector(evecs[:, 0]).normalized()
            if ax.z < 0: ax = -ax
            ctr_v = Vector(ctr)
            hs = [(f.calc_center_median() - ctr_v).dot(ax) for f in sh]
            h_sc = max(max(abs(h) for h in hs), 1e-4)
            for f, h in zip(sh, hs):
                side[f] = 1 if (h / h_sc) * 0.7 + f.normal.dot(ax) * 0.3 >= 0.0 else 0
        elif mode == "duvet":
            for f in sh:
                side[f] = 1 if f.normal.dot(f.calc_center_median() - ref_loc) >= 0.0 else 0
        else:
            for f in sh:
                side[f] = 1 if f.normal.dot(curt_ax) >= 0.0 else 0
        # Keep only the largest connected component on each side so wrinkles never create stray micro-islands
        for _ in range(2):
            for sv in (0, 1):
                sub = {f for f in sh if side[f] == sv}
                if not sub: continue
                comps = []
                while sub:
                    seed = next(iter(sub)); comp = []; st = [seed]; sub.remove(seed)
                    while st:
                        cf = st.pop(); comp.append(cf)
                        for e in cf.edges:
                            for nf in e.link_faces:
                                if nf in sub: sub.remove(nf); st.append(nf)
                    comps.append(comp)
                if len(comps) > 1:
                    comps.sort(key=lambda c: sum(f.calc_area() for f in c), reverse=True)
                    for small in comps[1:]:
                        for f in small: side[f] = 1 - sv
        if len(set(side.values())) < 2:
            cs = [f.calc_center_median() for f in sh]
            med_z = sorted(c.z for c in cs)[len(cs) // 2]
            for f, c in zip(sh, cs): side[f] = 1 if c.z >= med_z else 0
        sh_set = set(sh)
        sh_edges = {e for f in sh for e in f.edges}
        for e in sh_edges:
            lf = [f for f in e.link_faces if f in sh_set]
            if len(lf) == 2 and side[lf[0]] != side[lf[1]]:
                e.seam = True
    bm.to_mesh(o.data); bm.free()
    o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    meth = "ANGLE_BASED" if mode == "pillow" else "CONFORMAL"
    bpy.ops.uv.unwrap(method=meth, fill_holes=True, correct_aspect=True, margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT"); o.select_set(False)

def split_flipped_uv(o):
    """Detach any folded-back (opposite 2D winding) faces inside a cloth UV island so islands never self-overlap."""
    bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update(); uvl = bm.loops.layers.uv["lm"]
    moved = 0; off = 100.0
    for faces in bmesh_utils.bmesh_linked_uv_islands(bm, uvl):
        if len(faces) <= 1: continue
        sas = []
        for f in faces:
            u = [l[uvl].uv for l in f.loops]
            sa = 0.5 * sum(u[k].x * u[(k + 1) % len(u)].y - u[(k + 1) % len(u)].x * u[k].y for k in range(len(u)))
            sas.append(sa)
        sgn = 1.0 if sum(sas) >= 0 else -1.0
        bad_set = {f for f, sa in zip(faces, sas) if sa * sgn < -1e-12}
        if not bad_set or len(bad_set) == len(faces): continue
        while bad_set:
            seed = next(iter(bad_set)); comp = []; stack = [seed]; bad_set.remove(seed)
            while stack:
                cf = stack.pop(); comp.append(cf)
                for e in cf.edges:
                    for nf in e.link_faces:
                        if nf in bad_set: bad_set.remove(nf); stack.append(nf)
            n = sum((f.normal * f.calc_area() for f in comp), Vector())
            n = n.normalized() if n.length > 1e-9 else Vector((0, 0, 1))
            t = n.orthogonal().normalized(); b = n.cross(t)
            for f in comp:
                for l in f.loops:
                    l[uvl].uv = (l.vert.co.dot(t) + off, l.vert.co.dot(b) + off)
            off += 10.0; moved += len(comp)
    if moved: bm.to_mesh(o.data)
    bm.free()
    return moved

bpy.ops.object.select_all(action="DESELECT")
for o in meshes:  # our own geometry: a proper unwrap; Poly Haven props keep their UV0 islands (overlaps get separated by the packer)
    if not ours(o): continue
    cmode = cloth_unwrap_mode(o.name)
    if cmode is not None:
        unwrap_two_sided_cloth(o, cmode)
        continue
    o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    if is_cloth(o.name):
        bpy.ops.uv.smart_project(angle_limit=math.radians(85), island_margin=0.02, area_weight=0.5, scale_to_bounds=False)
    else:
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, area_weight=0.0, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT"); o.select_set(False)
    if is_cloth(o.name):
        fl = split_flipped_uv(o)
        if fl: log("cloth uv detached folded faces", o.name, fl)

# own packer: every UV island scaled to the same texel density (from its 3D area), then shelf-packed into the unit square
isl = []; bms = []; cloth_isl = {}
for o in meshes:
    bm = bmesh.new(); bm.from_mesh(o.data); uvl = bm.loops.layers.uv["lm"]; bms.append((o, bm)); sc = sum(o.matrix_world.to_scale()) / 3
    islands = bmesh_utils.bmesh_linked_uv_islands(bm, uvl)
    if is_cloth(o.name): cloth_isl[o.name] = len(islands)
    base_nm = re.sub(r"\.\d+$", "", o.name)
    duv_ref = duvet_ref_local(o, bm) if (SCENE == "bedroom" and base_nm == "bed_duvet") else None
    if duv_ref is not None: bm.normal_update()
    for faces in islands:
        a3 = sum(f.calc_area() for f in faces) * sc * sc
        if a3 < 1e-10: continue
        a2 = 0.0
        for f in faces:
            uv = [l[uvl].uv for l in f.loops]
            a2 += abs(sum(uv[k].x * uv[k - 1].y - uv[k - 1].x * uv[k].y for k in range(len(uv)))) / 2
        if a2 < 1e-12:  # collapsed: planar projection on the island's mean normal
            n = sum((f.normal * f.calc_area() for f in faces), Vector()).normalized()
            t = n.orthogonal().normalized(); b = n.cross(t)
            for f in faces:
                for l in f.loops: l[uvl].uv = (l.vert.co.dot(t), l.vert.co.dot(b))
            a2 = sum(f.calc_area() for f in faces)
        us = [l[uvl].uv for f in faces for l in f.loops]
        if SCENE == "bedroom" and len(us) >= 3:
            pts2 = np.array([(u.x, u.y) for u in us], dtype=np.float64)
            rw0 = pts2[:, 0].max() - pts2[:, 0].min(); rh0 = pts2[:, 1].max() - pts2[:, 1].min()
            if rw0 * rh0 > 1e-12:
                c2 = pts2.mean(axis=0); d2 = pts2 - c2
                _, ev2 = np.linalg.eigh(d2.T @ d2)
                ax0, ax1 = ev2[:, 1], ev2[:, 0]
                if ax0[0] * ax1[1] - ax0[1] * ax1[0] < 0: ax1 = -ax1
                rx = d2 @ ax0; ry = d2 @ ax1
                if (rx.max() - rx.min()) * (ry.max() - ry.min()) < rw0 * rh0 * 0.95:
                    for f in faces:
                        for l in f.loops:
                            ux = l[uvl].uv.x - c2[0]; uy = l[uvl].uv.y - c2[1]
                            l[uvl].uv = (ux * ax0[0] + uy * ax0[1], ux * ax1[0] + uy * ax1[1])
                    us = [l[uvl].uv for f in faces for l in f.loops]
        k = math.sqrt(a3 / a2)
        u0 = min(u.x for u in us); v0 = min(u.y for u in us)
        w = (max(u.x for u in us) - u0) * k; h = (max(u.y for u in us) - v0) * k
        boost = 1.0; min_s = 1.0; m_s = 1.0
        if SCENE == "bedroom":
            if w * h > 16.0 * a3:
                cap = math.sqrt(16.0 * a3 / max(w * h, 1e-12))
                k *= cap; w *= cap; h *= cap
            if base_nm in ("bed_pillow1", "bed_pillow2"):
                boost = 3.0; m_s = 2.0
            elif base_nm == "bed_cushion":
                boost = 3.5; m_s = 2.0
            elif base_nm == "bed_duvet":
                out_sc = sum(f.normal.dot(f.calc_center_median() - duv_ref) * f.calc_area() for f in faces)
                if out_sc >= 0.0: boost = 2.0; m_s = 2.0
                else: boost = 0.6
            elif base_nm.startswith("curtain_"):
                boost = 1.2
            elif a3 < 0.002:
                min_s = 0.5; m_s = 0.625
            k *= boost; w *= boost; h *= boost
        isl.append([faces, uvl, u0, v0, k, w, h, h > w, min_s, m_s])
MINPX = 3 / RES  # thin parts (bed bars, chain, cables) still get at least 3 texels across
M = 4 / RES
# every island needs at least MINPX + margin; at a low test resolution (e.g. 256) the ~10k attic islands cannot all fit, and the
# `while True: t *= .99` loop below then never ends. Shrink both floors until the minimum footprint is <= 60% of the atlas
# (no change at 1024+ where it already fits).
need = sum((MINPX * it[8] + M * it[9]) ** 2 for it in isl) if SCENE == "bedroom" else len(isl) * (MINPX + M) ** 2
if need > .6: f = math.sqrt(.6 / need); MINPX *= f; M *= f; log("low res: islands", len(isl), "do not fit at", RES, "- min texel/margin scaled by", round(f, 3))
def dims(it, t):
    mp = MINPX * it[8]
    w, h = max(it[5] * t, mp), max(it[6] * t, mp)
    return (h, w) if it[7] else (w, h)
def shelf(t, m):
    """place islands (metres * t, at least MINPX) in rows of width 1; return used height and positions"""
    x = y = rowh = max_x = 0.0; pos = []
    for it in order:
        mi = m * it[9]
        w, h = dims(it, t); w += mi; h += mi
        if x + w > 1: x = 0; y += rowh; rowh = 0
        pos.append((x + mi / 2, y + mi / 2)); x += w; rowh = max(rowh, h); max_x = max(max_x, x)
    return (max(y + rowh, max_x) if SCENE == "bedroom" else y + rowh), pos
order = sorted(isl, key=lambda it: -max(it[5], it[6]) if it[7] else -it[6])
order = sorted(isl, key=lambda it: -(it[5] if it[7] else it[6]))
t = math.sqrt(.6 / sum(it[5] * it[6] for it in isl))
for _ in range(30):
    hgt, pos = shelf(t, M)
    if hgt <= 1 and hgt > .97: break
    t *= (1 / hgt) ** .5 * (.995 if hgt > 1 else 1.0)
while True:
    hgt, pos = shelf(t, M)
    if hgt <= 1: break
    t *= .99
    if t < 1e-6: raise RuntimeError("lightmap packer cannot fit %d islands at %d px" % (len(isl), RES))
for it, (px, py) in zip(order, pos):
    faces, uvl, u0, v0, k, w, h, rot, min_s, _ = it
    mp = MINPX * min_s
    sx = max(w * t, mp) / max(w, 1e-9) * k; sy = max(h * t, mp) / max(h, 1e-9) * k
    for f in faces:
        for l in f.loops:
            a = (l[uvl].uv.x - u0) * sx; b = (l[uvl].uv.y - v0) * sy
            l[uvl].uv = (px + b, py + a) if rot else (px + a, py + b)
for o, bm in bms: bm.to_mesh(o.data); bm.free()
if cloth_isl: log("cloth lm islands", cloth_isl)
log("packed", len(isl), "islands; texels per metre", round(t * RES), "used height", round(hgt, 3))
lo = [9, 9]; hi = [-9, -9]; tiny = []
for o in meshes:
    u = np.empty(len(o.data.loops) * 2, np.float32); o.data.uv_layers["lm"].data.foreach_get("uv", u); u = u.reshape(-1, 2)
    lo = np.minimum(lo, u.min(0)); hi = np.maximum(hi, u.max(0))
    if np.ptp(u[:, 0]) < 1e-4: tiny.append(o.name)
log("lm bounds", lo, hi, "collapsed", tiny[:20])
log("lm uv packed; meshes", len(meshes), "tris", sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes))

if DIAG:
    print(f"[diag] atlas res={RES} total_islands={len(isl)} base_texels_per_m={t * RES:.2f} used_height={hgt:.4f} MINPX_px={MINPX * RES:.2f} M_px={M * RES:.2f}", flush=True)
    for target in ("bed_pillow1", "bed_pillow2", "bed_cushion", "bed_duvet"):
        o = bpy.data.objects.get(target)
        if not o or o.type != "MESH":
            print(f"[diag] {target}: MISSING", flush=True); continue
        bm = bmesh.new(); bm.from_mesh(o.data); uvl = bm.loops.layers.uv["lm"]
        sc = sum(o.matrix_world.to_scale()) / 3
        islands = bmesh_utils.bmesh_linked_uv_islands(bm, uvl)
        tot_a3 = 0.0; tot_px = 0.0
        rows = []
        for idx_i, faces in enumerate(islands):
            a3 = sum(f.calc_area() for f in faces) * sc * sc
            sas = []
            for f in faces:
                uv = [l[uvl].uv for l in f.loops]
                sas.append(0.5 * sum(uv[k].x * uv[(k + 1) % len(uv)].y - uv[(k + 1) % len(uv)].x * uv[k].y for k in range(len(uv))))
            sgn = 1.0 if sum(sas) >= 0 else -1.0
            flips = sum(1 for sa in sas if sa * sgn < -1e-12)
            a2 = sum(abs(sa) for sa in sas)
            px_area = a2 * RES * RES
            us = [l[uvl].uv for f in faces for l in f.loops]
            bw = (max(u.x for u in us) - min(u.x for u in us)) * RES
            bh = (max(u.y for u in us) - min(u.y for u in us)) * RES
            td = math.sqrt(px_area / a3) if a3 > 1e-10 else 0.0
            tot_a3 += a3; tot_px += px_area
            rows.append((idx_i, len(faces), a3, bw, bh, px_area, td, flips))
        bm.free()
        obj_td = math.sqrt(tot_px / tot_a3) if tot_a3 > 1e-10 else 0.0
        tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
        print(f"[diag] {target}: faces={len(o.data.polygons)} tris={tris} islands={len(islands)} area3d={tot_a3:.4f}m2 uv_px={tot_px:.1f}px2 texel_density={obj_td:.2f}tx/m", flush=True)
        for idx_i, nf, a3, bw, bh, pxa, td, fl in rows[:20]:
            print(f"[diag]   isl[{idx_i}]: faces={nf} area3d={a3:.4f}m2 bbox={bw:.1f}x{bh:.1f}px uv_px={pxa:.1f}px2 td={td:.2f}tx/m flips={fl}", flush=True)
        if len(rows) > 20:
            print(f"[diag]   ... ({len(rows) - 20} more islands)", flush=True)
    raise SystemExit(0)

# ---------------------------------------------------------------- 5. bake
pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "CUDA"; pr.get_devices()
for d in pr.devices: d.use = d.type == "CUDA"
SC.render.engine = "CYCLES"; SC.cycles.device = "GPU"; SC.cycles.samples = SAMPLES; SC.cycles.max_bounces = 4; SC.cycles.sample_clamp_indirect = 1.0
SC.cycles.bake_type = "DIFFUSE"; bk = SC.render.bake
bk.use_pass_direct = True; bk.use_pass_indirect = True; bk.use_pass_color = False; bk.margin = 3; bk.target = "IMAGE_TEXTURES"
mats = {m for o in meshes for m in o.data.materials if m}
for m in mats:  # diffuse-only bake: metals would come out black, emission is drawn by the page
    for n in m.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            n.inputs["Metallic"].default_value = 0
            for l in list(n.inputs["Metallic"].links): m.node_tree.links.remove(l)
            n.inputs["Emission Strength"].default_value = 0
            for l in list(n.inputs["Emission Strength"].links): m.node_tree.links.remove(l)
        if n.type == "EMISSION": n.inputs["Strength"].default_value = 0
bg = SC.world.node_tree.nodes["Background"]; WS = bg.inputs["Strength"].default_value
split = [bpy.data.objects[n] for n in CFG.get("SPLIT", []) if n in bpy.data.objects]
# OPEN: the pose a split object is baked at (its inside is only seen once it is open, so bake it lit that way).
# A number is an absolute z rotation (old attic/cellar behaviour); a dict holds offsets from the export pose.
def apply_open(o, v):
    if isinstance(v, dict):
        o.rotation_euler.x += v.get("rot_x", 0.0); o.rotation_euler.y += v.get("rot_y", 0.0); o.rotation_euler.z += v.get("rot_z", 0.0)
        if v.get("loc"): o.location = o.location + Vector(v["loc"])
    else:
        o.rotation_euler.z = v
OPEN = CFG.get("OPEN", {})
REST = {n: (bpy.data.objects[n].rotation_euler.copy(), bpy.data.objects[n].location.copy()) for n in OPEN if n in bpy.data.objects}
for n in REST: apply_open(bpy.data.objects[n], OPEN[n])

def bake_layer(name):
    t0 = time.time(); im = bpy.data.images.new("lm_" + name, RES, RES, float_buffer=True, alpha=True)
    for m in mats:
        t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.name = "BAKE"; t.image = im; m.node_tree.nodes.active = t
    for clear, sel in ((True, [o for o in meshes if o not in split]), (False, split)):
        if not sel: continue
        for o in split: o.hide_render = clear
        vis = lambda o: not o.hide_render
        sel = [o for o in sel if vis(o)]
        if not sel: continue
        bpy.ops.object.select_all(action="DESELECT")
        for o in sel: o.select_set(True)
        bpy.context.view_layer.objects.active = sel[0]
        bk.use_clear = clear
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, margin=3, use_clear=clear, target="IMAGE_TEXTURES")
        log("baked", name, "clear" if clear else "split", round(time.time() - t0), "s")
    for o in split: o.hide_render = False
    for m in mats: m.node_tree.nodes.remove(m.node_tree.nodes["BAKE"])
    px = np.empty(RES * RES * 4, np.float32); im.pixels.foreach_get(px); return px.reshape(RES, RES, 4)

def bake_guide(kind):
    """world position / normal per texel (EMIT bake), the guides for tools/lm_filter.py"""
    gm = bpy.data.materials.new("guide_" + kind); gm.use_nodes = True; N = gm.node_tree.nodes; Lk = gm.node_tree.links
    for n in list(N):
        if n.type != "OUTPUT_MATERIAL": N.remove(n)
    geo = N.new("ShaderNodeNewGeometry"); em = N.new("ShaderNodeEmission")
    Lk.new(geo.outputs["Position" if kind == "pos" else "Normal"], em.inputs["Color"]); Lk.new(em.outputs[0], N["Material Output"].inputs["Surface"])
    im = bpy.data.images.new("g_" + kind, RES, RES, float_buffer=True, alpha=True)
    t = N.new("ShaderNodeTexImage"); t.image = im; N.active = t
    saved = {o: [sl.material for sl in o.material_slots] for o in meshes}
    for o in meshes:
        for sl in o.material_slots: sl.material = gm
    for o in split: o.hide_render = False
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes: o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    SC.cycles.samples, keep = 1, SC.cycles.samples
    bpy.ops.object.bake(type="EMIT", margin=3, use_clear=True, target="IMAGE_TEXTURES")
    SC.cycles.samples = keep
    for o, ms in saved.items():
        for sl, m in zip(o.material_slots, ms): sl.material = m
    px = np.empty(RES * RES * 4, np.float32); im.pixels.foreach_get(px); return px.reshape(RES, RES, 4)

meta = {"res": RES, "samples": SAMPLES}
lights = [o for o in bpy.data.objects if o.type == "LIGHT"]
if not NOBAKE:
    for name in ("moon", "lamp"):
        L = LAYERS.get(name)
        if not L: continue
        want = set(L.get("lights", []))
        for o in lights: o.hide_render = o.name not in want
        bg.inputs["Strength"].default_value = WS if L.get("world") else 0
        hidden = [(bpy.data.objects[n], bpy.data.objects[n].hide_render) for n in L.get("hide", []) if n in bpy.data.objects]
        for o, was in hidden: o.hide_render = True
        for o in lights:
            if o.name in want:
                log("layer", name, "light", o.name, "dir", tuple(round(v, 3) for v in o.matrix_world.to_quaternion() @ Vector((0, 0, -1))))
        log("layer", name, "world", bool(L.get("world")), "hide", [o.name for o, was in hidden])
        np.save(os.path.join(OUT, "raw_%s.npy" % name), bake_layer(name))
        for o, was in hidden: o.hide_render = was
    for o in lights: o.hide_render = False
    bg.inputs["Strength"].default_value = WS
    for k in ("pos", "nrm"): np.save(os.path.join(OUT, f"raw_{k}.npy"), bake_guide(k))
json.dump(meta, open(os.path.join(OUT, "bake.json"), "w"))
for n, (rot, loc) in REST.items():
    bpy.data.objects[n].rotation_euler = rot; bpy.data.objects[n].location = loc
log("raw layers saved; run tools/lm_filter.py next")

# ---------------------------------------------------------------- 6. export
def mat_sat(m):
    if not m or not m.use_nodes: return 1.0
    for n in m.node_tree.nodes:
        if n.type == "HUE_SAT": return float(n.inputs["Saturation"].default_value)
    return 1.0

sat_cache = {}
for m in mats:
    img, tint, scale = mat_info(m)
    sat = mat_sat(m) if SCENE == "bedroom" else 1.0
    if scale is None:  # Poly Haven / flat / sheet materials: keep only the base colour (and its alpha)
        b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if b:
            for k in ("Normal", "Roughness", "Metallic", "Specular IOR Level", "Coat Normal"):
                if k in b.inputs:
                    for l in list(b.inputs[k].links): m.node_tree.links.remove(l)
        continue
    N = m.node_tree.nodes; L = m.node_tree.links; b = N["Principled BSDF"]
    for n in list(N):
        if n.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"): N.remove(n)
    if img:
        if img.size[0] > 1024: img.scale(1024, 1024)
        use_img = img
        if SCENE == "bedroom" and abs(sat - 1.0) > 1e-3 and img.size[0] > 0 and img.size[1] > 0:
            ckey = (img.name, round(sat, 3))
            if ckey not in sat_cache:
                w, h = img.size
                px = np.empty(w * h * 4, np.float32)
                img.pixels.foreach_get(px)
                rgba = px.reshape(-1, 4)
                srgb = rgba[:, :3]
                lin = np.where(srgb <= 0.04045, srgb / 12.92, np.power(np.clip((srgb + 0.055) / 1.055, 0.0, 2.0), 2.4))
                v = lin.max(axis=1, keepdims=True)
                lin = v * (1.0 - sat) + lin * sat
                out_srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(np.clip(lin, 0.0, 1.0), 1.0 / 2.4) - 0.055)
                rgba[:, :3] = np.clip(out_srgb, 0.0, 1.0); rgba[:, 3] = 1.0
                im2 = bpy.data.images.new(f"{m.name}_sat", w, h, alpha=False)
                im2.colorspace_settings.name = "sRGB"
                im2.pixels.foreach_set(rgba.ravel())
                im2.update(); im2.pack()
                sat_cache[ckey] = im2
            use_img = sat_cache[ckey]
        t = N.new("ShaderNodeTexImage"); t.image = use_img; L.new(t.outputs["Color"], b.inputs["Base Color"])
    m["tint"] = list(tint or (1, 1, 1))
for o in bpy.data.objects:
    if o.type == "MESH" and o.parent:
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
for o in list(bpy.data.objects):
    if o.type == "EMPTY": bpy.data.objects.remove(o)
stat = [o for o in bpy.data.objects if o.type == "MESH" and o.name not in DYNAMIC]
bpy.ops.object.select_all(action="DESELECT")
for o in stat: o.select_set(True)
root = bpy.data.objects.get("floor") or stat[0]; bpy.context.view_layer.objects.active = root
bpy.ops.object.join(); root.name = "static"
for o in bpy.data.objects:
    if o.type == "MESH":
        for u in o.data.uv_layers: u.active_render = u.name == "uv0" or u is o.data.uv_layers[0]
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, SCENE + ".gltf"), export_format="GLTF_SEPARATE", use_selection=False,
                          export_texcoords=True, export_normals=False, export_materials="EXPORT", export_extras=True,
                          export_image_format="AUTO", export_apply=True, export_lights=False, export_cameras=False, export_yup=True)
log("exported", [o.name for o in bpy.data.objects if o.type == "MESH"])
