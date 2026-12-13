"""The hero model, built from SDF primitives on a simple skeleton.

Design (from the character sheet): spiky black hair, cream headband knotted at the back with
two loose ends, long red scarf wrapped twice with two tails, open navy jacket with puffy
sleeves, rolled cuffs and a short flared hem over a cream wrap shirt, cream sash tied at the
hip, baggy charcoal trousers gathered by cream bandage wraps, brown boots with ankle straps.

Proportions are lanky-heroic: about 7 heads tall, long legs (hip joint at 53% of the height),
long arms (fingertips at mid-thigh), narrow waist.  Units are body centimetres; the crown sits
at y = 170, the soles at y = 0, the hero faces +x, the camera looks along -z.
"""
import math
import numpy as np
from sdf import Capsule, Ellipsoid, RoundBox, Torus, Cut, Shell, rot_z, rot_y, rot_x, v3

D2R = math.pi / 180

PELVIS = v3(0, 95)
HIP_DY = -5.0
HIP_Z = 8.0
THIGH = 42.0
SHIN = 41.0
SPINE = 44.0
SHOULDER_DY = -5.0
SHOULDER_Z = 14.0
UPPER_ARM = 29.0
FOREARM = 25.0
NECK = 8.0


class Pose:
    """All angles in degrees.  Limb angles are measured from straight down, positive = forward."""

    def __init__(self, **kw):
        self.x = 0.0
        self.y = 0.0
        self.pelvis = 0.0       # pelvis pitch, + tips forward
        self.lean = 4.0         # spine lean forward
        self.twist = 0.0        # chest turn toward the camera (+) / away (-)
        self.head = 0.0         # head pitch, + looks up
        self.n_thigh, self.n_knee, self.n_foot = 4.0, 6.0, 0.0
        self.f_thigh, self.f_knee, self.f_foot = -4.0, 6.0, 0.0
        self.n_arm, self.n_elbow = 8.0, 18.0
        self.f_arm, self.f_elbow = -10.0, 14.0
        self.weapon = 'sword'
        self.w_ang = None       # absolute weapon angle (0 = forward, 90 = up); None = carried
        self.w_hand = 'near'
        self.wind = 0.0         # cloth streaming back (0..1.5)
        self.phase = 0.0        # cloth wave phase
        self.lift = 0.0         # cloth lift (+ when falling)
        self.blink = False
        self.mouth = 0.0        # 0 closed .. 1 open (shout)
        self.brow = 0.0         # + frown
        self.feet_ik = None     # {'near': (x, y), 'far': (x, y)} ground-relative foot targets
        self.__dict__.update(kw)

    def copy(self, **kw):
        p = Pose(**self.__dict__)
        p.__dict__.update(kw)
        return p


def lerp(a, b, t):
    return a + (b - a) * t


def _down(angle_deg):
    a = angle_deg * D2R
    return v3(math.sin(a), -math.cos(a))


def _ik2(root, target, l1, l2):
    """Two-bone IK in the x-y plane with the middle joint pushed forward (+x)."""
    d = target - root
    dist = float(np.linalg.norm(d[:2]))
    dist = min(max(dist, abs(l1 - l2) + 1e-3), l1 + l2 - 1e-3)
    ang = math.atan2(d[1], d[0])
    cos_a = (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)
    a = math.acos(max(-1.0, min(1.0, cos_a)))
    c1 = ang + a
    c2 = ang - a
    m1 = root + v3(math.cos(c1) * l1, math.sin(c1) * l1)
    m2 = root + v3(math.cos(c2) * l1, math.sin(c2) * l1)
    mid = m1 if m1[0] > m2[0] else m2
    mid[2] = (root[2] + target[2]) / 2
    return mid


# ---------------------------------------------------------------- material functions

def torso_mat(prim, P):
    q = prim.local(P)
    rx, ry, rz = prim.rad
    fx = q[:, 0] / rx
    inside = np.abs(q[:, 2]) < rz * 0.62
    shirt = (fx > 0.44) & inside
    trim = (fx > 0.34) & (fx <= 0.44) & inside
    # the wrap shirt's crossing line, a diagonal fold in the cream strip
    cross = shirt & (np.abs(q[:, 1] / ry + 0.55 * (q[:, 2] / rz) - 0.05) < 0.05)
    return np.where(cross, 'shirt_d', np.where(shirt, 'shirt', np.where(trim, 'jacket_t', 'jacket')))


