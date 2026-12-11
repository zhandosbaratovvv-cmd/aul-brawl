"""A tiny music engine: oscillators, ADSR, instruments, drums, stems, FFT reverb/echo, seamless loop rendering."""
import math
import os
import subprocess
import numpy as np

SR = 32000
RNG = np.random.default_rng(1234)

NOTE_PC = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}


def midi(name):
    """'F#5' -> midi number."""
    pc = NOTE_PC[name[0]]
    i = 1
    while i < len(name) and name[i] in '#b':
        pc += 1 if name[i] == '#' else -1
        i += 1
    octv = int(name[i:])
    return 12 * (octv + 1) + pc


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# ------------------------------------------------------------------ oscillators
def _phase(freq, n, vib_rate=0.0, vib_depth=0.0, vib_delay=0.0, detune=0.0):
    t = np.arange(n) / SR
    f = freq * 2 ** (detune / 1200)
    if vib_depth:
        ramp = np.clip((t - vib_delay) / 0.3, 0, 1)
        f = f * 2 ** (vib_depth * ramp * np.sin(2 * np.pi * vib_rate * t) / 1200)
        ph = np.cumsum(f / SR)
    else:
        ph = t * f
    return ph, (f / SR if np.isscalar(f) else f / SR)


def _blep(t, dt):
    out = np.zeros_like(t)
    m = t < dt
    x = t[m] / (dt[m] if not np.isscalar(dt) else dt)
    out[m] = x + x - x * x - 1
    m2 = t > 1 - dt
    x2 = (t[m2] - 1) / (dt[m2] if not np.isscalar(dt) else dt)
    out[m2] = x2 * x2 + x2 + x2 + 1
    return out


def osc_square(freq, n, duty=0.5, **kw):
    ph, dt = _phase(freq, n, **kw)
    t = ph % 1.0
    if not np.isscalar(dt):
        dt = np.broadcast_to(dt, t.shape)
    y = np.where(t < duty, 1.0, -1.0)
    y += _blep(t, dt)
    y -= _blep((t - duty) % 1.0, dt)
    return y


def osc_saw(freq, n, **kw):
    ph, dt = _phase(freq, n, **kw)
    t = ph % 1.0
    if not np.isscalar(dt):
        dt = np.broadcast_to(dt, t.shape)
    return 2 * t - 1 - _blep(t, dt)


def osc_tri(freq, n, **kw):
    ph, _ = _phase(freq, n, **kw)
    t = ph % 1.0
    return 4 * np.abs(t - 0.5) - 1


def osc_sine(freq, n, **kw):
    ph, _ = _phase(freq, n, **kw)
    return np.sin(2 * np.pi * ph)


def adsr(n, a, d, s, r, gate_n):
    """Envelope of length n; key held for gate_n samples then released."""
    env = np.zeros(n)
    A, D, R = max(1, int(a * SR)), max(1, int(d * SR)), max(1, int(r * SR))
    g = min(gate_n, n)
    i = np.arange(g)
    seg = np.where(i < A, i / A, np.where(i < A + D, 1 - (1 - s) * (i - A) / D, s))
    env[:g] = seg
    lvl = seg[-1] if g > 0 else 0
    rl = min(R, n - g)
    if rl > 0:
        env[g:g + rl] = lvl * (1 - np.arange(rl) / R) ** 2
    return env


# ------------------------------------------------------------------ instruments
# Each instrument: fn(freq, dur_seconds, vel) -> mono np.array (includes release tail)
def inst_lead(freq, dur, vel):          # chip pulse lead
    n = int((dur + 0.15) * SR)
    y = osc_square(freq, n, duty=0.25, vib_rate=5.5, vib_depth=18, vib_delay=0.18) * 0.6
    y += osc_square(freq, n, duty=0.5, detune=6) * 0.25
    return y * adsr(n, 0.005, 0.12, 0.65, 0.12, int(dur * SR)) * vel


def inst_chip(freq, dur, vel):          # short chip arp note
    n = int((dur + 0.05) * SR)
    y = osc_square(freq, n, duty=0.125)
    return y * adsr(n, 0.002, 0.08, 0.3, 0.04, int(dur * SR)) * vel * 0.5


