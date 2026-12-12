"""Enemies: 8 types, each with idle / move / attack / hurt / death animations."""
import math
import random
from common import Spr, P, hx, darker, lighter, mix


def dissolve(s, amount, seed=1):
    """Randomly erase a fraction of opaque pixels (pixel-dust death)."""
    r = random.Random(seed)
    a = s.arr()
    h, w = a.shape[:2]
    for y in range(h):
        for x in range(w):
            if a[y, x, 3] and r.random() < amount:
                a[y, x, 3] = 0
    s.set_arr(a)
    return s


def death_fall(pose_fn, W, H, pivot, seed=3, flip_dir=1):
    """Generic death: hurt pose, topple over, dissolve into dust."""
    base = pose_fn(hurt=True)
    out = [base]
    for k, ang in enumerate((-25 * flip_dir, -60 * flip_dir, -90 * flip_dir)):
        r = base.rotate(ang, *pivot)
        sh = Spr(W, H)
        sh.paste(r, 0, -k)
        out.append(sh)
    last = out[-1]
    out.append(dissolve(last.copy(), 0.35, seed))
    out.append(dissolve(last.copy().alpha(0.7), 0.7, seed + 1))
    return out


# ============================================================ SLIME
def slime(pal):
    base, dark, light = pal
    W, H = 32, 24

    def body(rx, ry, ox=0, oy=0, eyes=True, alpha=1.0, angry=False):
        s = Spr(W, H)
        b = Spr(W, H)
        cx, gy = 16 + ox, 22 + oy
        b.ellipse(cx, gy - ry, rx, ry, base)
        b.rect(cx - rx + 1, gy - 2, rx * 2 - 1, 2, base)
        b.shade(light, dark, 2)
        s.paste(b)
        s.rect(cx - rx * 0.5, gy - ry * 1.55, 2, 2, P['white'])
        s.px(cx - rx * 0.5 + 2, gy - ry * 1.5, light)
        if eyes:
            ey = gy - ry * 1.05
            for ex in (cx + 1, cx + 5):
                s.rect(ex, ey - 1, 2, 3, P['white'])
                s.px(ex + 1, ey, P['out'])
                s.px(ex + 1, ey + 1, P['out'])
            if angry:
                s.line(cx, ey - 3, cx + 3, ey - 2, P['out'])
                s.line(cx + 4, ey - 2, cx + 7, ey - 3, P['out'])
        s.outline()
        if alpha < 1:
            s.alpha(alpha)
        return s

    out = {}
    out['idle'] = [body(9 + d, 7 - d) for d in (0, 0, 1, 1, 2, 1, 1, 0)]
    out['move'] = [body(10, 6), body(7, 9, oy=-3), body(7, 9, oy=-6), body(8, 8, oy=-3), body(10, 6)]
    out['attack'] = [body(11, 5, angry=True), body(12, 4, angry=True), body(8, 9, ox=3, oy=-4, angry=True), body(10, 7, ox=2, angry=True)]
    out['hurt'] = [body(11, 6)]
    out['death'] = [body(11, 6), body(12, 4, eyes=False), body(13, 3, eyes=False, alpha=0.9),
                    dissolve(body(14, 2, eyes=False, alpha=0.8), 0.4), dissolve(body(15, 1.5, eyes=False, alpha=0.6), 0.7)]
    return out


# ============================================================ HUMANOID base
class HSpec:
    def __init__(self, **kw):
        self.W, self.H = 32, 32
        self.ground = 30
        self.leg = 7
        self.torso = 7
        self.tw = 3            # half torso width
        self.head_r = 4
        self.skin = P['skin']; self.skin_d = P['skin_d']; self.skin_l = P['skin_l']
        self.body = P['wood']; self.body_d = P['wood_d']; self.body_l = P['wood_l']
        self.legs = P['wood_d']; self.boots = P['out']
        self.head = None       # fn(s, hx, hy, spec, pose)
        self.weapon = None     # fn(s, hx, hy, ang, pose)
        self.shield = None     # fn(s, x, y, pose)
        self.robe = False
        self.__dict__.update(kw)


