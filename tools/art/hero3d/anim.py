"""Animation definitions for the hero.

Each animation is a list of frames; a frame is a dict with
  pose   - model.Pose
  roll   - optional whole-body rotation (deg, + = counter-clockwise) about the body centre
  smear  - optional (from_deg, to_deg) weapon arc drawn behind the blade on this frame
  active - True when the weapon hurts (attack hitbox exported)
  ground - True to pin the lowest foot to the ground (default for ground animations)
Keyframes are authored as sparse dicts and interpolated with Catmull-Rom splines, the way
3D animators block key poses first and add in-betweens once the motion reads."""
import math
from model import Pose

NUM = ['x', 'y', 'pelvis', 'lean', 'twist', 'head', 'n_thigh', 'n_knee', 'n_foot', 'f_thigh', 'f_knee', 'f_foot',
       'n_arm', 'n_elbow', 'f_arm', 'f_elbow', 'w_ang', 'wind', 'phase', 'lift', 'mouth', 'brow', 'roll',
       'ikn_x', 'ikn_y', 'ikf_x', 'ikf_y']
BASE = dict(x=0.0, y=0.0, pelvis=0.0, lean=4.0, twist=0.0, head=0.0, n_thigh=4.0, n_knee=6.0, n_foot=0.0,
            f_thigh=-4.0, f_knee=6.0, f_foot=0.0, n_arm=8.0, n_elbow=18.0, f_arm=-10.0, f_elbow=14.0,
            w_ang=-38.0, wind=0.15, phase=0.0, lift=0.0, mouth=0.0, brow=0.0, roll=0.0)


def _cr(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)


def sample(keys, t, loop=False, smooth=True):
    """keys: list of (time, dict) with full parameter dicts; returns the dict at time t."""
    times = [k[0] for k in keys]
    if loop:
        t = t % 1.0
    n = len(keys)
    i = 0
    while i < n - 1 and times[i + 1] <= t:
        i += 1
    if not loop and i >= n - 1:
        return dict(keys[-1][1])
    j = (i + 1) % n
    t0 = times[i]
    t1 = times[j] if j > i else times[j] + 1.0
    if loop and t < t0:
        t += 1.0
    u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
    out = {}
    for k in keys[i][1]:
        a = keys[i][1][k]
        b = keys[j][1][k]
        if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
            out[k] = a if u < 0.5 else b
            continue
        if smooth:
            ip = (i - 1) % n if loop else max(i - 1, 0)
            jn = (j + 1) % n if loop else min(j + 1, n - 1)
            out[k] = _cr(keys[ip][1][k], a, b, keys[jn][1][k], u)
        else:
            out[k] = a + (b - a) * u
    return out


def full(d, base=None):
    out = dict(BASE if base is None else base)
    out.update(d)
    return out


def to_pose(d, **extra):
    kw = {k: v for k, v in d.items() if k in NUM and not k.startswith('ik')}
    kw.pop('roll', None)
    if 'ikn_x' in d:
        kw['feet_ik'] = {'near': (d['ikn_x'], d['ikn_y']), 'far': (d['ikf_x'], d['ikf_y'])}
    for k in ('weapon', 'w_hand', 'blink'):
        if k in d:
            kw[k] = d[k]
    kw.update(extra)
    return Pose(**kw)


def keyed(keys, n, loop=False, base=None, flags=None):
    """keys: list of (time, sparse dict).  Missing params carry over from the previous key."""
    filled = []
    cur = dict(BASE if base is None else base)
    for t, d in keys:
        cur = dict(cur)
        cur.update(d)
        filled.append((t, cur))
    frames = []
    for i in range(n):
        t = i / n if loop else (i / (n - 1) if n > 1 else 0.0)
        d = sample(filled, t, loop)
        fr = {'pose': to_pose(d), 'roll': d.get('roll', 0.0)}
        if flags and i in flags:
            fr.update(flags[i])
        frames.append(fr)
    return frames


# ---------------------------------------------------------------- run: procedural gait

# one leg over a stride, psi 0 = heel strike in front
LEG_RUN = [
    (0.00, 30, 14, 12),     # contact, toes up
    (0.12, 16, 34, 2),      # loading
    (0.25, 0, 30, -4),      # mid-stance
    (0.38, -22, 16, -16),   # push
    (0.50, -34, 38, -34),   # toe-off
    (0.62, -16, 104, -28),  # heel kick
    (0.75, 18, 112, -12),   # swing through
    (0.88, 44, 62, 6),      # reach
]


