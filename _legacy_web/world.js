// Авторитетная симуляция (крутится только у хоста)
const IN = { UP: 1, DOWN: 2, LEFT: 4, RIGHT: 8, ATK: 16 };
const CNT = { JUMP: 0, J: 1, K: 2, L: 3, U: 4, EQUIP: 5, SKIP: 6, NEXT: 7 };
const TYPE_IDX = { phys: 0, fire: 1, ice: 2, poison: 3, elec: 4 };
const PF = { DOWN: 1, SHIELD: 2, TAUNT: 4, RAGE: 8, IFR: 16, AWAY: 32, TEAM: 64, ASHIELD: 128, CHARGE: 256 };
const EF = { ELITE: 1, BURN: 2, POISON: 4, SLOW: 8, STUN: 16, FLASH: 32, BOSS: 64, WIND: 128, INV: 512 };

class World {
  constructor() {
    this.players = new Map();
    this.enemies = [];
    this.projs = [];
    this.zones = [];
    this.drops = [];
    this.evq = [];
    this.t = 0;
    this.nid = 1;
    this.phase = 'lobby';
    this.levelIdx = 0;
    this.camX = 0;
    this.hintsShown = new Set();
    this.cs = null;
    this.boss = null;
    this.banner = null;
  }

  // ------------------------------------------------------------ события
  emit(ev, to = null) { this.evq.push({ ev, to }); }
  fx(name, x, y, z = 0, f = 1, extra) { this.emit(['fx', name, Math.round(x), Math.round(y), Math.round(z), f, extra || 0]); }
  sfx(name, to = null) { this.emit(['s', name], to); }
  shake(v) { this.emit(['sh', v]); }
  bubble(kind, id, text) { this.emit(['b', kind, id, text]); }
  bannerMsg(text, sub = '', dur = 2.5) { this.emit(['bn', text, sub, dur]); }

  // ------------------------------------------------------------ игроки
  addPlayer(pid, token, name) {
    const p = {
      pid, token, name: name || 'Пацан', cls: null, ready: false, connected: true, inGame: false,
      x: 100, y: 60, z: 0, vz: 0, f: 1, anim: 'idle', state: 'idle', st: null, stT: 0,
      hp: 100, level: 1, xp: 0, talents: {}, talentPts: 0, equip: {}, bag: [], invVer: 1,
      cds: { j: 0, k: 0, l: 0 }, ult: 0, atkCd: 0, atkStep: 0, atkStepT: 0, attacking: null,
      combo: 0, comboT: 0, comboMult: 1, teamMult: 1, buffMult: 1, dr: 0, ifr: 0, dodgeCd: 0,
      buffs: {}, downT: 0, revive: 0, hitCount: 0, kumysT: 10, lastPicked: null,
      inB: 0, inC: [0, 0, 0, 0, 0, 0, 0, 0], lastC: null,
      stats: { dmg: 0, kills: 0, downs: 0, revives: 0, best: null, maxCombo: 0, taken: 0 },
    };
    this.players.set(pid, p);
    return p;
  }
  removePlayer(pid) { this.players.delete(pid); }
  setupHero(p) {
    const st = Loot.starter(p.cls);
    p.equip = { weapon: st.weapon, armor: st.armor, helmet: null, amulet: null, ring: null };
    p.bag = [];
    Combat.derive(p);
    p.hp = p.d.maxHp;
    p.inGame = true;
  }
  spawnLate(p) { // присоединился посреди игры
    const others = [...this.players.values()].filter((q) => q.inGame && q !== p);
    const lvl = others.length ? Math.max(1, Math.round(others.reduce((s, q) => s + q.level, 0) / others.length)) : 1;
    this.setupHero(p);
    p.level = lvl; p.talentPts = lvl - 1;
    const ilvl = this.ml();
    p.equip.weapon = Loot.make('weapon', p.cls, 2, ilvl);
    p.equip.armor = Loot.make('armor', p.cls, 2, ilvl);
    Combat.derive(p); p.hp = p.d.maxHp; p.invVer++;
    this.placeNearTeam(p);
  }
  placeNearTeam(p) {
    const W = CFG.WORLD.W;
    p.x = this.camX + 120 + Math.random() * 60; p.y = 40 + Math.random() * 50; p.z = 0;
    p.state = 'idle'; p.ifr = 1.5;
    void W;
  }
  activePlayers() { return [...this.players.values()].filter((p) => p.inGame && p.connected); }
  alivePlayers() { return this.activePlayers().filter((p) => p.state !== 'down'); }

  // ------------------------------------------------------------ ввод
  input(pid, b, c) {
    const p = this.players.get(pid);
    if (!p) return;
    p.inB = b;
    if (c) p.inC = c;
  }
  pressed(p, i) { return p.lastC && p.inC[i] !== p.lastC[i]; }

  action(pid, a) {
    const p = this.players.get(pid);
    if (!p || !p.inGame) return;
    if (a.a === 'equip') this.equipItem(p, a.id);
    else if (a.a === 'drop') {
      const i = p.bag.findIndex((it) => it.id === a.id);
      if (i >= 0) { p.bag.splice(i, 1); p.invVer++; }
    } else if (a.a === 'talent') this.learnTalent(p, a.id);
    else if (a.a === 'skip') this.voteSkip(p);
  }
  equipItem(p, id) {
    const i = p.bag.findIndex((it) => it.id === id);
    if (i < 0) return;
    const it = p.bag[i];
    const old = p.equip[it.slot];
    p.bag.splice(i, 1);
    if (old) p.bag.splice(i, 0, old);
    p.equip[it.slot] = it;
    const hpFrac = p.hp / p.d.maxHp;
    Combat.derive(p);
    p.hp = Math.max(1, Math.round(p.d.maxHp * hpFrac));
    p.invVer++;
    this.sfx('equip', p.pid);
  }
  learnTalent(p, id) {
    const t = CFG.TALENTS[p.cls].find((x) => x.id === id);
    if (!t || p.talentPts <= 0) return;
    const spent = Object.values(p.talents).reduce((s, v) => s + v, 0);
    const need = t.tier === 1 ? 0 : t.tier === 2 ? 3 : 6;
    if (spent < need || (p.talents[id] || 0) >= t.max) return;
    p.talents[id] = (p.talents[id] || 0) + 1;
    p.talentPts--;
    Combat.derive(p);
    p.invVer++;
    this.sfx('talent', p.pid);
  }

  // ------------------------------------------------------------ фазы
  start() {
    for (const p of this.players.values()) if (p.cls && !p.inGame) this.setupHero(p);
    this.startCutscene(LEVELS[0].intro, () => this.loadLevel(0));
    this.saveHost();
  }
  startCutscene(lines, then) {
    this.phase = 'cutscene';
    this.cs = { lines, i: 0, t: 0, votes: new Set(), then };
    this.enemies = []; this.projs = []; this.zones = [];
  }
  voteSkip(p) {
    if (this.phase !== 'cutscene') return;
    this.cs.votes.add(p.pid);
    const need = this.activePlayers().length;
    if (this.cs.votes.size >= need) this.endCutscene();
  }
  endCutscene() { const then = this.cs.then; this.cs = null; then(); }
  updateCutscene(dt) {
    const cs = this.cs;
    cs.t += dt;
    let adv = false;
    for (const p of this.activePlayers()) {
      if ((this.pressed(p, CNT.NEXT) || this.pressed(p, CNT.JUMP)) && cs.t > 0.35) adv = true;
      if (this.pressed(p, CNT.SKIP)) this.voteSkip(p);
      if (!this.cs) return;
    }
    const line = cs.lines[cs.i];
    const auto = 2.2 + line[1].length * 0.045;
    if (adv || cs.t > auto) {
      cs.i++; cs.t = 0;
      if (cs.i >= cs.lines.length) this.endCutscene();
    }
  }

  loadLevel(i) {
    this.levelIdx = i;
    this.lv = LEVELS[i];
    this.phase = 'play';
    this.camX = 0;
    this.zoneIdx = 0;
    this.zone = null;
    this.enemies = []; this.projs = []; this.zones = []; this.drops = [];
    this.boss = null;
    this.clearT = 0;
    this.wipeT = 0;
    this.levelT = 0;
    this.lastZoneStart = 0;
    let k = 0;
    for (const p of this.players.values()) {
      if (!p.inGame) continue;
      p.x = 80 + k * 40; p.y = 40 + k * 25; p.z = 0; k++;
      p.state = 'idle'; p.hp = p.d.maxHp; p.cds = { j: 0, k: 0, l: 0 }; p.buffs = {};
      p.downT = 0; p.revive = 0;
    }
    this.bannerMsg(`УРОВЕНЬ ${i + 1}`, `${this.lv.name} — ${this.lv.sub}`, 3.5);
    this.emit(['music', this.lv.music]);
    if (i === 0) this.hint('move');
    this.saveHost();
  }
  hint(key) {
    if (this.hintsShown.has(key)) return;
    this.hintsShown.add(key);
    this.emit(['h', key]);
  }
  levelLength() { return this.lv.boss.at + CFG.WORLD.W; }
  ml() {
    const lv = this.lv || LEVELS[0];
    const zs = lv.zones.length;
    return Math.round(U.lerp(lv.ml[0], lv.ml[1], Math.min(1, (this.zoneIdx || 0) / zs)));
  }

  saveHost() {
    try {
      const data = {
        v: CFG.VERSION, levelIdx: this.levelIdx, at: Date.now(), hints: [...this.hintsShown],
        players: [...this.players.values()].filter((p) => p.inGame).map((p) => ({
          token: p.token, name: p.name, cls: p.cls, level: p.level, xp: p.xp, equip: p.equip, bag: p.bag,
          talents: p.talents, talentPts: p.talentPts, stats: p.stats, ult: p.ult,
        })),
      };
      localStorage.setItem('aul_host_save', JSON.stringify(data));
    } catch (e) { /* нет места — не страшно */ }
  }
  restore(save) {
    this.levelIdx = save.levelIdx;
    this.hintsShown = new Set(save.hints || []);
    this.restored = save;
  }
  // восстановить слот из сейва по токену
  applySaved(p, sp) {
    Object.assign(p, { cls: sp.cls, level: sp.level, xp: sp.xp, equip: sp.equip, bag: sp.bag, talents: sp.talents,
      talentPts: sp.talentPts, stats: sp.stats, ult: sp.ult || 0, ready: false });
    p.inGame = true;
    Combat.derive(p); p.hp = p.d.maxHp; p.invVer++;
  }

  // ------------------------------------------------------------ главный тик
  update(dt) {
    this.t += dt;
    for (const p of this.players.values()) if (!p.lastC) p.lastC = p.inC.slice();
    if (this.phase === 'cutscene') this.updateCutscene(dt);
    else if (this.phase === 'play') this.updatePlay(dt);
    for (const p of this.players.values()) p.lastC = p.inC.slice();
  }

