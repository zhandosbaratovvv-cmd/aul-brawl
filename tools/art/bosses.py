"""Bosses (96x96 frames): Ancient Treant, Crystal Golem, Lich King."""
import math
import random
from common import Spr, P, hx, darker, lighter
from enemies import dissolve

W = H = 96


def crumble(base, steps=5, seed=5, fall=True):
    out = []
    for k in range(1, steps + 1):
        s = Spr(W, H)
        r = random.Random(seed + k)
        a = base.arr()
        a2 = s.arr()
        for y in range(H):
            for x in range(W):
                if a[y, x, 3] and r.random() > k * 0.12:
                    ny = min(H - 1, y + int((H - 1 - y) * (k / steps) ** 2 * (0.6 + r.random() * 0.4))) if fall else y - int(r.random() * k * 3)
                    nx = x + int((r.random() - 0.5) * k * 3)
                    if 0 <= nx < W and 0 <= ny < H and a2[ny, nx, 3] == 0:
                        a2[ny, nx] = a[y, x]
        s.set_arr(a2)
        out.append(s)
    return out


# ============================================================ TREANT
def treant(sway=0.0, arms=0.0, eye_glow=0, mouth=0, lean=0, bob=0):
    """arms: 0 = rest, 1 = raised, -1 = slammed down/forward."""
    s = Spr(W, H)
    cx, gy = 46 + lean, 94
    # roots / legs
    for i, (dx, l) in enumerate(((-16, 10), (-7, 7), (8, 8), (17, 11))):
        s.line(cx + dx * 0.5, gy - 18, cx + dx + math.sin(sway + i) * 1, gy - 1, P['wood_d'], 4)
        s.line(cx + dx, gy - 2, cx + dx + (5 if dx > 0 else -5), gy - 1, P['wood_d'], 2)
    # back arm
    def arm(side, col):
        ang = (120 if side < 0 else 60) * (1 - abs(arms)) + (150 if side < 0 else 30) * max(0, arms) + (-60 if side < 0 else -20) * max(0, -arms)
        sxp, syp = cx + side * 12, gy - 52 + bob
        a = math.radians(ang)
        ex, ey = sxp + math.cos(a) * 18, syp - math.sin(a) * 18
        s.line(sxp, syp, ex, ey, col, 5)
        a2 = a + (0.5 if side > 0 else -0.5) * (1 if arms >= 0 else -1)
        fx, fy = ex + math.cos(a2) * 12, ey - math.sin(a2) * 12
        s.line(ex, ey, fx, fy, col, 4)
        for k in (-0.6, 0, 0.6):
            s.line(fx, fy, fx + math.cos(a2 + k) * 6, fy - math.sin(a2 + k) * 6, col, 2)
        # leaf tufts on arms
        s.ellipse(ex, ey - 3, 4, 3, P['leaf_d'])
    arm(-1, P['wood_d'])
    # trunk
    t = Spr(W, H)
    t.poly([(cx - 13, gy - 16), (cx - 15, gy - 50 + bob), (cx - 10, gy - 64 + bob), (cx + 10, gy - 64 + bob), (cx + 15, gy - 50 + bob), (cx + 13, gy - 16),
            (cx + 18, gy - 8), (cx - 18, gy - 8)], P['wood'])
    t.shade(P['wood_l'], P['wood_d'], 2)
    s.paste(t)
    for k in range(6):   # bark lines
        x = cx - 10 + k * 4
        s.line(x, gy - 58 + bob + (k % 2) * 4, x + (k % 3 - 1), gy - 14, P['wood_d'])
    # face
    ey = gy - 46 + bob
    gl = [P['yellow'], P['fire_l'], P['white'], P['white']][min(3, eye_glow)]
    for exx in (cx - 6, cx + 4):
        s.rect(exx, ey, 4, 3, P['black'])
        s.rect(exx + 1, ey + 1, 2, 1 + (eye_glow > 1), gl)
    s.line(cx - 7, ey - 2, cx - 2, ey - 1, P['wood_d'], 2)
    s.line(cx + 2, ey - 1, cx + 7, ey - 2, P['wood_d'], 2)
    s.ellipse(cx, ey + 10, 5, 2 + mouth * 2, P['black'])
    if mouth:
        s.rect(cx - 3, ey + 8, 1, 2, P['bone'])
        s.rect(cx + 2, ey + 8, 1, 2, P['bone'])
    # crown of leaves
    r = random.Random(7)
    blobs = [(cx + dx, gy - 70 + dy + bob, rr) for dx, dy, rr in
             ((-18, 4, 11), (18, 4, 11), (-8, -6, 13), (9, -6, 13), (0, 2, 12), (-24, 12, 7), (24, 12, 7), (0, -14, 9))]
    crown = Spr(W, H)
    for bx_, by_, rr in blobs:
        crown.ellipse(bx_ + math.sin(sway + bx_) * 1.2, by_, rr, rr * 0.8, P['leaf'])
    crown.shade(P['leaf_l'], P['leaf_d'], 3)
    for _ in range(40):
        x = r.randint(cx - 30, cx + 30)
        y = r.randint(gy - 88, gy - 58)
        if crown.get(x, y)[3]:
            crown.px(x, y + bob, P['leaf_dd'] if r.random() < 0.5 else P['leaf_l'])
    # a few blossoms
    for _ in range(6):
        x = r.randint(cx - 25, cx + 25)
        y = r.randint(gy - 85, gy - 62)
        if crown.get(x, y)[3]:
            crown.px(x, y, P['pink'])
    s.paste(crown)
    arm(1, P['wood'])
    s.outline()
    return s


