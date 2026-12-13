"""Sound effects for «Наурыз: Жеті дәм» (mono, short, punchy, slightly retro).

Style: snappy whooshes, crunchy icy impact thumps (enemies are snow and ice,
never blood), bright 2-3 note 'pling' arpeggios for pickups, sparkly chimes,
quick UI pops, retro zaps for magic, low brass stingers for boss cues.
Kazakh instruments (домбыра, қобыз, сыбызғы, дауылпаз) appear where fitting."""
import numpy as np
from scipy import signal

import synth as S
from synth import SR, tarr, expdec, lp, hp, bp, reson


def N(d):
    return int(d * SR)


def noise(d, seed):
    return S.rng("sfxnoise", seed).standard_normal(N(d))


def osc(f0, f1, d, kind="sine", curve="exp"):
    n = N(d)
    t = np.linspace(0, 1, n)
    f = f0 * (f1 / f0) ** t if curve == "exp" else f0 + (f1 - f0) * t
    if kind == "sine":
        return np.sin(2 * np.pi * np.cumsum(f) / SR)
    if kind == "square":
        return S.pulse_bl(f, 0.5) * 0.5
    if kind == "pulse":
        return S.pulse_bl(f, 0.25) * 0.5
    if kind == "saw":
        return S.saw_bl(f)
    if kind == "tri":
        return S.tri_bl(f)
    raise ValueError(kind)


def svf(x, fc, q=2.0, mode="bp"):
    """Time-varying state-variable filter (Chamberlin)."""
    fc = np.broadcast_to(np.asarray(fc, float), x.shape)
    F = 2 * np.sin(np.pi * np.clip(fc, 20, SR / 6) / SR)
    damp = 1.0 / q
    lo = bpv = 0.0
    out = np.empty_like(x)
    sel = {"lp": 0, "bp": 1, "hp": 2}[mode]
    for i in range(len(x)):
        f = F[i]
        hi = x[i] - lo - damp * bpv
        bpv += f * hi
        lo += f * bpv
        out[i] = (lo, bpv, hi)[sel]
    return out


def mix(*parts):
    n = max(len(p[1]) + N(p[0]) for p in parts)
    y = np.zeros(n)
    for start, sig, *g in parts:
        i = N(start)
        y[i:i + len(sig)] += np.asarray(sig) * (g[0] if g else 1.0)
    return y


def shape(d, pts):
    n = N(d)
    return np.interp(np.arange(n), np.array([p[0] for p in pts]) * n, [p[1] for p in pts])


def lofi(x, bits=8, down=3, amt=0.5):
    x = np.asarray(x, float)
    pk = np.max(np.abs(x)) + 1e-12
    return (1 - amt) * x + amt * S.crush(x / pk, bits, down) * pk


def punch(x, amt=2.0):
    x = np.asarray(x, float)
    pk = np.max(np.abs(x)) + 1e-12
    return np.tanh(amt * x / pk) / np.tanh(amt) * pk


def whoosh(d, f0, f1, f2=None, q=1.6, seed=0, peak=0.4):
    n = N(d)
    t = np.linspace(0, 1, n)
    if f2 is None:
        fc = f0 * (f1 / f0) ** t
    else:
        fc = np.where(t < peak, f0 * (f1 / f0) ** (t / peak), f1 * (f2 / f1) ** ((t - peak) / (1 - peak)))
    y = svf(noise(d, seed), fc, q, "bp")
    return y * shape(d, [(0, 0), (peak, 1), (1, 0)]) ** 1.5


def room(x, wet=0.15, rt=0.5):
    ir = S.make_ir(rt, 0.008, 0.5, 3)[0]
    y = signal.oaconvolve(x, ir)[:len(x) + N(rt * 0.6)]
    out = np.zeros(len(y))
    out[:len(x)] += x
    return out + wet * y / (np.max(np.abs(y)) + 1e-9) * np.max(np.abs(x))


def thump(f0=130, f1=48, d=0.14, seed=0):
    n = N(d)
    y = osc(f0, f1, d) * expdec(n, d * 0.9)
    return y + 0.35 * lp(noise(d, seed), 500) * expdec(n, 0.02)


def crunch(d=0.1, grains=14, seed=0, lo=800, hi=6000):
    r = S.rng("crunch", seed)
    n = N(d)
    y = np.zeros(n + N(0.015))
    for _ in range(grains):
        p = int((r.random() ** 1.7) * n)
        m = int(r.integers(N(0.0015), N(0.009)))
        y[p:p + m] += r.standard_normal(m) * np.hanning(m) * (0.4 + r.random())
    return bp(y, lo, hi)