  updatePlay(dt) {
    this.levelT += dt;
    const act = this.activePlayers();
    // командный бонус
    for (const p of act) {
      let n = 0;
      if (p.state !== 'down') for (const q of act) if (q !== p && q.state !== 'down' && U.dist(p.x, p.y * 2, q.x, q.y * 2) < CFG.TEAM.radius) n++;
      p.allies = n;
    }
    for (const p of act) this.updatePlayer(p, dt);
    this.updateCamera(dt);
    this.updateZones(dt);
    for (const e of this.enemies) this.updateEnemy(e, dt);
    this.enemies = this.enemies.filter((e) => !e.gone);
    this.updateProjs(dt);
    this.updateGround(dt);
    this.updateDrops(dt);
    this.checkWipe(dt);
    if (this.clearT > 0) {
      this.clearT -= dt;
      if (this.clearT <= 0) this.finishLevel();
    }
  }

  finishLevel() {
    const i = this.levelIdx;
    this.saveHost();
    if (i + 1 < LEVELS.length) {
      this.startCutscene([...LEVELS[i].outro, ...LEVELS[i + 1].intro], () => this.loadLevel(i + 1));
    } else {
      this.startCutscene(LEVELS[i].outro, () => {
        this.phase = 'credits';
        this.emit(['music', 'credits']);
        try { localStorage.removeItem('aul_host_save'); } catch (e) { /**/ }
      });
    }
    this.emit(['music', 'cutscene']);
  }

  // ------------------------------------------------------------ камера и зоны
  updateCamera(dt) {
    const ps = this.activePlayers();
    if (!ps.length) return;
    const W = CFG.WORLD.W;
    let sx = 0, minX = Infinity;
    for (const p of ps) { sx += p.x; minX = Math.min(minX, p.x); }
    const avg = sx / ps.length;
    let maxCam;
    if (this.zone) maxCam = this.zone.at;
    else if (this.zoneIdx < this.lv.zones.length) maxCam = this.lv.zones[this.zoneIdx].at;
    else maxCam = this.lv.boss.at;
    const target = Math.min(avg - W * 0.42, minX - 40, maxCam);
    if (target > this.camX) this.camX += (target - this.camX) * Math.min(1, dt * 4);
    if (!this.zone) {
      const next = this.zoneIdx < this.lv.zones.length ? this.lv.zones[this.zoneIdx] : null;
      if (next && this.camX >= next.at - 2) this.startZone(next);
      else if (!next && !this.boss && this.camX >= this.lv.boss.at - 2) this.startBoss();
    }
  }
  startZone(z) {
    this.camX = z.at;
    this.zone = { ...z, wave: 0, waveT: 0, elites: z.elite || 0, cartT: 2, done: false };
    this.lastZoneStart = this.levelT;
    if (z.hint && this.levelIdx === 0) this.hint(z.hint);
    if (z.boss) this.spawnBoss(z.boss);
    this.spawnWave();
  }
  startBoss() {
    const b = this.lv.boss;
    this.camX = b.at;
    this.zone = { at: b.at, waves: [], wave: 0, waveT: 0, elites: 0, cartT: 3, carts: b.carts, bossZone: true };
    this.spawnBoss(b.type);
    this.emit(['music', 'boss']);
  }
  spawnWave() {
    const z = this.zone;
    if (z.wave >= z.waves.length) return;
    const list = z.waves[z.wave];
    let total = 0;
    for (const [, n] of list) total += Math.ceil(n * CFG.MONSTER.countMult);
    let idx = 0;
    for (const [type, n0] of list) {
      const n = Math.ceil(n0 * CFG.MONSTER.countMult);
      for (let i = 0; i < n; i++) {
        idx++;
        let elite = false;
        if (z.elites > 0 && (Math.random() < 0.35 || (z.wave === z.waves.length - 1 && idx === total))) { elite = true; z.elites--; }
        this.spawnEnemy(type, { elite, delay: i * 0.25 });
      }
    }
    z.wave++;
    z.waveT = 0;
  }
  updateZones(dt) {
    const z = this.zone;
    if (!z) return;
    z.waveT += dt;
    // вагонетки
    const cartEvery = z.carts || 0;
    if (cartEvery) {
      z.cartT -= dt;
      if (z.cartT <= 0) { z.cartT = cartEvery * U.rand(0.8, 1.3); this.spawnCart(); }
    }
    const alive = this.enemies.filter((e) => !e.dead && e.def.ai !== 'hazard').length;
    if (z.wave < z.waves.length) {
      if (alive <= 2 || z.waveT > 25) this.spawnWave();
    } else if (alive === 0 && !z.bossZone && !this.bossAlive()) {
      // зона зачищена
      this.zone = null;
      this.zoneIdx++;
      this.bannerMsg('ВПЕРЁД! →', '', 1.6);
      this.sfx('go');
      this.saveHost();
    }
  }
  bossAlive() { return this.enemies.some((e) => e.isBoss && !e.dead); }

  // ------------------------------------------------------------ спавн
  scaleN() { return CFG.WORLD.playerScale[U.clamp(this.activePlayers().length, 1, 3)]; }
  spawnEnemy(type, o = {}) {
    const def = CFG.ENEMIES[type];
    const M = CFG.MONSTER;
    const ml = o.ml || this.ml();
    const W = CFG.WORLD.W;
    const side = o.side || (Math.random() < 0.5 ? -1 : 1);
    const el = o.elite ? M.elite : { hp: 1, dmg: 1, scale: 1, xp: 1 };
    const hp = def.hp * M.hpMult * Math.pow(M.hpGrowth, ml - 1) * (def.invuln ? 1 : this.scaleN()) * el.hp;
    const e = {
      id: this.nid++, type, def, tier: o.elite ? 'elite' : 'normal', elite: !!o.elite, ml,
      x: o.x !== undefined ? o.x : side < 0 ? this.camX - 30 - Math.random() * 40 : this.camX + W + 30 + Math.random() * 40,
      y: o.y !== undefined ? o.y : U.rand(8, CFG.WORLD.depth - 8), z: def.fly ? 44 : 0, vz: 0, kvx: 0,
      f: side < 0 ? 1 : -1, hp, maxHp: hp, refHp: hp / el.hp,
      dmg: def.dmg * M.dmgMult * Math.pow(M.dmgGrowth, ml - 1) * el.dmg, armor: def.armor * Math.pow(M.armorGrowth, ml - 1),
      res: def.res || {}, speed: def.speed * (o.elite ? 1.1 : 1), scale: el.scale,
      state: 'enter', t: o.delay || 0, atkCd: U.rand(0.5, 1.5), slotY: U.rand(-10, 10), barkT: U.rand(3, 12),
      st: { burnT: 0, burnDps: 0, poisonT: 0, poisonDps: 0, slowT: 0, slowAmt: 0, stunT: 0, tick: 0 },
      flash: 0, anim: 'walk', target: null, tgtT: 0, engaged: false,
    };
    this.enemies.push(e);
    return e;
  }
  spawnCart() {
    const W = CFG.WORLD.W;
    const side = Math.random() < 0.5 ? -1 : 1;
    const y = U.rand(10, CFG.WORLD.depth - 10);
    this.zones.push({ id: this.nid++, kind: 'teleLine', x: this.camX, y, r: 18, w: W, t: 0, dur: 1.1 });
    this.bannerMsg('', 'ВАГОНЕТКА!', 0.9);
    setTimeout(() => {}, 0);
    const e = this.spawnEnemy('cart', { side, y, delay: 1.1 });
    e.x = side < 0 ? this.camX - 60 : this.camX + W + 60;
    e.f = side < 0 ? 1 : -1;
  }
  spawnBoss(type) {
    const B = CFG.BOSSES[type];
    const M = CFG.MONSTER;
    const ml = B.tier === 'boss' ? this.lv.ml[1] : this.ml();
    const hp = B.hp * M.bossHpMult * Math.pow(M.hpGrowth, ml - 1) * this.scaleN();
    const e = {
      id: this.nid++, type, def: { ...B, ai: 'boss' }, tier: B.tier, isBoss: true, elite: false, ml,
      x: this.camX + CFG.WORLD.W + 60, y: CFG.WORLD.depth / 2, z: 0, vz: 0, kvx: 0, f: -1,
      hp, maxHp: hp, refHp: 80 * M.hpMult * Math.pow(M.hpGrowth, ml - 1) * this.scaleN(),
      dmg: B.dmg * M.dmgMult * Math.pow(M.dmgGrowth, ml - 1), armor: B.armor * Math.pow(M.armorGrowth, ml - 1), res: B.res,
      speed: B.speed, scale: B.scale, state: 'enter', t: 0, atkCd: 1.5,
      st: { burnT: 0, burnDps: 0, poisonT: 0, poisonDps: 0, slowT: 0, slowAmt: 0, stunT: 0, tick: 0 },
      flash: 0, anim: 'walk', target: null, tgtT: 0, phase: 0, form: 0, move: null, moveCd: 1.2, inv: 0,
      ai: BOSS_AI[type],
    };
    this.enemies.push(e);
    this.boss = e;
    const lines = BOSS_LINES[type];
    setTimeout(() => this.bubble('e', e.id, lines[0]), 600);
    this.bannerMsg(B.tier === 'boss' ? 'БОСС!' : 'МИНИ-БОСС!', B.name, 2.5);
    this.sfx('boss');
    this.shake(6);
    return e;
  }

