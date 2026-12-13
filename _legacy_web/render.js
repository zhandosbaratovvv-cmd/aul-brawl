// Phaser-сцена: рисует состояние мира (у хоста — напрямую, у клиента — интерполированное)
const DMG_COLORS = ['#ffffff', '#ff8a2a', '#7fd8ff', '#7dff5a', '#ffe84a', '', '', '', '', '#6aff8a'];

class GameScene extends Phaser.Scene {
  constructor() { super('game'); }

  create() {
    Sprites.build(this);
    const W = CFG.WORLD.W, GT = CFG.WORLD.groundTop;
    this.theme = null;
    this.sky = this.add.image(0, 0, 'bg_sky_aul').setOrigin(0, 0).setScrollFactor(0).setDepth(-100);
    this.far = this.add.tileSprite(0, 0, W, GT, 'bg_far_aul').setOrigin(0, 0).setScrollFactor(0).setDepth(-90);
    this.mid = this.add.tileSprite(0, 0, W, GT, 'bg_mid_aul').setOrigin(0, 0).setScrollFactor(0).setDepth(-80);
    this.ground = this.add.tileSprite(0, GT, W, CFG.WORLD.H - GT, 'bg_ground_aul').setOrigin(0, 0).setScrollFactor(0).setDepth(-70);
    this.gfxGround = this.add.graphics().setDepth(-60);
    this.gfxTop = this.add.graphics().setDepth(5000);
    this.ents = new Map();     // key → {spr, shadow, anim, at, ...}
    this.texts = [];
    this.bubbles = [];
    this.fxs = [];
    this.seen = new Set();
    this.time0 = 0;
    this.cameras.main.setRoundPixels(true);
    Input.bindCanvas(this.game.canvas);
    App.sceneReady(this);
  }

  setTheme(t) {
    if (this.theme === t) return;
    this.theme = t;
    this.sky.setTexture('bg_sky_' + t);
    this.far.setTexture('bg_far_' + t);
    this.mid.setTexture('bg_mid_' + t);
    this.ground.setTexture('bg_ground_' + t);
  }

  update(time, deltaMs) {
    const dt = Math.min(0.05, deltaMs / 1000);
    App.tick(dt);
    const v = App.view();
    if (v && v.ph === 'cutscene') { this.drawCutscene(v); return; }
    if (this.stage) { for (const o of this.stage) o.destroy(); this.stage = null; }
    if (!v || v.ph !== 'play') { this.hideAll(); return; }
    this.draw(v, dt);
  }

  // Постановка катсцены: герои слева, собеседник справа
  drawCutscene(v) {
    this.hideAll();
    const lv = LEVELS[Math.min(LEVELS.length - 1, v.lv)];
    const line = v.cs ? v.cs[0] : null;
    const who = line ? line[0] : 'narrator';
    const npcLevel = { bolat: 0, ataman: 1, tursynbay: 2, robot: 3, zhadybek: 4, sheep: 4 }[who];
    this.setTheme(npcLevel !== undefined ? LEVELS[npcLevel].bg : lv.bg);
    const cam = this.cameras.main.scrollX;
    if (!this.stage) this.stage = [];
    const now = this.time.now / 1000;
    const want = [];
    const heroes = v.P.filter((p) => !(p[9] & PF.AWAY));
    const SPK = { mergen: 'archer', paluan: 'tank', batyr: 'sword' };
    heroes.forEach((p, i) => want.push({ key: Sprites.heroKey(p[6], p[11]), x: 140 + i * 70, y: 10 + (i % 2) * 14, f: 1, talk: SPK[who] === p[6] }));
    const NPC = { aksakal: ['npc_aksakal', 1], bolat: ['npc_bolat', 1], ataman: ['en_ataman', 1.2], apai: ['en_apai', 1.35], tursynbay: ['en_bazarking', 1.4],
      robot: ['en_excavator', 0.9], zhadybek: ['en_zhadybek', 1.35], sheep: ['en_ram', 1.6] };
    if (NPC[who]) want.push({ key: NPC[who][0], x: 480, y: 16, f: -1, talk: true, sc: NPC[who][1] });
    while (this.stage.length < want.length * 2) this.stage.push(this.add.sprite(0, 0, 'shadow'));
    for (let i = 0; i < this.stage.length; i++) this.stage[i].setVisible(false);
    want.forEach((w, i) => {
      const s = this.stage[i * 2], sh = this.stage[i * 2 + 1];
      if (s.texture.key !== w.key) s.setTexture(w.key, 'idle0');
      const bob = w.talk ? Math.floor(now * 6) % 2 : 0;
      s.setFrame(w.talk ? (Math.floor(now * 5) % 2 ? 'cast' : 'idle0') : Math.floor(now * 2) % 2 ? 'idle1' : 'idle0');
      s.setOrigin(0.5, 1).setScale(w.sc || 1).setPosition(cam + w.x, this.sy(w.y, bob)).setFlipX(w.f < 0).setDepth(1000 + w.y).setVisible(true);
      sh.setTexture('shadow').setPosition(cam + w.x, this.sy(w.y, 0) + 1).setDepth(-50).setScale(1.2 * (w.sc || 1)).setVisible(true);
    });
    this.far.tilePositionX = cam * 0.2; this.mid.tilePositionX = cam * 0.5; this.ground.tilePositionX = cam;
  }

