# Audio — «Наурыз: Жеті дәм»

**All audio in this folder is original and was synthesized entirely by code** in `tools/audio/` (numpy/scipy DSP: Karplus–Strong домбыра incl. overdriven power chords, bowed additive қобыз, breathy сыбызғы, шаңқобыз jaw harp, frame drum / дауылпаз, drum kit, plucked/synth bass, polyBLEP chiptune pulse/triangle voices, celesta/glockenspiel/marimba/music-box mallets, synth brass, string and choir pads, wind). No recordings, samples or third-party sounds are used, and all melodies were composed for this game. License: same as the game.

Style note: the music and effects are inspired by the feel of classic 2D sandbox-adventure soundtracks (texture, tempo, structure: catchy lead over a clean 4-6 voice mix, strummed rhythm, root-fifth bass, punchy kit, a quiet chiptune doubling; short punchy slightly lo-fi effects). All melodies are original; nothing is quoted from any existing game.

Regenerate everything (deterministic, fixed seeds):

```
python3 tools/audio/build_all.py
```

Format: OGG Vorbis 44.1 kHz. Music: stereo, q5, ~-16 LUFS, peaks <= -1 dBFS. SFX: mono, q4, peaks ~-3 dBFS.

Music tracks except `victory.ogg` are seamless whole-file loops (the reverb/note tail is wrapped into the head, ambience is crossfaded; the 1-2 bar intro doubles as the turnaround). Enable *Loop* in the Godot import settings for them (loop offset 0). `boss_final.ogg` contains three escalating sections at 0 s, 32 s and 60.8 s (seek there to jump to a phase).

## Music (`music/`)

| File | Duration | Loops | Description |
|---|---|---|---|
| `menu.ogg` | 74.2 s | yes | Title theme, D major 4/4 ~110 BPM: heroic-hopeful sybyzgy hook, strummed dombra, melancholic kobyz B part. |
| `yurt.ogg` | 67.8 s | yes | Home yurt hub, G major 6/8 ~85 BPM: cozy fingerpicked dombra, soft sybyzgy, brushes, hearth crackle. |
| `biome1_bulak.ogg` | 80.8 s | yes | Frozen springs / ice caves, E minor ~95 BPM: celesta ostinato, glockenspiel, kobyz lead, light percussion. |
| `biome2_tuz.ogg` | 69.8 s | yes | Salt mines, A minor ~110 BPM: marimba ostinato, palm-muted dombra, low toms and pick clanks, kobyz. |
| `biome3_diirmen.ogg` | 75.6 s | yes | Abandoned village & mill, D dorian 3/4 waltz ~100 BPM: kobyz lead, music box, mill creaks. |
| `biome4_dala.ogg` | 76.2 s | yes | Winter steppe & kurgans, A mixolydian ~126 BPM: galloping dombra, sybyzgy lead, full kit, wind. |
| `biome5_shatqal.ogg` | 72.0 s | yes | Wolf gorge, B minor ~120 BPM: driving toms, palm-muted dombra, kobyz melody and wolf howls. |
| `biome6_zhailau.ogg` | 73.2 s | yes | Cloud plateau of white mares, G lydian ~118 BPM: airy sybyzgy, glockenspiel sparkles, light kit. |
| `biome7_saray.ogg` | 76.8 s | yes | Ice palace, F# minor ~100 BPM: kobyz over choir pads, music-box arpeggios, timpani. |
| `passage.ogg` | 68.6 s | yes | Calm safe-zone interlude with Qydyr ata, F major 3/4: sybyzgy with throat-hum drone, dombra, celesta. |
| `boss.ogg` | 57.0 s | yes | Boss fight, E minor 160 BPM: overdriven dombra power chords, double-kick drums, growl bass, kobyz/sybyzgy. |
| `boss_final.ogg` | 89.6 s | yes | Final boss (Zhalmauyz kempir), C harmonic minor 150 BPM, 3 escalating sections: 0-32 s dread, 32-61 s hunt, 61-90 s fury. |
| `victory.ogg` | 64.0 s | no | Nauryz finale, D major 132 BPM: fanfare (callback to the title hook) into a joyful dance. Does not loop. |
| `cutscene.ogg` | 70.9 s | yes | Soft storytelling underscore, A minor 3/4 ~66 BPM: kobyz and sybyzgy over strings, sparse dombra. |

## Sound effects (`sfx/`)

