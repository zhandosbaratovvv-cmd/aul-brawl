"""Tiny sequencing framework: songs, buses (auto-balanced), loop wrapping and
performance helpers (dombra strums, melodic lines, bass, arps, drum kit)."""
import numpy as np

import synth as S
from synth import SR

MODES = {
    "ionian": [0, 2, 4, 5, 7, 9, 11],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "aeolian": [0, 2, 3, 5, 7, 8, 10],
    "harmonic": [0, 2, 3, 5, 7, 8, 11],
}

# default relative loudness of each bus (dB, gated LUFS) -> clean, lead-forward mix
LEVELS = {"lead": 0.0, "lead2": -2.5, "dombra": -4.0, "drums": -3.5, "bass": -5.0, "pad": -9.0, "choir": -9.0,
          "chip": -12.5, "bells": -8.0, "arp": -9.0, "fx": -13.0, "hum": -11.0, "amb": -17.0}


def parse_line(s):
    """'0:2 3:1 r:3 | 5b:6' -> [(deg_str|None, units), ...]  ('|' is decoration)."""
    out = []
    for tok in s.replace("|", " ").split():
        d, l = tok.split(":")
        out.append((None if d == "r" else d, float(l)))
    return out


def shift_line(s, k):
    """Transpose a melody string by k scale degrees (keeps accidentals)."""
    out = []
    for d, l in parse_line(s):
        if d is None:
            out.append("r:%g" % l)
        else:
            acc = "".join(ch for ch in d if ch in "#b")
            v = int(d.replace("#", "").replace("b", "")) + k
            out.append("%d%s:%g" % (v, acc, l))
    return " ".join(out)