  // ------------------------------------------------------------ игрок
  updatePlayer(p, dt) {
    const d = p.d;
    const C = CFG.CLASSES[p.cls];
    const Wd = CFG.WORLD;
    for (const k in p.cds) p.cds[k] = Math.max(0, p.cds[k] - dt);
    p.dodgeCd = Math.max(0, p.dodgeCd - dt);
    p.ifr = Math.max(0, p.ifr - dt);
    p.atkCd = Math.max(0, p.atkCd - dt);
    p.atkStepT = Math.max(0, p.atkStepT - dt);
    if (p.atkStepT <= 0) p.atkStep = 0;
    for (const b in p.buffs) { p.buffs[b] -= dt; if (p.buffs[b] <= 0) delete p.buffs[b]; }
    if (p.comboT > 0) { p.comboT -= dt; if (p.comboT <= 0) p.combo = 0; }
    p.comboMult = Combat.comboMult(p.combo);
    p.teamMult = 1 + (p.allies || 0) * CFG.TEAM.dmgPerAlly;
    // бафы
    let bm = 1;
    if (p.buffs.rage) bm *= 1 + C.skills.u.dmg;
    const low = p.hp < d.maxHp * 0.35 && d.specials.has('lastStand');
    if (low) bm *= 1.6;
    p.buffMult = bm;
    let dr = (p.allies || 0) * CFG.TEAM.drPerAlly;
    if (p.buffs.shield) dr += C.skills.k.dr;
    if (p.buffs.taunt) dr += C.skills.j.dr;
    if (p.buffs.allyShield) dr += CFG.CLASSES.tank.skills.k.allyDr;
    if (p.buffs.allyTaunt) dr += p.allyTauntDr || 0;
    p.dr = Math.min(CFG.DR_CAP, dr);
    if (d.specials.has('kumys')) {
      p.kumysT -= dt;
      if (p.kumysT <= 0) { p.kumysT = 10; if (p.state !== 'down' && p.hp < d.maxHp) this.healPlayer(p, d.maxHp * 0.08); }
    }
    // упавший
    if (p.state === 'down') {
      p.downT += dt;
      let helpers = 0;
      for (const q of this.alivePlayers()) if (U.dist(p.x, p.y * 2, q.x, q.y * 2) < CFG.REVIVE.radius * 1.6) { helpers++; q.reviving = true; }
      if (helpers) p.revive += (dt / CFG.REVIVE.time) * helpers;
      else p.revive = Math.max(0, p.revive - dt * 0.3);
      if (p.revive >= 1 || p.downT > CFG.REVIVE.bleedout) {
        const byAlly = p.revive >= 1;
        p.state = 'idle'; p.hp = Math.round(d.maxHp * (byAlly ? CFG.REVIVE.hpFrac : CFG.REVIVE.selfHpFrac));
        p.ifr = 2; p.revive = 0; p.downT = 0;
        this.fx('revive', p.x, p.y, 0);
        this.sfx('revive');
        if (byAlly) {
          for (const q of this.alivePlayers()) if (q !== p && U.dist(p.x, p.y * 2, q.x, q.y * 2) < CFG.REVIVE.radius * 1.6) { q.stats.revives++; this.bubble('p', q.pid, U.pick(['Тұр, бауырым!', 'Вставай, брат!', 'Рано лёг!'])); }
        }
      }
      p.anim = 'down';
      return;
    }
    // ввод
    const b = p.inB;
    let mx = (b & IN.RIGHT ? 1 : 0) - (b & IN.LEFT ? 1 : 0);
    let my = (b & IN.DOWN ? 1 : 0) - (b & IN.UP ? 1 : 0);
    const busy = p.state === 'skill' || p.state === 'dodge' || p.state === 'hurt';
    // умения
    if (!busy || (p.state === 'skill' && p.st && p.st.cancel)) {
      if (this.pressed(p, CNT.JUMP) && p.dodgeCd <= 0) this.startDodge(p, mx, my);
      else if (this.pressed(p, CNT.U) && p.ult >= 100) this.useUlt(p);
      else if (this.pressed(p, CNT.J) && p.cds.j <= 0) this.useSkill(p, 'j');
      else if (this.pressed(p, CNT.K) && p.cds.k <= 0) this.useSkill(p, 'k');
      else if (this.pressed(p, CNT.L) && p.cds.l <= 0) this.useSkill(p, 'l');
    }
    if (this.pressed(p, CNT.EQUIP) && p.lastPicked) { this.equipItem(p, p.lastPicked); p.lastPicked = null; }

    let speed = C.speed * d.moveSpeed * (p.buffs.slowed ? 0.6 : 1);
    if (p.buffs.shield) {
      const R = CFG.CLASSES.tank.skills.k.allyRadius;
      for (const q of this.alivePlayers()) if (q !== p && U.dist(q.x, q.y * 2, p.x, p.y * 2) < R) q.buffs.allyShield = 0.25;
    }
    if (p.state === 'skill') {
      this.updateSkill(p, dt);
      if (p.state === 'skill' && p.st && p.st.move) {
        speed *= p.st.move;
      } else { mx = 0; my = 0; }
    } else if (p.state === 'dodge') {
      const s = p.st;
      s.t += dt;
      p.x += s.dx * (CFG.DODGE.dist / CFG.DODGE.time) * dt;
      p.y += s.dy * (CFG.DODGE.dist / CFG.DODGE.time) * dt * 0.6;
      p.z = Math.sin((s.t / CFG.DODGE.time) * Math.PI) * 14;
      if (d.specials.has('fireTrail')) this.fireTrail(p, s);
      if (s.t >= CFG.DODGE.time) { p.state = 'idle'; p.z = 0; }
      mx = 0; my = 0;
    } else if (p.state === 'hurt') {
      p.stT -= dt;
      if (p.stT <= 0) p.state = 'idle';
      mx = 0; my = 0;
    } else if (p.state === 'attack') {
      this.updateAttack(p, dt);
      mx *= 0.25; my *= 0.25;
    }
    if (p.state === 'idle' || p.state === 'walk') {
      if (b & IN.ATK && p.atkCd <= 0) this.startAttack(p);
    }
    if (mx || my) {
      const n = Math.hypot(mx, my);
      p.x += (mx / n) * speed * dt;
      p.y += (my / n) * speed * dt * 0.72;
      if (mx && p.state !== 'attack' && !(p.state === 'skill' && p.st && p.st.lockFace)) p.f = mx > 0 ? 1 : -1;
    }
    if (p.state === 'idle' || p.state === 'walk') p.state = mx || my ? 'walk' : 'idle';
    if (p.state === 'idle' || p.state === 'walk') p.anim = p.state;
    // границы
    p.x = U.clamp(p.x, this.camX + 14, this.camX + Wd.W - 14);
    p.y = U.clamp(p.y, 0, Wd.depth);
  }

  healPlayer(p, amount) {
    if (p.state === 'down') return;
    const before = p.hp;
    p.hp = Math.min(p.d.maxHp, p.hp + amount);
    const h = Math.round(p.hp - before);
    if (h >= 3) this.emit(['d', Math.round(p.x), Math.round(p.y), 50, h, 9, 0, 1]);
  }

  startDodge(p, mx, my) {
    let dx = mx, dy = my;
    if (!dx && !dy) dx = p.f;
    const n = Math.hypot(dx, dy);
    p.state = 'dodge';
    p.st = { t: 0, dx: dx / n, dy: dy / n, trail: 0 };
    p.ifr = CFG.DODGE.iframes;
    p.dodgeCd = CFG.DODGE.cd;
    p.anim = 'dodge';
    this.sfx('dodge');
  }
  fireTrail(p, s) {
    s.trail = (s.trail || 0) + 1;
    if (s.trail % 4 === 0) this.zones.push({ id: this.nid++, kind: 'fire', x: p.x, y: p.y, r: 30, t: 0, dur: 3, pid: p.pid, tick: 0, mult: 0.35 });
  }

  // базовая атака
  startAttack(p) {
    const d = p.d;
    const C = CFG.CLASSES[p.cls];
    const aspd = d.w.speed * d.atkSpeed * (p.buffs.rage ? 1 + C.skills.u.atkSpeed : 1);
    const interval = 1 / aspd;
    p.state = 'attack';
    const steps = p.cls === 'sword' ? 3 : p.cls === 'tank' ? 2 : 1;
    const step = p.atkStep % steps;
    p.attacking = { t: 0, hitAt: Math.max(0.05, interval * 0.4), dur: interval, step, done: false };
    p.atkStep = step + 1;
    p.atkStepT = interval + 0.45;
    p.atkCd = interval;
    p.anim = p.cls === 'archer' ? 'shoot' : 'atk' + (step + 1);
    p.hitCount++;
    this.sfx(p.cls === 'archer' ? 'bow' : 'swing');
  }
  updateAttack(p, dt) {
    const a = p.attacking;
    a.t += dt;
    if (!a.done && a.t >= a.hitAt) {
      a.done = true;
      this.basicHit(p, a.step);
    }
    if (a.t >= a.dur) { p.state = 'idle'; p.attacking = null; }
  }
  basicHit(p, step) {
    const d = p.d;
    const sp = d.specials;
    const n = p.hitCount;
    const explode = sp.has('explode5') && n % 5 === 0;
    if (sp.has('ramSummon') && n % 12 === 0) this.spawnRam(p);
    if (p.cls === 'archer') {
      this.shootArrow(p, { mult: 1, explode });
      if (sp.has('doubleHit') && Math.random() < 0.2) this.shootArrow(p, { mult: 0.8, vy: U.rand(-30, 30) });
    } else {
      const steps = CFG.BASIC[p.cls].steps;
      const mult = steps[step] || 1;
      const knock = step === CFG.BASIC[p.cls].knockStep;
      const range = d.w.range + (p.cls === 'tank' ? 6 : 0);
      const hits = this.meleeHit(p, range, CFG.WORLD.depthTol + (p.cls === 'tank' ? 8 : 0), mult, { knock, basic: true });
      if (hits.length) {
        if (explode) this.explode(p, hits[0].x, hits[0].y, 70, 1.2, 'fire');
        if (sp.has('doubleHit') && Math.random() < 0.2) this.dmgEnemy(p, hits[0], mult * 0.8, { basic: true });
      }
      if (sp.has('wave') || p.buffs.rage) {
        const C = CFG.CLASSES.sword;
        this.addProj({ kind: 'wave', owner: 'p', pid: p.pid, x: p.x + p.f * 20, y: p.y, z: 24, vx: p.f * 520, vy: 0, life: 0.6,
          mult: p.buffs.rage ? C.skills.u.waveMult : 0.5, pierce: true });
      }
      this.fx('slash', p.x + p.f * range * 0.6, p.y, 26, p.f, step);
    }
  }
  shootArrow(p, o = {}) {
    const d = p.d;
    const speed = CFG.BASIC.archer.arrowSpeed;
    this.addProj({ kind: o.kind || 'arrow', owner: 'p', pid: p.pid, x: p.x + p.f * 18, y: p.y + (o.dy || 0), z: 30,
      vx: p.f * speed, vy: o.vy || 0, life: (d.w.range * (o.rangeMult || 1)) / speed, mult: o.mult || 1,
      pierce: !!o.pierce, explode: !!o.explode, flat: o.flat, poison: o.poison, basic: o.basic !== false });
  }
  spawnRam(p) {
    this.addProj({ kind: 'ram', owner: 'p', pid: p.pid, x: p.x - p.f * 10, y: p.y, z: 0, vx: p.f * 330, vy: 0, life: 2.2, mult: 2.5, explodeOnHit: true });
    this.sfx('baa');
  }

  // Удар перед собой: возвращает поражённых врагов
  meleeHit(p, range, depth, mult, o = {}) {
    const hits = [];
    for (const e of this.enemies) {
      if (e.dead || e.def.invuln || e.inv > 0) continue;
      const dx = (e.x - p.x) * p.f;
      const er = 10 * (e.scale || 1);
      if (dx < -12 || dx > range + er) continue;
      if (Math.abs(e.y - p.y) > depth + er * 0.5) continue;
      if (e.z > 80) continue;
      hits.push(e);
      this.dmgEnemy(p, e, mult, o);
    }
    if (hits.length) this.sfx('hit');
    return hits;
  }
  aoeHit(p, x, y, r, mult, o = {}) {
    const hits = [];
    for (const e of this.enemies) {
      if (e.dead || e.def.invuln || e.inv > 0) continue;
      const er = 10 * (e.scale || 1);
      const dx = e.x - x, dy = (e.y - y) * 2;
      if (dx * dx + dy * dy > (r + er) * (r + er)) continue;
      hits.push(e);
      this.dmgEnemy(p, e, mult, o);
    }
    return hits;
  }
  explode(p, x, y, r, mult, type) {
    this.fx('boom', x, y, 10, 1, r);
    this.sfx('boom');
    this.aoeHit(p, x, y, r, mult, { type, noProc: true });
  }

