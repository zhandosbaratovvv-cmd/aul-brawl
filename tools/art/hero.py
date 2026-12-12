"""The hero: pose-driven procedural pixel art (48x48 frames, facing right, feet on row 45)."""
import math
from common import Spr, P, darker

FW = 64
FH = 48
GROUND = 46


def _leg(s, hip, foot, col, boot, L=11.0, bend=1):
    hx, hy = hip
    fx, fy = foot
    d = math.hypot(fx - hx, fy - hy)
    mx, my = (hx + fx) / 2, (hy + fy) / 2
    k = math.sqrt(max(0.0, (L / 2) ** 2 - (d / 2) ** 2))
    # knee pushes forward (to +x)
    if d > 0.01:
        nx, ny = (fy - hy) / d, -(fx - hx) / d
        if nx < 0:
            nx, ny = -nx, -ny
    else:
        nx, ny = 1, 0
    kx, ky = mx + nx * k * bend, my + ny * k * bend
    s.line(hx, hy, kx, ky, col, 3)
    s.line(kx, ky, fx, fy - 1, col, 3)
    s.rect(fx - 1, fy - 2, 4, 2, boot)
    s.rect(fx - 1, fy - 3, 3, 1, boot)


def _sword(s, hx, hy, ang, length=13, glow=False):
    a = math.radians(ang)
    dx, dy = math.cos(a), -math.sin(a)
    # pommel
    s.line(hx - dx * 2, hy - dy * 2, hx, hy, P['gold_d'], 2)
    # guard (perpendicular)
    px, py = -dy, dx
    s.line(hx + dx * 1.5 - px * 2.5, hy + dy * 1.5 - py * 2.5, hx + dx * 1.5 + px * 2.5, hy + dy * 1.5 + py * 2.5, P['gold'], 1)
    bx, by = hx + dx * 2, hy + dy * 2
    ex, ey = hx + dx * (length + 2), hy + dy * (length + 2)
    blade = P['cyan_l'] if glow else P['steel']
    s.line(bx, by, ex, ey, P['steel_d'], 2)
    s.line(bx, by, ex - dx, ey - dy, blade, 1)
    s.px(ex, ey, P['steel_l'])


def _axe(s, hx, hy, ang, glow=False):
    a = math.radians(ang)
    dx, dy = math.cos(a), -math.sin(a)
    px, py = -dy, dx
    s.line(hx - dx * 3, hy - dy * 3, hx + dx * 13, hy + dy * 13, P['wood_d'], 2)
    s.line(hx - dx * 2, hy - dy * 2, hx + dx * 12, hy + dy * 12, P['wood'], 1)
    # crescent head on the leading side
    hcx, hcy = hx + dx * 11, hy + dy * 11
    pts = [(hcx - dx * 3, hcy - dy * 3), (hcx + px * 6 - dx * 4, hcy + py * 6 - dy * 4), (hcx + px * 7 + dx * 1, hcy + py * 7 + dy * 1),
           (hcx + px * 6 + dx * 5, hcy + py * 6 + dy * 5), (hcx + dx * 3, hcy + dy * 3)]
    h = Spr(s.w, s.h)
    h.poly(pts, P['cyan_l'] if glow else P['steel_d'])
    h.shade(P['steel'], P['steel_dd'])
    s.paste(h)
    # bright cutting edge + a rivet where the head meets the haft
    s.line(hcx + px * 6 - dx * 4, hcy + py * 6 - dy * 4, hcx + px * 7 + dx * 1, hcy + py * 7 + dy * 1, P['steel_l'])
    s.line(hcx + px * 7 + dx * 1, hcy + py * 7 + dy * 1, hcx + px * 6 + dx * 5, hcy + py * 6 + dy * 5, P['white'])
    s.px(hcx + px * 1, hcy + py * 1, P['gold'])


def _spear(s, hx, hy, ang, glow=False):
    a = math.radians(ang)
    dx, dy = math.cos(a), -math.sin(a)
    px, py = -dy, dx
    s.line(hx - dx * 9, hy - dy * 9, hx + dx * 17, hy + dy * 17, P['wood_d'], 2)
    s.line(hx - dx * 8, hy - dy * 8, hx + dx * 16, hy + dy * 16, P['wood_l'], 1)
    tx, ty = hx + dx * 17, hy + dy * 17
    tip = Spr(s.w, s.h)
    tip.poly([(tx - px * 2, ty - py * 2), (tx + dx * 7, ty + dy * 7), (tx + px * 2, ty + py * 2)], P['cyan_l'] if glow else P['steel'])
    tip.shade(P['steel_l'], P['steel_dd'])
    s.paste(tip)
    s.line(tx - dx, ty - dy, tx - dx * 3 + px * 2, ty - dy * 3 + py * 2, P['red'])   # tassel