class Song:
    def __init__(self, name, bpm, units_per_bar, bars, root, mode, unit_div=2, tail=6.0, loop=True, rt60=2.0,
                 damp=0.5, predelay=0.02, target=-16.0):
        """bpm counts quarter notes (or dotted quarters for 6/8 with unit_div=3);
        one unit = one beat / unit_div (an eighth note for both)."""
        self.name = name
        self.unit = 60.0 / bpm / unit_div
        self.upb = units_per_bar
        self.bar = self.unit * units_per_bar
        self.bars = bars
        self.L = self.bar * bars
        self.n = int(round(self.L * SR))
        self.nt = self.n + int(tail * SR)
        self.root = root
        self.mode = MODES[mode]
        self.loop = loop
        self.buses = {}
        self.bus_cfg = {}
        self.cont = np.zeros((2, self.nt), np.float32)
        self.rev = (rt60, predelay, damp)
        self.target = target

    # --------------------------------------------------------------- pitch
    def midi(self, deg, base=None):
        base = self.root if base is None else base
        d = str(deg)
        acc = d.count("#") - d.count("b")
        v = int(d.replace("#", "").replace("b", ""))
        o, i = divmod(v, len(self.mode))
        return base + 12 * o + self.mode[i] + acc

    def t(self, bar, unit=0.0):
        return bar * self.bar + unit * self.unit

    # ---------------------------------------------------------------- mixing
    def config(self, bus, **kw):
        c = self.bus_cfg.setdefault(bus, self._default(bus))
        c.update(kw)

    def _default(self, bus):
        return dict(level=LEVELS.get(bus, -6.0), gain=1.0, send=0.25, body=False, width=0.0, hp=0, lp=0, drive=0.0)

    def _bus(self, name):
        if name not in self.buses:
            self.buses[name] = np.zeros((2, self.nt), np.float32)
            self.bus_cfg.setdefault(name, self._default(name))
        return self.buses[name]

    def add(self, bus, t, sig, pan=0.0, gain=1.0):
        b = self._bus(bus)
        if self.loop:
            t = t % self.L
        i = max(int(round(t * SR)), 0)
        sig = np.asarray(sig)
        st = S.pan_st(sig, pan) if sig.ndim == 1 else sig
        m = min(st.shape[1], self.nt - i)
        if m <= 0:
            return
        b[:, i:i + m] += (gain * st[:, :m]).astype(np.float32)

    def add_cont(self, st, gain=1.0):
        m = min(st.shape[1], self.nt)
        self.cont[:, :m] += (gain * st[:, :m]).astype(np.float32)

    def process_buses(self):
        out = {}
        for name, b in self.buses.items():
            c = self.bus_cfg[name]
            x = b.astype(np.float64)
            if c["body"]:
                x = S.dombra_body(x)
            if c["drive"]:
                x = S.amp_sim(x, c["drive"])
            if c["hp"]:
                x = S.hp(x, c["hp"])
            if c["lp"]:
                x = S.lp(x, c["lp"])
            if c["width"]:
                d = int(0.011 * SR)
                x[1, d:] += c["width"] * x[0, :-d]
                x[0, d:] += c["width"] * 0.6 * x[1, :-d]
            if c["level"] is not None:
                l = S.lufs(x)
                if l > -70:
                    x *= 10 ** ((-20.0 + c["level"] - l) / 20)
            out[name] = x * c["gain"]
        return out

    def render(self):
        mix = np.zeros((2, self.nt))
        send = np.zeros((2, self.nt))
        for name, x in self.process_buses().items():
            mix += x
            send += x * self.bus_cfg[name]["send"]
        rt, pd, damp = self.rev
        mix += S.reverb(send, rt, pd, damp)
        cont = self.cont.astype(np.float64)
        if np.any(cont):
            l = S.lufs(cont)
            cont *= 10 ** ((-20.0 + LEVELS["amb"] - l) / 20) * self.bus_cfg.get("amb", {}).get("gain", 1.0)
        if self.loop:
            n = self.n
            out = mix[:, :n].copy()
            tl = self.nt - n
            out[:, :tl] += mix[:, n:]
            # continuous layers: equal-power crossfade of the tail into the head
            c = cont[:, :n].copy()
            th = np.linspace(0, np.pi / 2, tl)
            c[:, :tl] = cont[:, :tl] * np.sin(th) + cont[:, n:n + tl] * np.cos(th)
            out += c
            out = S.hp(np.concatenate([out[:, -SR:], out], axis=1), 25)[:, SR:]  # HP with wrapped warm-up
            return S.master(out, self.target, -1.0, wrap=True)
        out = mix + cont
        out = S.hp(out, 25)
        out = S.fade(out, 0.0, 2.0)
        return S.master(out, self.target, -1.0, wrap=False)


# ======================================================= performance helpers
def _timeline(line, start_units=0.0):
    tl, u = [], start_units
    for d, l in (parse_line(line) if isinstance(line, str) else line):
        tl.append((u, d, l))
        u += l
    return tl, u


def _at(tl, u):
    for (s, d, l) in tl:
        if s - 1e-6 <= u < s + l - 1e-6:
            return d
    return None


def render_note(inst, m, dur, vel, seed=0, **kw):
    f = S.mtof(m)
    if inst == "kobyz":
        return S.kobyz(f, dur, vel, seed=seed, **kw)
    if inst == "sybyzgy":
        return S.sybyzgy(f, dur, vel, seed=seed, **kw)
    if inst == "hum":
        return S.throat_hum(f, dur, vel, seed=seed)
    if inst == "chip":
        return S.chip(f, dur, vel, seed=seed, **kw)
    if inst in ("glock", "celesta", "marimba", "musicbox"):
        return S.mallet(f, kw.get("ring", 1.6), vel, inst, seed=seed)
    if inst == "bell":
        return S.bell(f, kw.get("ring", 3.0), vel, kw.get("glass", 0.6), seed=seed)
    if inst == "pluck":
        return S.dombra_note(m, max(dur, 0.15), vel, kw.get("bright", 0.6), kw.get("t60", 2.0), variant=seed % 4)
    if inst == "brass":
        return S.brass([f], dur, vel, kw.get("swell", 0.08), kw.get("bright", 0.6), seed=seed)
    raise ValueError(inst)


