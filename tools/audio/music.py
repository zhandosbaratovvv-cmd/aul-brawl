"""Original compositions for «Наурыз: Жеті дәм».

Every melody in this file was written for this game. The arrangements take
their feel (not their notes) from classic 2D sandbox-adventure soundtracks:
a catchy lead over a clean 4-6 voice mix, strummed rhythm, root-fifth bass,
a punchy kit and a quiet chiptune doubling, all on Kazakh instruments
(домбыра, қобыз, сыбызғы, шаңқобыз, frame drums).

Melody notation: 'deg:len' tokens, deg = scale degree from `base`
(negative = below, '#'/'b' accidentals, 'r' = rest), len in eighth notes."""
import numpy as np

import synth as S
from synth import SR
from composer import Song, parse_line, shift_line, dombra, strum, line, arp, bassline, pad, drums, jaw

BUS = dict(lead=dict(send=0.30, width=0.12, hp=110), lead2=dict(send=0.35, width=0.2, hp=110),
           dombra=dict(send=0.16, body=True, width=0.22, hp=85), drums=dict(send=0.10), bass=dict(send=0.02),
           pad=dict(send=0.45, width=0.3, hp=140), choir=dict(send=0.5, width=0.3, hp=150),
           chip=dict(send=0.22, width=0.3, lp=7500, hp=250), bells=dict(send=0.5, width=0.3, hp=300),
           arp=dict(send=0.32, width=0.25, hp=120), fx=dict(send=0.4, hp=100), hum=dict(send=0.3))


def setup(s, **over):
    for k, v in BUS.items():
        c = dict(v)
        c.update(over.get(k, {}))
        s.config(k, **c)


def M(s, mel, bars):
    tot = sum(l for _, l in parse_line(mel))
    assert abs(tot - bars * s.upb) < 1e-6, (s.name, mel[:40], tot, bars * s.upb)
    return mel


def prog(s, names, table, idx):
    """Chord-name list (one per bar, 'G+A' splits a bar) -> degree timeline."""
    toks = []
    for nm in names:
        parts = nm.split("+")
        for p in parts:
            toks.append("%s:%g" % (table[p][idx], s.upb / len(parts)))
    return " ".join(toks)


def tup(names, table):
    return [table[nm.split("+")[0]][2] for nm in names]


def bars_of(*sections):
    out = []
    for sec in sections:
        out += sec.split()
    return out


def crackle(dur, seed=0):
    n = int(dur * SR)
    r = S.rng("crackle", seed)
    y = np.zeros(n)
    for p in r.integers(0, n - 2000, int(dur * 9)):
        m = int(r.integers(80, 900))
        y[p:p + m] += r.standard_normal(m) * np.exp(-np.arange(m) / (m / 5)) * r.random() ** 2
    y = S.bp(y, 900, 6000)
    rumble = S.lp(r.standard_normal(n), 180) * 0.15
    return np.vstack([y + rumble, np.roll(y, 300) * 0.8 + rumble])


def sparkles(s, bar0, nbars, degs, base, per_bar=(0, 2), vel=0.3, inst="glock", seed=0, bus="bells"):
    r = S.rng("sparkle", s.name, bar0, seed)
    for b in range(nbars):
        for _ in range(int(r.integers(per_bar[0], per_bar[1] + 1))):
            u = float(r.integers(0, 2 * s.upb)) / 2
            d = str(degs[int(r.integers(len(degs)))])
            y = S.mallet(S.mtof(s.midi(d, base)), 2.0, vel * (0.6 + 0.4 * r.random()), inst, seed=int(r.integers(9)))
            s.add(bus, s.t(bar0 + b, u), y, float(r.uniform(-0.6, 0.6)))


FILL = {"tom_hi": "........x.x.....", "tom_mid": "............x.x.", "tom_lo": "..............Xx",
        "kick": "X...............", "snare": "....x..........."}


# =================================================================== menu
def menu():
    s = Song("menu", 110, 8, 34, 62, "ionian", rt60=2.0)
    setup(s)
    # chord: (strum root @D3, bass root @D2, triad @D4)
    C = {"D": (0, 0, (0, 2, 4)), "G": (3, 3, (-4, -2, 0)), "Bm": (-2, -2, (-2, 0, 2)), "A": (-3, -3, (-3, -1, 1)),
         "Em": (1, 1, (-6, -4, -2))}
    intro = "D D"
    secA = "D G Bm A D G Em A"
    secA2 = "D G Bm A G A D D"
    secB = "Bm G D A Bm G Em A"
    secA3 = "D G Bm A G A D G+A"
    allb = bars_of(intro, secA, secA2, secB, secA3)
    A14 = "-3:2 0:1 1:1 2:3 1:1 | 3:2 2:1 1:1 0:3 -2:1 | 0:2 1:1 2:1 5:3 4:1 | 4:3 3:1 2:1 1:3"
    A = M(s, A14 + " | -3:2 0:1 1:1 2:3 4:1 | 5:2 4:1 3:1 0:3 3:1 | 2:2 1:1 0:1 1:3 -2:1 | -1:2 0:1 1:5", 8)
    A2 = M(s, A14 + " | 5:2 4:1 3:1 2:3 1:1 | 1:2 2:1 3:1 4:3 6:1 | 7:4 4:2 2:2 | 0:6 r:2", 8)
    A3 = M(s, A14 + " | 5:2 4:1 3:1 2:3 1:1 | 1:2 2:1 3:1 4:3 6:1 | 7:4 4:2 2:2 | 3:2 2:2 1:4", 8)
    B = M(s, "5:4 4:2 2:2 | 3:3 4:1 5:4 | 4:4 2:2 0:2 | 1:6 -1:1 1:1 | 5:3 6:1 7:4 | 8:3 7:1 5:4 | "
             "3:3 4:1 5:2 3:2 | 4:4 6:2 8:2", 8)
    syb = dict(attack=0.035, breath=0.4, vib=0.5)
    line(s, "sybyzgy", 2, A, 74, vel=0.8, **syb)
    line(s, "sybyzgy", 10, A2, 74, vel=0.8, **syb)
    line(s, "kobyz", 18, B, 62, vel=0.8, rasp=0.35, vib=0.6)
    line(s, "sybyzgy", 26, A3, 74, vel=0.8, **syb)
    line(s, "kobyz", 26, M(s, "2:8 3:8 2:8 1:8 3:8 1:8 2:8 3:4 1:4", 8), 62, vel=0.6, bus="lead2", rasp=0.3)
    for b0, mel in ((10, A2), (26, A3)):
        line(s, "chip", b0, mel, 86, vel=0.5, bus="chip", wave="pulse25", vib=0.15)
    # chip arpeggio fills: intro + section ends
    arp(s, 0, [(0, 2, 4), (0, 2, 4)], "chip", 74, shape=(0, 1, 2, 3, 4, 5, 4, 3, 2, 1, 2, 3, 4, 5, 4, 3), rate=0.5,
        vel=0.45, bus="chip", wave="pulse12", d=0.05, s=0.3)
    roots = prog(s, allb, C, 0)
    strum(s, 0, roots, ["D.Du.uDu"] * 2 + ["D.Du.uDu", "D.Du.uDu", "D.Du.uDu", "D.DuDuDu"] * 4
          + ["D..uD.u."] * 8 + ["D.Du.uDu"] * 8, base=50, vel=0.8, bright=0.62)
    bassline(s, 0, prog(s, allb, C, 1), ["R--rF-R-"], 38, "pluck", vel=0.85)
    pad(s, 18, tup(secB.split(), C), 1, 62, vel=0.4, bright=0.35)
    pad(s, 26, tup(secA3.split(), C), 1, 62, vel=0.35, bright=0.35)
    kit_a = {"kick": "X.....x.X.......", "snare": "....X.......X...", "hatc": "x.x.x.x.x.x.x.x.",
             "hato": "..............o."}
    drums(s, 0, 2, {"kick": ["X.......X.......", "X.......X......."], "hatc": "x.x.x.x.x.x.x.x.",
                    "tom_hi": ["................", "........x.x....."], "tom_lo": ["................", "............x.x."]},
          vel=0.75)
    for b0, n in ((2, 8), (10, 8), (26, 8)):
        drums(s, b0, n - 1, kit_a, vel=0.8)
        drums(s, b0 + n - 1, 1, dict(kit_a, **FILL), vel=0.8)
        drums(s, b0, 1, {"crash": "X..............."}, vel=0.7)
    drums(s, 18, 8, {"kick": "X.......X.......", "snare": "........X.......", "ride": "x...x...x...x..."}, vel=0.65)
    return s


