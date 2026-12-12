"""Tiles, props, chests, portal, camp scene objects and 4-layer parallax backgrounds."""
import math
import random
import numpy as np
from PIL import Image
from common import Spr, P, hx, darker, lighter, mix, periodic_noise

T = 16

BIOMES = {
    'forest': dict(top=P['leaf'], top_d=P['leaf_d'], top_l=P['leaf_l'], fill=P['dirt'], fill_d=P['dirt_d'], fill_dd=P['dirt_dd'], fill_l=P['dirt_l'],
                   speck=P['stone'], plat=P['wood'], plat_d=P['wood_d'], plat_l=P['wood_l']),
    'cave': dict(top=hx('6a5f88'), top_d=P['rock'], top_l=hx('8f84b0'), fill=P['rock'], fill_d=P['rock_d'], fill_dd=P['rock_dd'], fill_l=P['rock_l'],
                 speck=P['cyan_d'], plat=P['wood_d'], plat_d=hx('3e2618'), plat_l=P['wood']),
    'castle': dict(top=P['stone_l'], top_d=P['stone'], top_l=hx('d6d4e0'), fill=P['brick'], fill_d=P['brick_d'], fill_dd=P['brick_dd'], fill_l=P['brick_l'],
                   speck=P['brick_dd'], plat=P['stone'], plat_d=P['stone_dd'], plat_l=P['stone_l']),
}