  hideAll() {
    for (const e of this.ents.values()) { e.spr.setVisible(false); if (e.shadow) e.shadow.setVisible(false); if (e.tag) e.tag.setVisible(false); }
    this.gfxGround.clear(); this.gfxTop.clear();
  }

  sy(y, z) { return CFG.WORLD.groundTop + y - z; }

  ent(key, tex, frame) {
    let e = this.ents.get(key);
    if (!e) {
      const spr = this.add.sprite(0, 0, tex, frame).setOrigin(0.5, 1);
      const shadow = this.add.image(0, 0, 'shadow').setDepth(-50);
      e = { spr, shadow, anim: null, at: 0, tex };
      this.ents.set(key, e);
    }
    if (e.tex !== tex) { e.spr.setTexture(tex, frame); e.tex = tex; }
    e.mark = this.markId;
    return e;
  }

  frame(anim, t, isEnemy) {
    switch (anim) {
      case 'idle': return Math.floor(t * 2.5) % 2 ? 'idle1' : 'idle0';
      case 'walk': return 'walk' + (Math.floor(t * 9) % 4);
      case 'atk1': case 'atk2': case 'atk3': return anim;
      case 'shoot': return t < 0.08 ? 'atk0' : 'atk1';
      case 'cast': return 'cast';
      case 'dodge': case 'flip': case 'jump': return 'jump';
      case 'slam': return t < 0.3 ? 'jump' : 'atk2';
      case 'dash': return 'dash';
      case 'spin': return Math.floor(t * 14) % 2 ? 'spin1' : 'spin0';
      case 'hurt': return 'hurt';
      case 'down': case 'dead': return 'down';
      case 'windup': return 'atk0';
      case 'attack': return isEnemy ? 'atk1' : 'atk1';
      default: return 'idle0';
    }
  }

