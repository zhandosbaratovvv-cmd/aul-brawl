#!/usr/bin/env python3
"""Regenerate every music track and sound effect of «Наурыз: Жеті дәм».

    python3 tools/audio/build_all.py            # everything
    python3 tools/audio/build_all.py menu boss  # only some tracks / sfx
    python3 tools/audio/build_all.py --sfx      # only sound effects (--music: only music)

All audio is synthesized by the code in this folder (no samples)."""
import json
import os
import subprocess
import sys
from multiprocessing import Pool

sys.dont_write_bytecode = True  # keep tools/audio free of __pycache__

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MUSIC_DIR = os.path.join(ROOT, "assets", "audio", "music")
SFX_DIR = os.path.join(ROOT, "assets", "audio", "sfx")

import synth as S  # noqa: E402
import music  # noqa: E402
import sfx  # noqa: E402

SR = S.SR


def build_track(name):
    song = music.TRACKS[name]()
    x = song.render()
    path = os.path.join(MUSIC_DIR, name + ".ogg")
    S.write_ogg(path, x, quality=5)
    return name, x.shape[1] / SR, round(S.lufs(x), 2), song.loop


def finish_sfx(y, maxdur=1.5, mindur=0.05):
    """Trim the silent tail (-48 dB), cap the length, fade, peak-normalize to -3 dBFS."""
    y = np.asarray(y, float)
    env = np.abs(y)
    thr = env.max() * 10 ** (-48 / 20)
    idx = np.nonzero(env > thr)[0]
    end = min(idx[-1] + int(0.01 * SR), len(y)) if len(idx) else len(y)
    y = y[:end].copy()
    n = int(maxdur * SR)
    if len(y) > n:
        y = y[:n]
    f = min(int(0.06 * SR), len(y) // 3)
    y[-f:] *= np.linspace(1, 0, f) ** 2
    if len(y) < int(mindur * SR):
        y = np.concatenate([y, np.zeros(int(mindur * SR) - len(y) + 64)])
    return S.sfx_master(y, -3.0)


def build_sfx(name):
    y = finish_sfx(getattr(sfx, name)())
    S.write_ogg(os.path.join(SFX_DIR, name + ".ogg"), y, quality=4)
    return name, len(y) / SR


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,sample_rate,channels:format=duration",
                          "-of", "json", path], capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    st = j["streams"][0]
    return st["codec_name"], int(st["sample_rate"]), int(st["channels"]), float(j["format"]["duration"])


