"""sfxr-style sound effect generator: every effect is a set of synth layers with randomised
parameters, rendered in 2-3 variations. Also renders the looping biome ambiences."""
import math
import zlib
import os
import random
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from synth import write_ogg, fft_filter, reverb  # noqa: E402

SR = 22050
OUT = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'sfx')


def layer(wave='square', f0=440, f1=None, dur=0.2, attack=0.002, decay_pow=1.0, duty=0.5, vib=(0, 0), arp=None,
          vol=1.0, delay=0.0, lp=None, hp=None, noise_pitch=False, rng=None):
    """One sfxr-ish voice. Frequency glides exponentially f0 -> f1, amplitude: attack then power-curve decay."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f1 = f1 if f1 is not None else f0
    freq = f0 * (f1 / f0) ** (t / dur)
    if arp:
        at, mult = arp
        freq = np.where(t >= at, freq * mult, freq)
    if vib[1]:
        freq = freq * (1 + vib[1] * np.sin(2 * np.pi * vib[0] * t))
    ph = np.cumsum(freq / SR)
    frac = ph % 1.0
    if wave == 'square':
        y = np.where(frac < duty, 1.0, -1.0)
    elif wave == 'saw':
        y = 2 * frac - 1
    elif wave == 'tri':
        y = 4 * np.abs(frac - 0.5) - 1
    elif wave == 'sine':
        y = np.sin(2 * np.pi * ph)
    elif wave == 'noise':
        r = rng or np.random.default_rng()
        if noise_pitch:
            # sample-and-hold noise that changes once per period (classic sfxr noise)
            idx = np.floor(ph * 2).astype(int)
            vals = r.uniform(-1, 1, idx.max() + 2)
            y = vals[idx]
        else:
            y = r.uniform(-1, 1, n)
    else:
        raise ValueError(wave)
    A = max(1, int(attack * SR))
    env = np.ones(n)
    env[:A] = np.arange(A) / A
    env[A:] = (1 - np.arange(n - A) / max(1, n - A)) ** decay_pow
    y = y * env * vol
    if lp or hp:
        y = fft_filter(y.astype(float), lp=lp, hp=hp) if True else y
    pad = int(delay * SR)
    return np.concatenate([np.zeros(pad), y])


def mixdown(layers, gain=0.8, rev=0.0):
    n = max(len(l) for l in layers)
    out = np.zeros(n)
    for l in layers:
        out[:len(l)] += l
    if rev:
        n2 = n + int(0.6 * SR)
        st = np.zeros((n2, 2))
        st[:n, 0] = out
        st[:n, 1] = out
        import synth
        old = synth.SR
        synth.SR = SR
        w = reverb(st, 1.2, 5000)[:, 0]
        synth.SR = old
        out = np.concatenate([out, np.zeros(n2 - n)]) + w * rev
    fade = min(len(out), int(0.01 * SR))
    out[-fade:] *= np.linspace(1, 0, fade)
    peak = np.max(np.abs(out)) + 1e-9
    return out / peak * gain


def J(r, v, amt=0.1):
    """jitter a value by +-amt (relative)"""
    return v * (1 + r.uniform(-amt, amt))


# ---------------------------------------------------------------- effect recipes: fn(r: random.Random, nr: np rng) -> array
def step(r, nr):
    return mixdown([layer('noise', dur=J(r, 0.05), decay_pow=2, lp=J(r, 1800, 0.3), rng=nr, vol=0.8),
                    layer('sine', J(r, 120), 60, 0.05, decay_pow=2, vol=0.6)], 0.35)


def jump(r, nr):
    f = J(r, 260, 0.15)
    return mixdown([layer('square', f, f * 2.4, J(r, 0.16), duty=0.4, decay_pow=1.5, vol=0.5, lp=4000),
                    layer('noise', dur=0.06, decay_pow=2, lp=3000, rng=nr, vol=0.3)], 0.5)


def djump(r, nr):
    f = J(r, 380, 0.1)
    return mixdown([layer('square', f, f * 2.0, J(r, 0.14), duty=0.25, decay_pow=1.5, vol=0.4, lp=5000),
                    layer('sine', f * 2, f * 3, 0.12, decay_pow=1.2, vol=0.3, delay=0.03)], 0.5)


def land(r, nr):
    return mixdown([layer('noise', dur=J(r, 0.12), decay_pow=3, lp=J(r, 900, 0.3), rng=nr),
                    layer('sine', J(r, 90), 40, 0.12, decay_pow=2, vol=0.8)], 0.5)


def swing(r, nr):
    d = J(r, 0.16, 0.15)
    return mixdown([layer('noise', dur=d, attack=d * 0.4, decay_pow=1.5, lp=J(r, 2600, 0.25), hp=500, rng=nr),
                    layer('noise', dur=d, attack=d * 0.3, decay_pow=2, lp=7000, hp=3000, rng=nr, vol=0.25)], 0.55)


def swing_heavy(r, nr):
    d = J(r, 0.26, 0.1)
    return mixdown([layer('noise', dur=d, attack=d * 0.4, decay_pow=1.5, lp=J(r, 1400, 0.25), hp=200, rng=nr),
                    layer('sine', 200, 90, d, attack=d * 0.4, decay_pow=1.5, vol=0.4)], 0.6)


def hit(r, nr):
    return mixdown([layer('noise', dur=J(r, 0.12), decay_pow=3, lp=J(r, 3500, 0.3), rng=nr),
                    layer('square', J(r, 180), 60, 0.1, duty=0.5, decay_pow=2, vol=0.6, lp=2500),
                    layer('sine', J(r, 110), 50, 0.14, decay_pow=2, vol=0.7)], 0.7)


def crit(r, nr):
    f = J(r, 1400, 0.1)
    return mixdown([layer('noise', dur=0.14, decay_pow=3, lp=6000, rng=nr),
                    layer('square', J(r, 220), 60, 0.14, decay_pow=2, vol=0.7, lp=3000),
                    layer('sine', f, f, 0.35, decay_pow=1.5, vol=0.5, delay=0.01),
                    layer('sine', f * 1.5, f * 1.5, 0.3, decay_pow=1.8, vol=0.35, delay=0.03)], 0.8, rev=0.25)


def dash(r, nr):
    return mixdown([layer('noise', dur=J(r, 0.22), attack=0.03, decay_pow=1.2, lp=J(r, 3000, 0.2), hp=600, rng=nr),
                    layer('sine', J(r, 300), 900, 0.18, decay_pow=1.5, vol=0.25)], 0.55)


def hurt(r, nr):
    f = J(r, 420, 0.1)
    return mixdown([layer('square', f, f * 0.35, J(r, 0.22), duty=0.5, decay_pow=1.2, vol=0.6, lp=3000),
                    layer('noise', dur=0.12, decay_pow=2, lp=2500, rng=nr, vol=0.6)], 0.65)


def enemy_die(r, nr):
    f = J(r, 500, 0.2)
    return mixdown([layer('noise', dur=J(r, 0.35), decay_pow=1.5, lp=J(r, 2200, 0.3), rng=nr, noise_pitch=True, f0=J(r, 1800)),
                    layer('square', f, f * 0.2, 0.3, duty=0.3, decay_pow=1.2, vol=0.5, lp=2500)], 0.6)


def coin(r, nr):
    f = J(r, 990, 0.04)
    return mixdown([layer('square', f, f, J(r, 0.22), duty=0.5, decay_pow=1.5, arp=(0.06, 1.335), vol=0.5, lp=6000)], 0.4)


def pickup(r, nr):
    f = J(r, 520, 0.08)
    return mixdown([layer('square', f, f, 0.08, duty=0.25, vol=0.5, lp=5000),
                    layer('square', f * 1.26, f * 1.26, 0.08, duty=0.25, vol=0.5, delay=0.06, lp=5000),
                    layer('square', f * 1.5, f * 1.5, 0.16, duty=0.25, vol=0.5, delay=0.12, decay_pow=1.4, lp=5000)], 0.45)


def pickup_legend(r, nr):
    base = J(r, 523, 0.03)
    ls = []
    for i, m in enumerate((1, 1.26, 1.5, 2, 2.52, 3, 4)):
        ls.append(layer('sine', base * m, base * m, 0.5, decay_pow=1.6, vol=0.55, delay=i * 0.07))
        ls.append(layer('square', base * m, base * m, 0.12, duty=0.125, vol=0.18, delay=i * 0.07, lp=6000))
    ls.append(layer('noise', dur=0.9, attack=0.3, decay_pow=2, hp=6000, rng=nr, vol=0.12))
    return mixdown(ls, 0.75, rev=0.4)


def chest(r, nr):
    ls = [layer('saw', J(r, 140), J(r, 190), 0.25, attack=0.05, decay_pow=1, vol=0.3, lp=900, vib=(30, 0.06)),
          layer('noise', dur=0.08, decay_pow=2, lp=1500, rng=nr, delay=0.25, vol=0.6)]
    base = J(r, 660, 0.05)
    for i, m in enumerate((1, 1.26, 1.5, 2)):
        ls.append(layer('sine', base * m, base * m, 0.4, decay_pow=1.5, vol=0.45, delay=0.3 + i * 0.06))
    return mixdown(ls, 0.7, rev=0.3)


def sell(r, nr):
    ls = []
    for i in range(r.randint(4, 6)):
        f = J(r, 1100, 0.12)
        ls.append(layer('square', f, f, 0.1, duty=0.5, arp=(0.03, 1.335), vol=0.4, delay=i * 0.05 + r.uniform(0, 0.02), lp=6000, decay_pow=1.5))
    return mixdown(ls, 0.5)


def buy(r, nr):
    f = J(r, 784, 0.03)
    return mixdown([layer('square', f, f, 0.08, duty=0.5, vol=0.5, lp=5000),
                    layer('square', f * 1.5, f * 1.5, 0.3, duty=0.5, vol=0.5, delay=0.08, decay_pow=1.6, lp=5000),
                    layer('sine', f * 2, f * 2, 0.5, decay_pow=1.4, vol=0.3, delay=0.08)], 0.5, rev=0.2)


def levelup(r, nr):
    ls = []
    base = J(r, 392, 0.02)
    for i, m in enumerate((1, 1.26, 1.5, 2)):
        ls.append(layer('square', base * m, base * m, 0.14, duty=0.5, vol=0.4, delay=i * 0.1, lp=5000))
        ls.append(layer('sine', base * m * 2, base * m * 2, 0.2, vol=0.25, delay=i * 0.1))
    for m in (2, 2.52, 3):
        ls.append(layer('square', base * m, base * m, 0.6, duty=0.25, vol=0.3, delay=0.42, decay_pow=1.5, lp=5000, vib=(6, 0.01)))
    return mixdown(ls, 0.75, rev=0.35)


def boss_roar(r, nr):
    d = J(r, 1.3, 0.1)
    return mixdown([layer('saw', J(r, 110), 55, d, attack=0.12, decay_pow=1.2, vib=(J(r, 9), 0.08), vol=0.8, lp=1300),
                    layer('saw', J(r, 82), 41, d, attack=0.15, decay_pow=1.2, vib=(J(r, 7), 0.1), vol=0.7, lp=900),
                    layer('noise', dur=d, attack=0.1, decay_pow=1.4, lp=1600, rng=nr, vol=0.7)], 0.85, rev=0.35)


def boss_slam(r, nr):
    return mixdown([layer('sine', J(r, 80), 30, 0.6, decay_pow=1.6),
                    layer('noise', dur=0.5, decay_pow=2.5, lp=J(r, 1200, 0.2), rng=nr, vol=0.9)], 0.9, rev=0.3)


def click(r, nr):
    f = J(r, 1800, 0.1)
    return mixdown([layer('square', f, f * 0.8, 0.035, duty=0.5, decay_pow=2, lp=6000)], 0.3)


def special(r, nr):
    return mixdown([layer('saw', J(r, 180), 900, 0.35, attack=0.05, decay_pow=1.3, vol=0.5, lp=3500),
                    layer('noise', dur=0.45, attack=0.15, decay_pow=1.5, lp=4000, hp=800, rng=nr, vol=0.5),
                    layer('sine', 1200, 1800, 0.4, decay_pow=1.5, vol=0.25, delay=0.1)], 0.75, rev=0.3)


def shoot(r, nr):
    f = J(r, 700, 0.1)
    return mixdown([layer('tri', f, f * 0.6, 0.12, decay_pow=2, vol=0.6),
                    layer('noise', dur=0.08, decay_pow=2, lp=4000, hp=1000, rng=nr, vol=0.4)], 0.45)


def magic(r, nr):
    f = J(r, 400, 0.15)
    return mixdown([layer('sine', f, f * 2.2, 0.3, attack=0.05, vib=(J(r, 18), 0.12), decay_pow=1.2),
                    layer('square', f * 0.5, f * 1.1, 0.3, duty=0.125, vol=0.25, lp=3000, attack=0.05)], 0.5, rev=0.3)


def explosion(r, nr):
    return mixdown([layer('noise', dur=J(r, 0.6), decay_pow=2, lp=J(r, 1500, 0.3), rng=nr, noise_pitch=True, f0=900, f1=200),
                    layer('sine', 90, 35, 0.5, decay_pow=1.5, vol=0.8)], 0.85)


def block(r, nr):
    f = J(r, 1600, 0.12)
    return mixdown([layer('square', f, f * 0.9, 0.12, duty=0.5, decay_pow=2.5, vol=0.4, lp=5000),
                    layer('sine', f * 1.38, f * 1.38, 0.25, decay_pow=2, vol=0.4),
                    layer('noise', dur=0.05, decay_pow=2, hp=2000, rng=nr, vol=0.5)], 0.55)


def potion(r, nr):
    ls = []
    for i in range(4):
        f = J(r, 300, 0.25)
        ls.append(layer('sine', f, f * 2.2, 0.07, decay_pow=1.5, vol=0.6, delay=i * 0.09))
    ls.append(layer('sine', 600, 1200, 0.4, delay=0.35, decay_pow=1.5, vol=0.35, vib=(10, 0.03)))
    return mixdown(ls, 0.55, rev=0.2)


def portal(r, nr):
    return mixdown([layer('noise', dur=1.0, attack=0.4, decay_pow=1.5, lp=2500, hp=300, rng=nr, vol=0.5),
                    layer('sine', 200, 800, 1.0, attack=0.3, vib=(7, 0.05), decay_pow=1.3, vol=0.5),
                    layer('sine', 300, 1200, 1.0, attack=0.3, vib=(5, 0.05), decay_pow=1.3, vol=0.3)], 0.6, rev=0.4)


def upgrade(r, nr):
    f = J(r, 900, 0.08)
    return mixdown([layer('square', f, f * 0.95, 0.05, duty=0.5, vol=0.4, lp=6000),
                    layer('sine', f * 1.5, f * 1.5, 0.6, decay_pow=1.6, vol=0.5),
                    layer('sine', f * 2.76, f * 2.76, 0.4, decay_pow=2, vol=0.3),
                    layer('noise', dur=0.05, hp=3000, rng=nr, vol=0.6)], 0.6, rev=0.3)


def error(r, nr):
    return mixdown([layer('square', 160, 140, 0.18, duty=0.5, vol=0.5, lp=2000),
                    layer('square', 120, 110, 0.18, duty=0.5, vol=0.5, delay=0.1, lp=2000)], 0.45)


def teleport(r, nr):
    f = J(r, 300, 0.1)
    return mixdown([layer('square', f, f * 4, 0.25, duty=0.25, vib=(30, 0.1), vol=0.4, lp=4000),
                    layer('noise', dur=0.25, decay_pow=1.5, hp=2000, rng=nr, vol=0.3)], 0.5)


def heal(r, nr):
    base = J(r, 660, 0.04)
    return mixdown([layer('sine', base * m, base * m, 0.3, decay_pow=1.5, vol=0.5, delay=i * 0.06) for i, m in enumerate((1, 1.26, 1.5, 2))], 0.5, rev=0.3)


EFFECTS = {
    'step': (step, 3), 'jump': (jump, 3), 'djump': (djump, 2), 'land': (land, 3), 'swing': (swing, 3), 'swing_heavy': (swing_heavy, 2),
    'hit': (hit, 3), 'crit': (crit, 3), 'dash': (dash, 3), 'hurt': (hurt, 3), 'enemy_die': (enemy_die, 3), 'coin': (coin, 3),
    'pickup': (pickup, 3), 'pickup_legend': (pickup_legend, 2), 'chest': (chest, 2), 'sell': (sell, 2), 'buy': (buy, 2),
    'levelup': (levelup, 2), 'boss_roar': (boss_roar, 2), 'boss_slam': (boss_slam, 2), 'click': (click, 3), 'special': (special, 2),
    'shoot': (shoot, 2), 'magic': (magic, 2), 'explosion': (explosion, 2), 'block': (block, 3), 'potion': (potion, 2),
    'portal': (portal, 1), 'upgrade': (upgrade, 2), 'error': (error, 1), 'teleport': (teleport, 2), 'heal': (heal, 1),
}


# ---------------------------------------------------------------- ambiences (looping, 24 s)
def amb_forest(nr, r):
    n = 24 * SR
    t = np.arange(n) / SR
    wind = fft_filter(nr.standard_normal(n), lp=500) * (0.5 + 0.5 * np.sin(2 * np.pi * t / 12)) * 0.15
    out = wind
    # birds: short chirp phrases
    for _ in range(18):
        start = r.uniform(0, 23)
        f = r.uniform(2200, 4200)
        for k in range(r.randint(2, 5)):
            d = r.uniform(0.05, 0.12)
            c = layer('sine', f * r.uniform(0.9, 1.1), f * r.uniform(1.2, 1.6), d, attack=0.01, decay_pow=1.2, vol=r.uniform(0.08, 0.2),
                      vib=(r.uniform(20, 40), 0.05))
            i0 = int((start + k * r.uniform(0.08, 0.16)) * SR)
            i0 %= n
            seg = min(len(c), n - i0)
            out[i0:i0 + seg] += c[:seg]
    return out


def amb_cave(nr, r):
    n = 24 * SR
    t = np.arange(n) / SR
    out = fft_filter(nr.standard_normal(n), lp=120) * 0.35
    for _ in range(22):
        start = r.uniform(0, 23.5)
        f = r.uniform(900, 2200)
        c = layer('sine', f * 1.6, f, 0.09, attack=0.002, decay_pow=2.5, vol=r.uniform(0.15, 0.35))
        for e, g in ((0, 1), (0.23, 0.35), (0.47, 0.15), (0.71, 0.06)):
            i0 = int((start + e) * SR) % n
            seg = min(len(c), n - i0)
            out[i0:i0 + seg] += c[:seg] * g
    return out


def amb_castle(nr, r):
    n = 24 * SR
    t = np.arange(n) / SR
    noise = nr.standard_normal(n)
    gust = 0.5 + 0.5 * np.sin(2 * np.pi * t / 8 + 1) * np.sin(2 * np.pi * t / 24)
    wind = fft_filter(noise, lp=700, hp=150) * gust * 0.6
    howl = np.sin(2 * np.pi * np.cumsum(300 + 80 * np.sin(2 * np.pi * t / 6)) / SR) * 0.03 * gust ** 2
    return wind + howl


def loopify(x, xfade_s=1.0):
    """crossfade end into start so the ambience loops without a seam"""
    k = int(xfade_s * SR)
    y = x[:-k].copy()
    ramp = np.linspace(0, 1, k)
    y[:k] = y[:k] * ramp + x[-k:] * (1 - ramp)
    return y


def main():
    os.makedirs(OUT, exist_ok=True)
    count = 0
    for name, (fn, nvar) in EFFECTS.items():
        for v in range(nvar):
            r = random.Random(zlib.crc32(name.encode()) + v * 97)
            nr = np.random.default_rng(zlib.crc32(name.encode()) + v)
            y = fn(r, nr)
            write_ogg(os.path.join(OUT, f'{name}_{v}.ogg'), y, sr=SR, quality=3)
            count += 1
    for name, fn in (('forest', amb_forest), ('cave', amb_cave), ('castle', amb_castle)):
        y = loopify(fn(np.random.default_rng(7), random.Random(7)))
        y = y / (np.max(np.abs(y)) + 1e-9) * 0.7
        write_ogg(os.path.join(OUT, f'amb_{name}.ogg'), y, sr=SR, quality=2)
    print(f'  sfx: {count} effect variations + 3 ambiences')


if __name__ == '__main__':
    main()
