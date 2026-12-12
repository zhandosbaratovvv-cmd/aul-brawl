"""Interior detail for the room-based levels: back walls, ambient occlusion, hanging fringes,
vines, roots, cobwebs, lanterns, braziers, bones, altar, window frames, wall holes, exit door."""
import math
import random
import numpy as np
from common import Spr, P, hx, darker, lighter, mix

T = 16

BACK = {
    'forest': dict(base=hx('2b2019'), d=hx('1f1712'), l=hx('3a2b21'), acc=hx('4a3426')),
    'cave': dict(base=hx('201b30'), d=hx('16121f'), l=hx('2c2642'), acc=hx('1d4e5e')),
    'castle': dict(base=hx('2a2433'), d=hx('1c1823'), l=hx('383145'), acc=hx('2d3a2a')),
}


def back_tile(b, seed):
    c = BACK[b]
    r = random.Random(seed * 31 + len(b))
    s = Spr(T, T)
    s.rect(0, 0, T, T, c['base'])
    if b == 'castle':
        for row in range(4):
            y = row * 4
            s.line(0, y + 3, 15, y + 3, c['d'])
            off = (row % 2) * 4 + seed % 2 * 2
            for x in range(off, 16 + 8, 8):
                s.line(x % 16, y, x % 16, y + 2, c['d'])
            for x in range(off + 1, 16, 8):
                s.line(x, y, x + 4, y, c['l'])
        if r.random() < 0.4:   # moss in the mortar
            x = r.randrange(16)
            s.line(x, 15, x + r.randint(1, 4), 15, c['acc'])
        if r.random() < 0.3:   # crack
            x0 = r.randrange(3, 13)
            s.line(x0, 2, x0 + r.randint(-2, 2), 7, c['d'])
    else:
        for _ in range(14):
            s.px(r.randrange(16), r.randrange(16), c['d'] if r.random() < 0.6 else c['l'])
        for _ in range(2):
            x, y = r.randrange(1, 14), r.randrange(1, 14)
            s.rect(x, y, 2, 2, c['d'])
            s.px(x, y, c['l'])
        if b == 'forest' and r.random() < 0.5:   # a root snaking through the earth
            x = r.randrange(16)
            y = 0
            while y < 16:
                s.px(x, y, c['acc'])
                s.px(x + 1, y, darker(c['acc'], 0.8))
                x += r.choice((-1, 0, 0, 1))
                y += 1
        if b == 'cave' and r.random() < 0.35:     # faint crystal vein
            x, y = r.randrange(2, 13), r.randrange(2, 13)
            for k in range(r.randint(2, 4)):
                s.px(x + k, y - k // 2, c['acc'])
    return s


def ao_tiles():
    out = {}
    for name, fn in (('ao_l', lambda x, y: x), ('ao_r', lambda x, y: 15 - x), ('ao_t', lambda x, y: y), ('ao_b', lambda x, y: 15 - y)):
        a = np.zeros((T, T, 4), np.uint8)
        for y in range(T):
            for x in range(T):
                d = fn(x, y)
                a[y, x] = (6, 4, 12, int(max(0, 1 - d / 9) ** 1.6 * 170))
        s = Spr(T, T)
        s.set_arr(a)
        out[name] = s
    return out


def under_fringe(b):
    """Hangs below the underside of solid tiles: roots, drips or a chipped stone lip."""
    s = Spr(T, 10)
    r = random.Random(len(b) * 7)
    if b == 'forest':
        for i in range(5):
            x = r.randrange(16)
            L = r.randint(2, 9)
            col = hx('5e3b23') if i % 2 else hx('3f8f3a')
            for y in range(L):
                s.px(x + (1 if y > L // 2 and i % 3 == 0 else 0), y, col)
    elif b == 'cave':
        for i in range(4):
            x = r.randrange(1, 15)
            L = r.randint(2, 7)
            st = Spr(T, 10)
            st.poly([(x - 1, 0), (x + 1, 0), (x, L)], hx('4d4566'))
            s.paste(st)
            if r.random() < 0.5:
                s.px(x, L, hx('5fe0e8'))
    else:
        s.rect(0, 0, 16, 2, hx('646273'))
        for i in range(3):
            x = r.randrange(16)
            s.rect(x, 2, 2, 1, hx('45434f'))
        for i in range(3):
            x = r.randrange(16)
            s.line(x, 2, x, 2 + r.randint(1, 5), hx('3f8f3a'))
    return s


def lip(b, side):
    """Grass / moss overhanging the side of a top tile."""
    s = Spr(6, 12)
    col = {'forest': (P['leaf'], P['leaf_l'], P['leaf_d']), 'cave': (hx('6a5f88'), hx('8f84b0'), P['rock']),
           'castle': (hx('3f8f3a'), hx('6fbf4a'), hx('2a6030'))}[b]
    pts = [(5, 0), (5, 3), (3, 4), (4, 7), (2, 8), (3, 11)] if b == 'forest' else [(5, 0), (5, 2), (3, 3), (4, 6)]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        s.line(x0, y0, x1, y1, col[0])
    s.rect(3, 0, 3, 2, col[0])
    s.px(5, 0, col[1])
    if side == 'R':
        s = s.flip()
    s.outline()
    return s


def vine():
    s = Spr(10, 40)
    r = random.Random(3)
    x = 5.0
    for y in range(38):
        x += math.sin(y * 0.4) * 0.35
        s.px(x, y, P['leaf_d'])
        if y % 5 == 2:
            side = 1 if (y // 5) % 2 else -1
            lf = Spr(10, 40)
            lf.ellipse(x + side * 2.5, y, 2, 1.3, P['leaf'])
            lf.shade(P['leaf_l'], P['leaf_dd'])
            s.paste(lf)
    s.outline(P['leaf_dd'])
    return s


def roots():
    s = Spr(24, 28)
    r = random.Random(5)
    for i in range(6):
        x = 4 + i * 3 + r.randint(-1, 1)
        L = r.randint(10, 26)
        xx = float(x)
        for y in range(L):
            xx += r.choice((-0.5, 0, 0, 0.5))
            w = 2 if y < L * 0.5 else 1
            s.rect(xx, y, w, 1, hx('5e3b23') if i % 2 else hx('6e4630'))
        s.px(xx, L, hx('8a5a35'))
    s.outline(hx('2a1a12'))
    return s


def cobweb():
    s = Spr(16, 16)
    c = (220, 220, 230, 150)
    for k in range(5):
        a = k / 4 * (math.pi / 2)
        s.line(0, 0, math.cos(a) * 15, math.sin(a) * 15, c)
    for rr in (4, 8, 12):
        pts = [(math.cos(k / 4 * (math.pi / 2)) * rr, math.sin(k / 4 * (math.pi / 2)) * rr) for k in range(5)]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            s.line(x0, y0, x1, y1, c)
    return s


def lantern():
    s = Spr(12, 32)
    for y in range(0, 14, 2):
        s.rect(5, y, 2, 1, P['steel_dd'])
    body = Spr(12, 32)
    body.rect(2, 15, 8, 11, P['steel_dd'])
    body.rect(1, 14, 10, 2, P['steel_d'])
    body.rect(3, 26, 6, 2, P['steel_d'])
    s.paste(body)
    gl = Spr(12, 32)
    gl.rect(3, 17, 6, 8, hx('ffd27a'))
    gl.shade(P['white'], P['orange'])
    s.paste(gl)
    s.line(6, 17, 6, 24, P['steel_dd'])
    s.outline()
    return s


def lantern_post():
    s = Spr(14, 38)
    p = Spr(14, 38)
    p.rect(6, 12, 3, 26, P['wood_d'])
    p.rect(3, 35, 9, 3, P['wood_d'])
    p.shade(P['wood'], P['hair_d'])
    s.paste(p)
    s.line(8, 10, 12, 10, P['wood_d'])
    lb = Spr(14, 38)
    lb.rect(2, 2, 8, 9, P['steel_dd'])
    lb.rect(3, 4, 6, 6, hx('ffd27a'))
    s.paste(lb)
    s.rect(1, 1, 10, 2, P['steel_d'])
    s.px(5, 6, P['white'])
    s.outline()
    return s


def brazier():
    frames = []
    for k in range(4):
        s = Spr(20, 26)
        bw = Spr(20, 26)
        bw.poly([(2, 12), (17, 12), (14, 18), (5, 18)], P['steel_dd'])
        bw.rect(8, 18, 3, 6, P['steel_dd'])
        bw.rect(5, 23, 9, 2, P['steel_dd'])
        bw.shade(P['steel_d'], P['out'])
        s.paste(bw)
        f = Spr(20, 26)
        sw = [0, 1, -1, 0][k]
        f.poly([(4, 12), (7 + sw, 4), (10, 0 + k % 2), (13 - sw, 5), (16, 12)], P['fire_d'])
        f.poly([(6, 12), (9 + sw, 5), (11, 3 + k % 2), (14, 12)], P['fire'])
        f.poly([(8, 12), (10 - sw, 7), (12, 12)], P['fire_l'])
        s.paste(f)
        s.outline()
        frames.append(s)
    return frames


def bones():
    s = Spr(18, 8)
    s.line(1, 6, 9, 4, P['bone'], 2)
    s.line(6, 7, 15, 6, P['bone'], 2)
    for x, y in ((1, 6), (9, 4), (6, 7), (15, 6)):
        s.rect(x - 1, y - 1, 2, 2, P['white'])
    sk = Spr(18, 8)
    sk.ellipse(12, 3, 3, 2.5, P['bone'])
    sk.shade(P['white'], P['bone_d'])
    s.paste(sk)
    s.px(11, 3, P['out'])
    s.px(13, 3, P['out'])
    s.outline()
    return s


def altar():
    frames = []
    for k in range(4):
        s = Spr(40, 24)
        a = Spr(40, 24)
        a.rect(4, 8, 32, 14, P['stone'])
        a.rect(2, 5, 36, 4, P['stone'])
        a.rect(1, 21, 38, 3, P['stone_d'])
        a.shade(P['stone_l'], P['stone_dd'], 2)
        s.paste(a)
        glow = [P['cyan_d'], P['cyan'], P['cyan_l'], P['cyan']][k]
        for i, x in enumerate((9, 15, 21, 27, 31)):
            s.rect(x, 12 + (i % 2) * 2, 2, 4, glow)
        s.line(4, 9, 35, 9, P['gold_d'])
        s.outline()
        frames.append(s)
    return frames


def window_frame():
    s = Spr(40, 56)
    fr = Spr(40, 56)
    fr.rect(0, 10, 40, 46, P['stone'])
    fr.ellipse(20, 12, 20, 12, P['stone'])
    fr.shade(P['stone_l'], P['stone_dd'], 2)
    s.paste(fr)
    # cut out the opening (2x3 tiles) with an arched top
    a = s.arr()
    for y in range(56):
        for x in range(40):
            inside = 4 <= x < 36 and 8 <= y < 56 - 4 or ((x - 20) ** 2 + (y - 14) ** 2 <= 15 ** 2 and y < 16 and 4 <= x < 36)
            if inside and y >= 4:
                a[y, x] = (0, 0, 0, 0)
    s.set_arr(a)
    s.line(20, 6, 20, 51, P['stone_dd'], 2)     # mullion
    s.line(4, 30, 35, 30, P['stone_dd'], 2)      # transom
    s.rect(0, 52, 40, 4, P['stone_d'])           # sill
    s.outline()
    return s


def hole_rim(kind):
    s = Spr(56, 40)
    r = random.Random(11 if kind == 'cave' else 13)
    col, d, l = (P['rock'], P['rock_dd'], P['rock_l']) if kind == 'cave' else (P['dirt_d'], P['dirt_dd'], P['dirt'])
    for _ in range(40):
        a = r.random() * math.tau
        rx, ry = 26 + r.random() * 3, 18 + r.random() * 3
        x, y = 28 + math.cos(a) * rx, 20 + math.sin(a) * ry
        s.ellipse(x, y, r.randint(2, 4), r.randint(2, 3), col)
    s.shade(l, d)
    a2 = s.arr()
    for y in range(40):
        for x in range(56):
            if ((x - 28) / 24) ** 2 + ((y - 20) / 16) ** 2 < 1:
                a2[y, x] = (0, 0, 0, 0)
    s.set_arr(a2)
    if kind == 'forest':
        for i in range(4):
            x = r.randrange(10, 46)
            s.line(x, 4, x + r.randint(-2, 2), 4 + r.randint(4, 9), P['leaf_d'])
    else:
        for i in range(3):
            x = r.randrange(10, 46)
            s.poly([(x - 2, 5), (x, -1), (x + 2, 5)], P['cyan'])
    s.outline()
    return s


def exit_door():
    frames = []
    for k in range(6):
        s = Spr(44, 60)
        fr = Spr(44, 60)
        fr.rect(0, 14, 44, 46, P['stone'])
        fr.ellipse(22, 16, 22, 15, P['stone'])
        fr.shade(P['stone_l'], P['stone_dd'], 2)
        s.paste(fr)
        door = Spr(44, 60)
        door.rect(7, 18, 30, 42, P['wood_d'])
        door.ellipse(22, 19, 15, 11, P['wood_d'])
        door.shade(P['wood'], P['hair_d'])
        s.paste(door)
        for x in (12, 17, 22, 27, 32):
            s.line(x, 14 if abs(x - 22) < 8 else 18, x, 59, P['hair_d'])
        s.line(22, 9, 22, 59, P['out'])
        for y in (24, 46):
            s.line(8, y, 36, y, P['steel_dd'], 2)
        s.rect(18, 34, 2, 3, P['gold'])
        s.rect(24, 34, 2, 3, P['gold'])
        # pulsing runes on the arch
        g = [P['cyan_d'], P['cyan'], P['cyan_l'], P['white'], P['cyan_l'], P['cyan']][k]
        for i in range(7):
            a = math.pi + i / 6 * math.pi
            s.rect(22 + math.cos(a) * 19 - 1, 17 + math.sin(a) * 13 - 1, 2, 2, g)
        s.rect(20, 1, 4, 4, g)
        s.outline()
        frames.append(s)
    return frames


def statue():
    """A knight carved in stone, both hands resting on a planted greatsword."""
    s = Spr(28, 48)
    st = Spr(28, 48)
    st.rect(3, 40, 22, 8, P['stone_d'])          # pedestal
    st.rect(5, 37, 18, 4, P['stone'])
    st.shade(P['stone_l'], P['stone_dd'])
    s.paste(st)
    cape = Spr(28, 48)
    cape.poly([(9, 15), (19, 15), (22, 37), (6, 37)], P['stone_dd'])
    s.paste(cape)
    body = Spr(28, 48)
    body.rect(10, 26, 8, 11, P['stone'])         # legs
    body.rect(9, 15, 10, 12, P['stone'])         # breastplate
    body.ellipse(8, 17, 3, 2.5, P['stone'])      # pauldrons
    body.ellipse(20, 17, 3, 2.5, P['stone'])
    body.ellipse(14, 10, 4.5, 5, P['stone'])     # helmet
    body.shade(P['stone_l'], P['stone_dd'])
    s.paste(body)
    s.line(14, 3, 14, 5, P['stone_l'])           # crest
    s.line(11, 10, 17, 10, P['out'])             # visor slit
    s.px(12, 10, P['cyan_d'])
    s.line(14, 28, 14, 36, P['stone_dd'])        # leg split
    s.line(10, 21, 18, 21, P['stone_d'])         # belt
    # greatsword planted in front of the body
    s.line(14, 24, 14, 38, P['stone_l'], 2)
    s.line(15, 25, 15, 37, P['stone_d'])
    s.line(9, 23, 19, 23, P['stone_d'], 2)
    s.line(14, 17, 14, 22, P['stone_dd'], 2)
    s.rect(13, 16, 3, 2, P['stone_l'])
    s.rect(12, 19, 5, 3, P['stone_l'])           # gauntlets on the hilt
    s.line(9, 18, 12, 20, P['stone_d'])
    s.line(19, 18, 16, 20, P['stone_d'])
    for x, y in ((6, 39), (20, 43), (11, 45)):   # chips and moss on the plinth
        s.px(x, y, P['stone_dd'])
    s.line(4, 47, 9, 47, hx('3f8f3a'))
    s.outline()
    return s


def bookshelf():
    s = Spr(32, 40)
    sh = Spr(32, 40)
    sh.rect(1, 1, 30, 39, P['wood_d'])
    sh.shade(P['wood'], P['hair_d'])
    s.paste(sh)
    r = random.Random(4)
    cols = [P['red_d'], P['blue_d'], P['green_d'], P['purple_d'], P['gold_d'], P['red'], P['blue']]
    for row in range(4):
        y0 = 3 + row * 9
        s.rect(3, y0, 26, 8, hx('2a1a12'))
        x = 3
        while x < 27:
            bw = r.randint(2, 3)
            bh = r.randint(5, 8)
            c = r.choice(cols)
            s.rect(x, y0 + 8 - bh, bw, bh, c)
            s.px(x, y0 + 8 - bh, lighter(c, 0.4))
            x += bw + (1 if r.random() < 0.2 else 0)
        s.rect(2, y0 + 8, 28, 1, P['wood_l'])
    s.outline()
    return s


def crate():
    s = Spr(16, 16)
    c = Spr(16, 16)
    c.rect(1, 2, 14, 14, P['wood'])
    c.shade(P['wood_l'], P['wood_d'])
    s.paste(c)
    s.line(2, 3, 14, 15, P['wood_d'])
    s.line(14, 3, 2, 15, P['wood_d'])
    s.rect(1, 2, 14, 2, P['wood_d'])
    s.rect(1, 14, 14, 2, P['wood_d'])
    for x, y in ((2, 3), (13, 3), (2, 14), (13, 14)):
        s.px(x, y, P['steel_l'])
    s.outline()
    return s


def minecart():
    s = Spr(36, 22)
    c = Spr(36, 22)
    c.poly([(2, 4), (34, 4), (31, 16), (5, 16)], P['steel_dd'])
    c.shade(P['steel_d'], P['out'])
    s.paste(c)
    s.line(2, 4, 34, 4, P['steel'])
    for x in (8, 14, 20, 26):
        s.line(x, 5, x - 1, 15, P['out'])
    r = random.Random(6)
    for _ in range(9):            # ore heap with crystals
        x, y = r.randint(6, 29), r.randint(0, 4)
        s.ellipse(x, y, 2.5, 2, P['rock_l'])
    for x in (12, 21, 26):
        s.poly([(x - 2, 3), (x, -1), (x + 2, 3)], P['cyan'])
    for wx in (9, 27):
        w = Spr(36, 22)
        w.ellipse(wx, 18, 3.5, 3.5, P['steel_d'])
        w.shade(P['steel'], P['out'])
        s.paste(w)
        s.px(wx, 18, P['steel_l'])
    s.outline()
    return s


def glowworms():
    s = Spr(18, 30)
    r = random.Random(8)
    for i in range(5):
        x = 2 + i * 3.5
        L = r.randint(10, 28)
        for y in range(L):
            s.px(x + math.sin(y * 0.3 + i) * 0.6, y, (200, 230, 255, 90))
        s.rect(x - 0.5, L - 1, 2, 2, P['cyan_l'])
        s.px(x, L - 2, P['white'])
    return s


def mushroom_big():
    s = Spr(26, 30)
    st = Spr(26, 30)
    st.rect(11, 12, 5, 18, hx('d8d0c0'))
    st.shade(P['white'], hx('a89c88'))
    s.paste(st)
    cap = Spr(26, 30)
    cap.ellipse(13, 11, 12, 7, hx('8e4fc9'))
    cap.rect(1, 11, 25, 3, hx('8e4fc9'))
    cap.shade(hx('c08cf0'), hx('5d2f8f'), 2)
    s.paste(cap)
    for x, y in ((7, 8), (13, 6), (19, 9), (10, 11), (17, 12)):
        s.rect(x, y, 2, 2, P['cyan_l'])
    for x in range(3, 24, 3):
        s.px(x, 14, hx('5d2f8f'))
    s.outline()
    return s


def frames():
    o = {}
    o['deco_statue'] = [statue()]
    o['deco_bookshelf'] = [bookshelf()]
    o['deco_crate'] = [crate()]
    o['deco_minecart'] = [minecart()]
    o['deco_glowworms'] = [glowworms()]
    o['deco_mushroom_big'] = [mushroom_big()]
    for b in BACK:
        o[f'bgwall_{b}'] = [back_tile(b, k) for k in range(4)]
        o[f'tile_{b}_under'] = [under_fringe(b)]
        o[f'tile_{b}_lipL'] = [lip(b, 'L')]
        o[f'tile_{b}_lipR'] = [lip(b, 'R')]
    for k, v in ao_tiles().items():
        o[k] = [v]
    o['deco_vine'] = [vine()]
    o['deco_roots'] = [roots()]
    o['deco_cobweb'] = [cobweb()]
    o['deco_lantern'] = [lantern()]
    o['deco_lantern_post'] = [lantern_post()]
    o['deco_brazier'] = brazier()
    o['deco_bones'] = [bones()]
    o['deco_altar'] = altar()
    o['deco_window_frame'] = [window_frame()]
    o['deco_hole_cave'] = [hole_rim('cave')]
    o['deco_hole_forest'] = [hole_rim('forest')]
    o['exit_door'] = exit_door()
    return o
