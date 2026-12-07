"""Publish file list (2026-12-03 overnight): every same-origin file the page fetches, desktop and phone (390x844 DPR3 touch -> tier 512),
waiting until window.__r2.ready, plus a walk-mode entry so walk-only assets load. Writes a JSON map {published path: source path} for the
Artifact `files` field (sources relative to the repo root's calibration/ server root are mapped back to repo paths) and fails on any
.glb/.gltf/.bin or non-200 response.
usage: python -X utf8 pubfiles.py <out.json> [url]"""
import sys, json, os
from urllib.parse import urlparse, unquote
from playwright.sync_api import sync_playwright
out = sys.argv[1]; url = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8772/round2-threejs.html"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
got, bad = {}, []
def rec(r):
    u = urlparse(r.url)
    if u.hostname != "localhost": return
    p = unquote(u.path).lstrip("/")
    if p.endswith(".html") or not p: return
    if r.status not in (200, 304): bad.append((r.status, p))
    got[p] = got.get(p, 0) + 1
with sync_playwright() as pw:
    b = pw.chromium.launch(channel=os.environ.get("LUMEN_BROWSER", "msedge" if os.name == "nt" else "chrome"))
    for kw in ({"viewport": {"width": 1280, "height": 900}}, {"viewport": {"width": 390, "height": 844}, "device_scale_factor": 3, "has_touch": True, "is_mobile": True}):
        c = b.new_context(**kw); pg = c.new_page(); pg.on("response", rec)
        # #54: the live artifact frame sends connect-src without data:, so fetch(data:...) fails there; serve the page the same way here
        pg.route("**/*.html", lambda rt: (lambda r: rt.fulfill(response=r, headers={**r.headers, "content-security-policy": "connect-src 'self'"}))(rt.fetch()))
        pg.goto(url); pg.wait_for_function("window.__r2 && (window.__r2.ready || window.__r2.error)", timeout=90000)
        er = pg.evaluate("window.__r2.error || ''")
        if er: bad.append(("page error", er[:160]))
        try: pg.evaluate("window.__r2.set({walk: true})")
        except Exception as e: print("walk entry:", str(e)[:120])
        pg.wait_for_timeout(8000); c.close()
    b.close()
files = {}
for p in sorted(got):
    src = p if p.startswith("assets/") else os.path.join("calibration", p)  # calibration/assets is a symlink to assets/: publish the real files
    if not os.path.exists(os.path.join(ROOT, src)): bad.append(("missing", p))
    files[p] = src.replace("\\", "/")
bin_ = [p for p in files if p.endswith((".glb", ".gltf", ".bin"))]
json.dump(files, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
tot = sum(os.path.getsize(os.path.join(ROOT, s)) for s in files.values())
print(f"files {len(files)} bytes {tot:,} | binary-model files {bin_} | bad {bad}")
print("verdict", "PASS" if not bin_ and not bad and len(files) < 254 else "FAIL")
