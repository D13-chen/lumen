"""Syntax check for web/index.html: extracts the module <script>, runs node --check, and (T1a) checks the title and that the attic/cellar story text is gone.
usage: python -X utf8 tools/check_js.py [web/index.html] [--skeleton]"""
import re, sys, os, subprocess, tempfile
args = [a for a in sys.argv[1:] if not a.startswith("--")]
p = args[0] if args else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "index.html")
h = open(p, encoding="utf-8").read()
m = re.findall(r'<script type="module">(.*?)</script>', h, re.S); assert m, "no module script"
t = os.path.join(tempfile.gettempdir(), "sunset_check.mjs"); open(t, "w", encoding="utf-8").write(m[-1])
r = subprocess.run(["node", "--check", t], capture_output=True, text=True); print(r.stderr or "node --check ok")
assert r.returncode == 0, "syntax error"
if "--skeleton" in sys.argv:
    assert "<title>日落之前</title>" in h, "title"
    for bad in ["閣樓", "地窖", "morse", "Morse", "trapdoor", "treasure_chest", "cellar", "attic.json", "雨夜"]:
        assert bad not in h, "leftover: " + bad
    for need in ["ovT", "#act", "joy", "collide", "lm_moon", "lm_lamp"]:
        assert need in h, "missing: " + need
    print("skeleton ok")