def _leg_at(psi):
    keys = [(t, {'th': a, 'kn': b, 'ft': c}) for t, a, b, c in LEG_RUN]
    d = sample(keys, psi, loop=True)
    return d['th'], d['kn'], d['ft']


def run(n=12):
    frames = []
    for i in range(n):
        psi = i / n
        th_n, kn_n, ft_n = _leg_at(psi)
        th_f, kn_f, ft_f = _leg_at(psi + 0.5)
        swing = math.sin(2 * math.pi * (psi + 0.06))
        p = full(dict(
            lean=17 + 2 * math.cos(4 * math.pi * psi), head=11, twist=7 * swing,
            n_thigh=th_n, n_knee=kn_n, n_foot=ft_n, f_thigh=th_f, f_knee=kn_f, f_foot=ft_f,
            # arms pump against the legs; the near hand trails the sword behind
            n_arm=-34 * swing + 4, n_elbow=78 + 18 * max(0, swing),
            f_arm=34 * swing + 6, f_elbow=84 + 18 * max(0, -swing),
            w_ang=208 - 18 * swing,
            wind=1.15, phase=4 * math.pi * psi, lift=0.0,
        ))
        # flight bob: highest just after each toe-off, lowest at mid-stance
        flight = max(0.0, math.cos(4 * math.pi * (psi - 0.45))) * 3.5
        frames.append({'pose': to_pose(p), 'ground': True, 'air': flight})
    return frames


# ---------------------------------------------------------------- the set

def idle(n=12):
    """Ready stance: knees bent, feet wide, hips low, chest over the front knee, blade low and forward."""
    frames = []
    for i in range(n):
        t = i / n
        s = math.sin(2 * math.pi * t)
        c = math.cos(2 * math.pi * t)
        p = full(dict(STANCE, y=STANCE['y'] + 1.1 * s, lean=STANCE['lean'] + 1.4 * s, head=STANCE['head'] + 0.8 * c,
                      n_arm=STANCE['n_arm'] + 2.5 * s, n_elbow=STANCE['n_elbow'] + 2 * c, w_ang=STANCE['w_ang'] + 3 * s,
                      f_arm=STANCE['f_arm'] + 3 * s, f_elbow=STANCE['f_elbow'] - 2 * c,
                      phase=2 * math.pi * t, lift=0.05 * s))
        if i == 9:
            p['blink'] = True
        frames.append({'pose': to_pose(p), 'ground': True})
    return frames


STANCE = dict(ikn_x=21, ikn_y=0, ikf_x=-27, ikf_y=1.5, n_foot=3, f_foot=-15, y=-6.5, pelvis=4, lean=9, twist=-10, head=4,
              n_arm=22, n_elbow=46, w_ang=-22, f_arm=30, f_elbow=64, wind=0.22)


def jump():
    keys = [
        (0.0, dict(y=6, lean=8, head=6, n_thigh=14, n_knee=18, f_thigh=-22, f_knee=26, n_arm=70, n_elbow=40, w_ang=60,
                   f_arm=-50, f_elbow=30, wind=0.5, lift=-0.7, phase=0.0)),
        (0.4, dict(y=10, n_thigh=40, n_knee=70, f_thigh=0, f_knee=70, n_arm=110, n_elbow=30, w_ang=80, f_arm=-30, lift=-0.5, phase=1.2)),
        (1.0, dict(y=12, lean=6, n_thigh=56, n_knee=100, f_thigh=24, f_knee=104, n_arm=125, n_elbow=28, w_ang=95, f_arm=-10,
                   f_elbow=50, lift=-0.2, phase=2.4)),
    ]
    return keyed(keys, 4)


def apex():
    keys = [
        (0.0, dict(y=12, lean=6, head=4, n_thigh=56, n_knee=100, f_thigh=24, f_knee=104, n_arm=125, n_elbow=28, w_ang=95,
                   f_arm=-10, f_elbow=50, wind=0.4, lift=0.0, phase=2.4)),
        (1.0, dict(y=10, lean=4, n_thigh=40, n_knee=80, f_thigh=10, f_knee=70, n_arm=130, n_elbow=24, w_ang=110,
                   f_arm=20, f_elbow=40, lift=0.45, phase=3.6)),
    ]
    return keyed(keys, 3)