def _dagger(s, hx, hy, ang, glow=False):
    a = math.radians(ang)
    dx, dy = math.cos(a), -math.sin(a)
    px, py = -dy, dx
    s.line(hx - px * 1.5, hy - py * 1.5, hx + px * 1.5, hy + py * 1.5, P['gold'])
    s.line(hx + dx, hy + dy, hx + dx * 7, hy + dy * 7, P['steel_d'], 2)
    s.line(hx + dx, hy + dy, hx + dx * 6, hy + dy * 6, P['cyan_l'] if glow else P['steel_l'], 1)


def _staff(s, hx, hy, ang, glow=False):
    a = math.radians(ang)
    dx, dy = math.cos(a), -math.sin(a)
    s.line(hx - dx * 8, hy - dy * 8, hx + dx * 13, hy + dy * 13, P['wood_d'], 2)
    s.line(hx - dx * 7, hy - dy * 7, hx + dx * 12, hy + dy * 12, P['wood'], 1)
    ox, oy = hx + dx * 15, hy + dy * 15
    orb = Spr(s.w, s.h)
    orb.ellipse(ox, oy, 2.5 + (1 if glow else 0), 2.5 + (1 if glow else 0), P['cyan'] if glow else P['purple_l'])
    orb.shade(P['white'], P['purple'])
    s.paste(orb)
    s.line(ox - dx * 3 - dy * 2, oy - dy * 3 + dx * 2, ox - dx * 3 + dy * 2, oy - dy * 3 - dx * 2, P['gold'])


def _bow(s, hx, hy, ang, draw=0, glow=False):
    a = math.radians(ang)
    dx, dy = math.cos(a), -math.sin(a)
    px, py = -dy, dx
    pts = []
    for i in range(-8, 9):
        t = i / 8
        bulge = (1 - t * t) * 3
        pts.append((hx + px * 9 * t + dx * bulge, hy + py * 9 * t + dy * bulge))
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        s.line(x0, y0, x1, y1, P['wood'], 2)
    s.px(pts[8][0], pts[8][1], P['gold'])
    sx_, sy_ = hx - dx * (draw + 1), hy - dy * (draw + 1)
    s.line(pts[0][0], pts[0][1], sx_, sy_, P['white'])
    s.line(pts[-1][0], pts[-1][1], sx_, sy_, P['white'])
    if draw > 0:
        s.line(sx_, sy_, hx + dx * 7, hy + dy * 7, P['wood_l'])
        s.px(hx + dx * 8, hy + dy * 8, P['cyan_l'] if glow else P['steel_l'])
        s.rect(sx_ - 1, sy_ - 1, 2, 2, P['skin_d'])   # pulling hand


WEAPONS = ['sword', 'axe', 'spear', 'dagger', 'none', 'bow', 'staff']


class Pose:
    def __init__(self, **kw):
        self.bx = 0          # body x shift
        self.by = 0          # body y shift (down +)
        self.lean = 0        # shoulders x shift
        self.ff = (2, 0)     # front foot (dx from hip, dy up -)
        self.bf = (-2, 0)    # back foot
        self.arm = -55       # front (sword) arm angle, degrees, 0 = forward, 90 = up
        self.sword = None    # sword angle (defaults to arm)
        self.reach = 6
        self.barm = -100     # back arm angle
        self.scarf = 0.0     # scarf wave phase
        self.scarf_lift = 0.0
        self.glow = False
        self.head_dy = 0
        self.blink = False
        self.weapon = 'sword'
        self.draw = 0        # bow string pull
        self.bweapon = None  # weapon in the back hand (dual daggers)
        self.__dict__.update(kw)