def tinkles(d=0.4, count=8, fmin=2500, fmax=8000, seed=0, decay=0.08):
    r = S.rng("tink", seed)
    n = N(d)
    y = np.zeros(n)
    t = tarr(n)
    for _ in range(count):
        p = int(r.random() ** 1.5 * n * 0.6)
        m = n - p
        y[p:] += np.sin(2 * np.pi * r.uniform(fmin, fmax) * t[:m]) * expdec(m, decay * r.uniform(0.5, 1.5)) * r.uniform(0.3, 1)
    return y


def metal(base=800, d=0.4, seed=0, ratios=(1, 2.41, 3.77, 5.2, 6.9), t60=0.3):
    n = N(d)
    t = tarr(n)
    r = S.rng("metal", seed)
    y = np.zeros(n)
    for k, ra in enumerate(ratios):
        y += np.sin(2 * np.pi * base * ra * t + r.random() * 6) * expdec(n, t60 / ra ** 0.3) / (1 + k * 0.4)
    return y


def blip(m, d=0.08, wave="square", vel=1.0, slide=0.0):
    return S.chip(S.mtof(m), d, vel, "pulse25" if wave == "pulse" else wave, a=0.001, d=0.05, s=0.6, r=0.02,
                  slide=slide, slide_t=0.012)


def pling(midis, step=0.05, d=0.12, wave="square", vel=1.0):
    return mix(*[(i * step, blip(m, d, wave, vel)) for i, m in enumerate(midis)])


def chime(midis, ring=0.8, step=0.04, kind="glock", vel=0.8):
    return mix(*[(i * step, S.mallet(S.mtof(m), ring, vel, kind, seed=i)) for i, m in enumerate(midis)])


def zap(f0, f1, d, wave="pulse", vib=0.0, seed=0):
    n = N(d)
    t = np.linspace(0, 1, n)
    f = f0 * (f1 / f0) ** t * (1 + vib * np.sin(2 * np.pi * 30 * tarr(n)))
    y = S.pulse_bl(f, 0.25) if wave == "pulse" else S.saw_bl(f)
    return lofi(y * shape(d, [(0, 0), (0.05, 1), (1, 0)]), 7, 3, 0.6)


def pluck(m, d=0.4, vel=0.85, bright=0.65):
    y = S.dombra_note(m, d, vel, bright, 1.6)
    return S.dombra_body(np.vstack([y, y]))[0]


# ------------------------------------------------------------------ movement
def jump():
    return mix((0, lofi(osc(280, 640, 0.1, "pulse") * expdec(N(0.1), 0.08), 8, 2, 0.5), 0.6),
               (0, whoosh(0.12, 700, 2600, seed=1), 0.5))


def double_jump():
    return mix((0, lofi(osc(420, 900, 0.07, "pulse") * expdec(N(0.07), 0.06), 8, 2, 0.5), 0.5),
               (0.06, lofi(osc(620, 1400, 0.08, "pulse") * expdec(N(0.08), 0.07), 8, 2, 0.5), 0.5),
               (0, whoosh(0.18, 900, 3800, seed=2), 0.5), (0.08, chime([95, 100], 0.25, 0.035), 0.2))


def land():
    return punch(mix((0, thump(140, 42, 0.22, 3), 1.0), (0, crunch(0.1, 16, seed=3, lo=500, hi=4500), 0.6)), 1.8)


def roll():
    return mix((0, whoosh(0.22, 400, 1600, 600, q=1.3, seed=4, peak=0.35)), (0.02, crunch(0.15, 12, seed=4), 0.25))


def step1():
    return lofi(mix((0, crunch(0.06, 10, seed=5, lo=700, hi=5000)), (0, thump(100, 60, 0.05, 5), 0.3)), 7, 2, 0.35)


def step2():
    return lofi(mix((0, crunch(0.06, 10, seed=6, lo=900, hi=5600)), (0, thump(110, 65, 0.05, 6), 0.3)), 7, 2, 0.35)


def ledge_grab():
    slap = bp(noise(0.04, 7), 700, 3500) * expdec(N(0.04), 0.012)
    return mix((0, slap), (0, thump(170, 90, 0.08, 7), 0.5), (0.005, crunch(0.05, 6, seed=7), 0.4))