def humanoid(sp: HSpec, ph=0.0, walk=0.0, arm=-60, barm=-100, lean=0, by=0, hurt=False, extra=None, wang=None):
    s = Spr(sp.W, sp.H)
    cx = sp.W // 2 - 1
    hip = sp.ground - sp.leg + by
    sx = cx + lean
    sy = hip - sp.torso
    fdx = math.sin(ph) * 4 * walk
    lift = max(0, math.cos(ph)) * 2 * walk
    lift2 = max(0, -math.cos(ph)) * 2 * walk
    # back arm
    ba = math.radians(barm)
    s.line(sx - 1, sy + 1, sx - 1 + math.cos(ba) * 4, sy + 1 - math.sin(ba) * 4, darker(sp.body, 0.75), 2)
    if not sp.robe:
        s.line(cx - 1, hip, cx - 1 - fdx, sp.ground - 1 - lift2, darker(sp.legs, 0.8), 2)
        s.rect(cx - 2 - fdx, sp.ground - 2 - lift2, 3, 2, sp.boots)
    t = Spr(sp.W, sp.H)
    if sp.robe:
        t.poly([(sx - sp.tw, sy), (sx + sp.tw, sy), (cx + sp.tw + 3, sp.ground - 1 + by * 0), (cx - sp.tw - 3, sp.ground - 1)], sp.body)
    else:
        t.poly([(sx - sp.tw, sy), (sx + sp.tw, sy), (cx + sp.tw, hip), (cx - sp.tw, hip)], sp.body)
    t.shade(sp.body_l, sp.body_d)
    s.paste(t)
    if not sp.robe:
        s.line(cx + 1, hip, cx + 1 + fdx, sp.ground - 1 - lift, sp.legs, 2)
        s.rect(cx + fdx, sp.ground - 2 - lift, 3, 2, sp.boots)
    hx_, hy_ = sx + 1, sy - sp.head_r + 1
    if hurt:
        hx_ -= 1
    if sp.head:
        sp.head(s, hx_, hy_, sp)
    if sp.shield:
        sp.shield(s, sx + 3, sy + 2, arm)
    a = math.radians(arm)
    hx2, hy2 = sx + 1 + math.cos(a) * 5, sy + 1 - math.sin(a) * 5
    s.line(sx + 1, sy + 1, hx2, hy2, sp.body_d if not sp.robe else sp.body, 2)
    s.rect(hx2, hy2, 2, 2, sp.skin)
    if sp.weapon:
        sp.weapon(s, hx2 + 1, hy2 + 1, wang if wang is not None else arm)
    if extra:
        extra(s, sx, sy)
    s.outline()
    return s


def club(s, x, y, ang):
    a = math.radians(ang)
    dx, dy = math.cos(a), -math.sin(a)
    s.line(x, y, x + dx * 6, y + dy * 6, P['wood_d'], 2)
    s.line(x + dx * 5, y + dy * 5, x + dx * 9, y + dy * 9, P['wood'], 3)
    s.px(x + dx * 8, y + dy * 8 - 1, P['bone'])


def sword_small(s, x, y, ang):
    a = math.radians(ang)
    dx, dy = math.cos(a), -math.sin(a)
    s.line(x - dy * 2, y + dx * 2, x + dy * 2, y - dx * 2, P['gold_d'])
    s.line(x + dx, y + dy, x + dx * 10, y + dy * 10, P['steel_d'], 2)
    s.line(x + dx, y + dy, x + dx * 9, y + dy * 9, P['steel'])


def staff(s, x, y, ang, glow=0):
    s.line(x, y - 9, x, y + 8, P['wood_d'], 1)
    s.line(x + 1, y - 9, x + 1, y + 8, P['wood'], 1)
    col = P['purple_l'] if glow else P['purple']
    s.ellipse(x + 0.5, y - 11, 2 + glow, 2 + glow, col)
    s.px(x, y - 12, P['white'])