  // Нанести урон врагу от игрока
  dmgEnemy(p, e, mult, o = {}) {
    if (e.dead || e.def.invuln) return 0;
    const res = Combat.playerHit(p, e, mult, o);
    let dmg = res.total;
    if (e.inv > 0) dmg = 0;
    this.applyDamage(e, dmg, p, res.type, res.crit);
    if (e.dead || dmg <= 0) return dmg;
    const d = p.d;
    const S = CFG.STATUS;
    // статусы от частей урона
    if (res.parts.fire > 0 && Math.random() < S.burn.chance) this.addBurn(e, res.parts.fire * S.burn.dpsFrac * (1 + d.dotPct), p);
    if (res.parts.poison > 0) this.addPoison(e, res.parts.poison * S.poison.dpsFrac * (1 + d.dotPct), p);
    if (res.parts.ice > 0) { e.st.slowT = S.slow.dur; e.st.slowAmt = S.slow.amount; }
    if (o.poison) this.addPoison(e, dmg * o.poison * (1 + d.dotPct), p);
    if (res.crit && d.specials.has('critBurn')) this.addBurn(e, dmg * 0.3, p);
    if (!o.noProc) {
      if (res.parts.elec > 0 && Math.random() < S.chain.chance) this.chain(p, e, res.total * S.chain.frac, S.chain.targets);
      if (d.specials.has('chain') && Math.random() < 0.25) this.chain(p, e, res.total * 0.5, 3);
    }
    if (d.stunChance && Math.random() < d.stunChance) this.stun(e, S.stunDur);
    if (o.stun) this.stun(e, o.stun);
    // реакция
    if (!e.isBoss) {
      if (o.knock || o.launch) {
        e.kvx = p.f * (o.launch ? 160 : 260) * (e.elite ? 0.5 : 1);
        if (!e.def.fly && e.def.ai !== 'charger') { e.vz = o.launch ? 380 : 220; e.z = Math.max(e.z, 1); e.state = 'down'; e.t = 0.9; }
      } else if (!e.elite && e.state !== 'down' && e.def.ai !== 'charger') {
        e.state = 'hurt'; e.t = 0.18; e.kvx = p.f * 60;
      }
    }
    // вампиризм
    let ls = d.lifesteal + (p.buffs.rage ? CFG.CLASSES.sword.skills.u.lifesteal : 0);
    if (p.hp < d.maxHp * 0.35 && d.specials.has('lastStand')) ls += 0.15;
    if (ls > 0) { p.hp = Math.min(d.maxHp, p.hp + dmg * ls); }
    // комбо
    p.combo++; p.comboT = CFG.COMBO.window;
    if (p.combo > p.stats.maxCombo) p.stats.maxCombo = p.combo;
    return dmg;
  }
  applyDamage(e, dmg, p, type, crit) {
    if (dmg <= 0) return;
    e.hp -= dmg;
    e.flash = 0.1;
    this.emit(['d', Math.round(e.x), Math.round(e.y), Math.round(e.z + 50 * (e.scale || 1)), dmg, TYPE_IDX[type] || 0, crit ? 1 : 0, 0]);
    if (p) {
      p.stats.dmg += dmg;
      const ref = e.refHp || e.maxHp;
      const gain = Math.max(CFG.ULT.hitMin, (100 * CFG.ULT.perEnemyHpPct * dmg) / ref) * p.d.ultGain;
      if (!p.buffs.rage && !(p.st && p.st.ult)) p.ult = Math.min(100, p.ult + gain);
    }
    if (crit) this.sfx('crit');
    if (e.hp <= 0) this.killEnemy(e, p);
  }
  addBurn(e, dps, p) { e.st.burnT = CFG.STATUS.burn.dur; e.st.burnDps = Math.max(e.st.burnDps * (e.st.burnT > 0 ? 0.5 : 0), dps); e.st.burnSrc = p.pid; }
  addPoison(e, dps, p) { e.st.poisonT = CFG.STATUS.poison.dur; e.st.poisonDps = Math.max(e.st.poisonDps, dps); e.st.poisonSrc = p.pid; }
  stun(e, t) { if (e.isBoss) t *= 0.15; if (e.def.ai === 'hazard') return; e.st.stunT = Math.max(e.st.stunT, t); }
  chain(p, from, dmg, n) {
    const cands = this.enemies.filter((e) => e !== from && !e.dead && !e.def.invuln && U.dist(e.x, e.y, from.x, from.y) < CFG.STATUS.chain.range)
      .sort((a, b) => U.dist(a.x, a.y, from.x, from.y) - U.dist(b.x, b.y, from.x, from.y)).slice(0, n);
    let prev = from;
    for (const e of cands) {
      const v = Math.max(1, Math.round(dmg * (1 - U.clamp(e.res.elec || 0, -1, 0.9))));
      this.emit(['fx', 'zap', Math.round(prev.x), Math.round(prev.y), 30, 1, [Math.round(e.x), Math.round(e.y)]]);
      this.applyDamage(e, v, p, 'elec', false);
      prev = e;
    }
    if (cands.length) this.sfx('zap');
  }
  killEnemy(e, p) {
    if (e.dead) return;
    e.dead = true; e.state = 'dead'; e.t = 0; e.anim = 'dead';
    e.vz = 200; e.kvx = (p ? p.f : 1) * 120;
    this.fx('poof', e.x, e.y, 20);
    if (p) {
      p.stats.kills++;
      if (p.d.specials.has('killHeal')) this.healPlayer(p, p.d.maxHp * 0.06);
    }
    const M = CFG.MONSTER;
    const baseXp = e.isBoss ? (e.tier === 'boss' ? 450 : 200) : e.def.xp * (e.elite ? M.elite.xp : 1);
    const xp = Math.round(baseXp * (1 + M.xpGrowth * (e.ml - 1)));
    for (const q of this.players.values()) if (q.inGame) this.giveXp(q, xp);
    // ЛУТ: у каждого свой
    const tier = e.isBoss ? e.tier : e.elite ? 'elite' : 'normal';
    if (e.def.xp !== 0 || e.isBoss) {
      for (const q of this.players.values()) {
        if (!q.inGame) continue;
        const items = Loot.roll(tier, e.ml, q.cls);
        items.forEach((it, i) => {
          const a = (i / Math.max(1, items.length)) * Math.PI * 2 + Math.random();
          const rr = items.length > 1 ? 22 + Math.random() * 18 : 0;
          this.drops.push({ id: this.nid++, owner: q.pid, x: e.x + Math.cos(a) * rr, y: U.clamp(e.y + Math.sin(a) * rr * 0.5, 0, CFG.WORLD.depth), item: it, t: 0 });
          if (it.rarity >= 4) this.sfx('legdrop', q.pid);
          else if (it.rarity >= 3) this.sfx('epicdrop', q.pid);
        });
      }
    }
    if (e.isBoss) {
      this.shake(12);
      this.fx('bigboom', e.x, e.y, 30);
      this.sfx('bossdie');
      if (e.tier === 'boss') {
        this.boss = null;
        this.clearT = 5.5;
        this.bannerMsg('ПОБЕДА!', `${e.def.name} повержен!`, 4);
        this.emit(['music', 'victory']);
        for (const en of this.enemies) if (!en.isBoss && !en.dead) { en.dead = true; en.state = 'dead'; en.t = 0; }
        for (const q of this.activePlayers()) if (q.state === 'down') { q.state = 'idle'; q.hp = q.d.maxHp * 0.5; }
      } else {
        this.boss = null;
        this.bubble('e', e.id, 'Ладно, проходите... но обувь снимите!');
      }
    }
  }
  giveXp(p, xp) {
    const L = CFG.LEVELING;
    if (p.level >= L.maxLevel) return;
    p.xp += xp;
    while (p.level < L.maxLevel && p.xp >= L.xpNeed(p.level)) {
      p.xp -= L.xpNeed(p.level);
      p.level++;
      p.talentPts += L.talentPointsPerLevel;
      Combat.derive(p);
      p.hp = p.d.maxHp;
      p.invVer++;
      this.emit(['lvl', p.pid, p.level]);
      this.fx('lvl', p.x, p.y, 0);
      this.sfx('lvl');
      this.bubble('p', p.pid, 'Деңгей өсті!');
      this.hint('level');
    }
    if (p.level >= L.maxLevel) p.xp = 0;
  }

  // Урон по игроку
  hurtPlayer(p, dmg, src, o = {}) {
    if (p.state === 'down' || p.ifr > 0 || !p.connected) return;
    if (o.raw === undefined) dmg = Combat.enemyHit(src, p, dmg, o.type || 'phys');
    p.hp -= dmg;
    p.stats.taken += dmg;
    p.combo = 0; p.comboT = 0;
    this.emit(['d', Math.round(p.x), Math.round(p.y), 56, dmg, TYPE_IDX[o.type || 'phys'], 0, 1]);
    this.sfx('hurt', p.pid);
    if (o.type === 'elec' || o.big) this.shake(3);
    // отражение
    if (p.d.reflect > 0 || p.buffs.shield) {
      const refl = p.d.reflect + (p.buffs.shield ? CFG.CLASSES.tank.skills.k.reflect : 0);
      if (src && !src.dead && !src.def.invuln && refl > 0) this.applyDamage(src, Math.max(1, Math.round(dmg * refl * 3)), p, 'phys', false);
    }
    if (p.d.specials.has('frostNova') && Math.random() < 0.15) {
      this.fx('nova', p.x, p.y, 0, 1, 120);
      for (const e of this.enemies) if (!e.dead && U.dist(e.x, e.y * 2, p.x, p.y * 2) < 120) { this.stun(e, 1.5); e.st.slowT = 3; e.st.slowAmt = 0.5; }
    }
    if (p.hp <= 0) {
      p.hp = 0; p.state = 'down'; p.downT = 0; p.revive = 0; p.z = 0;
      p.stats.downs++;
      p.anim = 'down';
      this.sfx('down');
      this.bubble('p', p.pid, U.pick(['Ой-бой...', 'Апа-а-а...', 'Я просто прилягу...', 'Бауырлар, помогите!']));
      if (this.levelIdx === 0) this.hint('team');
      return;
    }
    if (o.knock) {
      p.state = 'hurt'; p.stT = 0.55; p.anim = 'hurt'; p.ifr = 0.6;
      p.x += (src ? Math.sign(p.x - src.x) || 1 : 1) * 30;
    } else if (o.stun) {
      p.state = 'hurt'; p.stT = o.stun; p.anim = 'hurt';
    } else if (p.state !== 'skill' && p.state !== 'attack' && !p.buffs.shield) {
      p.state = 'hurt'; p.stT = 0.14; p.anim = 'hurt';
    }
  }
  checkWipe(dt) {
    const ps = this.activePlayers();
    if (!ps.length || this.clearT > 0) return;
    if (ps.every((p) => p.state === 'down')) {
      this.wipeT += dt;
      if (this.wipeT === dt) this.bannerMsg('ВСЕ ЛЕГЛИ!', 'Ничего, апа накормит — и снова в бой', CFG.REVIVE.wipeRestartDelay);
      if (this.wipeT > CFG.REVIVE.wipeRestartDelay) {
        this.wipeT = 0;
        this.enemies = [];
        this.projs = [];
        this.zones = [];
        for (const p of ps) { p.state = 'idle'; p.hp = Math.round(p.d.maxHp * 0.7); p.ifr = 2; p.downT = 0; p.revive = 0; }
        if (this.zone) {
          const z = this.zone;
          this.zone = null;
          if (z.bossZone) { this.boss = null; this.startBoss(); }
          else this.startZone(this.lv.zones[this.zoneIdx]);
        }
      }
    } else this.wipeT = 0;
  }

