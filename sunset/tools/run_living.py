"""Build + check the living room scene. usage: python -X utf8 tools/run_living.py  (exit 0 = both Blender runs succeeded)"""
import subprocess, sys, os
BL = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
here = os.path.dirname(os.path.abspath(__file__)); sun = os.path.dirname(here)
for args in (["-b", "--factory-startup", "--python-exit-code", "1", "-P", os.path.join(here, "build_living.py")],
             ["-b", os.path.join(sun, "src", "living.blend"), "--python-exit-code", "1", "-P", os.path.join(here, "check_living.py")]):
    r = subprocess.run([BL] + args, cwd=sun)
    if r.returncode: sys.exit(r.returncode)
print("run_living ok")
