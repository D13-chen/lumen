"""Static check of tools/bake.py SCENES (no Blender needed). usage: python -X utf8 tools/check_bake_cfg.py"""
import ast, os, sys
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bake.py"); src = open(p, encoding="utf-8").read()
tree = ast.parse(src); sc = None
for n in tree.body:
    if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "SCENES" for t in n.targets): sc = ast.literal_eval(n.value)
assert sc, "SCENES not found / not a literal"
for k in ("attic", "cellar", "bedroom", "living"): assert k in sc, "missing scene " + k
b = sc["bedroom"]
for k in ("LAYERS", "OPEN", "ROOM", "DYNAMIC", "SPLIT"): assert k in b, "bedroom missing " + k
assert set(b["LAYERS"]) == {"moon", "lamp"}, b["LAYERS"]
l = sc["living"]
for k in ("LAYERS", "OPEN", "ROOM", "DYNAMIC", "SPLIT"): assert k in l, "living missing " + k
assert set(l["LAYERS"]) == {"moon", "lamp"}, l["LAYERS"]
assert set(l["LAYERS"]["moon"]["lights"]) == {"sun", "sky_fill"} and l["LAYERS"]["moon"]["world"] is True, l["LAYERS"]["moon"]
assert set(l["LAYERS"]["lamp"]["lights"]) == {"living_lamp"} and l["LAYERS"]["lamp"]["world"] is False, l["LAYERS"]["lamp"]
assert "tv_door" in l["DYNAMIC"] and "tv_door" in l["SPLIT"] and "tv_door" in l["OPEN"], "living tv_door"
assert "sofa" not in l["DEC"], "living sofa must not be decimated"
for bad in ('objects["lamp_light"]', "objects['lamp_light']", 'objects["moon"]', "objects['moon']"): assert bad not in src, "hardcoded " + bad
assert "attic" in sc and "cellar" in sc and sc["cellar"].get("OPEN") == {"cab_door": -1.4}, "cellar changed"
print("bake cfg ok"); print(b); print(l)