  // ------------------------------------------------------------ умения
  useSkill(p, key) {
    const C = CFG.CLASSES[p.cls];
    const S = C.skills[key];
    const tr = (id) => Combat.talentVal(p, id);
    let cd = S.cd;
    if (p.cls === 'sword' && key === 'j') cd -= Combat.talentRank(p, 'dash') * 0.7;
    p.cds[key] = cd * (1 - p.d.cdr);
    p.attacking = null;
    const st = { key, t: 0, hits: new Set() };
    p.state = 'skill'; p.st = st;
    if (p.cls === 'archer') {
      if (key === 'j') {
        const n = S.arrows + tr('volley');
        for (let i = 0; i < n; i++) {
          const k = n === 1 ? 0 : i / (n - 1) - 0.5;
          this.shootArrow(p, { mult: S.mult, vy: k * S.spread * 2, basic: false });
        }
        st.dur = 0.28; p.anim = 'shoot'; this.sfx('volley');
      } else if (key === 'k') {
        st.dur = 0.36; st.dir = -p.f; st.lockFace = true; p.ifr = S.iframes; p.anim = 'flip';
        const rank = Combat.talentRank(p, 'trap');
        if (rank) this.zones.push({ id: this.nid++, kind: 'trap', x: p.x, y: p.y, r: 26, t: 0, dur: 8, pid: p.pid, mult: S.shotMult * rank, boomR: 80 });
        this.sfx('dodge');
      } else if (key === 'l') {
        const avg = (p.d.w.min + p.d.w.max) / 2;
        this.shootArrow(p, { kind: 'firearrow', mult: S.mult, pierce: true, flat: { fire: avg * S.fireFlatMult }, poison: S.poisonMult * 0.25, rangeMult: 1.3, basic: false });
        st.dur = 0.3; p.anim = 'shoot'; this.sfx('fire');
      }
    } else if (p.cls === 'tank') {
      if (key === 'j') {
        p.buffs.taunt = S.dur;
        const allyDr = tr('voice');
        this.fx('ring', p.x, p.y, 0, 1, S.radius);
        this.sfx('taunt');
        this.bubble('p', p.pid, U.pick(['Әй! Сюда смотри!', 'Кто на Палуана?!', 'Я здесь, бауырым!']));
        for (const e of this.enemies) if (!e.dead && U.dist(e.x, e.y * 2, p.x, p.y * 2) < S.radius) { e.target = p.pid; e.tauntT = S.dur; e.tgtT = S.dur; }
        if (allyDr) for (const q of this.alivePlayers()) if (q !== p && U.dist(q.x, q.y, p.x, p.y) < S.radius) { q.buffs.allyTaunt = S.dur; q.allyTauntDr = allyDr; }
        st.dur = 0.4; p.anim = 'cast';
      } else if (key === 'k') {
        p.buffs.shield = S.dur;
        st.dur = 0.25; p.anim = 'cast';
        this.sfx('shield');
      } else if (key === 'l') {
        st.dur = 0.5; st.hitAt = 0.32; p.anim = 'slam'; st.lockFace = true;
      }
    } else if (p.cls === 'sword') {
      if (key === 'j') {
        st.dur = 0.22; p.ifr = S.iframes; p.anim = 'dash'; st.lockFace = true;
        this.sfx('dash');
      } else if (key === 'k') {
        st.dur = S.dur + tr('spin'); st.tick = 0; st.move = 0.7; p.anim = 'spin';
        this.sfx('whirl');
      } else if (key === 'l') {
        st.n = S.hits + tr('flurry'); st.dur = 0.12 * st.n + 0.3; st.done = 0; p.anim = 'atk1'; st.lockFace = true;
      }
    }
  }
  useUlt(p) {
    const C = CFG.CLASSES[p.cls];
    const S = C.skills.u;
    const tr = (id) => Combat.talentVal(p, id);
    p.ult = 0;
    p.attacking = null;
    this.sfx('ult');
    this.shake(5);
    this.fx('ult', p.x, p.y, 0, p.f);
    const st = { key: 'u', t: 0, ult: true, hits: new Set() };
    p.state = 'skill'; p.st = st;
    if (p.cls === 'archer') {
      const boost = tr('rain');
      this.zones.push({ id: this.nid++, kind: 'rain', x: U.clamp(p.x + p.f * 170, this.camX + 60, this.camX + CFG.WORLD.W - 60), y: U.clamp(p.y, 30, CFG.WORLD.depth - 30), r: S.radius, t: 0,
        dur: S.dur + boost * 2.4, pid: p.pid, tick: 0, every: S.tick, mult: S.mult * (1 + boost) });
      st.dur = 0.5; p.anim = 'cast';
      this.bubble('p', p.pid, 'Жаңбыр! Дождь стрел!');
    } else if (p.cls === 'tank') {
      st.dur = 1.6; st.slams = 0; p.anim = 'slam'; st.lockFace = true;
      this.bubble('p', p.pid, 'ЖЕР СІЛКІНІСІ!');
      const heal = S.heal + tr('wall');
      for (const q of this.alivePlayers()) this.healPlayer(q, q.d.maxHp * heal);
    } else {
      p.buffs.rage = S.dur + tr('rage');
      st.dur = 0.5; p.anim = 'cast';
      this.bubble('p', p.pid, 'БАТЫРДЫҢ АШУЫ!');
    }
  }
  updateSkill(p, dt) {
    const st = p.st;
    const C = CFG.CLASSES[p.cls];
    const tr = (id) => Combat.talentVal(p, id);
    st.t += dt;
    if (p.cls === 'archer' && st.key === 'k') {
      const S = C.skills.k;
      p.x += st.dir * (S.dist / st.dur) * dt;
      p.z = Math.sin((st.t / st.dur) * Math.PI) * 36;
      if (p.d.specials.has('fireTrail')) this.fireTrail(p, st);
      if (st.t >= st.dur) { p.z = 0; this.shootArrow(p, { mult: S.shotMult, basic: false }); this.sfx('bow'); }
    } else if (p.cls === 'tank' && st.key === 'l') {
      const S = C.skills.l;
      p.z = st.t < st.hitAt ? Math.sin((st.t / st.hitAt) * Math.PI * 0.5) * 30 : 0;
      if (!st.done && st.t >= st.hitAt) {
        st.done = true; p.z = 0;
        const boost = tr('quake');
        const hits = this.aoeHit(p, p.x, p.y, S.radius, S.mult * (1 + boost), { stun: S.stun + Combat.talentRank(p, 'quake') * 0.3, launch: true });
        this.fx('quake', p.x, p.y, 0, 1, S.radius); this.shake(5); this.sfx('slam');
        void hits;
      }
    } else if (p.cls === 'tank' && st.key === 'u') {
      const S = C.skills.u;
      const at = [0.3, 0.8, 1.3];
      p.z = 0;
      while (st.slams < S.slams && st.t >= at[st.slams]) {
        st.slams++;
        this.aoeHit(p, p.x, p.y, S.radius, S.mult, { stun: S.stun, launch: true });
        this.fx('quake', p.x, p.y, 0, 1, S.radius); this.shake(9); this.sfx('slam');
      }
    } else if (p.cls === 'sword' && st.key === 'j') {
      const S = C.skills.j;
      const step = (S.dist / st.dur) * dt;
      p.x += p.f * step;
      if (p.d.specials.has('fireTrail')) this.fireTrail(p, st);
      for (const e of this.enemies) {
        if (e.dead || st.hits.has(e.id) || e.def.invuln) continue;
        if (Math.abs(e.x - p.x) < 30 * (e.scale || 1) && Math.abs(e.y - p.y) < CFG.WORLD.depthTol + 6) {
          st.hits.add(e.id);
          this.dmgEnemy(p, e, S.mult * (1 + tr('dash')), { knock: true });
          this.fx('spark', e.x, e.y, 30);
        }
      }
    } else if (p.cls === 'sword' && st.key === 'k') {
      const S = C.skills.k;
      st.tick -= dt;
      if (st.tick <= 0) {
        st.tick = S.tick;
        const h = this.aoeHit(p, p.x, p.y, S.radius, S.mult, {});
        if (h.length) this.sfx('hit');
        this.sfx('swing');
      }
    } else if (p.cls === 'sword' && st.key === 'l') {
      const S = C.skills.l;
      const idx = Math.floor(st.t / 0.12);
      while (st.done < Math.min(idx, st.n)) {
        st.done++;
        p.anim = st.done % 2 ? 'atk2' : 'atk1';
        this.meleeHit(p, p.d.w.range + 10, CFG.WORLD.depthTol + 4, S.mult, { noProc: st.done % 2 === 0 });
        this.fx('slash', p.x + p.f * 30, p.y, 26, p.f, st.done % 3);
        this.sfx('swing');
      }
      if (st.done >= st.n && !st.fin && st.t >= st.n * 0.12 + 0.12) {
        st.fin = true; p.anim = 'atk3';
        this.meleeHit(p, p.d.w.range + 16, CFG.WORLD.depthTol + 6, S.finisher, { launch: true });
        this.fx('slash', p.x + p.f * 34, p.y, 26, p.f, 2); this.shake(3);
      }
    }
    if (st.t >= st.dur) { p.state = 'idle'; p.st = null; p.z = 0; }
  }

