"""FX, projectiles, pickups, item icons, UI widgets, logo and bitmap fonts."""
import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from common import Spr, P, hx, darker, lighter, mix, RARITY

FONT_DIR = '/usr/share/fonts/truetype/dejavu/'


# ================================================================== FX
def arc(w, h, cx, cy, r0, r1, a0, a1, t, col_in, col_out, thick=5, fade=1.0):
    """Crescent slash: arc from angle a0 to a1 (degrees, y-up), drawn up to fraction t."""
    s = Spr(w, h)
    a = np.zeros((h, w, 4), np.uint8)
    for y in range(h):
        for x in range(w):
            dx, dy = x - cx, cy - y
            r = math.hypot(dx, dy)
            ang = math.degrees(math.atan2(dy, dx))
            lo, hi = min(a0, a1), max(a0, a1)
            # map angle into range
            for off in (0, 360, -360):
                aa = ang + off
                if lo <= aa <= hi:
                    u = (aa - a0) / (a1 - a0)          # 0 at start, 1 at end
                    if u > t or u < t - 0.75:
                        continue
                    tail = (u - (t - 0.75)) / 0.75     # 0 tail .. 1 head
                    th = thick * (0.3 + 0.7 * tail)
                    rr = r1 - th
                    if rr <= r <= r1:
                        k = (r - rr) / max(0.5, th)
                        c = col_in if k > 0.55 else col_out
                        al = int(255 * min(1, tail * 1.4) * fade)
                        a[y, x] = (c[0], c[1], c[2], al)
                    break
    s.set_arr(a)
    return s


def fx():
    o = {}
    W = 64
    # slash1: overhead to forward-down; slash2: low to high; slash3: big vertical smash
    ts = ((0.35, 1), (0.6, 1), (0.85, 1), (1.1, 0.8), (1.35, 0.5), (1.6, 0.25))
    o['fx_slash1'] = [arc(96, 80, 40, 40, 0, 36, 125, -55, t, P['white'], P['cyan_l'], 10, f) for t, f in ts]
    o['fx_slash2'] = [arc(96, 80, 40, 40, 0, 36, -65, 105, t, P['white'], P['cyan_l'], 10, f) for t, f in ts]
    o['fx_slash3'] = [arc(104, 96, 40, 46, 0, 44, 175, -65, t, P['white'], P['gold_l'], 13, f) for t, f in ts + ((1.85, 0.12),)]
    o['fx_eslash'] = [arc(48, 48, 18, 24, 0, 18, 110, -40, t, P['white'], P['red_l'], 5, f) for t, f in ((0.5, 1), (0.9, 1), (1.3, 0.6))]
    # hit spark
    hs = []
    for k in range(4):
        s = Spr(24, 24)
        L = [5, 10, 9, 6][k]
        for i in range(8):
            a = i / 8 * math.tau + (0.3 if i % 2 else 0)
            ll = L if i % 2 == 0 else L * 0.55
            col = P['white'] if k < 2 else P['yellow']
            s.line(12, 12, 12 + math.cos(a) * ll, 12 + math.sin(a) * ll, col, 1)
        if k < 2:
            s.ellipse(12, 12, 3 - k, 3 - k, P['white'])
        if k == 3:
            s.alpha(0.6)
        hs.append(s)
    o['fx_hit'] = hs
    # dust puff
    du = []
    for k in range(5):
        s = Spr(20, 14)
        for (dx, rr) in ((-5, 3), (0, 4), (5, 3)):
            r = rr + k * 0.6
            s.ellipse(10 + dx * (1 + k * 0.25), 9 - k * 0.6, r, r * 0.8, hx('e8dcc8'))
        s.shade(P['white'], hx('b8a890'))
        s.alpha(1 - k * 0.18)
        du.append(s)
    o['fx_dust'] = du
    # explosion
    ex = []
    for k in range(6):
        s = Spr(40, 40)
        r = [6, 12, 16, 17, 18, 18][k]
        rnd = random.Random(k)
        for i in range(10):
            a = rnd.random() * math.tau
            d = rnd.random() * r * 0.6
            rr = r * (0.35 + rnd.random() * 0.25) * (1 - k * 0.1)
            col = [P['white'], P['fire_l'], P['fire'], P['fire_d'], P['shadow'], P['shadow']][min(5, k + (i % 2))]
            s.ellipse(20 + math.cos(a) * d, 20 + math.sin(a) * d, rr, rr, col)
        if k >= 4:
            s.alpha(0.7 - (k - 4) * 0.3)
        ex.append(s)
    o['fx_explosion'] = ex
    # hero special: energy wave
    wv = []
    for k in range(3):
        s = arc(40, 40, 8, 20, 0, 18, 75, -75, 1.0, P['white'], P['cyan'], 7 - k, 1.0)
        s2 = arc(40, 40, 4, 20, 0, 14, 70, -70, 1.0, P['cyan_l'], P['cyan_d'], 4, 0.7)
        s.paste(s2)
        wv.append(s)
    o['fx_wave'] = wv
    # soft glow / beam / pixel
    g = np.zeros((32, 32, 4), np.uint8)
    for y in range(32):
        for x in range(32):
            d = math.hypot(x - 15.5, y - 15.5) / 16
            g[y, x] = (255, 255, 255, int(max(0, 1 - d) ** 2 * 255))
    gs = Spr(32, 32)
    gs.set_arr(g)
    o['fx_glow'] = [gs]
    b = np.zeros((64, 16, 4), np.uint8)
    for y in range(64):
        for x in range(16):
            dx = abs(x - 7.5) / 8
            b[y, x] = (255, 255, 255, int((1 - dx) ** 1.5 * (y / 63) ** 1.3 * 255))
    bs = Spr(16, 64)
    bs.set_arr(b)
    o['fx_beam'] = [bs]
    px = Spr(4, 4)
    px.rect(0, 0, 4, 4, P['white'])
    o['px'] = [px]
    ring = Spr(64, 64)
    ring.ellipse(32, 32, 31, 31, P['white'])
    ring.ellipse(32, 32, 27, 27, (0, 0, 0, 0))
    o['fx_ring'] = [ring]
    circ = Spr(8, 8)
    circ.ellipse(3.5, 3.5, 3.5, 3.5, P['white'])
    o['fx_circle'] = [circ]
    return o