  draw(v, dt) {
    const W = CFG.WORLD.W;
    this.markId = (this.markId || 0) + 1;
    const now = this.time.now / 1000;
    this.setTheme(LEVELS[v.lv].bg);
    const cam = v.cam;
    this.cameras.main.scrollX = cam;
    this.far.tilePositionX = cam * 0.2 / Sprites.S * Sprites.S;
    this.mid.tilePositionX = cam * 0.5;
    this.ground.tilePositionX = cam;
    const gg = this.gfxGround, gt = this.gfxTop;
    gg.clear(); gt.clear();

    // ---- зоны на земле
    for (const z of v.Z) {
      const [, kind, x, y, r, pct, w] = z;
      const sy = this.sy(y, 0);
      const k = pct / 100;
      if (kind === 'tele') {
        gg.fillStyle(0xff2030, 0.12 + 0.25 * k); gg.fillEllipse(x, sy, r * 2, r);
        gg.lineStyle(2, 0xff4050, 0.8); gg.strokeEllipse(x, sy, r * 2, r);
        gg.fillStyle(0xff2030, 0.35); gg.fillEllipse(x, sy, r * 2 * k, r * k);
      } else if (kind === 'teleLine') {
        gg.fillStyle(0xff2030, 0.12 + 0.3 * k); gg.fillRect(x, sy - r, w, r * 2);
        gg.lineStyle(1, 0xff6070, 0.9); gg.strokeRect(x, sy - r, w, r * 2);
      } else if (kind === 'beam') {
        gt.fillStyle(0xff4040, 0.7); gt.fillRect(x, sy - 40 - r, w, r * 2);
        gt.fillStyle(0xffffff, 0.9); gt.fillRect(x, sy - 40 - 3, w, 6);
      } else if (kind === 'rain') {
        gg.fillStyle(0x6ab0ff, 0.16); gg.fillEllipse(x, sy, r * 2, r);
        gg.lineStyle(1, 0xaad8ff, 0.6); gg.strokeEllipse(x, sy, r * 2, r);
        for (let i = 0; i < 7; i++) {
          const ax = x + (Math.random() - 0.5) * r * 1.8, ay = sy + (Math.random() - 0.5) * r * 0.8;
          const h = Math.random() * 120;
          gt.lineStyle(2, 0xe8e8e8, 0.9); gt.lineBetween(ax - 2, ay - h - 14, ax, ay - h);
        }
      } else if (kind === 'fire') {
        gg.fillStyle(0xff6a1a, 0.35 + Math.random() * 0.2); gg.fillEllipse(x, sy, r * 1.6, r * 0.6);
        gg.fillStyle(0xffd040, 0.5); gg.fillEllipse(x + (Math.random() - 0.5) * 8, sy - 4, r * 0.6, r * 0.5);
      } else if (kind === 'trap') {
        gg.fillStyle(0x5a3a1a, 1); gg.fillRect(x - 7, sy - 3, 14, 5);
        gg.fillStyle(0xcfd6e0, 1); for (let i = 0; i < 4; i++) gg.fillTriangle(x - 7 + i * 4, sy - 3, x - 5 + i * 4, sy - 8, x - 3 + i * 4, sy - 3);
      }
    }

    // ---- лут (только свой)
    for (const d of v.D) {
      const [id, x, y, rar, slot] = d;
      const e = this.ent('d' + id, `drop_${slot}_${rar}`);
      const bob = Math.sin(now * 4 + id) * 3;
      e.spr.setPosition(x, this.sy(y, 10 + bob)).setDepth(1000 + y).setVisible(true).setOrigin(0.5, 0.5);
      e.shadow.setPosition(x, this.sy(y, 0)).setVisible(true).setScale(0.8);
      if (rar >= 2) {
        const col = Phaser.Display.Color.HexStringToColor(CFG.RARITY[rar].color).color;
        const h = 30 + rar * 18;
        gg.fillStyle(col, 0.18 + 0.08 * Math.sin(now * 6 + id)); gg.fillRect(x - 5, this.sy(y, h), 10, h);
        gg.fillStyle(col, 0.3); gg.fillEllipse(x, this.sy(y, 0), 30, 10);
      }
    }

    // ---- игроки
    const meId = App.pid;
    for (const p of v.P) {
      const [pid, x, y, z, f, anim, cls, hp, maxHp, fl, rev, look, , level, name, allies] = p;
      const e = this.ent('p' + pid, Sprites.heroKey(cls, look), 'idle0');
      if (fl & PF.AWAY) { e.spr.setVisible(false); e.shadow.setVisible(false); if (e.tag) e.tag.setVisible(false); continue; }
      if (e.anim !== anim) { e.anim = anim; e.at = now; }
      const t = now - e.at;
      e.spr.setFrame(this.frame(anim, t, false));
      e.spr.setPosition(x, this.sy(y, z)).setDepth(1000 + y + 0.5).setFlipX(f < 0).setVisible(true);
      e.spr.setAngle(anim === 'dodge' ? f * Math.min(360, t * 1125) : 0);
      if (anim === 'dodge') e.spr.setOrigin(0.5, 0.75); else e.spr.setOrigin(0.5, 1);
      e.spr.setAlpha(fl & PF.IFR && anim !== 'dodge' ? (Math.floor(now * 20) % 2 ? 0.45 : 1) : 1);
      if (fl & PF.RAGE) e.spr.setTint(0xff9090); else if (fl & PF.SHIELD) e.spr.setTint(0xb0d8ff); else e.spr.clearTint();
      e.shadow.setPosition(x, this.sy(y, 0) + 1).setVisible(true).setScale(cls === 'tank' ? 1.4 : 1.1);
      // кольцо игрока
      const col = Phaser.Display.Color.HexStringToColor(CFG.CLASSES[cls].color).color;
      gg.lineStyle(pid === meId ? 2 : 1, col, pid === meId ? 0.9 : 0.6); gg.strokeEllipse(x, this.sy(y, 0) + 1, 34, 11);
      if (fl & PF.TEAM) { gg.lineStyle(1, 0xffe84a, 0.35 + 0.15 * Math.sin(now * 5)); gg.strokeEllipse(x, this.sy(y, 0) + 1, 44, 15); }
      if (fl & PF.SHIELD) { gt.lineStyle(2, 0x9fd8ff, 0.7); gt.strokeCircle(x, this.sy(y, z) - 34, 32); gt.lineStyle(1, 0x9fd8ff, 0.3); gt.strokeCircle(x, this.sy(y, 0) - 30, 130); }
      if (fl & PF.TAUNT) { gt.lineStyle(2, 0xff4040, 0.4 + 0.3 * Math.sin(now * 10)); gt.strokeEllipse(x, this.sy(y, 0), 60, 20); }
      if (fl & PF.ASHIELD) { gt.lineStyle(1, 0x9fd8ff, 0.8); gt.strokeCircle(x, this.sy(y, z) - 34, 26); }
      // табличка
      if (!e.tag) e.tag = this.add.text(0, 0, '', { fontFamily: 'Trebuchet MS, Arial', fontSize: '11px', fontStyle: 'bold', color: '#fff', stroke: '#000', strokeThickness: 3 }).setOrigin(0.5, 1);
      e.tag.setText(name).setColor(CFG.CLASSES[cls].color).setPosition(x, this.sy(y, z) - 84).setDepth(4000).setVisible(true);
      // полоса HP над союзниками
      const hpy = this.sy(y, z) - 82;
      gt.fillStyle(0x000000, 0.7); gt.fillRect(x - 17, hpy, 34, 4);
      gt.fillStyle(hp / maxHp > 0.35 ? 0x4ade4a : 0xff4040, 1); gt.fillRect(x - 16, hpy + 1, 32 * U.clamp(hp / maxHp, 0, 1), 2);
      if (fl & PF.DOWN) {
        const k = rev / 100;
        const cy = this.sy(y, 0) - 40;
        gt.lineStyle(4, 0x000000, 0.6); gt.strokeCircle(x, cy, 14);
        if (k > 0) { gt.lineStyle(4, 0x6aff8a, 1); gt.beginPath(); gt.arc(x, cy, 14, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * k); gt.strokePath(); }
        if (!e.help) e.help = this.add.text(0, 0, 'ПОДНИМИ!', { fontFamily: 'Trebuchet MS, Arial', fontSize: '12px', fontStyle: 'bold', color: '#ffe84a', stroke: '#000', strokeThickness: 3 }).setOrigin(0.5).setDepth(4001);
        e.help.setPosition(x, cy - 24).setVisible(Math.floor(now * 3) % 2 === 0);
      } else if (e.help) e.help.setVisible(false);
      void allies;
    }

    // ---- враги
    for (const en of v.E) {
      const [id, type, x, y, z, f, anim, hpk, fl, scale, form] = en;
      const key = Sprites.enemyKey(type, form);
      const e = this.ent('e' + id, key, 'idle0');
      if (e.anim !== anim) { e.anim = anim; e.at = now; }
      const t = now - e.at;
      let sc = scale;
      if (type === 'zhadybek' && form === 2) sc = 1.7;
      if (type === 'zhadybek' && form === 1) sc = 1.0;
      e.spr.setFrame(this.frame(anim, t, true)).setScale(sc);
      e.spr.setPosition(x, this.sy(y, z)).setDepth(1000 + y).setFlipX(f < 0).setVisible(true);
      e.spr.setAlpha(anim === 'dead' ? Math.max(0, 1 - t * 1.4) : fl & EF.INV ? 0.6 : 1);
      e.spr.setAngle(0);
      if (fl & EF.FLASH) e.spr.setTintFill(0xffffff);
      else if (fl & EF.WIND && Math.floor(now * 16) % 2) e.spr.setTint(0xff8080);
      else if (fl & EF.BURN) e.spr.setTint(Math.floor(now * 10) % 2 ? 0xffa060 : 0xffffff);
      else if (fl & EF.POISON) e.spr.setTint(0xa0ff90);
      else if (fl & EF.SLOW) e.spr.setTint(0x9fd8ff);
      else if (fl & EF.ELITE) e.spr.setTint(0xfff0a0);
      else e.spr.clearTint();
      const w = e.spr.displayWidth;
      e.shadow.setPosition(x, this.sy(y, 0) + 1).setVisible(true).setScale(Math.max(1, w / 40));
      if (fl & EF.ELITE) { gg.lineStyle(2, 0xffcc33, 0.6 + 0.3 * Math.sin(now * 6)); gg.strokeEllipse(x, this.sy(y, 0), w * 0.9, 14); }
      if (fl & EF.STUN) for (let i = 0; i < 3; i++) { const a = now * 5 + i * 2.1; gt.fillStyle(0xffe84a, 1); gt.fillRect(x + Math.cos(a) * 12 - 2, this.sy(y, z) - e.spr.displayHeight - 4 + Math.sin(a) * 3, 4, 4); }
      if (!(fl & EF.BOSS) && hpk < 1000 && anim !== 'dead' && type !== 'cart') {
        const hy = this.sy(y, z) - e.spr.displayHeight * 0.85 - 6;
        gt.fillStyle(0x000000, 0.7); gt.fillRect(x - 15, hy, 30, 4);
        gt.fillStyle(fl & EF.ELITE ? 0xffcc33 : 0xff4040, 1); gt.fillRect(x - 14, hy + 1, 28 * hpk / 1000, 2);
      }
    }

    // ---- снаряды
    for (const pr of v.R) {
      const [id, kind, x, y, z, dir, vy] = pr;
      let e;
      if (kind === 'ram') {
        e = this.ent('r' + id, 'en_ram', 'walk0');
        e.spr.setFrame('walk' + (Math.floor(now * 12) % 4));
      } else e = this.ent('r' + id, 'p_' + kind);
      e.spr.setOrigin(0.5, 0.5).setPosition(x, this.sy(y, z)).setDepth(1000 + y + 1).setFlipX(dir < 0).setVisible(true);
      const spinK = ['tapok', 'nut', 'coin', 'shoe', 'case', 'rock', 'melon', 'tire', 'hay', 'kumys', 'coal'].includes(kind);
      if (spinK) e.spr.setAngle((now * 720) % 360);
      else if (kind === 'rocket') e.spr.setAngle(90);
      else e.spr.setAngle(Math.atan2(vy * 0.5, 600) * 57 * dir);
      e.shadow.setPosition(x, this.sy(y, 0)).setVisible(z > 2).setScale(0.6);
      if (kind === 'firearrow' && Math.random() < 0.6) this.particle(x - dir * 10, this.sy(y, z), 0xff8a2a, 0.3);
      if (kind === 'wave') e.spr.setAlpha(0.85);
    }

    // ---- убрать пропавшее
    for (const [k, e] of this.ents) {
      if (e.mark !== this.markId) {
        if (k[0] === 'd' && e.spr.visible) this.fxSparkle(e.spr.x, e.spr.y);
        e.spr.destroy(); e.shadow.destroy(); if (e.tag) e.tag.destroy(); if (e.help) e.help.destroy();
        this.ents.delete(k);
      }
    }
    this.updateTexts(dt, v);
  }