# =================================================================== yurt
def yurt():
    s = Song("yurt", 85, 6, 48, 67, "ionian", unit_div=3, rt60=1.3, damp=0.7)
    setup(s, dombra=dict(send=0.12), lead=dict(send=0.22))
    C = {"G": (0, 0, 4), "C": (-4, -4, 5), "Em": (-2, -2, 2), "D": (-3, -3, 1)}
    secA = "G G C G Em C D D G G C G Em D G G"
    secB = "Em Em C C G G D D Em Em C C G D G G"
    allb = bars_of("G G", secA, secB, " ".join(secA.split()[:14]))
    A = M(s, "2:3 4:2 2:1 | 1:2 0:1 1:3 | 3:3 5:2 3:1 | 2:6 | 2:2 3:1 4:3 | 5:2 4:1 3:2 2:1 | 1:3 2:2 3:1 | 1:6 | "
             "2:3 4:2 2:1 | 1:2 0:1 1:2 2:1 | 3:3 5:2 7:1 | 4:6 | 5:2 4:1 2:3 | 1:2 2:1 1:2 -1:1 | 0:6 | r:6", 16)
    Bd = M(s, "5:2 4:1 2:3 | 5:2 6:1 7:3 | 5:3 4:2 3:1 | 5:6 | 4:2 2:1 4:3 | 7:2 6:1 5:2 4:1 | 5:3 6:2 5:1 | 4:6 | "
              "5:2 4:1 2:3 | 5:2 6:1 7:3 | 5:3 4:2 3:1 | 5:6 | 4:2 2:1 4:3 | 1:2 2:1 3:2 1:1 | 0:6 | r:6", 16)
    A14 = " ".join("%s:%g" % (d if d is not None else "r", l) for d, l in parse_line(A)[:-2])
    syb = dict(attack=0.06, breath=0.6, vib=0.45)
    line(s, "sybyzgy", 2, A, 67, vel=0.75, **syb)
    line(s, "sybyzgy", 18, M(s, "2:12 3:12 2:12 1:12 2:12 3:12 2:6 1:6 0:12", 16), 67, vel=0.55, bus="lead2", **syb)
    line(s, "sybyzgy", 34, M(s, A14, 14), 67, vel=0.75, **syb)
    line(s, "chip", 34, A14, 79, vel=0.4, bus="chip", wave="tri", a=0.01, s=0.5)
    # dombra: fingerpicked chord tones in A, kuy melody over a drone in B
    tops = {"G": 4, "C": 5, "Em": 2, "D": 1}
    top_line = lambda names: " ".join("%d:6" % tops[n] for n in names)
    drone = lambda names: " ".join(str(C[n][0]) for n in names)
    pick = ["b.tut.", "b.t.tu"]
    dombra(s, 0, top_line(["G", "G"]), drone(["G", "G"]), pick, vel=0.6, base=55, t60=2.6)
    dombra(s, 2, top_line(secA.split()), drone(secA.split()), pick, vel=0.6, base=55, t60=2.6)
    dombra(s, 18, Bd, drone(secB.split()), ["D.uD.u", "D.ud.u"], vel=0.62, base=67, dbase=55, t60=2.4)
    dombra(s, 34, top_line(secA.split()[:14]), drone(secA.split()[:14]), pick, vel=0.6, base=55, t60=2.6)
    bassline(s, 0, prog(s, allb, C, 1), ["R..F.."], 43, "pluck", vel=0.7)
    drums(s, 0, 48, {"brush": "x..x..", "brusht": "..o..o"}, vel=0.6)
    drums(s, 18, 16, {"dum": "X.....", "tek": "...o.."}, vel=0.5)
    s.add_cont(crackle(s.nt / SR, seed=2))
    return s


# ============================================================ biome 1 bulak
def bulak():
    s = Song("biome1_bulak", 95, 8, 32, 64, "aeolian", rt60=3.4, damp=0.3, predelay=0.03)
    setup(s, lead=dict(send=0.4), arp=dict(send=0.45))
    T = {"Em": (0, 0, (0, 2, 4)), "C": (-2, -2, (-2, 0, 2)), "G": (2, 2, (2, 4, 6)), "D": (-1, -1, (-1, 1, 3)),
         "Am": (3, 3, (3, 5, 7)), "B": (-3, -3, (-3, "-1#", 1))}
    intro, secA = "Em Em", "Em C G D Em C Am B"
    secA2, secB, fin = "Em C G D Em C Am Em", "C D Em Em C D B B", "Em C G D Am B"
    allb = bars_of(intro, secA, secA2, secB, fin)
    A = M(s, "0:3 1:1 2:4 | 0:2 2:2 5:4 | 4:6 3:1 2:1 | 3:8 | 0:3 1:1 2:4 | 5:3 4:1 3:2 2:2 | 3:3 2:1 1:2 0:2 | "
             "1:6 -1#:2", 8)
    A2 = M(s, "4:3 5:1 6:4 | 7:4 6:2 5:2 | 4:3 3:1 4:4 | 1:4 3:4 | 2:3 3:1 4:4 | 7:3 6:1 5:4 | 4:2 3:2 2:2 1:2 | "
              "0:8", 8)
    B = M(s, "2:2 0:2 2:2 5:2 | 4:3 3:1 1:4 | 2:2 4:2 7:4 | 6:3 4:1 2:4 | 0:2 2:2 5:2 7:2 | 6:3 5:1 3:4 | "
             "4:4 3:2 1:2 | -1#:8", 8)
    F = M(s, " ".join(A.split("|")[:4]) + " | 3:3 2:1 1:2 0:2 | 1:6 -1#:2", 6)
    kob = dict(rasp=0.4, vib=0.6)
    line(s, "kobyz", 2, A, 64, vel=0.8, **kob)
    line(s, "kobyz", 10, A2, 64, vel=0.8, **kob)
    line(s, "glock", 18, B, 76, vel=0.75, ring=2.2)
    line(s, "kobyz", 18, M(s, "0:8 1:8 2:8 4:8 0:8 1:8 -1#:8 1:8", 8), 64, vel=0.6, bus="lead2", **kob)
    line(s, "kobyz", 26, F, 64, vel=0.8, **kob)
    line(s, "chip", 10, A2, 76, vel=0.4, bus="chip", wave="tri", a=0.01, s=0.55)
    arp(s, 0, tup(allb, T), "celesta", 64, shape=(0, 1, 2, 3, 4, 3, 2, 1), rate=1.0, vel=0.5, ring=1.4)
    bassline(s, 0, prog(s, allb, T, 1), ["R---F---"], 40, "synth", vel=0.7)
    pad(s, 2, tup(allb[2:], T), 1, 52, vel=0.35, bright=0.3)
    perc = {"shaker": "o.x.o.x.o.x.o.x.", "rim": "....x.......x...", "tom_lo": "X..............."}
    drums(s, 2, 30, perc, vel=0.5)
    drums(s, 18, 8, {"kick": "X.......X..x...."}, vel=0.45)
    r = S.rng("bulak-drips")
    for i in range(10):
        s.add("fx", r.uniform(0, s.L), S.drip(r.uniform(900, 2400), 0.5, seed=i), float(r.uniform(-0.8, 0.8)))
    return s


