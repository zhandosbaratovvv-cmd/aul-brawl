"""Five newer enemies: Brute, Assassin, Spearman, Bomber (ground) and the floating Eye."""
import math
import random
from common import Spr, P, hx, darker, lighter, mix
from enemies import HSpec, humanoid, dissolve, death_fall


# ============================================================ BRUTE (heavy charger with a slam)
def brute():
    W, H = 48, 48
    skin, skin_d, skin_l = hx('8a8a5a'), hx('5e5e38'), hx('b4b47a')

    def frame(ph=0.0, walk=0.0, arm=-60, lean=0, by=0, crouch=0, eyes=True, roar=False):
        s = Spr(W, H)
        cx = 22 + lean
        g = 46
        hip = g - 9 + by + crouch
        # legs: short and thick
        for side, col in ((-1, skin_d), (1, skin)):
            fx_ = cx + side * 4 + math.sin(ph + (0 if side > 0 else math.pi)) * 4 * walk
            lift = max(0, math.cos(ph + (0 if side > 0 else math.pi))) * 2 * walk
            s.line(cx + side * 3, hip, fx_, g - 2 - lift, col, 4)
            s.rect(fx_ - 2, g - 3 - lift, 6, 3, hx('4a3626'))
        # back arm
        s.line(cx - 6, hip - 15, cx - 9, hip - 5, skin_d, 4)
        s.ellipse(cx - 9, hip - 4, 2.5, 2.5, skin_d)
        # torso: big hunched barrel
        t = Spr(W, H)
        t.ellipse(cx + 1, hip - 11, 11, 10, skin)
        t.rect(cx - 7, hip - 6, 16, 6, skin)
        t.shade(skin_l, skin_d, 2)
        s.paste(t)
        s.line(cx - 3, hip - 14, cx + 5, hip - 12, skin_d)         # pecs / scar
        s.line(cx + 2, hip - 18, cx + 6, hip - 14, hx('c8484f'))   # war paint
        # loincloth + belt with a skull buckle
        lc = Spr(W, H)
        lc.poly([(cx - 8, hip - 3), (cx + 9, hip - 3), (cx + 6, hip + 4), (cx - 6, hip + 4)], hx('6e4630'))
        lc.shade(hx('8a5a3a'), hx('4a2d1f'))
        s.paste(lc)
        s.rect(cx - 8, hip - 4, 17, 2, hx('3a2418'))
        s.rect(cx, hip - 5, 3, 3, P['bone'])
        # head: small, low between the shoulders, tusks
        hx_, hy_ = cx + 7, hip - 20 + (2 if crouch else 0)
        h = Spr(W, H)
        h.ellipse(hx_, hy_, 4.5, 4, skin)
        h.shade(skin_l, skin_d)
        s.paste(h)
        s.rect(hx_ - 4, hy_ - 5, 8, 2, hx('3a2418'))               # brow / hair tuft
        if eyes:
            s.px(hx_ + 1, hy_ - 1, P['red_l'])
            s.px(hx_ + 3, hy_ - 1, P['red_l'])
        s.line(hx_ + 1, hy_ + 2, hx_ + 1, hy_ + 4 - (1 if roar else 0), P['bone'])
        s.line(hx_ + 4, hy_ + 2, hx_ + 4, hy_ + 4 - (1 if roar else 0), P['bone'])
        if roar:
            s.rect(hx_ + 2, hy_ + 1, 2, 3, P['black'])
        # front arm + spiked club
        a = math.radians(arm)
        shx, shy = cx + 6, hip - 15
        hx2, hy2 = shx + math.cos(a) * 9, shy - math.sin(a) * 9
        s.line(shx, shy, hx2, hy2, skin, 4)
        dx, dy = math.cos(a), -math.sin(a)
        c = Spr(W, H)
        c.line(hx2 - dx * 2, hy2 - dy * 2, hx2 + dx * 10, hy2 + dy * 10, hx('6e4630'), 3)
        c.ellipse(hx2 + dx * 13, hy2 + dy * 13, 4, 4, hx('8a5a3a'))
        c.shade(hx('b07a4a'), hx('4a2d1f'))
        s.paste(c)
        for k in range(5):
            ang = a + k * 1.25
            ex, ey = hx2 + dx * 13 + math.cos(ang) * 5, hy2 + dy * 13 - math.sin(ang) * 5
            s.px(ex, ey, P['steel_l'])
        s.ellipse(hx2, hy2, 2.5, 2.5, skin)
        s.outline()
        return s

    o = {}
    o['idle'] = [frame(arm=-60 + 4 * math.sin(k / 6 * math.tau), by=int(k in (2, 3, 4))) for k in range(6)]
    o['move'] = [frame(ph=k / 8 * math.tau, walk=1, arm=-70 + 10 * math.sin(k / 8 * math.tau), by=int(k % 4 in (1, 2)), lean=1) for k in range(8)]
    o['charge'] = [frame(ph=k / 4 * math.tau, walk=1.3, arm=-10, lean=4, crouch=2, roar=True) for k in range(4)]
    o['attack'] = [frame(arm=120, lean=-2), frame(arm=150, lean=-3, roar=True), frame(arm=160, lean=-3, roar=True), frame(arm=40, lean=2, crouch=2),
                   frame(arm=-50, lean=4, crouch=4, roar=True), frame(arm=-60, lean=3, crouch=3)]
    o['hurt'] = [frame(arm=100, lean=-3, roar=True)]
    base = frame(arm=100, lean=-3, roar=True)
    d = [base]
    for k, ang in enumerate((-20, -50, -80)):
        r = base.rotate(ang, 22, 45)
        sh = Spr(W, H)
        sh.paste(r, 0, -k)
        d.append(sh)
    d.append(dissolve(d[-1].copy(), 0.35, 3))
    d.append(dissolve(d[-2].copy().alpha(0.7), 0.7, 4))
    o['death'] = d
    return o