def hero(p: Pose):
    s = Spr(FW, FH)
    cx = 30 + p.bx
    hip_y = 35 + p.by
    sx = cx + p.lean
    sy = hip_y - 9
    # ---- back arm
    ba = math.radians(p.barm)
    bsx, bsy = sx - 2, sy + 1
    bhx, bhy = bsx + math.cos(ba) * 5, bsy - math.sin(ba) * 5
    s.line(bsx, bsy, bhx, bhy, P['tunic_d'], 2)
    s.rect(bhx, bhy, 2, 2, P['skin_d'])
    if p.bweapon == 'dagger':
        _dagger(s, bhx + 1, bhy + 1, p.barm + 10, glow=p.glow)
    # ---- back leg
    _leg(s, (cx - 1, hip_y), (cx - 1 + p.bf[0], GROUND - 1 + p.bf[1] + min(0, 0)), P['pants_d'], P['boot_d'])
    # ---- scarf tail (behind body)
    tx, ty = sx - 2, sy
    for i in range(1, 8):
        nx = sx - 2 - i * 1.2
        ny = sy + i * (0.55 - p.scarf_lift * 0.5) + math.sin(p.scarf + i * 0.9) * (0.6 + 0.12 * i)
        s.line(tx, ty, nx, ny, P['scarf'] if i < 5 else P['scarf_d'], 2 if i < 6 else 1)
        tx, ty = nx, ny
    # ---- torso
    t = Spr(FW, FH)
    t.poly([(sx - 3, sy), (sx + 3, sy), (cx + 3, hip_y - 2), (cx + 4, hip_y + 2), (cx - 4, hip_y + 2), (cx - 3, hip_y - 2)], P['tunic'])
    t.shade(P['tunic_l'], P['tunic_d'])
    s.paste(t)
    s.line(cx - 3, hip_y - 1, cx + 3, hip_y - 1, P['wood_d'])
    s.px(cx + 1, hip_y - 1, P['gold'])
    # belt pouch and a stitched seam for detail
    s.rect(cx - 4, hip_y - 1, 2, 3, P['boot'])
    s.px(cx - 4, hip_y - 1, P['wood_l'])
    s.line(sx, sy + 2, cx, hip_y - 3, P['tunic_d'])
    # ---- front leg
    _leg(s, (cx + 1, hip_y), (cx + 1 + p.ff[0], GROUND - 1 + p.ff[1]), P['pants'], P['boot'])
    # ---- head
    hx, hy = sx + 1, sy - 5 + p.head_dy
    h = Spr(FW, FH)
    h.ellipse(hx, hy, 3.5, 4, P['skin'])
    h.shade(P['skin_l'], P['skin_d'])
    s.paste(h)
    # hair
    s.ellipse(hx - 1, hy - 2.5, 4, 2.5, P['hair'])
    s.rect(hx - 4, hy - 2, 3, 5, P['hair'])
    s.rect(hx - 4, hy + 1, 2, 2, P['hair_d'])
    s.px(hx + 2, hy - 3, P['hair_l'])
    s.px(hx, hy - 4, P['hair_l'])
    # headband
    s.line(hx - 3, hy - 1, hx + 3, hy - 2, P['scarf'])
    # eye
    if p.blink:
        s.px(hx + 2, hy, P['skin_d'])
        s.px(hx + 1, hy, P['skin_d'])
    else:
        s.px(hx + 2, hy, P['out'])
        s.px(hx + 2, hy - 1, P['white'])
    # scarf collar + leather pauldron on the front shoulder
    s.rect(sx - 3, sy - 1, 6, 2, P['scarf'])
    s.px(sx + 2, sy - 1, P['scarf_l'])
    s.rect(sx + 1, sy, 3, 2, P['boot'])
    s.px(sx + 2, sy, P['wood_l'])
    # ---- front arm + sword
    a = math.radians(p.arm)
    fsx, fsy = sx + 1, sy + 1
    hhx, hhy = fsx + math.cos(a) * p.reach, fsy - math.sin(a) * p.reach
    ex, ey = fsx + math.cos(a) * p.reach * 0.5, fsy - math.sin(a) * p.reach * 0.5 + 1
    s.line(fsx, fsy, ex, ey, P['tunic'], 2)
    s.line(ex, ey, hhx, hhy, P['skin'], 2)
    s.px((ex + hhx) / 2, (ey + hhy) / 2, P['boot'])    # bracer
    wa = p.sword if p.sword is not None else p.arm
    w = p.weapon
    if w == 'sword':
        _sword(s, hhx, hhy, wa, glow=p.glow)
    elif w == 'axe':
        _axe(s, hhx, hhy, wa, glow=p.glow)
    elif w == 'spear':
        _spear(s, hhx, hhy, wa, glow=p.glow)
    elif w == 'dagger':
        _dagger(s, hhx, hhy, wa, glow=p.glow)
    elif w == 'staff':
        _staff(s, hhx, hhy, wa, glow=p.glow)
    elif w == 'bow':
        _bow(s, hhx, hhy, wa, p.draw, glow=p.glow)
    elif w == 'none' and p.glow:
        s.rect(hhx - 1, hhy - 1, 3, 3, P['cyan_l'])
    s.outline()
    return s