def climb():
    tap = lambda sd: mix((0, bp(noise(0.03, sd), 500, 2500) * expdec(N(0.03), 0.01)), (0, thump(220, 140, 0.04, sd), 0.3))
    return mix((0, tap(8), 0.9), (0.08, tap(9), 0.7), (0, crunch(0.14, 8, seed=8, lo=400, hi=3000), 0.3))


# ------------------------------------------------------------------- combat
def _blade(d, f0, f1, f2, seed, base=2800, peak=0.3):
    sheen = metal(base, d, seed, (1, 1.47, 2.09, 2.83), t60=0.12) * shape(d, [(0, 0), (peak, 1), (1, 0)])
    return mix((0, whoosh(d, f0, f1, f2, q=2.6, seed=seed, peak=peak)), (0, sheen, 0.1))


def slash1():
    return _blade(0.14, 1400, 4200, 1600, 10)


def slash2():
    return _blade(0.14, 1000, 3600, 1300, 11, base=3200)


def slash3_heavy():
    return punch(mix((0, _blade(0.26, 500, 3000, 700, 12, base=1900, peak=0.35)),
                     (0.12, thump(110, 40, 0.18, 12), 0.7)), 1.6)


def thrust():
    shink = metal(3300, 0.16, 13, (1, 1.33, 1.91, 2.7), t60=0.1) * np.minimum(1, tarr(N(0.16)) / 0.01)
    return mix((0, whoosh(0.12, 900, 5000, q=3, seed=13, peak=0.75)), (0.05, shink, 0.22))


def heavy_swing():
    return mix((0, whoosh(0.32, 180, 1100, 300, q=1.3, seed=14, peak=0.45)),
               (0, osc(75, 45, 0.3) * shape(0.3, [(0, 0), (0.45, 1), (1, 0)]), 0.45))


def whip_crack():
    crack = hp(noise(0.025, 15), 1500) * expdec(N(0.025), 0.007)
    crack[:N(0.0015)] *= 3
    return mix((0, whoosh(0.11, 600, 3800, q=2.2, seed=15, peak=0.9), 0.6), (0.1, crack, 1.4),
               (0.1, reson(crack, 3300, 4), 0.5))


def hit_flesh():
    return punch(mix((0, thump(175, 58, 0.12, 16), 1.0), (0, lofi(crunch(0.12, 22, seed=16, lo=600, hi=7000), 7, 3, 0.5), 0.9),
                     (0.004, tinkles(0.15, 3, 3500, 7500, seed=16, decay=0.04), 0.15)), 2.2)


def hit_crit():
    return punch(mix((0, thump(200, 45, 0.2, 17), 1.2), (0, lofi(crunch(0.18, 30, seed=17, lo=500, hi=8000), 7, 3, 0.5), 1.0),
                     (0.01, blip(103, 0.1, "square"), 0.35), (0.01, metal(2100, 0.25, 17, (1, 2.76, 5.4), t60=0.15), 0.25)), 2.4)


def hit_ice_shatter():
    crack = hp(noise(0.04, 18), 900) * expdec(N(0.04), 0.01)
    return mix((0, crack, 1.2), (0, thump(220, 90, 0.07, 18), 0.4), (0.004, tinkles(0.42, 30, 2200, 9500, seed=18, decay=0.07), 0.6),
               (0.006, lofi(crunch(0.2, 18, seed=18, lo=2000, hi=9000), 6, 3, 0.5), 0.5))


def enemy_death_snow():
    d = 0.55
    cr = crunch(d, 70, seed=19, lo=300, hi=6500)
    cr = svf(cr, np.linspace(6000, 600, len(cr)), 0.8, "lp") * expdec(len(cr), 0.45)
    down = zap(900, 140, 0.3, "pulse")
    return mix((0, thump(150, 40, 0.18, 19), 0.8), (0, lofi(cr, 7, 3, 0.4), 1.3), (0.02, down, 0.25),
               (0.04, whoosh(0.3, 2600, 500, q=0.8, seed=19, peak=0.1), 0.4),
               (0.08, chime([98, 94, 91], 0.3, 0.06, "glock", 0.6), 0.25))


def player_hurt():
    return punch(mix((0, lofi(osc(540, 170, 0.16, "pulse") * expdec(N(0.16), 0.12), 7, 3, 0.5), 0.5),
                     (0, thump(170, 60, 0.12, 20), 0.8), (0, crunch(0.07, 8, seed=20), 0.4)), 1.8)