# =============================================================== biome 2 tuz
def tuz():
    s = Song("biome2_tuz", 110, 8, 32, 57, "aeolian", rt60=1.5, damp=0.6)
    setup(s)
    T = {"Am": (0, 0, (0, 2, 4)), "F": (-2, -2, (-2, 0, 2)), "G": (-1, -1, (-1, 1, 3)), "E": (-3, -3, (-3, "-1#", 1)),
         "Dm": (3, 3, (3, 5, 7)), "Bb": ("1b", "-6b", ("1b", 3, 5))}
    intro, secA = "Am Am", "Am Am F G Am Am F E"
    secA2, secB, fin = "Am Am F G Am Am E Am", "Dm Dm Bb Bb Dm Dm E E", "Am Am F G F E"
    allb = bars_of(intro, secA, secA2, secB, fin)
    A16 = "7:3 6:1 7:2 9:2 | 8:3 7:1 4:4 | 5:2 7:2 9:3 8:1 | 8:4 6:2 3:2 | 7:3 6:1 7:2 11:2 | 10:3 9:1 8:2 7:2"
    A = M(s, A16 + " | 9:3 8:1 7:2 5:2 | 6#:6 r:2", 8)
    A2 = M(s, A16 + " | 8:3 7:1 6#:4 | 7:6 r:2", 8)
    F = M(s, " ".join(A16.split("|")[:4]) + " | 9:3 8:1 7:2 5:2 | 6#:6 r:2", 6)
    kob = dict(rasp=0.55, vib=0.5, attack=0.05)
    line(s, "kobyz", 2, A, 57, vel=0.8, **kob)
    line(s, "kobyz", 10, A2, 57, vel=0.8, **kob)
    line(s, "kobyz", 18, M(s, "3:8 5:4 4:4 1b:8 3:4 1b:4 3:8 5:4 7:4 6#:8 4:8", 8), 57, vel=0.8, **kob)
    line(s, "kobyz", 26, F, 57, vel=0.8, **kob)
    line(s, "chip", 10, A2, 69, vel=0.4, bus="chip", wave="pulse12", a=0.003, d=0.08, s=0.5)
    arp(s, 0, tup(allb, T), "marimba", 57, shape=(0, 2, 1, 2, 3, 2, 1, 2), rate=0.5, vel=0.55,
        accent=(1, 0.6, 0.75, 0.6))
    strum(s, 0, prog(s, allb, T, 0), "x..x..x.x..x..x.", base=45, vel=0.7, bright=0.45)
    bassline(s, 0, prog(s, allb, T, 1), "R..R..R.R..R..F.", 33, "pluck", vel=0.85)
    mine = {"kick": "X.....X...X.....", "tom_lo": "...x.......x....", "clank": ["....x.......x..o", "....x......x...."],
            "rim": "....x.......x...", "hatc": "o.x.o.x.o.x.o.x."}
    drums(s, 0, 2, {"kick": "X.....X...X.....", "clank": "....x.......x..o"}, vel=0.8)
    for b0, n in ((2, 8), (10, 8), (18, 8), (26, 6)):
        drums(s, b0, n - 1, mine, vel=0.8)
        drums(s, b0 + n - 1, 1, dict(mine, **FILL), vel=0.8)
    return s


# ============================================================ biome 3 diirmen
def diirmen():
    s = Song("biome3_diirmen", 100, 6, 42, 62, "dorian", rt60=2.3)
    setup(s, arp=dict(send=0.45))
    T = {"Dm": (0, 0, (0, 2, 4)), "G": (-4, 3, (-4, -2, 0)), "A": (-3, 4, (-3, "-1#", 1)), "Bb": ("-2b", "5b", ("-2b", 0, 2)),
         "F": (-5, 2, (-5, -3, -1)), "Gm": (-4, 3, (-4, "-2b", 0))}
    secA = "Dm Dm G G Dm Dm A A Dm Dm G G Bb A Dm Dm"
    secB = "Bb Bb F F G G A A Bb Bb F F Gm A Dm Dm"
    secA2 = "Dm Dm G G Dm Dm A A"
    allb = bars_of("Dm Dm", secA, secB, secA2)
    A8 = "4:4 2:2 | 0:6 | 5:4 4:2 | 3:6 | 2:2 3:2 4:2 | 7:4 6:2 | 6#:4 4:2 | 4:6"
    A = M(s, A8 + " | 4:4 2:2 | 0:4 1:2 | 2:2 3:2 5:2 | 4:6 | 7:4 5b:2 | 4:2 1:2 -1#:2 | 0:6 | r:6", 16)
    B = M(s, "2:2 0:2 2:2 | 5b:4 4:2 | 4:2 2:2 -1:2 | 2:6 | 3:2 5:2 7:2 | 6:4 5:2 | 4:2 6#:2 8:2 | 4:6 | "
             "2:2 0:2 2:2 | 5b:4 6:2 | 4:4 3:2 | 2:6 | 3:2 5b:2 7:2 | 6#:4 4:2 | 7:6 | r:6", 16)
    kob = dict(rasp=0.7, vib=0.45, attack=0.09)
    line(s, "kobyz", 2, A, 62, vel=0.8, **kob)
    line(s, "musicbox", 18, B, 74, vel=0.7, ring=1.8, bus="lead2")
    line(s, "kobyz", 18, M(s, "2:12 0:12 3:12 6#:12 2:12 0:12 3:6 1:6 0:12", 16), 62, vel=0.55, bus="lead", **kob)
    line(s, "kobyz", 34, M(s, A8, 8), 62, vel=0.8, **kob)
    line(s, "chip", 34, A8, 74, vel=0.35, bus="chip", wave="tri", a=0.01, s=0.5)
    strum(s, 0, prog(s, allb, T, 0), "b.d.d.", base=50, vel=0.62, bright=0.5, t60=1.6)
    bassline(s, 0, prog(s, allb, T, 1), "R...F.", 38, "pluck", vel=0.75)
    arp(s, 2, [None] * 16 + [None] * 16 + tup(secA2.split(), T), "musicbox", 74, shape=(2, 1, 0, 1), rate=1.5,
        vel=0.35, ring=1.5)
    drums(s, 18, 24, {"dum": "X.....", "tek": "...o.o"}, vel=0.5)
    r = S.rng("mill")
    for b in range(0, 42, 2):
        y = S.creak(1.2 + 0.3 * r.random(), 0.5, 20 + 10 * r.random(), 55 + 20 * r.random(), seed=b % 5)
        s.add("fx", s.t(b, 0.2), y, -0.4 + 0.2 * r.random())
    s.config("fx", level=-15.0)
    return s


