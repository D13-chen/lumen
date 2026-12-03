# usage: python -X utf8 apply.py <patch.json> <file.html> [--dry]
# CRLF-aware: matches on LF-normalised text, asserts each OLD occurs exactly once, writes back with the file's own line endings
import sys, json
pf, f = sys.argv[1], sys.argv[2]; dry = '--dry' in sys.argv
raw = open(f, 'rb').read().decode('utf-8'); crlf = '\r\n' in raw; t = raw.replace('\r\n', '\n')
for a, b in json.load(open(pf, encoding='utf-8'))['rep']:
    n = t.count(a); assert n == 1, (n, a[:80]); t = t.replace(a, b)
if crlf: t = t.replace('\n', '\r\n')
if dry: print('dry run ok,', len(json.load(open(pf, encoding="utf-8"))['rep']), 'replacements')
else: open(f + '.new', 'wb').write(t.encode('utf-8')); print('wrote', f + '.new', '(check it, then move it over the original)')