def player_death():
    notes = [76, 72, 69, 64, 60]
    parts = [(i * 0.1, lofi(blip(m, 0.14, "pulse"), 7, 2, 0.4), 0.5) for i, m in enumerate(notes)]
    return room(mix(*parts, (0.5, pluck(45, 0.6, 0.9, 0.5), 0.8), (0.5, thump(120, 35, 0.4, 21), 0.8),
                    (0.15, whoosh(0.7, 1500, 200, q=0.8, seed=21, peak=0.2), 0.35)), 0.2, 0.7)


def parry():
    return mix((0, metal(1300, 0.32, 22, (1, 2.32, 3.41, 4.7, 6.1), t60=0.25), 0.8),
               (0, hp(noise(0.012, 22), 3000) * expdec(N(0.012), 0.004), 1.0), (0.005, blip(100, 0.09, "square"), 0.3),
               (0.01, tinkles(0.25, 6, 4500, 9000, seed=22, decay=0.06), 0.2))


def block():
    return punch(mix((0, thump(230, 95, 0.12, 23), 0.9), (0, metal(540, 0.15, 23, (1, 2.1, 3.3), t60=0.06), 0.25),
                     (0, bp(noise(0.03, 23), 600, 3000) * expdec(N(0.03), 0.01), 0.6)), 1.8)


def bow_draw():
    cr = S.creak(0.28, 0.6, 50, 160, seed=24, wood=(600, 1300, 2400))
    tone = osc(190, 300, 0.28, "saw") * shape(0.28, [(0, 0), (0.85, 1), (1, 0)])
    return mix((0, cr), (0, lp(tone, 1500), 0.08))


def bow_release():
    tw = S.ks_raw(S.mtof(48), N(0.2), 0.75, 0.3, 0.18, 1.0)
    return mix((0, tw * expdec(N(0.2), 0.15), 0.8), (0, whoosh(0.16, 1500, 5000, q=2, seed=25, peak=0.25), 0.7))


def arrow_hit():
    n = N(0.15)
    wob = np.sin(2 * np.pi * 170 * tarr(n)) * expdec(n, 0.1) * (0.6 + 0.4 * np.sin(2 * np.pi * 25 * tarr(n)))
    return punch(mix((0, thump(320, 120, 0.05, 26), 0.8), (0, bp(noise(0.02, 26), 1500, 6000) * expdec(N(0.02), 0.006), 0.8),
                     (0.004, wob, 0.35), (0, crunch(0.06, 7, seed=26), 0.4)), 1.6)


# --------------------------------------------------------- instruments / magic
def dombra_wave():
    st = mix((0, pluck(50, 0.5, 0.95)), (0.01, pluck(57, 0.5, 0.9)), (0.018, pluck(62, 0.5, 0.85)))
    n = len(st)
    swept = svf(st, 500 * 2 ** (3 * np.sin(np.pi * np.linspace(0, 1, n))), 3, "bp")
    return mix((0, st, 0.9), (0, swept, 0.6), (0.02, zap(250, 1800, 0.35, "pulse"), 0.3))


def kobyz_spirit():
    y = S.kobyz(S.mtof(64), 0.45, 0.7, vib=0.9, rasp=0.8, bend=[(0, -3), (0.3, 0), (0.7, 1), (1, -3)],
                attack=0.05, release=0.12, seed=27)
    return room(mix((0, y), (0.05, zap(600, 1500, 0.4, "pulse", vib=0.04), 0.25)), 0.3, 0.6)


def flute_notes():
    ms = [79, 81, 86]
    return room(mix(*[(i * 0.1, S.sybyzgy(S.mtof(m), 0.12 if i < 2 else 0.26, 0.75, vib=0.3, attack=0.015,
                                          release=0.06, seed=i)) for i, m in enumerate(ms)]), 0.2, 0.5)


def drum_boom():
    y = np.array(S.drum("boom", 1.0, 0))[:N(0.6)]
    return punch(y * shape(0.6, [(0, 1), (0.8, 0.6), (1, 0)]), 1.5)