# ================================================================== projectiles
def projectiles():
    o = {}
    a = Spr(14, 5)
    a.line(0, 2, 10, 2, P['wood_l'])
    a.poly([(10, 0), (13, 2), (10, 4)], P['steel'])
    a.line(0, 0, 2, 2, P['white'])
    a.line(0, 4, 2, 2, P['white'])
    a.outline()
    o['proj_arrow'] = [a]
    orbs = []
    for k in range(4):
        s = Spr(14, 14)
        s.ellipse(7, 7, 5, 5, P['purple'])
        s.ellipse(7, 7, 3, 3, P['purple_l'])
        s.px(6, 5, P['white'])
        for i in range(3):
            ang = k * 0.8 + i * 2.1
            s.px(7 + math.cos(ang) * 6, 7 + math.sin(ang) * 6, P['purple_l'])
        orbs.append(s)
    o['proj_orb'] = orbs
    seed = Spr(10, 10)
    sl = Spr(10, 10)
    sl.ellipse(5, 6, 3, 3.5, P['wood'])
    sl.shade(P['wood_l'], P['wood_d'])
    seed.paste(sl)
    seed.rect(2, 2, 7, 3, P['hair_d'])
    seed.px(5, 1, P['hair_d'])
    seed.outline()
    o['proj_seed'] = [seed]
    sh = Spr(12, 7)
    sh.poly([(0, 3), (4, 0), (11, 3), (4, 6)], P['cyan'])
    sh.shade(P['cyan_l'], P['cyan_d'])
    sh.outline()
    o['proj_shard'] = [sh]
    fb = []
    for k in range(4):
        s = Spr(16, 16)
        for i in range(5):
            ang = i * 1.3 + k * 0.9
            s.ellipse(6 - i * 1.0 + math.cos(ang), 8 + math.sin(ang) * 1.5, 4 - i * 0.6, 4 - i * 0.6, [P['white'], P['green_l'], P['green'], P['green_d'], P['green_d']][i])
        s.ellipse(9, 8, 4, 4, P['green_l'])
        s.ellipse(9, 8, 2, 2, P['white'])
        fb.append(s)
    o['proj_fire'] = fb
    sp = Spr(16, 32)
    spl = Spr(16, 32)
    spl.poly([(2, 31), (6, 10), (8, 0), (10, 10), (14, 31)], P['wood'])
    spl.line(5, 18, 1, 12, P['wood'], 2)
    spl.shade(P['wood_l'], P['wood_d'])
    sp.paste(spl)
    sp.rect(9, 14, 2, 2, P['leaf'])
    sp.outline()
    o['proj_root'] = [sp]
    st = Spr(12, 24)
    stl = Spr(12, 24)
    stl.poly([(1, 0), (11, 0), (6, 23)], P['cyan_d'])
    stl.shade(P['cyan_l'], P['rock_d'])
    st.paste(stl)
    st.outline()
    o['proj_stalactite'] = [st]
    sw = []
    for k in range(3):
        s = Spr(24, 20)
        for i in range(3):
            x0 = 4 + i * 6 + k
            s.poly([(x0, 19), (x0 + 3, 19 - (12 - i * 3 + k * 2)), (x0 + 6, 19)], [P['white'], P['cyan_l'], P['cyan']][i] if True else None)
        s.alpha(0.9)
        sw.append(s)
    o['proj_shock'] = sw
    sk = []
    for k in range(2):
        s = Spr(14, 14)
        s.ellipse(7, 7, 6, 6, P['green_d'])
        sl2 = Spr(14, 14)
        sl2.ellipse(7, 6, 4, 4, P['bone'])
        sl2.rect(4, 8, 6, 3, P['bone'])
        sl2.shade(P['white'], P['bone_d'])
        s.paste(sl2)
        s.rect(5, 6, 2, 2, P['green_l'] if k else P['black'])
        s.rect(8, 6, 2, 2, P['green_l'] if k else P['black'])
        sk.append(s)
    o['proj_skull'] = sk
    # bomb with a sputtering fuse
    bm = []
    for k in range(2):
        s = Spr(14, 14)
        b = Spr(14, 14)
        b.ellipse(7, 8, 4.5, 4.5, hx('2a2a36'))
        b.shade(hx('6a6a7e'), P['black'])
        s.paste(b)
        s.rect(6, 2, 3, 2, P['steel_d'])
        s.line(8, 2, 10, 0, P['wood_l'])
        s.px(10 + k, 0, P['yellow'])
        s.px(11 - k, 1, P['orange'])
        s.outline()
        bm.append(s)
    o['proj_bomb'] = bm
    wb = Spr(14, 14)
    for k in range(4):
        a = k / 4 * math.pi
        wb.line(7 + math.cos(a) * 6, 7 + math.sin(a) * 6, 7 - math.cos(a) * 6, 7 - math.sin(a) * 6, (235, 235, 245, 220))
    for rr in (2, 4, 6):
        pts = [(7 + math.cos(k / 8 * math.tau) * rr, 7 + math.sin(k / 8 * math.tau) * rr) for k in range(9)]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            wb.line(x0, y0, x1, y1, (235, 235, 245, 200))
    o['proj_web'] = [wb]
    pa = Spr(16, 5)
    pa.line(0, 2, 11, 2, P['gold_l'])
    pa.poly([(11, 0), (15, 2), (11, 4)], P['cyan_l'])
    pa.line(0, 0, 2, 2, P['cyan'])
    pa.line(0, 4, 2, 2, P['cyan'])
    pa.outline()
    o['proj_parrow'] = [pa]
    bo = []
    for k in range(3):
        s = Spr(14, 14)
        s.ellipse(7, 7, 4 - k * 0.5, 4 - k * 0.5, P['cyan'])
        s.ellipse(7, 7, 2, 2, P['white'])
        for i in range(4):
            a = i / 4 * math.tau + k * 0.7
            s.px(7 + math.cos(a) * 6, 7 + math.sin(a) * 6, P['cyan_l'])
        bo.append(s)
    o['proj_bolt'] = bo
    # spectral orbiting scythe
    sc = Spr(22, 22)
    pts = []
    for i in range(14):
        t = i / 13
        a = math.pi * 0.95 * t - 0.2
        pts.append((11 + math.cos(a) * (9 - t * 2), 11 - math.sin(a) * (9 - t * 2)))
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        sc.line(x0, y0, x1, y1, P['cyan_l'], 2)
    for (x0, y0), (x1, y1) in zip(pts[:-3], pts[1:-2]):
        sc.line(x0 * 0.9 + 1.1, y0 * 0.9 + 1.1, x1 * 0.9 + 1.1, y1 * 0.9 + 1.1, P['white'])
    sc.line(11, 11, 4, 19, P['purple_l'], 2)
    sc.px(3, 20, P['white'])
    sc.outline(P['purple_dd'])
    o['proj_scythe'] = [sc]
    # laser strip (stretched along its length in the engine)
    lz = np.zeros((8, 8, 4), np.uint8)
    for y in range(8):
        d = abs(y - 3.5) / 4
        lz[y, :] = (255, 255, 255, int(max(0, 1 - d) ** 1.5 * 255))
    lzs = Spr(8, 8)
    lzs.set_arr(lz)
    o['fx_laser'] = [lzs]
    # spear thrust streak
    th = []
    for k in range(4):
        s = Spr(80, 16)
        L = [40, 72, 76, 60][k]
        for x in range(L):
            t = x / max(1, L - 1)
            al = int(255 * t * [1, 1, 0.7, 0.35][k])
            s.px(x, 7, (255, 255, 255, al))
            if 0.3 < t:
                s.px(x, 6, (200, 250, 255, al // 2))
                s.px(x, 8, (200, 250, 255, al // 2))
        th.append(s)
    o['fx_thrust'] = th
    return o


# ================================================================== pickups & item icons
def coin_frames():
    fr = []
    for k, w in enumerate((3.5, 2.5, 1, 2.5)):
        s = Spr(10, 10)
        c = Spr(10, 10)
        c.ellipse(5, 5, w, 3.5, P['gold'])
        c.shade(P['gold_l'], P['gold_d'])
        s.paste(c)
        if w > 2:
            s.line(5, 3, 5, 7, P['gold_d'])
        s.outline()
        fr.append(s)
    return fr


def potion(col, cd, cl, big=False):
    s = Spr(16, 16)
    b = Spr(16, 16)
    r = 5 if big else 4
    b.ellipse(8, 10, r, r, P['steel_l'])
    b.rect(6, 2, 4, 5, P['steel_l'])
    s.paste(b)
    liq = Spr(16, 16)
    liq.ellipse(8, 10, r - 1, r - 1, col)
    liq.rect(5 - (1 if big else 0), 8, 7 + (2 if big else 0), 1, col)
    liq.shade(cl, cd)
    s.paste(liq)
    s.rect(6, 1, 4, 2, P['wood'])
    s.px(6, 8, P['white'])
    s.px(6, 9, P['white'])
    s.outline()
    return s


def weapon_icon(kind, blade, blade_d, blade_l, hilt):
    s = Spr(16, 16)
    if kind in (0, 1, 4, 5):     # straight swords (lengths/widths vary)
        L = [10, 12, 9, 11, 12, 13][kind]
        wdt = [2, 2, 2, 3, 1, 3][kind]
        x0, y0 = 3, 12
        for i in range(L):
            for w in range(wdt):
                s.px(x0 + 2 + i - w, y0 - 2 - i, blade if w == 0 else blade_d)
        s.px(x0 + 2 + L - 1, y0 - 2 - L, blade_l)
        s.line(x0 - 1, y0 - 3, x0 + 3, y0 + 1, hilt)    # guard
        s.line(x0, y0, x0 - 2, y0 + 2, P['wood_d'], 1)
        s.px(x0 - 3, y0 + 3, hilt)
        if kind == 5:
            s.px(x0 + 1, y0 - 1, P['red_l'])
    elif kind == 2:              # axe
        s.line(4, 14, 11, 3, P['wood'], 2)
        a = Spr(16, 16)
        a.poly([(8, 2), (14, 1), (15, 7), (11, 8)], blade)
        a.shade(blade_l, blade_d)
        s.paste(a)
    elif kind == 3:              # mace
        s.line(3, 14, 10, 6, P['wood'], 2)
        m = Spr(16, 16)
        m.ellipse(11, 5, 3.5, 3.5, blade)
        m.shade(blade_l, blade_d)
        s.paste(m)
        for dx, dy in ((0, -5), (5, 0), (-4, -3), (3, 4)):
            s.px(11 + dx * 0.9, 5 + dy * 0.9, blade_l)
    elif kind == 6:              # curved saber
        pts = [(4 + i, 11 - i - int(0.06 * i * i)) for i in range(11)]
        for x, y in pts:
            s.px(x, y, blade)
            s.px(x, y + 1, blade_d)
        s.line(2, 10, 5, 13, hilt)
        s.line(3, 12, 1, 14, P['wood_d'])
    elif kind == 7:              # spear/glaive
        s.line(2, 14, 11, 5, P['wood'], 1)
        g = Spr(16, 16)
        g.poly([(10, 6), (15, 0), (13, 7)], blade)
        g.shade(blade_l, blade_d)
        s.paste(g)
        s.px(10, 6, hilt)
    s.outline()
    return s


def icon_spear(s):
    s.line(2, 14, 12, 4, P['wood'], 1)
    s.poly([(11, 3), (15, 0), (13, 5)], P['steel_l'])
    s.px(10, 6, P['red'])


def icon_hammer(s):
    s.line(3, 14, 10, 7, P['wood'], 2)
    h = Spr(16, 16)
    h.poly([(7, 3), (11, 0), (15, 4), (11, 8)], P['steel_d'])
    h.shade(P['steel_l'], P['steel_dd'])
    s.paste(h)


def icon_daggers(s):
    for flip in (0, 1):
        x0 = 3 if not flip else 12
        dx = 1 if not flip else -1
        s.line(x0, 13, x0 + dx * 7, 4, P['steel_l'])
        s.line(x0 + dx * -1, 11, x0 + dx * 2, 13, P['gold'])


def icon_twin(s):
    s.line(2, 13, 12, 2, P['steel_l'])
    s.line(4, 14, 14, 3, P['steel_d'])
    s.line(1, 11, 4, 14, P['gold'])


def icon_scythes(s):
    for cx_, cy_ in ((6, 7), (10, 9)):
        for i in range(8):
            a = math.pi * 0.9 * i / 7
            s.px(cx_ + math.cos(a) * 5, cy_ - math.sin(a) * 4, P['cyan_l'])
    s.px(4, 13, P['purple_l'])


def icon_sickles(s):
    for i in range(10):
        a = math.pi * 1.1 * i / 9 - 0.3
        s.px(8 + math.cos(a) * 6, 7 - math.sin(a) * 5, P['purple_l'] if i % 2 else P['white'])
    s.line(8, 7, 3, 14, P['wood'], 1)


def icon_bow(s):
    for i in range(-6, 7):
        s.px(6 + int(2.5 * math.cos(i / 6 * 1.3)), 8 + i, P['wood'])
    s.line(6, 2, 6, 14, P['white'])
    s.line(6, 8, 14, 8, P['wood_l'])
    s.px(14, 8, P['steel_l'])


def icon_crossbow(s):
    s.line(3, 8, 13, 8, P['wood'], 2)
    for i in range(-5, 6):
        s.px(10 + int(1.5 * math.cos(i / 5 * 1.3)), 8 + i, P['steel_d'])
    s.line(10, 3, 5, 8, P['white'])
    s.line(10, 13, 5, 8, P['white'])


def icon_staff(s):
    s.line(4, 15, 11, 4, P['wood'], 2)
    g = Spr(16, 16)
    g.ellipse(12, 3, 2.5, 2.5, P['purple_l'])
    g.shade(P['white'], P['purple'])
    s.paste(g)


def icon_wand(s):
    s.line(3, 14, 10, 6, P['wood_d'], 2)
    s.poly([(10, 1), (12, 5), (15, 6), (12, 8), (11, 12), (9, 8), (6, 7), (9, 5)], P['yellow'])
    s.px(10, 6, P['white'])


def helmet_icon(kind, c, cd, cl):
    s = Spr(16, 16)
    h = Spr(16, 16)
    h.ellipse(8, 8, 6, 6, c)
    h.rect(2, 8, 13, 5, c)
    h.shade(cl, cd)
    s.paste(h)
    if kind == 0:
        s.line(4, 9, 12, 9, P['out'])
        s.line(8, 9, 8, 13, P['out'])
    elif kind == 1:
        s.rect(4, 8, 8, 2, P['out'])
        s.line(8, 1, 8, 4, P['red'], 2)
    elif kind == 2:
        s.poly([(2, 5), (0, 0), (5, 3)], P['bone'])
        s.poly([(13, 5), (15, 0), (11, 3)], P['bone'])
        s.rect(5, 9, 6, 1, P['out'])
    else:
        for x in (4, 8, 12):
            s.poly([(x - 1, 3), (x, 0), (x + 1, 3)], P['gold'])
        s.px(8, 6, P['red_l'])
        s.rect(5, 9, 6, 1, P['out'])
    s.outline()
    return s


def armor_icon(kind, c, cd, cl):
    s = Spr(16, 16)
    a = Spr(16, 16)
    a.poly([(2, 3), (6, 1), (10, 1), (14, 3), (14, 7), (12, 7), (12, 15), (4, 15), (4, 7), (2, 7)], c)
    a.shade(cl, cd)
    s.paste(a)
    s.poly([(6, 1), (8, 4), (10, 1)], P['out'])
    if kind == 1:
        s.line(4, 9, 12, 9, cd)
        s.line(4, 12, 12, 12, cd)
    elif kind == 2:
        s.rect(7, 5, 2, 9, P['gold'])
        s.rect(5, 8, 6, 2, P['gold'])
    elif kind == 3:
        s.ellipse(8, 9, 2, 2, P['cyan_l'])
    s.line(4, 13, 12, 13, P['wood_d'])
    s.outline()
    return s


def amulet_icon(gem, gd, gl):
    s = Spr(16, 16)
    s.line(3, 1, 8, 7, P['gold_d'])
    s.line(13, 1, 8, 7, P['gold_d'])
    g = Spr(16, 16)
    g.ellipse(8, 10, 4, 4, P['gold'])
    g.shade(P['gold_l'], P['gold_d'])
    s.paste(g)
    gg = Spr(16, 16)
    gg.ellipse(8, 10, 2.5, 2.5, gem)
    gg.shade(gl, gd)
    s.paste(gg)
    s.px(7, 9, P['white'])
    s.outline()
    return s


def icons():
    o = {}
    mats = [(P['steel'], P['steel_d'], P['steel_l'], P['gold_d']), (P['steel_l'], P['steel_d'], P['white'], P['gold']),
            (P['cyan'], P['cyan_d'], P['cyan_l'], P['purple']), (P['red'], P['red_d'], P['red_l'], P['gold'])]
    for k in range(8):
        m = mats[k % 4]
        o[f'icon_weapon{k}'] = [weapon_icon(k, *m)]
    for k, fn in enumerate((icon_spear, icon_hammer, icon_daggers, icon_twin, icon_scythes, icon_sickles, icon_bow, icon_crossbow, icon_staff, icon_wand)):
        s = Spr(16, 16)
        fn(s)
        s.outline()
        o[f'icon_weapon{8 + k}'] = [s]
    hmats = [(P['wood'], P['wood_d'], P['wood_l']), (P['steel_d'], P['steel_dd'], P['steel']), (P['bone'], P['bone_d'], P['white']),
             (P['gold'], P['gold_d'], P['gold_l'])]
    for k in range(4):
        o[f'icon_helmet{k}'] = [helmet_icon(k, *hmats[k])]
    amats = [(P['wood'], P['wood_d'], P['wood_l']), (P['steel_d'], P['steel_dd'], P['steel']), (P['red'], P['red_d'], P['red_l']),
             (P['purple'], P['purple_d'], P['purple_l'])]
    for k in range(4):
        o[f'icon_armor{k}'] = [armor_icon(k, *amats[k])]
    gems = [(P['red'], P['red_d'], P['red_l']), (P['blue'], P['blue_d'], P['blue_l']), (P['green'], P['green_d'], P['green_l']),
            (P['purple'], P['purple_d'], P['purple_l'])]
    for k in range(4):
        o[f'icon_amulet{k}'] = [amulet_icon(*gems[k])]
    o['icon_potion'] = [potion(P['red'], P['red_d'], P['red_l'])]
    o['icon_potion_big'] = [potion(P['red'], P['red_d'], P['red_l'], True)]
    o['icon_box'] = [box_icon()]
    o['coin'] = coin_frames()
    return o


def box_icon():
    s = Spr(16, 16)
    b = Spr(16, 16)
    b.rect(2, 5, 12, 10, P['wood'])
    b.shade(P['wood_l'], P['wood_d'])
    s.paste(b)
    s.rect(2, 5, 12, 2, P['gold_d'])
    s.rect(7, 5, 2, 10, P['gold_d'])
    s.px(8, 3, P['yellow'])
    s.px(6, 2, P['yellow'])
    s.px(10, 2, P['yellow'])
    s.outline()
    return s


# ================================================================== UI icons
def ui_icons():
    o = {}

    def mk(fn, size=16, outline=True):
        s = Spr(size, size)
        fn(s)
        if outline:
            s.outline()
        return [s]

    def heart(s):
        h = Spr(16, 16)
        h.ellipse(5, 6, 3.5, 3.5, P['red'])
        h.ellipse(10, 6, 3.5, 3.5, P['red'])
        h.poly([(1.5, 7), (8, 14), (14, 7)], P['red'])
        h.shade(P['red_l'], P['red_d'])
        s.paste(h)
        s.px(4, 4, P['white'])
    o['ui_heart'] = mk(heart)

    def sword(s):
        s.line(3, 12, 12, 3, P['steel'], 2)
        s.line(4, 12, 12, 4, P['steel_d'])
        s.line(2, 9, 6, 13, P['gold'])
        s.line(3, 13, 1, 15, P['wood_d'])
    o['ui_sword'] = mk(sword)

    def bolt(s):
        s.poly([(9, 1), (3, 9), (7, 9), (5, 15), (13, 6), (9, 6), (11, 1)], P['yellow'])
        s.px(8, 3, P['white'])
    o['ui_speed'] = mk(bolt)

    def crit(s):
        for i in range(8):
            a = i / 8 * math.tau
            L = 7 if i % 2 == 0 else 4
            s.line(8, 8, 8 + math.cos(a) * L, 8 + math.sin(a) * L, P['orange'], 2 if i % 2 == 0 else 1)
        s.ellipse(8, 8, 2, 2, P['yellow'])
    o['ui_crit'] = mk(crit)

    def skull(s):
        h = Spr(16, 16)
        h.ellipse(8, 7, 5, 5, P['bone'])
        h.rect(5, 10, 7, 4, P['bone'])
        h.shade(P['white'], P['bone_d'])
        s.paste(h)
        s.rect(5, 7, 2, 2, P['red'])
        s.rect(9, 7, 2, 2, P['red'])
        s.line(6, 13, 10, 13, P['bone_dd'])
    o['ui_critdmg'] = mk(skull)

    def shield(s):
        h = Spr(16, 16)
        h.poly([(2, 2), (14, 2), (14, 8), (8, 15), (2, 8)], P['steel_d'])
        h.shade(P['steel'], P['steel_dd'])
        s.paste(h)
        s.poly([(8, 3), (13, 3), (13, 8), (8, 13)], P['blue'])
        s.px(4, 4, P['white'])
    o['ui_shield'] = mk(shield)

    def drop(s):
        h = Spr(16, 16)
        h.ellipse(8, 10, 4.5, 4.5, P['red'])
        h.poly([(4, 9), (8, 1), (12, 9)], P['red'])
        h.shade(P['red_l'], P['red_dd'])
        s.paste(h)
        s.px(6, 9, P['white'])
    o['ui_lifesteal'] = mk(drop)

    def boot(s):
        h = Spr(16, 16)
        h.poly([(4, 2), (9, 2), (9, 10), (14, 11), (14, 14), (4, 14)], P['boot'])
        h.shade(P['wood_l'], P['boot_d'])
        s.paste(h)
        s.line(1, 5, 3, 5, P['white'])
        s.line(0, 8, 3, 8, P['white'])
    o['ui_move'] = mk(boot)

    def hourglass(s):
        s.rect(3, 1, 10, 2, P['wood'])
        s.rect(3, 13, 10, 2, P['wood'])
        s.poly([(4, 3), (12, 3), (8, 8), (12, 13), (4, 13), (8, 8)], P['cyan_l'])
        s.poly([(6, 4), (10, 4), (8, 7)], P['gold'])
        s.poly([(6, 12), (10, 12), (8, 10)], P['gold'])
    o['ui_cdr'] = mk(hourglass)

    def coin(s):
        h = Spr(16, 16)
        h.ellipse(8, 8, 6, 6, P['gold'])
        h.shade(P['gold_l'], P['gold_d'], 2)
        s.paste(h)
        s.rect(7, 4, 2, 8, P['gold_d'])
    o['ui_gold'] = mk(coin)

    def star(s):
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i / 10 * math.tau
            r = 7 if i % 2 == 0 else 3
            pts.append((8 + math.cos(a) * r, 8.5 + math.sin(a) * r))
        h = Spr(16, 16)
        h.poly(pts, P['yellow'])
        h.shade(P['white'], P['gold_d'])
        s.paste(h)
    o['ui_xp'] = mk(star)

    def plus(s):
        s.rect(6, 2, 4, 12, P['green'])
        s.rect(2, 6, 12, 4, P['green'])
        s.rect(7, 3, 1, 3, P['green_l'])
    o['ui_regen'] = mk(plus)

    def clover(s):
        for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3)):
            s.ellipse(8 + dx, 7 + dy, 3, 3, P['green'])
        s.line(8, 9, 10, 15, P['green_d'])
        s.px(6, 5, P['green_l'])
    o['ui_luck'] = mk(clover)

    def bag(s):
        h = Spr(16, 16)
        h.ellipse(8, 10, 6, 5, P['wood'])
        h.rect(5, 2, 6, 5, P['wood'])
        h.shade(P['wood_l'], P['wood_d'])
        s.paste(h)
        s.line(4, 6, 12, 6, P['gold'])
        s.rect(7, 9, 2, 2, P['gold'])
    o['ui_bag'] = mk(bag)

    def pause(s):
        s.rect(4, 3, 3, 10, P['white'])
        s.rect(9, 3, 3, 10, P['white'])
    o['ui_pause'] = mk(pause)

    def gear(s):
        for i in range(8):
            a = i / 8 * math.tau
            s.rect(8 + math.cos(a) * 6 - 1, 8 + math.sin(a) * 6 - 1, 3, 3, P['steel'])
        s.ellipse(8, 8, 5, 5, P['steel'])
        s.ellipse(8, 8, 2, 2, (0, 0, 0, 0))
    o['ui_gear'] = mk(gear)

    def close(s):
        s.line(3, 3, 12, 12, P['red_l'], 3)
        s.line(12, 3, 3, 12, P['red_l'], 3)
    o['ui_close'] = mk(close)

    def up(s):
        s.poly([(8, 2), (14, 9), (10, 9), (10, 14), (6, 14), (6, 9), (2, 9)], P['green'])
        s.line(8, 3, 4, 8, P['green_l'])
    o['ui_up'] = mk(up)

    def down(s):
        s.poly([(8, 14), (14, 7), (10, 7), (10, 2), (6, 2), (6, 7), (2, 7)], P['red'])
        s.line(6, 3, 6, 7, P['red_l'])
    o['ui_down'] = mk(down)

    def jump(s):
        s.poly([(8, 1), (14, 8), (10, 8), (10, 14), (6, 14), (6, 8), (2, 8)], P['white'])
    o['ui_jump'] = mk(jump)

    def dash(s):
        s.poly([(6, 3), (13, 8), (6, 13)], P['white'])
        s.line(1, 5, 4, 5, P['white'])
        s.line(0, 8, 4, 8, P['white'])
        s.line(1, 11, 4, 11, P['white'])
    o['ui_dash'] = mk(dash)

    def special(s):
        for i in range(12):
            a = i / 12 * math.tau
            L = 7 if i % 2 == 0 else 4
            s.line(8, 8, 8 + math.cos(a) * L, 8 + math.sin(a) * L, P['cyan_l'], 1)
        s.ellipse(8, 8, 3, 3, P['white'])
    o['ui_special'] = mk(special)

    def play(s):
        s.poly([(4, 2), (13, 8), (4, 14)], P['white'])
    o['ui_play'] = mk(play)

    def home(s):
        s.poly([(1, 8), (8, 1), (15, 8)], P['red'])
        s.rect(3, 8, 10, 7, P['wood_l'])
        s.rect(7, 10, 3, 5, P['wood_d'])
    o['ui_home'] = mk(home)

    def note(s):
        s.rect(5, 3, 2, 9, P['white'])
        s.rect(11, 2, 2, 9, P['white'])
        s.rect(5, 2, 8, 2, P['white'])
        s.ellipse(4, 12, 2.5, 2, P['white'])
        s.ellipse(10, 11, 2.5, 2, P['white'])
    o['ui_music'] = mk(note)

    def speaker(s):
        s.rect(2, 6, 4, 5, P['white'])
        s.poly([(5, 6), (10, 2), (10, 14), (5, 10)], P['white'])
        s.line(12, 5, 12, 11, P['white'])
        s.line(14, 3, 14, 13, P['white'])
    o['ui_sfx'] = mk(speaker)

    def anv(s):
        s.poly([(1, 4), (14, 4), (14, 7), (10, 8), (10, 10), (12, 13), (4, 13), (6, 10), (6, 8), (1, 6)], P['steel_d'])
        s.line(1, 4, 14, 4, P['steel_l'])
        s.line(10, 1, 13, 3, P['wood'], 2)
    o['ui_anvil'] = mk(anv)

    def lock(s):
        s.rect(3, 7, 10, 8, P['gold'])
        s.ellipse(8, 6, 4, 4, P['steel_d'])
        s.ellipse(8, 6, 2, 2, (0, 0, 0, 0))
        s.rect(7, 10, 2, 3, P['out'])
    o['ui_lock'] = mk(lock)

    def trash(s):
        s.rect(3, 4, 10, 2, P['steel'])
        s.rect(4, 6, 8, 9, P['steel_d'])
        s.line(6, 7, 6, 13, P['steel_dd'])
        s.line(9, 7, 9, 13, P['steel_dd'])
        s.rect(6, 2, 4, 2, P['steel'])
    o['ui_trash'] = mk(trash)
    return o


# ================================================================== UI frames
def ui_frames():
    o = {}

    def panel(fill, border, hi, size=24):
        s = Spr(size, size)
        s.rect(0, 0, size, size, P['out'])
        s.rect(1, 1, size - 2, size - 2, border)
        s.rect(3, 3, size - 6, size - 6, fill)
        s.line(2, 1, size - 3, 1, hi)
        s.line(1, 2, 1, size - 3, hi)
        s.line(3, 3, size - 4, 3, darker(fill, 0.75))
        for x, y in ((1, 1), (size - 2, 1), (1, size - 2), (size - 2, size - 2)):
            s.px(x, y, P['out'])
        return s
    o['ui_panel'] = [panel(hx('2a2040'), hx('6a5a8a'), hx('9a8ac0'))]
    o['ui_panel_dark'] = [panel(hx('1a1428'), hx('4a3d66'), hx('6a5a8a'))]
    o['ui_button'] = [panel(hx('c48a3a'), hx('8a5426'), hx('ffd080'))]
    o['ui_button_down'] = [panel(hx('9a6828'), hx('6a3e1a'), hx('c48a3a'))]
    o['ui_button_blue'] = [panel(hx('3a6ab8'), hx('24487e'), hx('7aa8f0'))]
    o['ui_button_green'] = [panel(hx('3a9a4a'), hx('246a30'), hx('8ae08a'))]
    o['ui_button_red'] = [panel(hx('b83a4a'), hx('7e2430'), hx('f07a8a'))]
    o['ui_button_gray'] = [panel(hx('5a5868'), hx('3a3848'), hx('8a88a0'))]
    sl = Spr(20, 20)
    sl.rect(0, 0, 20, 20, P['out'])
    sl.rect(1, 1, 18, 18, hx('3a3050'))
    sl.rect(2, 2, 16, 16, hx('1e1830'))
    sl.line(2, 18, 18, 18, hx('4a4066'))
    o['ui_slot'] = [sl]
    # rarity glow frame (white; tinted in engine)
    gf = Spr(20, 20)
    gf.rect(0, 0, 20, 20, P['white'])
    gf.rect(2, 2, 16, 16, (0, 0, 0, 0))
    o['ui_slot_frame'] = [gf]
    bar = Spr(12, 8)
    bar.rect(0, 0, 12, 8, P['out'])
    bar.rect(1, 1, 10, 6, hx('3a2a3a'))
    o['ui_bar'] = [bar]
    # touch controls
    def circle_btn(r, a_fill, a_ring):
        s = Spr(r * 2 + 2, r * 2 + 2)
        c = r + 0.5
        s.ellipse(c, c, r, r, hx('ffffff', a_ring))
        s.ellipse(c, c, r - 2, r - 2, hx('1a1428', a_fill))
        s.ellipse(c, c - 1, r - 3, r - 4, hx('ffffff', 30))
        s.ellipse(c, c + 1, r - 3, r - 3, hx('1a1428', a_fill))
        return s
    o['ui_touch_btn'] = [circle_btn(24, 140, 170)]
    o['ui_touch_btn_down'] = [circle_btn(24, 200, 240)]
    jb = Spr(82, 82)
    jb.ellipse(41, 41, 40, 40, hx('ffffff', 90))
    jb.ellipse(41, 41, 38, 38, hx('1a1428', 90))
    for i in range(4):
        a = i * math.pi / 2
        x, y = 41 + math.cos(a) * 31, 41 + math.sin(a) * 31
        jb.ellipse(x, y, 2, 2, hx('ffffff', 120))
    o['ui_joy_base'] = [jb]
    kn = Spr(34, 34)
    kn.ellipse(17, 17, 16, 16, hx('ffffff', 170))
    kn.ellipse(17, 17, 13, 13, hx('d8d0f0', 190))
    kn.ellipse(15, 14, 6, 5, hx('ffffff', 200))
    o['ui_joy_knob'] = [kn]
    return o


# ================================================================== font + logo
CHARS = [chr(c) for c in range(32, 127)] + [chr(c) for c in range(0x410, 0x450)] + list('ЁёАа№•×—–«»▲▼♥★…·')


def build_font(path_png, path_fnt, ttf, size, name):
    font = ImageFont.truetype(FONT_DIR + ttf, size)
    asc, desc = font.getmetrics()
    glyphs = []
    seen = set()
    for ch in CHARS:
        if ch in seen:
            continue
        seen.add(ch)
        bbox = font.getbbox(ch)
        adv = int(round(font.getlength(ch)))
        if ch == ' ' or bbox[2] <= bbox[0]:
            glyphs.append((ch, None, 0, 0, adv))
            continue
        l, t, r, b = bbox
        w, h = r - l, b - t
        im = Image.new('L', (w + 2, h + 2), 0)
        d = ImageDraw.Draw(im)
        d.fontmode = '1'
        d.text((1 - l, 1 - t), ch, font=font, fill=255)
        a = np.array(im) > 127
        rgba = np.zeros((h + 2, w + 2, 4), np.uint8)
        # outline
        o = np.zeros_like(a)
        o[1:, :] |= a[:-1, :]
        o[:-1, :] |= a[1:, :]
        o[:, 1:] |= a[:, :-1]
        o[:, :-1] |= a[:, 1:]
        o[1:, 1:] |= a[:-1, :-1]
        o[:-1, :-1] |= a[1:, 1:]
        o[1:, :-1] |= a[:-1, 1:]
        o[:-1, 1:] |= a[1:, :-1]
        rgba[o & ~a] = (20, 14, 30, 255)
        rgba[a] = (255, 255, 255, 255)
        glyphs.append((ch, Image.fromarray(rgba, 'RGBA'), l - 1, t - 1, adv))
    # pack
    W = 256
    x = y = 0
    row = 0
    places = []
    for ch, im, xo, yo, adv in glyphs:
        if im is None:
            places.append((ch, 0, 0, 0, 0, 0, 0, adv))
            continue
        if x + im.width + 1 > W:
            x = 0
            y += row + 1
            row = 0
        places.append((ch, x, y, im.width, im.height, xo, yo, adv, im))
        x += im.width + 1
        row = max(row, im.height)
    H = 1
    while H < y + row + 1:
        H *= 2
    sheet = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    lines = []
    for p in places:
        if len(p) == 9:
            sheet.alpha_composite(p[8], (p[1], p[2]))
    line_h = asc + desc + 2
    lines.append(f'info face="{name}" size={size} bold=1 italic=0 charset="" unicode=1 stretchH=100 smooth=0 aa=1 padding=0,0,0,0 spacing=1,1')
    lines.append(f'common lineHeight={line_h} base={asc} scaleW={W} scaleH={H} pages=1 packed=0')
    lines.append(f'page id=0 file="{path_png.split("/")[-1]}"')
    lines.append(f'chars count={len(places)}')
    for p in places:
        ch = p[0]
        lines.append(f'char id={ord(ch)} x={p[1]} y={p[2]} width={p[3]} height={p[4]} xoffset={p[5]} yoffset={p[6]} xadvance={p[7] + 1} page=0 chnl=0')
    sheet.save(path_png)
    with open(path_fnt, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')


def logo():
    font = ImageFont.truetype(FONT_DIR + 'DejaVuSans-Bold.ttf', 30)
    text = 'КЛИНОК ЗАРИ'
    l, t, r, b = font.getbbox(text)
    w, h = r - l + 8, b - t + 10
    m = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(m)
    d.fontmode = '1'
    d.text((4 - l, 4 - t), text, font=font, fill=255)
    a = np.array(m) > 127
    out = np.zeros((h, w, 4), np.uint8)
    top, bot = hx('fff0a0'), hx('e8743b')
    ys = np.where(a.any(axis=1))[0]
    y0, y1 = ys.min(), ys.max()
    for y in range(h):
        tt = (y - y0) / max(1, y1 - y0)
        c = mix(top, bot, min(1, max(0, tt)))
        out[y, a[y]] = c
    # inner highlight band
    hl = a & ~np.roll(a, 1, axis=0)
    out[hl] = hx('ffffff')
    s = Spr(w, h)
    s.set_arr(out)
    s.outline(hx('5a1a1a'))
    s.outline(P['out'])
    # shadow
    sh = Spr(w, h + 3)
    shadow = s.copy()
    sa = shadow.arr()
    sa[sa[:, :, 3] > 0] = (20, 10, 30, 160)
    shadow.set_arr(sa)
    sh.paste(shadow, 0, 3)
    sh.paste(s, 0, 0)
    return sh


def frames():
    o = {}
    for fn in (fx, projectiles, icons, ui_icons, ui_frames):
        for k, v in fn().items():
            o[k] = v
    o['logo'] = [logo()]
    return o