# ============================================================== biome 4 dala
def dala():
    s = Song("biome4_dala", 126, 8, 40, 69, "mixolydian", rt60=1.8)
    setup(s)
    T = {"A": (0, 0, (0, 2, 4)), "G": (-1, -1, (-1, 1, 3)), "D": (3, 3, (3, 5, 7)), "E": (4, 4, (4, "6#", 8)),
         "F#m": (-2, -2, (-2, 0, 2))}
    intro, secA = "A A", "A G D E A G D E"
    secA2, secB, secB2 = "A G D A F#m D E A", "F#m D A E F#m D G E", "D A G D E E"
    allb = bars_of(intro, secA, secA2, secB, secB2, secA2)
    A13 = "4:1.5 4:0.5 7:2 9:1 8:1 7:2 | 6:2 8:1 7:1 6:2 3:2 | 5:3 4:1 3:2 5:2"
    A = M(s, A13 + " | 4:6 1:1 2:1 | 4:1.5 4:0.5 7:2 9:1 8:1 7:2 | 8:2 10:1 9:1 8:2 6:2 | 7:3 5:1 4:2 3:2 | "
                   "4:6 r:2", 8)
    A2 = M(s, A13 + " | 4:2 2:2 0:4 | 2:2 5:2 7:3 5:1 | 5:2 7:2 10:3 9:1 | 8:3 7:1 6#:2 4:2 | 7:6 r:2", 8)
    B = M(s, "9:4 8:2 7:2 | 5:6 7:2 | 4:4 2:2 4:2 | 1:6 r:2 | 9:4 8:2 7:2 | 5:4 7:2 10:2 | 8:4 10:2 8:2 | 8:6 r:2", 8)
    B2 = M(s, "7:3 5:1 7:2 10:2 | 9:4 11:4 | 10:3 8:1 6:4 | 7:4 5:4 | 6#:4 8:4 | 4:4 r:4", 6)
    syb = dict(attack=0.025, breath=0.35, vib=0.45)
    for b0, mel in ((2, A), (10, A2), (18, B), (26, B2), (32, A2)):
        line(s, "sybyzgy", b0, mel, 69, vel=0.8, **syb)
    for b0, mel in ((10, A2), (32, A2)):
        line(s, "chip", b0, mel, 81, vel=0.45, bus="chip", wave="pulse25", vib=0.12)
    arp(s, 30, [(4, "6#", 8), (4, "6#", 8)], "chip", 69, shape=(0, 1, 2, 3, 4, 5, 4, 3), rate=0.5, vel=0.4,
        bus="chip", wave="pulse12", d=0.05, s=0.3)
    gallop = "D.duD.duD.duD.du"
    strum(s, 0, prog(s, allb, T, 0), [gallop] * 18 + ["D...D.u.D...D.u."] * 8 + [gallop] * 14, base=45, vel=0.8,
          bright=0.62)
    bassline(s, 0, prog(s, allb, T, 1), ["R.rrR.rrF.ffR.rr"] * 18 + ["R-------F-------"] * 8 + ["R.rrR.rrF.ffR.rr"] * 14,
             33, "pluck", vel=0.85)
    pad(s, 18, tup(secB.split(), T), 1, 57, vel=0.35, bright=0.35)
    full = {"kick": "X..xX...X..xX...", "snare": "....X.......X...", "hatc": "x.x.x.x.x.x.x.x.", "hato": "..............o."}
    drums(s, 0, 2, {"kick": "X..xX...X..xX...", "hatc": "x.x.x.x.x.x.x.x."}, vel=0.7)
    drums(s, 1, 1, FILL, vel=0.75)
    for b0, n in ((2, 8), (10, 8), (32, 8)):
        drums(s, b0, n - 1, full, vel=0.8)
        drums(s, b0 + n - 1, 1, dict(full, **FILL), vel=0.8)
        drums(s, b0, 1, {"crash": "X..............."}, vel=0.7)
    drums(s, 18, 8, {"kick": "X.........x.....", "snare": "........X.......", "ride": "x.x.x.x.x.x.x.x."}, vel=0.7)
    drums(s, 26, 5, {"kick": "X..xX...X..xX...", "snare": "....X.......X...", "ride": "x.x.x.x.x.x.x.x."}, vel=0.75)
    drums(s, 31, 1, {"snare": "x.x.x.x.xxxxXXXX", "kick": "X.......X......."}, vel=0.75)
    s.add_cont(S.wind(s.nt / SR, 1.0, seed=7, whistle=0.3))
    return s


# =========================================================== biome 5 shatqal
def shatqal():
    s = Song("biome5_shatqal", 120, 8, 36, 59, "aeolian", rt60=2.4, damp=0.4)
    setup(s)
    T = {"Bm": (0, 0, (0, 2, 4)), "G": (-2, -2, (-2, 0, 2)), "A": (-1, -1, (-1, 1, 3)), "C": ("1b", "1b", ("1b", 3, 5)),
         "F#": (-3, -3, (-3, "-1#", 1)), "Em": (-4, -4, (-4, -2, 0))}
    intro, secA = "Bm Bm", "Bm G Bm A Bm G C F#"
    secB, turn = "Em Em Bm Bm C C F# F#", "F# F#"
    allb = bars_of(intro, secA, secA, secB, secA, turn)
    A7 = ("4:3 7:1 9:2 8:1 7:1 | 9:3 10:1 9:2 7:2 | 4:3 7:1 9:2 10:1 11:1 | 10:6 8:2 | 11:3 10:1 9:2 8:1 7:1 | "
          "9:2 7:2 5:2 7:2 | 8b:3 7:1 6:2 5:2")
    A = M(s, A7 + " | 4:6 6#:2", 8)
    A2 = M(s, A7 + " | 4:8", 8)
    kob = dict(rasp=0.55, vib=0.55, attack=0.06)
    line(s, "kobyz", 2, A, 59, vel=0.8, **kob)
    line(s, "kobyz", 10, A2, 59, vel=0.8, **kob)
    line(s, "kobyz", 26, A2, 59, vel=0.8, **kob)
    line(s, "chip", 26, A2, 71, vel=0.4, bus="chip", wave="pulse25", vib=0.1)
    howls = [(18, 7, [(0, -5), (0.15, 0), (0.6, 1), (1, -7)]), (20, 9, [(0, -4), (0.2, 0), (0.6, 1), (1, -5)]),
             (22, "8b", [(0, -5), (0.15, 0), (0.55, 2), (1, -7)]), (24, "6#", [(0, -3), (0.2, 0), (0.5, 1), (1, -12)])]
    for b0, d, bend in howls:
        y = S.kobyz(S.mtof(s.midi(d, 59)), 1.7 * s.bar, 0.85, vib=0.8, rasp=0.6, bend=bend, attack=0.2, seed=b0)
        s.add("lead", s.t(b0), y, 0.0)
    strum(s, 0, prog(s, allb, T, 0), "Dxxxxxxxdxxxxxxx", base=47, vel=0.6, bright=0.5)
    bassline(s, 0, prog(s, allb, T, 1), "r.r.r.r.r.r.r.f.", 35, "synth", vel=0.8)
    pad(s, 18, tup(secB.split(), T), 1, 47, vel=0.4, bright=0.3)
    toms = {"tom_lo": "X..x..x.X..x..x.", "tom_mid": "..x...x...x...x.", "kick": "X.......X......."}
    drums(s, 0, 2, toms, vel=0.75)
    drums(s, 2, 16, dict(toms, snare="............X...", hatc="x.x.x.x.x.x.x.x."), vel=0.8)
    drums(s, 18, 8, dict(toms, tom_hi="x...x...x...x...", snare="....x.......X..."), vel=0.85)
    drums(s, 18, 8, {"crash": ["X...............", "................"]}, vel=0.6)
    drums(s, 26, 10, dict(toms, snare="....X.......X...", hatc="x.x.x.x.x.x.x.x."), vel=0.85)
    drums(s, 35, 1, FILL, vel=0.8)
    s.add_cont(S.wind(s.nt / SR, 1.0, seed=8, whistle=0.6))
    return s


