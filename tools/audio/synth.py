"""Instrument synthesis for «Наурыз: Жеті дәм».

All sound is generated from scratch with numpy/scipy (no samples).
Instruments: домбыра (Karplus-Strong), қобыз (bowed additive + noise + formants),
сыбызғы (breathy end-blown flute), шаңқобыз (jaw harp), frame drum / дауылпаз,
string pad, wind, crystal bells, drips, creaks, metal clanks.
"""
import functools
import os
import subprocess
import tempfile
import zlib

import numpy as np
from scipy import signal, ndimage
from scipy.io import wavfile

SR = 44100


# ----------------------------------------------------------------- utilities
def seed_of(*args):
    return zlib.crc32(repr(args).encode("utf-8")) & 0xFFFFFFFF


def rng(*args):
    return np.random.default_rng(seed_of(*args))


def mtof(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def tarr(n):
    return np.arange(n) / SR


def _sos(kind, f, order=2):
    f = np.clip(f, 10, SR / 2 * 0.95) if np.isscalar(f) else np.clip(f, 10, SR / 2 * 0.95)
    return signal.butter(order, f, kind, fs=SR, output="sos")


def lp(x, f, order=2):
    return signal.sosfilt(_sos("lowpass", f, order), x)


def hp(x, f, order=2):
    return signal.sosfilt(_sos("highpass", f, order), x)


def bp(x, lo, hi, order=2):
    return signal.sosfilt(_sos("bandpass", [lo, hi], order), x)


def reson(x, fc, q):
    """RBJ constant-peak bandpass (resonance) at fc with quality q."""
    w0 = 2 * np.pi * min(fc, SR * 0.45) / SR
    alpha = np.sin(w0) / (2 * q)
    b = np.array([alpha, 0, -alpha])
    a = np.array([1 + alpha, -2 * np.cos(w0), 1 - alpha])
    return signal.lfilter(b / a[0], a / a[0], x, axis=-1)


def peq(x, fc, q, gain_db):
    A = 10 ** (gain_db / 40)
    w0 = 2 * np.pi * fc / SR
    alpha = np.sin(w0) / (2 * q)
    b = np.array([1 + alpha * A, -2 * np.cos(w0), 1 - alpha * A])
    a = np.array([1 + alpha / A, -2 * np.cos(w0), 1 - alpha / A])
    return signal.lfilter(b / a[0], a / a[0], x, axis=-1)


def smooth_noise(n, rate_hz, r, order=2):
    """Slow random control signal, roughly in [-1, 1]."""
    x = r.standard_normal(n)
    y = lp(x, max(rate_hz, 0.05), order)
    s = np.std(y)
    return y / (s * 2.5 + 1e-12)


def fade(x, fin=0.002, fout=0.01):
    x = np.array(x, dtype=np.float64, copy=True)
    n = x.shape[-1]
    a = min(int(fin * SR), n // 2)
    b = min(int(fout * SR), n // 2)
    if a > 0:
        x[..., :a] *= np.linspace(0, 1, a) ** 2
    if b > 0:
        x[..., n - b:] *= np.linspace(1, 0, b) ** 2
    return x


def env_ar(n, a, r, curve=2.0):
    e = np.ones(n)
    na = min(int(a * SR), n)
    nr = min(int(r * SR), n - na)
    if na > 0:
        e[:na] = np.linspace(0, 1, na) ** (1 / curve)
    if nr > 0:
        e[n - nr:] *= np.linspace(1, 0, nr) ** curve
    return e


def expdec(n, t60):
    return 10 ** (-3 * tarr(n) / max(t60, 1e-4))


def pan_st(x, pan):
    """Constant-power pan, pan in [-1, 1]."""
    th = (pan + 1) * np.pi / 4
    return np.vstack([x * np.cos(th), x * np.sin(th)])


def normalize(x, peak=1.0):
    m = np.max(np.abs(x))
    return x if m < 1e-12 else x * (peak / m)


# ------------------------------------------------------ Karplus-Strong string
def ks_raw(freq, n, bright=0.5, pick=0.15, t60=2.5, vel=0.8, seed=0):
    """Extended Karplus-Strong with 3-tap loss filter, fractional delay and
    pick-position comb on the excitation. Vectorised in blocks of one period."""
    P = SR / freq
    N = int(np.floor(P - 1.0))
    frac = P - 1.0 - N
    a = 0.25 * (1.0 - bright)
    taps = np.convolve([a, 1 - 2 * a, a], [1 - frac, frac])
    taps = taps * 10 ** (-3.0 / (t60 * freq))
    r = rng("ks", round(freq, 3), seed)
    L = max(int(P), 2)
    # initial string shape: triangle peaked at the pick point + some noise
    d = max(1, int(round(pick * P)))
    tri = np.concatenate([np.linspace(0, 1, d, endpoint=False), np.linspace(1, 0, L - d)])[:L]
    nz = r.uniform(-1, 1, L)
    nz = lp(nz, min(freq * (6 + 24 * vel * bright), SR * 0.45), 1)
    exc = 0.8 * tri + 0.35 * nz * (0.4 + vel)
    # convert displacement to velocity-ish excitation and soften by velocity
    exc = lp(exc, min(freq * (4 + 40 * vel * bright), SR * 0.45), 1)
    exc -= exc.mean()
    x = np.zeros(n)
    x[:min(L, n)] = exc[:n]
    off = N + 3
    y = np.zeros(off + n)
    s = 0
    t0, t1, t2, t3 = taps
    while s < n:
        e = min(s + N, n)
        m = e - s
        i = off + s
        y[i:i + m] = (x[s:e] + t0 * y[i - N:i - N + m] + t1 * y[i - N - 1:i - N - 1 + m]
                      + t2 * y[i - N - 2:i - N - 2 + m] + t3 * y[i - N - 3:i - N - 3 + m])
        s = e
    return y[off:]


@functools.lru_cache(maxsize=6000)
def _dombra_cached(midi_c, velq, brightq, t60q, variant, length):
    freq = mtof(midi_c / 100.0)
    vel = velq / 20.0
    bright = brightq / 20.0
    t60 = t60q / 10.0
    n = int(length * SR)
    pick = 0.10 + 0.05 * (variant % 3)
    main = ks_raw(freq, n, bright, pick, t60, vel, seed=variant)
    # second polarisation, slightly detuned -> gentle beating
    det = ks_raw(freq * 2 ** (2.5 / 1200), n, bright * 0.8, pick * 1.3, t60 * 1.15, vel, seed=variant + 17)
    y = main + 0.35 * det
    # pick click (nail/plectrum on gut string)
    r = rng("pick", variant)
    cl = int(0.004 * SR)
    click = hp(r.standard_normal(cl), 2500) * np.linspace(1, 0, cl) ** 3
    y[:cl] += click * 0.12 * vel
    y = hp(y, 60)
    y = normalize(y, 1.0)
    y.setflags(write=False)
    return y


def dombra_note(midi, dur, vel=0.8, bright=0.55, t60=2.2, variant=0, mute=False):
    """Single dombra string pluck. Body resonance is applied on the bus."""
    length = 2.6
    base = _dombra_cached(int(round(midi * 100)), int(round(vel * 20)), int(round(bright * 20)),
                          int(round(t60 * 10)), variant % 4, length)
    if mute:
        dur = min(dur, 0.06)
    n = min(int((dur + 0.03) * SR), len(base))
    y = base[:n].copy() * (0.25 + 0.75 * vel)
    rel = int(0.03 * SR) if not mute else int(0.03 * SR)
    rel = min(rel, n)
    y[n - rel:] *= np.linspace(1, 0, rel) ** 2
    return y


DOMBRA_BODY = [(185, 4.0, 0.9), (290, 5.0, 0.7), (520, 3.0, 0.45), (1100, 3.0, 0.3), (2600, 2.5, 0.18)]


def dombra_body(x):
    """Wooden body: parallel resonances plus a dry path. Works on (2, n) arrays."""
    y = 0.55 * x
    for fc, q, g in DOMBRA_BODY:
        y = y + g * reson(x, fc, q)
    y = peq(y, 3500, 0.8, -2.0)
    return y


# --------------------------------------------------------------------- қобыз
def _contour(n, keys):
    """keys: list of (time_fraction, semitones) -> per-sample semitone offsets."""
    if not keys:
        return np.zeros(n)
    xs = np.array([k[0] for k in keys]) * n
    ys = np.array([k[1] for k in keys], dtype=float)
    return np.interp(np.arange(n), xs, ys)


def kobyz(freq, dur, vel=0.7, vib=0.6, rasp=0.5, glide=0.0, glide_t=0.07, bend=None,
          attack=0.12, release=0.25, seed=0, bright=0.6):
    """Bowed horsehair string: additive saw-like partials with per-partial
    jitter (raspiness), pitch-synchronous bow noise and vocal formants."""
    n = int((dur + release) * SR)
    t = tarr(n)
    r = rng("kobyz", round(freq, 2), round(dur, 3), seed)
    semi = glide * np.exp(-t / glide_t) if glide else np.zeros(n)
    if bend:
        semi = semi + _contour(n, bend)
    ramp = np.clip((t - 0.18) / 0.5, 0, 1)
    vrate = 5.0 + 0.6 * r.random()
    vibr = 0.22 * vib * ramp * np.sin(2 * np.pi * vrate * t + r.random() * 6)
    drift = 0.07 * smooth_noise(n, 1.5, r)
    f = freq * 2 ** ((semi + vibr + drift) / 12)
    ph = 2 * np.pi * np.cumsum(f) / SR
    K = int(min(40, 14000 / freq))
    y = np.zeros(n)
    tilt = 0.9 + 0.5 * (1 - bright)
    for k in range(1, K + 1):
        jit = 1 + rasp * 0.6 * smooth_noise(n, 25 + 4 * k % 30, r)
        amp = (1.0 / k ** tilt) * jit
        y += amp * np.sin(k * ph + r.random() * 6.283)
    # bow noise, pulsed with each period
    nz = r.standard_normal(n) * (0.5 + 0.5 * np.cos(ph)) ** 2
    nz = bp(nz, 1200, 7000)
    y = y / 3 + rasp * 0.5 * nz
    # formants (hollow leather-covered bowl)
    out = 0.35 * lp(y, 3000)
    for fc, q, g in [(480, 3, 1.0), (1050, 4, 0.8), (1900, 5, 0.55), (2900, 6, 0.35)]:
        out = out + g * reson(y, fc, q)
    env = env_ar(n, attack, release, 1.5)
    swell = 1 + 0.12 * smooth_noise(n, 2.0, r)
    out = out * env * swell
    out = hp(out, 90)
    return normalize(out, vel)


# -------------------------------------------------------------------- сыбызғы
def sybyzgy(freq, dur, vel=0.6, vib=0.5, breath=0.5, attack=0.06, release=0.14, seed=0,
            scoop=-0.3):
    n = int((dur + release) * SR)
    t = tarr(n)
    r = rng("syb", round(freq, 2), round(dur, 3), seed)
    semi = scoop * np.exp(-t / 0.05)
    ramp = np.clip((t - 0.3) / 0.4, 0, 1)
    vibr = 0.13 * vib * ramp * np.sin(2 * np.pi * (4.8 + 0.5 * r.random()) * t)
    drift = 0.03 * smooth_noise(n, 2, r)
    f = freq * 2 ** ((semi + vibr + drift) / 12)
    ph = 2 * np.pi * np.cumsum(f) / SR
    tone = np.sin(ph) + 0.22 * np.sin(2 * ph + 0.5) + 0.10 * np.sin(3 * ph + 1) + 0.04 * np.sin(4 * ph)
    flutter = 1 + 0.06 * smooth_noise(n, 6, r)
    nz = r.standard_normal(n)
    pitched_nz = reson(nz, freq, 6) * 0.9 + reson(nz, freq * 2, 8) * 0.4
    hiss = hp(nz, 3000) * 0.25
    env = env_ar(n, attack, release, 1.6)
    chiff_n = min(int(0.05 * SR), n)
    chiff = np.zeros(n)
    chiff[:chiff_n] = bp(nz[:chiff_n], 1500, 6000) * np.linspace(1, 0, chiff_n) ** 2
    y = (tone * flutter * 0.8 + breath * (pitched_nz * 0.35 + hiss)) * env + breath * 0.6 * chiff
    y = hp(y, 120)
    return normalize(y, vel)


def throat_hum(freq, dur, vel=0.4, seed=0):
    """Low sung drone (сыбызғы players hum while blowing)."""
    n = int((dur + 0.4) * SR)
    t = tarr(n)
    r = rng("hum", round(freq, 2), seed)
    f = freq * 2 ** (0.03 * smooth_noise(n, 1, r) / 12)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.zeros(n)
    for k in range(1, 16):
        y += np.sin(k * ph) / k ** 1.2
    out = 0.3 * y
    for fc, q, g in [(400, 4, 1.0), (800, 5, 0.6), (2400, 6, 0.2)]:
        out += g * reson(y, fc, q)
    out *= env_ar(n, 0.4, 0.4)
    return normalize(lp(out, 2500), vel)


# ------------------------------------------------------------------ шаңқобыз
def jaw_harp(freq, dur, fc0=500, fc1=1800, sweep=0.12, vel=0.7, t60=0.9, seed=0):
    """Jaw harp twang: buzzy harmonic series shaped by a moving mouth formant."""
    n = int(dur * SR)
    t = tarr(n)
    r = rng("jaw", round(freq, 2), fc0, fc1, seed)
    fc = fc1 + (fc0 - fc1) * np.exp(-t / sweep)
    K = int(min(70, 9000 / freq))
    ph = 2 * np.pi * freq * t
    y = np.zeros(n)
    bw = 160.0
    for k in range(1, K + 1):
        fk = k * freq
        w = 0.12 + 2.5 * np.exp(-((fk - fc) / bw) ** 2) + 1.2 * np.exp(-((fk - 2.6 * fc) / (bw * 2)) ** 2)
        y += w * np.sin(k * ph + r.random() * 6.28) / k ** 0.5
    env = expdec(n, t60) * np.minimum(1, t / 0.002)
    y = y * env
    y = fade(y, 0.001, 0.02)
    return normalize(hp(y, 70), vel)


# ------------------------------------------------------------------ drums
@functools.lru_cache(maxsize=512)
def _drum(kind, velq, variant):
    vel = velq / 10
    r = rng("drum", kind, velq, variant)
    if kind == "dum":  # frame drum (дабыл / дауылпаз-like) low stroke
        n = int(0.9 * SR)
        t = tarr(n)
        f0 = 78 * (1 + 0.03 * r.standard_normal())
        f = f0 * (1 + 0.6 * np.exp(-t / 0.035))
        ph = 2 * np.pi * np.cumsum(f) / SR
        y = np.sin(ph) * expdec(n, 0.55)
        for ratio, g, d in [(1.59, 0.35, 0.25), (2.14, 0.25, 0.18), (2.65, 0.15, 0.12), (3.16, 0.1, 0.08)]:
            y += g * np.sin(ratio * ph + r.random() * 6) * expdec(n, d)
        nz = lp(r.standard_normal(n), 900) * expdec(n, 0.05) * 0.6
        y = y + nz
    elif kind == "boom":  # big дауылпаз war drum
        n = int(1.6 * SR)
        t = tarr(n)
        f = 52 * (1 + 1.0 * np.exp(-t / 0.05))
        ph = 2 * np.pi * np.cumsum(f) / SR
        y = np.sin(ph) * expdec(n, 1.2) + 0.3 * np.sin(1.5 * ph) * expdec(n, 0.4)
        y += lp(r.standard_normal(n), 400) * expdec(n, 0.12) * 0.8
        y += bp(r.standard_normal(n), 800, 3000) * expdec(n, 0.03) * 0.3
        y = np.tanh(1.5 * y)
    elif kind == "tek":  # rim / fingers on the frame
        n = int(0.25 * SR)
        y = bp(r.standard_normal(n), 1800, 6000) * expdec(n, 0.06)
        t = tarr(n)
        y += 0.5 * np.sin(2 * np.pi * 420 * t) * expdec(n, 0.05)
        y += 0.3 * np.sin(2 * np.pi * 980 * t) * expdec(n, 0.03)
    elif kind == "jingle":  # small metal rings on the frame (асатаяқ-like)
        n = int(0.4 * SR)
        t = tarr(n)
        y = np.zeros(n)
        for j in range(5):
            fr = 3000 + 4000 * r.random()
            dl = int(r.random() * 0.02 * SR)
            y[dl:] += np.sin(2 * np.pi * fr * t[:n - dl]) * expdec(n - dl, 0.15 + 0.1 * r.random())
        y = hp(y + 0.3 * r.standard_normal(n) * expdec(n, 0.05), 2500)
    elif kind == "heart":  # muffled heartbeat drum
        n = int(0.6 * SR)
        t = tarr(n)
        f = 55 * (1 + 0.4 * np.exp(-t / 0.03))
        y = np.sin(2 * np.pi * np.cumsum(f) / SR) * expdec(n, 0.3)
        y = lp(y + 0.3 * lp(r.standard_normal(n), 200) * expdec(n, 0.05), 300)
    elif kind == "clank":  # salt-mine pick on rock / chain
        n = int(0.7 * SR)
        t = tarr(n)
        y = np.zeros(n)
        base = 380 + 200 * r.random()
        for ratio in [1, 2.41, 3.77, 5.2, 6.9, 8.3]:
            y += np.sin(2 * np.pi * base * ratio * t + r.random() * 6) * expdec(n, 0.35 / ratio ** 0.4) / ratio ** 0.5
        y += bp(r.standard_normal(n), 2000, 8000) * expdec(n, 0.015) * 1.5
    else:
        raise ValueError(kind)
    y = fade(y, 0.0005, 0.02)
    y = normalize(y, vel)
    y.setflags(write=False)
    return y


def drum(kind, vel=0.8, variant=0):
    return _drum(kind, int(round(vel * 10)), variant % 3)


# ----------------------------------------------------------------- pads, fx
def string_pad(midis, dur, vel=0.5, bright=0.4, attack=1.2, release=1.8, seed=0, voices=3):
    n = int((dur + release) * SR)
    r = rng("pad", tuple(midis), round(dur, 2), seed)
    y = np.zeros(n)
    t = tarr(n)
    for m in midis:
        f0 = mtof(m)
        for v in range(voices):
            det = (v - (voices - 1) / 2) * 7 + r.standard_normal() * 2
            f = f0 * 2 ** ((det + 6 * smooth_noise(n, 0.3, r)) / 1200)
            ph = np.cumsum(f) / SR + r.random()
            saw = 2 * (ph % 1.0) - 1
            y += saw
    y = lp(y, 400 + 3500 * bright, 2)
    y = lp(y, 600 + 5000 * bright, 2)
    y *= env_ar(n, attack, release, 1.5) * (1 + 0.1 * np.sin(2 * np.pi * 0.2 * t))
    return normalize(hp(y, 50), vel)


def choir_pad(midis, dur, vel=0.5, vowel="a", attack=1.5, release=2.0, seed=0):
    """Wordless 'aaa'/'ooo' pad: pulse-ish voices through vowel formants."""
    n = int((dur + release) * SR)
    r = rng("choir", tuple(midis), round(dur, 2), seed)
    t = tarr(n)
    src = np.zeros(n)
    for m in midis:
        for v in range(4):
            f = mtof(m) * 2 ** ((r.standard_normal() * 8 + 12 * smooth_noise(n, 0.5, r)
                                 + 18 * np.sin(2 * np.pi * (5 + r.random()) * t) * np.clip(t - 0.5, 0, 1)) / 1200)
            ph = np.cumsum(f) / SR + r.random()
            src += (2 * (ph % 1.0) - 1)
    forms = {"a": [(750, 1.0), (1200, 0.6), (2600, 0.25)], "o": [(450, 1.0), (850, 0.5), (2500, 0.15)],
             "u": [(330, 1.0), (750, 0.3), (2400, 0.08)]}[vowel]
    y = 0.05 * lp(src, 800)
    for fc, g in forms:
        y += g * reson(src, fc, 7)
    y *= env_ar(n, attack, release, 1.5)
    return normalize(hp(y, 100), vel)


def wind(dur, strength=0.6, seed=0, whistle=0.3):
    """Stereo steppe/mountain wind with gusts and faint whistles."""
    n = int(dur * SR)
    r = rng("wind", round(dur, 2), seed)
    out = np.zeros((2, n))
    for ch in range(2):
        nz = 0.6 * r.standard_normal(n)
        common = rng("windc", round(dur, 2), seed).standard_normal(n)
        nz = nz + 0.8 * common
        acc = np.zeros(n)
        for i, (lo, hi) in enumerate([(80, 300), (250, 600), (500, 1200), (1000, 2500)]):
            band = bp(nz, lo, hi)
            g = np.clip(0.5 + smooth_noise(n, 0.12 + 0.05 * i, rng("wg", seed, i)), 0, None)
            acc += band * g / (1 + i * 0.6)
        for j in range(2):
            fw = 700 + 900 * rng("ww", seed, ch, j).random()
            wh = reson(nz, fw, 40) * np.clip(smooth_noise(n, 0.08, rng("wwg", seed, j)), 0, None)
            acc += whistle * 2 * wh
        out[ch] = acc
    out = out / (np.max(np.abs(out)) + 1e-9)
    return out * strength


def ice_shimmer(dur, vel=0.2, seed=0):
    n = int(dur * SR)
    r = rng("shim", seed)
    out = np.zeros((2, n))
    for ch in range(2):
        nz = r.standard_normal(n)
        y = hp(nz, 6000) * np.clip(0.6 + smooth_noise(n, 0.3, r), 0, None)
        out[ch] = y
    return normalize(out, vel)


def bell(freq, dur=3.0, vel=0.5, glass=0.6, seed=0):
    """Crystal/ice bell: FM with inharmonic ratio plus partials."""
    n = int(dur * SR)
    t = tarr(n)
    r = rng("bell", round(freq, 2), seed)
    idx = 2.5 * glass * expdec(n, 0.4)
    mod = np.sin(2 * np.pi * freq * 3.5 * t)
    y = np.sin(2 * np.pi * freq * t + idx * mod) * expdec(n, dur * 0.8)
    for ratio, g, d in [(2.76, 0.4, 0.5), (5.4, 0.25, 0.25), (8.93, 0.12, 0.12)]:
        y += g * np.sin(2 * np.pi * freq * ratio * t + r.random() * 6) * expdec(n, dur * d)
    y *= np.minimum(1, t / 0.001)
    return normalize(fade(y, 0.0005, 0.05), vel)


def drip(freq=1500, vel=0.4, seed=0):
    n = int(0.12 * SR)
    t = tarr(n)
    f = freq * (1 + 1.2 * t / 0.12)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * expdec(n, 0.05) * np.minimum(1, t / 0.0015)
    return normalize(fade(y, 0.0005, 0.01), vel)


def creak(dur=1.0, vel=0.4, rate0=25, rate1=70, seed=0, wood=(420, 880, 1650)):
    """Stick-slip creak of an old wooden mill axle / door hinge."""
    n = int(dur * SR)
    r = rng("creak", seed)
    t = tarr(n)
    rate = rate0 + (rate1 - rate0) * (0.5 - 0.5 * np.cos(np.pi * t / dur)) * (1 + 0.15 * smooth_noise(n, 3, r))
    ph = np.cumsum(rate) / SR
    pulses = np.zeros(n)
    idx = np.nonzero(np.diff(np.floor(ph)) > 0)[0]
    pulses[idx] = 1 + 0.4 * r.standard_normal(len(idx))
    y = np.zeros(n)
    for fc in wood:
        y += reson(pulses, fc * (1 + 0.03 * r.standard_normal()), 12)
    y += 0.3 * reson(pulses, 2900, 8)
    y *= np.sin(np.pi * t / dur) ** 0.6
    return normalize(fade(y, 0.01, 0.05), vel)


# ------------------------------------------------------------------ reverb
@functools.lru_cache(maxsize=16)
def make_ir(rt60=2.2, predelay=0.02, damp=0.5, seed=0, width=1.0):
    n = int((rt60 * 1.1 + predelay) * SR)
    r = rng("ir", rt60, seed)
    pd = int(predelay * SR)
    out = np.zeros((2, n))
    for ch in range(2):
        nz = r.standard_normal(n - pd)
        lo = lp(nz, 500)
        mid = bp(nz, 500, 3000)
        hi = hp(nz, 3000)
        m = n - pd
        tail = (lo * expdec(m, rt60 * 1.1) + mid * expdec(m, rt60 * (1 - 0.3 * damp))
                + hi * expdec(m, rt60 * (1 - 0.7 * damp)) * 0.7)
        tail *= np.minimum(1, tarr(m) / 0.01)
        # early reflections
        for k in range(8):
            d = int(r.uniform(0.003, 0.06) * SR)
            if d < m:
                tail[d] += r.uniform(-1, 1) * 3
        out[ch, pd:] = tail
    if width < 1:
        mid = out.mean(0)
        out = mid + width * (out - mid)
    out /= np.sqrt(np.sum(out ** 2) / 2)
    out.setflags(write=False)
    return out


def reverb(st, rt60=2.2, predelay=0.02, damp=0.5, seed=0):
    ir = make_ir(rt60, predelay, damp, seed)
    n = st.shape[1]
    out = np.zeros_like(st)
    for ch in range(2):
        out[ch] = signal.oaconvolve(st[ch], ir[ch])[:n]
    return out


# --------------------------------------------------------------- mastering
def _biquad_rbj(kind, f0, q, gain_db=0.0):
    A = 10 ** (gain_db / 40)
    w0 = 2 * np.pi * f0 / SR
    c, s = np.cos(w0), np.sin(w0)
    al = s / (2 * q)
    if kind == "highshelf":
        b = [A * ((A + 1) + (A - 1) * c + 2 * np.sqrt(A) * al), -2 * A * ((A - 1) + (A + 1) * c),
             A * ((A + 1) + (A - 1) * c - 2 * np.sqrt(A) * al)]
        a = [(A + 1) - (A - 1) * c + 2 * np.sqrt(A) * al, 2 * ((A - 1) - (A + 1) * c),
             (A + 1) - (A - 1) * c - 2 * np.sqrt(A) * al]
    else:  # highpass
        b = [(1 + c) / 2, -(1 + c), (1 + c) / 2]
        a = [1 + al, -2 * c, 1 - al]
    b, a = np.array(b), np.array(a)
    return b / a[0], a / a[0]


def lufs(x):
    """ITU-R BS.1770 integrated loudness (gated). x: (ch, n)."""
    x = np.atleast_2d(x)
    b1, a1 = _biquad_rbj("highshelf", 1681.97, 0.7072, 3.99984)
    b2, a2 = _biquad_rbj("highpass", 38.1355, 0.5003)
    y = signal.lfilter(b2, a2, signal.lfilter(b1, a1, x, axis=-1), axis=-1)
    blk = int(0.4 * SR)
    hop = blk // 4
    n = y.shape[1]
    if n < blk:
        z = np.mean(np.sum(y ** 2, 0))
        return -0.691 + 10 * np.log10(z + 1e-12)
    p = np.cumsum(np.concatenate([[0], np.sum(y ** 2, 0)]))
    starts = np.arange(0, n - blk + 1, hop)
    z = (p[starts + blk] - p[starts]) / blk
    l = -0.691 + 10 * np.log10(z + 1e-12)
    z = z[l > -70]
    if len(z) == 0:
        return -70.0
    rel = -0.691 + 10 * np.log10(np.mean(z)) - 10
    l2 = -0.691 + 10 * np.log10(z + 1e-12)
    z = z[l2 > rel]
    return -0.691 + 10 * np.log10(np.mean(z))


def limiter(x, ceiling_db=-1.0, look=0.005, release=0.08, wrap=False):
    """Look-ahead brickwall-ish limiter (2-stage min filter + smoothing)."""
    x = np.atleast_2d(x)
    ceil = 10 ** (ceiling_db / 20)
    env = np.max(np.abs(x), axis=0)
    g = np.minimum(1.0, ceil / np.maximum(env, 1e-9))
    mode = "wrap" if wrap else "nearest"
    w = max(3, int(look * SR))
    g = ndimage.minimum_filter1d(g, 2 * w + 1, mode=mode)
    g = ndimage.uniform_filter1d(g, w, mode=mode)
    # slow release smoothing (symmetric, keeps loop seamless)
    rw = max(3, int(release * SR))
    g2 = ndimage.minimum_filter1d(g, rw, mode=mode)
    g2 = ndimage.uniform_filter1d(g2, rw, mode=mode)
    g = np.minimum(g, g2 * 0.5 + g * 0.5)
    y = x * g
    pk = np.max(np.abs(y))
    if pk > ceil:
        y *= ceil / pk
    return y


def master(x, target_lufs=-16.0, ceiling_db=-1.0, wrap=False):
    x = np.atleast_2d(x).astype(np.float64)
    for _ in range(3):
        l = lufs(x)
        x = x * 10 ** ((target_lufs - l) / 20)
        x = limiter(x, ceiling_db, wrap=wrap)
    return x


def sfx_master(x, peak_db=-3.0):
    x = np.asarray(x, dtype=np.float64)
    x = x - np.mean(x)
    x = fade(x, 0.0005, 0.008)
    return normalize(x, 10 ** (peak_db / 20))


def write_ogg(path, x, quality=5):
    x = np.atleast_2d(x)
    data = np.clip(x.T, -1, 1).astype(np.float32)
    fd, tmp = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        wavfile.write(tmp, SR, data if data.shape[1] > 1 else data[:, 0])
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp, "-c:a", "libvorbis",
                        "-q:a", str(quality), "-ar", str(SR), "-fflags", "+bitexact",
                        "-flags:a", "+bitexact", "-map_metadata", "-1", path], check=True)
    finally:
        os.remove(tmp)


# ======================================================================
#  Retro "synth-orchestral" layer: band-limited oscillators, chip voices,
#  drum kit, bass, mallets, brass, amp/drive and bit-crush.
# ======================================================================
def _polyblep(t, dt):
    y = np.zeros_like(t)
    m = t < dt
    x = t[m] / dt[m]
    y[m] = 2 * x - x * x - 1
    m = t > 1 - dt
    x = (t[m] - 1) / dt[m]
    y[m] = x * x + 2 * x + 1
    return y


def _f_arr(f, n):
    f = np.asarray(f, float)
    return np.full(n, float(f)) if f.ndim == 0 else f


def saw_bl(f, n=None, ph0=0.0):
    f = _f_arr(f, n)
    dt = f / SR
    t = (ph0 + np.cumsum(dt)) % 1.0
    return 2 * t - 1 - _polyblep(t, dt)


def pulse_bl(f, duty=0.5, n=None, ph0=0.0):
    """Band-limited pulse = difference of two polyBLEP saws (zero mean)."""
    f = _f_arr(f, n)
    dt = f / SR
    t = (ph0 + np.cumsum(dt)) % 1.0
    t2 = (t + duty) % 1.0
    return (2 * t - _polyblep(t, dt)) - (2 * t2 - _polyblep(t2, dt))


def tri_bl(f, n=None, ph0=0.0):
    f = _f_arr(f, n)
    ph = 2 * np.pi * ((ph0 + np.cumsum(f) / SR) % 1.0)
    y = np.zeros_like(f)
    fmax = float(np.max(f))
    for k in range(1, 40, 2):
        if k * fmax > SR * 0.45:
            break
        y += ((-1) ** ((k - 1) // 2)) * np.sin(k * ph) / (k * k)
    return y * 8 / np.pi ** 2


def adsr(n, dur, a=0.005, d=0.1, s=0.7, r=0.05):
    t = tarr(n)
    e = np.where(t < a, t / max(a, 1e-5), s + (1 - s) * np.exp(-(t - a) / max(d, 1e-4)))
    rel = np.clip(1 - (t - dur) / max(r, 1e-4), 0, 1)
    return e * np.where(t > dur, rel, 1.0)


def chip(freq, dur, vel=0.5, wave="pulse25", vib=0.0, vib_rate=6.0, a=0.003, d=0.12, s=0.65, r=0.04,
         slide=0.0, slide_t=0.03, seed=0):
    """Chiptune voice (pulse/square/triangle/saw), polyBLEP band-limited."""
    n = int((dur + r) * SR)
    t = tarr(n)
    semi = slide * np.exp(-t / slide_t) if slide else np.zeros(n)
    if vib:
        semi = semi + vib * np.sin(2 * np.pi * vib_rate * t) * np.clip((t - 0.15) / 0.2, 0, 1)
    f = freq * 2 ** (semi / 12)
    if wave.startswith("pulse"):
        y = pulse_bl(f, int(wave[5:]) / 100.0)
    elif wave == "square":
        y = pulse_bl(f, 0.5)
    elif wave == "tri":
        y = tri_bl(f)
    elif wave == "saw":
        y = saw_bl(f)
    else:
        raise ValueError(wave)
    y = y * adsr(n, dur, a, d, s, r)
    return normalize(y, vel)


def crush(x, bits=8, down=3):
    """Retro bit-crush + sample-rate reduction (sample & hold)."""
    x = np.asarray(x, float)
    y = np.repeat(x[::down], down)[:len(x)]
    q = 2 ** (bits - 1)
    return np.round(y * q) / q


def drive(x, amt=4.0):
    return np.tanh(amt * x) / np.tanh(amt)


def amp_sim(x, amt=5.0):
    """Overdriven 'dombra through an amp': HP, soft clip, cab low-pass, mid scoop."""
    y = hp(x, 90)
    y = y / (np.max(np.abs(y)) + 1e-9)
    y = drive(y, amt)
    y = lp(y, 5200, 4)
    y = peq(y, 700, 0.9, -3.0)
    y = peq(y, 2300, 1.2, 2.5)
    return y


# ------------------------------------------------------------------ bass
def bass_note(midi, dur, vel=0.7, kind="pluck", seed=0):
    f = mtof(midi)
    n = int((dur + 0.06) * SR)
    t = tarr(n)
    if kind == "pluck":
        ks = ks_raw(f, n, bright=0.3, pick=0.22, t60=2.0, vel=0.8, seed=seed)
        sub = np.sin(2 * np.pi * f * t) * expdec(n, 2.5)
        y = normalize(ks) * 0.8 + 0.55 * sub
    elif kind == "synth":
        saw = saw_bl(f, n)
        dark, bright = lp(saw, 250 + 2 * f), lp(saw, 1400 + 4 * f)
        y = dark + (bright - dark) * np.exp(-t / 0.07) + 0.7 * np.sin(2 * np.pi * f * t)
    elif kind == "growl":
        y = saw_bl(f, n) + 0.8 * pulse_bl(f * 1.006, 0.3, n) + 0.9 * np.sin(2 * np.pi * f * t)
        y = drive(y / 2.2, 3.0)
        dark, bright = lp(y, 500), lp(y, 2400)
        y = dark + (bright - dark) * (0.35 + 0.65 * np.exp(-t / 0.09))
    elif kind == "sub":
        y = np.sin(2 * np.pi * f * t) + 0.15 * np.sin(4 * np.pi * f * t)
    else:
        raise ValueError(kind)
    env = adsr(n, dur, 0.004, 0.25, 0.75, 0.05)
    return normalize(hp(y * env, 30), vel)


# --------------------------------------------------------------- mallets
_MALLETS = {
    #           partial ratio, gain, decay factor (x ring)
    "glock": [(1.0, 1.0, 1.0), (2.76, 0.35, 0.35), (5.40, 0.2, 0.15), (8.93, 0.08, 0.07)],
    "celesta": [(1.0, 1.0, 0.8), (2.0, 0.22, 0.35), (3.0, 0.07, 0.2), (4.0, 0.1, 0.12)],
    "marimba": [(1.0, 1.0, 1.0), (3.93, 0.3, 0.25), (9.2, 0.08, 0.08)],
    "musicbox": [(1.0, 1.0, 1.0), (1.0035, 0.5, 0.9), (6.27, 0.2, 0.12), (17.55, 0.05, 0.04)],
}


def mallet(freq, ring=1.5, vel=0.6, kind="glock", seed=0):
    if kind == "marimba":
        ring = min(ring, 0.25 + 60.0 / freq)
    n = int(ring * SR)
    t = tarr(n)
    r = rng("mallet", kind, round(freq, 2), seed)
    y = np.zeros(n)
    for ratio, g, dk in _MALLETS[kind]:
        if freq * ratio < SR * 0.45:
            y += g * np.sin(2 * np.pi * freq * ratio * t + r.random() * 6) * expdec(n, max(ring * dk, 0.02))
    a = {"glock": 0.0007, "celesta": 0.002, "marimba": 0.0015, "musicbox": 0.0004}[kind]
    y *= np.minimum(1, t / a)
    m = min(int(0.006 * SR), n)
    click = r.standard_normal(m) * np.linspace(1, 0, m) ** 3
    y[:m] += (hp(click, 3000) if kind != "marimba" else lp(click, 2500)) * 0.15
    return normalize(fade(y, 0.0005, 0.03), vel)


# ----------------------------------------------------------------- brass
def brass(freqs, dur, vel=0.7, swell=0.1, bright=0.7, seed=0, release=0.25):
    """Synth-brass stab/swell: detuned saw stack with an opening filter."""
    n = int((dur + release) * SR)
    t = tarr(n)
    r = rng("brass", tuple(np.round(freqs, 1)), seed)
    y = np.zeros(n)
    for f in freqs:
        for v in range(3):
            fv = f * 2 ** ((v - 1) * 6 / 1200 + 0.002 * smooth_noise(n, 3, r) / 12)
            y += saw_bl(fv, n, r.random())
    dark, br = lp(y, 300), lp(y, 1200 + 3500 * bright)
    op = np.clip(t / swell, 0, 1) * (0.6 + 0.4 * np.exp(-np.maximum(t - swell, 0) / 0.4))
    y = dark + (br - dark) * op
    y = y * adsr(n, dur, 0.02, 0.4, 0.8, release)
    return normalize(hp(y, 40), vel)


# ------------------------------------------------------------- drum kit
_METAL_F = [205.3, 304.4, 369.6, 522.7, 540.0, 800.0]


def _metal_noise(n, r, scale=1.0):
    t = tarr(n)
    y = np.zeros(n)
    for f in _METAL_F:
        y += np.sign(np.sin(2 * np.pi * f * scale * t + r.random() * 6))
    return y


@functools.lru_cache(maxsize=512)
def _kit(kind, velq, variant):
    vel = velq / 10
    r = rng("kit", kind, velq, variant)
    if kind in ("kick", "kick2"):
        tight = kind == "kick2"
        n = int((0.22 if tight else 0.45) * SR)
        t = tarr(n)
        f = 48 + (95 if tight else 115) * np.exp(-t / (0.022 if tight else 0.032))
        y = np.sin(2 * np.pi * np.cumsum(f) / SR) * expdec(n, 0.18 if tight else 0.38)
        y += hp(r.standard_normal(n), 2500) * expdec(n, 0.004) * 0.35
        y = drive(y, 1.6)
    elif kind == "snare":
        n = int(0.35 * SR)
        t = tarr(n)
        y = 0.55 * np.sin(2 * np.pi * 185 * t) * expdec(n, 0.08) + 0.3 * np.sin(2 * np.pi * 330 * t) * expdec(n, 0.05)
        y += bp(r.standard_normal(n), 1500, 9000) * expdec(n, 0.19) * 0.9
        y += hp(r.standard_normal(n), 5000) * expdec(n, 0.04) * 0.4
    elif kind == "clap":
        n = int(0.3 * SR)
        y = np.zeros(n)
        nz = bp(r.standard_normal(n), 900, 5000)
        for k, dl in enumerate([0, 0.011, 0.022, 0.034]):
            i = int(dl * SR)
            y[i:] += nz[: n - i] * expdec(n - i, 0.02 if k < 3 else 0.16)
    elif kind in ("hatc", "hato", "crash", "ride"):
        dec = {"hatc": 0.045, "hato": 0.38, "crash": 1.6, "ride": 0.9}[kind]
        n = int(min(dec * 1.3 + 0.05, 2.2) * SR)
        m = _metal_noise(n, r, 1.0 if kind.startswith("hat") else 0.73)
        y = bp(m, 6500, 15000) * 0.7 + hp(r.standard_normal(n), 7000 if kind.startswith("hat") else 4000) * 0.5
        if kind == "ride":
            y += 0.25 * np.sin(2 * np.pi * 3150 * tarr(n)) * expdec(n, 1.0)
        y *= expdec(n, dec)
        if kind == "crash":
            y *= np.minimum(1, tarr(n) / 0.003)
    elif kind in ("tom_hi", "tom_mid", "tom_lo", "tom_floor", "timp"):
        f0 = {"tom_hi": 210, "tom_mid": 150, "tom_lo": 105, "tom_floor": 78, "timp": 64}[kind]
        dec = {"tom_hi": 0.3, "tom_mid": 0.38, "tom_lo": 0.48, "tom_floor": 0.6, "timp": 1.3}[kind]
        n = int(dec * 1.6 * SR)
        t = tarr(n)
        f = f0 * (1 + 0.45 * np.exp(-t / 0.045))
        ph = 2 * np.pi * np.cumsum(f) / SR
        y = np.sin(ph) * expdec(n, dec) + 0.2 * np.sin(1.5 * ph) * expdec(n, dec * 0.4)
        y += lp(r.standard_normal(n), 3000) * expdec(n, 0.02) * 0.4
        y = drive(y, 1.3)
    elif kind == "shaker":
        n = int(0.12 * SR)
        t = tarr(n)
        y = bp(r.standard_normal(n), 4000, 11000) * np.minimum(1, t / 0.012) * expdec(n, 0.06)
    elif kind == "brush":
        n = int(0.3 * SR)
        t = tarr(n)
        y = bp(r.standard_normal(n), 1800, 9000) * np.sin(np.pi * np.clip(t / 0.25, 0, 1)) ** 1.5
    elif kind == "brusht":
        n = int(0.15 * SR)
        t = tarr(n)
        y = bp(r.standard_normal(n), 1200, 7000) * expdec(n, 0.05) + 0.3 * np.sin(2 * np.pi * 190 * t) * expdec(n, 0.04)
    elif kind == "rim":
        n = int(0.1 * SR)
        t = tarr(n)
        y = np.sin(2 * np.pi * 1700 * t) * expdec(n, 0.02) + bp(r.standard_normal(n), 2000, 8000) * expdec(n, 0.006)
    else:
        return _drum(kind, velq, variant)
    y = fade(y, 0.0003, 0.02)
    y = normalize(y, vel)
    y.setflags(write=False)
    return y


def kit(kind, vel=0.8, variant=0):
    return _kit(kind, int(round(vel * 10)), variant % 3)