# ============================================================ GOBLIN (melee brute)
def goblin_head(s, hx_, hy_, sp):
    h = Spr(sp.W, sp.H)
    h.ellipse(hx_, hy_, 4, 3.5, P['green'])
    h.poly([(hx_ - 3, hy_ - 1), (hx_ - 8, hy_ - 4), (hx_ - 3, hy_ + 1)], P['green'])   # ear
    h.shade(P['green_l'], P['green_d'])
    s.paste(h)
    s.px(hx_ + 2, hy_ - 1, P['yellow'])
    s.px(hx_ + 3, hy_ - 1, P['out'])
    s.line(hx_ + 1, hy_ + 2, hx_ + 3, hy_ + 2, P['out'])
    s.px(hx_ + 2, hy_ + 2, P['white'])
    s.rect(hx_ - 3, hy_ - 4, 6, 2, P['red_d'])   # bandana


def goblin():
    sp = HSpec(W=32, H=32, leg=6, torso=6, tw=3, body=P['dirt'], body_d=P['dirt_dd'], body_l=P['dirt_l'], legs=P['pants_d'],
               head=goblin_head, weapon=club, skin=P['green'])
    out = {}
    out['idle'] = [humanoid(sp, arm=-40 + 6 * math.sin(k / 6 * math.tau), by=int(k in (2, 3, 4)), barm=-110 + 8 * math.sin(k / 6 * math.tau)) for k in range(6)]
    out['move'] = [humanoid(sp, ph=k / 8 * math.tau, walk=1, arm=-120 + math.sin(k / 8 * math.tau) * 15, barm=-60 - math.sin(k / 8 * math.tau) * 30, by=(k % 4 in (1, 2)), lean=1) for k in range(8)]
    out['attack'] = [humanoid(sp, arm=a, lean=l, wang=w) for a, l, w in ((110, -1, 130), (150, -2, 160), (40, 2, 20), (-30, 3, -40), (-45, 2, -60))]
    out['hurt'] = [humanoid(sp, arm=120, lean=-2, hurt=True)]
    out['death'] = death_fall(lambda hurt: humanoid(sp, arm=120, lean=-2, hurt=True), 32, 32, (15, 29))
    return out


# ============================================================ SKELETON ARCHER
def skull(s, hx_, hy_, sp):
    h = Spr(sp.W, sp.H)
    h.ellipse(hx_, hy_, 3.5, 3.5, P['bone'])
    h.rect(hx_ - 1, hy_ + 2, 4, 2, P['bone'])
    h.shade(P['white'], P['bone_d'])
    s.paste(h)
    s.rect(hx_ + 1, hy_ - 1, 2, 2, P['out'])
    s.px(hx_ + 2, hy_ - 1, P['red_l'])
    s.line(hx_, hy_ + 3, hx_ + 3, hy_ + 3, P['bone_dd'])
    s.rect(hx_ - 4, hy_ - 3, 5, 2, P['leaf_dd'])   # hood scrap


def bow(draw):
    def f(s, x, y, ang):
        # bow held forward, string pulled `draw` px
        for i in range(-6, 7):
            bx_ = x + 2 + int(round(2.2 * math.cos(i / 6 * 1.3)))
            s.px(bx_, y + i, P['wood'])
            s.px(bx_ + 1, y + i, P['wood_d'] if abs(i) < 5 else P['wood'])
        s.line(x + 2, y - 6, x + 1 - draw, y, P['white'])
        s.line(x + 1 - draw, y, x + 2, y + 6, P['white'])
        if draw > 0:
            s.line(x + 1 - draw, y, x + 9, y, P['wood_l'])
            s.px(x + 10, y, P['steel'])
    return f