def fall(n=4):
    frames = []
    for i in range(n):
        t = i / n
        s = math.sin(2 * math.pi * t)
        p = full(dict(y=6, lean=2, head=-4, n_thigh=22 + 6 * s, n_knee=34 - 8 * s, f_thigh=-12 - 6 * s, f_knee=46 + 8 * s,
                      n_foot=-14, f_foot=-20, n_arm=138 + 6 * s, n_elbow=20, w_ang=118 + 4 * s, f_arm=120 - 6 * s, f_elbow=30,
                      wind=0.35, lift=1.1, phase=2 * math.pi * t * 2))
        frames.append({'pose': to_pose(p)})
    return frames


def land():
    keys = [
        (0.0, dict(STANCE, y=-20, lean=22, head=6, ikn_x=14, ikf_x=-12, n_arm=40, n_elbow=40, w_ang=-20, f_arm=-30, f_elbow=40, lift=0.6, wind=0.3)),
        (0.35, dict(STANCE, y=-15, lean=16, n_arm=30, w_ang=-28, lift=0.2)),
        (1.0, dict(STANCE)),
    ]
    return [dict(f, ground=True) for f in keyed(keys, 4)]


def roll(n=10):
    tuck = dict(y=-26, lean=52, head=-22, n_thigh=100, n_knee=140, f_thigh=88, f_knee=146, n_foot=-20, f_foot=-20,
                n_arm=70, n_elbow=110, w_ang=200, f_arm=50, f_elbow=120, wind=0.8)
    frames = []
    for i in range(n):
        t = i / (n - 1)
        if i == 0:
            d = full(dict(STANCE, y=-14, lean=26, head=-8, n_arm=40, n_elbow=60, w_ang=190, ikn_x=16, ikf_x=-10, wind=0.6))
            r = 0.0
        elif i == n - 1:
            d = full(dict(STANCE, y=-12, lean=20, head=4, n_arm=30, n_elbow=50, w_ang=-20, wind=0.6))
            r = 0.0
        else:
            u = (i - 1) / (n - 3)
            d = full(dict(tuck, phase=u * 6.0, lift=0.4 * math.sin(u * math.pi)))
            r = -360.0 * u
        frames.append({'pose': to_pose(d), 'roll': r, 'ground': True})
    return frames


def attack1():
    keys = [
        (0.00, dict(STANCE, lean=0, twist=-22, n_arm=150, n_elbow=50, w_ang=150, f_arm=-25, f_elbow=40, ikn_x=14, ikf_x=-16, y=-6, head=-3, brow=1)),
        (0.14, dict(n_arm=168, n_elbow=56, w_ang=172, twist=-30, lean=-2, y=-7)),
        (0.30, dict(n_arm=110, n_elbow=22, w_ang=96, twist=-6, lean=8, y=-8, ikn_x=20, mouth=0.4)),
        (0.44, dict(n_arm=42, n_elbow=8, w_ang=2, twist=14, lean=17, y=-10, ikn_x=26, ikf_x=-18, f_arm=-60, mouth=0.7, wind=0.6)),
        (0.58, dict(n_arm=-6, n_elbow=10, w_ang=-46, twist=20, lean=20, y=-11, mouth=0.3)),
        (0.72, dict(n_arm=-2, w_ang=-44, twist=16, lean=16, y=-9, mouth=0.0)),
        (0.86, dict(n_arm=6, n_elbow=20, w_ang=-42, twist=6, lean=9, y=-5, ikn_x=16, ikf_x=-12, f_arm=-20, wind=0.3)),
        (1.00, dict(STANCE)),
    ]
    flags = {2: {'smear': (172, 96), 'active': True}, 3: {'smear': (96, 2), 'active': True}, 4: {'smear': (2, -46), 'active': True}}
    return [dict(f, ground=True) for f in keyed(keys, 8, flags=flags)]


