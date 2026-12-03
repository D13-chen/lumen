"""Turn the working page into the form the Artifact tool publishes.

Usage: python -X utf8 artifact_build.py [src.html] [out.html]
Default: calibration/round2-threejs.html -> published/round2-threejs.html

The publisher wraps the file in its own <!doctype><html><head><body>, so this
drops those tags, keeps <title>/<style>/importmap at the top, and leaves the
page itself unchanged.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "calibration" / "round2-threejs.html"
out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "published" / src.name

s = src.read_text(encoding="utf-8")
for pat in (r"<!doctype html>\s*", r"<html[^>]*>\s*", r"<head>\s*", r"</head>\s*", r"<body>\s*",
            r"</body>\s*", r"</html>\s*", r'<meta charset="utf-8">\s*', r'<meta name="viewport"[^>]*>\s*'):
    s, n = re.subn(pat, "", s, count=1, flags=re.I)
    assert n == 1, pat
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(s, encoding="utf-8")
print(out, len(s.encode("utf-8")), "bytes")
