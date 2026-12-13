// Клавиатура + мышь + геймпад → биты удержания и счётчики нажатий (надёжно по сети)
const Input = (() => {
  const held = new Set();
  const c = [0, 0, 0, 0, 0, 0, 0, 0];
  let mouseAtk = false;
  const local = {}; // локальные колбэки (инвентарь и т.п.)
  const padPrev = [];
  let padUsed = false;

  const KEYMAP = {
    KeyW: 'up', ArrowUp: 'up', KeyS: 'down', ArrowDown: 'down', KeyA: 'left', ArrowLeft: 'left', KeyD: 'right', ArrowRight: 'right',
    KeyH: 'atk', KeyF: 'atk',
  };
  const PRESS = { Space: CNT.JUMP, KeyJ: CNT.J, KeyK: CNT.K, KeyL: CNT.L, KeyU: CNT.U, KeyE: CNT.EQUIP, Escape: CNT.SKIP, Enter: CNT.NEXT };

  function typing(e) { const t = e.target; return t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA'); }
  function init() {
    window.addEventListener('keydown', (e) => {
      if (typing(e)) return;
      if (KEYMAP[e.code]) held.add(KEYMAP[e.code]);
      if (!e.repeat && PRESS[e.code] !== undefined) c[PRESS[e.code]]++;
      if (!e.repeat && e.code === 'KeyI' && local.inventory) local.inventory();
      if (!e.repeat && e.code === 'KeyM' && local.mute) local.mute();
      if (['Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.code)) e.preventDefault();
      if (local.anyKey) local.anyKey();
    });
    window.addEventListener('keyup', (e) => { if (KEYMAP[e.code]) held.delete(KEYMAP[e.code]); });
    window.addEventListener('blur', () => { held.clear(); mouseAtk = false; });
  }
  function bindCanvas(el) {
    el.addEventListener('mousedown', (e) => { if (e.button === 0) mouseAtk = true; if (local.anyKey) local.anyKey(); });
    window.addEventListener('mouseup', (e) => { if (e.button === 0) mouseAtk = false; });
    el.addEventListener('contextmenu', (e) => e.preventDefault());
  }
  function pollPad() {
    const pads = navigator.getGamepads ? navigator.getGamepads() : [];
    let b = 0;
    for (const gp of pads) {
      if (!gp) continue;
      const btn = (i) => gp.buttons[i] && gp.buttons[i].pressed;
      const ax = gp.axes[0] || 0, ay = gp.axes[1] || 0;
      if (ax < -0.4 || btn(14)) b |= IN.LEFT;
      if (ax > 0.4 || btn(15)) b |= IN.RIGHT;
      if (ay < -0.4 || btn(12)) b |= IN.UP;
      if (ay > 0.4 || btn(13)) b |= IN.DOWN;
      if (btn(2)) b |= IN.ATK;
      const map = { 0: CNT.JUMP, 3: CNT.J, 1: CNT.K, 5: CNT.L, 7: CNT.U, 6: CNT.U, 4: CNT.EQUIP, 9: CNT.NEXT };
      for (const i in map) {
        const now = btn(+i);
        if (now && !padPrev[i]) { c[map[i]]++; padUsed = true; if (local.anyKey) local.anyKey(); }
        padPrev[i] = now;
      }
      const back = btn(8);
      if (back && !padPrev[8] && local.inventory) local.inventory();
      padPrev[8] = back;
      const st = btn(9) && btn(8);
      if (st) c[CNT.SKIP]++;
      break;
    }
    return b;
  }
  function state() {
    let b = 0;
    if (held.has('up')) b |= IN.UP;
    if (held.has('down')) b |= IN.DOWN;
    if (held.has('left')) b |= IN.LEFT;
    if (held.has('right')) b |= IN.RIGHT;
    if (held.has('atk') || mouseAtk) b |= IN.ATK;
    b |= pollPad();
    return { b, c: c.slice() };
  }
  function press(i) { c[i]++; }
  return { init, bindCanvas, state, press, local, get padUsed() { return padUsed; } };
})();