def decode(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-acodec", "pcm_f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def seam_check(path, channels=2):
    """Loop-seam click test on the DECODED file (end -> start joined):
    1) sample jump across the seam vs the 99.5th percentile of normal steps;
    2) 2nd-difference spike at the seam vs its own +-90 ms neighbourhood and
       vs the 99.9th percentile of the whole track (a click is a HF spike)."""
    x = decode(path).reshape(-1, channels).T.astype(float)
    W = 4096
    joined = np.concatenate([x[:, -W:], x[:, :W]], axis=1)
    d2 = np.abs(np.diff(joined, 2, axis=1)).max(0)
    spike = d2[W - 6:W + 4].max()
    local = np.concatenate([d2[:W - 64], d2[W + 64:]]).max()
    glob = np.percentile(np.abs(np.diff(x, 2, axis=1)).max(0), 99.9)
    jump = np.abs(x[:, 0] - x[:, -1]).max()
    typ = np.percentile(np.abs(np.diff(x, axis=1)).max(0), 99.5)
    click = jump > 2.5 * typ or spike > max(1.5 * local, 2.0 * glob)
    return dict(jump=jump, typ=typ, spike=spike, local=local, glob=glob, click=click, n=x.shape[1])


def main(argv):
    os.makedirs(MUSIC_DIR, exist_ok=True)
    os.makedirs(SFX_DIR, exist_ok=True)
    want = set(a for a in argv if not a.startswith("--"))
    tracks = [t for t in music.TRACKS if (not want or t in want) and "--sfx" not in argv]
    sfxs = [s for s in sfx.SFX if (not want or s in want) and "--music" not in argv]
    with Pool(min(4, os.cpu_count() or 1)) as pool:
        res_t = pool.map(build_track, tracks, chunksize=1)
        res_s = pool.map(build_sfx, sfxs)
    for r in res_t:
        print("music %-16s %6.1fs  LUFS %.1f  loop=%s" % r)
    print("sfx built:", len(res_s))
    ok = verify()
    write_readme()
    return 0 if ok else 1


def verify():
    ok = True
    print("\n== verification ==")
    total = 0
    for name in music.TRACKS:
        p = os.path.join(MUSIC_DIR, name + ".ogg")
        if not os.path.exists(p):
            print("MISSING", p)
            ok = False
            continue
        codec, sr, ch, dur = probe(p)
        total += os.path.getsize(p)
        line = "%-16s %s %d Hz ch=%d %.2fs %.2f MB" % (name, codec, sr, ch, dur, os.path.getsize(p) / 1e6)
        if codec != "vorbis" or sr != SR or ch != 2 or not (55 <= dur <= 100):
            ok = False
            line += "  <-- BAD FORMAT/DURATION"
        if name != "victory":
            c = seam_check(p)
            line += "  seam: jump %.4f (typ %.4f), d2 spike %.4f (local %.4f, p99.9 %.4f)" % (
                c["jump"], c["typ"], c["spike"], c["local"], c["glob"])
            if c["click"]:
                ok = False
                line += "  <-- CLICK?"
            else:
                line += "  OK"
        print(line)
    print("total music size: %.2f MB" % (total / 1e6))
    stot = 0
    for name in sfx.SFX:
        p = os.path.join(SFX_DIR, name + ".ogg")
        if not os.path.exists(p):
            print("MISSING", p)
            ok = False
            continue
        codec, sr, ch, dur = probe(p)
        stot += os.path.getsize(p)
        pk = np.max(np.abs(decode(p)))
        if codec != "vorbis" or sr != SR or ch != 1 or not (0.05 <= dur <= 1.55) or pk < 0.3:
            ok = False
            print("BAD sfx", name, codec, sr, ch, dur, pk)
    print("sfx: %d files, %.2f MB, all ok=%s" % (len(sfx.SFX), stot / 1e6, ok))
    return ok


def write_readme():
    L = ["# Audio — «Наурыз: Жеті дәм»", "",
         "**All audio in this folder is original and was synthesized entirely by code** in `tools/audio/` "
         "(numpy/scipy DSP: Karplus–Strong домбыра incl. overdriven power chords, bowed additive қобыз, "
         "breathy сыбызғы, шаңқобыз jaw harp, frame drum / дауылпаз, drum kit, plucked/synth bass, "
         "polyBLEP chiptune pulse/triangle voices, celesta/glockenspiel/marimba/music-box mallets, "
         "synth brass, string and choir pads, wind). No recordings, samples or third-party sounds are used, "
         "and all melodies were composed for this game. License: same as the game.", "",
         "Style note: the music and effects are inspired by the feel of classic 2D sandbox-adventure "
         "soundtracks (texture, tempo, structure: catchy lead over a clean 4-6 voice mix, strummed rhythm, "
         "root-fifth bass, punchy kit, a quiet chiptune doubling; short punchy slightly lo-fi effects). "
         "All melodies are original; nothing is quoted from any existing game.", "",
         "Regenerate everything (deterministic, fixed seeds):", "", "```", "python3 tools/audio/build_all.py", "```", "",
         "Format: OGG Vorbis 44.1 kHz. Music: stereo, q5, ~-16 LUFS, peaks <= -1 dBFS. "
         "SFX: mono, q4, peaks ~-3 dBFS.", "",
         "Music tracks except `victory.ogg` are seamless whole-file loops (the reverb/note tail is wrapped "
         "into the head, ambience is crossfaded; the 1-2 bar intro doubles as the turnaround). Enable *Loop* "
         "in the Godot import settings for them (loop offset 0). `boss_final.ogg` contains three escalating "
         "sections at 0 s, 32 s and 60.8 s (seek there to jump to a phase).", "",
         "## Music (`music/`)", "", "| File | Duration | Loops | Description |", "|---|---|---|---|"]
    for name in music.TRACKS:
        p = os.path.join(MUSIC_DIR, name + ".ogg")
        dur = probe(p)[3] if os.path.exists(p) else 0
        L.append("| `%s.ogg` | %.1f s | %s | %s |" % (name, dur, "no" if name == "victory" else "yes",
                                                      music.DESCRIPTIONS[name]))
    L += ["", "## Sound effects (`sfx/`)", "", "| File | Duration | Description |", "|---|---|---|"]
    for name in sfx.SFX:
        p = os.path.join(SFX_DIR, name + ".ogg")
        dur = probe(p)[3] if os.path.exists(p) else 0
        L.append("| `%s.ogg` | %.2f s | %s |" % (name, dur, sfx.DESCRIPTIONS[name]))
    L.append("")
    with open(os.path.join(ROOT, "assets", "audio", "README.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
