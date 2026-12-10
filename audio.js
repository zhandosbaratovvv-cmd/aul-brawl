// Чиптюн через Web Audio: процедурный секвенсор (квадрат/треугольник/шум) + звуковые эффекты
const Audio8 = (() => {
  let ctx = null, master, music, sfx, noiseBuf, sq25, sq12;
  let muted = false;
  let track = null, trackName = null, step = 0, nextT = 0, timer = null;
  const lastPlay = {};

  function init() {
    if (ctx) { if (ctx.state === 'suspended') ctx.resume(); return; }
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    ctx = new AC();
    master = ctx.createGain(); master.gain.value = 0.6; master.connect(ctx.destination);
    music = ctx.createGain(); music.gain.value = 0.32; music.connect(master);
    sfx = ctx.createGain(); sfx.gain.value = 0.55; sfx.connect(master);
    noiseBuf = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate);
    const d = noiseBuf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    const pulse = (duty) => {
      const n = 32, re = new Float32Array(n), im = new Float32Array(n);
      for (let k = 1; k < n; k++) im[k] = (2 / (k * Math.PI)) * Math.sin(k * Math.PI * duty) * 2;
      for (let k = 1; k < n; k++) { re[k] = im[k]; im[k] = 0; }
      return ctx.createPeriodicWave(re, im);
    };
    sq25 = pulse(0.25); sq12 = pulse(0.125);
    if (trackName) { const t = trackName; trackName = null; play(t); }
  }
  const mtof = (m) => 440 * Math.pow(2, (m - 69) / 12);

  function tone(dest, t, freq, dur, type, vol, slide, att = 0.005) {
    const o = ctx.createOscillator();
    const g = ctx.createGain();
    if (type === 'sq25') o.setPeriodicWave(sq25); else if (type === 'sq12') o.setPeriodicWave(sq12); else o.type = type;
    o.frequency.setValueAtTime(freq, t);
    if (slide) o.frequency.exponentialRampToValueAtTime(Math.max(20, slide), t + dur);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(vol, t + att);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g); g.connect(dest);
    o.start(t); o.stop(t + dur + 0.02);
  }
  function noise(dest, t, dur, vol, hp = 1000, lp = 12000, slideLp) {
    const s = ctx.createBufferSource(); s.buffer = noiseBuf;
    const f1 = ctx.createBiquadFilter(); f1.type = 'highpass'; f1.frequency.value = hp;
    const f2 = ctx.createBiquadFilter(); f2.type = 'lowpass'; f2.frequency.setValueAtTime(lp, t);
    if (slideLp) f2.frequency.exponentialRampToValueAtTime(slideLp, t + dur);
    const g = ctx.createGain();
    g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    s.connect(f1); f1.connect(f2); f2.connect(g); g.connect(dest);
    s.start(t, Math.random() * 0.5); s.stop(t + dur + 0.02);
  }

  // ------------------------------------------------------------ композитор
  const SCALES = {
    dorian: [0, 2, 3, 5, 7, 9, 10], minor: [0, 2, 3, 5, 7, 8, 10], harm: [0, 1, 4, 5, 7, 8, 10], major: [0, 2, 4, 5, 7, 9, 11],
    penta: [0, 3, 5, 7, 10], mpenta: [0, 2, 4, 7, 9], hminor: [0, 2, 3, 5, 7, 8, 11],
  };
  const STYLES = {
    menu:     { bpm: 118, root: 50, scale: 'penta', prog: [0, 3, 2, 4], seed: 11, drums: 'gallop', lead: 'sq25' },
    aul:      { bpm: 132, root: 50, scale: 'dorian', prog: [0, 3, 0, 4, 0, 3, 5, 4], seed: 21, drums: 'gallop', lead: 'sq25' },
    steppe:   { bpm: 150, root: 45, scale: 'minor', prog: [0, 5, 3, 4, 0, 5, 6, 4], seed: 37, drums: 'drive', lead: 'sq25' },
    bazar:    { bpm: 140, root: 52, scale: 'harm', prog: [0, 0, 6, 0, 3, 3, 6, 0], seed: 53, drums: 'bounce', lead: 'sq12' },
    mine:     { bpm: 118, root: 48, scale: 'minor', prog: [0, 0, 5, 6, 0, 0, 3, 4], seed: 71, drums: 'heavy', lead: 'sq25' },
    lair:     { bpm: 144, root: 54, scale: 'hminor', prog: [0, 5, 3, 4, 0, 5, 1, 4], seed: 89, drums: 'drive', lead: 'sq25' },
    boss:     { bpm: 168, root: 47, scale: 'hminor', prog: [0, 0, 5, 4, 0, 0, 6, 4], seed: 97, drums: 'heavy', lead: 'sq12' },
    cutscene: { bpm: 96, root: 55, scale: 'mpenta', prog: [0, 3, 1, 4], seed: 5, drums: 'soft', lead: 'triangle' },
    victory:  { bpm: 140, root: 55, scale: 'major', prog: [0, 3, 4, 0], seed: 3, drums: 'drive', lead: 'sq25', once: 2 },
    credits:  { bpm: 126, root: 55, scale: 'major', prog: [0, 5, 3, 4, 0, 5, 3, 4], seed: 7, drums: 'gallop', lead: 'sq25' },
  };
  function compose(name) {
    const st = STYLES[name];
    const rnd = U.seeded(st.seed * 7919);
    const sc = SCALES[st.scale];
    const deg = (d, oct = 0) => { const n = sc.length; const o = Math.floor(d / n); return st.root + sc[((d % n) + n) % n] + 12 * (o + oct); };
    const bars = st.prog.length;
    // мелодия: фраза на 2 такта, повторяется с вариацией (A A' B A'')
    const rhythms = [
      [1, 0, 0, 1, 0, 0, 1, 0, 1, 0, 1, 1, 1, 0, 0, 0],
      [1, 0, 1, 1, 1, 0, 1, 0, 1, 1, 1, 0, 1, 0, 0, 0],
      [1, 0, 0, 0, 1, 0, 1, 1, 1, 0, 0, 0, 1, 0, 1, 0],
      [1, 1, 1, 0, 1, 0, 1, 0, 1, 1, 1, 0, 1, 0, 0, 0],
    ];
    const phraseA = [], phraseB = [];
    const mk = (out, ri) => {
      let cur = 7 + Math.floor(rnd() * 3);
      for (let b = 0; b < 2; b++) {
        const r = rhythms[(ri + b) % rhythms.length];
        for (let s = 0; s < 16; s++) {
          if (!r[s]) { out.push(null); continue; }
          const mv = rnd();
          cur += mv < 0.35 ? 1 : mv < 0.7 ? -1 : mv < 0.85 ? 2 : -2;
          cur = U.clamp(cur, 4, 13);
          out.push(cur);
        }
      }
    };
    mk(phraseA, Math.floor(rnd() * 4));
    mk(phraseB, Math.floor(rnd() * 4));
    const lead = [];
    for (let b = 0; b < bars; b += 2) {
      const src = b % 8 === 4 ? phraseB : phraseA;
      for (let s = 0; s < 32; s++) {
        const v = src[s];
        if (v === null) { lead.push(null); continue; }
        const chord = st.prog[(b + (s >= 16 ? 1 : 0)) % bars];
        let n = v + chord;
        if (s % 8 === 0) { const ct = [chord, chord + 2, chord + 4, chord + 7]; n = ct.reduce((a, c) => (Math.abs(c - n) < Math.abs(a - n) ? c : a), ct[0]) + 7 * Math.round((v - chord) / 7); }
        if (b % 8 === 2 && s > 24) n = chord + 7; // каданс
        lead.push(deg(n, 0));
      }
    }
    const lens = lead.map((n, i) => { if (n === null) return 0; let k = 1; while (i + k < lead.length && lead[i + k] === null && k < 4) k++; return k; });
    return { st, lead, lens, deg, bars };
  }
  function play(name) {
    if (trackName === name) return;
    trackName = name;
    if (!ctx) return;
    track = compose(name);
    step = 0;
    nextT = ctx.currentTime + 0.08;
    if (!timer) timer = setInterval(sched, 25);
  }
  function stop() { trackName = null; track = null; }
  function sched() {
    if (!ctx || !track) return;
    const T = track;
    const sp = 60 / T.st.bpm / 4;
    while (nextT < ctx.currentTime + 0.15) {
      const total = T.bars * 16;
      const s = step % total;
      if (T.st.once && step >= total * T.st.once) { track = null; trackName = null; return; }
      const bar = Math.floor(s / 16), b16 = s % 16;
      const chord = T.st.prog[bar];
      const t = nextT;
      if (!muted) {
        // мелодия
        const n = T.lead[s];
        if (n) tone(music, t, mtof(n), sp * T.lens[s] * 0.95, T.st.lead, 0.16, null, 0.004);
        // бас: домбровый «галоп»
        const gal = [1, 0, 1, 1];
        if (gal[b16 % 4]) {
          const bn = T.deg(chord, -1) - 12 + (b16 % 8 === 6 ? 12 : 0);
          tone(music, t, mtof(bn), sp * 0.9, 'triangle', 0.3);
        }
        // арпеджио
        if (T.st.drums !== 'soft' && b16 % 2 === 1) {
          const ar = [0, 2, 4, 7][(b16 >> 1) % 4];
          tone(music, t, mtof(T.deg(chord + ar, 0) + 12), sp * 0.6, 'sq12', 0.045);
        }
        drums(T.st.drums, b16, t, sp);
      }
      step++;
      nextT += sp;
    }
  }
  function drums(style, s, t, sp) {
    const kick = (v = 0.5) => tone(music, t, 150, 0.12, 'sine', v, 40);
    const snare = (v = 0.18) => noise(music, t, 0.12, v, 1500, 9000);
    const hat = (v = 0.06) => noise(music, t, 0.03, v, 7000, 14000);
    if (style === 'gallop') { if (s % 8 === 0) kick(); if (s % 8 === 4) snare(); if ([0, 2, 3].includes(s % 4)) hat(0.05); }
    else if (style === 'drive') { if (s % 4 === 0) kick(); if (s % 8 === 4) snare(); if (s % 2 === 0) hat(); }
    else if (style === 'bounce') { if (s % 8 === 0 || s % 8 === 3) kick(); if (s % 8 === 4) snare(0.15); if (s % 2) hat(0.05); }
    else if (style === 'heavy') { if (s % 4 === 0 || s % 16 === 10) kick(0.6); if (s % 8 === 4) snare(0.22); if (s % 2 === 0) hat(0.07); }
    else if (style === 'soft') { if (s % 16 === 0) kick(0.25); if (s % 4 === 2) hat(0.025); }
    void sp;
  }

  // ------------------------------------------------------------ эффекты
  function fx(name) {
    if (!ctx || muted) return;
    const now = ctx.currentTime;
    const lim = { hit: 0.045, crit: 0.06, swing: 0.05, ehit: 0.06, hurt: 0.08, rain: 0.12, zap: 0.06, bow: 0.04, thud: 0.05, boom: 0.06 }[name] || 0.02;
    if (lastPlay[name] && now - lastPlay[name] < lim) return;
    lastPlay[name] = now;
    const t = now + 0.005;
    const o = sfx;
    switch (name) {
      case 'hit': noise(o, t, 0.07, 0.35, 400, 5000); tone(o, t, 180, 0.07, 'square', 0.12, 80); break;
      case 'crit': noise(o, t, 0.1, 0.4, 800, 9000); tone(o, t, 880, 0.12, 'sq25', 0.15, 1760); break;
      case 'ehit': noise(o, t, 0.08, 0.25, 200, 3000); break;
      case 'swing': noise(o, t, 0.08, 0.12, 2000, 6000, 1500); break;
      case 'bow': tone(o, t, 900, 0.09, 'triangle', 0.2, 300); break;
      case 'volley': for (let i = 0; i < 4; i++) tone(o, t + i * 0.03, 1000 - i * 80, 0.08, 'triangle', 0.15, 300); break;
      case 'fire': noise(o, t, 0.3, 0.25, 300, 3000, 600); tone(o, t, 300, 0.25, 'sawtooth', 0.08, 900); break;
      case 'boom': noise(o, t, 0.4, 0.5, 60, 2000, 200); tone(o, t, 120, 0.35, 'sine', 0.45, 30); break;
      case 'bigboom': case 'bossdie': noise(o, t, 0.9, 0.6, 40, 2500, 100); tone(o, t, 100, 0.8, 'sine', 0.6, 25); for (let i = 0; i < 5; i++) noise(o, t + 0.15 * i, 0.2, 0.3, 100, 3000); break;
      case 'thud': noise(o, t, 0.15, 0.4, 50, 900); tone(o, t, 90, 0.15, 'sine', 0.35, 40); break;
      case 'slam': noise(o, t, 0.35, 0.55, 40, 1500, 150); tone(o, t, 80, 0.35, 'sine', 0.6, 30); break;
      case 'hurt': tone(o, t, 400, 0.15, 'square', 0.15, 150); break;
      case 'down': [523, 392, 311, 233].forEach((f, i) => tone(o, t + i * 0.12, f, 0.14, 'sq25', 0.15)); break;
      case 'revive': [392, 523, 659, 784].forEach((f, i) => tone(o, t + i * 0.07, f, 0.1, 'sq25', 0.15)); break;
      case 'lvl': [523, 659, 784, 1047, 784, 1047].forEach((f, i) => tone(o, t + i * 0.07, f, 0.12, 'sq25', 0.18)); break;
      case 'ult': tone(o, t, 110, 0.6, 'sawtooth', 0.2, 880); noise(o, t, 0.5, 0.2, 500, 8000, 2000); [523, 659, 784].forEach((f) => tone(o, t + 0.3, f, 0.4, 'sq25', 0.1)); break;
      case 'dodge': noise(o, t, 0.12, 0.12, 1500, 5000, 1000); break;
      case 'dash': noise(o, t, 0.18, 0.2, 800, 8000, 800); tone(o, t, 300, 0.15, 'square', 0.08, 900); break;
      case 'whirl': for (let i = 0; i < 3; i++) noise(o, t + i * 0.08, 0.08, 0.12, 2000, 7000, 1200); break;
      case 'taunt': tone(o, t, 220, 0.35, 'sawtooth', 0.15, 180); tone(o, t, 330, 0.35, 'square', 0.08, 260); break;
      case 'shield': tone(o, t, 1200, 0.3, 'sine', 0.2, 900); tone(o, t, 1800, 0.25, 'sine', 0.1, 1500); break;
      case 'zap': for (let i = 0; i < 4; i++) tone(o, t + i * 0.02, 400 + Math.random() * 1400, 0.03, 'square', 0.08); break;
      case 'laser': tone(o, t, 1600, 0.4, 'sawtooth', 0.12, 200); break;
      case 'flash': noise(o, t, 0.1, 0.3, 5000, 15000); tone(o, t, 2000, 0.15, 'sine', 0.15, 3000); break;
      case 'throw': noise(o, t, 0.12, 0.15, 1000, 4000, 2000); break;
      case 'engine': tone(o, t, 60, 0.5, 'sawtooth', 0.12, 90); break;
      case 'boss': tone(o, t, 70, 0.8, 'sawtooth', 0.25, 50); noise(o, t, 0.6, 0.2, 80, 800); break;
      case 'go': tone(o, t, 784, 0.1, 'sq25', 0.15); tone(o, t + 0.12, 1047, 0.15, 'sq25', 0.15); break;
      case 'baa': { const os = ctx.createOscillator(), lf = ctx.createOscillator(), lg = ctx.createGain(), g = ctx.createGain();
        os.type = 'sawtooth'; os.frequency.value = 380; lf.frequency.value = 22; lg.gain.value = 40; lf.connect(lg); lg.connect(os.frequency);
        g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.15, t + 0.05); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.6);
        os.connect(g); g.connect(o); os.start(t); lf.start(t); os.stop(t + 0.65); lf.stop(t + 0.65); break; }
      case 'equip': tone(o, t, 600, 0.06, 'square', 0.1); tone(o, t + 0.06, 900, 0.08, 'square', 0.1); break;
      case 'talent': [660, 880, 1320].forEach((f, i) => tone(o, t + i * 0.05, f, 0.1, 'sq25', 0.12)); break;
      case 'epicdrop': [880, 1175, 1480].forEach((f, i) => tone(o, t + i * 0.06, f, 0.2, 'sine', 0.12)); break;
      case 'legdrop': [523, 659, 784, 1047, 1319, 1568].forEach((f, i) => tone(o, t + i * 0.06, f, 0.3, 'sq25', 0.12)); noise(o, t, 0.6, 0.08, 6000, 15000); break;
      case 'rain': noise(o, t, 0.05, 0.05, 3000, 9000); break;
      case 'pickup0': case 'pickup1': tone(o, t, 700, 0.06, 'square', 0.1); tone(o, t + 0.05, 1050, 0.08, 'square', 0.1); break;
      case 'pickup2': [700, 1050, 1400].forEach((f, i) => tone(o, t + i * 0.05, f, 0.08, 'sq25', 0.12)); break;
      case 'pickup3': [660, 880, 1100, 1320].forEach((f, i) => tone(o, t + i * 0.05, f, 0.12, 'sq25', 0.14)); break;
      case 'pickup4': case 'pickup5': [523, 659, 784, 1047, 784, 1047, 1319].forEach((f, i) => tone(o, t + i * 0.07, f, 0.14, 'sq25', 0.16)); break;
      case 'click': tone(o, t, 1000, 0.03, 'square', 0.06); break;
      case 'blip': tone(o, t, 660, 0.04, 'sq25', 0.06); break;
      default: break;
    }
  }
  function toggleMute() { muted = !muted; if (master) master.gain.value = muted ? 0 : 0.6; return muted; }
  return { init, play, stop, fx, toggleMute, get muted() { return muted; } };
})();
