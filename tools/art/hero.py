"""The hero: pose-driven procedural pixel art (48x48 frames, facing right, feet on row 45)."""
import math
from common import Spr, P, darker

FW = FH = 48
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
        self.__dict__.update(kw)


def hero(p: Pose):
    s = Spr(FW, FH)
    cx = 22 + p.bx
    hip_y = 35 + p.by
    sx = cx + p.lean
    sy = hip_y - 9
    # ---- back arm
    ba = math.radians(p.barm)
    bsx, bsy = sx - 2, sy + 1
    bhx, bhy = bsx + math.cos(ba) * 5, bsy - math.sin(ba) * 5
    s.line(bsx, bsy, bhx, bhy, P['tunic_d'], 2)
    s.rect(bhx, bhy, 2, 2, P['skin_d'])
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
    # scarf collar
    s.rect(sx - 3, sy - 1, 6, 2, P['scarf'])
    s.px(sx + 2, sy - 1, P['scarf_l'])
    # ---- front arm + sword
    a = math.radians(p.arm)
    fsx, fsy = sx + 1, sy + 1
    hhx, hhy = fsx + math.cos(a) * p.reach, fsy - math.sin(a) * p.reach
    ex, ey = fsx + math.cos(a) * p.reach * 0.5, fsy - math.sin(a) * p.reach * 0.5 + 1
    s.line(fsx, fsy, ex, ey, P['tunic'], 2)
    s.line(ex, ey, hhx, hhy, P['skin'], 2)
    _sword(s, hhx, hhy, p.sword if p.sword is not None else p.arm, glow=p.glow)
    s.outline()
    return s


