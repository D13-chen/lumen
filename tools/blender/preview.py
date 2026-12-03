"""Workbench preview of a Blender-made glb (shape check without the page): one PNG per named node, seen from 3/4 above and from the side.
usage: blender.exe --background --factory-startup --python preview.py -- <in.glb> <outdir> [node ...]"""
import bpy, sys, os, math
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]; GLB, OUT, NAMES = a[0], a[1], a[2:]
bpy.ops.wm.read_factory_settings(use_empty=True); os.makedirs(OUT, exist_ok=True)
bpy.ops.import_scene.gltf(filepath=GLB)
sc = bpy.context.scene; sc.render.engine = "BLENDER_WORKBENCH"; sc.render.resolution_x, sc.render.resolution_y = 900, 600
sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "SINGLE"; sh.single_color = (.8, .78, .72); sh.show_cavity = True; sh.cavity_type = "WORLD"
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
objs = [o for o in sc.objects if o.type == "MESH"]
for o in objs:
    if NAMES and o.name not in NAMES: continue
    for p in objs: p.hide_render = p is not o
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]; c = sum(bb, Vector()) / 8; r = max((v - c).length for v in bb)
    for tag, d in (("34", Vector((1, -1.3, .9))), ("side", Vector((0, -1, .08)))):
        cam.location = c + d.normalized() * r * 2.6; cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = 50; sc.render.filepath = os.path.join(OUT, f"{o.name}-{tag}.png"); bpy.ops.render.render(write_still=True)
print("preview done", OUT)
