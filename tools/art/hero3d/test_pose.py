"""Quick look: render a few poses large for inspection."""
import sys
import time
from PIL import Image
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from model import Pose, build
from render import render

H_PX = 128
SCALE = H_PX / 176.0
W, H = 230, 210
OX, OY = 95, 200

poses = {
    'idle': Pose(),
    'run_a': Pose(lean=14, n_thigh=38, n_knee=40, f_thigh=-28, f_knee=70, n_arm=-30, n_elbow=60, f_arm=35, f_elbow=40, wind=1.0, y=-3, phase=1.0),
    'attack': Pose(lean=10, twist=-10, n_thigh=30, n_knee=10, f_thigh=-25, f_knee=12, n_arm=95, n_elbow=10, w_ang=20, f_arm=-30, f_elbow=30, wind=0.6),
}
out = []
for name, p in poses.items():
    t0 = time.time()
    prims, info = build(p)
    fr = render(prims, W, H, OX, OY, SCALE)
    print(name, len(prims), 'prims', '%.2fs' % (time.time() - t0))
    out.append(fr.image())
k = 3
sheet = Image.new('RGBA', (W * k * len(out), H * k), (200, 205, 215, 255))
for n, im in enumerate(out):
    sheet.alpha_composite(im.resize((W * k, H * k), Image.NEAREST), (n * W * k, 0))
sheet.save(sys.argv[1] if len(sys.argv) > 1 else '/tmp/hero3d_test.png')