def explosion_fire():
    d = 0.8
    n = N(d)
    body = svf(lp(noise(d, 28), 3000), np.linspace(3500, 250, n), 0.9, "lp") * expdec(n, 0.45)
    cr = np.zeros(n)
    r = S.rng("expcr")
    for p in r.integers(N(0.03), n - 500, 30):
        cr[p:p + 300] += r.standard_normal(300) * np.exp(-np.arange(300) / 50) * r.random()
    return punch(mix((0, thump(100, 30, 0.5, 28), 1.4), (0, lofi(body, 6, 4, 0.6), 1.0), (0, hp(cr, 1500), 0.4)), 2.0)


def trap_snap():
    click = hp(noise(0.008, 29), 2000) * expdec(N(0.008), 0.002)
    spring = np.sin(2 * np.pi * 95 * tarr(N(0.18))) * expdec(N(0.18), 0.1) * np.sin(2 * np.pi * 16 * tarr(N(0.18)))
    return mix((0, click, 1.0), (0.003, metal(1800, 0.18, 29, (1, 1.8, 2.9, 4.4), t60=0.08), 0.6),
               (0.003, thump(320, 150, 0.04, 29), 0.6), (0.01, spring, 0.2))


def eagle_screech():
    d = 0.5
    n = N(d)
    t = np.linspace(0, 1, n)
    f = 2700 * (1 + 0.2 * np.sin(np.pi * t)) * (1 - 0.35 * t) * (1 + 0.02 * np.sin(2 * np.pi * 32 * tarr(n)))
    ph = np.cumsum(f) / SR
    src = 2 * (ph % 1) - 1 + 0.4 * noise(d, 30)
    y = reson(src, 3000, 3) + 0.6 * reson(src, 4800, 5) + 0.2 * src
    return room(hp(y * shape(d, [(0, 0), (0.05, 1), (0.35, 0.8), (0.75, 0.55), (1, 0)]), 900), 0.2, 0.5)


def asyk_throw():
    click = bp(noise(0.015, 31), 1800, 6000) * expdec(N(0.015), 0.004)
    return mix((0, whoosh(0.13, 1300, 3800, q=2, seed=31, peak=0.6), 0.7), (0.12, click, 0.9),
               (0.12, metal(2400, 0.05, 31, (1, 1.6, 2.4), t60=0.03), 0.2))


def freeze():
    return mix((0, zap(400, 2600, 0.3, "pulse"), 0.45), (0, tinkles(0.4, 22, 3000, 9500, seed=32, decay=0.06), 0.55),
               (0.22, hp(noise(0.05, 33), 2000) * expdec(N(0.05), 0.015), 0.6))


def burn():
    cr = np.zeros(N(0.4))
    r = S.rng("burncr")
    for p in r.integers(0, N(0.4) - 400, 18):
        cr[p:p + 200] += r.standard_normal(200) * np.exp(-np.arange(200) / 30) * r.random()
    return mix((0, zap(220, 700, 0.22, "saw"), 0.3), (0, whoosh(0.4, 300, 2200, 700, q=0.8, seed=34, peak=0.25), 1.0),
               (0, hp(cr, 2000), 0.5))


def poison():
    r = S.rng("poison")
    parts = [(r.uniform(0, 0.28), lofi(osc(m, m * 1.8, 0.06, "sine") * expdec(N(0.06), 0.04), 7, 2, 0.4), r.uniform(0.5, 1))
             for m in r.uniform(250, 650, 8)]
    slime = svf(noise(0.4, 36), 380 + 220 * np.sin(2 * np.pi * 8 * tarr(N(0.4))), 4, "bp") * shape(0.4, [(0, 0), (0.2, 1), (1, 0)])
    return mix(*parts, (0, slime, 0.25))


def stun():
    d = 0.45
    n = N(d)
    t = tarr(n)
    f = 2000 + 700 * np.sin(2 * np.pi * 7 * t)
    y = S.pulse_bl(f, 0.25) * expdec(n, 0.5)
    return mix((0, thump(220, 80, 0.07, 37), 0.7), (0, lofi(lp(y, 6000), 7, 2, 0.5), 0.35))


def heal_tea():
    d = 0.35
    n = N(d)
    t = tarr(n)
    gurgle = 1 + 0.7 * np.sin(2 * np.pi * (12 + 4 * np.sin(2 * np.pi * 1.5 * t)) * t)
    pour = svf(noise(d, 38), 900 + 900 * t / d + 150 * np.sin(2 * np.pi * 13 * t), 5, "bp") * gurgle
    pour *= shape(d, [(0, 0), (0.1, 1), (0.8, 0.8), (1, 0)])
    return room(mix((0, pour, 0.6), (0.28, chime([84, 88, 91], 0.5, 0.06, "celesta"), 0.8)), 0.2, 0.6)


