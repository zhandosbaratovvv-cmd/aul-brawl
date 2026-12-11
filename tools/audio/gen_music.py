"""Six original looping tracks written as code, rendered to OGG.

menu   - D major, 84 bpm : calm, epic, inviting (harp, flute, strings, bells, timpani)
forest - G major, 124 bpm: bright and bouncy (chip lead + flute, pizzicato, light drums)
cave   - A minor, 88 bpm : mysterious, echoing bells and plucks, deep pad
castle - D minor, 112 bpm: dark, tense (string ostinato, organ, brass, timpani)
boss   - E minor, 152 bpm: fast, driving (drums, saw bass, chip lead, brass, arps)
camp   - F major, 3/4, 96 bpm: cosy waltz (harp, flute, soft pad, bells)
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from synth import Song, write_ogg  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'music')


# =================================================================== MENU
def menu():
    s = Song(84, 4)
    intro, A, B, A2, outro = ['D', 'G/D', 'D', 'A'], ['D', 'A/C#', 'Bm', 'G', 'D', 'A/C#', 'G', 'A'], \
        ['Bm', 'G', 'D', 'A', 'Bm', 'G', 'Em', 'A'], ['D', 'A/C#', 'Bm', 'G', 'Em', 'G', 'A', 'D'], ['G', 'A', 'Bm', 'A']
    s.set_chords(0, intro + A + B + A2 + outro)
    total = 32
    # harp arpeggios throughout
    s.arp('harp', 'pluck', 0, total, 0.5, [0, 2, 4, 5, 3, 4, 2, 1], vel=0.45, low=55, high=86)
    # strings pad
    s.pad('pad', 'strings', 2, total - 2, vel=0.5, low=52, high=67)
    # bass
    s.bassline('bass', 'bass', 4, total - 4, [(0, 2, 0), (2, 1.5, 5), (3.5, 0.5, 0)], vel=0.55)
    # bells intro
    s.melody('bell', 'bell', 0, 'A5:2 F#5:2 | B5:2 G5:2 | A5:2 F#5:1 D5:1 | E5:4', vel=0.5)
    melA = ('F#5:1.5 E5:.5 D5:1 A4:1 | E5:1.5 F#5:.5 E5:1 C#5:1 | D5:1.5 C#5:.5 B4:1 F#4:1 | G4:1 A4:1 B4:1 D5:1 | '
            'F#5:1.5 E5:.5 D5:1 A5:1 | A5:1.5 G5:.5 F#5:1 E5:1 | D5:1 B4:1 E5:1 D5:.5 B4:.5 | C#5:3 -:1')
    s.melody('flute', 'flute', 4, melA, vel=0.75)
    melB = ('B4:1 C#5:1 D5:1.5 E5:.5 | D5:1 B4:1 G4:2 | A4:1 B4:1 C#5:1 D5:1 | E5:3 -:1 | '
            'F#5:1 E5:1 D5:1.5 C#5:.5 | B4:1 D5:1 G5:2 | G5:1 F#5:1 E5:1 D5:1 | C#5:1 D5:.5 E5:.5 A4:2')
    s.melody('lead2', 'strings', 12, melB, vel=0.9)
    s.melody('flute', 'flute', 12, melB, vel=0.45, transpose=12)
    melA2 = ('F#5:1.5 E5:.5 D5:1 A4:1 | E5:1.5 F#5:.5 E5:1 C#5:1 | D5:1.5 C#5:.5 B4:1 F#4:1 | G4:1 A4:1 B4:1 D5:1 | '
             'G5:1.5 F#5:.5 E5:1 B4:1 | D5:1.5 E5:.5 G5:1 B5:1 | A5:2 G5:1 E5:1 | F#5:3 -:1')
    s.melody('flute', 'flute', 20, melA2, vel=0.8)
    s.melody('bell', 'bell', 20, melA2, vel=0.25, transpose=12)
    s.melody('flute', 'flute', 28, 'B4:2 D5:2 | C#5:2 E5:2 | D5:2 F#5:2 | E5:2 C#5:2', vel=0.6)
    # timpani & cymbals
    for bar in (4, 12, 20):
        s.drums('perc', bar, 1, {'crash': 'x...............', 'timp': 'x.......x.......'}, vel=0.7)
    s.drums('perc', 12, 8, {'timp': 'x.......o.......'}, vel=0.6)
    s.drums('perc', 19, 1, {'timp': '........x.x.xxxx'}, vel=0.5)
    s.drums('perc', 20, 8, {'kick': 'x.......o.......', 'shaker': '..o...o...o...o.'}, vel=0.6)
    mix = {
        'harp': dict(gain=0.8, pan=-0.3, rev=0.5, rev_time=2.6),
        'pad': dict(gain=0.7, lp=2600, rev=0.6, rev_time=3.0),
        'bass': dict(gain=0.8, lp=900),
        'bell': dict(gain=0.6, pan=0.35, rev=0.6, rev_time=3.0),
        'flute': dict(gain=0.9, pan=0.1, rev=0.45, rev_time=2.6),
        'lead2': dict(gain=0.8, lp=3500, rev=0.5, rev_time=2.6),
        'perc': dict(gain=0.8, rev=0.35, rev_time=2.2),
    }
    return s, total, mix


# =================================================================== FOREST
def forest():
    s = Song(124, 4)
    intro = ['G', 'C', 'G', 'D']
    A = ['G', 'D', 'Em', 'C', 'G', 'D', 'C', 'D']
    B = ['Em', 'C', 'G', 'D', 'Em', 'C', 'Am', 'D']
    C = ['C', 'D', 'Bm', 'Em', 'Am', 'D', 'G', 'D']
    turn = ['C', 'D', 'C', 'D']
    s.set_chords(0, intro + A + A + B + C + A + turn)
    total = 48
    melA = ('D5:.5 G5:.5 B5:.5 A5:.5 G5:1 D5:1 | F#5:.5 A5:.5 F#5:.5 E5:.5 D5:2 | E5:.5 G5:.5 B5:.5 A5:.5 G5:1 E5:.5 F#5:.5 | G5:1.5 E5:.5 C5:2 | '
            'D5:.5 G5:.5 B5:.5 D6:.5 B5:1 G5:1 | A5:.5 F#5:.5 A5:.5 D6:.5 C6:1 A5:1 | G5:.5 E5:.5 G5:.5 C6:.5 B5:.5 A5:.5 G5:.5 E5:.5 | F#5:1 A5:1 D5:2')
    harmA = ('B4:.5 D5:.5 G5:.5 F#5:.5 D5:1 B4:1 | D5:.5 F#5:.5 D5:.5 C#5:.5 A4:2 | B4:.5 E5:.5 G5:.5 F#5:.5 E5:1 B4:.5 D5:.5 | E5:1.5 C5:.5 G4:2 | '
             'B4:.5 D5:.5 G5:.5 B5:.5 G5:1 D5:1 | F#5:.5 D5:.5 F#5:.5 A5:.5 A5:1 F#5:1 | E5:.5 C5:.5 E5:.5 G5:.5 G5:.5 F#5:.5 E5:.5 C5:.5 | D5:1 F#5:1 A4:2')
    melB = ('B4:1.5 E5:.5 G5:1 F#5:1 | E5:1.5 D5:.5 C5:1 E5:1 | D5:1.5 B4:.5 G4:1 B4:1 | A4:3 -:1 | '
            'B4:1.5 E5:.5 G5:1 B5:1 | A5:1.5 G5:.5 E5:1 C6:1 | B5:1 A5:1 G5:1 E5:1 | F#5:2 A5:2')
    melC = 'E6:1 G5:1 C6:2 | F#6:1 A5:1 D6:2 | D6:1 F#5:1 B5:2 | G6:1 B5:1 E6:2 | C6:1 E6:1 A6:2 | F#6:1 D6:1 A5:2 | B5:1 D6:1 G6:2 | F#6:4'
    turn_m = ('C5:.5 E5:.5 G5:.5 C6:.5 B5:.5 A5:.5 G5:.5 F#5:.5 | D5:.5 F#5:.5 A5:.5 D6:.5 C6:.5 A5:.5 F#5:.5 D5:.5 | '
              'C5:.5 E5:.5 G5:.5 C6:.5 B5:.5 A5:.5 G5:.5 E5:.5 | D5:.5 F#5:.5 A5:.5 D6:.5 F#6:1 -:1')
    # intro: pizz + bells
    s.melody('bell', 'bell', 0, 'B5:1 D6:1 G6:2 | E6:1 G6:1 C6:2 | B5:1 G5:1 D6:2 | A5:2 F#5:2', vel=0.5)
    s.melody('lead', 'lead', 4, melA, vel=0.55)
    s.melody('flute', 'flute', 4, melA, vel=0.35, transpose=-12)
    s.melody('lead', 'lead', 12, melA, vel=0.55)
    s.melody('flute', 'flute', 12, harmA, vel=0.5)
    s.melody('flute', 'flute', 20, melB, vel=0.8)
    s.melody('bell', 'bell', 20, melB, vel=0.2, transpose=12)
    s.melody('bell', 'bell', 28, melC, vel=0.55)
    s.melody('lead', 'lead', 36, melA, vel=0.6)
    s.melody('flute', 'flute', 36, harmA, vel=0.5)
    s.melody('bell', 'bell', 36, melA, vel=0.18, transpose=12)
    s.melody('lead', 'chip', 44, turn_m, vel=0.6)
    # accompaniment
    s.arp('pizz', 'pizz', 0, total, 0.5, [0, 2, 1, 2], vel=0.55, low=55, high=79)
    s.bassline('bass', 'bass', 0, total, [(0, 0.9, 0), (1, 0.4, 5), (1.5, 0.4, 8), (2, 0.9, 0), (3, 0.5, 5), (3.5, 0.4, 3)], vel=0.6)
    s.pad('pad', 'strings', 20, 16, vel=0.35, low=55, high=69)
    groove = {'kick': 'x.....x.x.......', 'snare': '....x.......x...', 'hat': 'o.o.o.o.o.o.o.o.', 'shaker': '.o.o.o.o.o.o.o.o'}
    s.drums('drums', 4, 16, groove, vel=0.7)
    s.drums('drums', 20, 8, {'kick': 'x.......x.......', 'snare': '....o.......o...', 'shaker': 'o.o.o.o.o.o.o.o.'}, vel=0.6)
    s.drums('drums', 28, 8, {'hat': '..o...o...o...o.', 'kick': 'x...............'}, vel=0.5)
    s.drums('drums', 36, 12, groove, vel=0.75)
    for bar in (4, 20, 36):
        s.drums('drums', bar, 1, {'crash': 'x...............'}, vel=0.6)
    s.drums('drums', 35, 1, {'tom_hi': '........x.x.', 'tom': '............x.x.'}, vel=0.6)
    mix = {
        'lead': dict(gain=0.55, lp=5000, pan=0.15, rev=0.3, rev_time=1.6),
        'flute': dict(gain=0.8, pan=-0.2, rev=0.35, rev_time=1.8),
        'bell': dict(gain=0.6, pan=0.3, rev=0.4, rev_time=2.0),
        'pizz': dict(gain=0.7, pan=-0.35, rev=0.3, rev_time=1.6),
        'bass': dict(gain=0.85, lp=1200),
        'pad': dict(gain=0.6, lp=2500, rev=0.5, rev_time=2.4),
        'drums': dict(gain=0.75, rev=0.15, rev_time=1.2),
    }
    return s, total, mix


# =================================================================== CAVE
def cave():
    s = Song(88, 4)
    intro = ['Am', 'Am', 'F', 'E']
    A = ['Am', 'F', 'Dm', 'E', 'Am', 'F', 'G', 'E']
    B = ['F', 'G', 'Am', 'Am', 'Dm', 'Em', 'F', 'E']
    A2 = ['Am', 'F', 'Dm', 'E', 'Am', 'F', 'E', 'Am']
    outro = ['F', 'E', 'Am', 'E']
    s.set_chords(0, intro + A + B + A2 + outro)
    total = 32
    melA = 'E5:1.5 A5:.5 B5:1 C6:1 | A5:3 -:1 | F5:1.5 E5:.5 D5:1 F5:1 | G#5:2 E5:2 | C6:1.5 B5:.5 A5:1 E5:1 | F5:1 A5:1 C6:2 | B5:1.5 D6:.5 B5:1 G5:1 | G#5:3 -:1'
    melB = 'C5:2 A4:2 | D5:2 B4:2 | E5:1.5 D5:.5 C5:1 B4:1 | A4:4 | F5:2 D5:2 | G5:2 E5:2 | A5:1.5 G5:.5 F5:1 E5:1 | E5:2 G#4:2'
    melA2 = 'E5:1.5 A5:.5 B5:1 C6:1 | A5:3 -:1 | F5:1.5 E5:.5 D5:1 F5:1 | G#5:2 E5:2 | C6:1.5 B5:.5 A5:1 E5:1 | F5:1 A5:1 C6:2 | B5:1 G#5:1 E5:1 D5:1 | C5:2 A4:2'
    s.melody('bell', 'bell', 0, 'A5:3 E5:1 | C6:4 | A5:2 F5:2 | G#5:2 B5:2', vel=0.45)
    s.melody('bell', 'bell', 4, melA, vel=0.6)
    s.melody('flute', 'flute', 12, melB, vel=0.7)
    s.melody('bell', 'bell', 20, melA2, vel=0.55)
    s.melody('flute', 'flute', 20, melA2, vel=0.35, transpose=-12)
    s.melody('bell', 'bell', 28, 'F5:2 A5:2 | G#5:2 B5:2 | A5:2 E5:2 | B4:2 G#4:2', vel=0.45)
    s.arp('pluck', 'pluck', 0, total, 0.5, [0, 4, 2, 5, 1, 4, 2, 3], vel=0.35, low=57, high=81)
    s.pad('pad', 'strings', 0, total, vel=0.45, low=45, high=60)
    s.bassline('bass', 'bass', 4, total - 4, [(0, 3.8, 0)], vel=0.5)
    s.drums('perc', 12, 16, {'tom': 'x...............', 'timp': '........o.......'}, vel=0.5)
    s.drums('perc', 20, 8, {'shaker': '..o...o...o...o.'}, vel=0.5)
    mix = {
        'bell': dict(gain=0.75, pan=0.25, echo=0.75, echo_fb=0.45, echo_mix=0.45, rev=0.8, rev_time=4.0, rev_lp=5000),
        'flute': dict(gain=0.8, pan=-0.15, echo=0.75, echo_fb=0.35, echo_mix=0.3, rev=0.8, rev_time=4.0, rev_lp=4500),
        'pluck': dict(gain=0.7, pan=-0.3, echo=1.5, echo_fb=0.4, echo_mix=0.35, rev=0.7, rev_time=4.0, rev_lp=4000),
        'pad': dict(gain=0.7, lp=1400, rev=0.9, rev_time=4.5, rev_lp=3000),
        'bass': dict(gain=0.75, lp=500),
        'perc': dict(gain=0.7, lp=3000, rev=0.8, rev_time=4.0),
    }
    return s, total, mix


# =================================================================== CASTLE
def castle():
    s = Song(112, 4)
    intro = ['Dm', 'Dm', 'Bb', 'A']
    A = ['Dm', 'Bb', 'Gm', 'A', 'Dm', 'Bb', 'C', 'A']
    B = ['Gm', 'Dm', 'Bb', 'F', 'Gm', 'Dm', 'Bb', 'A']
    C = ['Dm', 'C', 'Bb', 'A', 'Dm', 'C', 'Bb', 'A']
    A2 = ['Dm', 'Bb', 'Gm', 'A', 'Dm', 'Bb', 'A', 'Dm']
    s.set_chords(0, intro + A + B + C + A2)
    total = 36
    melA = ('D4:1.5 A4:.5 A4:1 F4:1 | Bb4:1.5 A4:.5 G4:1 F4:1 | G4:1.5 Bb4:.5 D5:1 C5:.5 Bb4:.5 | A4:2 C#5:2 | '
            'D5:1.5 E5:.5 F5:1 D5:1 | F5:1 E5:.5 D5:.5 Bb4:2 | C5:1 E5:1 G5:1 E5:1 | A4:1 C#5:1 E5:2')
    melB = 'Bb5:2 A5:1 G5:1 | F5:2 D5:2 | D5:1 F5:1 Bb5:1 A5:1 | A5:2 F5:2 | G5:1.5 A5:.5 Bb5:1 D6:1 | C6:1 A5:1 F5:2 | D5:1 F5:1 Bb5:1 G5:1 | A5:2 C#6:2'
    melC = ('D5:.5 E5:.5 F5:1 A5:1 F5:1 | E5:.5 F5:.5 G5:1 C6:1 G5:1 | F5:.5 G5:.5 A5:1 D6:1 Bb5:1 | A5:1 G5:.5 F5:.5 E5:1 C#5:1 | '
            'D5:.5 E5:.5 F5:1 A5:1 F5:1 | E5:.5 F5:.5 G5:1 C6:1 G5:1 | F5:.5 G5:.5 A5:1 D6:1 Bb5:1 | A5:2 C#6:1 E6:1')
    melA2 = melA.rsplit('|', 2)[0] + '| A4:1 C#5:1 E5:1 G5:1 | D5:4'
    s.melody('brass', 'brass', 4, melA, vel=0.8)
    s.melody('strhi', 'strings', 12, melB, vel=0.8)
    s.melody('brass', 'brass', 20, melC, vel=0.8)
    s.melody('strhi', 'strings', 20, melC, vel=0.6)
    s.melody('brass', 'brass', 28, melA2, vel=0.85)
    s.melody('bell', 'bell', 28, melA2, vel=0.2, transpose=12)
    # string ostinato: root-root-fifth-root 8ths
    s.arp('ostinato', 'stacc', 0, total, 0.5, [0, 0, 2, 0, 1, 0, 2, 0], vel=0.7, low=50, high=74)
    s.pad('organ', 'organ', 0, total, vel=0.55, low=50, high=65)
    s.bassline('bass', 'bass', 4, total - 4, [(0, 1.5, 0), (1.5, 0.5, 0), (2, 1.5, 0), (3.5, 0.5, 5)], vel=0.6, octave=1)
    s.drums('perc', 0, 4, {'timp': 'x.......x.......'}, vel=0.6)
    s.drums('perc', 4, 16, {'timp': 'x.......x.......', 'kick': 'x.......x.......', 'snare': '............o...'}, vel=0.7)
    s.drums('perc', 20, 8, {'timp': 'x...x...x...x...', 'snare': 'o.o.x.o.o.o.x.oo', 'kick': 'x.......x.......'}, vel=0.8)
    s.drums('perc', 28, 8, {'timp': 'x.......x.......', 'kick': 'x.......x.......', 'snare': '....o.......o...'}, vel=0.7)
    for bar in (4, 12, 20, 28):
        s.drums('perc', bar, 1, {'crash': 'x...............'}, vel=0.6)
    s.drums('perc', 19, 1, {'snare': 'o.o.o.o.xoxoxxxx'}, vel=0.7)
    mix = {
        'brass': dict(gain=0.7, lp=2200, pan=0.1, rev=0.5, rev_time=2.8),
        'strhi': dict(gain=0.75, lp=4000, pan=-0.15, rev=0.5, rev_time=2.8),
        'ostinato': dict(gain=0.6, lp=3000, pan=-0.25, rev=0.3, rev_time=2.2),
        'organ': dict(gain=0.6, lp=2500, rev=0.7, rev_time=3.5),
        'bass': dict(gain=0.8, lp=700),
        'bell': dict(gain=0.6, pan=0.3, rev=0.6, rev_time=3.0),
        'perc': dict(gain=0.8, rev=0.4, rev_time=2.5),
    }
    return s, total, mix


# =================================================================== BOSS
def boss():
    s = Song(152, 4)
    intro = ['Em', 'Em', 'C', 'B']
    A = ['Em', 'C', 'D', 'B', 'Em', 'C', 'Am', 'B']
    Bs = ['C', 'D', 'Em', 'Em', 'C', 'D', 'B', 'B']
    C = ['Am', 'Em', 'C', 'D', 'Am', 'Em', 'B', 'B']
    brk = ['Em', 'C', 'D', 'B']
    s.set_chords(0, intro + A + A + Bs + C + brk + A)
    total = 48
    melA = ('E5:.5 E5:.5 B5:.5 E5:.5 D6:.5 B5:.5 G5:.5 A5:.5 | G5:1 E5:.5 C5:.5 E5:.5 G5:.5 C6:1 | A5:.5 F#5:.5 D5:.5 F#5:.5 A5:1 D6:1 | '
            'B5:1.5 A5:.5 G5:.5 F#5:.5 D#5:1 | E5:.5 G5:.5 B5:.5 E6:.5 D6:.5 B5:.5 G5:.5 B5:.5 | C6:1 B5:.5 G5:.5 E5:1 G5:1 | '
            'A5:.5 C6:.5 E6:.5 C6:.5 B5:.5 A5:.5 G5:.5 E5:.5 | F#5:1 D#5:1 B4:1 D#5:1')
    melB = 'G5:2 E5:2 | F#5:2 A5:2 | B5:3 G5:1 | E6:4 | G5:1.5 A5:.5 G5:1 E5:1 | F#5:1.5 G5:.5 A5:1 D6:1 | D#6:2 B5:2 | F#5:2 D#5:2'
    melC = ('A5:.5 E5:.5 A5:.5 C6:.5 B5:.5 A5:.5 E5:.5 C5:.5 | B5:.5 G5:.5 E5:.5 G5:.5 B5:1 E6:1 | C6:.5 G5:.5 E5:.5 G5:.5 C6:.5 E6:.5 D6:.5 C6:.5 | '
            'D6:1 A5:.5 F#5:.5 D5:1 F#5:1 | A5:.5 E5:.5 A5:.5 C6:.5 B5:.5 A5:.5 E5:.5 C5:.5 | B5:.5 G5:.5 E5:.5 G5:.5 B5:1 E6:1 | '
            'D#6:.5 B5:.5 F#5:.5 B5:.5 D#6:.5 F#6:.5 E6:.5 D#6:.5 | B5:2 F#5:2')
    s.melody('brass', 'brass', 0, 'E4:4 | E4:2 G4:2 | C5:4 | B4:2 D#5:2', vel=0.7)
    s.melody('lead', 'lead', 4, melA, vel=0.6)
    s.melody('lead', 'lead', 12, melA, vel=0.6)
    s.melody('strhi', 'strings', 12, melA, vel=0.35, transpose=-12)
    s.melody('brass', 'brass', 20, melB, vel=0.8)
    s.melody('strhi', 'strings', 20, melB, vel=0.7, transpose=12)
    s.melody('lead', 'lead', 28, melC, vel=0.6)
    s.melody('lead', 'lead', 40, melA, vel=0.65)
    s.melody('brass', 'brass', 40, melA, vel=0.4, transpose=-12)
    s.arp('arp', 'chip', 0, total, 0.25, [0, 1, 2, 3, 2, 1, 2, 3], vel=0.4, low=64, high=88)
    s.bassline('bass', 'bass_saw', 0, total, [(i * 0.5, 0.45, 0 if i % 4 != 3 else 8) for i in range(8)], vel=0.65, octave=1)
    s.pad('pad', 'strings', 20, 8, vel=0.4, low=52, high=67)
    full = {'kick': 'x...x...x.x.x...', 'snare': '....x.......x...', 'hat': 'x.x.x.x.x.x.x.xo', 'ohat': '..............x.'}
    s.drums('drums', 0, 4, {'kick': 'x.......x.......', 'timp': 'x...............'}, vel=0.8)
    s.drums('drums', 3, 1, {'snare': '........o.o.xxxx'}, vel=0.7)
    s.drums('drums', 4, 32, full, vel=0.85)
    s.drums('drums', 36, 4, {'kick': 'x.......x.......', 'hat': '..x...x...x...x.', 'clap': '....x.......x...'}, vel=0.75)
    s.drums('drums', 39, 1, {'tom_hi': 'x.x.x.x.', 'tom': '........x.x.xxxx'}, vel=0.7)
    s.drums('drums', 40, 8, full, vel=0.9)
    for bar in (4, 12, 20, 28, 40):
        s.drums('drums', bar, 1, {'crash': 'x...............'}, vel=0.7)
    for bar in (11, 19, 27, 47):
        s.drums('drums', bar, 1, {'snare': '............xxxx', 'tom': '........x.x.....'}, vel=0.6)
    mix = {
        'lead': dict(gain=0.5, lp=4200, pan=0.1, rev=0.25, rev_time=1.5),
        'brass': dict(gain=0.7, lp=2500, pan=-0.1, rev=0.3, rev_time=1.8),
        'strhi': dict(gain=0.6, lp=4500, pan=-0.2, rev=0.35, rev_time=1.8),
        'arp': dict(gain=0.32, lp=3000, pan=0.35, echo=0.75, echo_fb=0.3, echo_mix=0.2),
        'bass': dict(gain=0.75, lp=1100),
        'pad': dict(gain=0.5, lp=3000, rev=0.4, rev_time=2.0),
        'drums': dict(gain=0.85, lp=9000, rev=0.12, rev_time=1.0),
    }
    return s, total, mix


# =================================================================== CAMP
def camp():
    s = Song(96, 3)
    intro = ['F', 'Bb', 'F', 'C']
    A = ['F', 'F', 'Bb', 'F', 'Gm', 'C', 'F', 'C', 'F', 'Am', 'Bb', 'F', 'Gm', 'C', 'F', 'F']
    B = ['Dm', 'Am', 'Bb', 'F', 'Gm', 'Dm', 'C', 'C7', 'Dm', 'Am', 'Bb', 'F', 'Bb', 'C', 'F', 'C']
    s.set_chords(0, intro + A + B + A)
    total = 52
    melA = ('A4:2 C5:1 | F5:2 E5:1 | D5:2 F5:1 | C5:3 | Bb4:2 D5:1 | G5:2 F5:1 | E5:1 F5:1 A5:1 | G5:3 | '
            'A5:2 G5:1 | E5:2 C5:1 | D5:1 F5:1 Bb5:1 | A5:3 | G5:1 F5:1 D5:1 | E5:1 G5:1 C5:1 | F5:3 | -:3')
    melB = ('F5:2 A5:1 | E5:2 C5:1 | D5:2 F5:1 | C5:3 | Bb4:1 D5:1 G5:1 | F5:2 D5:1 | E5:1 G5:1 C6:1 | Bb5:3 | '
            'A5:2 F5:1 | E5:2 A5:1 | F5:1 D5:1 Bb4:1 | C5:2 A4:1 | D5:2 F5:1 | E5:2 G5:1 | F5:3 | E5:2 C5:1')
    s.melody('bell', 'bell', 0, 'C6:3 | D6:2 F6:1 | C6:2 A5:1 | G5:3', vel=0.45)
    s.melody('flute', 'flute', 4, melA, vel=0.75)
    s.melody('flute', 'flute', 20, melB, vel=0.7)
    s.melody('bell', 'bell', 20, melB, vel=0.3, transpose=12)
    s.melody('flute', 'flute', 36, melA, vel=0.75)
    s.melody('bell', 'bell', 36, melA, vel=0.22, transpose=12)
    # waltz accompaniment: bass on 1, harp chord on 2 and 3
    s.bassline('bass', 'bass', 0, total, [(0, 1, 0)], vel=0.5)
    for bar in range(total):
        for beat in (1, 2):
            b = bar * 3 + beat
            _, pcs, _ = s.chord_at(b)
            from synth import voice
            for m in voice(pcs, 57, 70):
                s.note('harp', 'pluck', b, m, 0.9, 0.3)
    s.arp('harp2', 'pluck', 20, 16, 0.5, [0, 2, 4, 2, 1, 3], vel=0.25, low=67, high=86)
    s.pad('pad', 'strings', 4, total - 4, vel=0.3, low=53, high=67, per=3)
    s.drums('perc', 4, total - 4, {'shaker': '..o.o.'}, vel=0.6, steps=6)
    mix = {
        'flute': dict(gain=0.85, pan=0.1, rev=0.5, rev_time=2.4),
        'bell': dict(gain=0.6, pan=0.3, rev=0.55, rev_time=2.6),
        'harp': dict(gain=0.75, pan=-0.25, rev=0.4, rev_time=2.2),
        'harp2': dict(gain=0.6, pan=0.35, rev=0.5, rev_time=2.4),
        'bass': dict(gain=0.75, lp=800),
        'pad': dict(gain=0.55, lp=2000, rev=0.6, rev_time=3.0),
        'perc': dict(gain=0.6, rev=0.3),
    }
    return s, total, mix


TRACKS = {'menu': menu, 'forest': forest, 'cave': cave, 'castle': castle, 'boss': boss, 'camp': camp}

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    only = sys.argv[1:]
    for name, fn in TRACKS.items():
        if only and name not in only:
            continue
        t = time.time()
        song, bars, mix = fn()
        data = song.render(bars, mix)
        write_ogg(os.path.join(OUT, f'{name}.ogg'), data, quality=3)
        print(f'  music {name}: {len(data) / 32000:.1f}s rendered in {time.time() - t:.1f}s')