# ============================================================ ASSASSIN (blinks, dash-strikes)
def assassin():
    def hood(s, hx_, hy_, sp):
        h = Spr(sp.W, sp.H)
        h.ellipse(hx_, hy_, 4, 4.5, hx('2a2438'))
        h.poly([(hx_ - 4, hy_ - 2), (hx_ - 7, hy_ + 3), (hx_ - 2, hy_ + 3)], hx('2a2438'))
        h.shade(hx('4a4060'), hx('16121f'))
        s.paste(h)
        s.rect(hx_, hy_ - 1, 4, 3, P['black'])
        s.px(hx_ + 1, hy_, P['red_l'])
        s.px(hx_ + 3, hy_, P['red_l'])
        s.line(hx_ - 1, hy_ + 3, hx_ + 4, hy_ + 3, P['red'])   # mask/scarf

    def dag(s, x, y, ang):
        a = math.radians(ang)
        dx, dy = math.cos(a), -math.sin(a)
        s.line(x + dx, y + dy, x + dx * 7, y + dy * 7, P['steel_d'], 2)
        s.line(x + dx, y + dy, x + dx * 6, y + dy * 6, P['steel_l'])

    def back_dagger(s, sx_, sy_):
        s.line(sx_ - 3, sy_ + 4, sx_ - 7, sy_ + 9, P['steel_l'])

    def mk(**kw):
        sp = HSpec(W=32, H=32, ground=30, leg=7, torso=7, tw=3, body=hx('2a2438'), body_d=hx('16121f'), body_l=hx('4a4060'),
                   legs=hx('1e1a2a'), boots=P['black'], skin=P['skin_d'], head=hood, weapon=dag)
        def scarf(s, sx_, sy_):
            s.line(sx_ - 2, sy_, sx_ - 7, sy_ + 2 + kw.get('by', 0), P['red'], 2)
            s.line(sx_ - 7, sy_ + 2, sx_ - 10, sy_ + 1, P['red_d'])
            back_dagger(s, sx_, sy_)
        kw2 = dict(kw)
        return humanoid(sp, extra=scarf, **kw2)

    o = {}
    o['idle'] = [mk(arm=-30 + 6 * math.sin(k / 6 * math.tau), by=1 + int(k in (2, 3)), lean=1, barm=-110) for k in range(6)]
    o['move'] = [mk(ph=k / 8 * math.tau, walk=1.2, arm=-150, barm=-30, by=int(k % 4 in (1, 2)), lean=3) for k in range(8)]
    o['attack'] = [mk(arm=150, lean=-2, by=2), mk(arm=10, lean=5, by=1), mk(arm=-40, lean=5), mk(arm=-80, lean=2)]
    v = []
    base = mk(arm=-30, by=1, lean=1)
    for k in range(4):
        f = base.copy()
        dissolve(f, 0.15 + k * 0.2, k + 3)
        f.alpha(1 - k * 0.22)
        v.append(f)
    o['vanish'] = v
    o['hurt'] = [mk(arm=60, lean=-2, hurt=True)]
    o['death'] = death_fall(lambda hurt: mk(arm=60, lean=-2, hurt=True), 32, 32, (15, 29))
    return o