# =========================================================== biome 6 zhailau
def zhailau():
    s = Song("biome6_zhailau", 118, 8, 36, 67, "lydian", rt60=2.6, damp=0.3)
    setup(s, lead=dict(send=0.36))
    T = {"G": (0, 0, (0, 2, 4)), "A": (1, 1, (1, 3, 5)), "Em": (-2, -2, (-2, 0, 2)), "C": ("-4b", "-4b", ("-4b", -2, 0)),
         "D": (-3, -3, (-3, -1, 1)), "Bm": (-5, -5, (-5, -3, -1))}
    intro, secA = "G A", "G A G A Em C D D"
    secA2, secB = "G A G A Em C D G", "C D Bm Em C D Em D"
    allb = bars_of(intro, secA, secA2, secB, secA2, "G A")
    A14 = "4:2 7:2 9:3 8:1 | 8:4 5:2 3:2 | 4:2 7:2 9:2 11:2 | 10:6 9:1 8:1"
    A = M(s, A14 + " | 7:3 6:1 5:2 2:2 | 5:3 7:1 5:2 4:2 | 6:3 8:1 6:2 5:2 | 4:6 r:2", 8)
    A2 = M(s, A14 + " | 7:3 8:1 9:2 12:2 | 12:3 11:1 9:2 7:2 | 8:3 9:1 8:2 6:2 | 7:6 r:2", 8)
    B = M(s, "7:3 5:1 7:2 8:2 | 6:4 4:2 5:2 | 6:3 4:1 2:2 4:2 | 5:6 r:2 | 7:3 8:1 9:2 10b:2 | 8:4 6:2 8:2 | "
             "9:3 8:1 7:2 5:2 | 6:4 8:4", 8)
    syb = dict(attack=0.04, breath=0.55, vib=0.5)
    for b0, mel in ((2, A), (10, A2), (18, B), (26, A2)):
        line(s, "sybyzgy", b0, mel, 67, vel=0.8, **syb)
    for b0 in (10, 26):
        line(s, "chip", b0, A2, 79, vel=0.4, bus="chip", wave="tri", a=0.01, s=0.55)
    arp(s, 18, tup(secB.split(), T), "glock", 79, shape=(0, 1, 2, 3, 2, 1, 2, 3), rate=1.0, vel=0.4, ring=1.6,
        bus="bells")
    sparkles(s, 0, 36, [0, 2, 4, 7, 9, 11], 79, per_bar=(0, 2), vel=0.3)
    strum(s, 0, prog(s, allb, T, 0), "D.ud.udu", base=55, vel=0.55, bright=0.65)
    bassline(s, 0, prog(s, allb, T, 1), "R---F---", 43, "pluck", vel=0.75)
    airy = {"kick": "X.......X.......", "clap": "........X.......", "hato": "..x...x...x...x.", "shaker": "oxoxoxoxoxoxoxox"}
    drums(s, 2, 32, airy, vel=0.6)
    drums(s, 9, 1, FILL, vel=0.6)
    drums(s, 25, 1, FILL, vel=0.6)
    s.add_cont(S.wind(s.nt / SR, 1.0, seed=9, whistle=0.15))
    return s


# ============================================================= biome 7 saray
def saray():
    s = Song("biome7_saray", 100, 8, 32, 54, "aeolian", rt60=3.8, damp=0.25, predelay=0.04)
    setup(s, lead=dict(send=0.38), lead2=dict(send=0.5), arp=dict(send=0.5))
    T = {"F#m": (0, 0, (0, 2, 4)), "D": (-2, -2, (-2, 0, 2)), "Bm": (-4, -4, (-4, -2, 0)),
         "C#": (-3, -3, (-3, "-1#", 1)), "G": ("1b", "-6b", ("1b", 3, 5)), "A": (2, 2, (2, 4, 6))}
    intro, secA = "F#m F#m", "F#m D Bm C# F#m D G C#"
    secA2, secB, fin = "F#m D Bm C# F#m A G C#", "Bm C# F#m D Bm G C# C#", "F#m D Bm C# G C#"
    allb = bars_of(intro, secA, secA2, secB, fin)
    A = M(s, "4:4 5:2 4:2 | 2:6 0:2 | 3:3 4:1 5:4 | 4:4 6#:4 | 7:4 6:2 4:2 | 5:4 7:2 9:2 | 8b:6 7:2 | 6#:6 4:2", 8)
    A2 = M(s, "9:4 8:2 7:2 | 7:6 5:2 | 5:3 6:1 7:4 | 8:4 6#:4 | 11:4 10:2 9:2 | 9:4 8:2 6:2 | 8b:4 7:2 5:2 | 4:8", 8)
    B = M(s, "5:2 4:2 3:4 | -1#:2 1:2 4:4 | 2:2 4:2 7:4 | 7:2 6:2 5:4 | 3:2 5:2 7:4 | 8b:2 7:2 5:4 | "
             "4:4 1:2 -1#:2 | 4:8", 8)
    F = M(s, " ".join(A.split("|")[:4]) + " | 8b:4 7:2 5:2 | 4:4 6#:4", 6)
    kob = dict(rasp=0.5, vib=0.5, attack=0.1)
    line(s, "kobyz", 2, A, 54, vel=0.8, **kob)
    line(s, "kobyz", 10, A2, 54, vel=0.8, **kob)
    line(s, "musicbox", 18, B, 78, vel=0.75, ring=2.0, bus="lead2")
    line(s, "kobyz", 18, M(s, "3:8 4:8 2:8 0:8 5:8 1b:8 -1#:8 1:8", 8), 54, vel=0.55, bus="lead", **kob)
    line(s, "kobyz", 26, F, 54, vel=0.8, **kob)
    arp(s, 0, tup(bars_of(intro, secA, secA2), T) + [None] * 8 + tup(fin.split(), T), "musicbox", 66,
        shape=(0, 1, 2, 3, 4, 3, 2, 1), rate=1.0, vel=0.45, ring=1.6)
    pad(s, 0, tup(bars_of(intro, secA, secA2), T), 1, 54, vel=0.4, kind="choir", vowel="u", bus="choir")
    pad(s, 18, tup(secB.split(), T), 1, 66, vel=0.45, kind="choir", vowel="a", bus="choir")
    pad(s, 26, tup(fin.split(), T), 1, 54, vel=0.4, kind="choir", vowel="u", bus="choir")
    bassline(s, 0, prog(s, allb, T, 1), "R-------", 42, "synth", vel=0.7)
    drums(s, 2, 30, {"timp": "X.......", "tom_lo": "....x..."}, vel=0.6)
    drums(s, 18, 8, {"kick": "X.......X.......", "rim": "....x.......x..."}, vel=0.5)
    return s


