"""Draw the paper textures (Morse chart, grandfather's note) with PIL. usage: python -X utf8 night/tools/papers.py"""
import os, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "img")
R = random.Random(3)
def paper(w, h, tone=(226, 214, 186)):
    im = Image.new("RGB", (w, h), tone); px = im.load()
    for y in range(h):
        for x in range(w):
            n = R.randint(-7, 7); e = min(x, y, w - 1 - x, h - 1 - y); a = max(0, 18 - e) * .9
            r, g, b = px[x, y]; px[x, y] = (int(r + n - a), int(g + n - a * 1.1), int(b + n - a * 1.4))
    return im.filter(ImageFilter.GaussianBlur(.6))
INK = (38, 32, 28)
mono = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 30); title = ImageFont.truetype("C:/Windows/Fonts/georgiab.ttf", 46)
MORSE = {"A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.", "G": "--.", "H": "....", "I": "..", "J": ".---", "K": "-.-", "L": ".-..", "M": "--",
         "N": "-.", "O": "---", "P": ".--.", "Q": "--.-", "R": ".-.", "S": "...", "T": "-", "U": "..-", "V": "...-", "W": ".--", "X": "-..-", "Y": "-.--", "Z": "--..",
         "1": ".----", "2": "..---", "3": "...--", "4": "....-", "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----.", "0": "-----"}
im = paper(560, 760); d = ImageDraw.Draw(im)
d.text((280, 52), "MORSE CODE", font=title, fill=INK, anchor="mm"); d.line((60, 88, 500, 88), fill=INK, width=2)
def sym(x, y, code):
    for c in code:
        if c == ".": d.ellipse((x, y - 5, x + 10, y + 5), fill=INK); x += 18
        else: d.rounded_rectangle((x, y - 4, x + 30, y + 4), 3, fill=INK); x += 38
keys = list(MORSE)
for i, k in enumerate(keys):
    col, row = (0, i) if i < 18 else (1, i - 18)
    x = 50 + col * 260; y = 124 + row * 35
    if k.isdigit() and k in "4077": pass
    d.text((x, y), k, font=mono, fill=INK, anchor="lm"); sym(x + 34, y, MORSE[k])
im = im.rotate(.6, resample=Image.BICUBIC, fillcolor=(226, 214, 186)); im.save(os.path.join(OUT, "morse.png"))
# the note on the desk, handwritten (Kaiti if present)
hand = None
for f in ("C:/Windows/Fonts/kaiu.ttf", "C:/Windows/Fonts/msjh.ttc"):
    if os.path.exists(f): hand = ImageFont.truetype(f, 40); break
im = paper(620, 440, (232, 222, 196)); d = ImageDraw.Draw(im)
lines = ["給閣樓的下一個主人：", "", "收音機還能用。", "仔細聽它說的數字，", "箱子會為你打開。", "", "　　　　　　　— 爺爺"]
for i, t in enumerate(lines): d.text((48, 48 + i * 52), t, font=hand, fill=(30, 34, 58))
im = im.rotate(-.8, resample=Image.BICUBIC, fillcolor=(232, 222, 196)); im.save(os.path.join(OUT, "note.png"))
print("ok", os.listdir(OUT))