def base_frames(w):
    """Every non-attack animation, drawn with weapon class w."""
    out = {}
    dual = 'dagger' if w == 'dagger' else None
    # bows / staves are carried at different angles than blades
    carry = {'sword': 0, 'axe': 10, 'spear': 40, 'dagger': 0, 'none': 0, 'bow': 70, 'staff': 120}[w]

    def H(**kw):
        kw.setdefault('weapon', w)
        kw.setdefault('bweapon', dual)
        if 'sword' in kw and kw['sword'] is not None and w in ('spear', 'bow', 'staff', 'axe'):
            kw['sword'] = kw['sword'] + carry
        elif 'sword' not in kw and w in ('spear', 'bow', 'staff', 'axe'):
            kw['sword'] = kw.get('arm', -55) + carry
        return hero(Pose(**kw))

    out['idle'] = [H(by=[0, 0, 0, 1, 1, 1, 0, 0][i], arm=-60 + 4 * math.sin(i / 8 * math.tau), scarf=i * 0.8,
                     barm=-100 - 5 * math.sin(i / 8 * math.tau), blink=(i == 6)) for i in range(8)]
    run = []
    for i in range(8):
        ph = i / 8 * math.tau
        ffx = math.sin(ph) * 5
        bfx = -math.sin(ph) * 5
        ffy = -max(0, math.cos(ph)) * 3
        bfy = -max(0, -math.cos(ph)) * 3
        bob = 1 if i % 4 in (1, 2) else 0
        run.append(H(by=bob - 1, lean=1, ff=(ffx + 1, ffy), bf=(bfx - 1, bfy), arm=-140 + math.sin(ph) * 15,
                     sword=-150 + math.sin(ph) * 10, barm=-60 - math.sin(ph) * 50, scarf=i * 1.2, scarf_lift=1.0))
    out['run'] = run
    out['jump'] = [H(by=-2, ff=(3, -5), bf=(-3, -2), arm=40, sword=60, barm=150, scarf=1, scarf_lift=0.4, lean=1),
                   H(by=-1, ff=(2, -1), bf=(-3, -4), arm=10, sword=30, barm=170, scarf=2.5, scarf_lift=-0.6)]
    base = H(by=-4, ff=(2, -7), bf=(-2, -6), arm=60, sword=80, barm=200, scarf=1, lean=1)
    out['flip'] = [base.rotate(-90 * k, 31, 32) for k in range(4)]
    out['dash'] = [H(by=1, lean=4, ff=(5, -2), bf=(-6, -1), arm=-160, sword=-170, barm=-150, scarf=i, scarf_lift=1.6) for i in range(3)]
    sp = [(90, 90, 0, 0), (95, 92, -1, -1), (100, 95, -1, -1), (10, 5, 4, 0), (0, 0, 4, 0)]
    out['special'] = [H(arm=a, sword=sw, lean=l, by=by, glow=True, ff=(4, 0), bf=(-4, 0), barm=-140, scarf=k * 2) for k, (a, sw, l, by) in enumerate(sp)]
    out['hurt'] = [H(lean=-3, bx=-1, arm=130, sword=150, barm=170, head_dy=1, ff=(3, 0), bf=(-2, 0)),
                   H(lean=-2, bx=-1, arm=110, sword=140, barm=160, ff=(3, 0), bf=(-2, 0))]
    d0 = H(lean=-2, arm=120, sword=150, barm=170)
    d1 = H(by=3, lean=-1, ff=(4, 0), bf=(-5, -1), arm=-80, sword=-100, barm=-120, head_dy=1)
    d2 = H(by=6, lean=1, ff=(5, 0), bf=(-6, 0), arm=-90, sword=-10, barm=-90, head_dy=2)
    death = [d0, d1, d2]
    for ang, dy in ((-30, 0), (-60, -2), (-90, -4)):
        r = d2.rotate(ang, 32, 45)
        sh = Spr(FW, FH)
        sh.paste(r, 0, dy)
        death.append(sh)
    out['death'] = death
    tuck = H(by=8, ff=(4, -7), bf=(-1, -6), arm=-10, sword=175, barm=-30, scarf=1, scarf_lift=1.2, lean=2, head_dy=2)
    out['roll'] = [tuck.rotate(-60 * k, 30, 37) for k in range(6)]
    out['wall'] = [H(lean=-1, bx=-1, ff=(3, -4), bf=(-3, -2), arm=-75, sword=-95, barm=175, scarf=k * 2.0, scarf_lift=-0.8, by=-1) for k in range(2)]
    out['skid'] = [H(lean=-3, bx=1, by=2, ff=(6, 0), bf=(-3, 0), arm=-130, sword=-150, barm=150, scarf=2, scarf_lift=1.5)]
    out['land'] = [H(by=4, ff=(4, 0), bf=(-4, 0), arm=-70, sword=-80, barm=-120, scarf=1)]
    return out