def attack2():
    keys = [
        (0.00, dict(STANCE, lean=14, twist=14, n_arm=-40, n_elbow=20, w_ang=212, f_arm=30, f_elbow=60, ikn_x=10, ikf_x=-14, y=-8, brow=1)),
        (0.14, dict(n_arm=-54, w_ang=224, lean=16, y=-10, twist=18)),
        (0.30, dict(n_arm=18, n_elbow=12, w_ang=330, lean=10, twist=4, y=-8, ikn_x=18, mouth=0.4)),
        (0.44, dict(n_arm=112, n_elbow=6, w_ang=70, lean=0, twist=-14, y=-3, ikn_x=24, ikf_x=-14, f_arm=-40, mouth=0.8, wind=0.6, lift=-0.4)),
        (0.58, dict(n_arm=150, n_elbow=10, w_ang=112, lean=-4, twist=-18, y=-2, mouth=0.3, lift=0.0)),
        (0.72, dict(n_arm=120, n_elbow=30, w_ang=100, lean=0, twist=-10, y=-4, mouth=0.0)),
        (0.86, dict(n_arm=40, n_elbow=30, w_ang=20, lean=4, twist=-4, y=-4, ikn_x=16, ikf_x=-12, f_arm=-20, wind=0.3)),
        (1.00, dict(STANCE)),
    ]
    flags = {2: {'smear': (224, 330), 'active': True}, 3: {'smear': (-30, 70), 'active': True}, 4: {'smear': (70, 112), 'active': True}}
    return [dict(f, ground=True) for f in keyed(keys, 8, flags=flags)]


def attack3():
    keys = [
        (0.00, dict(STANCE, y=-16, lean=22, twist=-18, n_arm=80, n_elbow=40, w_ang=165, f_arm=-40, f_elbow=40, ikn_x=14, ikf_x=-14, head=4, brow=1)),
        (0.11, dict(y=-20, lean=26, n_arm=95, w_ang=175)),
        (0.22, dict(y=20, lean=-4, head=10, n_arm=172, n_elbow=20, w_ang=128, twist=-22, f_arm=40, ikn_x=10, ikn_y=22, ikf_x=-10, ikf_y=16,
                    lift=-0.6, wind=0.5, mouth=0.5)),
        (0.33, dict(y=26, lean=-10, n_arm=184, n_elbow=14, w_ang=100, twist=-24, ikn_y=26, ikf_y=22, lift=-0.2)),
        (0.44, dict(y=10, lean=18, n_arm=70, n_elbow=6, w_ang=18, twist=6, ikn_x=20, ikn_y=10, ikf_x=-14, ikf_y=10, lift=0.5, mouth=0.9)),
        (0.55, dict(y=-18, lean=34, head=-6, n_arm=-8, n_elbow=8, w_ang=-62, twist=12, ikn_x=24, ikn_y=0, ikf_x=-20, ikf_y=0,
                    f_arm=-70, lift=0.9, wind=0.8, mouth=1.0)),
        (0.66, dict(y=-19, lean=35, w_ang=-64, lift=0.6, mouth=0.6)),
        (0.78, dict(y=-15, lean=28, n_arm=0, w_ang=-56, twist=8, lift=0.2, mouth=0.0)),
        (0.89, dict(y=-8, lean=14, n_arm=8, n_elbow=20, w_ang=-46, twist=0, ikn_x=16, ikf_x=-12, f_arm=-20, wind=0.3)),
        (1.00, dict(STANCE)),
    ]
    flags = {4: {'smear': (100, 18), 'active': True}, 5: {'smear': (18, -62), 'active': True}, 6: {'active': True}}
    frames = keyed(keys, 10, flags=flags)
    for i, f in enumerate(frames):
        f['ground'] = i not in (2, 3, 4)
    return frames


def hurt():
    keys = [
        (0.0, dict(STANCE, lean=-16, head=-12, twist=12, n_arm=60, n_elbow=60, w_ang=40, f_arm=50, f_elbow=50, y=-5, mouth=0.8, brow=1,
                   ikn_x=8, ikf_x=-14, wind=0.6, lift=0.4)),
        (0.33, dict(lean=-20, head=-14, n_arm=70, f_arm=60, y=-7, mouth=0.6)),
        (1.0, dict(STANCE, mouth=0.0, brow=0)),
    ]
    return [dict(f, ground=True) for f in keyed(keys, 4)]


