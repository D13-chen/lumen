"""Re-render the preview views of night/src/attic.blend with other light settings (no rebuild).
usage: blender.exe --background night/src/attic.blend --python night/tools/relight.py -- <outdir> moon world lamp exposure [samples] [res%] [views]"""
import bpy, sys, os
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]; OUT = a[0]; MOON, WORLD, LAMP, EXPO = map(float, a[1:5]); SAMP = int(a[5]) if len(a) > 5 else 48; PCT = int(a[6]) if len(a) > 6 else 50
ONLY = a[7].split(",") if len(a) > 7 else None
SC = bpy.context.scene
pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "CUDA"; pr.get_devices()
for d in pr.devices: d.use = d.type == "CUDA"
SC.cycles.device = "GPU"; SC.cycles.samples = SAMP; SC.cycles.use_denoising = True
import math
md = Vector(tuple(map(float, os.environ.get("MOONDIR", ".62,.12,-.78").split(",")))).normalized(); bpy.data.objects["moon"].rotation_euler = (-md).to_track_quat("Z", "Y").to_euler()
bpy.data.objects["moon"].data.energy = MOON; SC.world.node_tree.nodes["Background"].inputs["Strength"].default_value = WORLD; SC.view_settings.exposure = EXPO
lamp = bpy.data.objects["lamp_light"]
cam = bpy.data.objects.get("cam") or bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
if cam.name not in SC.collection.objects: SC.collection.objects.link(cam)
SC.camera = cam; cam.data.lens = 20; SC.render.resolution_x, SC.render.resolution_y = 1280, 720; SC.render.resolution_percentage = PCT
VIEWS = {"a_back_to_window": ((.3, -2.2, 1.55), (0, 3, 1.2)), "b_desk_to_bed": ((-.4, 2.0, 1.55), (.9, -1.2, .6)),
         "c_bed_moon": ((-.7, 1.0, 1.6), (1.3, -.8, .5)), "d_chest": ((.4, .6, 1.55), (-1.5, -.7, .4)), "e_desk": ((.1, 1.5, 1.5), (0, 3, .9))}
os.makedirs(OUT, exist_ok=True)
for state, le in (("off", 0), ("on", LAMP)):
    lamp.data.energy = le
    for nm, (p, t) in VIEWS.items():
        if ONLY and nm[0] not in ONLY: continue
        cam.location = p; cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
        SC.render.filepath = os.path.join(OUT, f"{nm}_{state}.png"); bpy.ops.render.render(write_still=True)
print("done")