# ================================================================ passage
def passage():
    s = Song("passage", 84, 6, 32, 65, "ionian", rt60=2.6)
    setup(s)
    T = {"F": (0, 0, (0, 2, 4)), "C": (-3, -3, (-3, -1, 1)), "Dm": (-2, -2, (-2, 0, 2)), "Bb": (-4, -4, (-4, -2, 0)),
         "Gm": (-6, 1, (-6, -4, -2))}
    intro, secA = "F F", "F C Dm Bb F C Bb C"
    secA2, secB, fin = "F C Dm Bb Gm C F F", "Dm Bb F C Dm Bb Gm C", "F C Dm Bb Gm C"
    allb = bars_of(intro, secA, secA2, secB, fin)
    A14 = "2:2 4:2 7:2 | 6:4 5:1 4:1 | 5:4 7:2 | 7:3 5:1 3:2"
    A = M(s, A14 + " | 2:2 4:2 7:2 | 8:4 7:1 6:1 | 5:3 4:1 3:2 | 4:6", 8)
    A2 = M(s, A14 + " | 3:2 5:2 8:2 | 8:3 7:1 6:2 | 7:6 | r:6", 8)
    Bd = M(s, "5:2 4:1 2:3 | 3:2 5:1 7:3 | 6:2 7:1 4:3 | 4:3 1:3 | 5:2 6:1 7:3 | 8:2 7:1 5:3 | 3:2 4:1 5:3 | 4:6", 8)
    F = M(s, A14 + " | 3:2 5:2 8:2 | 6:4 4:2", 6)
    syb = dict(attack=0.07, breath=0.6, vib=0.45)
    line(s, "sybyzgy", 2, A, 65, vel=0.75, **syb)
    line(s, "sybyzgy", 10, A2, 65, vel=0.75, **syb)
    line(s, "sybyzgy", 18, M(s, "7:12 4:12 5:12 3:6 6:6", 8), 65, vel=0.5, bus="lead2", **syb)
    line(s, "sybyzgy", 26, F, 65, vel=0.75, **syb)
    dombra(s, 18, Bd, " ".join(str(T[n][0]) for n in secB.split()), "D.ud.u", vel=0.6, base=65, dbase=53)
    strum(s, 0, prog(s, bars_of(intro, secA, secA2), T, 0), "b.t.t.", base=53, vel=0.55, bright=0.55, t60=2.4)
    strum(s, 26, prog(s, fin.split(), T, 0), "b.t.t.", base=53, vel=0.55, bright=0.55, t60=2.4)
    line(s, "hum", 0, M(s, "0:12 0:48 0:48", 18), 41, vel=0.5, bus="hum")
    line(s, "hum", 26, M(s, "0:36", 6), 41, vel=0.5, bus="hum")
    arp(s, 18, tup(secB.split(), T), "celesta", 77, shape=(0, 1, 2, 1, 2, 1), rate=1.0, vel=0.4, ring=1.3)
    pad(s, 0, tup(allb, T), 1, 53, vel=0.3, bright=0.3)
    bassline(s, 0, prog(s, allb, T, 1), "R.....", 41, "pluck", vel=0.6)
    return s


# ================================================================== boss
def boss():
    s = Song("boss", 160, 8, 38, 64, "aeolian", rt60=1.3, damp=0.6)
    setup(s, dombra=dict(body=True, drive=6.0, send=0.08, width=0.3, level=-3.5), bass=dict(level=-5.5),
          lead2=dict(level=-3.0))
    T = {"Em": (0, 0, (0, 2, 4)), "C": (5, -2, (-2, 0, 2)), "D": (6, -1, (-1, 1, 3)), "B": (4, -3, (-3, "-1#", 1)),
         "Am": (3, 3, (3, 5, 7))}
    intro, secA = "Em Em", "Em Em C D Em Em C B"
    secA2, secB, turn = "Em D C B Em D C B", "Am Am Em Em C D B B", "C D B B"
    allb = bars_of(intro, secA, secA2, secB, secA2, turn)
    stab = "r:2 4:1 r:1 7:1 r:1 6:1 7:1 | r:2 4:1 r:1 9:1 r:1 8:1 7:1 | r:2 5:1 r:1 9:1 r:1 7:1 5:1"
    A = M(s, stab + " | 8:4 6:4 | " + stab + " | 6#:4 4:4", 8)
    L = M(s, "4:1.5 7:1.5 9:1 8:2 7:2 | 8:3 6:1 3:2 6:2 | 7:3 9:1 12:2 11:2 | 11:6 8:2 | 4:1.5 7:1.5 9:1 8:2 7:2 | "
             "8:2 10:2 13:3 12:1 | 11:2 10:2 9:2 7:2 | 6#:6 8:2", 8)
    B = M(s, "3:4 5:2 4:2 | 3:6 0:2 | 2:4 1:2 0:2 | 4:8 | 5:4 4:2 3:2 | 6:4 5:2 3:2 | 4:6 3:1 2:1 | 1:4 -1#:4", 8)
    kst = dict(rasp=0.6, vib=0.3, attack=0.02, release=0.12)
    line(s, "kobyz", 2, A, 64, vel=0.85, legato=0.85, **kst)
    line(s, "kobyz", 10, L, 64, vel=0.85, rasp=0.55, vib=0.5, attack=0.03)
    line(s, "sybyzgy", 18, B, 76, vel=0.85, attack=0.02, breath=0.35)
    line(s, "kobyz", 26, L, 64, vel=0.85, rasp=0.55, vib=0.5, attack=0.03)
    line(s, "sybyzgy", 26, L, 76, vel=0.75, bus="lead2", attack=0.02, breath=0.3)
    line(s, "chip", 26, L, 76, vel=0.45, bus="chip", wave="pulse25")
    fills = [(0, 2), (34, 4)]
    for b0, n in fills:
        arp(s, b0, tup(allb[b0:b0 + n], T), "chip", 76, shape=(0, 1, 2, 3, 4, 5, 4, 3), rate=0.5, vel=0.45,
            bus="chip", wave="pulse12", d=0.04, s=0.3)
    riffA, riffL = "D.xxD.xxD.xxDxDx", "Dxx.Dxx.D.D.Dxxx"
    pats = (["D.......D.......", "D...D...D.D.DDDD"] + [riffA] * 8 + [riffL] * 8 + ["D.......D...x.x."] * 8
            + ["DxxxDxxxDxxxDxDx"] * 8 + ["D.......D.......", "D.......D.......", "D.D.D.D.D.D.D.D.", "DDDDDDDDDDDDD..."])
    strum(s, 0, prog(s, allb, T, 0), pats, base=40, voicing=(0, 7, 12), vel=0.85, bright=0.7, spread=0.006)
    bpat = ["R.......R.......", "R...R...R.R.RRRR"] + ["r.r.r.r.r.r.r.O."] * 16 + ["R-------r.r.R---"] * 8 \
        + ["rrrrrrrrrrrrrrrr"] * 8 + ["R-------R-------"] * 4
    bassline(s, 0, prog(s, allb, T, 1), bpat, 40, "growl", vel=0.85)
    rock = {"kick2": "X.x.X.x.X.x.X.x.", "snare": "....X.......X...", "hatc": "x.x.x.x.x.x.x.x."}
    drums(s, 0, 1, {"kick": "X.......X.......", "crash": "X..............."}, vel=0.85)
    drums(s, 1, 1, {"snare": "x.x.x.x.xxxxXXXX", "kick": "X...X...X...X..."}, vel=0.8)
    for b0 in (2, 10):
        drums(s, b0, 7, rock, vel=0.85)
        drums(s, b0 + 7, 1, dict(rock, **FILL), vel=0.85)
        drums(s, b0, 8, {"crash": ["X...............", "", "", "", "X...............", "", "", ""]}, vel=0.7)
    drums(s, 18, 8, {"kick": "X.........x.....", "snare": "........X.......", "ride": "x.x.x.x.x.x.x.x."}, vel=0.8)
    drums(s, 26, 8, {"kick2": "xxxxxxxxxxxxxxxx", "kick": "X.......X.......", "snare": "....X.......X...",
                     "hatc": "x.x.x.x.x.x.x.x.", "crash": ["X...............", ""]}, vel=0.85)
    drums(s, 34, 3, {"kick": "X.......X.......", "crash": "X.......X......."}, vel=0.8)
    drums(s, 37, 1, {"tom_hi": "x.x.x.x.........", "tom_mid": "........x.x.....", "tom_lo": "............XxXx",
                     "kick": "X...X...X...X..."}, vel=0.85)
    return s