def line(song, inst, bar0, melody, base, vel=0.6, pan=0.0, bus="lead", legato=1.0, slide=True, unit0=0.0,
         **kw):
    """Monophonic line (lead / doubling / counter-melody)."""
    tl, _ = _timeline(melody)
    prev = None
    r = S.rng("line", song.name, inst, bar0, str(melody)[:40], bus)
    for (u, d, l) in tl:
        if d is None:
            prev = None
            continue
        m = song.midi(d, base)
        t = song.t(bar0, u + unit0)
        dur = l * song.unit * legato
        v = vel * (1 + r.normal(0, 0.04))
        extra = dict(kw)
        if inst == "kobyz":
            extra.setdefault("glide", (prev - m) if (slide and prev is not None and abs(prev - m) <= 7) else 0)
            t -= 0.02
        y = render_note(inst, m, dur, v, seed=int(r.integers(1e6)), **extra)
        song.add(bus, t, y, pan)
        prev = m


def arp(song, bar0, chords, inst, base, shape=(0, 1, 2, 3, 2, 1), rate=1.0, vel=0.5, bus="arp", bars_each=1,
        pan=0.0, dur_mult=1.0, accent=None, **kw):
    """Arpeggiate chords (tuples of degrees, one per `bars_each` bars; None = rest)."""
    r = S.rng("arp", song.name, bar0, inst, str(chords)[:40])
    for i, ch in enumerate(chords):
        if ch is None:
            continue
        ms = sorted(song.midi(d, base) for d in ch)
        ext = [m + 12 * o for o in range(4) for m in ms]
        u0 = i * bars_each * song.upb
        steps = int(round(bars_each * song.upb / rate))
        for k in range(steps):
            m = ext[shape[k % len(shape)]]
            v = vel * (1.0 if accent is None else accent[k % len(accent)]) * (1 + r.normal(0, 0.05))
            y = render_note(inst, m, rate * song.unit * dur_mult, v, seed=k % 5, **kw)
            song.add(bus, song.t(bar0, u0 + k * rate), y, pan + r.normal(0, 0.05))


def _strum_core(song, bar0, nb, pattern, notes_at, vel, bright, t60, bus, hum, spread, seedkey):
    """pattern chars per slot: D strong down, d soft down, u up-strum, t top string,
    b bottom string, x muted chuck (palm mute), '.' let ring, '-' damp (silence)."""
    r = S.rng("strum", song.name, bar0, seedkey)
    ev = {}
    for b in range(nb):
        pat = pattern[b % len(pattern)] if isinstance(pattern, list) else pattern
        slot = song.upb / len(pat)
        for k, c in enumerate(pat):
            if c == ".":
                continue
            u = b * song.upb + k * slot
            notes = notes_at(u)
            if notes is None:
                continue
            t = song.t(bar0, u) + r.normal(0, hum)
            v = vel * (1 + r.normal(0, 0.06))
            sp = spread * (0.7 + 0.6 * r.random())
            idx = [i for i, m in enumerate(notes) if m is not None]
            if not idx:
                continue
            if c == "-":
                for i in idx:
                    ev.setdefault(i, []).append((t, None, 0, 0, True))
                continue
            if c in "Dd":
                order, g = idx, (1.0 if c == "D" else 0.6)
            elif c == "u":
                order, g = idx[::-1], 0.5
            elif c == "t":
                order, g = idx[-1:], 0.8
            elif c == "b":
                order, g = idx[:1], 0.8
            elif c == "x":
                order, g = idx, 0.75
            else:
                raise ValueError(c)
            for j, i in enumerate(order):
                ev.setdefault(i, []).append((t + j * sp, notes[i], v * g * (1 - 0.06 * j),
                                             bright * (1.1 if c == "u" else 1.0), c == "x"))
    ns = max(ev) + 1 if ev else 1
    for s_, lst in ev.items():
        lst.sort(key=lambda e: e[0])
        pan = -0.25 + 0.5 * (s_ / max(ns - 1, 1))
        for i, (t, m, v, br, mute) in enumerate(lst):
            if m is None:
                continue
            nxt = lst[i + 1][0] if i + 1 < len(lst) else t + 2.5
            dur = min(max(nxt - t, 0.03), 2.5)
            y = S.dombra_note(m, dur, min(v, 1.0), min(br, 1.0), t60, variant=int(r.integers(0, 4)), mute=mute)
            song.add(bus, t, y, pan + r.normal(0, 0.03))