def attack_frames(w):
    out = {}
    if w == 'sword':
        a1 = [(120, 140, -1, 0), (60, 70, 1, 1), (-25, -30, 3, 2), (-45, -50, 2, 1)]
        out['atk1'] = [hero(Pose(arm=a, sword=sw, lean=l, bx=bx, ff=(4, 0), bf=(-4, 0), barm=-150, scarf=k)) for k, (a, sw, l, bx) in enumerate(a1)]
        a2 = [(-60, -80, 1, 0), (-10, -5, 3, 1), (60, 75, 3, 2), (100, 110, 1, 1)]
        out['atk2'] = [hero(Pose(arm=a, sword=sw, lean=l, bx=bx, ff=(5, 0), bf=(-3, 0), barm=-60, scarf=k + 2)) for k, (a, sw, l, bx) in enumerate(a2)]
        a3 = [(140, 160, -2, 0, -2), (170, 175, -1, 0, -4), (100, 110, 2, 1, -3), (-30, -40, 4, 2, 1), (-60, -70, 3, 2, 1)]
        out['atk3'] = [hero(Pose(arm=a, sword=sw, lean=l, bx=bx, by=by, ff=(5, min(0, by)), bf=(-4, min(0, by)), barm=-170, scarf=k)) for k, (a, sw, l, bx, by) in enumerate(a3)]
    elif w == 'axe':
        a1 = [(150, 165, -2, 0, -1), (170, 178, -3, 0, -2), (110, 120, 1, 1, -1), (-20, -25, 4, 2, 2), (-40, -45, 3, 2, 2)]
        out['atk1'] = [hero(Pose(weapon='axe', arm=a, sword=sw, lean=l, bx=bx, by=by, ff=(5, 0), bf=(-5, 0), barm=-160, scarf=k)) for k, (a, sw, l, bx, by) in enumerate(a1)]
        a2 = [(-170, -175, -3, -1), (170, 165, -2, 0), (90, 95, 1, 1), (10, 5, 4, 2), (-40, -45, 4, 2), (-80, -85, 2, 1)]
        out['atk2'] = [hero(Pose(weapon='axe', arm=a, sword=sw, lean=l, bx=bx, ff=(6, 0), bf=(-5, 0), barm=-60 + k * 20, scarf=k)) for k, (a, sw, l, bx) in enumerate(a2)]
    elif w == 'spear':
        th = [(5, 4, -2), (2, 9, 3), (0, 10, 4), (0, 7, 2)]
        out['atk1'] = [hero(Pose(weapon='spear', arm=a, sword=a, reach=r, lean=l, ff=(5, 0), bf=(-5, 0), barm=-20, scarf=k)) for k, (a, r, l) in enumerate(th)]
        th2 = [(-10, 4, -2), (15, 9, 3), (18, 10, 4), (10, 7, 2)]
        out['atk2'] = [hero(Pose(weapon='spear', arm=a, sword=a, reach=r, lean=l, ff=(5, 0), bf=(-5, 0), barm=-10, scarf=k + 1)) for k, (a, r, l) in enumerate(th2)]
        lu = [(-10, 4, -2, 3), (0, 10, 5, 1), (0, 11, 6, 0), (0, 10, 5, 0), (-20, 7, 2, 0)]
        out['atk3'] = [hero(Pose(weapon='spear', arm=a, sword=a, reach=r, lean=l, by=by, ff=(7, 0), bf=(-7, -1), barm=-30, scarf=k, scarf_lift=1.2))
                       for k, (a, r, l, by) in enumerate(lu)]
    elif w == 'dagger':
        out['atk1'] = [hero(Pose(weapon='dagger', bweapon='dagger', arm=a, sword=a, reach=r, lean=l, barm=-120, ff=(4, 0), bf=(-4, 0)))
                       for a, r, l in ((40, 4, -1), (10, 9, 3), (5, 8, 2))]
        out['atk2'] = [hero(Pose(weapon='dagger', bweapon='dagger', arm=-80, sword=-80, barm=b, lean=l, ff=(4, 0), bf=(-4, 0)))
                       for b, l in ((150, -1), (30, 3), (10, 2))]
        out['atk3'] = [hero(Pose(weapon='dagger', bweapon='dagger', arm=a, sword=a, reach=r, lean=l, by=1, barm=-140, ff=(5, 0), bf=(-4, 0)))
                       for a, r, l in ((-60, 4, -1), (-25, 9, 3), (-20, 8, 2))]
        out['atk4'] = [hero(Pose(weapon='dagger', bweapon='dagger', arm=a, sword=a, barm=b, lean=l, ff=(5, 0), bf=(-5, 0), scarf=k * 2))
                       for k, (a, b, l) in enumerate(((160, 20, -2), (90, 120, 0), (0, 180, 3), (-60, -150, 2)))]
    elif w == 'none':
        out['atk1'] = [hero(Pose(weapon='none', arm=a, barm=b, lean=l, glow=g, ff=(4, 0), bf=(-4, 0), scarf=k))
                       for k, (a, b, l, g) in enumerate(((60, 120, 0, False), (120, 60, -1, True), (160, 20, -1, True), (40, 140, 1, False)))]
    elif w == 'bow':
        out['atk1'] = [hero(Pose(weapon='bow', arm=0, sword=0, draw=d, lean=l, barm=-20, ff=(4, 0), bf=(-4, 0), scarf=k))
                       for k, (d, l) in enumerate(((1, 0), (4, -1), (6, -1), (0, 1)))]
    elif w == 'staff':
        out['atk1'] = [hero(Pose(weapon='staff', arm=a, sword=a + 10, glow=g, lean=l, barm=-150, ff=(4, 0), bf=(-4, 0), scarf=k))
                       for k, (a, g, l) in enumerate(((40, False, -1), (80, True, -2), (10, True, 3), (0, False, 2)))]
    return out


