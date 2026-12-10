"""Serve sunset/web on 8792, run livetest.py, stop the server. exit 0 only if the VERDICT line says PASS.
usage: python -X utf8 tools/run_livetest.py"""
import subprocess, sys, os, time, urllib.request
here = os.path.dirname(os.path.abspath(__file__)); web = os.path.join(os.path.dirname(here), "web")
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8792", "--directory", web], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(30):
        try: urllib.request.urlopen("http://localhost:8792/", timeout=2); break
        except Exception: time.sleep(.3)
    r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(here, "livetest.py")], capture_output=True, text=True, encoding="utf-8")
    print(r.stdout[-6000:]); print(r.stderr[-1500:])
    ok = "VERDICT PASS" in r.stdout and "FAIL " not in r.stdout
    sys.exit(0 if ok and r.returncode == 0 else 1)
finally:
    srv.terminate()