# ============================================================= final boss
def boss_final():
    s = Song("boss_final", 150, 8, 56, 60, "harmonic", rt60=2.0)
    setup(s, dombra=dict(body=True, drive=6.5, send=0.08, width=0.3, level=-3.5), lead2=dict(level=-3.0),
          choir=dict(level=-8.0))
    T = {"Cm": (0, 0, (0, 2, 4)), "Ab": (-2, -2, (-2, 0, 2)), "G": (-3, -3, (-3, -1, 1)), "Fm": (-4, -4, (-4, -2, 0))}
    W = M(s, "0:2 2:2 4:3 5:1 | 4:4 3:2 2:2 | 3:2 5:2 7:3 6:1 | 6:6 4:2 | 7:2 6:1 7:1 4:4 | 5:2 4:1 3:1 7:4 | "
             "9:3 8:1 7:2 5:2 | 6:4 8:2 6:2", 8)
    W2 = M(s, "3:3 5:1 7:4 | 7:2 5:2 3:4 | 4:3 7:1 9:4 | 8:2 7:2 4:4 | 5:3 7:1 9:2 10:2 | 10:4 9:2 8:2 | "
              "8:3 9:1 8:2 6:2 | 4:8", 8)
    cW, cW2, tr = "Cm Cm Ab G Cm Fm Ab G", "Fm Fm Cm Cm Ab Fm G G", "Ab G"
    sec = bars_of(cW, cW2, tr)
    allb = bars_of("Cm Cm") + sec * 3
    kob = dict(rasp=0.65, vib=0.55, attack=0.05)
    # ---- I (bars 2-19): dread
    line(s, "kobyz", 2, W, 60, vel=0.6, **kob)
    line(s, "kobyz", 10, W2, 60, vel=0.6, **kob)
    arp(s, 0, tup(allb[:20], T), "musicbox", 72, shape=(0, 1, 2, 3, 2, 1, 2, 1), rate=1.0, vel=0.35, ring=1.4)
    pad(s, 0, tup(allb[:20], T), 1, 48, vel=0.3, kind="choir", vowel="o", bus="choir")
    bassline(s, 0, prog(s, allb[:20], T, 1), "R-------", 36, "synth", vel=0.6)
    drums(s, 0, 18, {"timp": "X.......", "tom_lo": "......x.", "snare": "....X..."}, vel=0.5)
    drums(s, 18, 2, dict(FILL, timp="X.......X......."), vel=0.7)
    # ---- II (bars 20-37): the hunt
    line(s, "kobyz", 20, W, 60, vel=0.85, **kob)
    line(s, "kobyz", 28, W2, 72, vel=0.85, **kob)
    strum(s, 20, prog(s, allb[20:38], T, 0), ["D.xxD.xxD.xxD.xx"] * 16 + ["D.D.D.D.D.D.D.D.", "DDDDDDDDDDDD...."],
          base=48, voicing=(0, 7, 12), vel=0.85, bright=0.7, spread=0.006)
    bassline(s, 20, prog(s, allb[20:38], T, 1), "r.r.r.r.r.r.r.r.", 36, "growl", vel=0.85)
    pad(s, 20, tup(allb[20:38], T), 1, 48, vel=0.35, kind="choir", vowel="o", bus="choir")
    hunt = {"kick": "X..x..x.X..x....", "snare": "....X.......X...", "hatc": "x.x.x.x.x.x.x.x."}
    drums(s, 20, 16, hunt, vel=0.85)
    drums(s, 20, 16, {"crash": ["X...............", "", "", ""]}, vel=0.7)
    drums(s, 36, 2, dict(hunt, **FILL), vel=0.85)
    arp(s, 36, tup(allb[36:38], T), "chip", 72, shape=(0, 1, 2, 3, 4, 5, 4, 3), rate=0.5, vel=0.45, bus="chip",
        wave="pulse12", d=0.04, s=0.3)
    # ---- III (bars 38-55): full fury
    line(s, "kobyz", 38, W, 72, vel=1.0, **kob)
    line(s, "sybyzgy", 38, W, 72, vel=0.8, bus="lead2", attack=0.02, breath=0.3)
    line(s, "kobyz", 46, W2, 72, vel=1.0, **kob)
    line(s, "sybyzgy", 46, W2, 72, vel=0.8, bus="lead2", attack=0.02, breath=0.3)
    strum(s, 38, prog(s, allb[38:56], T, 0), ["DxxxDxxxDxxxDxDx"] * 16 + ["D.D.D.D.D.D.D.D.", "DDDDDDDDDDDD...."],
          base=48, voicing=(0, 7, 12), vel=0.9, bright=0.72, spread=0.006)
    bassline(s, 38, prog(s, allb[38:56], T, 1), "rrrrrrrrrrrrrrrr", 36, "growl", vel=0.85)
    pad(s, 38, tup(allb[38:56], T), 1, 60, vel=0.5, kind="choir", vowel="a", bus="choir")
    fury = {"kick2": "xxxxxxxxxxxxxxxx", "kick": "X.......X.......", "snare": "....X.......X...",
            "hatc": "x.x.x.x.x.x.x.x.", "crash": ["X...............", ""]}
    drums(s, 38, 16, fury, vel=1.0)
    drums(s, 54, 2, dict(FILL, kick2="xxxxxxxxxxxxxxxx"), vel=1.0)
    return s