def inst_flute(freq, dur, vel):
    n = int((dur + 0.25) * SR)
    y = osc_sine(freq, n, vib_rate=5.0, vib_depth=14, vib_delay=0.25)
    y += 0.18 * osc_sine(freq * 2, n, vib_rate=5.0, vib_depth=14, vib_delay=0.25)
    y += 0.06 * osc_sine(freq * 3, n)
    noise = RNG.standard_normal(n)
    # breath: crude band-limited noise (moving average) shaped by the envelope
    k = 6
    noise = np.convolve(noise, np.ones(k) / k, mode='same')
    env = adsr(n, 0.06, 0.15, 0.85, 0.2, int(dur * SR))
    breath = noise * 0.05 * (0.4 + 0.6 * np.exp(-np.arange(n) / (0.08 * SR)))
    return (y * 0.55 + breath) * env * vel


def inst_bell(freq, dur, vel):          # FM glockenspiel / celesta
    n = int((min(dur, 1.0) + 1.6) * SR)
    t = np.arange(n) / SR
    idx = 2.2 * np.exp(-t * 7)
    mod = np.sin(2 * np.pi * freq * 3.5 * t) * idx
    y = np.sin(2 * np.pi * freq * t + mod)
    y += 0.25 * np.sin(2 * np.pi * freq * 2 * t) * np.exp(-t * 6)
    env = np.exp(-t * 2.6) * np.minimum(1, t / 0.002)
    return y * env * vel * 0.45