def death(n=10):
    frames = []
    for i in range(n):
        if i < 2:
            d = full(dict(STANCE, lean=-20, head=-14, twist=12, n_arm=70, n_elbow=60, w_ang=40, f_arm=60, f_elbow=50, y=-7, mouth=0.8, brow=1,
                          wind=0.6, lift=0.4))
            r = 0.0
        elif i < 4:
            k = (i - 1) / 3
            d = full(dict(STANCE, y=-26 * k - 7, lean=10 * k, head=-20, n_arm=20, n_elbow=40, w_ang=-60, f_arm=-10, f_elbow=40,
                          ikn_x=14, ikf_x=-18, mouth=0.4))
            r = 0.0
        else:
            k = min(1.0, (i - 3) / 5)
            ease = 1 - (1 - k) ** 2
            d = full(dict(y=-34, lean=14 - 10 * ease, head=-24 + 14 * ease, n_thigh=80 - 62 * ease, n_knee=120 - 104 * ease,
                          f_thigh=60 - 50 * ease, f_knee=130 - 112 * ease, n_foot=20 * ease, f_foot=24 * ease,
                          n_arm=-20 + 40 * ease, n_elbow=30, w_ang=-80, f_arm=-40 + 50 * ease, f_elbow=20,
                          wind=0.2, lift=-0.4 * ease, mouth=0.0, blink=(i >= 6)))
            r = 84 * ease
        frames.append({'pose': to_pose(d), 'roll': r, 'ground': True})
    return frames


def wall(n=4):
    frames = []
    for i in range(n):
        t = i / n
        s = math.sin(2 * math.pi * t)
        d = full(dict(lean=-4, head=-8, n_arm=104, n_elbow=28, f_arm=40, f_elbow=40, w_hand='far', w_ang=-96,
                      n_thigh=46, n_knee=70, n_foot=40, f_thigh=8 + 3 * s, f_knee=40, f_foot=-10, wind=0.3, lift=1.2,
                      phase=2 * math.pi * t * 2, y=4))
        frames.append({'pose': to_pose(d)})
    return frames


def hang(n=6):
    frames = []
    for i in range(n):
        t = i / n
        s = math.sin(2 * math.pi * t)
        d = full(dict(lean=-2 + 1.5 * s, head=10, n_arm=170, n_elbow=6, f_arm=174, f_elbow=4, weapon='none',
                      n_thigh=6 + 6 * s, n_knee=14 + 6 * s, f_thigh=-4 - 6 * s, f_knee=20 - 4 * s, n_foot=-20, f_foot=-24,
                      wind=0.2, lift=0.1, phase=2 * math.pi * t))
        frames.append({'pose': to_pose(d, weapon='none'), 'ledge': True})
    return frames


def climb():
    keys = [
        (0.00, dict(lean=-2, head=10, n_arm=170, n_elbow=6, f_arm=174, f_elbow=4, n_thigh=6, n_knee=14, f_thigh=-4, f_knee=20, y=0, x=0)),
        (0.25, dict(lean=10, head=12, n_arm=120, n_elbow=70, f_arm=126, f_elbow=70, n_thigh=50, n_knee=90, f_thigh=10, f_knee=40, y=40, x=4)),
        (0.50, dict(lean=34, head=6, n_arm=40, n_elbow=80, f_arm=50, f_elbow=80, n_thigh=96, n_knee=130, f_thigh=30, f_knee=90, y=82, x=12)),
        (0.75, dict(lean=26, head=4, n_arm=10, n_elbow=40, f_arm=10, f_elbow=40, n_thigh=70, n_knee=100, f_thigh=-10, f_knee=60, y=104, x=22)),
        (1.00, dict(STANCE, y=118, x=30, ikn_x=41, ikn_y=120, ikf_x=21, ikf_y=120)),
    ]
    frames = keyed(keys, 8)
    for f in frames:
        f['pose'].weapon = 'none'
        f['ledge'] = True
    return frames


def dash(n=4):
    frames = []
    for i in range(n):
        t = i / n
        d = full(dict(lean=46, head=24, n_thigh=-10, n_knee=60, f_thigh=-40, f_knee=40, n_foot=-30, f_foot=-30,
                      n_arm=-60, n_elbow=20, w_ang=196, f_arm=-40, f_elbow=30, wind=1.5, phase=2 * math.pi * t * 2, y=8))
        frames.append({'pose': to_pose(d)})
    return frames


ANIMS = {
    'idle': (idle, 10, True),
    'run': (run, 20, True),
    'jump': (jump, 14, False),
    'apex': (apex, 12, False),
    'fall': (fall, 10, True),
    'land': (land, 16, False),
    'roll': (roll, 26, False),
    'attack1': (attack1, 18, False),
    'attack2': (attack2, 18, False),
    'attack3': (attack3, 16, False),
    'hurt': (hurt, 12, False),
    'death': (death, 10, False),
    'wall_slide': (wall, 8, True),
    'ledge_hang': (hang, 6, True),
    'ledge_climb': (climb, 20, False),
    'dash': (dash, 20, True),
}