def pickup_coin():
    return lofi(pling([83, 88], 0.055, 0.1, "square"), 8, 2, 0.3)


def pickup_nur():
    return mix((0, pling([81, 85, 88], 0.04, 0.1, "tri"), 1.0), (0.08, chime([100], 0.18), 0.25))


def pickup_item():
    return mix((0, chime([88, 95], 0.35, 0.05), 0.8), (0, whoosh(0.15, 2000, 7000, q=2, seed=41, peak=0.4), 0.2),
               (0.06, tinkles(0.25, 6, 5000, 9500, seed=41, decay=0.05), 0.2))


def tumar_pickup():
    hum = S.choir_pad([62, 69], 0.5, 0.4, "o", attack=0.1, release=0.25, seed=42)
    return mix((0, chime([86, 90, 93, 98], 0.5, 0.06), 0.85), (0, hum, 0.35),
               (0.1, tinkles(0.5, 10, 4500, 9500, seed=42, decay=0.08), 0.2))


def chest_open():
    cr = S.creak(0.22, 0.6, 35, 90, seed=43)
    pop = mix((0, hp(noise(0.008, 43), 1500) * expdec(N(0.008), 0.002)), (0, thump(200, 110, 0.05, 43), 0.5))
    return mix((0, cr, 0.6), (0.2, pop, 0.9), (0.24, chime([84, 88, 91, 96], 0.35, 0.045), 0.6))


def door_open():
    return mix((0, S.creak(0.45, 0.7, 18, 50, seed=44, wood=(300, 700, 1300)), 1.0), (0.42, thump(110, 50, 0.16, 44), 0.7))


def door_locked():
    k = mix((0, thump(190, 95, 0.05, 45)), (0, bp(noise(0.05, 45), 400, 2000) * expdec(N(0.05), 0.015)))
    rat = metal(950, 0.12, 45, (1, 1.7, 2.6), t60=0.05)
    return mix((0, k, 0.8), (0.08, k, 0.7), (0.03, rat, 0.3), (0.12, rat, 0.25))


def rune_unlock():
    arpeg = mix(*[(i * 0.07, lofi(blip(m, 0.12, "pulse"), 8, 2, 0.3), 0.45) for i, m in enumerate([62, 69, 74, 78, 81])])
    return room(mix((0, arpeg), (0.05, chime([86, 93], 0.45, 0.12), 0.5),
                    (0, lp(osc(110, 220, 0.5, "saw"), 900) * shape(0.5, [(0, 0), (0.6, 1), (1, 0)]), 0.15)), 0.2, 0.5)


# ----------------------------------------------------------------------- UI
def menu_move():
    y = S.chip(1050, 0.025, 1.0, "tri", a=0.0005, d=0.012, s=0.2, r=0.01, slide=2.0, slide_t=0.006)
    return np.concatenate([y, np.zeros(N(0.03))])


def menu_select():
    return mix((0, menu_move()[:N(0.03)], 0.6), (0.02, pling([88, 95], 0.045, 0.07, "square"), 0.8))


def menu_back():
    return mix((0, menu_move()[:N(0.03)], 0.6), (0.02, pling([83, 76], 0.045, 0.06, "square"), 0.8))


def ui_error():
    a = lofi(osc(150, 140, 0.07, "square"), 6, 3, 0.5)
    return mix((0, a, 0.7), (0.1, a, 0.7))


def shop_buy():
    return mix((0, pling([83, 88], 0.05, 0.09, "square"), 0.6), (0.1, pling([88, 95], 0.05, 0.09, "square"), 0.5),
               (0.03, metal(3100, 0.25, 50, (1, 1.48, 2.2), t60=0.12), 0.3), (0.02, pluck(67, 0.3, 0.8), 0.5))


def level_up():
    arpeg = mix(*[(i * 0.07, lofi(blip(m, 0.13, "pulse"), 8, 2, 0.3), 0.5) for i, m in enumerate([72, 76, 79, 84])])
    return room(mix((0, arpeg), (0.28, chime([88, 91, 96], 0.45, 0.04), 0.55),
                    (0.02, pluck(60, 0.5, 0.8), 0.4)), 0.2, 0.5)


