"""Render the idle stance (frame 0 and 6) next to the old look for comparison."""
import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from PIL import Image
import anim
from export import render_frame, OX, OY
frames = anim.idle()
ims = []
for i in (0, 6):
    r = render_frame(('idle', i, frames[i]))
    im = Image.fromarray(r['rgba'], 'RGBA')
    bb = im.getbbox()
    ims.append(im.crop((bb[0] - 2, bb[1] - 2, bb[2] + 2, OY + 2)))
k = 4
W = sum(i.width for i in ims) * k + 20
H = max(i.height for i in ims) * k
out = Image.new('RGBA', (W, H), (70, 74, 92, 255))
x = 0
for im in ims:
    out.alpha_composite(im.resize((im.width * k, im.height * k), Image.NEAREST), (x, H - im.height * k)); x += im.width * k + 20
out.save(sys.argv[1])
print(out.size)