def dombra(song, bar0, melody, drone, pattern, vel=0.8, base=None, dbase=None, bright=0.6, t60=2.2,
           hum=0.006, bus="dombra", bars=None, spread=0.014):
    """Kuy-style: top string follows `melody`, bottom string plays `drone`
    (space-separated per-bar degrees) or 'p4'/'p5' (parallel 4ths/5ths)."""
    base = song.root if base is None else base
    dbase = base if dbase is None else dbase
    tl, total = _timeline(melody)
    nb = bars if bars is not None else int(np.ceil(total / song.upb - 1e-9))
    drones = drone if drone in ("p4", "p5") else drone.split()

    def notes_at(u):
        md = _at(tl, u)
        top = song.midi(md, base) if md is not None else None
        if drones in ("p4", "p5"):
            bot = (top - (5 if drones == "p4" else 7)) if top is not None else None
        else:
            dd = drones[int(u // song.upb) % len(drones)]
            bot = None if dd == "r" else song.midi(dd, dbase)
        return [bot, top]

    _strum_core(song, bar0, nb, pattern, notes_at, vel, bright, t60, bus, hum, spread, str(melody)[:30])


def strum(song, bar0, roots, pattern, base=None, voicing=(0, 7), vel=0.8, bright=0.6, t60=2.0, hum=0.005,
          bus="dombra", bars=None, spread=0.012):
    """Chordal strumming: `roots` is a timeline of chord-root degrees; each
    'string' sounds root + interval (semitones) from `voicing`."""
    base = song.root if base is None else base
    tl, total = _timeline(roots)
    nb = bars if bars is not None else int(np.ceil(total / song.upb - 1e-9))

    def notes_at(u):
        d = _at(tl, u)
        if d is None:
            return None
        m = song.midi(d, base)
        return [m + iv for iv in voicing]

    _strum_core(song, bar0, nb, pattern, notes_at, vel, bright, t60, bus, hum, spread, str(roots)[:30] + str(voicing))


BASS_IV = {"R": 0, "F": 7, "O": 12, "L": -12, "Q": 5, "T": 3, "M": 4, "S": 10}


def bassline(song, bar0, roots, pattern, base, kind="pluck", vel=0.8, bus="bass", bars=None, hum=0.003):
    """pattern: R root, F fifth, O octave, L low octave, Q fourth, T/M minor/major
    third, S flat seventh; lowercase = staccato; '-' tie; '.' rest."""
    tl, total = _timeline(roots)
    nb = bars if bars is not None else int(np.ceil(total / song.upb - 1e-9))
    r = S.rng("bass", song.name, bar0, str(roots)[:30], str(pattern)[:20])
    evs = []
    for b in range(nb):
        pat = pattern[b % len(pattern)] if isinstance(pattern, list) else pattern
        slot = song.upb / len(pat)
        for k, c in enumerate(pat):
            u = b * song.upb + k * slot
            if c == "-":
                continue
            if evs and evs[-1][2] is None:
                evs[-1][2] = u
            if c == ".":
                continue
            d = _at(tl, u)
            if d is None:
                continue
            m = song.midi(d, base) + BASS_IV[c.upper()]
            evs.append([u, m, None, c.islower(), slot])
    for i, (u, m, end, stac, slot) in enumerate(evs):
        end = end if end is not None else u + slot
        if i + 1 < len(evs):
            end = min(end, evs[i + 1][0])
        dur = (end - u) * song.unit
        if stac:
            dur = min(dur, 0.5 * slot * song.unit)
        y = S.bass_note(m, max(dur - 0.01, 0.05), vel * (1 + r.normal(0, 0.04)), kind, seed=i % 4)
        song.add(bus, song.t(bar0, u) + r.normal(0, hum), y, 0.0)


def pad(song, bar0, chords, bars_each, base, vel=0.45, bus="pad", kind="strings", pan_spread=0.5, **kw):
    """chords: list of degree tuples; each held bars_each bars (None = rest)."""
    for i, ch in enumerate(chords):
        if ch is None:
            continue
        ms = [song.midi(d, base) for d in ch]
        dur = bars_each * song.bar
        if kind == "strings":
            y = S.string_pad(ms, dur, vel, seed=i + bar0, **kw)
        else:
            y = S.choir_pad(ms, dur, vel, seed=i + bar0, **kw)
        song.add(bus, song.t(bar0 + i * bars_each), y * 0.7, -pan_spread / 2)
        song.add(bus, song.t(bar0 + i * bars_each), np.roll(y, int(0.013 * SR)) * 0.7, pan_spread / 2)


DEFAULT_PANS = {"hatc": 0.3, "hato": 0.3, "ride": 0.35, "crash": -0.3, "tom_hi": 0.25, "tom_mid": 0.0,
                "tom_lo": -0.2, "tom_floor": -0.3, "shaker": 0.4, "clank": 0.35, "jingle": -0.35, "tek": 0.2}


def drums(song, bar0, nbars, pats, vel=0.8, bus="drums", hum=0.003, pans=None):
    """pats: {kind: 'X..x..'} per bar or list of per-bar strings (X accent, x normal, o ghost)."""
    r = S.rng("drums", song.name, bar0, str(pats))
    pp = dict(DEFAULT_PANS)
    pp.update(pans or {})
    for b in range(nbars):
        for kind, p in pats.items():
            pat = p[b % len(p)] if isinstance(p, list) else p
            if not pat:
                continue
            slot = song.upb / len(pat)
            for k, c in enumerate(pat):
                if c == ".":
                    continue
                v = {"X": 1.0, "x": 0.72, "o": 0.4}[c] * vel * (1 + r.normal(0, 0.05))
                y = S.kit(kind, min(v, 1.0), int(r.integers(3)))
                song.add(bus, song.t(bar0 + b, k * slot) + r.normal(0, hum), y, pp.get(kind, 0.0) + r.normal(0, 0.03))


def jaw(song, bar0, nbars, pat, midi, vel=0.6, bus="arp", sweeps=None, pan=0.1):
    """Jaw-harp (шаңқобыз) rhythm; sweeps: list of (fc0, fc1) cycling per hit."""
    r = S.rng("jaw", song.name, bar0, pat)
    sweeps = sweeps or [(450, 1700), (1700, 700), (600, 2200), (900, 1300)]
    hit = 0
    slot = song.upb / len(pat)
    hits = [k for k, c in enumerate(pat) if c != "."]
    for b in range(nbars):
        for j, k in enumerate(hits):
            nxt = hits[j + 1] if j + 1 < len(hits) else len(pat) + hits[0]
            dur = (nxt - k) * slot * song.unit + 0.05
            f0, f1 = sweeps[hit % len(sweeps)]
            v = vel * (1.0 if pat[k] == "X" else 0.7) * (1 + r.normal(0, 0.05))
            y = S.jaw_harp(S.mtof(midi), dur, f0, f1, 0.08 + 0.08 * r.random(), v, seed=hit % 7)
            song.add(bus, song.t(bar0 + b, k * slot), y, pan)
            hit += 1