# ----------------------------------------------------------------- boss / world
def boss_roar():
    d = 1.0
    n = N(d)
    t = tarr(n)
    r = S.rng("roar")
    f = 72 * (1 + 0.3 * np.sin(np.pi * t / d)) * (1 + 0.04 * S.smooth_noise(n, 20, r))
    src = S.saw_bl(f) * (1 + 0.6 * np.sin(2 * np.pi * 31 * t)) + 0.8 * noise(d, 47)
    y = 0.3 * lp(src, 300)
    for fc, g in [(400, 1.0), (900, 0.7), (1900, 0.35)]:
        y += g * reson(src, fc, 4)
    y = np.tanh(2 * y / np.max(np.abs(y))) * shape(d, [(0, 0), (0.08, 1), (0.6, 0.85), (1, 0)])
    stinger = S.brass([S.mtof(36), S.mtof(43), S.mtof(48), S.mtof(51)], 0.55, 0.9, swell=0.05, bright=0.6, release=0.3)
    return room(mix((0, y, 1.0), (0.02, stinger, 0.6), (0, thump(90, 35, 0.5, 47), 0.5)), 0.2, 0.7)


def boss_telegraph():
    st = S.brass([S.mtof(38), S.mtof(45), S.mtof(50), S.mtof(53)], 0.3, 0.9, swell=0.03, bright=0.75, release=0.2)
    st2 = S.brass([S.mtof(39), S.mtof(46), S.mtof(51), S.mtof(54)], 0.22, 0.9, swell=0.02, bright=0.8, release=0.15)
    return punch(mix((0, st, 0.8), (0.16, st2, 0.9), (0, S.kit("timp", 1.0)[:N(0.6)], 0.7),
                     (0.16, S.kit("timp", 0.9, 1)[:N(0.5)], 0.6)), 1.6)


def curse():
    st = S.brass([S.mtof(40), S.mtof(46), S.mtof(52)], 0.4, 0.8, swell=0.15, bright=0.4, release=0.2)
    return room(mix((0, whoosh(0.3, 300, 2400, q=1, seed=49, peak=0.95), 0.35), (0.25, st, 0.8),
                    (0.25, zap(500, 90, 0.35, "saw"), 0.3)), 0.25, 0.6)


def wall_break():
    r = S.rng("wall")
    parts = [(0, thump(90, 35, 0.35, 51), 1.3), (0, lp(noise(0.3, 51), 1500) * expdec(N(0.3), 0.15), 0.9)]
    for _ in range(20):
        m = N(r.uniform(0.01, 0.04))
        parts.append((r.uniform(0.03, 0.45) ** 1.3, bp(r.standard_normal(m), r.uniform(300, 1500), 4500) * np.hanning(m),
                      r.uniform(0.2, 0.7)))
    return punch(lofi(mix(*parts), 7, 3, 0.4), 1.8)


def teleport():
    d = 0.45
    n = N(d)
    t = np.linspace(0, 1, n)
    f = 300 * (8 ** t) * (1 + 0.05 * np.sin(2 * np.pi * 25 * tarr(n)))
    y = lofi(S.pulse_bl(f, 0.25) * shape(d, [(0, 0), (0.6, 1), (1, 0)]), 7, 2, 0.5)
    return room(mix((0, y, 0.35), (0, whoosh(d, 500, 6500, q=2, seed=52, peak=0.7), 0.5),
                    (0.3, tinkles(0.15, 6, 5000, 9500, seed=52, decay=0.05), 0.25)), 0.2, 0.5)


def dive_impact():
    return punch(mix((0, thump(150, 32, 0.4, 53), 1.5), (0, lofi(crunch(0.3, 50, seed=53, lo=300, hi=6500), 6, 3, 0.5), 1.0),
                     (0, lp(noise(0.2, 53), 2000) * expdec(N(0.2), 0.08), 0.6)), 2.2)


def food_eat():
    parts = []
    for k, t0 in enumerate([0, 0.14]):
        c = crunch(0.08, 14, seed=60 + k, lo=400, hi=3500) * 1.2
        parts.append((t0, c + 0.5 * reson(c, 700, 3)))
    return lofi(mix(*parts), 7, 2, 0.3)