# ================================================================ victory
def victory():
    s = Song("victory", 132, 8, 33, 62, "ionian", tail=4.0, loop=False, rt60=2.0)
    setup(s)
    T = {"D": (0, 0, (0, 2, 4)), "G": (-4, 3, (-4, -2, 0)), "A": (-3, 4, (-3, -1, 1)), "Bm": (-2, -2, (-2, 0, 2)),
         "Em": (1, 1, (1, 3, 5))}
    fan, VAc, VBc = "D G A D", "D G A D D G A D", "Bm G D A Bm G Em A"
    allb = bars_of(fan, VAc, VBc, VAc, fan, "D")
    Fn = M(s, "-3:2 0:1 1:1 2:4 | 3:2 2:1 1:1 0:4 | 1:2 2:1 3:1 4:4 | 7:8", 4)
    VA = M(s, "2:1 4:1 7:1 4:1 2:1 4:1 7:2 | 5:1 4:1 3:1 2:1 3:2 5:2 | 6:1 5:1 4:1 3:1 2:2 1:2 | 2:2 0:2 -3:4 | "
              "2:1 4:1 7:1 4:1 2:1 4:1 7:2 | 8:1 7:1 5:1 3:1 5:2 7:2 | 6:2 4:2 5:1 6:1 8:2 | 7:6 r:2", 8)
    VB = M(s, "5:3 4:1 2:2 0:2 | 3:3 2:1 1:2 0:2 | 2:2 4:2 7:4 | 6:4 4:4 | 5:2 7:2 9:2 8:2 | 7:3 5:1 3:4 | "
              "1:2 3:2 5:2 8:2 | 6:6 r:2", 8)
    syb = dict(attack=0.02, breath=0.35, vib=0.4)
    line(s, "sybyzgy", 0, Fn, 74, vel=0.85, **syb)
    line(s, "kobyz", 0, Fn, 62, vel=0.7, bus="lead2", rasp=0.3, attack=0.04)
    line(s, "sybyzgy", 4, VA, 74, vel=0.85, **syb)
    line(s, "sybyzgy", 12, VB, 74, vel=0.85, **syb)
    line(s, "kobyz", 12, VB, 62, vel=0.65, bus="lead2", rasp=0.3, attack=0.04)
    line(s, "sybyzgy", 20, VA, 74, vel=0.85, **syb)
    line(s, "kobyz", 20, M(s, "2:8 3:8 1:8 2:8 2:8 3:8 4:8 2:6 r:2", 8), 62, vel=0.6, bus="lead2", rasp=0.3)
    line(s, "sybyzgy", 28, Fn, 74, vel=0.9, **syb)
    line(s, "kobyz", 28, Fn, 62, vel=0.7, bus="lead2", rasp=0.3, attack=0.04)
    for b0, mel in ((0, Fn), (20, VA), (28, Fn)):
        line(s, "chip", b0, mel, 86, vel=0.45, bus="chip", wave="pulse25")
    arp(s, 11, [(-3, -1, 1)], "chip", 74, shape=(0, 1, 2, 3, 4, 5, 4, 3), rate=0.5, vel=0.4, bus="chip",
        wave="pulse12", d=0.04, s=0.3)
    gal = "D.duD.duD.duD.du"
    strum(s, 0, prog(s, allb, T, 0), ["D.......D...D..."] * 4 + [gal] * 24 + ["D.......D...D..."] * 4 + ["D......."
                                                                                                       "........"],
          base=50, vel=0.85, bright=0.65)
    bassline(s, 0, prog(s, allb, T, 1), ["R-------R---R---"] * 4 + ["R.F.R.F."] * 24 + ["R-------R---R---"] * 4
             + ["R-------"], 38, "pluck", vel=0.85)
    pad(s, 0, tup(allb, T), 1, 62, vel=0.3, bright=0.45)
    dance = {"kick": "X...X...X...X...", "clap": "....X.......X...", "hatc": "x.x.x.x.x.x.x.x.", "jingle": "..x...x...x...x."}
    drums(s, 0, 4, {"timp": "X.......X...X...", "crash": "X..............."}, vel=0.8)
    for b0 in (4, 12, 20):
        drums(s, b0, 7, dance, vel=0.8)
        drums(s, b0 + 7, 1, dict(dance, **FILL), vel=0.8)
    drums(s, 28, 4, {"timp": "X.......X...X...", "crash": "X...............", "kick": "X...X...X...X..."}, vel=0.85)
    drums(s, 31, 1, {"timp": "X.......XxXxXXXX", "snare": "........xxxxXXXX"}, vel=0.85)
    drums(s, 32, 1, {"crash": "X...............", "timp": "X...............", "kick": "X..............."}, vel=0.95)
    return s


# ================================================================ cutscene
def cutscene():
    s = Song("cutscene", 66, 6, 26, 57, "aeolian", rt60=2.6)
    setup(s, lead=dict(send=0.38))
    T = {"Am": (0, 0, (0, 2, 4)), "F": (-2, -2, (-2, 0, 2)), "C": (2, 2, (2, 4, 6)), "G": (-1, -1, (-1, 1, 3)),
         "Dm": (-4, -4, (-4, -2, 0)), "E": (-3, -3, (-3, "-1#", 1)), "Em": (-3, -3, (-3, -1, 1))}
    intro, secA = "Am Am", "Am F C G Am F Dm E"
    secB, secA2 = "F G Em Am F G E E", "Am F C G Am F Dm Am"
    allb = bars_of(intro, secA, secB, secA2)
    A7 = "4:4 7:2 | 9:3 8:1 7:2 | 6:4 4:2 | 3:6 | 4:2 7:2 9:2 | 10:4 9:2 | 7:3 6:1 5:2"
    A = M(s, A7 + " | 4:4 6#:2", 8)
    A2 = M(s, A7 + " | 7:6", 8)
    B = M(s, "0:2 2:2 5:2 | 6:4 3:2 | 4:4 1:2 | 2:6 | 0:2 2:2 5:2 | 8:4 6:2 | 6#:4 4:2 | 4:6", 8)
    kob = dict(rasp=0.3, vib=0.5, attack=0.12)
    line(s, "kobyz", 2, A, 57, vel=0.75, **kob)
    line(s, "sybyzgy", 10, B, 69, vel=0.7, attack=0.08, breath=0.65)
    line(s, "kobyz", 18, A2, 57, vel=0.75, **kob)
    line(s, "celesta", 10, B, 81, vel=0.35, bus="chip", ring=1.2)
    pad(s, 0, tup(allb, T), 1, 57, vel=0.4, bright=0.25)
    strum(s, 0, prog(s, allb, T, 0), "b...t.", base=45, vel=0.45, bright=0.6, t60=2.8)
    bassline(s, 0, prog(s, allb, T, 1), "R-----", 33, "sub", vel=0.6)
    return s


TRACKS = {
    "menu": menu, "yurt": yurt, "biome1_bulak": bulak, "biome2_tuz": tuz, "biome3_diirmen": diirmen,
    "biome4_dala": dala, "biome5_shatqal": shatqal, "biome6_zhailau": zhailau, "biome7_saray": saray,
    "passage": passage, "boss": boss, "boss_final": boss_final, "victory": victory, "cutscene": cutscene,
}

DESCRIPTIONS = {
    "menu": "Title theme, D major 4/4 ~110 BPM: heroic-hopeful sybyzgy hook, strummed dombra, melancholic kobyz B part.",
    "yurt": "Home yurt hub, G major 6/8 ~85 BPM: cozy fingerpicked dombra, soft sybyzgy, brushes, hearth crackle.",
    "biome1_bulak": "Frozen springs / ice caves, E minor ~95 BPM: celesta ostinato, glockenspiel, kobyz lead, light percussion.",
    "biome2_tuz": "Salt mines, A minor ~110 BPM: marimba ostinato, palm-muted dombra, low toms and pick clanks, kobyz.",
    "biome3_diirmen": "Abandoned village & mill, D dorian 3/4 waltz ~100 BPM: kobyz lead, music box, mill creaks.",
    "biome4_dala": "Winter steppe & kurgans, A mixolydian ~126 BPM: galloping dombra, sybyzgy lead, full kit, wind.",
    "biome5_shatqal": "Wolf gorge, B minor ~120 BPM: driving toms, palm-muted dombra, kobyz melody and wolf howls.",
    "biome6_zhailau": "Cloud plateau of white mares, G lydian ~118 BPM: airy sybyzgy, glockenspiel sparkles, light kit.",
    "biome7_saray": "Ice palace, F# minor ~100 BPM: kobyz over choir pads, music-box arpeggios, timpani.",
    "passage": "Calm safe-zone interlude with Qydyr ata, F major 3/4: sybyzgy with throat-hum drone, dombra, celesta.",
    "boss": "Boss fight, E minor 160 BPM: overdriven dombra power chords, double-kick drums, growl bass, kobyz/sybyzgy.",
    "boss_final": "Final boss (Zhalmauyz kempir), C harmonic minor 150 BPM, 3 escalating sections: "
                  "0-32 s dread, 32-61 s hunt, 61-90 s fury.",
    "victory": "Nauryz finale, D major 132 BPM: fanfare (callback to the title hook) into a joyful dance. Does not loop.",
    "cutscene": "Soft storytelling underscore, A minor 3/4 ~66 BPM: kobyz and sybyzgy over strings, sparse dombra.",
}