# ============================================================ SPEARMAN (long reach thrusts, leap stab)
def spearman():
    def helm(s, hx_, hy_, sp):
        h = Spr(sp.W, sp.H)
        h.ellipse(hx_, hy_, 4, 4, P['gold_d'])
        h.rect(hx_ - 4, hy_, 8, 3, P['gold_d'])
        h.shade(P['gold'], hx('7a5220'))
        s.paste(h)
        s.rect(hx_ + 1, hy_ - 1, 3, 4, P['out'])
        s.px(hx_ + 2, hy_, P['yellow'])
        for k in range(5):
            s.px(hx_ - 3 + k, hy_ - 5 - (1 if k in (1, 2, 3) else 0), P['red'])
            s.px(hx_ - 3 + k, hy_ - 6 - (1 if k in (2,) else 0), P['red_l'])

    def spear(reach):
        def f(s, x, y, ang):
            a = math.radians(ang)
            dx, dy = math.cos(a), -math.sin(a)
            px, py = -dy, dx
            s.line(x - dx * 8, y - dy * 8, x + dx * 18, y + dy * 18, P['wood_d'], 2)
            s.line(x - dx * 7, y - dy * 7, x + dx * 17, y + dy * 17, P['wood_l'])
            tx, ty = x + dx * 18, y + dy * 18
            tip = Spr(s.w, s.h)
            tip.poly([(tx - px * 2, ty - py * 2), (tx + dx * 6, ty + dy * 6), (tx + px * 2, ty + py * 2)], P['steel'])
            tip.shade(P['steel_l'], P['steel_dd'])
            s.paste(tip)
        return f

    def shield(s, x, y, arm):
        sh = Spr(s.w, s.h)
        sh.ellipse(x - 6, y + 4, 4, 5, hx('a3283b'))
        sh.shade(hx('d1424f'), hx('6e1a2c'))
        s.paste(sh)
        s.px(x - 6, y + 4, P['gold'])

    def mk(reach=0, **kw):
        sp = HSpec(W=60, H=40, ground=38, leg=8, torso=8, tw=3, body=hx('7a5220'), body_d=hx('4e3414'), body_l=P['gold_d'],
                   legs=hx('4e3414'), boots=P['out'], skin=P['skin'], head=helm, weapon=spear(reach), shield=shield)
        def tabard(s, sx_, sy_):
            s.rect(sx_ - 1, sy_ + 2, 3, 6, P['red_d'])
            s.px(sx_, sy_ + 4, P['gold'])
        return humanoid(sp, extra=tabard, **kw)

    o = {}
    o['idle'] = [mk(arm=-20 + 3 * math.sin(k / 6 * math.tau), wang=-15, by=int(k in (2, 3, 4)), barm=-80) for k in range(6)]
    o['move'] = [mk(ph=k / 8 * math.tau, walk=0.9, arm=-20, wang=-10, by=int(k % 4 in (1, 2)), lean=1, barm=-80) for k in range(8)]
    o['attack'] = [mk(arm=10, wang=0, lean=-2, barm=-60), mk(arm=5, wang=0, lean=-3, barm=-60), mk(arm=0, wang=0, lean=4, barm=-80),
                   mk(arm=0, wang=0, lean=5, barm=-80), mk(arm=-10, wang=-5, lean=1, barm=-80)]
    o['leap'] = [mk(arm=40, wang=60, lean=-1, by=2), mk(arm=60, wang=80, lean=0, by=-3), mk(arm=-50, wang=-70, lean=2, by=-2), mk(arm=-70, wang=-85, lean=2, by=1)]
    o['hurt'] = [mk(arm=40, wang=60, lean=-2, hurt=True)]
    o['death'] = death_fall(lambda hurt: mk(arm=40, wang=60, lean=-2, hurt=True), 60, 40, (29, 37))
    return o


