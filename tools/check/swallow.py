"""#83 swallowed-code check: a // comment at the end of a line that still holds statements (x = y; f(); ...) hid live code three times
(2026-12-07: the slippers were never added to the scene, a grab API call returned nothing, a gate line lost its next statements).
Flags any // comment containing ";" followed by an assignment or a call that itself ends in ";". usage: python -X utf8 swallow.py [file]"""
import re, sys
P = sys.argv[1] if len(sys.argv) > 1 else "../../calibration/round2-threejs.html"
CODE = re.compile(r";\s*[A-Za-z_$][\w$.\[\]]*(\s*[-+*/]?=\s*[^;=][^;]*|\s*\([^;]*\));")
hits = []
for i, l in enumerate(open(P, encoding="utf-8").read().splitlines(), 1):
    m = re.search(r"(?<![:'\"\x60])//(.*)$", l)
    if m and CODE.search(m.group(1)): hits.append(f"{i}: {m.group(1)[:120]}")
print("\n".join(hits)); print("swallowed", len(hits)); print("verdict PASS" if not hits else "verdict FAIL")