def shin_mat(prim, P):
    t = prim.t_along(P)
    ax = prim.b - prim.a
    ax = ax / max(np.linalg.norm(ax), 1e-9)
    side = np.cross(ax, v3(0, 0, 1))
    rel = P - prim.a
    ang = np.arctan2(rel @ v3(0, 0, 1), rel @ side)
    wrap = t > 0.56
    band = np.floor((t - 0.56) / 0.085 + ang * 0.18).astype(int) % 2 == 1
    return np.where(wrap, np.where(band, 'wrap_d', 'wrap'), 'pants')


def forearm_mat(prim, P):
    t = prim.t_along(P)
    return np.where(t > 0.80, 'cuff', 'jacket')


def boot_mat(prim, P):
    q = prim.local(P)
    return np.where(q[:, 1] < -prim.half[1] * 0.40, 'sole', 'boot')


def grip_mat(prim, P):
    t = prim.t_along(P)
    return np.where((np.floor(t * 6) % 2) == 1, 'strap', 'grip')


def chain(points, r0, r1, mat, far=False, tag='cloth'):
    out = []
    n = len(points) - 1
    for i in range(n):
        ra = lerp(r0, r1, i / n)
        rb = lerp(r0, r1, (i + 1) / n)
        out.append(Capsule(points[i], points[i + 1], ra, rb, mat=mat, far=far, tag=tag))
    return out


def tail_points(start, n, seg, base_dir, wave, phase, lift, gravity, zdrift=0.0):
    """A cloth tail: starts along base_dir, droops with gravity, ripples with a travelling wave."""
    pts = [start.copy()]
    d = base_dir / np.linalg.norm(base_dir)
    p = start.copy()
    for i in range(1, n + 1):
        k = i / n
        dd = d + v3(0, -gravity * k + lift * k, 0)
        dd = dd / np.linalg.norm(dd)
        perp = v3(-dd[1], dd[0], 0)
        p = p + dd * seg + perp * math.sin(phase - i * 0.9) * wave * k + v3(0, 0, zdrift / n)
        pts.append(p.copy())
    return pts


class _Blade(RoundBox):
    """A flat blade with a fuller groove that narrows to a point (we see its flat side)."""

    def __init__(self, a, b, R, z, width=2.8):
        L = float(np.linalg.norm(b - a))
        c = (a + b) / 2
        c[2] = z
        super().__init__(c, (L / 2, width, 0.7), R=R, r=0.45, mat='steel', tag='weapon')
        self.L = L
        self.w = width
        self.matfn = _Blade._mat

    def dist(self, P):
        q = self.local(P)
        t = np.clip((q[:, 0] / (self.L / 2) - 0.55) / 0.45, 0, 1)
        hw = self.w * (1 - t * t) + 0.12
        yy = q[:, 1] - (self.w - hw) * 0.35      # the edge stays straight, the back curves to the tip
        qq = np.stack([np.abs(q[:, 0]) - self.L / 2, np.abs(yy) - hw, np.abs(q[:, 2]) - 0.7], axis=1)
        outside = np.linalg.norm(np.maximum(qq, 0), axis=1)
        inside = np.minimum(np.max(qq, axis=1), 0)
        return outside + inside - self.r

    @staticmethod
    def _mat(prim, P):
        q = prim.local(P)
        fuller = (np.abs(q[:, 1]) < 0.75) & (q[:, 0] < prim.L * 0.22)
        return np.where(fuller, 'fuller', 'steel')


# ---------------------------------------------------------------- the build