def inst_pluck(freq, dur, vel, bright=1.0):   # harp / pizzicato
    n = int((min(dur, 1.2) + 1.2) * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for k in range(1, 9):
        if freq * k > SR / 2.2:
            break
        y += (1.0 / k ** (1.3 - 0.4 * bright)) * np.sin(2 * np.pi * freq * k * t + k) * np.exp(-t * (2.2 + k * 1.6 / bright))
    env = np.minimum(1, t / 0.003)
    rel = int(dur * SR) + int(0.4 * SR)
    if rel < n:
        env[rel:] *= np.exp(-np.arange(n - rel) / (0.08 * SR))
    return y * env * vel * 0.45


def inst_pizz(freq, dur, vel):
    return inst_pluck(freq, min(dur, 0.25), vel, bright=0.6)


def inst_strings(freq, dur, vel, attack=0.25):
    n = int((dur + 0.5) * SR)
    y = osc_saw(freq, n, detune=-8, vib_rate=5.2, vib_depth=6) + osc_saw(freq, n, detune=7, vib_rate=4.7, vib_depth=6) + 0.6 * osc_saw(freq / 2, n, detune=2)
    return y * adsr(n, attack, 0.3, 0.85, 0.45, int(dur * SR)) * vel * 0.18


def inst_stacc(freq, dur, vel):          # staccato string ostinato
    n = int((min(dur, 0.3) + 0.12) * SR)
    y = osc_saw(freq, n, detune=-6) + osc_saw(freq, n, detune=6)
    return y * adsr(n, 0.008, 0.12, 0.35, 0.08, int(min(dur, 0.22) * SR)) * vel * 0.25


def inst_brass(freq, dur, vel):
    n = int((dur + 0.25) * SR)
    y = osc_saw(freq, n, vib_rate=5, vib_depth=10, vib_delay=0.3) + 0.5 * osc_square(freq, n, duty=0.5, detune=4)
    return y * adsr(n, 0.04, 0.2, 0.75, 0.2, int(dur * SR)) * vel * 0.3


def inst_organ(freq, dur, vel):
    n = int((dur + 0.2) * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for h, a in ((0.5, 0.6), (1, 1.0), (2, 0.5), (3, 0.25), (4, 0.2), (6, 0.08)):
        if freq * h < SR / 2.2:
            y += a * np.sin(2 * np.pi * freq * h * t)
    y *= 1 + 0.12 * np.sin(2 * np.pi * 5.8 * t)
    return y * adsr(n, 0.03, 0.1, 0.9, 0.15, int(dur * SR)) * vel * 0.18


def inst_bass(freq, dur, vel):           # round triangle bass with a little bite
    n = int((dur + 0.08) * SR)
    y = osc_tri(freq, n) + 0.25 * osc_square(freq, n, duty=0.5) * np.exp(-np.arange(n) / (0.05 * SR))
    return y * adsr(n, 0.004, 0.2, 0.75, 0.06, int(dur * SR)) * vel * 0.55


def inst_bass_saw(freq, dur, vel):       # driving boss bass
    n = int((dur + 0.05) * SR)
    y = osc_saw(freq, n) * 0.6 + osc_tri(freq / 2, n) * 0.6
    return y * adsr(n, 0.003, 0.1, 0.6, 0.04, int(dur * SR)) * vel * 0.45


INSTRUMENTS = {
    'lead': inst_lead, 'chip': inst_chip, 'flute': inst_flute, 'bell': inst_bell, 'pluck': inst_pluck, 'pizz': inst_pizz,
    'strings': inst_strings, 'stacc': inst_stacc, 'brass': inst_brass, 'organ': inst_organ, 'bass': inst_bass, 'bass_saw': inst_bass_saw,
}


# ------------------------------------------------------------------ drums
def _noise(n):
    return RNG.uniform(-1, 1, n)


def _hp(x, k=1):
    """crude high-pass: difference"""
    y = x.copy()
    for _ in range(k):
        y = np.diff(y, prepend=0)
    return y


def _lp(x, w):
    return np.convolve(x, np.ones(w) / w, mode='same')


def drum(kind, vel=1.0):
    if kind == 'kick':
        n = int(0.35 * SR)
        t = np.arange(n) / SR
        f = 45 + 110 * np.exp(-t * 28)
        y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)
        y += 0.3 * _lp(_noise(n), 3) * np.exp(-t * 120)
        return y * vel * 0.9
    if kind == 'snare':
        n = int(0.25 * SR)
        t = np.arange(n) / SR
        y = _hp(_noise(n)) * 0.5 * np.exp(-t * 18) + np.sin(2 * np.pi * 185 * t) * np.exp(-t * 25) * 0.5
        return y * vel * 0.55
    if kind == 'hat':
        n = int(0.06 * SR)
        t = np.arange(n) / SR
        return _lp(_hp(_noise(n), 1), 2) * np.exp(-t * 70) * vel * 0.13
    if kind == 'ohat':
        n = int(0.3 * SR)
        t = np.arange(n) / SR
        return _lp(_hp(_noise(n), 1), 2) * np.exp(-t * 11) * vel * 0.1
    if kind == 'shaker':
        n = int(0.09 * SR)
        t = np.arange(n) / SR
        env = np.minimum(1, t / 0.02) * np.exp(-t * 40)
        return _hp(_noise(n), 2) * env * vel * 0.1
    if kind == 'crash':
        n = int(1.8 * SR)
        t = np.arange(n) / SR
        y = _hp(_noise(n), 1) * np.exp(-t * 2.2)
        return y * vel * 0.18
    if kind in ('tom', 'tom_hi', 'timp'):
        base = {'tom': 110, 'tom_hi': 160, 'timp': 73}[kind]
        n = int((0.9 if kind == 'timp' else 0.4) * SR)
        t = np.arange(n) / SR
        f = base * (1 + 0.5 * np.exp(-t * 30))
        dec = 4 if kind == 'timp' else 10
        y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * dec) + 0.15 * _lp(_noise(n), 4) * np.exp(-t * 30)
        return y * vel * (0.8 if kind == 'timp' else 0.6)
    if kind == 'clap':
        n = int(0.2 * SR)
        t = np.arange(n) / SR
        env = np.exp(-t * 25) * (1 + 0.8 * (np.sin(2 * np.pi * 90 * t) > 0) * (t < 0.03))
        return _hp(_noise(n)) * env * vel * 0.35
    raise ValueError(kind)


# ------------------------------------------------------------------ chords
CHORD_Q = {'': (0, 4, 7), 'm': (0, 3, 7), '7': (0, 4, 7, 10), 'm7': (0, 3, 7, 10), 'maj7': (0, 4, 7, 11), 'sus2': (0, 2, 7),
           'sus4': (0, 5, 7), 'dim': (0, 3, 6), 'add9': (0, 4, 7, 14), 'madd9': (0, 3, 7, 14), '5': (0, 7)}


def parse_chord(sym):
    bass = None
    if '/' in sym:
        sym, b = sym.split('/')
        bass = NOTE_PC[b[0]] + (1 if '#' in b else -1 if 'b' in b[1:] else 0)
    root = NOTE_PC[sym[0]]
    i = 1
    while i < len(sym) and sym[i] in '#b':
        root += 1 if sym[i] == '#' else -1
        i += 1
    q = CHORD_Q[sym[i:]]
    pcs = [(root + x) % 12 for x in q]
    return root % 12, pcs, (bass if bass is not None else root) % 12