# ============================================================ BOMBER (lobs fused bombs)
def bomber():
    def head(s, hx_, hy_, sp):
        h = Spr(sp.W, sp.H)
        h.ellipse(hx_, hy_, 4, 3.5, P['green'])
        h.poly([(hx_ - 3, hy_ - 1), (hx_ - 8, hy_ - 3), (hx_ - 3, hy_ + 1)], P['green'])
        h.shade(P['green_l'], P['green_d'])
        s.paste(h)
        # goggles
        s.rect(hx_ - 3, hy_ - 3, 8, 2, hx('6e4630'))
        s.rect(hx_ + 1, hy_ - 3, 2, 2, P['orange_l'])
        s.rect(hx_ + 3, hy_ - 3, 2, 2, P['orange_l'])
        s.line(hx_ + 1, hy_ + 2, hx_ + 3, hy_ + 2, P['out'])

    def bomb(hold):
        def f(s, x, y, ang):
            if not hold:
                return
            b = Spr(s.w, s.h)
            b.ellipse(x + 1, y - 1, 3, 3, hx('2a2a36'))
            b.shade(hx('5a5a6e'), P['black'])
            s.paste(b)
            s.line(x + 2, y - 4, x + 4, y - 6, P['wood_l'])
            s.px(x + 4, y - 7, P['yellow'])
            s.px(x + 5, y - 7, P['orange'])
        return f

    def mk(hold=True, **kw):
        sp = HSpec(W=32, H=32, ground=30, leg=6, torso=6, tw=3, body=hx('7a5a3a'), body_d=hx('4a3626'), body_l=hx('a07a50'),
                   legs=P['pants_d'], boots=P['out'], skin=P['green'], head=head, weapon=bomb(hold))
        def satchel(s, sx_, sy_):
            s.rect(sx_ - 6, sy_ + 2, 4, 5, hx('6e4630'))
            s.px(sx_ - 5, sy_ + 2, hx('a07a50'))
            s.ellipse(sx_ - 4, sy_ + 1, 1.5, 1.5, hx('2a2a36'))   # spare bomb peeking out
        return humanoid(sp, extra=satchel, **kw)

    o = {}
    o['idle'] = [mk(arm=-20 + 6 * math.sin(k / 6 * math.tau), by=int(k in (2, 3, 4)), barm=-110) for k in range(6)]
    o['move'] = [mk(ph=k / 8 * math.tau, walk=1, arm=-40, barm=-60, by=int(k % 4 in (1, 2)), lean=1) for k in range(8)]
    o['attack'] = [mk(arm=150, lean=-2), mk(arm=165, lean=-3), mk(arm=70, lean=1), mk(arm=20, lean=2, hold=False), mk(arm=-30, lean=1, hold=False)]
    o['hurt'] = [mk(arm=100, lean=-2, hurt=True)]
    o['death'] = death_fall(lambda hurt: mk(arm=100, lean=-2, hurt=True), 32, 32, (15, 29))
    return o