  // ------------------------------------------------------------ враги
  pickTarget(e) {
    const ps = this.alivePlayers();
    if (!ps.length) return null;
    if (e.tauntT > 0) {
      const t = this.players.get(e.target);
      if (t && t.state !== 'down' && t.connected) return t;
    }
    for (const p of ps) if (p.buffs.taunt && U.dist(p.x, p.y, e.x, e.y) < 420) return p;
    let cur = e.target != null ? this.players.get(e.target) : null;
    if (cur && (cur.state === 'down' || !cur.connected)) cur = null;
    if (cur && e.tgtT > 0) return cur;
    let best = null, bd = 1e9;
    for (const p of ps) { const d = U.dist(p.x, p.y * 2, e.x, e.y * 2) + Math.random() * 60; if (d < bd) { bd = d; best = p; } }
    e.target = best.pid; e.tgtT = U.rand(1.5, 3);
    return best;
  }
  moveTo(e, gx, gy, speed, dt) {
    const dx = gx - e.x, dy = gy - e.y;
    const d = Math.hypot(dx, dy);
    if (d < 4) return true;
    const s = Math.min(d, speed * dt);
    e.x += (dx / d) * s;
    e.y += (dy / d) * s * 0.8;
    return false;
  }
  updateEnemy(e, dt) {
    const g = CFG.WORLD.gravity;
    e.flash = Math.max(0, e.flash - dt);
    e.inv = Math.max(0, (e.inv || 0) - dt);
    if (e.tauntT > 0) e.tauntT -= dt;
    e.tgtT -= dt;
    // физика
    if (e.kvx) { e.x += e.kvx * dt; e.kvx *= Math.pow(0.02, dt); if (Math.abs(e.kvx) < 5) e.kvx = 0; }
    if (!e.def.fly && (e.z > 0 || e.vz)) { e.vz -= g * dt; e.z += e.vz * dt; if (e.z <= 0) { e.z = 0; e.vz = 0; } }
    if (e.dead) {
      e.t += dt;
      if (e.t > 0.8) e.gone = true;
      return;
    }
    // статусы
    const st = e.st;
    if (st.slowT > 0) st.slowT -= dt;
    st.tick -= dt;
    if (st.tick <= 0) {
      st.tick = 0.5;
      if (st.burnT > 0) { this.applyDamage(e, Math.max(1, Math.round(st.burnDps * 0.5)), this.players.get(st.burnSrc), 'fire', false); }
      if (!e.dead && st.poisonT > 0) { this.applyDamage(e, Math.max(1, Math.round(st.poisonDps * 0.5)), this.players.get(st.poisonSrc), 'poison', false); }
      if (e.dead) return;
    }
    if (st.burnT > 0) st.burnT -= dt;
    if (st.poisonT > 0) st.poisonT -= dt;
    if (st.stunT > 0) { st.stunT -= dt; e.anim = 'hurt'; return; }
    const ai = e.def.ai;
    // вход на экран
    if (e.state === 'enter') {
      e.t -= dt;
      if (e.t > 0) return;
      e.state = 'idle';
    }
    if (e.state === 'hurt') { e.t -= dt; e.anim = 'hurt'; if (e.t <= 0) e.state = 'idle'; return; }
    if (e.state === 'down') { e.t -= dt; e.anim = 'down'; if (e.t <= 0 && e.z <= 0) e.state = 'idle'; return; }
    const spd = e.speed * (st.slowT > 0 ? 1 - st.slowAmt : 1);
    e.barkT -= dt;
    if (e.barkT <= 0) { e.barkT = U.rand(8, 20); if (BARKS[e.type] && Math.random() < 0.5) this.bubble('e', e.id, U.pick(BARKS[e.type])); }
    if (ai === 'boss') return this.updateBoss(e, dt, spd);
    if (ai === 'hazard') return this.updateCart(e, dt);
    const tgt = this.pickTarget(e);
    if (!tgt) { e.anim = 'idle'; return; }
    if (ai === 'melee') this.aiMelee(e, tgt, dt, spd);
    else if (ai === 'ranged') this.aiRanged(e, tgt, dt, spd);
    else if (ai === 'charger') this.aiCharger(e, tgt, dt, spd);
    if (e.def.fly) e.z = 40 + Math.sin(this.t * 3 + e.id) * 6;
    // не уходить за экран слишком далеко (кроме чарджеров)
    if (ai !== 'charger') e.x = U.clamp(e.x, this.camX - 80, this.camX + CFG.WORLD.W + 80);
    e.y = U.clamp(e.y, 0, CFG.WORLD.depth);
  }
  engagedCount() { let n = 0; for (const e of this.enemies) if (e.engaged && !e.dead) n++; return n; }
  aiMelee(e, tgt, dt, spd) {
    e.atkCd -= dt;
    if (e.state === 'windup') {
      e.t -= dt; e.anim = 'windup';
      if (e.t <= 0) {
        e.state = 'recover'; e.t = 0.4; e.anim = 'attack';
        for (const p of this.alivePlayers()) {
          const dx = (p.x - e.x) * e.f;
          if (dx > -10 && dx < e.def.range + 8 && Math.abs(p.y - e.y) < 18) this.hurtPlayer(p, 1, e);
        }
        this.sfx('ehit');
      }
      return;
    }
    if (e.state === 'recover') { e.t -= dt; e.anim = 'attack'; if (e.t <= 0) { e.state = 'idle'; e.engaged = Math.random() < 0.7 && e.engaged; } return; }
    if (!e.engaged && this.engagedCount() < CFG.MONSTER.maxAttackers + this.activePlayers().length) e.engaged = true;
    const side = e.x < tgt.x ? -1 : 1;
    let gx, gy;
    if (e.engaged) { gx = tgt.x + side * (e.def.range * 0.7); gy = tgt.y + e.slotY * 0.5; }
    else { gx = tgt.x + side * (130 + (e.id % 3) * 25); gy = U.clamp(tgt.y + e.slotY * 4, 0, CFG.WORLD.depth); }
    const arrived = this.moveTo(e, gx, gy, spd * (e.engaged ? 1 : 0.6), dt);
    e.f = tgt.x > e.x ? 1 : -1;
    e.anim = arrived ? 'idle' : 'walk';
    if (e.engaged && Math.abs(tgt.x - e.x) <= e.def.range + 4 && Math.abs(tgt.y - e.y) < 14 && e.atkCd <= 0) {
      e.state = 'windup'; e.t = e.elite ? 0.28 : 0.36; e.atkCd = e.def.atkCd * U.rand(0.8, 1.25);
    }
  }
  aiRanged(e, tgt, dt, spd) {
    e.atkCd -= dt;
    if (e.state === 'windup') {
      e.t -= dt; e.anim = 'windup';
      if (e.t <= 0) {
        e.state = 'recover'; e.t = 0.5; e.anim = 'attack';
        this.enemyShoot(e, tgt, e.def.proj);
      }
      return;
    }
    if (e.state === 'recover') { e.t -= dt; if (e.t <= 0) e.state = 'idle'; return; }
    const side = e.x < tgt.x ? -1 : 1;
    const want = U.clamp(Math.abs(e.x - tgt.x), 150, e.def.range - 20);
    const gx = U.clamp(tgt.x + side * want, this.camX + 20, this.camX + CFG.WORLD.W - 20);
    const arrived = this.moveTo(e, gx, tgt.y + e.slotY, spd * 0.8, dt);
    e.f = tgt.x > e.x ? 1 : -1;
    e.anim = arrived ? 'idle' : 'walk';
    if (Math.abs(e.y - tgt.y) < 40 && Math.abs(e.x - tgt.x) < e.def.range && e.atkCd <= 0) {
      e.state = 'windup'; e.t = 0.45; e.atkCd = e.def.atkCd * U.rand(0.8, 1.3);
    }
  }
  enemyShoot(e, tgt, kind, o = {}) {
    const sp = o.speed || (kind === 'laser' ? 460 : kind === 'flash' ? 380 : 300);
    const dx = tgt.x - e.x, dy = tgt.y - e.y;
    const tt = Math.max(0.2, Math.abs(dx) / sp);
    const base = { kind, owner: 'e', eid: e.id, x: e.x + e.f * 16, y: e.y, z: e.z + 30, vx: Math.sign(dx || e.f) * sp, vy: U.clamp(dy / tt, -140, 140),
      life: 2.5, dmg: o.mult || 1, type: kind === 'laser' ? 'elec' : kind === 'flash' ? 'elec' : 'phys' };
    if (o.vy !== undefined) base.vy = o.vy;
    if (kind === 'tomato' || kind === 'rock' || kind === 'case' || kind === 'kumys' || kind === 'melon') { base.vz = 180; base.grav = true; base.vx = Math.sign(dx || e.f) * Math.min(sp, Math.abs(dx) / 0.9 + 40); base.vy = dy / 0.9; base.z = 30; }
    this.addProj(base);
  }
  aiCharger(e, tgt, dt, spd) {
    const W = CFG.WORLD.W;
    if (e.state === 'idle') { e.state = 'aim'; e.t = 0.8; e.cy = tgt.y; }
    if (e.state === 'aim') {
      e.t -= dt; e.anim = 'windup';
      this.moveTo(e, e.x, e.cy, 120, dt);
      e.f = tgt.x > e.x ? 1 : -1;
      if (e.t <= 0) { e.state = 'charge'; e.hitSet = new Set(); e.dir = e.f; this.sfx('engine'); }
      return;
    }
    if (e.state === 'charge') {
      e.anim = 'walk';
      e.x += e.dir * spd * dt;
      for (const p of this.alivePlayers()) {
        if (e.hitSet.has(p.pid)) continue;
        if (Math.abs(p.x - e.x) < 28 && Math.abs(p.y - e.y) < 18) { e.hitSet.add(p.pid); this.hurtPlayer(p, 1, e, { knock: true }); }
      }
      if ((e.dir > 0 && e.x > this.camX + W + 50) || (e.dir < 0 && e.x < this.camX - 50)) {
        e.state = 'wait'; e.t = U.rand(0.6, 1.6); e.f = -e.dir;
      }
      return;
    }
    if (e.state === 'wait') { e.t -= dt; this.moveTo(e, e.x, tgt.y, 100, dt); if (e.t <= 0) { e.state = 'aim'; e.t = 0.7; e.cy = tgt.y; } }
  }
  updateCart(e, dt) {
    e.anim = 'walk';
    e.x += e.f * e.speed * dt;
    e.hitSet = e.hitSet || new Set();
    for (const p of this.alivePlayers()) {
      if (e.hitSet.has(p.pid)) continue;
      if (Math.abs(p.x - e.x) < 26 && Math.abs(p.y - e.y) < 16 && p.z < 20) { e.hitSet.add(p.pid); this.hurtPlayer(p, 1.3, e, { knock: true, big: true }); }
    }
    // давит и врагов — бонус для хитрых
    for (const o of this.enemies) {
      if (o === e || o.dead || o.def.invuln || o.isBoss || (e.hitSetE && e.hitSetE.has(o.id))) continue;
      if (Math.abs(o.x - e.x) < 26 && Math.abs(o.y - e.y) < 16) {
        e.hitSetE = e.hitSetE || new Set(); e.hitSetE.add(o.id);
        this.applyDamage(o, Math.round(o.maxHp * 0.5), null, 'phys', false);
      }
    }
    if ((e.f > 0 && e.x > this.camX + CFG.WORLD.W + 100) || (e.f < 0 && e.x < this.camX - 100)) e.gone = true;
  }

