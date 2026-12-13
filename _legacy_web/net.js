// Транспорты: PeerJS (WebRTC P2P), Socket.io (запасной сервер), local (BroadcastChannel, 3 вкладки на одном ПК)
const Net = (() => {
  function emitter() {
    const h = {};
    return {
      on(ev, cb) { (h[ev] = h[ev] || []).push(cb); },
      fire(ev, ...a) { (h[ev] || []).forEach((cb) => { try { cb(...a); } catch (e) { console.error(e); } }); },
    };
  }

  // ---------------------------------------------------------------- PeerJS
  function peerHost(code) {
    return new Promise((resolve, reject) => {
      const em = emitter();
      const conns = new Map();
      let opened = false, n = 0;
      const peer = new Peer(CFG.NET.peerPrefix + code, { debug: 1 });
      const to = setTimeout(() => { if (!opened) { peer.destroy(); reject(new Error('timeout')); } }, 12000);
      const H = {
        kind: 'peer', code, on: em.on,
        send(cid, msg) { const c = conns.get(cid); if (c && c.open) c.send(msg); },
        broadcast(msg) { for (const c of conns.values()) if (c.open) c.send(msg); },
        kick(cid) { const c = conns.get(cid); if (c) c.close(); conns.delete(cid); },
        close() { peer.destroy(); },
      };
      peer.on('open', () => { opened = true; clearTimeout(to); resolve(H); });
      peer.on('error', (err) => {
        console.warn('peer error', err.type, err);
        if (!opened) { clearTimeout(to); peer.destroy(); reject(err); }
      });
      peer.on('disconnected', () => { if (!peer.destroyed) setTimeout(() => { try { peer.reconnect(); } catch (e) { /**/ } }, 1000); });
      peer.on('connection', (conn) => {
        const cid = 'c' + (++n);
        conn.on('open', () => { conns.set(cid, conn); em.fire('join', cid); });
        conn.on('data', (d) => em.fire('msg', cid, d));
        conn.on('close', () => { if (conns.has(cid)) { conns.delete(cid); em.fire('leave', cid); } });
        conn.on('error', () => { if (conns.has(cid)) { conns.delete(cid); em.fire('leave', cid); } });
      });
    });
  }
  function peerJoin(code) {
    return new Promise((resolve, reject) => {
      const em = emitter();
      const peer = new Peer({ debug: 1 });
      let done = false;
      const fail = (e) => { if (!done) { done = true; clearTimeout(to); peer.destroy(); reject(e); } };
      const to = setTimeout(() => fail(new Error('timeout')), 15000);
      peer.on('error', (err) => {
        console.warn('peer error', err.type);
        if (!done) fail(err.type === 'peer-unavailable' ? new Error('Комната не найдена') : err);
        else em.fire('close');
      });
      peer.on('open', () => {
        const conn = peer.connect(CFG.NET.peerPrefix + code, { reliable: true, serialization: 'json' });
        conn.on('open', () => {
          done = true; clearTimeout(to);
          resolve({
            kind: 'peer', on: em.on,
            send(msg) { if (conn.open) conn.send(msg); },
            close() { peer.destroy(); },
          });
        });
        conn.on('data', (d) => em.fire('msg', d));
        conn.on('close', () => em.fire('close'));
        conn.on('error', () => em.fire('close'));
      });
    });
  }

  // ---------------------------------------------------------------- local (BroadcastChannel)
  function localHost(code) {
    const em = emitter();
    const ch = new BroadcastChannel('aul-local-' + code);
    const clients = new Set();
    ch.onmessage = (ev) => {
      const m = ev.data;
      if (m.to !== 'host') return;
      if (m.type === 'hello') { clients.add(m.from); ch.postMessage({ to: m.from, type: 'ok' }); em.fire('join', m.from); }
      else if (m.type === 'bye') { if (clients.delete(m.from)) em.fire('leave', m.from); }
      else if (m.type === 'msg' && clients.has(m.from)) em.fire('msg', m.from, m.d);
    };
    return Promise.resolve({
      kind: 'local', code, on: em.on,
      send(cid, d) { ch.postMessage({ to: cid, type: 'msg', d }); },
      broadcast(d) { for (const c of clients) ch.postMessage({ to: c, type: 'msg', d }); },
      kick(cid) { clients.delete(cid); ch.postMessage({ to: cid, type: 'kick' }); },
      close() { for (const c of clients) ch.postMessage({ to: c, type: 'kick' }); ch.close(); },
    });
  }
  function localJoin(code) {
    return new Promise((resolve, reject) => {
      const em = emitter();
      const me = 'L' + U.token();
      const ch = new BroadcastChannel('aul-local-' + code);
      const to = setTimeout(() => { ch.close(); reject(new Error('Комната не найдена (локальный режим: хост должен быть открыт в этом же браузере)')); }, 3000);
      ch.onmessage = (ev) => {
        const m = ev.data;
        if (m.to !== me) return;
        if (m.type === 'ok') {
          clearTimeout(to);
          resolve({
            kind: 'local', on: em.on,
            send(d) { ch.postMessage({ to: 'host', from: me, type: 'msg', d }); },
            close() { ch.postMessage({ to: 'host', from: me, type: 'bye' }); ch.close(); },
          });
        } else if (m.type === 'msg') em.fire('msg', m.d);
        else if (m.type === 'kick') em.fire('close');
      };
      window.addEventListener('beforeunload', () => ch.postMessage({ to: 'host', from: me, type: 'bye' }));
      ch.postMessage({ to: 'host', from: me, type: 'hello' });
    });
  }

  // ---------------------------------------------------------------- Socket.io (запасной сервер)
  function loadSocketIo(url) {
    if (window.io) return Promise.resolve();
    return new Promise((res, rej) => {
      const s = document.createElement('script');
      s.src = url.replace(/\/$/, '') + '/socket.io/socket.io.js';
      s.onload = res; s.onerror = () => rej(new Error('Сервер недоступен: ' + url));
      document.head.appendChild(s);
    });
  }
  async function sockHost(code, url) {
    await loadSocketIo(url);
    const em = emitter();
    const sock = io(url, { transports: ['websocket', 'polling'] });
    await new Promise((res, rej) => {
      const t = setTimeout(() => rej(new Error('Сервер не отвечает (Render может «просыпаться» до минуты)')), 60000);
      sock.on('connect', () => sock.emit('host', code, (ok) => { clearTimeout(t); ok ? res() : rej(new Error('Код занят')); }));
    });
    sock.on('join', (cid) => em.fire('join', cid));
    sock.on('leave', (cid) => em.fire('leave', cid));
    sock.on('c2h', (cid, d) => em.fire('msg', cid, d));
    sock.on('connect', () => sock.emit('host', code, () => {})); // переподключение
    return {
      kind: 'socket', code, on: em.on,
      send(cid, d) { sock.emit('h2c', cid, d); },
      broadcast(d) { sock.emit('h2all', d); },
      kick(cid) { sock.emit('kick', cid); },
      close() { sock.close(); },
    };
  }
  async function sockJoin(code, url) {
    await loadSocketIo(url);
    const em = emitter();
    const sock = io(url, { transports: ['websocket', 'polling'] });
    await new Promise((res, rej) => {
      const t = setTimeout(() => rej(new Error('Сервер не отвечает')), 60000);
      sock.on('connect', () => sock.emit('join', code, (ok) => { clearTimeout(t); ok ? res() : rej(new Error('Комната не найдена')); }));
    });
    sock.on('h2c', (d) => em.fire('msg', d));
    sock.on('hostgone', () => em.fire('close'));
    sock.on('disconnect', () => em.fire('close'));
    return { kind: 'socket', on: em.on, send(d) { sock.emit('c2h', d); }, close() { sock.close(); } };
  }

  // ---------------------------------------------------------------- выбор транспорта
  function params() {
    const q = new URLSearchParams(location.search);
    return { net: q.get('net') || (location.hash.includes('local') ? 'local' : ''), server: q.get('server') || CFG.NET.socketServer };
  }
  async function host(code) {
    const pr = params();
    if (pr.net === 'local') return localHost(code);
    if (pr.net === 'socket' && pr.server) return sockHost(code, pr.server);
    try {
      return await peerHost(code);
    } catch (e) {
      if (e.type === 'unavailable-id') throw e;
      if (pr.server) { console.warn('PeerJS не работает, переключаюсь на сервер', e); return sockHost(code, pr.server); }
      throw e;
    }
  }
  async function join(code, hostKind) {
    const pr = params();
    if (pr.net === 'local' || hostKind === 'local') return localJoin(code);
    if (pr.net === 'socket' && pr.server) return sockJoin(code, pr.server);
    try {
      return await peerJoin(code);
    } catch (e) {
      if (pr.server) return sockJoin(code, pr.server);
      throw e;
    }
  }
  return { host, join, params };
})();
