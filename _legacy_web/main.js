// Точка входа: меню → лобби → игра. Хост крутит World, клиенты шлют ввод и получают снимки.
const App = {
  role: null, pid: null, code: null, net: null, world: null, scene: null,
  token: null, name: '',
  // хост
  cid2pid: new Map(), pid2cid: new Map(), lastSeen: new Map(), peerEv: new Map(), sentInv: new Map(),
  snapAcc: 0, lobbyAcc: 0, simAcc: 0, countdown: 0, localEv: [],
  // клиент
  snaps: [], inv: null, lobbySt: null, pred: null, lastMsg: 0, inAcc: 0, reconnecting: false, leaving: false,
  uiAcc: 0, lastPh: null, joined: false, hostKind: null,

  boot() {
    this.token = sessionStorage.getItem('aul_token') || localStorage.getItem('aul_token') || U.token();
    sessionStorage.setItem('aul_token', this.token);
    Input.init();
    UI.init({ next: () => Input.press(CNT.NEXT), skip: () => Input.press(CNT.SKIP) });
    Input.local.inventory = () => { if (this.inGame()) UI.toggleInv(); };
    Input.local.mute = () => document.getElementById('btn-mute').click();
    Input.local.anyKey = () => Audio8.init();
    document.addEventListener('pointerdown', () => Audio8.init());
    window.addEventListener('beforeunload', () => { this.leaving = true; if (this.net) this.net.close(); });
    new Phaser.Game({
      type: Phaser.AUTO, width: CFG.WORLD.W, height: CFG.WORLD.H, parent: 'game', pixelArt: true, backgroundColor: '#140c1c',
      scale: { mode: Phaser.Scale.FIT, autoCenter: Phaser.Scale.CENTER_BOTH }, scene: [GameScene], banner: false,
      audio: { noAudio: true },
    });
    // Таймер в воркере: не засыпает в фоновой вкладке (важно для хоста)
    let last = performance.now();
    const tick = () => { const now = performance.now(); const dt = Math.min(0.1, (now - last) / 1000); last = now; this.netTick(dt); };
    try {
      const blob = new Blob(['setInterval(()=>postMessage(0),16)'], { type: 'text/javascript' });
      const wk = new Worker(URL.createObjectURL(blob));
      wk.onmessage = tick;
    } catch (e) { setInterval(tick, 16); }
  },

  sceneReady(scene) {
    this.scene = scene;
    const m = location.hash.match(/([A-Za-z]{4})/);
    const qroom = new URLSearchParams(location.search).get('room');
    const code = (qroom || (m && m[1]) || '').toUpperCase();
    let save = null;
    try { save = JSON.parse(localStorage.getItem('aul_host_save') || 'null'); if (save && save.v !== CFG.VERSION) save = null; } catch (e) { save = null; }
    UI.menu({
      save,
      onCreate: (name) => this.createGame(name, null),
      onContinue: (name) => this.createGame(name, save),
      onJoin: (name, c) => this.joinGame(name, c),
    });
    Audio8.play('menu');
    if (code) { document.getElementById('code').value = code; UI.status(`Комната ${code}. Введите имя и нажмите «Войти»`); document.getElementById('btn-join').classList.add('pulse'); }
  },

  inGame() { const v = this.view(); return v && v.ph === 'play' && v.P.some((p) => p[0] === this.pid); },

  link() {
    const pr = Net.params();
    const q = [];
    if (pr.net === 'local' || this.hostKind === 'local') q.push('net=local');
    else if (this.hostKind === 'socket') { q.push('net=socket'); q.push('server=' + encodeURIComponent(pr.server)); }
    return location.origin + location.pathname + (q.length ? '?' + q.join('&') : '') + '#' + this.code;
  },

  // ============================================================ ХОСТ
  async createGame(name, save) {
    this.name = name;
    UI.status('Создаём комнату…');
    Audio8.init();
    let code = (save && save.code) || U.roomCode();
    for (let i = 0; i < 4; i++) {
      try { this.net = await Net.host(code); break; } catch (e) {
        console.warn(e);
        if (e.type === 'unavailable-id') { code = U.roomCode(); continue; }
        UI.status('Не удалось создать комнату: ' + (e.message || e.type) + '. Проверьте интернет или используйте запасной сервер (README).');
        return;
      }
    }
    if (!this.net) { UI.status('Не удалось создать комнату'); return; }
    this.code = code; this.role = 'host'; this.hostKind = this.net.kind;
    const w = (this.world = new World());
    w.roomCode = code;
    const origSave = w.saveHost.bind(w);
    w.saveHost = () => { origSave(); try { const s = JSON.parse(localStorage.getItem('aul_host_save')); s.code = code; localStorage.setItem('aul_host_save', JSON.stringify(s)); } catch (e) { /**/ } };
    if (save) {
      w.restore(save);
      save.players.forEach((sp, i) => {
        const mine = sp.token === this.token;
        const p = w.addPlayer(mine ? 'host' : 's' + i, sp.token, sp.name);
        w.applySaved(p, sp);
        p.connected = mine;
        if (mine) p.name = name;
      });
    }
    if (!w.players.get('host')) w.addPlayer('host', this.token, name);
    this.pid = 'host';
    this.joined = true;
    localStorage.setItem('aul_token', this.token);
    this.net.on('join', (cid) => { this.lastSeen.set(cid, performance.now()); });
    this.net.on('msg', (cid, m) => this.hostMsg(cid, m));
    this.net.on('leave', (cid) => this.hostLeave(cid));
    UI.status('');
    this.showLobby();
  },

  lobbyState() {
    const w = this.world;
    return {
      t: 'lobby', code: this.code, inProgress: w.phase !== 'lobby', countdown: this.countdown > 0 ? Math.ceil(this.countdown) : 0,
      players: [...w.players.values()].map((p) => ({ pid: p.pid, name: p.name, cls: p.cls, ready: p.ready || (w.phase !== 'lobby' && p.inGame), connected: p.connected, host: p.pid === 'host', level: p.level, locked: p.inGame })),
    };
  },
  broadcastLobby() { if (this.role !== 'host') return; const st = this.lobbyState(); this.lobbySt = st; this.net.broadcast(st); },
  showLobby() {
    const isHost = this.role === 'host';
    const st = isHost ? this.lobbyState() : this.lobbySt;
    if (!st) return;
    UI.lobby(st, this.pid, isHost, this.link(), {
      pick: (cls) => this.lobbyAct({ cls }),
      ready: () => { const me = st.players.find((p) => p.pid === this.pid); this.lobbyAct({ ready: !(me && me.ready) }); },
      start: () => { if (isHost) this.tryStart(true); },
    });
  },
  lobbyAct(a) {
    if (this.role === 'host') { this.applyLobby('host', a); this.broadcastLobby(); this.showLobby(); }
    else if (this.net) this.net.send({ t: 'lobby', ...a });
  },
  applyLobby(pid, a) {
    const p = this.world.players.get(pid);
    if (!p) return;
    if (a.cls && !p.inGame && CFG.CLASSES[a.cls]) { p.cls = a.cls; }
    if (a.ready !== undefined && p.cls) p.ready = !!a.ready;
    if (a.name) p.name = String(a.name).slice(0, 14);
    if (this.world.phase !== 'lobby' && p.ready && p.cls && !p.inGame) { this.world.spawnLate(p); this.world.bubble('p', p.pid, 'Салам, бауырлар! Я с вами!'); }
  },
  tryStart(force) {
    const w = this.world;
    if (w.phase !== 'lobby') return;
    const conn = [...w.players.values()].filter((p) => p.connected);
    if (!conn.length || !conn.every((p) => p.ready && p.cls)) return;
    if (!force && conn.length < CFG.NET.maxPlayers) return;
    // убрать из лобби тех, кто не в сети и без сохранения
    for (const p of [...w.players.values()]) if (!p.connected && !p.inGame) w.removePlayer(p.pid);
    if (w.restored) {
      for (const p of w.players.values()) if (p.cls && !p.inGame) w.setupHero(p);
      w.startCutscene(LEVELS[w.levelIdx].intro, () => w.loadLevel(w.levelIdx));
    } else w.start();
    this.broadcastLobby();
  },
  hostMsg(cid, m) {
    this.lastSeen.set(cid, performance.now());
    const w = this.world;
    const pid = this.cid2pid.get(cid);
    switch (m.t) {
      case 'hello': {
        if (m.v !== CFG.VERSION) { this.net.send(cid, { t: 'err', msg: 'Разные версии игры. Обновите страницу (Ctrl+F5).' }); return; }
        let p = [...w.players.values()].find((q) => q.token === m.token);
        if (p && p.connected) p = null; // дубликат вкладки — новый игрок
        if (p) return this.attach(cid, p, m.name);
        const away = [...w.players.values()].filter((q) => !q.connected && q.inGame);
        const room = w.players.size < CFG.NET.maxPlayers;
        if (away.length) {
          const slots = away.map((q) => ({ pid: q.pid, name: q.name, cls: q.cls, level: q.level }));
          this.net.send(cid, { t: 'pick', slots, canNew: room });
          this.pending = this.pending || new Map(); this.pending.set(cid, m);
          return;
        }
        if (!room) { this.net.send(cid, { t: 'err', msg: 'Комната полная (3 из 3).' }); return; }
        return this.newPlayer(cid, m);
      }
      case 'claim': {
        const hm = (this.pending && this.pending.get(cid)) || {};
        if (m.pid) { const p = w.players.get(m.pid); if (p && !p.connected) { p.token = hm.token || p.token; return this.attach(cid, p, null); } }
        if (w.players.size < CFG.NET.maxPlayers) return this.newPlayer(cid, hm);
        this.net.send(cid, { t: 'err', msg: 'Слот занят.' });
        return;
      }
      case 'lobby': if (pid) { this.applyLobby(pid, m); this.broadcastLobby(); this.showLobbyIfNeeded(); } return;
      case 'i': if (pid) w.input(pid, m.b, m.c); return;
      case 'a': if (pid) w.action(pid, m.a); return;
      default: return;
    }
  },
  newPlayer(cid, m) {
    const w = this.world;
    const token = m.token && ![...w.players.values()].some((q) => q.token === m.token) ? m.token : U.token();
    const pid = 'p' + (w.nid++);
    const p = w.addPlayer(pid, token, String(m.name || 'Пацан').slice(0, 14));
    p.connected = false;
    this.attach(cid, p, m.name);
  },
  attach(cid, p, name) {
    const w = this.world;
    const old = this.pid2cid.get(p.pid);
    if (old && old !== cid) { this.cid2pid.delete(old); this.net.kick(old); }
    this.cid2pid.set(cid, p.pid); this.pid2cid.set(p.pid, cid);
    p.connected = true; p.lastC = null; p.inC = [0, 0, 0, 0, 0, 0, 0, 0]; p.inB = 0;
    if (name) p.name = String(name).slice(0, 14);
    this.peerEv.set(p.pid, []);
    this.sentInv.delete(p.pid);
    this.net.send(cid, { t: 'welcome', pid: p.pid, token: p.token, code: this.code });
    if (p.inGame && w.phase === 'play') { w.placeNearTeam(p); w.bubble('p', p.pid, 'Я вернулся, бауырлар!'); }
    this.broadcastLobby();
    this.showLobbyIfNeeded();
  },
  hostLeave(cid) {
    const pid = this.cid2pid.get(cid);
    this.cid2pid.delete(cid);
    this.lastSeen.delete(cid);
    if (!pid) return;
    if (this.pid2cid.get(pid) === cid) this.pid2cid.delete(pid);
    const p = this.world.players.get(pid);
    if (p) {
      p.connected = false; p.ready = this.world.phase !== 'lobby' && p.ready; p.inB = 0;
      if (this.world.phase === 'lobby' && !p.inGame) this.world.removePlayer(pid);
      else this.world.bannerMsg('', `${p.name} отвалился… Ждём по той же ссылке`, 3);
    }
    this.broadcastLobby();
    this.showLobbyIfNeeded();
  },
  showLobbyIfNeeded() { const v = this.view(); if (!v || v.ph === 'lobby' || !v.P.some((p) => p[0] === this.pid)) this.showLobby(); },

  // ============================================================ КЛИЕНТ
  async joinGame(name, code) {
    this.name = name; this.code = code; this.role = 'client';
    Audio8.init();
    UI.status('Подключаемся к комнате ' + code + '…');
    try { await this.connect(); } catch (e) { UI.status('Не получилось: ' + (e.message || e.type || e)); this.role = null; }
  },
  async connect() {
    const net = await Net.join(this.code, this.hostKind);
    this.net = net;
    this.lastMsg = performance.now();
    net.on('msg', (m) => this.clientMsg(m));
    net.on('close', () => { if (this.net === net) this.lostHost(); });
    net.send({ t: 'hello', token: this.token, name: this.name, v: CFG.VERSION });
  },
  lostHost() {
    if (this.leaving || this.reconnecting) return;
    this.reconnecting = true;
    try { this.net.close(); } catch (e) { /**/ }
    this.net = null;
    UI.conn('Связь с хостом потеряна. Переподключаемся…');
    let tries = 0;
    const loop = async () => {
      tries++;
      try { await this.connect(); this.reconnecting = false; UI.conn(null); } catch (e) {
        if (tries < 40) { UI.conn(`Связь с хостом потеряна. Переподключаемся… (попытка ${tries})`); setTimeout(loop, 2500); }
        else { this.reconnecting = false; UI.conn('Хост недоступен. Пусть хост нажмёт «Продолжить» в меню, а вы откройте ту же ссылку ещё раз.'); }
      }
    };
    setTimeout(loop, 800);
  },
  clientMsg(m) {
    this.lastMsg = performance.now();
    switch (m.t) {
      case 'welcome':
        this.pid = m.pid; this.token = m.token; this.joined = true;
        sessionStorage.setItem('aul_token', m.token); localStorage.setItem('aul_token', m.token);
        UI.status(''); UI.conn(null);
        break;
      case 'pick': {
        const slots = m.slots; slots.canNew = m.canNew;
        UI.pick(slots, (pid) => this.net.send({ t: 'claim', pid }));
        break;
      }
      case 'err': UI.status(m.msg); UI.conn(null); alert(m.msg); break;
      case 'lobby': this.lobbySt = m; if (this.joined) { const v = this.view(); if (!v || v.ph === 'lobby' || !v.P.some((p) => p[0] === this.pid)) this.showLobby(); } break;
      case 's':
        this.snaps.push({ at: performance.now(), s: m });
        if (this.snaps.length > 40) this.snaps.shift();
        if (m.ev) for (const ev of m.ev) this.handleEvent(ev);
        break;
      case 'inv': this.inv = m.inv; UI.setInv(this.inv, (a) => this.action(a)); break;
      default: break;
    }
  },
  action(a) {
    if (this.role === 'host') this.world.action(this.pid, a);
    else if (this.net) this.net.send({ t: 'a', a });
  },

  // ============================================================ ОБЩИЙ ЦИКЛ
  netTick(dt) {
    if (this.role === 'host') this.hostTick(dt);
    else if (this.role === 'client' && this.net) {
      this.inAcc += dt;
      if (this.inAcc >= 1 / CFG.NET.inputHz) {
        this.inAcc = 0;
        const st = Input.state();
        if (this.joined) this.net.send({ t: 'i', b: st.b, c: st.c });
      }
      if (performance.now() - this.lastMsg > CFG.NET.timeoutMs) this.lostHost();
    }
  },
  hostTick(dt) {
    const w = this.world;
    const st = Input.state();
    w.input(this.pid, st.b, st.c);
    this.simAcc += dt;
    let n = 0;
    while (this.simAcc >= 1 / 60 && n < 6) { w.update(1 / 60); this.simAcc -= 1 / 60; n++; }
    if (n >= 6) this.simAcc = 0;
    // раздача событий
    for (const { ev, to } of w.evq) {
      if (to === null || to === this.pid) this.localEv.push(ev);
      for (const [pid, q] of this.peerEv) if (to === null || to === pid) q.push(ev);
    }
    w.evq.length = 0;
    if (this.localEv.length > 400) this.localEv.splice(0, this.localEv.length - 400);
    // лобби
    if (w.phase === 'lobby') {
      const conn = [...w.players.values()].filter((p) => p.connected);
      const all = conn.length >= CFG.NET.maxPlayers && conn.every((p) => p.ready && p.cls);
      if (all) { if (this.countdown <= 0) this.countdown = 2.01; this.countdown -= dt; if (this.countdown <= 0) { this.countdown = 0; this.tryStart(true); } }
      else this.countdown = 0;
      this.lobbyAcc += dt;
      if (this.lobbyAcc > 0.5) { this.lobbyAcc = 0; this.broadcastLobby(); this.showLobbyIfNeeded(); }
    } else {
      this.lobbyAcc += dt;
      if (this.lobbyAcc > 1) { this.lobbyAcc = 0; this.broadcastLobby(); }
    }
    // снимки
    this.snapAcc += dt;
    if (this.snapAcc >= 1 / CFG.NET.snapshotHz) {
      this.snapAcc = 0;
      for (const [pid, cid] of this.pid2cid) {
        const p = w.players.get(pid);
        if (!p || !p.connected) continue;
        const s = w.snapshot(pid);
        s.t = 's';
        s.ev = this.peerEv.get(pid) || [];
        this.peerEv.set(pid, []);
        this.net.send(cid, s);
        if (p.inGame && this.sentInv.get(pid) !== p.invVer) { this.sentInv.set(pid, p.invVer); this.net.send(cid, { t: 'inv', inv: w.inventory(pid) }); }
      }
      const me = w.players.get(this.pid);
      if (me && me.inGame && this.sentInv.get(this.pid) !== me.invVer) { this.sentInv.set(this.pid, me.invVer); this.inv = w.inventory(this.pid); UI.setInv(this.inv, (a) => this.action(a)); }
    }
    // таймауты
    const now = performance.now();
    for (const [cid, t] of this.lastSeen) if (now - t > CFG.NET.timeoutMs) { this.net.kick(cid); this.hostLeave(cid); }
  },

  handleEvent(ev) {
    const sc = this.scene;
    switch (ev[0]) {
      case 'd': case 'fx': case 'sh': case 'b': if (sc) sc.onEvent(ev, null); break;
      case 's': Audio8.fx(ev[1]); break;
      case 'bn': UI.banner(ev[1], ev[2], ev[3]); break;
      case 'h': UI.hint(ev[1]); break;
      case 'pk': UI.lootToast(ev[1], this.inv, ev[2]); break;
      case 'lvl': if (ev[1] === this.pid) UI.banner('НОВЫЙ УРОВЕНЬ ' + ev[2] + '!', 'Очко таланта — открой I → Таланты', 2.2); break;
      default: break;
    }
  },

  // Что рисовать сейчас
  view() {
    if (this.role === 'host') return this._hv;
    if (this.role !== 'client' || !this.snaps.length) return null;
    const now = performance.now();
    const rt = now - CFG.NET.interpDelay;
    const sn = this.snaps;
    let a = null, b = null;
    for (let i = sn.length - 1; i > 0; i--) if (sn[i - 1].at <= rt) { a = sn[i - 1]; b = sn[i]; break; }
    const last = sn[sn.length - 1].s;
    if (!a || a.s.lv !== b.s.lv) return this.withPred(last, last);
    const k = U.clamp((rt - a.at) / Math.max(1, b.at - a.at), 0, 1.2);
    const lerpList = (A, B, idx) => {
      const m = new Map(); for (const e of A) m.set(e[0], e);
      return B.map((e) => { const o = m.get(e[0]); if (!o) return e; const c = e.slice(); for (const i of idx) c[i] = o[i] + (e[i] - o[i]) * k; return c; });
    };
    const out = { ...b.s, P: lerpList(a.s.P, b.s.P, [1, 2, 3]), E: lerpList(a.s.E, b.s.E, [2, 3, 4]), R: lerpList(a.s.R, b.s.R, [2, 3, 4]), cam: a.s.cam + (b.s.cam - a.s.cam) * k };
    return this.withPred(out, last);
  },
  withPred(v, last) {
    if (!this.pred || !v.P) return v;
    const P = v.P.map((p) => (p[0] === this.pid ? [p[0], this.pred.x, this.pred.y, ...p.slice(3)] : p));
    void last;
    return { ...v, P };
  },
  // Предсказание своего движения на клиенте (чтобы управление было отзывчивым)
  predict(dt) {
    if (this.role !== 'client' || !this.snaps.length) return;
    const s = this.snaps[this.snaps.length - 1].s;
    if (s.ph !== 'play') { this.pred = null; return; }
    const me = s.P.find((p) => p[0] === this.pid);
    if (!me) { this.pred = null; return; }
    const [, sx, sy, , , anim, cls, , , fl] = me;
    if (!this.pred || this.pred.lv !== s.lv) this.pred = { x: sx, y: sy, lv: s.lv };
    const st = Input.state();
    const movable = ['idle', 'walk', 'atk1', 'atk2', 'atk3', 'shoot', 'spin'].includes(anim) && !(fl & PF.DOWN);
    let k = 12;
    if (movable) {
      let mx = (st.b & IN.RIGHT ? 1 : 0) - (st.b & IN.LEFT ? 1 : 0);
      let my = (st.b & IN.DOWN ? 1 : 0) - (st.b & IN.UP ? 1 : 0);
      if (mx || my) {
        const n = Math.hypot(mx, my);
        let spd = (s.me && s.me.spd) || CFG.CLASSES[cls].speed;
        if (anim.startsWith('atk') || anim === 'shoot') spd *= 0.25;
        if (anim === 'spin') spd *= 0.7;
        this.pred.x += (mx / n) * spd * dt;
        this.pred.y += (my / n) * spd * dt * 0.72;
      }
      k = 7;
    }
    const ex = sx - this.pred.x, ey = sy - this.pred.y;
    if (Math.abs(ex) > 90 || Math.abs(ey) > 60) { this.pred.x = sx; this.pred.y = sy; }
    else { this.pred.x += ex * Math.min(1, dt * k); this.pred.y += ey * Math.min(1, dt * k); }
    this.pred.x = U.clamp(this.pred.x, s.cam + 14, s.cam + CFG.WORLD.W - 14);
    this.pred.y = U.clamp(this.pred.y, 0, CFG.WORLD.depth);
  },

  // Вызывается каждый кадр из Phaser
  tick(dt) {
    if (this.role === 'host' && this.world) {
      this._hv = this.world.snapshot(this.pid);
      for (const ev of this.localEv) this.handleEvent(ev);
      this.localEv.length = 0;
    }
    this.predict(dt);
    this.uiAcc += dt;
    if (this.uiAcc < 0.1) return;
    this.uiAcc = 0;
    const v = this.view();
    if (!this.joined || !v) return;
    const meIn = v.P && v.P.some((p) => p[0] === this.pid);
    // экраны
    if (v.ph === 'lobby' || !meIn) {
      if (v.ph !== 'lobby' && !meIn) this.showLobby();
      UI.cutscene(null);
    } else if (v.ph === 'cutscene') { UI.hideScreens(); UI.cutscene(v.cs); }
    else if (v.ph === 'play') { UI.hideScreens(); UI.cutscene(null); }
    else if (v.ph === 'credits') {
      UI.cutscene(null);
      if (this.lastPh !== 'credits') UI.credits(v.cr, () => location.reload());
    }
    this.lastPh = v.ph;
    UI.hud(v, v.me, this.inv, this.pid);
    // музыка
    const mus = v.ph === 'lobby' || !meIn ? 'menu' : v.ph === 'cutscene' ? 'cutscene' : v.ph === 'credits' ? 'credits' : v.boss ? 'boss' : LEVELS[v.lv].music;
    Audio8.play(mus);
  },
};

window.addEventListener('load', () => App.boot());