  // ------------------------------------------------------------ боссы
  updateBoss(e, dt, spd) {
    const ai = e.ai;
    // смена фазы
    const frac = e.hp / e.maxHp;
    const next = ai.phases[e.phase + 1];
    if (next && frac <= next.hp) {
      e.phase++;
      e.inv = 1.6;
      e.move = null; e.moveCd = 1.6;
      if (next.form !== undefined) e.form = next.form;
      this.fx('bigboom', e.x, e.y, 30); this.shake(10); this.sfx('boss');
      const lines = BOSS_LINES[e.type];
      this.bubble('e', e.id, lines[Math.min(e.phase, lines.length - 1)]);
      this.bannerMsg('', `${e.def.name}: ФАЗА ${e.phase + 1}`, 1.8);
      return;
    }
    const ph = ai.phases[e.phase];
    spd *= ph.speed;
    const tgt = this.pickTarget(e);
    if (!tgt) { e.anim = 'idle'; return; }
    const W = CFG.WORLD.W;
    if (e.state === 'enter') e.state = 'idle';
    if (!e.move) {
      e.moveCd -= dt;
      // неспешно подходит
      const side = e.x < tgt.x ? -1 : 1;
      const arrived = this.moveTo(e, tgt.x + side * 120, tgt.y, spd * 0.6, dt);
      e.f = tgt.x > e.x ? 1 : -1;
      e.anim = arrived ? 'idle' : 'walk';
      e.x = U.clamp(e.x, this.camX + 40, this.camX + W - 40);
      if (e.moveCd <= 0) {
        const name = U.weightedKey(ph.moves);
        e.move = { name, t: 0, s: 0, hits: new Set() };
        this.beginMove(e, tgt, ph);
      }
      return;
    }
    const m = e.move;
    m.t += dt;
    const done = this.stepMove(e, m, tgt, ph, dt, spd);
    if (done) { e.move = null; e.moveCd = U.rand(0.5, 1.2) / ph.speed; e.anim = 'idle'; }
  }
  beginMove(e, tgt, ph) {
    const m = e.move;
    const W = CFG.WORLD.W;
    const proj = ph.proj || e.ai.proj;
    switch (m.name) {
      case 'charge':
        m.y = tgt.y; m.dir = tgt.x > e.x ? 1 : -1;
        m.tx = m.dir > 0 ? this.camX + W - 40 : this.camX + 40;
        this.zones.push({ id: this.nid++, kind: 'teleLine', x: this.camX, y: m.y, r: 22, w: W, t: 0, dur: 0.9 });
        break;
      case 'slam':
        this.zones.push({ id: this.nid++, kind: 'tele', x: e.x, y: e.y, r: 140, t: 0, dur: 0.95 });
        break;
      case 'jump':
        m.tx = tgt.x; m.ty = tgt.y; m.sx = e.x; m.sy = e.y;
        this.zones.push({ id: this.nid++, kind: 'tele', x: tgt.x, y: tgt.y, r: 100, t: 0, dur: 1.0 });
        break;
      case 'laser':
        m.y = tgt.y;
        this.zones.push({ id: this.nid++, kind: 'teleLine', x: this.camX, y: m.y, r: 18, w: W, t: 0, dur: 0.9 });
        break;
      case 'flash':
        this.zones.push({ id: this.nid++, kind: 'tele', x: e.x, y: e.y, r: 170, t: 0, dur: 1.0 });
        break;
      case 'rain': {
        const kind = ph.rain2 || e.ai.rain;
        const n = 7 + this.activePlayers().length * 2;
        const ps = this.alivePlayers();
        for (let i = 0; i < n; i++) {
          const near = ps.length && i < ps.length * 2 ? ps[i % ps.length] : null;
          const x = near ? near.x + U.rand(-40, 40) : this.camX + U.rand(40, W - 40);
          const y = near ? U.clamp(near.y + U.rand(-20, 20), 0, CFG.WORLD.depth) : U.rand(0, CFG.WORLD.depth);
          const delay = 0.5 + i * 0.12;
          this.zones.push({ id: this.nid++, kind: 'tele', x, y, r: 44, t: 0, dur: delay + 0.5 });
          this.addProj({ kind, owner: 'e', eid: e.id, x, y, z: 420 + delay * 300, vx: 0, vy: 0, vz: -600, life: 5, dmg: 1.1, fall: true, r: 44, type: kind === 'rocket' ? 'fire' : 'phys' });
        }
        break;
      }
      default: break;
    }
    void proj;
  }
  stepMove(e, m, tgt, ph, dt, spd) {
    const proj = ph.proj || e.ai.proj;
    switch (m.name) {
      case 'melee': {
        if (m.s === 0) {
          const side = e.x < tgt.x ? -1 : 1;
          const arrived = this.moveTo(e, tgt.x + side * 55, tgt.y, spd, dt);
          e.f = tgt.x > e.x ? 1 : -1; e.anim = 'walk';
          if (arrived || (Math.abs(tgt.x - e.x) < 75 && Math.abs(tgt.y - e.y) < 16) || m.t > 2.5) { m.s = 1; m.t = 0; }
          return false;
        }
        if (m.s === 1) { e.anim = 'windup'; if (m.t > 0.5) { m.s = 2; m.t = 0; this.bossSwing(e, 85, 1.3); } return false; }
        e.anim = 'attack';
        return m.t > 0.55;
      }
      case 'charge': {
        if (m.t < 0.9) { e.anim = 'windup'; this.moveTo(e, e.x, m.y, 200, dt); e.f = m.dir; return false; }
        e.anim = 'walk';
        e.x += m.dir * (spd * 4.5) * dt;
        e.y += (m.y - e.y) * Math.min(1, dt * 6);
        for (const p of this.alivePlayers()) {
          if (m.hits.has(p.pid)) continue;
          if (Math.abs(p.x - e.x) < 40 * e.scale && Math.abs(p.y - e.y) < 22) { m.hits.add(p.pid); this.hurtPlayer(p, 1.5, e, { knock: true, big: true }); }
        }
        if ((m.dir > 0 && e.x >= m.tx) || (m.dir < 0 && e.x <= m.tx) || m.t > 4) { this.shake(4); return true; }
        return false;
      }
      case 'slam': {
        e.anim = m.t < 0.95 ? 'windup' : 'attack';
        if (m.t >= 0.95 && !m.done) {
          m.done = true;
          this.fx('quake', e.x, e.y, 0, 1, 140); this.shake(8); this.sfx('slam');
          for (const p of this.alivePlayers()) if (U.dist(p.x, p.y * 2, e.x, e.y * 2) < 140 && p.z < 30) this.hurtPlayer(p, 1.6, e, { knock: true, big: true });
        }
        return m.t > 1.4;
      }
      case 'jump': {
        const T = 1.0;
        if (m.t < T) {
          const k = m.t / T;
          e.x = U.lerp(m.sx, m.tx, k); e.y = U.lerp(m.sy, m.ty, k);
          e.z = Math.sin(k * Math.PI) * 160; e.anim = 'jump';
          return false;
        }
        if (!m.done) {
          m.done = true; e.z = 0;
          this.fx('quake', e.x, e.y, 0, 1, 100); this.shake(9); this.sfx('slam');
          for (const p of this.alivePlayers()) if (U.dist(p.x, p.y * 2, e.x, e.y * 2) < 100) this.hurtPlayer(p, 1.5, e, { knock: true, big: true });
        }
        e.anim = 'attack';
        return m.t > T + 0.5;
      }
      case 'fan': {
        e.anim = m.t < 0.5 ? 'windup' : 'attack';
        e.f = tgt.x > e.x ? 1 : -1;
        if (m.t >= 0.5 && !m.done) {
          m.done = true;
          const n = 5 + e.phase * 2;
          for (let i = 0; i < n; i++) {
            const k = i / (n - 1) - 0.5;
            this.enemyShoot(e, tgt, proj, { vy: k * 260, speed: 280, mult: 0.9 });
          }
          this.sfx('throw');
        }
        return m.t > 1.0;
      }
      case 'boomerang': {
        e.anim = m.t < 0.4 ? 'windup' : 'attack';
        e.f = tgt.x > e.x ? 1 : -1;
        if (m.t >= 0.4 && !m.done) {
          m.done = true;
          this.addProj({ kind: 'tapok', owner: 'e', eid: e.id, x: e.x, y: e.y, z: 40, vx: e.f * 420, vy: (tgt.y - e.y) * 0.8, life: 1.9, dmg: 1.1, boomerang: true, type: 'phys' });
          this.sfx('throw');
        }
        return m.t > 1.0;
      }
      case 'rain': {
        e.anim = m.t < 0.6 ? 'windup' : 'attack';
        if (m.t > 0.4 && !m.sfx) { m.sfx = true; this.sfx('throw'); }
        return m.t > 1.6;
      }
      case 'summon': {
        e.anim = 'windup';
        if (!m.done) {
          m.done = true;
          const n = 1 + Math.min(3, this.activePlayers().length);
          for (let i = 0; i < n; i++) this.spawnEnemy(U.pick(e.ai.summon), { delay: i * 0.3, ml: Math.max(1, e.ml - 1) });
          this.bubble('e', e.id, U.pick(['Пацаны, сюда!', 'Помогите шефу!', 'Охрана!']));
        }
        return m.t > 0.8;
      }
      case 'spin': {
        e.anim = 'spin';
        this.moveTo(e, tgt.x, tgt.y, spd * 1.4, dt);
        m.tick = (m.tick || 0) - dt;
        if (m.tick <= 0) {
          m.tick = 0.4;
          for (const p of this.alivePlayers()) if (U.dist(p.x, p.y * 2, e.x, e.y * 2) < 60 * e.scale) this.hurtPlayer(p, 0.7, e);
        }
        return m.t > 2.6;
      }
      case 'laser': {
        e.anim = m.t < 0.9 ? 'windup' : 'attack';
        if (m.t >= 0.9 && m.t < 1.4) {
          if (!m.fx) { m.fx = true; this.zones.push({ id: this.nid++, kind: 'beam', x: this.camX, y: m.y, r: 16, w: CFG.WORLD.W, t: 0, dur: 0.5 }); this.sfx('laser'); }
          for (const p of this.alivePlayers()) if (!m.hits.has(p.pid) && Math.abs(p.y - m.y) < 18 && p.z < 30) { m.hits.add(p.pid); this.hurtPlayer(p, 1.4, e, { type: 'elec', big: true }); }
        }
        return m.t > 1.6;
      }
      case 'flash': {
        e.anim = m.t < 1.0 ? 'windup' : 'attack';
        if (m.t >= 1.0 && !m.done) {
          m.done = true;
          this.fx('flash', e.x, e.y, 30, 1, 170); this.sfx('flash');
          for (const p of this.alivePlayers()) if (U.dist(p.x, p.y * 2, e.x, e.y * 2) < 170) this.hurtPlayer(p, 0.6, e, { stun: 1.1, type: 'elec' });
        }
        return m.t > 1.4;
      }
      default: return true;
    }
  }
  bossSwing(e, r, mult) {
    this.fx('slash', e.x + e.f * r * 0.5, e.y, 40, e.f, 2);
    this.sfx('ehit');
    for (const p of this.alivePlayers()) {
      const dx = (p.x - e.x) * e.f;
      if (dx > -20 && dx < r * e.scale && Math.abs(p.y - e.y) < 26) this.hurtPlayer(p, mult, e, { knock: true });
    }
  }