def climb_frames():
    """Ledge hang + pull-up, drawn without a weapon (it is slung on the back)."""
    out = {}
    out['hero_hang'] = [hero(Pose(weapon='none', arm=88, barm=92 + k * 3, reach=7, lean=1, ff=(2, k), bf=(-2, 1 - k), scarf=k * 1.5, scarf_lift=-0.5))
                        for k in range(2)]
    out['hero_climb'] = [
        hero(Pose(weapon='none', arm=80, barm=95, reach=4, lean=2, by=-2, ff=(3, -5), bf=(-1, -2), scarf=1)),
        hero(Pose(weapon='none', arm=-50, barm=-60, reach=5, lean=4, by=-3, ff=(4, -6), bf=(-2, -3), scarf=2)),
        hero(Pose(weapon='none', arm=-70, barm=-80, reach=5, lean=3, by=4, ff=(4, -2), bf=(-3, 0), scarf=3)),
        hero(Pose(weapon='none', arm=-60, barm=-100, lean=1, by=1, ff=(3, 0), bf=(-3, 0), scarf=4)),
    ]
    return out


def frames():
    out = {}
    for w in WEAPONS:
        for k, v in base_frames(w).items():
            out[f'hero_{w}_{k}'] = v
        for k, v in attack_frames(w).items():
            out[f'hero_{w}_{k}'] = v
    out.update(climb_frames())
    return out