# ============================================================ EYE (floating beam caster)
def eye():
    W, H = 32, 32

    def frame(ph=0.0, glow=0, lid=0.0, alpha=1.0, up=0, squint=False):
        s = Spr(W, H)
        cx, cy = 16, 14 - up
        # wings (membranes)
        for sgn in (-1, 1):
            wgl = Spr(W, H)
            wy = int(round(-3 * math.cos(ph)))
            wgl.poly([(cx + sgn * 6, cy - 1), (cx + sgn * 13, cy - 6 + wy), (cx + sgn * 14, cy + 1 + wy), (cx + sgn * 10, cy + 3), (cx + sgn * 7, cy + 4)],
                     hx('6e2f5f'))
            wgl.shade(hx('a8508a'), hx('451c3a'))
            s.paste(wgl)
        # tendrils
        for k in range(3):
            tx0 = cx - 3 + k * 3
            for j in range(5):
                s.px(tx0 + math.sin(ph + k + j * 0.8) * 1.2, cy + 7 + j, hx('8a3a6e') if j < 3 else hx('5a2448'))
        # eyeball
        b = Spr(W, H)
        b.ellipse(cx, cy, 7, 7, hx('f0e0e0'))
        b.shade(P['white'], hx('c0a0b0'), 2)
        s.paste(b)
        # veins
        r = random.Random(3)
        for _ in range(5):
            a = r.random() * math.tau
            s.line(cx + math.cos(a) * 6, cy + math.sin(a) * 6, cx + math.cos(a + 0.3) * 4, cy + math.sin(a + 0.3) * 4, hx('d06070'))
        # iris & pupil (looks forward/right)
        ic = [hx('8e4fc9'), hx('d1424f'), hx('ff9a3c'), P['white']][min(3, glow)]
        s.ellipse(cx + 2, cy, 3.5 + glow * 0.3, 3.5 + glow * 0.3, ic)
        s.ellipse(cx + 2, cy, 1.5, 2 if not squint else 1, P['black'])
        s.px(cx + 1, cy - 2, P['white'])
        # eyelids
        if lid > 0:
            k = lid * 7.5
            for yy in range(int(cy - 8), int(cy + 9)):
                for xx in range(int(cx - 8), int(cx + 9)):
                    if (xx - cx) ** 2 + (yy - cy) ** 2 <= 7.3 ** 2 and (yy < cy - 7.5 + k or yy > cy + 7.5 - k):
                        s.px(xx, yy, hx('a8508a') if abs(yy - (cy - 7.5 + k)) < 1 or abs(yy - (cy + 7.5 - k)) < 1 else hx('8a3a6e'))
        s.outline(hx('2a1024'))
        if alpha < 1:
            s.alpha(alpha)
        return s

    o = {}
    o['idle'] = [frame(ph=k / 6 * math.tau, up=[0, 1, 1, 0, 0, 0][k], lid=1.0 if k == 4 else 0.0) for k in range(6)]
    o['move'] = o['idle']
    o['attack'] = [frame(ph=0, glow=1), frame(ph=1, glow=2), frame(ph=2, glow=3, up=1), frame(ph=3, glow=3, up=1)]
    o['hurt'] = [frame(squint=True, lid=0.4)]
    o['death'] = [frame(lid=0.5, squint=True), dissolve(frame(lid=0.8, up=-2), 0.25, 1), dissolve(frame(lid=1, up=-4, alpha=0.8), 0.5, 2),
                  dissolve(frame(lid=1, up=-6, alpha=0.6), 0.75, 3), dissolve(frame(lid=1, up=-8, alpha=0.4), 0.9, 4)]
    return o


def frames():
    out = {}
    for name, fn in (('brute', brute), ('assassin', assassin), ('spearman', spearman), ('bomber', bomber), ('eye', eye)):
        for k, v in fn().items():
            out[f'{name}_{k}'] = v
    return out