def archer():
    out = {}

    def mk(draw=0, **kw):
        sp = HSpec(W=32, H=32, leg=7, torso=6, tw=2, body=P['bone'], body_d=P['bone_dd'], body_l=P['white'], legs=P['bone_d'],
                   boots=P['bone_dd'], skin=P['bone'], head=skull, weapon=bow(draw))
        def rib(s, sx, sy):
            for k in range(3):
                s.line(sx - 2, sy + 1 + k * 2, sx + 2, sy + 1 + k * 2, P['bone_dd'])
        return humanoid(sp, extra=rib, **kw)
    out['idle'] = [mk(arm=3 * math.sin(k / 6 * math.tau), by=int(k in (2, 3, 4)), barm=-100) for k in range(6)]
    out['move'] = [mk(ph=k / 8 * math.tau, walk=1, arm=-10, by=(k % 4 in (1, 2))) for k in range(8)]
    out['attack'] = [mk(draw=d, arm=0, barm=b, lean=l) for d, b, l in ((1, -10, 0), (3, 0, -1), (5, 10, -1), (6, 10, -1), (0, -60, 1))]
    out['hurt'] = [mk(arm=30, lean=-2, hurt=True)]
    # bone collapse
    d = [mk(arm=30, lean=-2, hurt=True)]
    for k in range(1, 5):
        s = Spr(32, 32)
        r = random.Random(k)
        base = mk(arm=0)
        a = base.arr()
        a2 = s.arr()
        for y in range(32):
            for x in range(32):
                if a[y, x, 3]:
                    ny = min(31, y + int((31 - y) * min(1, k * 0.28) + r.random() * k))
                    nx = x + int((r.random() - 0.5) * k * 2)
                    if 0 <= nx < 32 and a2[ny, nx, 3] == 0:
                        a2[ny, nx] = a[y, x]
        s.set_arr(a2)
        if k == 4:
            dissolve(s, 0.5, 9)
        d.append(s)
    out['death'] = d
    return out