def build(p: Pose):
    """Returns (primitives, info) for a pose.  info carries joints, hand sockets and the blade."""
    prims = []
    info = {}
    marks = [0]

    def part(name):
        for pr in prims[marks[0]:]:
            pr.part = name
        marks[0] = len(prims)

    pel = PELVIS + v3(p.x, p.y)
    R_pel = rot_z(-p.pelvis * D2R)
    R_sp = rot_z(-p.lean * D2R) @ rot_y(p.twist * D2R)
    up = R_sp @ v3(0, 1, 0)
    neck = pel + up * SPINE
    info['pelvis'] = pel
    info['neck'] = neck

    # ------------------------------------------------ legs
    def leg(side):
        z = HIP_Z if side == 'near' else -HIP_Z
        hip = pel + R_pel @ v3(0, HIP_DY, 0) + v3(0, 0, z)
        fpitch = getattr(p, side[0] + '_foot')
        if p.feet_ik and side in p.feet_ik:
            fx, fy = p.feet_ik[side]
            ankle = v3(fx, fy + 8.0, z)
            knee = _ik2(hip, ankle, THIGH, SHIN)
            shin_dir = (ankle - knee) / max(np.linalg.norm(ankle - knee), 1e-6)
        else:
            ta = getattr(p, side[0] + '_thigh')
            kb = getattr(p, side[0] + '_knee')
            knee = hip + _down(ta) * THIGH
            shin_dir = _down(ta - kb)
            ankle = knee + shin_dir * SHIN
        far = side == 'far'
        t_dir = (knee - hip) / max(np.linalg.norm(knee - hip), 1e-6)
        s_dir = shin_dir
        R_t = rot_z(math.atan2(-t_dir[0], t_dir[1]))
        R_s = rot_z(math.atan2(-s_dir[0], s_dir[1]))
        fwd_t = v3(-t_dir[1], t_dir[0])
        fwd_s = v3(-s_dir[1], s_dir[0])
        # thigh: tapered, with the front muscle swelling the trouser leg
        prims.append(Capsule(hip, knee, 7.7, 5.3, mat='pants', far=far))
        prims.append(Ellipsoid(hip + t_dir * THIGH * 0.40 + fwd_t * 1.3, (5.8, 11.5, 6.2), R=R_t, mat='pants', far=far))
        # knee cap, calf, slim shin gathered into the wraps
        prims.append(Ellipsoid(knee + fwd_t * 1.3, (4.5, 4.8, 4.9), R=R_t, mat='pants', far=far))
        prims.append(Ellipsoid(knee + s_dir * SHIN * 0.30 - fwd_s * 1.6, (4.8, 10.5, 5.1), R=R_s, mat='pants', far=far))
        prims.append(Capsule(knee, ankle + s_dir * 1.5, 4.9, 3.6, mat='pants', far=far, matfn=shin_mat))
        # boot: slim shaft and strap, heel, instep, rounded toe, thin sole
        if p.feet_ik and side in p.feet_ik:
            Rf = rot_z(fpitch * D2R)                 # planted feet stay flat
        else:
            lean_f = -math.degrees(math.atan2(shin_dir[0], -shin_dir[1])) * 0.25
            Rf = rot_z((lean_f + fpitch) * D2R)
        prims.append(Capsule(ankle + v3(0, 5.5, 0), ankle - v3(0, 1.5, 0), 4.6, 4.9, mat='boot', far=far))
        prims.append(Torus(ankle + v3(0, 1.2, 0), 4.6, 1.1, mat='strap', far=far, tag='body'))
        prims.append(Ellipsoid(ankle + Rf @ v3(-2.2, -5.6, 0), (4.4, 3.8, 4.2), R=Rf, mat='boot', far=far))
        prims.append(Capsule(ankle + Rf @ v3(-1.0, -4.0, 0), ankle + Rf @ v3(9.5, -5.8, 0), 4.6, 3.7, mat='boot', far=far))
        prims.append(Ellipsoid(ankle + Rf @ v3(12.6, -6.5, 0), (4.8, 3.0, 3.9), R=Rf, mat='boot', far=far))
        prims.append(RoundBox(ankle + Rf @ v3(5.4, -9.0, 0), (11.2, 0.8, 4.0), R=Rf, r=0.5, mat='sole', far=far))
        part('leg_' + side[0])
        info[side + '_ankle'] = ankle
        info[side + '_knee'] = knee
        info[side + '_hip'] = hip
        info[side + '_toe'] = ankle + Rf @ v3(17.2, -9.8, 0)
        info[side + '_heel'] = ankle + Rf @ v3(-6.6, -9.8, 0)

    leg('far')
    leg('near')

    # ------------------------------------------------ torso
    chest_c = pel + up * 29 + R_sp @ v3(2.0, 0, 0)
    waist_c = pel + up * 12 + R_sp @ v3(0.5, 0, 0)
    prims.append(Ellipsoid(pel + v3(0, 0.5, 0), (11.0, 10.5, 14.5), R=R_pel, mat='pants'))
    prims.append(Ellipsoid(waist_c, (9.5, 10.5, 12.5), R=R_sp, mat='jacket', matfn=torso_mat))
    prims.append(Ellipsoid(chest_c, (11.5, 16.0, 15.5), R=R_sp, mat='jacket', matfn=torso_mat))
    # lapels folding back along the opening
    for zs in (1, -1):
        a = neck + R_sp @ v3(7.0, -3.0, 6.0 * zs)
        b = chest_c + R_sp @ v3(9.6, -9.0, 5.0 * zs)
        prims.append(Capsule(a, b, 2.6, 1.6, mat='jacket_t', far=zs < 0))
    # jacket hem: a short flared shell at the back, swinging with the motion
    sk_top = pel + up * 9.0
    sk_ang = -8 - 20 * p.wind - 5 * math.sin(p.phase * 1.3) + 10 * p.lift
    sk_bot = sk_top + _down(sk_ang) * 23.0
    hem = Shell(Capsule(sk_top, sk_bot + (sk_bot - sk_top) * 0.25, 12.4, 15.0, mat='jacket', tag='cloth'), 0.9)
    hem = Cut(hem, plane_n=np.array([1.0, 0, 0]), plane_d=3.5, origin=sk_top, R=R_sp)
    hem = Cut(hem, plane_n=np.array([0, -1.0, 0]), plane_d=23.0, origin=sk_top, R=rot_z(math.atan2(sk_bot[0] - sk_top[0], -(sk_bot[1] - sk_top[1]))))
    prims.append(hem)
    # sash round the waist, a knot at the near hip, two loose ends
    prims.append(Torus(pel + up * 8.5, 11.9, 2.8, R=R_sp, mat='shirt', squash=1.2, tag='body'))
    knot = pel + up * 7.5 + R_sp @ v3(-3.0, 0, 12.6)
    prims.append(Ellipsoid(knot, (3.0, 2.6, 2.2), mat='shirt', tag='cloth'))
    for e, (n, seg, ph) in enumerate(((4, 4.4, 1.1), (3, 4.2, 2.6))):
        pts = tail_points(knot + v3(-0.5 * e, -0.5, 0.4), n, seg, v3(-0.35 - 0.6 * p.wind, -1, 0), 1.0,
                          p.phase + ph, p.lift * 0.5, 0.25)
        prims += chain(pts, 2.5, 1.7, 'shirt_d' if e == 0 else 'shirt')
    part('torso')

    # ------------------------------------------------ neck + head
    HK = 1.1                       # head scale (anime-leaning design: slightly larger head)
    head_up = rot_z(-p.lean * 0.35 * D2R + p.head * D2R) @ up
    head_up = head_up / np.linalg.norm(head_up)
    R_head = rot_z(math.atan2(-head_up[0], head_up[1]))
    neck_top = neck + head_up * NECK
    prims.append(Capsule(neck, neck_top, 4.9, 4.4, mat='skin'))
    head_c = neck_top + R_head @ v3(2.0, 9.0 * HK, 0)

    def H(x, y, z=0.0):
        return head_c + R_head @ (v3(x, y, z) * HK)

    def E(c, rad, mat, tag='body'):
        return Ellipsoid(c, tuple(r * HK for r in rad), R=R_head, mat=mat, tag=tag)

    prims.append(E(head_c, (10.4, 12.2, 9.6), 'skin'))
    prims.append(E(H(1.6, -8.2), (8.0, 5.4, 7.6), 'skin'))            # jaw
    prims.append(E(H(10.3, -0.6), (1.9, 2.4, 1.8), 'skin'))           # nose
    prims.append(E(H(-1.4, -1.0, 8.9), (2.3, 3.4, 1.4), 'skin_d'))    # ear
    part('head')

    def S(x, y, out=0.0):
        """Point on the near side of the face (skull or jaw, whichever is outermost) at local (x, y)."""
        k1 = 1 - (x / 10.4) ** 2 - (y / 12.2) ** 2
        z1 = 9.6 * math.sqrt(max(k1, 0.0))
        k2 = 1 - ((x - 1.6) / 8.0) ** 2 - ((y + 8.2) / 5.4) ** 2
        z2 = 7.6 * math.sqrt(max(k2, 0.0))
        return H(x, y, max(z1, z2) + out)

    # face: eye (white + iris), brow, mouth
    eye_c = S(6.2, 0.4, -0.6)
    if p.blink:
        prims.append(Capsule(eye_c + R_head @ v3(-2.4, 0, 1.0), eye_c + R_head @ v3(2.2, -0.3, 1.0), 0.9, 0.9, mat='brow', tag='face'))
    else:
        prims.append(E(eye_c, (3.3, 2.7, 1.6), 'sclera', 'face'))
        prims.append(E(eye_c + R_head @ v3(1.5, -0.2, 1.1), (1.9, 2.5, 1.2), 'iris', 'face'))
    b0 = S(2.6, 4.0 + 0.3 * p.brow, 0.4)
    b1 = S(8.4, 3.5 - 1.0 * p.brow, 0.4)
    prims.append(Capsule(b0, b1, 1.15, 0.85, mat='brow', tag='face'))
    m0 = S(7.6, -6.8, 0.3)
    prims.append(Capsule(m0, S(4.8, -6.4 - 1.8 * p.mouth, 0.3), 0.85 + 0.6 * p.mouth, 0.6, mat='lip', tag='face'))
    part('face')
    # hair: cap over the back and top, a crown of spikes, strands over the band
    cap = E(H(-1.0, 1.6), (11.0, 12.6, 10.4), 'hair', 'hair')
    prims.append(Cut(cap, plane_n=np.array([0.74, -0.67, 0.0]), plane_d=2.2 * HK, origin=cap.c, R=cap.R))
    # (direction: 0 = forward, 90 = up, 180 = back, 270 = down;  length;  sideways offset)
    spikes = [(70, 5, 2), (86, 6, -3), (102, 7, 3), (120, 8, -2), (138, 8, 2), (156, 8, -3), (172, 8, 1),
              (188, 7, -2), (205, 7, 3), (222, 6, -1), (238, 6, 2), (96, 5, 6), (132, 6, -6), (164, 6, 6)]
    for i, (ang, ln, zz) in enumerate(spikes):
        a = ang * D2R
        dx, dy = math.cos(a), math.sin(a)
        base = H(-1.0 + dx * 9.6, 1.8 + dy * 9.6, zz)
        tip = H(-1.0 + dx * (9.6 + ln) - 3.2 - 0.6 * (i % 3), 1.8 + dy * (9.6 + ln) - 0.6, zz)
        prims.append(Capsule(base, tip, (3.8 if ln > 8 else 3.2) * HK, 0.55, mat='hair', tag='hair'))
    for k, (fx, fy, zz) in enumerate(((4.6, 10.2, 3.0), (1.6, 11.2, -2.0), (6.8, 8.8, 0.5))):
        prims.append(Capsule(H(fx, fy, zz), H(fx + 3.2, fy - 2.8 - k * 0.5, zz + 0.4), 2.2 * HK, 0.5, mat='hair', tag='hair'))
    part('hair')
    # headband ring, knot and fluttering ends
    prims.append(Torus(H(0.4, 6.0), 9.9 * HK, 1.75 * HK, R=R_head @ rot_z(-0.12), mat='band', tag='body'))
    knot_h = H(-10.6, 5.2, -0.6)
    prims.append(Ellipsoid(knot_h, (2.6 * HK,) * 3, mat='band', tag='cloth'))
    for e, (n, ph) in enumerate(((6, 0.0), (5, 1.7))):
        pts = tail_points(knot_h, n, 2.6 * HK, v3(-1, -0.35 + e * 0.3, 0) + v3(-0.25 * p.wind, 0, 0), 0.9 + 0.6 * p.wind,
                          p.phase * 1.3 + ph, p.lift * 0.6, 0.55 - 0.4 * p.wind, zdrift=-2.0 + e * 4)
        prims += chain(pts, 1.9, 1.0, 'band' if e == 0 else 'band_d', tag='cloth')
    part('band')

    # ------------------------------------------------ scarf: two layers round the neck + two tails
    prims.append(Torus(neck + up * 0.5 + R_sp @ v3(0.6, 0, 0), 8.2, 4.2, R=R_sp @ rot_z(0.22), mat='scarf_d', tag='body'))
    prims.append(Torus(neck + up * 4.2 + R_sp @ v3(1.2, 0, 0), 7.0, 4.0, R=R_sp @ rot_z(0.12), mat='scarf', tag='body'))
    s0 = neck + up * 3.2 + R_sp @ v3(-6.8, 0, 2.0)
    for e, (n, seg, ph) in enumerate(((10, 5.6, 0.0), (8, 5.4, 2.1))):
        base = v3(-0.55 - 0.65 * p.wind, -1.0 + 0.9 * p.wind, 0)
        pts = tail_points(s0 + v3(0, -e * 2.2, -2 + e * 4), n, seg, base, 2.3 + 1.7 * p.wind, p.phase + ph, p.lift,
                          0.55 - 0.45 * p.wind, zdrift=-3 + e * 6)
        prims += chain(pts, 4.6 if e == 0 else 3.9, 2.3, 'scarf' if e == 0 else 'scarf_d', tag='cloth')
    part('scarf')

    # ------------------------------------------------ arms
    def arm(side):
        z = SHOULDER_Z if side == 'near' else -SHOULDER_Z
        sh = neck + R_sp @ v3(-1.0, SHOULDER_DY, 0) + v3(0, 0, z)
        ua = rot_z(-p.lean * D2R) @ _down(getattr(p, side[0] + '_arm'))
        elbow = sh + ua * UPPER_ARM
        fo = rot_z(getattr(p, side[0] + '_elbow') * D2R) @ ua
        wrist = elbow + fo * FOREARM
        far = side == 'far'
        prims.append(Ellipsoid(sh + v3(0, 0.6, 0), (6.8, 6.8, 6.4), mat='jacket', far=far))
        prims.append(Capsule(sh, elbow, 6.5, 5.6, mat='jacket', far=far))
        perp_ang = math.atan2(-ua[0], ua[1])
        prims.append(Torus(sh + ua * (UPPER_ARM * 0.62), 5.2, 1.2, R=rot_z(perp_ang), mat='jacket', far=far, tag='body'))
        prims.append(Capsule(elbow, wrist, 5.6, 4.4, mat='jacket', far=far, matfn=forearm_mat))
        prims.append(Torus(wrist - fo * 1.5, 4.4, 1.5, R=rot_z(math.atan2(-fo[0], fo[1])), mat='cuff', far=far, tag='body'))
        hand = wrist + fo * 4.4
        prims.append(Ellipsoid(hand, (4.5, 4.1, 3.7), R=rot_z(math.atan2(fo[1], fo[0])), mat='skin', far=far))
        thumb0 = hand + v3(-fo[1], fo[0], 0) * 2.2 + v3(0, 0, 2.6 if not far else -2.6)
        prims.append(Capsule(thumb0 - fo * 1.5, thumb0 + fo * 2.6, 1.6, 1.3, mat='skin', far=far))
        part('arm_' + side[0])
        info[side + '_shoulder'] = sh
        info[side + '_elbow'] = elbow
        info[side + '_hand'] = hand
        info[side + '_fdir'] = fo

    arm('far')
    arm('near')

    # ------------------------------------------------ weapon
    if p.weapon == 'sword':
        hand = info['near_hand'] if p.w_hand == 'near' else info['far_hand']
        fdir = info['near_fdir'] if p.w_hand == 'near' else info['far_fdir']
        wa = (math.atan2(fdir[1], fdir[0]) + 1.15) if p.w_ang is None else p.w_ang * D2R
        d = v3(math.cos(wa), math.sin(wa), 0)
        zw = hand[2] + (1.8 if p.w_hand == 'near' else -1.8)
        grip0 = hand - d * 5.6
        guard = hand + d * 5.8
        grip0[2] = guard[2] = zw
        tip = guard + d * 68.0
        Rw = rot_z(wa)
        prims.append(Capsule(grip0, guard, 1.8, 1.8, mat='grip', tag='weapon', matfn=grip_mat))
        prims.append(Ellipsoid(grip0 - d * 1.4, (2.6, 2.6, 2.6), mat='gold', tag='weapon'))
        prims.append(RoundBox(guard, (1.4, 7.4, 2.0), R=Rw, r=0.7, mat='gold', tag='weapon'))
        for s_ in (1, -1):
            prims.append(Ellipsoid(guard + Rw @ v3(0, 7.8 * s_, 0), (1.8, 1.8, 1.8), mat='gold', tag='weapon'))
        prims.append(_Blade(guard + d * 1.6, tip, Rw, zw))
        part('weapon')
        info['blade'] = (guard.copy(), tip.copy())
        info['w_ang'] = wa
    return prims, info