| File | Duration | Description |
|---|---|---|
| `jump.ogg` | 0.12 s | Retro rising blip + air whoosh. |
| `double_jump.ogg` | 0.27 s | Two quick blips, whoosh and sparkle (owl-feather magic). |
| `land.ogg` | 0.18 s | Chunky low thud with snow crunch. |
| `roll.ogg` | 0.22 s | Snappy cloth/air whoosh. |
| `step1.ogg` | 0.06 s | Crunchy snow footstep A. |
| `step2.ogg` | 0.06 s | Crunchy snow footstep B. |
| `ledge_grab.ogg` | 0.06 s | Hand slap on icy ledge. |
| `climb.ogg` | 0.14 s | Two quick grip taps with rustle. |
| `slash1.ogg` | 0.14 s | Snappy blade swish (combo 1). |
| `slash2.ogg` | 0.14 s | Snappy blade swish (combo 2). |
| `slash3_heavy.ogg` | 0.26 s | Heavy finisher swing with low impact. |
| `thrust.ogg` | 0.13 s | Spear thrust with metal shink. |
| `heavy_swing.ogg` | 0.32 s | Low heavy weapon whoosh (axe/mace). |
| `whip_crack.ogg` | 0.12 s | Kamshy whip whoosh and crack. |
| `hit_flesh.ogg` | 0.13 s | Crunchy icy impact on a snow creature. |
| `hit_crit.ogg` | 0.19 s | Critical hit: punchy crunch with bright ting. |
| `hit_ice_shatter.ogg` | 0.29 s | Ice shattering into glassy shards. |
| `enemy_death_snow.ogg` | 0.34 s | Enemy bursts into snow and ice with a falling sparkle. |
| `player_hurt.ogg` | 0.10 s | Retro 'oof' blip with thump. |
| `player_death.ogg` | 1.21 s | Falling chip arpeggio, low dombra note and thud. |
| `parry.ogg` | 0.19 s | Bright metallic parry clang. |
| `block.ogg` | 0.10 s | Dull shield clunk. |
| `bow_draw.ogg` | 0.28 s | Short bow creak under tension. |
| `bow_release.ogg` | 0.17 s | Bowstring twang and arrow whoosh. |
| `arrow_hit.ogg` | 0.08 s | Arrow thunk with shaft wobble. |
| `dombra_wave.ogg` | 0.55 s | Dombra chord strum with a sweeping retro zap. |
| `kobyz_spirit.ogg` | 0.87 s | Ghostly kobyz wail with zap shimmer. |
| `flute_notes.ogg` | 0.72 s | Three quick sybyzgy notes. |
| `drum_boom.ogg` | 0.60 s | Dauylpaz war drum boom. |
| `explosion_fire.ogg` | 0.75 s | Lo-fi fiery explosion. |
| `trap_snap.ogg` | 0.08 s | Steel trap (qaqpan) snapping shut. |
| `eagle_screech.ogg` | 0.66 s | Berkut eagle screech. |
| `asyk_throw.ogg` | 0.15 s | Asyk bone thrown: whoosh and click. |
| `freeze.ogg` | 0.31 s | Retro zap with crystallizing tinkles. |
| `burn.ogg` | 0.40 s | Ignition zap with fire whoosh and crackle. |
| `poison.ogg` | 0.40 s | Bubbly poison blips. |
| `stun.ogg` | 0.36 s | Dizzy warbling chirp. |
| `heal_tea.ogg` | 0.68 s | Tea pouring then a warm three-note chime. |
| `pickup_coin.ogg` | 0.17 s | Bright two-note coin pling. |
| `pickup_nur.ogg` | 0.21 s | Three-note nur (light essence) pling. |
| `pickup_item.ogg` | 0.32 s | Sparkly item chime. |
| `tumar_pickup.ogg` | 0.73 s | Sparkly tumar (power scroll) chime arpeggio with soft choir. |
| `chest_open.ogg` | 0.62 s | Short creak, latch pop and sparkle. |
| `door_open.ogg` | 0.54 s | Wooden door creak and thud. |
| `door_locked.ogg` | 0.16 s | Locked door rattle. |
| `rune_unlock.ogg` | 0.65 s | Rising retro arpeggio with bells. |
| `menu_move.ogg` | 0.05 s | Tiny UI pop. |
| `menu_select.ogg` | 0.15 s | UI pop + rising two-note pling. |
| `menu_back.ogg` | 0.14 s | UI pop + falling two-note pling. |
| `boss_roar.ogg` | 1.20 s | Deep monstrous roar over a low brass stinger. |
| `boss_telegraph.ogg` | 0.66 s | Dramatic low brass warning stinger with timpani. |
| `shop_buy.ogg` | 0.35 s | Coin plings with a dombra pluck. |
| `curse.ogg` | 1.06 s | Dark low brass swell with falling zap. |
| `wall_break.ogg` | 0.34 s | Breakable wall crumbling into rubble. |
| `teleport.ogg` | 0.61 s | Rising retro zap with shimmer. |
| `level_up.ogg` | 0.72 s | Rising arpeggio with bells and dombra. |
| `dive_impact.ogg` | 0.30 s | Plunge attack heavy ground impact. |
| `food_eat.ogg` | 0.23 s | Two crunchy bites (baursak, kurt). |
| `ui_error.ogg` | 0.17 s | Low double buzz for invalid action. |