def voice(pcs, low=55, high=70):
    """Close voicing of pitch classes inside [low, high]."""
    notes = []
    for pc in pcs:
        n = low + ((pc - low) % 12)
        if n > high:
            n -= 12
        notes.append(n)
    return sorted(set(notes))


# ------------------------------------------------------------------ song
class Song:
    def __init__(self, bpm, bpb=4):
        self.bpm = bpm
        self.bpb = bpb
        self.spb = 60.0 / bpm                 # seconds per beat
        self.stems = {}                       # name -> list of (start_s, mono array)
        self.chords = []                      # (start_beat, dur_beats, symbol)
        self.bar = 0

    def beats(self, bars):
        return bars * self.bpb

    def add(self, stem, start_beat, y):
        self.stems.setdefault(stem, []).append((start_beat * self.spb, y))

    def note(self, stem, inst, start_beat, m, dur_beats, vel=0.8):
        y = INSTRUMENTS[inst](hz(m), dur_beats * self.spb, vel)
        self.add(stem, start_beat, y)

    def set_chords(self, bar0, syms, per=None):
        per = per or self.bpb
        for i, s in enumerate(syms):
            self.chords.append((bar0 * self.bpb + i * per, per, s))

    def chord_at(self, beat):
        for b, d, s in self.chords:
            if b <= beat < b + d:
                return parse_chord(s)
        return parse_chord('C')

    def melody(self, stem, inst, bar0, text, vel=0.8, transpose=0, humanize=0.0):
        beat = bar0 * self.bpb
        for tok in text.replace('|', ' ').split():
            n, d = tok.split(':')
            d = float(d)
            if n not in ('-', 'r'):
                for part in n.split('+'):
                    self.note(stem, inst, beat + (RNG.uniform(0, humanize) if humanize else 0), midi(part) + transpose, d * 0.95, vel)
            beat += d
        return beat

    def pad(self, stem, inst, bar0, bars, vel=0.5, low=55, high=69, per=None):
        per = per or self.bpb
        b = bar0 * self.bpb
        while b < (bar0 + bars) * self.bpb - 1e-6:
            _, pcs, _ = self.chord_at(b)
            for m in voice(pcs, low, high):
                self.note(stem, inst, b, m, per, vel)
            b += per

    def bassline(self, stem, inst, bar0, bars, pattern, vel=0.8, octave=2):
        """pattern: list of (beat_offset, dur, degree) where degree 0=bass note,1=root,5=fifth,8=octave"""
        for bar in range(bar0, bar0 + bars):
            for off, dur, deg in pattern:
                beat = bar * self.bpb + off
                root, pcs, bass = self.chord_at(beat)
                base = 12 * (octave + 1) + bass
                if deg == 0:
                    m = base
                elif deg == 1:
                    m = 12 * (octave + 1) + root
                elif deg == 5:
                    m = 12 * (octave + 1) + pcs[2 if len(pcs) > 2 else 1]
                    if m < base:
                        m += 12
                elif deg == 3:
                    m = 12 * (octave + 1) + pcs[1]
                    if m < base:
                        m += 12
                else:
                    m = base + 12
                self.note(stem, inst, beat, m, dur, vel)

    def arp(self, stem, inst, bar0, bars, step, order, vel=0.5, low=60, high=84):
        b = bar0 * self.bpb
        i = 0
        end = (bar0 + bars) * self.bpb
        while b < end - 1e-6:
            _, pcs, _ = self.chord_at(b)
            notes = voice(pcs, low, low + 12)
            notes = notes + [x + 12 for x in notes] + [x + 24 for x in notes]
            notes = [x for x in notes if x <= high]
            m = notes[order[i % len(order)] % len(notes)]
            self.note(stem, inst, b, m, step, vel)
            b += step
            i += 1

    def drums(self, stem, bar0, bars, patterns, vel=1.0, steps=16):
        """patterns: {'kick': 'x...x...', ...}; 'x' = full, 'o' = soft"""
        step = self.bpb / steps
        for bar in range(bar0, bar0 + bars):
            for kind, pat in patterns.items():
                for i, ch in enumerate(pat):
                    if ch in 'xo':
                        v = vel * (1.0 if ch == 'x' else 0.45) * RNG.uniform(0.9, 1.05)
                        self.add(stem, bar * self.bpb + i * step * steps / len(pat), drum(kind, v))

    # ------------------------------------------------------------- render
    def render(self, total_bars, mix, master_gain=0.9):
        L = int(total_bars * self.bpb * self.spb * SR)
        tail = int(5 * SR)
        out = np.zeros((L + tail, 2))
        for name, events in self.stems.items():
            cfg = mix.get(name, {})
            buf = np.zeros(L + tail)
            for start, y in events:
                i0 = int(start * SR)
                if i0 >= L + tail:
                    continue
                n = min(len(y), L + tail - i0)
                buf[i0:i0 + n] += y[:n]
            if cfg.get('lp'):
                buf = fft_filter(buf, lp=cfg['lp'])
            if cfg.get('hp'):
                buf = fft_filter(buf, hp=cfg['hp'])
            buf *= cfg.get('gain', 1.0)
            pan = cfg.get('pan', 0.0)
            st = np.stack([buf * math.sqrt((1 - pan) / 2) * 1.414, buf * math.sqrt((1 + pan) / 2) * 1.414], axis=1)
            if cfg.get('echo'):
                st = echo(st, cfg['echo'] * self.spb, cfg.get('echo_fb', 0.35), cfg.get('echo_mix', 0.3))
            if cfg.get('rev'):
                st = st + reverb(st, cfg.get('rev_time', 2.0), cfg.get('rev_lp', 6000)) * cfg['rev']
            out += st
        # wrap the tail onto the start for a seamless loop
        looped = out[:L].copy()
        looped[:tail] += out[L:L + tail]
        looped = np.tanh(looped * 1.1) / 1.1
        peak = np.max(np.abs(looped)) + 1e-9
        return looped / peak * master_gain


