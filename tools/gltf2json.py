"""glTF -> .json with the buffer embedded as a base64 data URI (2026-12-03, overnight P0).

Artifacts refuse .glb / .gltf / .bin at any contentType, so every model ships as plain glTF JSON with buffers[*].uri = data:...;
textures stay external jpg files next to it (the image uris are untouched). GLTFLoader decides by content (no 'glTF' magic -> JSON),
so the .json extension changes nothing for it.

usage: python -X utf8 tools/gltf2json.py <in.glb | in.gltf> <out.json>
Prints in/out bytes and verifies the round trip (decoded buffer == original bytes)."""
import sys, json, struct, base64, os

src, out = sys.argv[1], sys.argv[2]
raw = open(src, 'rb').read()
if raw[:4] == b'glTF':
    ver, total = struct.unpack_from('<II', raw, 4); assert ver == 2 and total == len(raw)
    o = 12; js = None; bins = []
    while o < len(raw):
        ln, ty = struct.unpack_from('<II', raw, o); body = raw[o + 8:o + 8 + ln]; o += 8 + ln
        if ty == 0x4E4F534A: js = json.loads(body.decode('utf-8'))
        elif ty == 0x004E4942: bins.append(body)
    assert js is not None and len(js.get('buffers', [])) == len(bins) == 1, 'expect one JSON + one BIN chunk'
    data = [bins[0][:js['buffers'][0]['byteLength']]]
else:
    js = json.loads(raw.decode('utf-8')); base = os.path.dirname(src); data = []
    for b in js['buffers']:
        assert not b['uri'].startswith('data:'); data.append(open(os.path.join(base, b['uri']), 'rb').read()); assert len(data[-1]) == b['byteLength']
for b, d in zip(js['buffers'], data):
    b['uri'] = 'data:application/octet-stream;base64,' + base64.b64encode(d).decode('ascii'); b['byteLength'] = len(d)
s = json.dumps(js, separators=(',', ':'), ensure_ascii=False)
open(out, 'w', encoding='utf-8', newline='').write(s)
back = json.loads(open(out, encoding='utf-8').read())
for b, d in zip(back['buffers'], data): assert base64.b64decode(b['uri'].split(',', 1)[1]) == d
for im in back.get('images', []): assert 'uri' not in im or not im['uri'].startswith('data:') and os.path.exists(os.path.join(os.path.dirname(out), im['uri'])), im
print(f"{src} {len(raw)} (+bin {sum(map(len, data)) if raw[:4] != b'glTF' else 0}) -> {out} {os.path.getsize(out)}")