  // ------------------------------------------------------------ события
  onEvent(ev, v) {
    const now = this.time.now / 1000;
    switch (ev[0]) {
      case 'd': {
        const [, x, y, z, amt, ti, crit, toP] = ev;
        const col = ti === 9 ? DMG_COLORS[9] : toP ? '#ff5a5a' : DMG_COLORS[ti] || '#fff';
        const txt = (ti === 9 ? '+' : '') + U.fmt(amt) + (crit ? '!' : '');
        this.floatText(x + (Math.random() - 0.5) * 14, this.sy(y, z), txt, col, crit ? 22 : toP ? 13 : 14, crit);
        break;
      }
      case 'fx': this.effect(ev[1], ev[2], ev[3], ev[4], ev[5], ev[6]); break;
      case 'sh': this.cameras.main.shake(120 + ev[1] * 20, 0.002 * ev[1]); break;
      case 'b': this.bubble(ev[1], ev[2], ev[3]); break;
      default: break;
    }
    void now; void v;
  }
  floatText(x, y, text, color, size, crit) {
    const t = this.add.text(x, y, text, { fontFamily: 'Impact, Trebuchet MS, Arial Black, sans-serif', fontSize: size + 'px', color, stroke: '#1b1226', strokeThickness: crit ? 5 : 4 }).setOrigin(0.5, 1).setDepth(6000);
    this.texts.push({ t, life: crit ? 1.0 : 0.8, vy: crit ? -70 : -55, vx: (Math.random() - 0.5) * 30, crit, age: 0 });
    if (this.texts.length > 90) { const o = this.texts.shift(); o.t.destroy(); }
  }
  updateTexts(dt, v) {
    for (const o of this.texts) {
      o.age += dt; o.life -= dt;
      o.t.x += o.vx * dt; o.t.y += o.vy * dt; o.vy += 60 * dt;
      if (o.crit) o.t.setScale(o.age < 0.1 ? 1 + (0.1 - o.age) * 6 : 1);
      o.t.setAlpha(Math.min(1, o.life * 3));
    }
    this.texts = this.texts.filter((o) => { if (o.life <= 0) { o.t.destroy(); return false; } return true; });
    // пузыри речи следуют за персонажем
    for (const b of this.bubbles) {
      b.life -= dt;
      const ent = this.ents.get((b.kind === 'p' ? 'p' : 'e') + b.id);
      if (ent && ent.spr.visible) b.t.setPosition(ent.spr.x, ent.spr.y - ent.spr.displayHeight - (b.kind === 'p' ? 22 : 8));
      b.t.setAlpha(Math.min(1, b.life * 2));
    }
    this.bubbles = this.bubbles.filter((b) => { if (b.life <= 0) { b.t.destroy(); return false; } return true; });
    for (const f of this.fxs) { f.life -= dt; if (f.update) f.update(dt, f); }
    this.fxs = this.fxs.filter((f) => { if (f.life <= 0) { f.o.destroy(); return false; } return true; });
    void v;
  }
  bubble(kind, id, text) {
    for (const b of this.bubbles) if (b.kind === kind && b.id === id) b.life = 0;
    const t = this.add.text(0, -100, text, { fontFamily: 'Trebuchet MS, Arial', fontSize: '12px', fontStyle: 'bold', color: '#1b1226', backgroundColor: '#fffbe8', padding: { x: 5, y: 3 }, wordWrap: { width: 180 } }).setOrigin(0.5, 1).setDepth(7000);
    this.bubbles.push({ kind, id, t, life: 2.6 });
  }
  particle(x, y, col, life, vx = 0, vy = -30) {
    const o = this.add.image(x, y, 'fx_px').setTint(col).setDepth(5500);
    this.fxs.push({ o, life, update: (dt, f) => { f.o.x += vx * dt; f.o.y += vy * dt; f.o.setAlpha(f.life / life); } });
  }
  fxSparkle(x, y) { for (let i = 0; i < 6; i++) this.particle(x, y, 0xffffff, 0.4, (Math.random() - 0.5) * 120, -Math.random() * 120); }
  effect(name, x, y, z, f, extra) {
    const sy = this.sy(y, z);
    const add = (key, life, opts = {}) => {
      const o = this.add.image(x + (opts.dx || 0), sy + (opts.dy || 0), key).setDepth(opts.depth || 5200).setFlipX(f < 0);
      if (opts.tint) o.setTint(opts.tint);
      if (opts.scale) o.setScale(opts.scale);
      this.fxs.push({ o, life, update: opts.update || ((dt, fx) => fx.o.setAlpha(fx.life / life)) });
      return o;
    };
    switch (name) {
      case 'slash': add('fx_slash' + (extra || 0), 0.15, { dx: f * 4, scale: 1.2 }); break;
      case 'spark': add('fx_spark', 0.12, { scale: 1.5 }); break;
      case 'boom': case 'bigboom': {
        const r = name === 'bigboom' ? 140 : extra || 60;
        const g = this.add.graphics().setDepth(5300);
        this.fxs.push({ o: g, life: 0.4, update: (dt, fx) => {
          const k = 1 - fx.life / 0.4;
          g.clear(); g.fillStyle(0xffd040, 0.7 * (1 - k)); g.fillCircle(x, sy - 10, r * 0.6 * (0.4 + k));
          g.fillStyle(0xff6a1a, 0.8 * (1 - k)); g.fillCircle(x, sy - 10, r * 0.4 * (0.3 + k));
          g.lineStyle(3, 0xffffff, 1 - k); g.strokeEllipse(x, this.sy(y, 0), r * 2 * k, r * k);
        } });
        for (let i = 0; i < 10; i++) this.particle(x, sy - 10, i % 2 ? 0xffa040 : 0x555560, 0.6, (Math.random() - 0.5) * 300, -Math.random() * 200);
        break;
      }
      case 'quake': case 'ring': case 'nova': {
        const r = extra || 100;
        const col = name === 'ring' ? 0xff4040 : name === 'nova' ? 0x9fd8ff : 0xffe0a0;
        const g = this.add.graphics().setDepth(name === 'ring' ? 5300 : -55);
        this.fxs.push({ o: g, life: 0.5, update: (dt, fx) => {
          const k = 1 - fx.life / 0.5;
          g.clear(); g.lineStyle(4, col, 1 - k); g.strokeEllipse(x, this.sy(y, 0), r * 2 * k, r * k);
          g.fillStyle(col, 0.15 * (1 - k)); g.fillEllipse(x, this.sy(y, 0), r * 2 * k, r * k);
        } });
        if (name === 'quake') for (let i = 0; i < 12; i++) this.particle(x + (Math.random() - 0.5) * r * 2, this.sy(y, 0), 0x8a6a4a, 0.5, 0, -Math.random() * 160);
        break;
      }
      case 'poof': for (let i = 0; i < 5; i++) add('fx_puff', 0.5, { dx: (Math.random() - 0.5) * 20, dy: -Math.random() * 20, scale: 1 + Math.random() }); break;
      case 'splat': for (let i = 0; i < 6; i++) this.particle(x, sy, extra === 'tomato' ? 0xe8322a : extra === 'kumys' ? 0xffffff : 0x9aa0aa, 0.4, (Math.random() - 0.5) * 160, -Math.random() * 120); break;
      case 'zap': {
        const [tx, ty] = extra;
        const g = this.add.graphics().setDepth(5400);
        this.fxs.push({ o: g, life: 0.18, update: () => {
          g.clear(); g.lineStyle(2, 0xffe84a, 1); g.beginPath(); g.moveTo(x, sy);
          for (let i = 1; i <= 5; i++) { const k = i / 5; g.lineTo(U.lerp(x, tx, k) + (Math.random() - 0.5) * 14, U.lerp(sy, this.sy(ty, 30), k) + (Math.random() - 0.5) * 14); }
          g.strokePath();
        } });
        break;
      }
      case 'lvl': case 'revive': case 'ult': {
        const col = name === 'lvl' ? 0xffe84a : name === 'revive' ? 0x6aff8a : 0xff80ff;
        for (let i = 0; i < 24; i++) { const a = (i / 24) * Math.PI * 2; this.particle(x + Math.cos(a) * 16, sy - 30 + Math.sin(a) * 16, col, 0.8, Math.cos(a) * 90, Math.sin(a) * 90 - 40); }
        if (name === 'lvl') this.floatText(x, sy - 90, 'ДЕҢГЕЙ!', '#ffe84a', 18, true);
        break;
      }
      case 'flash': {
        const g = this.add.rectangle(this.cameras.main.scrollX, 0, CFG.WORLD.W, CFG.WORLD.H, 0xffffff, 0.8).setOrigin(0, 0).setDepth(9000);
        this.fxs.push({ o: g, life: 0.35, update: (dt, fx) => g.setAlpha(fx.life * 2) });
        break;
      }
      default: break;
    }
  }
}
