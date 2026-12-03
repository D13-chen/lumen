"""Before/after sheet: stacks pairs of images side by side (before | after) with a caption row each.
usage: python -X utf8 pair.py <out.png> <title> <before1> <after1> [<before2> <after2> ...]
"""
import sys
from PIL import Image, ImageDraw, ImageFont
out, title, files = sys.argv[1], sys.argv[2], sys.argv[3:]
pairs = [(files[i], files[i + 1]) for i in range(0, len(files), 2)]
ims = [(Image.open(a).convert("RGB"), Image.open(b).convert("RGB")) for a, b in pairs]
try: font = ImageFont.truetype("C:/Windows/Fonts/msjh.ttc", 18)
except OSError: font = ImageFont.load_default()
rows = []
for (a, b), (fa, fb) in zip(ims, pairs):
    w2 = min(a.width, 900); h = int(a.height * w2 / a.width)
    r = Image.new("RGB", (2 * w2 + 8, h + 26), (24, 24, 24)); d = ImageDraw.Draw(r)
    r.paste(a.resize((w2, h)), (0, 26)); r.paste(b.resize((w2, h)), (w2 + 8, 26))
    d.text((6, 3), "前 " + fa.replace("\\", "/").split("/")[-1], fill=(220, 220, 220), font=font)
    d.text((w2 + 14, 3), "後 " + fb.replace("\\", "/").split("/")[-1], fill=(220, 220, 220), font=font)
    rows.append(r)
sheet = Image.new("RGB", (max(r.width for r in rows), sum(r.height for r in rows) + 34), (16, 16, 16))
ImageDraw.Draw(sheet).text((8, 6), title, fill=(240, 240, 240), font=font)
y = 34
for r in rows: sheet.paste(r, (0, y)); y += r.height
sheet.save(out); print("saved", out, sheet.size)