def treant_frames():
    o = {}
    o['idle'] = [treant(sway=k * 1.5, bob=[0, 1, 1, 0][k]) for k in range(4)]
    o['move'] = [treant(sway=k * 1.5, lean=[0, 1, 2, 1][k], bob=k % 2) for k in range(4)]
    o['attack'] = [treant(arms=0.5, lean=-1), treant(arms=1, lean=-2, eye_glow=1), treant(arms=1, lean=-2, eye_glow=2),
                   treant(arms=-1, lean=2, mouth=1, eye_glow=2), treant(arms=-0.8, lean=1)]
    o['cast'] = [treant(arms=0.3, eye_glow=1, mouth=1), treant(arms=0.6, eye_glow=2, mouth=1), treant(arms=0.6, eye_glow=3, mouth=1, bob=1),
                 treant(arms=0.4, eye_glow=2, mouth=1)]
    o['hurt'] = [treant(lean=-2, mouth=1, eye_glow=1)]
    base = treant(lean=-2, mouth=1)
    o['death'] = [base] + crumble(base, 5, 11)
    return o


# ============================================================ CRYSTAL GOLEM
def golem(walk=0.0, arms=0.0, core=0, lean=0, bob=0, crouch=0):
    s = Spr(W, H)
    cx, gy = 46 + lean, 94
    body_c, body_d, body_l = P['rock'], P['rock_dd'], P['rock_l']

    def part(fn, col=body_c, l=body_l, d=body_d, depth=2):
        t = Spr(W, H)
        fn(t, col)
        t.shade(l, d, depth)
        s.paste(t)
    # legs
    lf = math.sin(walk) * 6
    part(lambda t, c: (t.rect(cx - 16 - lf, gy - 22 + crouch, 11, 22 - crouch, c)), depth=2)
    part(lambda t, c: (t.rect(cx + 5 + lf, gy - 22 + crouch, 11, 22 - crouch, c)), depth=2)
    by = bob + crouch
    # back arm
    def arm(side):
        ang = -100 + arms * 190 if side < 0 else -80 + arms * 170
        if arms < 0:
            ang = -10 if side > 0 else -170
            ang = -30 if side > 0 else -150
        sx_, sy_ = cx + side * 20, gy - 56 + by
        a = math.radians(ang)
        ex, ey = sx_ + math.cos(a) * 16, sy_ - math.sin(a) * 16
        part(lambda t, c: (t.line(sx_, sy_, ex, ey, c, 8), t.ellipse(ex, ey, 9, 8, c)), depth=2)
        s.rect(ex - 2, ey - 3, 3, 3, P['cyan'])
    arm(-1)
    # torso
    part(lambda t, c: t.poly([(cx - 24, gy - 64 + by), (cx + 24, gy - 64 + by), (cx + 18, gy - 24 + by), (cx - 18, gy - 24 + by)], c), depth=3)
    # crystals on back/shoulders
    for (dx, dy, hh) in ((-20, -66, 12), (-12, -70, 16), (-2, -68, 10), (14, -66, 13)):
        x0, y0 = cx + dx, gy + dy + by
        part(lambda t, c: t.poly([(x0 - 3, y0 + 4), (x0, y0 - hh), (x0 + 3, y0 + 4)], c), P['cyan'], P['cyan_l'], P['cyan_d'], 1)
    # head
    part(lambda t, c: t.rect(cx - 7, gy - 74 + by, 14, 11, c), depth=2)
    s.rect(cx - 4, gy - 70 + by, 3, 2, P['cyan_l'])
    s.rect(cx + 2, gy - 70 + by, 3, 2, P['cyan_l'])
    # core
    cc = [P['cyan_d'], P['cyan'], P['cyan_l'], P['white']][min(3, core)]
    s.ellipse(cx, gy - 44 + by, 5 + core, 5 + core, cc)
    s.ellipse(cx, gy - 44 + by, 2, 2, P['white'])
    # cracks
    s.line(cx - 15, gy - 58 + by, cx - 9, gy - 48 + by, P['rock_dd'])
    s.line(cx + 10, gy - 34 + by, cx + 15, gy - 44 + by, P['rock_dd'])
    arm(1)
    s.outline()
    return s