def tile_fill(b, seed, castle=False):
    c = BIOMES[b]
    s = Spr(T, T)
    s.rect(0, 0, T, T, c['fill'])
    r = random.Random(seed)
    if castle:
        # brick pattern
        for row in range(4):
            y = row * 4
            s.line(0, y + 3, 15, y + 3, c['fill_dd'])
            off = 0 if row % 2 == 0 else 4
            for x in range(off, 16, 8):
                s.line(x, y, x, y + 2, c['fill_dd'])
            for x in range(off + 1, 16, 8):
                s.line(x, y, x + 5, y, c['fill_l'])
        for _ in range(3):
            s.px(r.randrange(16), r.randrange(16), c['fill_d'])
        if r.random() < 0.35:                    # moss creeping over castle bricks
            x, y = r.randrange(0, 12), r.randrange(0, 12)
            for k in range(r.randint(3, 6)):
                s.px(x + r.randint(0, 4), y + r.randint(0, 3), P['leaf_dd'] if k % 2 else P['leaf_d'])
    else:
        for _ in range(10):
            x, y = r.randrange(16), r.randrange(16)
            s.px(x, y, c['fill_d'])
        for _ in range(3):
            x, y = r.randrange(1, 14), r.randrange(1, 14)
            s.rect(x, y, 2, 2, c['fill_dd'])
            s.px(x, y, c['fill_l'])
        if r.random() < 0.6:
            x, y = r.randrange(2, 12), r.randrange(2, 12)
            s.rect(x, y, 3, 2, c['speck'])
            s.px(x, y, lighter(c['speck'], 0.3))
            s.line(x, y + 2, x + 2, y + 2, darker(c['speck'], 0.6))
        if b == 'forest' and seed % 3 == 1:      # a root threading through the soil
            x = r.randrange(16)
            for y in range(16):
                s.px(x, y, P['wood_d'])
                x = (x + r.choice((-1, 0, 0, 1))) % 16
        if b == 'cave' and seed % 3 == 2:        # glittering crystal vein
            x, y = r.randrange(2, 10), r.randrange(4, 12)
            for k in range(5):
                s.px(x + k, y - k // 2, P['cyan'] if k % 2 else P['cyan_d'])
    return s


def tile_top(b, seed):
    c = BIOMES[b]
    s = tile_fill(b, seed + 100, castle=(b == 'castle'))
    r = random.Random(seed)
    if b == 'castle':
        s.rect(0, 0, 16, 4, c['top'])
        s.line(0, 0, 15, 0, c['top_l'])
        s.line(0, 4, 15, 4, c['fill_dd'])
        for x in range(0, 16, 8):
            s.line(x + (seed % 2) * 4, 1, x + (seed % 2) * 4, 3, c['top_d'])
        return s
    depth = [4 + int(1.5 * math.sin(x * 0.9 + seed) + r.random()) for x in range(16)]
    for x in range(16):
        d = depth[x]
        s.line(x, 0, x, d, c['top'])
        s.px(x, d + 1, c['top_d'])
        s.px(x, 0, c['top_l'] if r.random() < 0.6 else c['top'])
    if b == 'cave':
        for _ in range(2):
            x = r.randrange(1, 15)
            s.px(x, 1, P['cyan'])
    return s


def overlays(b):
    c = BIOMES[b]
    out = {}
    L = Spr(T, T)
    L.line(0, 0, 0, 15, P['out'])
    L.line(1, 0, 1, 15, c['fill_dd'])
    out['sideL'] = L
    R = L.flip()
    out['sideR'] = R
    B = Spr(T, T)
    B.line(0, 15, 15, 15, P['out'])
    B.line(0, 14, 15, 14, c['fill_dd'])
    out['bottom'] = B
    Tp = Spr(T, T)
    Tp.line(0, 0, 15, 0, P['out'])
    out['topline'] = Tp
    return out


def platform(b):
    c = BIOMES[b]
    s = Spr(T, T)
    if b == 'castle':
        s.rect(0, 0, 16, 5, c['plat'])
        s.line(0, 0, 15, 0, c['plat_l'])
        s.line(0, 4, 15, 4, c['plat_d'])
        s.line(8, 1, 8, 3, c['plat_d'])
        s.rect(2, 5, 3, 2, c['plat_d'])
        s.rect(11, 5, 3, 2, c['plat_d'])
    else:
        s.rect(0, 0, 16, 4, c['plat'])
        s.line(0, 0, 15, 0, c['plat_l'])
        s.line(0, 3, 15, 3, c['plat_d'])
        s.px(3, 1, c['plat_d'])
        s.px(12, 2, c['plat_d'])
        s.line(3, 4, 5, 7, c['plat_d'])
        s.line(12, 4, 10, 7, c['plat_d'])
    s.outline()
    return s


def spikes(b):
    s = Spr(T, T)
    col, d, l = {'forest': (P['leaf_d'], P['leaf_dd'], P['leaf']), 'cave': (P['cyan_d'], P['rock_d'], P['cyan']),
                 'castle': (P['steel_d'], P['steel_dd'], P['steel'])}[b]
    for i in range(4):
        x = i * 4
        sp = Spr(T, T)
        sp.poly([(x, 15), (x + 1.5, 7 + (i % 2) * 2), (x + 3, 15)], col)
        sp.shade(l, d)
        s.paste(sp)
    if b == 'forest':
        for i in range(4):
            s.px(i * 4 + 1, 8 + (i % 2) * 2, P['red_l'])
    s.outline()
    return s


# ------------------------------------------------------------------ props
def tree(seed):
    s = Spr(48, 72)
    r = random.Random(seed)
    tr = Spr(48, 72)
    tr.poly([(20, 71), (21, 34), (27, 34), (29, 71)], P['wood_d'])
    tr.line(24, 44, 14, 36, P['wood_d'], 2)
    tr.line(25, 40, 34, 32, P['wood_d'], 2)
    tr.shade(P['wood'], P['hair_d'])
    s.paste(tr)
    cr = Spr(48, 72)
    for _ in range(9):
        cr.ellipse(24 + r.randint(-15, 15), 22 + r.randint(-12, 12), r.randint(7, 11), r.randint(6, 9), P['leaf_d'])
    cr.shade(P['leaf'], P['leaf_dd'], 2)
    for _ in range(30):
        x, y = r.randint(4, 44), r.randint(4, 40)
        if cr.get(x, y)[3]:
            cr.px(x, y, P['leaf_dd'] if r.random() < 0.6 else P['leaf'])
    s.paste(cr)
    s.outline()
    return s


def props_forest():
    o = {}
    for k in range(3):
        s = Spr(16, 8)
        r = random.Random(k)
        for i in range(7):
            x = 1 + i * 2 + r.randint(0, 1)
            h = r.randint(3, 7)
            s.line(x, 7, x + r.randint(-1, 1), 8 - h, P['leaf'] if i % 2 else P['leaf_l'])
        o[f'deco_forest_grass{k}'] = s
    for k, col in enumerate((P['red_l'], P['yellow'], P['blue_l'])):
        s = Spr(16, 10)
        for x0 in (3, 9, 13):
            s.line(x0, 9, x0, 5, P['leaf_d'])
            s.rect(x0 - 1, 3, 3, 2, col)
            s.px(x0, 3, P['white'])
        o[f'deco_forest_flower{k}'] = s
    b = Spr(32, 18)
    bl = Spr(32, 18)
    for cx, cy, rr in ((9, 11, 7), (18, 8, 8), (25, 12, 6)):
        bl.ellipse(cx, cy, rr, rr * 0.8, P['leaf_d'])
    bl.shade(P['leaf'], P['leaf_dd'], 2)
    b.paste(bl)
    for x, y in ((10, 8), (19, 6), (24, 11)):
        b.px(x, y, P['red_l'])
    b.outline()
    o['deco_forest_bush'] = b
    m = Spr(16, 16)
    ml = Spr(16, 16)
    ml.ellipse(8, 8, 6, 4, P['red'])
    ml.rect(2, 8, 13, 1, P['red'])
    ml.shade(P['red_l'], P['red_d'])
    m.rect(6, 9, 4, 6, P['bone'])
    m.paste(ml)
    for x, y in ((5, 6), (9, 5), (11, 8)):
        m.px(x, y, P['white'])
    m.outline()
    o['deco_forest_mushroom'] = m
    rk = Spr(24, 14)
    rl = Spr(24, 14)
    rl.ellipse(12, 10, 10, 6, P['stone'])
    rl.rect(2, 10, 21, 4, P['stone'])
    rl.shade(P['stone_l'], P['stone_d'], 2)
    rk.paste(rl)
    rk.line(6, 9, 12, 11, P['stone_d'])
    rk.rect(14, 5, 5, 2, P['leaf'])
    rk.outline()
    o['deco_forest_rock'] = rk
    o['deco_forest_tree0'] = tree(1)
    o['deco_forest_tree1'] = tree(5)
    return o


def props_cave():
    o = {}
    for k, (c, d, l) in enumerate(((P['cyan'], P['cyan_d'], P['cyan_l']), (P['pink'], P['pink_d'], hx('ffc0e8')), (P['purple_l'], P['purple'], P['white']))):
        s = Spr(16, 16)
        r = random.Random(k)
        for i in range(3):
            x = 4 + i * 4 + r.randint(-1, 1)
            h = r.randint(6, 12)
            cr = Spr(16, 16)
            cr.poly([(x - 2, 15), (x - 2, 16 - h + 2), (x, 16 - h - 1), (x + 2, 16 - h + 2), (x + 2, 15)], c)
            cr.shade(l, d)
            s.paste(cr)
        s.outline()
        o[f'deco_cave_crystal{k}'] = s
    st = Spr(16, 24)
    sl = Spr(16, 24)
    sl.poly([(2, 23), (7, 2), (9, 2), (14, 23)], P['rock'])
    sl.shade(P['rock_l'], P['rock_dd'], 2)
    st.paste(sl)
    st.outline()
    o['deco_cave_stalagmite'] = st
    o['deco_cave_stalactite'] = Spr.of(st.img.transpose(Image.FLIP_TOP_BOTTOM))
    gm = Spr(16, 12)
    for x0, h, rr in ((4, 6, 3), (10, 8, 4)):
        gm.rect(x0, 12 - h, 2, h, P['bone'])
        g = Spr(16, 12)
        g.ellipse(x0 + 1, 12 - h, rr, 2, P['cyan'])
        g.shade(P['cyan_l'], P['cyan_d'])
        gm.paste(g)
    gm.outline()
    o['deco_cave_mushroom'] = gm
    sk = Spr(16, 10)
    for x0, y0 in ((3, 5), (9, 6), (6, 3)):
        sp = Spr(16, 10)
        sp.ellipse(x0 + 2, y0 + 2, 2.5, 2.5, P['bone'])
        sp.shade(P['white'], P['bone_d'])
        sk.paste(sp)
        sk.px(x0 + 1, y0 + 2, P['out'])
        sk.px(x0 + 3, y0 + 2, P['out'])
    sk.outline()
    o['deco_cave_skulls'] = sk
    return o


def props_castle():
    o = {}
    fr = []
    for k in range(4):
        s = Spr(16, 24)
        s.rect(6, 12, 4, 10, P['wood_d'])
        s.rect(5, 11, 6, 2, P['steel_dd'])
        fl = Spr(16, 24)
        sway = [0, 1, 0, -1][k]
        fl.poly([(5, 11), (8 + sway, 2 + (k % 2)), (11, 11)], P['fire'])
        fl.poly([(6, 11), (8 + sway, 5 + (k % 2)), (10, 11)], P['fire_l'])
        s.paste(fl)
        s.outline()
        fr.append(s)
    o['deco_castle_torch'] = fr
    for k, col in enumerate(((P['red'], P['red_d'], P['red_l']), (P['blue'], P['blue_d'], P['blue_l']))):
        s = Spr(16, 32)
        b = Spr(16, 32)
        b.poly([(2, 2), (14, 2), (14, 28), (8, 24), (2, 28)], col[0])
        b.shade(col[2], col[1])
        s.paste(b)
        s.rect(1, 1, 14, 2, P['gold_d'])
        s.ellipse(8, 12, 3, 3, P['gold'])
        s.px(8, 12, P['gold_d'])
        s.outline()
        o[f'deco_castle_banner{k}'] = s
    w = Spr(24, 32)
    w.rect(2, 6, 20, 26, P['brick_dd'])
    w.ellipse(12, 8, 10, 7, P['brick_dd'])
    wl = Spr(24, 32)
    wl.rect(5, 9, 14, 23, hx('f0b860'))
    wl.ellipse(12, 10, 7, 5, hx('f0b860'))
    wl.shade(hx('ffe0a0'), hx('c07a3a'))
    w.paste(wl)
    w.line(12, 4, 12, 31, P['brick_dd'], 2)
    w.line(4, 18, 20, 18, P['brick_dd'], 2)
    w.outline()
    o['deco_castle_window'] = w
    ch = Spr(8, 32)
    for y in range(0, 32, 4):
        ch.rect(2 + (y // 4) % 2, y, 3, 3, P['steel_dd'])
        ch.px(3 + (y // 4) % 2, y + 1, P['steel_d'])
    o['deco_castle_chain'] = ch
    pl = Spr(16, 48)
    pp = Spr(16, 48)
    pp.rect(3, 4, 10, 40, P['stone'])
    pp.rect(1, 0, 14, 5, P['stone'])
    pp.rect(1, 43, 14, 5, P['stone'])
    pp.shade(P['stone_l'], P['stone_dd'], 2)
    pl.paste(pp)
    for x in (6, 9):
        pl.line(x, 6, x, 41, P['stone_d'])
    pl.outline()
    o['deco_castle_pillar'] = pl
    bar = Spr(16, 16)
    bl = Spr(16, 16)
    bl.ellipse(8, 9, 6, 7, P['wood'])
    bl.shade(P['wood_l'], P['wood_d'])
    bar.paste(bl)
    bar.line(2, 6, 14, 6, P['steel_dd'])
    bar.line(2, 12, 14, 12, P['steel_dd'])
    bar.outline()
    o['deco_castle_barrel'] = bar
    return o


def chest(gold=False):
    base, d, l = (P['gold_d'], P['wood_d'], P['gold']) if gold else (P['wood'], P['wood_d'], P['wood_l'])
    band = P['purple'] if gold else P['steel_d']
    frames = []
    for k in range(5):
        s = Spr(24, 24)
        b = Spr(24, 24)
        b.rect(2, 13, 20, 10, base)
        b.shade(l, d)
        s.paste(b)
        s.line(2, 17, 21, 17, band)
        open_ = [0, 2, 5, 8, 10][k]
        lid = Spr(24, 24)
        lid.rect(2, 8 - open_ // 2, 20, 6 - min(4, open_ // 2), base)
        lid.ellipse(12, 9 - open_ // 2, 10, 3 - min(2, open_ // 3), base)
        lid.shade(l, d)
        if k > 0:
            s.rect(4, 12, 16, 2, P['black'])
            if k >= 2:
                s.rect(5, 10, 14, 3, P['gold_l'])
        s.paste(lid)
        s.rect(10, 12 - open_ // 2, 4, 4, P['gold_l'] if not gold else P['white'])
        s.px(11, 13 - open_ // 2, P['out'])
        s.outline()
        frames.append(s)
    return frames


def portal():
    frames = []
    for k in range(6):
        s = Spr(32, 48)
        for i in range(10, 0, -1):
            t = i / 10
            col = mix(P['purple_dd'], P['cyan_l'], 1 - t)
            s.ellipse(16, 24, 13 * t + 1, 21 * t + 1, col)
        r = random.Random(k)
        for j in range(26):
            a = j / 26 * math.tau + k * 0.35
            rr = 0.25 + (j % 5) * 0.15
            x, y = 16 + math.cos(a + rr * 3) * 12 * rr, 24 + math.sin(a + rr * 3) * 20 * rr
            s.px(x, y, P['white'] if j % 3 == 0 else P['cyan_l'])
        frame = Spr(32, 48)
        frame.paste(s)
        frame.outline(P['purple_dd'])
        frames.append(frame)
    return frames


def portal_base():
    s = Spr(40, 16)
    st = Spr(40, 16)
    st.rect(2, 6, 36, 10, P['stone'])
    st.rect(6, 2, 28, 5, P['stone'])
    st.shade(P['stone_l'], P['stone_dd'])
    s.paste(st)
    for x in (10, 20, 30):
        s.px(x, 9, P['cyan'])
    s.outline()
    return s


# ------------------------------------------------------------------ camp
def tent():
    s = Spr(72, 52)
    t = Spr(72, 52)
    t.poly([(4, 51), (36, 4), (68, 51)], hx('c4823a'))
    t.shade(hx('e8a85a'), hx('8a5426'), 2)
    s.paste(t)
    s.poly([(28, 51), (36, 22), (44, 51)], P['black'])
    s.line(36, 4, 36, 51, hx('8a5426'))
    s.line(36, 1, 36, 5, P['wood_d'], 2)
    s.poly([(36, 1), (46, 4), (36, 7)], P['red'])
    for x in range(10, 64, 8):
        s.px(x, 50, P['wood_d'])
    s.outline()
    return s


def campfire():
    frames = []
    for k in range(4):
        s = Spr(24, 28)
        s.line(4, 25, 20, 21, P['wood_d'], 3)
        s.line(4, 21, 20, 25, P['wood'], 3)
        for i in range(5):
            s.rect(2 + i * 4, 25, 3, 2, P['stone'])
        f = Spr(24, 28)
        sw = [0, 1, -1, 0][k]
        f.poly([(5, 23), (8 + sw, 12), (11, 6 + k % 2), (14 - sw, 11), (19, 23)], P['fire_d'])
        f.poly([(7, 23), (10 + sw, 13), (12, 9 + k % 2), (15, 15), (17, 23)], P['fire'])
        f.poly([(9, 23), (12 - sw, 15 + k % 2), (15, 23)], P['fire_l'])
        s.paste(f)
        s.outline()
        frames.append(s)
    return frames


def merchant():
    frames = []
    for k in range(4):
        s = Spr(32, 40)
        by = [0, 0, 1, 1][k]
        body = Spr(32, 40)
        body.poly([(9, 16 + by), (21, 16 + by), (25, 38), (5, 38)], hx('3b6e4a'))
        body.shade(hx('5a9a68'), hx('244a30'))
        s.paste(body)
        s.line(15, 17 + by, 15, 37, P['gold_d'])
        s.rect(6, 28, 19, 2, P['wood_d'])
        s.rect(17, 29, 4, 4, P['gold'])   # coin pouch
        h = Spr(32, 40)
        h.ellipse(16, 11 + by, 5, 5, P['skin'])
        h.shade(P['skin_l'], P['skin_d'])
        s.paste(h)
        s.ellipse(16, 15 + by, 5, 3, P['white'])    # beard
        s.rect(12, 14 + by, 9, 4, P['white'])
        s.poly([(9, 8 + by), (16, -1 + by), (23, 8 + by)], P['purple'])   # hat
        s.rect(7, 7 + by, 19, 2, P['purple_d'])
        s.px(16, 1 + by, P['gold'])
        s.px(18, 10 + by, P['out'])
        s.px(14, 10 + by, P['out'] if k != 3 else P['skin_d'])
        s.rect(15, 12 + by, 3, 2, P['skin_d'])
        s.line(21, 20 + by, 26, 26 - k % 2, hx('3b6e4a'), 2)
        s.rect(25, 25 - k % 2, 3, 3, P['skin'])
        s.outline()
        frames.append(s)
    return frames


def cart():
    s = Spr(64, 44)
    c = Spr(64, 44)
    c.rect(4, 18, 50, 14, P['wood'])
    c.shade(P['wood_l'], P['wood_d'])
    s.paste(c)
    for x in range(8, 54, 9):
        s.line(x, 19, x, 31, P['wood_d'])
    aw = Spr(64, 44)
    aw.poly([(2, 18), (8, 2), (50, 2), (56, 18)], P['red'])
    aw.shade(P['red_l'], P['red_d'])
    s.paste(aw)
    for x in range(10, 50, 8):
        s.poly([(x, 2), (x + 4, 2), (x + 3, 18), (x - 1, 18)], P['white'])
    for wx in (14, 44):
        wh = Spr(64, 44)
        wh.ellipse(wx, 35, 7, 7, P['wood_d'])
        wh.shade(P['wood'], P['hair_d'])
        s.paste(wh)
        s.ellipse(wx, 35, 2, 2, P['steel_d'])
    # goods
    for x, col in ((10, P['red']), (18, P['blue_l']), (26, P['green']), (36, P['gold'])):
        s.rect(x, 14, 4, 5, col)
        s.px(x + 1, 13, P['white'])
    s.line(54, 26, 63, 30, P['wood_d'], 2)
    s.outline()
    return s


def anvil():
    s = Spr(24, 18)
    a = Spr(24, 18)
    a.poly([(1, 3), (22, 3), (22, 7), (16, 8), (15, 12), (19, 17), (5, 17), (9, 12), (8, 8), (1, 6)], P['steel_dd'])
    a.shade(P['steel_d'], P['out'])
    s.paste(a)
    s.line(3, 3, 21, 3, P['steel'])
    s.outline()
    return s


# ------------------------------------------------------------------ backgrounds
BW, BH = 384, 216


def gradient(top, bot, h=BH, w=BW, dither=True):
    a = np.zeros((h, w, 4), np.uint8)
    for y in range(h):
        t = y / (h - 1)
        for i in range(3):
            a[y, :, i] = int(top[i] + (bot[i] - top[i]) * t)
        a[y, :, 3] = 255
    if dither:
        steps = 10
        for y in range(h):
            t = y / (h - 1) * steps
            band = int(t)
            frac = t - band
            c0 = mix(top, bot, band / steps)
            c1 = mix(top, bot, min(1, (band + 1) / steps))
            for x in range(w):
                use1 = frac > [0.2, 0.6, 0.8, 0.4][(x % 2) + (y % 2) * 2]
                a[y, x, :3] = (c1 if use1 else c0)[:3]
    return a


def silhouette(seed, base_y, amp, col, w=BW, h=BH, octaves=None, top_col=None, spikes=0.0):
    a = np.zeros((h, w, 4), np.uint8)
    n = periodic_noise(w, seed, octaves) if octaves else periodic_noise(w, seed)
    if spikes:
        r = random.Random(seed)
        n2 = np.zeros(w)
        for _ in range(int(w / 18)):
            cx = r.randrange(w)
            hh = r.random()
            for dx in range(-6, 7):
                n2[(cx + dx) % w] = max(n2[(cx + dx) % w], hh * (1 - abs(dx) / 6))
        n = n * (1 - spikes) + n2 * spikes
    for x in range(w):
        top = int(base_y - n[x] * amp)
        a[max(0, top):, x] = col
        if top_col is not None and 0 <= top < h:
            a[top, x] = top_col
    return a


def put(dst, src):
    m = src[:, :, 3] > 0
    dst[m] = src[m]


def trees_layer(seed, col, base_y, count, hmin, hmax, w=BW, h=BH, pine=True, trunk=None):
    a = np.zeros((h, w, 4), np.uint8)
    r = random.Random(seed)
    img = Spr(w, h)
    for _ in range(count):
        x = r.randrange(w)
        th = r.randint(hmin, hmax)
        for off in (0, -w, w):
            xx = x + off
            if pine:
                for k in range(4):
                    y0 = base_y - th + k * th // 5
                    ww = 3 + k * 3 + th // 10
                    img.poly([(xx - ww, y0 + th // 4), (xx, y0), (xx + ww, y0 + th // 4)], col)
                img.rect(xx - 1, base_y - th // 4, 3, th // 4 + 40, col)
            else:
                img.rect(xx - 2, base_y - th // 2, 5, th, trunk or col)
                for k in range(5):
                    img.ellipse(xx + r.randint(-9, 9), base_y - th // 2 + r.randint(-10, 2), r.randint(6, 11), r.randint(5, 8), col)
    img.rect(0, base_y, w, h - base_y, col)
    return np.array(img.img)


def bg_forest():
    L0 = gradient(hx('6ec3f5'), hx('f5d9a0'))
    sp = Spr.of(Image.fromarray(L0))
    sp.ellipse(300, 60, 18, 18, hx('fff3c0'))
    sp.ellipse(300, 60, 14, 14, hx('ffffff'))
    r = random.Random(3)
    for _ in range(6):
        cx, cy = r.randrange(BW), r.randrange(20, 90)
        for k in range(5):
            sp.ellipse(cx + k * 8 - 16, cy + (k % 2) * 3, 10, 5, hx('ffffff', 230))
        sp.rect(cx - 24, cy + 3, 48, 3, hx('ffffff', 230))
    L0 = np.array(sp.img)
    L1 = silhouette(11, 150, 70, hx('8fb3d9'), top_col=hx('b8d4ef'))
    put(L1, silhouette(12, 165, 40, hx('7aa0c8')))
    L2 = trees_layer(21, hx('4f8f6a'), 168, 26, 40, 70)
    L3 = trees_layer(31, hx('2f6a48'), 190, 12, 70, 110, pine=False, trunk=hx('2a4a35'))
    return [L0, L1, L2, L3]


def bg_cave():
    L0 = gradient(hx('1e1636'), hx('46336a'))
    sp = Spr.of(Image.fromarray(L0))
    r = random.Random(5)
    for _ in range(40):
        x, y = r.randrange(BW), r.randrange(BH)
        sp.px(x, y, hx('5fe0e8', r.randint(60, 160)))
    L0 = np.array(sp.img)
    L1 = silhouette(41, 170, 80, hx('5e4c86'), spikes=0.5, top_col=hx('7a68a6'))
    ceil = silhouette(42, BH - 45, 55, hx('5e4c86'), spikes=0.7)
    put(L1, ceil[::-1])
    L2 = silhouette(51, 185, 60, hx('3c2f5c'), spikes=0.6, top_col=hx('54467e'))
    c2 = silhouette(52, BH - 30, 45, hx('3c2f5c'), spikes=0.8)
    put(L2, c2[::-1])
    sp2 = Spr.of(Image.fromarray(L2))
    for _ in range(14):
        x, y = r.randrange(BW), r.randrange(120, 200)
        if sp2.get(x, y)[3]:
            sp2.poly([(x - 2, y + 2), (x, y - 5), (x + 2, y + 2)], hx('5fe0e8', 200))
    L2 = np.array(sp2.img)
    L3 = np.zeros((BH, BW, 4), np.uint8)
    c3 = silhouette(61, BH - 14, 40, hx('140f24'), spikes=0.9)
    put(L3, c3[::-1])
    put(L3, silhouette(62, 214, 20, hx('140f24'), spikes=0.8))
    return [L0, L1, L2, L3]


def bg_castle():
    L0 = gradient(hx('1a1030'), hx('7a2f4a'))
    sp = Spr.of(Image.fromarray(L0))
    r = random.Random(7)
    for _ in range(70):
        x, y = r.randrange(BW), r.randrange(110)
        sp.px(x, y, hx('ffffff', r.randint(80, 255)))
    sp.ellipse(80, 50, 20, 20, hx('f0e6d0'))
    sp.ellipse(88, 45, 18, 18, mix(hx('1a1030'), hx('7a2f4a'), 0.2))
    L0 = np.array(sp.img)
    # far towers
    s1 = Spr(BW, BH)
    for i in range(9):
        x = i * 44 + r.randint(-6, 6)
        hgt = r.randint(50, 100)
        w = r.randint(12, 22)
        s1.rect(x, 180 - hgt, w, hgt + 40, hx('3a2346'))
        s1.poly([(x - 3, 180 - hgt), (x + w / 2, 180 - hgt - 20), (x + w + 3, 180 - hgt)], hx('3a2346'))
        for k in range(3):
            if r.random() < 0.5:
                s1.rect(x + w // 2 - 1, 190 - hgt + k * 14, 2, 4, hx('f0b860'))
    s1.rect(0, 175, BW, 50, hx('3a2346'))
    L1 = np.array(s1.img)
    s2 = Spr(BW, BH)
    s2.rect(0, 150, BW, 70, hx('2a1a34'))
    for x in range(0, BW, 16):
        s2.rect(x, 142, 9, 9, hx('2a1a34'))
    for x in range(20, BW, 64):
        s2.rect(x, 168, 6, 10, hx('d08a40'))
        s2.ellipse(x + 3, 168, 3, 3, hx('d08a40'))
    L2 = np.array(s2.img)
    s3 = Spr(BW, BH)
    for x in range(0, BW, 128):
        s3.rect(x + 10, 0, 18, BH, hx('140c1c'))
        s3.rect(x + 6, 0, 26, 10, hx('140c1c'))
        s3.ellipse(x + 64, 0, 40, 30, hx('140c1c', 0))
    s3.rect(0, 0, BW, 8, hx('140c1c'))
    for x in range(0, BW, 128):
        s3.poly([(x + 28, 8), (x + 64, 30), (x + 100, 8)], hx('140c1c'))
        s3.rect(x + 50, 30, 4, 24, hx('3a1a24'))   # hanging banner
        s3.rect(x + 46, 30, 12, 30, hx('5a1a2a'))
    L3 = np.array(s3.img)
    return [L0, L1, L2, L3]


def bg_camp():
    L0 = gradient(hx('2a3a6e'), hx('f08a5a'))
    sp = Spr.of(Image.fromarray(L0))
    r = random.Random(9)
    for _ in range(40):
        x, y = r.randrange(BW), r.randrange(80)
        sp.px(x, y, hx('ffffff', r.randint(60, 200)))
    sp.ellipse(250, 150, 26, 26, hx('ffd27a'))
    L0 = np.array(sp.img)
    L1 = silhouette(71, 160, 60, hx('5a4a7e'), top_col=hx('7a6aa0'))
    L2 = trees_layer(81, hx('3a3a5e'), 175, 22, 40, 70)
    L3 = trees_layer(91, hx('1e2238'), 196, 9, 70, 110, pine=False, trunk=hx('1a1a2a'))
    return [L0, L1, L2, L3]


def backgrounds():
    return {'forest': bg_forest(), 'cave': bg_cave(), 'castle': bg_castle(), 'camp': bg_camp()}


def frames():
    o = {}
    for b in BIOMES:
        o[f'tile_{b}_top'] = [tile_top(b, k) for k in range(5)]
        o[f'tile_{b}_mid'] = [tile_fill(b, k * 7 + 1, castle=(b == 'castle')) for k in range(6)]
        for k, v in overlays(b).items():
            o[f'tile_{b}_{k}'] = [v]
        o[f'tile_{b}_plat'] = [platform(b)]
        o[f'tile_{b}_spike'] = [spikes(b)]
    for fn in (props_forest, props_cave, props_castle):
        for k, v in fn().items():
            o[k] = v if isinstance(v, list) else [v]
    o['chest'] = chest(False)
    o['chest_gold'] = chest(True)
    o['portal'] = portal()
    o['portal_base'] = [portal_base()]
    o['camp_tent'] = [tent()]
    o['camp_fire'] = campfire()
    o['camp_merchant'] = merchant()
    o['camp_cart'] = [cart()]
    o['camp_anvil'] = [anvil()]
    return o