def fft_filter(x, lp=None, hp=None):
    n = len(x)
    N = 1 << (n - 1).bit_length()
    X = np.fft.rfft(x, N)
    f = np.fft.rfftfreq(N, 1 / SR)
    H = np.ones_like(f)
    if lp:
        H *= 1 / np.sqrt(1 + (f / lp) ** 4)
    if hp:
        H *= 1 / np.sqrt(1 + (hp / np.maximum(f, 1e-3)) ** 4)
    return np.fft.irfft(X * H, N)[:n]


_IR_CACHE = {}


def reverb(st, t60, lp):
    key = (t60, lp)
    if key not in _IR_CACHE:
        n = int(t60 * SR)
        t = np.arange(n) / SR
        rng = np.random.default_rng(int(t60 * 1000 + lp))
        irs = []
        for ch in range(2):
            ir = rng.standard_normal(n) * np.exp(-t * 6.9 / t60)
            ir = fft_filter(ir, lp=lp, hp=120)
            ir[:int(0.012 * SR)] = 0            # predelay
            irs.append(ir / np.sqrt(np.sum(ir ** 2)) * 0.5)
        _IR_CACHE[key] = irs
    irs = _IR_CACHE[key]
    out = np.zeros_like(st)
    n = st.shape[0]
    for ch in range(2):
        N = 1 << (n + len(irs[ch]) - 1).bit_length()
        y = np.fft.irfft(np.fft.rfft(st[:, ch], N) * np.fft.rfft(irs[ch], N), N)
        out[:, ch] = y[:n]
    return out


def echo(st, delay_s, fb, mix_):
    d = int(delay_s * SR)
    out = st.copy()
    wet = np.zeros_like(st)
    src = st.copy()
    g = 1.0
    for k in range(1, 7):
        g *= fb
        if d * k >= len(st):
            break
        # ping-pong
        if k % 2:
            wet[d * k:, 0] += src[:-d * k, 1] * g
            wet[d * k:, 1] += src[:-d * k, 0] * g
        else:
            wet[d * k:] += src[:-d * k] * g
    return out + wet * mix_


def write_ogg(path, data, sr=SR, quality=4):
    """data: float array (n,) or (n,2) in [-1,1]; encoded with ffmpeg/libvorbis."""
    pcm = (np.clip(data, -1, 1) * 32767).astype('<i2')
    ch = 1 if pcm.ndim == 1 else pcm.shape[1]
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 's16le', '-ar', str(sr), '-ac', str(ch), '-i', '-',
           '-c:a', 'libvorbis', '-q:a', str(quality), path]
    subprocess.run(cmd, input=pcm.tobytes(), check=True)