def frames():
    out = {}
    # idle: breathing + scarf wave
    out['hero_idle'] = [hero(Pose(by=[0, 0, 0, 1, 1, 1, 0, 0][i], arm=-60 + 4 * math.sin(i / 8 * math.tau), scarf=i * 0.8,
                                  barm=-100 - 5 * math.sin(i / 8 * math.tau), blink=(i == 6))) for i in range(8)]
    # run: 8 frames
    run = []
    for i in range(8):
        ph = i / 8 * math.tau
        ffx = math.sin(ph) * 5
        bfx = -math.sin(ph) * 5
        ffy = -max(0, math.cos(ph)) * 3
        bfy = -max(0, -math.cos(ph)) * 3
        bob = 1 if i % 4 in (1, 2) else 0
        run.append(hero(Pose(by=bob - 1, lean=1, ff=(ffx + 1, ffy), bf=(bfx - 1, bfy), arm=-140 + math.sin(ph) * 15,
                             sword=-150 + math.sin(ph) * 10, barm=-60 - math.sin(ph) * 50, scarf=i * 1.2, scarf_lift=1.0)))
    out['hero_run'] = run
    out['hero_jump'] = [hero(Pose(by=-2, ff=(3, -5), bf=(-3, -2), arm=40, sword=60, barm=150, scarf=1, scarf_lift=0.4, lean=1)),
                        hero(Pose(by=-1, ff=(2, -1), bf=(-3, -4), arm=10, sword=30, barm=170, scarf=2.5, scarf_lift=-0.6))]
    out['hero_flip'] = []
    base = hero(Pose(by=-4, ff=(2, -7), bf=(-2, -6), arm=60, sword=80, barm=200, scarf=1, lean=1))
    for k in range(4):
        out['hero_flip'].append(base.rotate(-90 * k, 23, 32))
    out['hero_dash'] = [hero(Pose(by=1, lean=4, ff=(5, -2), bf=(-6, -1), arm=-160, sword=-170, barm=-150, scarf=i, scarf_lift=1.6)) for i in range(3)]
    # attacks: windup -> strike -> follow
    a1 = [(120, 140, -1, 0), (60, 70, 1, 1), (-25, -30, 3, 2), (-45, -50, 2, 1)]
    out['hero_atk1'] = [hero(Pose(arm=a, sword=sw, lean=l, bx=bx, ff=(4, 0), bf=(-4, 0), barm=-150, scarf=k)) for k, (a, sw, l, bx) in enumerate(a1)]
    a2 = [(-60, -80, 1, 0), (-10, -5, 3, 1), (60, 75, 3, 2), (100, 110, 1, 1)]
    out['hero_atk2'] = [hero(Pose(arm=a, sword=sw, lean=l, bx=bx, ff=(5, 0), bf=(-3, 0), barm=-60, scarf=k + 2)) for k, (a, sw, l, bx) in enumerate(a2)]
    a3 = [(140, 160, -2, 0, -2), (170, 175, -1, 0, -4), (100, 110, 2, 1, -3), (-30, -40, 4, 2, 1), (-60, -70, 3, 2, 1)]
    out['hero_atk3'] = [hero(Pose(arm=a, sword=sw, lean=l, bx=bx, by=by, ff=(5, min(0, by)), bf=(-4, min(0, by)), barm=-170, scarf=k)) for k, (a, sw, l, bx, by) in enumerate(a3)]
    sp = [(90, 90, 0, 0), (95, 92, -1, -1), (100, 95, -1, -1), (10, 5, 4, 0), (0, 0, 4, 0)]
    out['hero_special'] = [hero(Pose(arm=a, sword=sw, lean=l, by=by, glow=True, ff=(4, 0), bf=(-4, 0), barm=-140, scarf=k * 2)) for k, (a, sw, l, by) in enumerate(sp)]
    out['hero_hurt'] = [hero(Pose(lean=-3, bx=-1, arm=130, sword=150, barm=170, head_dy=1, ff=(3, 0), bf=(-2, 0))),
                        hero(Pose(lean=-2, bx=-1, arm=110, sword=140, barm=160, ff=(3, 0), bf=(-2, 0)))]
    d0 = hero(Pose(lean=-2, arm=120, sword=150, barm=170))
    d1 = hero(Pose(by=3, lean=-1, ff=(4, 0), bf=(-5, -1), arm=-80, sword=-100, barm=-120, head_dy=1))
    d2 = hero(Pose(by=6, lean=1, ff=(5, 0), bf=(-6, 0), arm=-90, sword=-10, barm=-90, head_dy=2))
    death = [d0, d1, d2]
    for ang, dy in ((-30, 0), (-60, -2), (-90, -4)):
        r = d2.rotate(ang, 24, 45)
        sh = Spr(FW, FH)
        sh.paste(r, 0, dy)
        death.append(sh)
    out['hero_death'] = death
    # roll: tucked ball spinning forward (clockwise for a rightward roll)
    tuck = hero(Pose(by=8, ff=(4, -7), bf=(-1, -6), arm=-10, sword=175, barm=-30, scarf=1, scarf_lift=1.2, lean=2, head_dy=2))
    roll = []
    for k in range(6):
        r = tuck.rotate(-60 * k, 22, 37)
        sh = Spr(FW, FH)
        sh.paste(r, 0, 0)
        roll.append(sh)
    out['hero_roll'] = roll
    # wall slide: back against the wall (wall behind = left when facing right), hand dragging on it
    out['hero_wall'] = [hero(Pose(lean=-1, bx=-1, ff=(3, -4), bf=(-3, -2), arm=-75, sword=-95, barm=175, scarf=k * 2.0, scarf_lift=-0.8, by=-1))
                        for k in range(2)]
    # skid: leaning back hard against the momentum
    out['hero_skid'] = [hero(Pose(lean=-3, bx=1, by=2, ff=(6, 0), bf=(-3, 0), arm=-130, sword=-150, barm=150, scarf=2, scarf_lift=1.5))]
    # crouch/land
    out['hero_land'] = [hero(Pose(by=4, ff=(4, 0), bf=(-4, 0), arm=-70, sword=-80, barm=-120, scarf=1))]
    return out
