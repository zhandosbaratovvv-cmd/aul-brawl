"""Render poses cropped and enlarged for close inspection: python3 zoom.py out.png"""
import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from PIL import Image
from model import Pose, build
from render import render
S = 128 / 176.0
W, H, OX, OY = 260, 230, 110, 220
POSES = [
    Pose(),
    Pose(lean=14, n_thigh=38, n_knee=40, f_thigh=-28, f_knee=70, n_arm=-30, n_elbow=60, f_arm=35, f_elbow=40, wind=1.0, y=-3, phase=1.0),
    Pose(lean=10, twist=-10, n_thigh=30, n_knee=10, f_thigh=-25, f_knee=12, n_arm=95, n_elbow=10, w_ang=20, f_arm=-30, f_elbow=30, wind=0.6),
]


def sheet(poses, k=4, path=None):
    ims = []
    for p in poses:
        prims, info = build(p)
        im = render(prims, W, H, OX, OY, S).image()
        bb = im.getbbox()
        ims.append(im.crop((bb[0] - 2, bb[1] - 2, bb[2] + 2, bb[3] + 2)))
    Wt = sum(i.width for i in ims) * k + 20 * len(ims)
    Ht = max(i.height for i in ims) * k
    out = Image.new('RGBA', (Wt, Ht), (200, 205, 215, 255))
    x = 0
    for im in ims:
        out.alpha_composite(im.resize((im.width * k, im.height * k), Image.NEAREST), (x, Ht - im.height * k)); x += im.width * k + 20
    out.save(path)
    return out.size


if __name__ == '__main__':
    print(sheet(POSES[:2], 4, sys.argv[1]))
