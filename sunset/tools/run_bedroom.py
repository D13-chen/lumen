"""Build + check the bedroom scene. usage: python -X utf8 tools/run_bedroom.py  (exit 0 = both Blender runs succeeded)"""
import subprocess, sys, os
BL = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
here = os.path.dirname(os.path.abspath(__file__)); sun = os.path.dirname(here)
for args in (["-b", "--factory-startup", "-P", os.path.join(here, "build_bedroom.py")],
             ["-b", os.path.join(sun, "src", "bedroom.blend"), "-P", os.path.join(here, "check_bedroom.py")]):
    r = subprocess.run([BL] + args, cwd=sun)
    if r.returncode: sys.exit(r.returncode)
print("run_bedroom ok")