# ============================================================ BAT (flyer)
def bat(pal):
    body, dark, light = pal
    W, H = 32, 24

    def frame(wing, dive=0, eyes=True, rot=0):
        s = Spr(W, H)
        cx, cy = 16, 11
        wy = {0: -7, 1: -2, 2: 4, 3: -2}[wing] if isinstance(wing, int) else int(round(-1.5 - 5.5 * math.cos(wing)))
        for sgn in (-1, 1):
            w = Spr(W, H)
            if dive:
                w.poly([(cx, cy - 1), (cx + sgn * 6, cy - 5), (cx + sgn * 4, cy + 2)], dark)
            else:
                w.poly([(cx + sgn * 2, cy - 1), (cx + sgn * 8, cy + wy - 2), (cx + sgn * 13, cy + wy), (cx + sgn * 10, cy + wy // 2 + 2),
                        (cx + sgn * 7, cy + 2), (cx + sgn * 4, cy + 3)], body)
                w.shade(light, dark)
            s.paste(w)
        b = Spr(W, H)
        b.ellipse(cx, cy + 1, 3.5, 4, body)
        b.poly([(cx - 3, cy - 2), (cx - 2, cy - 6), (cx, cy - 2)], body)
        b.poly([(cx + 3, cy - 2), (cx + 2, cy - 6), (cx, cy - 2)], body)
        b.shade(light, dark)
        s.paste(b)
        if eyes:
            s.px(cx - 1, cy, P['red_l'])
            s.px(cx + 2, cy, P['red_l'])
            s.px(cx, cy + 3, P['white'])
            s.px(cx + 1, cy + 3, P['white'])
        s.outline()
        if rot:
            s = s.rotate(rot, 16, 12)
        return s
    out = {}
    out['idle'] = [frame(k / 6 * math.tau) for k in range(6)]
    out['move'] = out['idle']
    out['attack'] = [frame(0), frame(0, dive=1), frame(0, dive=1)]
    out['hurt'] = [frame(1, rot=20)]
    out['death'] = [frame(1, rot=30), frame(2, rot=90, eyes=False), frame(1, rot=150, eyes=False), frame(2, rot=200, eyes=False),
                    dissolve(frame(2, rot=240, eyes=False), 0.6)]
    return out


# ============================================================ SPIDER (jumper)
def spider():
    W, H = 32, 24
    body, dark, light = hx('5a3d6e'), hx('3a2550'), hx('8a64a8')

    def frame(ph=0.0, rear=0, up=0, legs_curl=0.0, eyes=True, flip=False):
        s = Spr(W, H)
        cx, cy = 16, 16 - up
        # legs
        for i in range(4):
            for sgn in (-1, 1):
                base_x = cx + (i - 1.5) * 2
                swing = math.sin(ph + i * 1.6 + (0 if sgn > 0 else math.pi)) * 2
                kx = base_x + sgn * (5 + i) * (1 - legs_curl) + swing * 0.5
                ky = cy - 5 + legs_curl * 3 - (rear if i == 3 and sgn > 0 else 0)
                fx = base_x + sgn * (8 + i * 1.5) * (1 - legs_curl * 0.7) + swing
                fy = 22 - up * 0.3 - legs_curl * 4 - (rear * 1.5 if i == 3 and sgn > 0 else 0)
                s.line(base_x, cy, kx, ky, dark, 1)
                s.line(kx, ky, fx, fy, dark, 1)
        b = Spr(W, H)
        b.ellipse(cx - 4, cy - 1 - rear * 0.3, 5, 4, body)    # abdomen
        b.ellipse(cx + 3, cy - rear, 3.5, 3, body)            # head
        b.shade(light, dark)
        s.paste(b)
        s.px(cx - 5, cy - 3, P['red'])
        s.px(cx - 3, cy - 2, P['red'])
        if eyes:
            for ex, ey in ((cx + 4, cy - 1 - rear), (cx + 5, cy - 2 - rear), (cx + 3, cy - 2 - rear)):
                s.px(ex, ey, P['red_l'])
        s.rect(cx + 5, cy + 1 - rear, 1, 2, P['white'])
        s.outline()
        if flip:
            s = Spr.of(s.img.transpose(1))  # upside-down
            s2 = Spr(W, H)
            s2.paste(s, 0, 4)
            s = s2
        return s
    out = {}
    out['idle'] = [frame(ph=k * 0.5) for k in range(6)]
    out['move'] = [frame(ph=k / 8 * math.tau) for k in range(8)]
    out['attack'] = [frame(rear=2), frame(rear=4, up=1), frame(up=4, legs_curl=0.4), frame(up=2)]
    out['hurt'] = [frame(rear=1, legs_curl=0.3)]
    out['death'] = [frame(legs_curl=0.3), frame(legs_curl=0.6, flip=True, eyes=False), frame(legs_curl=0.9, flip=True, eyes=False),
                    dissolve(frame(legs_curl=1, flip=True, eyes=False), 0.4), dissolve(frame(legs_curl=1, flip=True, eyes=False), 0.75)]
    return out


# ============================================================ SHIELD KNIGHT
def helm(s, hx_, hy_, sp):
    h = Spr(sp.W, sp.H)
    h.ellipse(hx_, hy_, 4, 4, P['steel_d'])
    h.rect(hx_ - 4, hy_, 8, 3, P['steel_d'])
    h.shade(P['steel'], P['steel_dd'])
    s.paste(h)
    s.line(hx_ - 1, hy_, hx_ + 4, hy_, P['out'])
    s.px(hx_ + 3, hy_, P['red_l'])
    s.line(hx_, hy_ - 5, hx_ - 4, hy_ - 7, P['red'], 2)   # plume


def tower_shield(s, x, y, arm):
    sh = Spr(s.w, s.h)
    sh.rect(x, y - 4, 6, 13, P['steel_d'])
    sh.rect(x + 1, y + 9, 4, 1, P['steel_d'])
    sh.shade(P['steel'], P['steel_dd'])
    s.paste(sh)
    s.rect(x + 2, y - 2, 2, 9, P['red_d'])
    s.rect(x + 1, y + 1, 4, 2, P['red_d'])
    s.px(x + 2, y - 3, P['gold'])


def knight():
    def mk(**kw):
        sp = HSpec(W=40, H=40, ground=38, leg=8, torso=8, tw=4, body=P['steel_d'], body_d=P['steel_dd'], body_l=P['steel'],
                   legs=P['steel_dd'], boots=P['out'], skin=P['steel_d'], head=helm, weapon=sword_small,
                   shield=kw.pop('shield', tower_shield))
        return humanoid(sp, **kw)
    out = {}
    out['idle'] = [mk(arm=-70 + 4 * math.sin(k / 6 * math.tau), by=int(k in (2, 3, 4)), barm=-100) for k in range(6)]
    out['move'] = [mk(ph=k / 8 * math.tau, walk=0.8, arm=-70, by=(k % 4 in (1, 2))) for k in range(8)]
    out['attack'] = [mk(arm=150, wang=160, lean=-1), mk(arm=170, wang=170, lean=-2), mk(arm=30, wang=10, lean=3), mk(arm=-10, wang=-20, lean=4),
                     mk(arm=-40, wang=-50, lean=2)]
    out['block'] = [mk(arm=-70, lean=1, by=1)]
    out['hurt'] = [mk(arm=110, lean=-2, hurt=True)]
    out['death'] = death_fall(lambda hurt: mk(arm=110, lean=-2, hurt=True, shield=None), 40, 40, (19, 37))
    return out


# ============================================================ MAGE (caster, teleports)
def hood(s, hx_, hy_, sp):
    h = Spr(sp.W, sp.H)
    h.ellipse(hx_, hy_, 4, 4.5, P['purple_d'])
    h.poly([(hx_ - 4, hy_ - 2), (hx_ - 7, hy_ + 4), (hx_ - 2, hy_ + 3)], P['purple_d'])
    h.shade(P['purple'], P['purple_dd'])
    s.paste(h)
    s.rect(hx_, hy_ - 1, 4, 4, P['black'])
    s.px(hx_ + 2, hy_, P['cyan_l'])
    s.px(hx_ + 3, hy_ + 1, P['cyan'])


def mage():
    def mk(glow=0, **kw):
        sp = HSpec(W=32, H=40, ground=38, leg=10, torso=8, tw=3, body=P['purple'], body_d=P['purple_dd'], body_l=P['purple_l'], robe=True,
                   skin=P['bone'], head=hood, weapon=lambda s, x, y, a: staff(s, x, y, a, glow))
        def trim(s, sx, sy):
            s.line(sx - 5, 36, sx + 5, 36, P['gold_d'])
            s.line(sx, sy + 1, sx, 35, P['gold_d'])
        return humanoid(sp, extra=trim, **kw)
    out = {}
    out['idle'] = [mk(arm=-30 + 5 * math.sin(k / 6 * math.tau), by=[0, -1, -1, -2, -1, 0][k], glow=int(k in (2, 3))) for k in range(6)]
    out['move'] = out['idle']
    out['attack'] = [mk(arm=20, glow=1), mk(arm=60, glow=2, lean=-1), mk(arm=80, glow=3, lean=-1), mk(arm=10, glow=2, lean=2), mk(arm=-20, glow=0, lean=1)]
    tp = []
    b = mk(arm=-30)
    for k, (sx_, sy_) in enumerate(((1.0, 1.0), (0.6, 1.3), (0.3, 1.6), (0.1, 2.0))):
        w, h = max(1, int(32 * sx_)), int(40 * sy_)
        im = b.img.resize((w, min(80, h)), 0)
        s = Spr(32, 40)
        s.paste(Spr.of(im), 16 - w // 2, 40 - min(80, h))
        s.alpha(1 - k * 0.22)
        tp.append(s)
    out['teleport'] = tp
    out['hurt'] = [mk(arm=60, lean=-2, hurt=True)]
    out['death'] = death_fall(lambda hurt: mk(arm=60, lean=-2, hurt=True), 32, 40, (15, 37))
    return out


# ============================================================ GHOST (phasing flyer)
def ghost():
    W, H = 32, 32

    def frame(ph=0.0, reach=0, alpha=0.85, up=0, eyes=True):
        s = Spr(W, H)
        g = Spr(W, H)
        cx, cy = 16, 12 - up
        g.ellipse(cx, cy, 7, 7, P['ghost'])
        g.rect(cx - 7, cy, 15, 8, P['ghost'])
        for i in range(5):
            tx = cx - 7 + i * 3.5
            ty = cy + 8 + int(math.sin(ph + i * 1.3) * 1.5)
            g.poly([(tx, cy + 7), (tx + 3.5, cy + 7), (tx + 1.5 + math.sin(ph + i) * 1.5, ty + 4)], P['ghost'])
        # arms
        g.line(cx + 5, cy + 3, cx + 9 + reach, cy + 2 - reach * 0.3, P['ghost'], 2)
        g.line(cx - 5, cy + 3, cx - 8, cy + 5, P['ghost'], 2)
        g.shade(P['white'], P['ghost_d'], 2)
        s.paste(g)
        if eyes:
            s.rect(cx + 1, cy - 2, 2, 3, P['black'])
            s.rect(cx + 5, cy - 2, 2, 3, P['black'])
            s.ellipse(cx + 3, cy + 3, 1.5, 1 + reach * 0.2, P['black'])
        if reach:
            for k in range(3):
                s.px(cx + 10 + reach + k % 2, cy + 1 + k, P['white'])
        s.outline(P['ghost_d'])
        s.alpha(alpha)
        return s
    out = {}
    out['idle'] = [frame(ph=k / 6 * math.tau, up=[0, 1, 2, 2, 1, 0][k]) for k in range(6)]
    out['move'] = out['idle']
    out['attack'] = [frame(reach=1), frame(reach=3), frame(reach=5, alpha=0.95), frame(reach=2)]
    out['hurt'] = [frame(alpha=0.6)]
    out['death'] = [frame(alpha=0.8, up=1), dissolve(frame(alpha=0.65, up=3), 0.2), dissolve(frame(alpha=0.5, up=5, eyes=False), 0.45),
                    dissolve(frame(alpha=0.35, up=7, eyes=False), 0.65), dissolve(frame(alpha=0.2, up=9, eyes=False), 0.85)]
    return out


SLIME_PALS = {
    'forest': (P['slime'], P['slime_d'], P['slime_l']),
    'cave': (hx('5aa8e8'), hx('2f6aa8'), hx('aee0ff')),
    'castle': (hx('c45ad3'), hx('7f2f8f'), hx('f0a8ff')),
}
BAT_PALS = {
    'forest': (hx('7a5a48'), hx('4f3628'), hx('a88468')),
    'cave': (hx('5a4a7e'), hx('3a2d58'), hx('8a78b8')),
    'castle': (hx('6e2f3f'), hx('451c28'), hx('a8506a')),
}


def frames():
    out = {}
    for biome, pal in SLIME_PALS.items():
        for k, v in slime(pal).items():
            out[f'slime_{biome}_{k}'] = v
    for biome, pal in BAT_PALS.items():
        for k, v in bat(pal).items():
            out[f'bat_{biome}_{k}'] = v
    for name, fn in (('goblin', goblin), ('archer', archer), ('spider', spider), ('knight', knight), ('mage', mage), ('ghost', ghost)):
        for k, v in fn().items():
            out[f'{name}_{k}'] = v
    return out