SFX = [
    "jump", "double_jump", "land", "roll", "step1", "step2", "ledge_grab", "climb", "slash1", "slash2",
    "slash3_heavy", "thrust", "heavy_swing", "whip_crack", "hit_flesh", "hit_crit", "hit_ice_shatter",
    "enemy_death_snow", "player_hurt", "player_death", "parry", "block", "bow_draw", "bow_release", "arrow_hit",
    "dombra_wave", "kobyz_spirit", "flute_notes", "drum_boom", "explosion_fire", "trap_snap", "eagle_screech",
    "asyk_throw", "freeze", "burn", "poison", "stun", "heal_tea", "pickup_coin", "pickup_nur", "pickup_item",
    "tumar_pickup", "chest_open", "door_open", "door_locked", "rune_unlock", "menu_move", "menu_select",
    "menu_back", "boss_roar", "boss_telegraph", "shop_buy", "curse", "wall_break", "teleport", "level_up",
    "dive_impact", "food_eat", "ui_error",
]

DESCRIPTIONS = {
    "jump": "Retro rising blip + air whoosh.", "double_jump": "Two quick blips, whoosh and sparkle (owl-feather magic).",
    "land": "Chunky low thud with snow crunch.", "roll": "Snappy cloth/air whoosh.",
    "step1": "Crunchy snow footstep A.", "step2": "Crunchy snow footstep B.", "ledge_grab": "Hand slap on icy ledge.",
    "climb": "Two quick grip taps with rustle.", "slash1": "Snappy blade swish (combo 1).",
    "slash2": "Snappy blade swish (combo 2).", "slash3_heavy": "Heavy finisher swing with low impact.",
    "thrust": "Spear thrust with metal shink.", "heavy_swing": "Low heavy weapon whoosh (axe/mace).",
    "whip_crack": "Kamshy whip whoosh and crack.", "hit_flesh": "Crunchy icy impact on a snow creature.",
    "hit_crit": "Critical hit: punchy crunch with bright ting.", "hit_ice_shatter": "Ice shattering into glassy shards.",
    "enemy_death_snow": "Enemy bursts into snow and ice with a falling sparkle.", "player_hurt": "Retro 'oof' blip with thump.",
    "player_death": "Falling chip arpeggio, low dombra note and thud.", "parry": "Bright metallic parry clang.",
    "block": "Dull shield clunk.", "bow_draw": "Short bow creak under tension.", "bow_release": "Bowstring twang and arrow whoosh.",
    "arrow_hit": "Arrow thunk with shaft wobble.", "dombra_wave": "Dombra chord strum with a sweeping retro zap.",
    "kobyz_spirit": "Ghostly kobyz wail with zap shimmer.", "flute_notes": "Three quick sybyzgy notes.",
    "drum_boom": "Dauylpaz war drum boom.", "explosion_fire": "Lo-fi fiery explosion.",
    "trap_snap": "Steel trap (qaqpan) snapping shut.", "eagle_screech": "Berkut eagle screech.",
    "asyk_throw": "Asyk bone thrown: whoosh and click.", "freeze": "Retro zap with crystallizing tinkles.",
    "burn": "Ignition zap with fire whoosh and crackle.", "poison": "Bubbly poison blips.", "stun": "Dizzy warbling chirp.",
    "heal_tea": "Tea pouring then a warm three-note chime.", "pickup_coin": "Bright two-note coin pling.",
    "pickup_nur": "Three-note nur (light essence) pling.", "pickup_item": "Sparkly item chime.",
    "tumar_pickup": "Sparkly tumar (power scroll) chime arpeggio with soft choir.",
    "chest_open": "Short creak, latch pop and sparkle.", "door_open": "Wooden door creak and thud.",
    "door_locked": "Locked door rattle.", "rune_unlock": "Rising retro arpeggio with bells.",
    "menu_move": "Tiny UI pop.", "menu_select": "UI pop + rising two-note pling.", "menu_back": "UI pop + falling two-note pling.",
    "boss_roar": "Deep monstrous roar over a low brass stinger.", "boss_telegraph": "Dramatic low brass warning stinger with timpani.",
    "shop_buy": "Coin plings with a dombra pluck.", "curse": "Dark low brass swell with falling zap.",
    "wall_break": "Breakable wall crumbling into rubble.", "teleport": "Rising retro zap with shimmer.",
    "level_up": "Rising arpeggio with bells and dombra.", "dive_impact": "Plunge attack heavy ground impact.",
    "food_eat": "Two crunchy bites (baursak, kurt).", "ui_error": "Low double buzz for invalid action.",
}