def golem_frames():
    o = {}
    o['idle'] = [golem(bob=[0, 1, 1, 0][k], core=[0, 1, 1, 0][k]) for k in range(4)]
    o['move'] = [golem(walk=k / 6 * math.tau, bob=k % 2, lean=1) for k in range(6)]
    o['attack'] = [golem(arms=0.5, core=1, crouch=1), golem(arms=1, core=2), golem(arms=1, core=3, bob=-2), golem(arms=-1, core=2, crouch=4, lean=2),
                   golem(arms=-1, core=1, crouch=3, lean=2)]
    o['cast'] = [golem(core=2, arms=0.3), golem(core=3, arms=0.6, bob=-1), golem(core=3, arms=0.6, bob=-1), golem(core=2, arms=0.3)]
    o['charge'] = [golem(walk=k * 1.5, lean=4, bob=k % 2, crouch=3, arms=-1, core=2) for k in range(4)]
    o['hurt'] = [golem(lean=-2, core=3)]
    base = golem(lean=-1, core=0, crouch=2)
    o['death'] = [base] + crumble(base, 5, 21)
    return o


# ============================================================ LICH KING
def lich(float_=0, cast=0.0, swipe=None, cape=0.0, crown_glow=0, alpha=1.0, squash=1.0):
    s = Spr(W, H)
    cx, top = 48, 14 + float_
    robe, robe_d, robe_l = hx('3d2a5c'), hx('24183a'), hx('5e4688')
    # cape tatters (behind)
    c = Spr(W, H)
    pts = [(cx - 14, top + 20)]
    for i in range(7):
        x = cx - 22 + i * 7
        y = top + 66 + math.sin(cape + i * 1.7) * 3 + (i % 2) * 4
        pts.append((x, y))
    pts.append((cx + 14, top + 20))
    c.poly(pts, P['red_dd'])
    c.shade(P['red_d'], P['black'], 2)
    s.paste(c)
    # robe body
    b = Spr(W, H)
    b.poly([(cx - 9, top + 18), (cx + 9, top + 18), (cx + 17, top + 64 + math.sin(cape) * 2), (cx - 17, top + 64 + math.cos(cape) * 2)], robe)
    b.shade(robe_l, robe_d, 2)
    s.paste(b)
    s.line(cx, top + 22, cx, top + 62, P['gold_d'])
    s.line(cx - 14, top + 58, cx + 14, top + 58, P['gold_d'])
    # ribcage window
    for k in range(3):
        s.line(cx - 4, top + 24 + k * 3, cx + 4, top + 24 + k * 3, P['bone_d'])
    # shoulders / pauldrons
    for side in (-1, 1):
        p = Spr(W, H)
        p.ellipse(cx + side * 10, top + 19, 6, 4, P['steel_dd'])
        p.shade(P['steel_d'], P['out'])
        s.paste(p)
        s.px(cx + side * 13, top + 15, P['bone'])
        s.px(cx + side * 13, top + 14, P['bone'])
    # skull
    h = Spr(W, H)
    h.ellipse(cx, top + 9, 7, 7, P['bone'])
    h.rect(cx - 4, top + 13, 9, 4, P['bone'])
    h.shade(P['white'], P['bone_d'], 1)
    s.paste(h)
    eg = [P['cyan'], P['cyan_l'], P['white']][min(2, crown_glow)]
    s.rect(cx - 4, top + 8, 3, 3, P['black'])
    s.rect(cx + 2, top + 8, 3, 3, P['black'])
    s.px(cx - 3, top + 9, eg)
    s.px(cx + 3, top + 9, eg)
    s.line(cx - 3, top + 15, cx + 3, top + 15, P['bone_dd'])
    for k in range(-3, 4, 2):
        s.px(cx + k, top + 16, P['bone_dd'])
    # crown
    for k in range(-6, 7, 3):
        s.poly([(cx + k - 1, top + 3), (cx + k, top - 2 - (k == 0) * 2), (cx + k + 1, top + 3)], P['gold'])
    s.rect(cx - 7, top + 2, 15, 2, P['gold_d'])
    s.px(cx, top + 2, P['red_l'])
    # staff arm (left)
    ang = math.radians(-80 + cast * 150)
    hx_, hy_ = cx - 10 + math.cos(ang) * -6, top + 24 - math.sin(ang) * 8
    s.line(cx - 10, top + 21, hx_, hy_, robe, 3)
    s.line(hx_, hy_ - 22, hx_, hy_ + 22, P['wood_d'], 2)
    orb = P['purple_l'] if cast > 0.5 else P['purple']
    s.ellipse(hx_, hy_ - 25, 3 + cast * 2, 3 + cast * 2, orb)
    s.px(hx_ - 1, hy_ - 27, P['white'])
    # sword arm (right)
    sa = swipe if swipe is not None else -60
    a = math.radians(sa)
    ex, ey = cx + 10 + math.cos(a) * 8, top + 22 - math.sin(a) * 8
    s.line(cx + 10, top + 21, ex, ey, robe, 3)
    s.rect(ex - 1, ey - 1, 3, 3, P['bone'])
    dx, dy = math.cos(a), -math.sin(a)
    s.line(ex + dx * 2, ey + dy * 2, ex + dx * 26, ey + dy * 26, P['purple_dd'], 3)
    s.line(ex + dx * 2, ey + dy * 2, ex + dx * 25, ey + dy * 25, P['purple_l'], 1)
    s.line(ex - dy * 3, ey + dx * 3, ex + dy * 3, ey - dx * 3, P['gold'], 1)
    s.outline()
    if squash != 1.0:
        w2 = max(2, int(W * squash))
        im = s.img.resize((w2, int(H / squash) if squash > 0.3 else H), 0)
        s2 = Spr(W, H)
        s2.paste(Spr.of(im).img.crop((0, max(0, im.height - H), w2, im.height)), W // 2 - w2 // 2, max(0, H - im.height))
        s = s2
    if alpha < 1:
        s.alpha(alpha)
    return s


def lich_frames():
    o = {}
    o['idle'] = [lich(float_=[0, -1, -2, -1][k], cape=k * 1.5) for k in range(4)]
    o['move'] = o['idle']
    o['cast'] = [lich(cast=0.3, cape=0), lich(cast=0.7, cape=1, crown_glow=1), lich(cast=1, cape=2, crown_glow=2, float_=-2),
                 lich(cast=1, cape=3, crown_glow=2, float_=-2), lich(cast=0.5, cape=4, crown_glow=1)]
    o['attack'] = [lich(swipe=120, cape=0), lich(swipe=150, cape=1, crown_glow=1), lich(swipe=40, cape=2, crown_glow=2), lich(swipe=-40, cape=3, crown_glow=1),
                   lich(swipe=-70, cape=4)]
    o['teleport'] = [lich(squash=0.8, alpha=0.9), lich(squash=0.55, alpha=0.7), lich(squash=0.3, alpha=0.5), lich(squash=0.12, alpha=0.3)]
    o['hurt'] = [lich(crown_glow=2, float_=1)]
    base = lich(crown_glow=2)
    d = [base]
    for k in range(1, 8):
        f = base.copy()
        dissolve(f, k * 0.12, k)
        f.tint(P['cyan_l'], min(0.8, k * 0.1))
        d.append(f)
    o['death'] = d
    return o


def frames():
    out = {}
    for name, fn in (('treant', treant_frames), ('golem', golem_frames), ('lich', lich_frames)):
        for k, v in fn().items():
            out[f'boss_{name}_{k}'] = v
    return out