  // ------------------------------------------------------------ снаряды
  addProj(o) { o.id = this.nid++; o.t = 0; o.hits = new Set(); this.projs.push(o); return o; }
  updateProjs(dt) {
    const W = CFG.WORLD.W;
    for (const pr of this.projs) {
      pr.t += dt;
      pr.life -= dt;
      if (pr.boomerang && pr.t > 0.8 && !pr.back) { pr.back = true; pr.hits.clear(); }
      if (pr.back) {
        const src = this.enemies.find((e) => e.id === pr.eid);
        if (src) { const dx = src.x - pr.x; pr.vx = Math.sign(dx) * 420; pr.vy = (src.y - pr.y) * 2; if (Math.abs(dx) < 20) pr.life = 0; }
      }
      pr.x += pr.vx * dt;
      pr.y += pr.vy * dt;
      if (pr.vz !== undefined) {
        if (pr.grav) pr.vz -= 600 * dt;
        pr.z += pr.vz * dt;
      }
      if (pr.fall) {
        if (pr.z <= 0) {
          pr.life = 0;
          this.fx('boom', pr.x, pr.y, 0, 1, pr.r);
          this.sfx('thud');
          const src = this.enemies.find((e) => e.id === pr.eid) || { dmg: 10 * Math.pow(1.2, this.ml()), ml: this.ml(), dead: true, def: {} };
          for (const p of this.alivePlayers()) if (U.dist(p.x, p.y * 2, pr.x, pr.y * 2) < pr.r + 8) this.hurtPlayer(p, pr.dmg, src, { type: pr.type });
        }
        continue;
      }
      if (pr.grav && pr.z <= 0) { pr.life = 0; this.fx('splat', pr.x, pr.y, 0, 1, pr.kind); }
      if (pr.x < this.camX - 80 || pr.x > this.camX + W + 80 || pr.y < -30 || pr.y > CFG.WORLD.depth + 30) pr.life = 0;
      if (pr.life <= 0) continue;
      if (pr.owner === 'p') {
        const p = this.players.get(pr.pid);
        if (!p || !p.d) { pr.life = 0; continue; }
        for (const e of this.enemies) {
          if (e.dead || e.def.invuln || pr.hits.has(e.id)) continue;
          const er = 12 * (e.scale || 1);
          if (Math.abs(e.x - pr.x) > er + 6 || Math.abs(e.y - pr.y) > CFG.WORLD.depthTol) continue;
          if (pr.z < e.z - 10 || pr.z > e.z + 70 * (e.scale || 1)) continue;
          pr.hits.add(e.id);
          if (pr.explodeOnHit) { this.explode(p, pr.x, pr.y, 80, pr.mult, 'fire'); pr.life = 0; break; }
          this.dmgEnemy(p, e, pr.mult, { flat: pr.flat, poison: pr.poison, basic: pr.basic });
          this.fx('spark', pr.x, pr.y, pr.z);
          if (pr.explode) { this.explode(p, e.x, e.y, 70, 1.2, 'fire'); pr.explode = false; }
          if (!pr.pierce) { pr.life = 0; break; }
        }
      } else {
        const src = this.enemies.find((e) => e.id === pr.eid) || { dmg: 10 * Math.pow(1.2, this.ml()), ml: this.ml(), dead: true, def: {} };
        for (const p of this.alivePlayers()) {
          if (pr.hits.has(p.pid) || p.ifr > 0) continue;
          if (Math.abs(p.x - pr.x) > 16 || Math.abs(p.y - pr.y) > 16 || pr.z > 80) continue;
          pr.hits.add(p.pid);
          if (pr.kind === 'flash') this.hurtPlayer(p, 0.6, src, { stun: 0.9, type: 'elec' });
          else this.hurtPlayer(p, pr.dmg, src, { type: pr.type });
          if (pr.kind === 'tomato') { p.buffs.slowed = 1.5; }
          if (!pr.boomerang) { pr.life = 0; this.fx('splat', pr.x, pr.y, pr.z, 1, pr.kind); break; }
        }
      }
    }
    this.projs = this.projs.filter((p) => p.life > 0);
  }

  // ------------------------------------------------------------ зоны на земле
  updateGround(dt) {
    for (const z of this.zones) {
      z.t += dt;
      if (z.kind === 'rain' || z.kind === 'fire') {
        z.tick -= dt;
        if (z.tick <= 0) {
          z.tick = z.every || 0.4;
          const p = this.players.get(z.pid);
          if (p && p.d) {
            for (const e of this.enemies) {
              if (e.dead || e.def.invuln) continue;
              const dx = e.x - z.x, dy = (e.y - z.y) * 2;
              if (dx * dx + dy * dy < z.r * z.r) this.dmgEnemy(p, e, z.mult, { type: z.kind === 'fire' ? 'fire' : undefined, noProc: true });
            }
            if (z.kind === 'rain') this.sfx('rain');
          }
        }
      } else if (z.kind === 'trap') {
        const p = this.players.get(z.pid);
        for (const e of this.enemies) {
          if (e.dead || e.def.invuln || !p) continue;
          if (Math.abs(e.x - z.x) < z.r && Math.abs(e.y - z.y) < z.r * 0.6) { this.explode(p, z.x, z.y, z.boomR, z.mult, 'fire'); z.t = z.dur; break; }
        }
      }
    }
    this.zones = this.zones.filter((z) => z.t < z.dur);
  }

  // ------------------------------------------------------------ лут на земле
  updateDrops(dt) {
    const R = CFG.DROP.pickupRadius;
    for (const d of this.drops) {
      d.t += dt;
      if (d.t < 0.5) continue;
      const p = this.players.get(d.owner);
      if (!p || !p.connected || p.state === 'down') continue;
      if (Math.abs(p.x - d.x) < R && Math.abs(p.y - d.y) < R * 0.7) {
        d.taken = true;
        this.pickup(p, d.item);
      }
    }
    this.drops = this.drops.filter((d) => !d.taken && d.x > this.camX - 200);
  }
  pickup(p, it) {
    if (p.bag.length >= CFG.DROP.bagSize) {
      // авто-разбор самого слабого
      let wi = 0;
      for (let i = 1; i < p.bag.length; i++) if (p.bag[i].power < p.bag[wi].power) wi = i;
      if (p.bag[wi].power < it.power) p.bag.splice(wi, 1);
      else { this.emit(['pk', it, 1], p.pid); return; }
    }
    p.bag.push(it);
    if (!p.equip[it.slot]) { p.equip[it.slot] = it; p.bag.pop(); Combat.derive(p); }
    else p.lastPicked = it.id;
    if (!p.stats.best || it.rarity > p.stats.best.rarity || (it.rarity === p.stats.best.rarity && it.power > p.stats.best.power)) p.stats.best = it;
    p.invVer++;
    this.emit(['pk', it, 0], p.pid);
    this.sfx('pickup' + Math.min(it.rarity, 5), p.pid);
    if (this.levelIdx === 0) this.hint('loot');
  }

  // ------------------------------------------------------------ снимок для сети/рендера
  snapshot(pid) {
    const r = (v) => Math.round(v);
    const P = [];
    for (const p of this.players.values()) {
      if (!p.inGame) continue;
      let fl = 0;
      if (p.state === 'down') fl |= PF.DOWN;
      if (p.buffs.shield) fl |= PF.SHIELD;
      if (p.buffs.taunt) fl |= PF.TAUNT;
      if (p.buffs.rage) fl |= PF.RAGE;
      if (p.ifr > 0) fl |= PF.IFR;
      if (!p.connected) fl |= PF.AWAY;
      if (p.allies) fl |= PF.TEAM;
      if (p.buffs.allyShield) fl |= PF.ASHIELD;
      P.push([p.pid, r(p.x), r(p.y), r(p.z), p.f, p.anim, p.cls, r(p.hp), p.d.maxHp, fl, Math.round(p.revive * 100), p.d.w.look, Math.floor(p.ult), p.level, p.name, p.allies || 0]);
    }
    const E = [];
    for (const e of this.enemies) {
      let fl = 0;
      if (e.elite) fl |= EF.ELITE;
      if (e.st.burnT > 0) fl |= EF.BURN;
      if (e.st.poisonT > 0) fl |= EF.POISON;
      if (e.st.slowT > 0) fl |= EF.SLOW;
      if (e.st.stunT > 0) fl |= EF.STUN;
      if (e.flash > 0) fl |= EF.FLASH;
      if (e.isBoss) fl |= EF.BOSS;
      if (e.anim === 'windup') fl |= EF.WIND;
      if (e.inv > 0) fl |= EF.INV;
      E.push([e.id, e.type, r(e.x), r(e.y), r(e.z), e.f, e.dead ? 'dead' : e.anim, Math.max(0, Math.round((e.hp / e.maxHp) * 1000)), fl, e.scale || 1, e.form || 0]);
    }
    const R = this.projs.map((p) => [p.id, p.kind, r(p.x), r(p.y), r(p.z || 0), p.vx >= 0 ? 1 : -1, p.vy ? Math.round(p.vy) : 0]);
    const Z = this.zones.map((z) => [z.id, z.kind, r(z.x), r(z.y), z.r, Math.round((z.t / z.dur) * 100), z.w || 0]);
    const D = this.drops.filter((d) => d.owner === pid).map((d) => [d.id, r(d.x), r(d.y), d.item.rarity, d.item.slot]);
    const s = { t: this.t, ph: this.phase, lv: this.levelIdx, cam: r(this.camX), P, E, R, Z, D };
    const me = this.players.get(pid);
    if (me && me.inGame) {
      const C = CFG.CLASSES[me.cls];
      s.me = {
        hp: r(me.hp), maxHp: me.d.maxHp, ult: Math.floor(me.ult), xp: Math.floor(me.xp), xpNeed: CFG.LEVELING.xpNeed(me.level), level: me.level,
        cds: [me.cds.j, me.cds.k, me.cds.l].map((v) => Math.round(v * 10) / 10),
        cdMax: ['j', 'k', 'l'].map((k) => C.skills[k].cd * (1 - me.d.cdr)),
        combo: me.combo, comboMult: me.comboMult, allies: me.allies || 0, tp: me.talentPts, dodge: Math.round(me.dodgeCd * 10) / 10,
        rage: me.buffs.rage ? Math.round(me.buffs.rage * 10) / 10 : 0, lastPicked: me.lastPicked,
        spd: Math.round(C.speed * me.d.moveSpeed * (me.buffs.slowed ? 0.6 : 1)),
      };
    }
    if (this.boss && !this.boss.dead) s.boss = [this.boss.def.name, Math.round((this.boss.hp / this.boss.maxHp) * 1000), this.boss.phase, this.boss.ai.phases.length];
    if (this.phase === 'cutscene' && this.cs) s.cs = [this.cs.lines[this.cs.i], this.cs.i, this.cs.lines.length, this.cs.votes.size, this.activePlayers().length, this.cs.votes.has(pid) ? 1 : 0];
    if (this.phase === 'credits') s.cr = this.credits();
    return s;
  }
  inventory(pid) {
    const p = this.players.get(pid);
    if (!p || !p.inGame) return null;
    const d = p.d;
    return {
      v: p.invVer, equip: p.equip, bag: p.bag, talents: p.talents, tp: p.talentPts, cls: p.cls, level: p.level,
      stats: { str: d.str, dex: d.dex, vit: d.vit, maxHp: d.maxHp, armor: d.armor, crit: d.critChance, critMult: d.critMult, atkSpeed: d.atkSpeed,
        dmgPct: d.dmgPct, lifesteal: d.lifesteal, cdr: d.cdr, statMult: d.statMult, resAll: d.resAll, bossDmg: d.bossDmg, flat: d.flat,
        armorPen: d.armorPen, specials: [...d.specials], dps: Math.round(Loot.weaponDps(d.w) * d.statMult * (1 + d.dmgPct) * d.atkSpeed) },
    };
  }
  credits() {
    return [...this.players.values()].filter((p) => p.inGame).map((p) => ({
      name: p.name, cls: p.cls, level: p.level, ...p.stats,
      best: p.stats.best ? { name: p.stats.best.name, rarity: p.stats.best.rarity } : null,
    }));
  }
}
