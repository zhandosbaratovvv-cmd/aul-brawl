"""Key-frame overview image for the hero package: python3 keyframes.py ART_DIR"""
import json
import os
import sys
from PIL import Image, ImageDraw, ImageFont

d_ = sys.argv[1] if len(sys.argv) > 1 else '.'
m = json.load(open(os.path.join(d_, 'hero.json')))
sheet = Image.open(os.path.join(d_, 'hero_sheet.png'))
F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 20)
picks = [('idle', 0, 'стойка'), ('run', 1, 'бег'), ('run', 7, 'бег'), ('jump', 3, 'прыжок'), ('fall', 1, 'падение'),
         ('attack1', 3, 'удар 1'), ('attack2', 3, 'удар 2'), ('attack3', 5, 'удар 3'), ('roll', 4, 'кувырок'),
         ('ledge_hang', 0, 'зацеп'), ('ledge_climb', 4, 'подтягивание'), ('dash', 1, 'рывок')]
k = 3
cells = []
for name, i, label in picks:
    f = m['animations'][name]['frames'][i]
    x, y, w, h = f['rect']
    cells.append((sheet.crop((x, y, x + w, y + h)), f['pivot'][0], f['pivot'][1], label))
above = max(c[2] for c in cells)
below = max(max(c[0].height - c[2] for c in cells), 0)
cw = [max(c[0].width, 60) for c in cells]
W = sum(w * k + 24 for w in cw) + 24
Hh = (above + below) * k + 80
bg = Image.new('RGB', (W, Hh), (46, 50, 66))
d = ImageDraw.Draw(bg)
gy = 30 + above * k
d.rectangle([0, gy, W, Hh], fill=(32, 34, 46))
x = 24
for (im, px_, py_, label), w in zip(cells, cw):
    big = im.resize((im.width * k, im.height * k), Image.NEAREST)
    bg.paste(big, (x + (w * k - big.width) // 2, gy - py_ * k), big)
    tw = d.textlength(label, font=F)
    d.text((x + (w * k - tw) / 2, Hh - 36), label, font=F, fill=(230, 226, 214))
    x += w * k + 24
bg.save(os.path.join(d_, 'hero_keyframes.png'))
print(bg.size)
