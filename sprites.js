// Процедурный пиксель-арт: всё рисуется кодом в canvas, с контуром, потом x2 для «16-бит»
const Sprites = (() => {
  const S = 2; // логический пиксель = 2 экранных
  const OUT = '#1b1226';

  function mk(w, h) { const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d'); x.imageSmoothingEnabled = false; return [c, x]; }
  function R(x, col, a, b, w, h) { if (!col) return; x.fillStyle = col; x.fillRect(Math.round(a), Math.round(b), Math.round(w), Math.round(h)); }
  function P(x, col, a, b) { R(x, col, a, b, 1, 1); }
  function line(x, col, x0, y0, x1, y1, th = 1) {
    x0 = Math.round(x0); y0 = Math.round(y0); x1 = Math.round(x1); y1 = Math.round(y1);
    const dx = Math.abs(x1 - x0), dy = -Math.abs(y1 - y0), sx = x0 < x1 ? 1 : -1, sy = y0 < y1 ? 1 : -1;
    let err = dx + dy;
    const o = Math.floor((th - 1) / 2);
    for (let i = 0; i < 200; i++) {
      R(x, col, x0 - o, y0 - o, th, th);
      if (x0 === x1 && y0 === y1) break;
      const e2 = 2 * err;
      if (e2 >= dy) { err += dy; x0 += sx; }
      if (e2 <= dx) { err += dx; y0 += sy; }
    }
  }
  function circ(x, col, cx, cy, r) { for (let yy = -r; yy <= r; yy++) { const w = Math.round(Math.sqrt(r * r - yy * yy)); R(x, col, cx - w, cy + yy, w * 2 + 1, 1); } }
  function ell(x, col, cx, cy, rx, ry) { for (let yy = -ry; yy <= ry; yy++) { const w = Math.round(rx * Math.sqrt(1 - (yy * yy) / (ry * ry))); R(x, col, cx - w, cy + yy, w * 2 + 1, 1); } }
  const sh = U.shade;

  function outline(ctx, w, h, col = OUT) {
    const img = ctx.getImageData(0, 0, w, h);
    const d = img.data;
    const [r, g, b] = U.hex2rgb(col);
    const solid = new Uint8Array(w * h);
    for (let i = 0; i < w * h; i++) solid[i] = d[i * 4 + 3] > 0 ? 1 : 0;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const i = y * w + x;
      if (solid[i]) continue;
      if ((x > 0 && solid[i - 1]) || (x < w - 1 && solid[i + 1]) || (y > 0 && solid[i - w]) || (y < h - 1 && solid[i + w])) {
        d[i * 4] = r; d[i * 4 + 1] = g; d[i * 4 + 2] = b; d[i * 4 + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
  }

  // Собрать лист кадров: frames = [{name, draw(ctx)}], размер кадра fw x fh (логич.)
  function sheet(scene, key, fw, fh, frames, opt = {}) {
    const [c, x] = mk(fw * S * frames.length, fh * S);
    frames.forEach((fr, i) => {
      const [fc, fx] = mk(fw, fh);
      fr.draw(fx);
      if (!opt.noOutline) outline(fx, fw, fh, opt.outline);
      x.drawImage(fc, i * fw * S, 0, fw * S, fh * S);
    });
    const tex = scene.textures.addCanvas(key, c);
    frames.forEach((fr, i) => tex.add(fr.name, 0, i * fw * S, 0, fw * S, fh * S));
    return c;
  }
  function single(scene, key, w, h, draw, opt = {}) {
    const [fc, fx] = mk(w, h);
    draw(fx);
    if (!opt.noOutline) outline(fx, w, h, opt.outline);
    const [c, x] = mk(w * S, h * S);
    x.drawImage(fc, 0, 0, w * S, h * S);
    scene.textures.addCanvas(key, c);
    return c;
  }

  // ======================================================== ГУМАНОИДЫ
  const BUILDS = {
    normal: { tw: 8, th: 10, hw: 8, hh: 8, lh: 9, lw: 3, aw: 3 },
    thin:   { tw: 7, th: 10, hw: 7, hh: 8, lh: 10, lw: 3, aw: 2 },
    big:    { tw: 12, th: 12, hw: 9, hh: 8, lh: 9, lw: 4, aw: 4 },
    fat:    { tw: 13, th: 11, hw: 9, hh: 8, lh: 7, lw: 4, aw: 3 },
  };
  const DIRS = { down: [0.25, 1], fwd: [1, 0], up: [0.2, -1], diagUp: [1, -0.9], diagDown: [1, 0.8], back: [-0.7, -0.9], backDown: [-0.5, 1] };

  function weapon(x, look, hx, hy, dir, def) {
    const [dx, dy] = dir;
    const n = Math.hypot(dx, dy);
    const ux = dx / n, uy = dy / n;
    const px = -uy, py = ux; // перпендикуляр
    const steel = '#dfe6f0', wood = '#8a5a2b', gold = '#ffcc33', dark = '#4a4a58';
    const L = (len, col, th = 1, off = 0) => line(x, col, hx + ux * off, hy + uy * off, hx + ux * len, hy + uy * len, th);
    switch (look) {
      case 'sword': L(3, '#6b3b1b', 2, -1); line(x, gold, hx + px * 3 + ux, hy + py * 3 + uy, hx - px * 3 + ux, hy - py * 3 + uy, 1); L(14, steel, 2, 2); L(13, '#ffffff', 1, 3); break;
      case 'saber': L(3, '#6b3b1b', 2, -1); line(x, gold, hx + px * 2 + ux, hy + py * 2 + uy, hx - px * 2 + ux, hy - py * 2 + uy, 1);
        L(9, steel, 2, 2); line(x, steel, hx + ux * 9, hy + uy * 9, hx + ux * 13 + px * 2, hy + uy * 13 + py * 2, 2); break;
      case 'whip': L(4, '#5a3214', 2, 0); line(x, '#a0703a', hx + ux * 4, hy + uy * 4, hx + ux * 10 + px * 3, hy + uy * 10 + py * 3, 1);
        line(x, '#a0703a', hx + ux * 10 + px * 3, hy + uy * 10 + py * 3, hx + ux * 15 - px * 1, hy + uy * 15 - py * 1, 1); break;
      case 'skewer': L(2, gold, 2, -1); L(16, '#c8d0dc', 1, 1); P(x, '#8b2a1a', hx + ux * 8, hy + uy * 8); P(x, '#8b2a1a', hx + ux * 11, hy + uy * 11); break;
      case 'ladle': L(10, '#9aa0aa', 1, 0); ell(x, '#b8bec8', hx + ux * 12, hy + uy * 12, 3, 2); break;
      case 'hoe': L(12, wood, 2, -2); line(x, dark, hx + ux * 12 - px * 1, hy + uy * 12 - py * 1, hx + ux * 12 + px * 5, hy + uy * 12 + py * 5, 3); break;
      case 'shovel': L(10, wood, 2, -2); R(x, '#8c949e', hx + ux * 12 - 2, hy + uy * 12 - 2, 5, 5); break;
      case 'hammer': L(10, wood, 2, -2); line(x, '#5d6470', hx + ux * 11 - px * 3, hy + uy * 11 - py * 3, hx + ux * 11 + px * 3, hy + uy * 11 + py * 3, 4); break;
      case 'stick': L(11, '#7a4a20', 2, -1); break;
      case 'baton': L(8, '#222', 2, 0); break;
      case 'bow': {
        const bx = hx + 1, by = hy;
        for (let i = -8; i <= 8; i++) { const off = Math.round(3 - (i * i) / 22); P(x, '#8a4f1f', bx + off, by + i); }
        line(x, '#e8e8e8', bx, by - 8, bx, by + 8, 1); break;
      }
      case 'xbow': line(x, wood, hx - 3, hy, hx + 9, hy, 2); line(x, '#6b3b1b', hx + 8, hy - 5, hx + 8, hy + 5, 1); line(x, '#ddd', hx + 7, hy - 5, hx + 4, hy, 1); line(x, '#ddd', hx + 7, hy + 5, hx + 4, hy, 1); break;
      case 'sling': line(x, wood, hx, hy, hx + ux * 4, hy + uy * 4, 1); line(x, wood, hx + ux * 4, hy + uy * 4, hx + ux * 7 + px * 2, hy + uy * 7 + py * 2, 1); line(x, wood, hx + ux * 4, hy + uy * 4, hx + ux * 7 - px * 2, hy + uy * 7 - py * 2, 1); break;
      case 'tapok': ell(x, '#3a7bd5', hx + ux * 3, hy + uy * 3, 3, 2); P(x, '#ffffff', hx + ux * 3, hy + uy * 3 - 1); break;
      case 'tomato': circ(x, '#e8322a', hx + 1, hy, 2); P(x, '#3c9c2c', hx + 1, hy - 2); break;
      case 'rock': circ(x, '#8a8a8a', hx + 1, hy, 2); break;
      case 'briefcase': R(x, '#6b3b1b', hx - 2, hy + 1, 7, 5); R(x, gold, hx, hy, 2, 1); break;
      case 'bag': R(x, '#c83a8c', hx - 2, hy + 1, 6, 5); R(x, '#ffd0ef', hx - 1, hy, 4, 1); break;
      case 'selfie': L(14, '#333', 1, 0); R(x, '#222', hx + ux * 14 - 1, hy + uy * 14 - 2, 3, 4); P(x, '#9cf', hx + ux * 14, hy + uy * 14 - 1); break;
      case 'phone': R(x, '#222', hx - 1, hy - 2, 3, 4); P(x, '#9cf', hx, hy - 1); break;
      case 'shoe': R(x, '#ffffff', hx - 1, hy - 1, 6, 3); R(x, '#222', hx + 2, hy, 1, 1); R(x, '#3a6', hx - 1, hy + 1, 6, 1); break;
      case 'seeds': R(x, '#f3e3a0', hx, hy - 1, 2, 2); break;
      case 'coins': circ(x, gold, hx + 1, hy, 2); break;
      default: break;
    }
    void def;
  }

  function hat(x, d, hx, top, hw) {
    const h = d.hat;
    const c1 = d.hatC || '#ffffff', c2 = d.hatC2 || '#222';
    switch (h) {
      case 'kalpak': R(x, c1, hx + 1, top - 5, hw - 2, 5); R(x, c1, hx + 2, top - 7, hw - 4, 2); R(x, c2, hx, top - 1, hw, 2); P(x, c2, hx + hw - 3, top - 4); break;
      case 'tube': R(x, c1, hx, top - 2, hw, 3); P(x, c2, hx + 2, top - 1); P(x, c2, hx + 5, top - 1); P(x, '#ffffff', hx + 3, top - 2); break;
      case 'cap': R(x, c1, hx, top - 2, hw, 3); R(x, c1, hx + hw - 1, top, 4, 1); break;
      case 'bigcap': R(x, c1, hx - 1, top - 2, hw + 2, 3); R(x, sh(c1, 0.8), hx + hw - 2, top, 7, 1); break;
      case 'helmet': R(x, c1, hx - 1, top - 3, hw + 2, 4); R(x, sh(c1, 1.3), hx + 1, top - 3, 3, 1); R(x, '#fff7a0', hx + hw - 1, top - 1, 2, 2); break;
      case 'malakhai': R(x, c1, hx - 1, top - 3, hw + 2, 4); R(x, c1, hx - 1, top + 1, 2, 5); R(x, c2, hx + 1, top - 4, hw - 2, 1); break;
      case 'scarf': R(x, c1, hx - 1, top - 2, hw + 2, 4); R(x, c1, hx - 1, top + 2, 3, 6); R(x, c1, hx - 2, top + 6, 3, 3); P(x, c2, hx + 2, top - 1); P(x, c2, hx + 5, top); P(x, c2, hx, top + 3); break;
      case 'headband': R(x, c1, hx, top + 1, hw, 1); R(x, c1, hx - 2, top + 2, 2, 2); break;
      case 'hair': R(x, d.hair, hx, top - 1, hw, 3); R(x, d.hair, hx, top + 2, 2, 2); break;
      case 'slick': R(x, d.hair, hx - 1, top - 1, hw + 1, 3); R(x, sh(d.hair, 1.4), hx + 1, top - 1, 3, 1); break;
      case 'gold': R(x, '#ffcc33', hx, top - 3, hw, 3); P(x, '#ff3355', hx + 2, top - 2); P(x, '#33ddff', hx + 5, top - 2); R(x, '#ffcc33', hx, top - 5, 1, 2); R(x, '#ffcc33', hx + 3, top - 5, 1, 2); R(x, '#ffcc33', hx + hw - 1, top - 5, 1, 2); break;
      default: break;
    }
  }

  function arm(x, d, B, sx, sy, dirName, col, skin, isFront, look) {
    const dir = DIRS[dirName] || DIRS.down;
    const len = 7;
    const n = Math.hypot(dir[0], dir[1]);
    const ex = sx + (dir[0] / n) * len, ey = sy + (dir[1] / n) * len;
    line(x, col, sx, sy, ex, ey, B.aw);
    R(x, skin, ex - 1, ey - 1, 2, 2);
    if (isFront && look) weapon(x, look, ex, ey, dir, d);
  }

  // pose: {bob, lf, lb, la, armF, armB, lean, crouch, noWeapon}
  function humanoid(x, d, pose, W = 40) {
    const B = BUILDS[d.build || 'normal'];
    const cx = W / 2 + (pose.lean || 0);
    const ground = 39;
    const crouch = pose.crouch || 0;
    const hipY = ground - B.lh - crouch;
    const tTop = hipY - B.th + (pose.bob || 0);
    const hTop = tTop - B.hh + 1;
    const tx = Math.round(cx - B.tw / 2);
    const skin = d.skin || '#d9a066';
    const shirt = d.shirt, pants = d.pants || '#333', shoes = d.shoes || '#222';
    // задняя рука
    arm(x, d, B, tx + 2, tTop + 2, pose.armB || 'down', sh(d.sleeve || shirt, 0.72), sh(skin, 0.8), false);
    if (d.back === 'quiver') { R(x, '#7a4a20', tx - 2, tTop - 1, 3, 8); R(x, '#e8e8e8', tx - 2, tTop - 3, 1, 2); R(x, '#e8e8e8', tx, tTop - 3, 1, 2); }
    if (d.back === 'kazan') { ell(x, '#3c3c46', tx + 1, tTop + 5, 5, 6); ell(x, '#5a5a66', tx + 1, tTop + 5, 3, 4); }
    // ноги
    const legC = (front) => (front ? pants : sh(pants, 0.72));
    const leg = (lx, front, lift) => {
      R(x, legC(front), lx, hipY, B.lw, B.lh - 1 - lift);
      R(x, front ? shoes : sh(shoes, 0.8), lx, ground - 1 - lift, B.lw + 1, 2);
      if (d.stripes && front) R(x, '#ffffff', lx + B.lw - 1, hipY, 1, B.lh - 2 - lift);
    };
    leg(cx - B.lw + (pose.lb || 0) - 1, false, 0);
    // тело
    if (d.robe) R(x, d.robe, tx - 1, tTop + 2, B.tw + 2, B.th + 4);
    R(x, shirt, tx, tTop, B.tw, B.th);
    R(x, sh(shirt, 1.25), tx, tTop, B.tw, 1);
    R(x, sh(shirt, 0.78), tx + B.tw - 2, tTop + 1, 2, B.th - 1);
    if (d.build === 'fat') { R(x, sh(shirt, 1.08), tx + B.tw - 3, tTop + 4, 4, 5); }
    if (d.stripes) { R(x, '#ffffff', tx + B.tw - 3, tTop + 1, 1, B.th - 1); R(x, '#ffffff', tx + 1, tTop + 1, 1, B.th - 1); }
    if (d.trim) { R(x, d.trim, tx + Math.floor(B.tw / 2), tTop + 1, 1, B.th - 1); R(x, d.trim, tx, tTop + B.th - 1, B.tw, 1); }
    if (d.belt) R(x, d.belt, tx, hipY - 2 + (pose.bob || 0), B.tw, 2);
    if (d.apron) R(x, d.apron, tx + 2, tTop + 3, B.tw - 3, B.th + 2);
    if (d.vest) { R(x, d.vest, tx, tTop + 1, 2, B.th - 1); R(x, d.vest, tx + B.tw - 3, tTop + 1, 3, B.th - 1); }
    if (d.tie) R(x, d.tie, tx + B.tw - 4, tTop + 1, 1, 6);
    if (d.chain) { R(x, '#ffcc33', tx + 2, tTop + 1, B.tw - 3, 1); R(x, '#ffcc33', tx + B.tw - 4, tTop + 2, 2, 2); }
    if (d.pattern) { for (let i = 0; i < 4; i++) P(x, d.pattern, tx + 1 + ((i * 3) % (B.tw - 2)), tTop + 2 + i * 2); }
    if (d.chest === 'kazan') { ell(x, '#45454f', tx + B.tw / 2, tTop + 5, 4, 3); R(x, '#6a6a76', tx + B.tw / 2 - 2, tTop + 4, 3, 1); }
    // передняя нога
    leg(cx + (pose.lf || 0), true, pose.la || 0);
    // голова
    const hx = Math.round(cx - B.hw / 2 + 1);
    R(x, skin, hx, hTop, B.hw, B.hh);
    R(x, sh(skin, 0.82), hx, hTop + B.hh - 2, B.hw, 2);
    R(x, sh(skin, 1.1), hx + 1, hTop + 1, 2, 1);
    if (d.hair && d.hat !== 'bald') R(x, d.hair, hx, hTop, B.hw, 2), R(x, d.hair, hx, hTop, 2, 4);
    const ey = hTop + 3 + (pose.hurt ? 1 : 0);
    if (d.glasses) { R(x, '#111', hx + 2, ey, B.hw - 1, 2); P(x, '#666', hx + B.hw - 1, ey); }
    else if (d.eyes === 'robot') { R(x, '#ff3030', hx + B.hw - 3, ey, 3, 1); }
    else { P(x, '#1b1226', hx + B.hw - 2, ey); if (pose.hurt) P(x, '#1b1226', hx + B.hw - 3, ey - 1); }
    if (d.brow) R(x, '#1b1226', hx + B.hw - 3, ey - 1, 2, 1);
    if (d.mustache) R(x, d.mustache, hx + B.hw - 4, hTop + 5, 4, 1);
    if (d.beard) { R(x, d.beard, hx + 1, hTop + B.hh - 2, B.hw - 1, 3); R(x, d.beard, hx + B.hw - 3, hTop + 5, 3, 1); }
    if (d.blush) P(x, '#e86a6a', hx + B.hw - 3, hTop + 5);
    if (d.teeth) P(x, '#ffcc33', hx + B.hw - 2, hTop + 6);
    hat(x, d, hx, hTop, B.hw);
    // передняя рука + оружие
    arm(x, d, B, tx + B.tw - 2, tTop + 2, pose.armF || 'down', d.sleeve || shirt, skin, true, pose.noWeapon ? null : d.weapon);
  }

  const HPOSES = {
    idle0: { lf: 1, lb: -1, armF: 'down', armB: 'down' },
    idle1: { lf: 1, lb: -1, bob: 1, armF: 'down', armB: 'down' },
    walk0: { lf: 3, lb: -3, armF: 'diagDown', armB: 'backDown' },
    walk1: { lf: 1, lb: -1, bob: 1, la: 1, armF: 'down', armB: 'down' },
    walk2: { lf: -2, lb: 2, armF: 'backDown', armB: 'diagDown' },
    walk3: { lf: 0, lb: 0, bob: 1, la: 1, armF: 'down', armB: 'down' },
    atk0: { lf: 2, lb: -3, lean: -1, armF: 'back', armB: 'backDown' },
    atk1: { lf: 4, lb: -3, lean: 2, armF: 'fwd', armB: 'backDown' },
    atk2: { lf: 4, lb: -4, lean: 2, armF: 'diagDown', armB: 'back' },
    atk3: { lf: 5, lb: -5, lean: 3, crouch: 1, armF: 'diagUp', armB: 'backDown' },
    hurt: { lf: -1, lb: -3, lean: -2, armF: 'back', armB: 'back', hurt: true },
    cast: { lf: 2, lb: -2, armF: 'up', armB: 'up' },
    jump: { lf: 2, lb: -2, la: 3, crouch: 3, armF: 'diagUp', armB: 'back' },
    spin0: { lf: 3, lb: -3, armF: 'fwd', armB: 'back' },
    spin1: { lf: -3, lb: 3, armF: 'back', armB: 'fwd' },
    dash: { lf: 6, lb: -6, lean: 4, crouch: 2, armF: 'fwd', armB: 'back' },
  };
  const HFRAMES = ['idle0', 'idle1', 'walk0', 'walk1', 'walk2', 'walk3', 'atk0', 'atk1', 'atk2', 'atk3', 'hurt', 'down', 'cast', 'jump', 'spin0', 'spin1', 'dash'];

  function humanoidSheet(scene, key, d) {
    const frames = HFRAMES.map((name) => ({
      name,
      draw: (x) => {
        if (name === 'down') {
          const [c, cx] = mk(40, 40);
          humanoid(cx, d, { ...HPOSES.hurt, armF: 'up', armB: 'up', noWeapon: true });
          x.save(); x.translate(20, 40); x.rotate(-Math.PI / 2); x.drawImage(c, -2, -20 - 14); x.restore();
        } else humanoid(x, d, HPOSES[name]);
      },
    }));
    return sheet(scene, key, 40, 40, frames);
  }

  // ---------- определения персонажей ----------
  const HEROES = {
    archer: { build: 'thin', skin: '#d8a067', hair: '#1d1410', hat: 'tube', hatC: '#2f8f3a', hatC2: '#ffd24a', shirt: '#4fae4f', sleeve: '#eae2c8', trim: '#ffd24a', pants: '#3a3a52', shoes: '#5a3a1a', back: 'quiver', belt: '#7a4a20' },
    tank: { build: 'big', skin: '#c98d57', hair: '#1d1410', hat: 'cap', hatC: '#2a3a6a', shirt: '#2f5fd0', pants: '#2f5fd0', stripes: true, shoes: '#eeeeee', back: 'kazan', chest: 'kazan', mustache: '#1d1410' },
    sword: { build: 'normal', skin: '#d39a60', hair: '#1d1410', hat: 'kalpak', hatC: '#f4f0e6', hatC2: '#1b1b1b', shirt: '#c83a3a', robe: '#a82a2a', trim: '#ffcc33', pants: '#2a2a2a', shoes: '#4a2a10', mustache: '#1d1410', belt: '#ffcc33' },
  };
  const LOOKS = { archer: ['bow', 'sling', 'xbow'], tank: ['ladle', 'hoe', 'shovel', 'hammer'], sword: ['sword', 'saber', 'whip', 'skewer'] };
  const ENEMY_H = {
    gopnik: { build: 'thin', skin: '#d0a070', hat: 'cap', hatC: '#222', shirt: '#26262e', pants: '#26262e', stripes: true, shoes: '#eee', weapon: 'seeds', brow: true },
    bandit: { build: 'normal', skin: '#b9824e', hat: 'headband', hatC: '#c22', hair: '#2a1a10', shirt: '#8a6a4a', vest: '#5a3a20', pants: '#4a3a2a', beard: '#2a1a10', weapon: 'stick', belt: '#2a1a10' },
    slinger: { build: 'thin', skin: '#b9824e', hat: 'headband', hatC: '#e0a020', hair: '#2a1a10', shirt: '#7a7a6a', pants: '#4a4030', weapon: 'sling' },
    swindler: { build: 'normal', skin: '#d0a070', hat: 'bigcap', hatC: '#3a3a3a', shirt: '#2a2a2a', sleeve: '#2a2a2a', pants: '#3a3a6a', chain: true, weapon: 'coins', mustache: '#222' },
    tomato: { build: 'fat', skin: '#d8a070', hat: 'cap', hatC: '#e8e8e8', shirt: '#c8382a', apron: '#f0f0f0', pants: '#3a3a3a', weapon: 'tomato', mustache: '#333', blush: true },
    runner: { build: 'thin', skin: '#d0a070', hat: 'hair', hair: '#222', shirt: '#e8c820', pants: '#e8c820', stripes: true, weapon: 'bag' },
    guard: { build: 'big', skin: '#c99060', hat: 'cap', hatC: '#111', shirt: '#1d1d24', pants: '#1d1d24', trim: '#ffcc00', weapon: 'baton', brow: true },
    bodyguard: { build: 'big', skin: '#c99060', hat: 'bald', shirt: '#151518', sleeve: '#151518', pants: '#151518', tie: '#eee', glasses: true, weapon: 'none' },
    prman: { build: 'thin', skin: '#e0b080', hat: 'slick', hair: '#6a3a1a', shirt: '#ff7ab8', pants: '#e8e8e8', weapon: 'selfie', glasses: true },
    lawyer: { build: 'normal', skin: '#e0b080', hat: 'slick', hair: '#444', shirt: '#5a5a66', pants: '#5a5a66', tie: '#a22', glasses: true, weapon: 'briefcase' },
    apai: { build: 'fat', skin: '#d8a070', hat: 'scarf', hatC: '#ff8a2a', hatC2: '#ffe14a', shirt: '#7a3ab0', robe: '#5a2a90', pattern: '#ffd0f0', pants: '#5a2a90', weapon: 'tapok', blush: true, brow: true },
    bazarking: { build: 'fat', skin: '#d0a070', hat: 'bigcap', hatC: '#ffffff', shirt: '#b8902a', pattern: '#2a1a10', pants: '#222', chain: true, teeth: true, weapon: 'shoe', mustache: '#222' },
    zhadybek: { build: 'big', skin: '#e0b080', hat: 'slick', hair: '#2a1a10', shirt: '#e0b02a', sleeve: '#e0b02a', pants: '#c89a1a', tie: '#c22', chain: true, glasses: true, teeth: true, weapon: 'phone' },
    aksakal: { build: 'normal', skin: '#c98d57', hat: 'kalpak', hatC: '#f4f0e6', hatC2: '#222', shirt: '#3a4a8a', robe: '#2a3a7a', trim: '#ffcc33', beard: '#f0f0f0', mustache: '#f0f0f0', weapon: 'stick' },
    bolat: { build: 'big', skin: '#c98d57', hat: 'cap', hatC: '#c84a10', shirt: '#e86a10', vest: '#ffd24a', pants: '#3a3a5a', mustache: '#222' },
    ataman: { build: 'normal', skin: '#b9824e', hat: 'malakhai', hatC: '#6a4a2a', hatC2: '#3a2a1a', shirt: '#2a2a2a', pants: '#333', beard: '#2a1a10', glasses: true },
    rider: { build: 'normal', skin: '#b9824e', hat: 'helmet', hatC: '#444', shirt: '#4a3a2a', pants: '#333', glasses: true },
  };

  // ======================================================== ЖИВОТНЫЕ
  function quadruped(x, o, pose) {
    // o: body, belly, head, ear, leg, w (ширина тела), wool, tail, snout
    const g = 39, bh = o.bh || 7, bw = o.w || 14;
    const by = g - (o.legH || 6) - bh + (pose.bob || 0);
    const bx = 20 - bw / 2 + (pose.lean || 0);
    const legs = [[bx + 1, pose.l1 || 0], [bx + 4, pose.l2 || 0], [bx + bw - 5, pose.l3 || 0], [bx + bw - 2, pose.l4 || 0]];
    legs.forEach(([lx, off], i) => R(x, i % 2 ? o.leg : sh(o.leg, 0.75), lx + off, by + bh - 1, 2, (o.legH || 6) + 1 - (pose.lift && i === 3 ? 2 : 0)));
    if (o.wool) { ell(x, o.body, bx + bw / 2, by + bh / 2, bw / 2 + 1, bh / 2 + 2); for (let i = 0; i < 6; i++) P(x, sh(o.body, 0.85), bx + 2 + i * 2, by + (i % 2) + 1); }
    else { R(x, o.body, bx, by, bw, bh); R(x, sh(o.body, 1.2), bx, by, bw, 1); R(x, o.belly || sh(o.body, 0.8), bx + 2, by + bh - 2, bw - 4, 2); }
    if (o.tail) line(x, o.body, bx, by + 1, bx - 3, by - 2 + (pose.bob ? 1 : 0), 2);
    const hx = bx + bw - 2 + (pose.headX || 0), hy = by - 4 + (pose.headY || 0);
    R(x, o.head, hx, hy, 6, 6);
    R(x, o.head, hx + 4, hy + 2, o.snout || 4, 3);
    if (o.ear) { R(x, o.ear, hx, hy - 2, 2, 3); if (o.pointy) P(x, o.ear, hx + 1, hy - 3); }
    P(x, '#1b1226', hx + 4, hy + 1);
    if (pose.open) R(x, '#7a1a1a', hx + 6, hy + 4, 2, 1);
    if (o.horns) { R(x, o.horns, hx - 1, hy - 1, 3, 2); R(x, o.horns, hx - 2, hy + 1, 2, 3); }
  }
  function goose(x, pose) {
    const g = 39, bob = pose.bob || 0;
    R(x, '#e8862a', 18 + (pose.l1 || 0), g - 5, 1, 5); R(x, '#e8862a', 21 + (pose.l2 || 0), g - 5, 1, 5);
    R(x, '#e8862a', 17 + (pose.l1 || 0), g - 1, 3, 1); R(x, '#e8862a', 20 + (pose.l2 || 0), g - 1, 3, 1);
    ell(x, '#f4f4f4', 20, g - 9 + bob, 7, 4); R(x, '#d8d8e0', 14, g - 10 + bob, 5, 3);
    const nx = pose.atk ? 28 : 25, ny = pose.atk ? g - 14 : g - 20;
    line(x, '#f4f4f4', 24, g - 11 + bob, nx, ny + bob, 3);
    R(x, '#f4f4f4', nx - 1, ny - 2 + bob, 4, 4);
    R(x, '#ff8c1a', nx + 3, ny + bob, 3, 2);
    P(x, '#1b1226', nx + 1, ny - 1 + bob);
    if (pose.open) P(x, '#c22', nx + 4, ny + 2 + bob);
  }
  const QPOSES = {
    idle0: {}, idle1: { bob: 1 }, walk0: { l1: 1, l2: -1, l3: 1, l4: -1 }, walk1: { bob: 1 }, walk2: { l1: -1, l2: 1, l3: -1, l4: 1 }, walk3: { bob: 1 },
    atk0: { lean: -2, headY: -1 }, atk1: { lean: 3, headX: 2, headY: 1, open: true }, atk2: { lean: 3, headX: 2, open: true }, atk3: { lean: 3, open: true },
    hurt: { lean: -2, headY: -2 }, cast: {}, jump: { lift: true, bob: -2 }, spin0: {}, spin1: {}, dash: { lean: 4 },
  };
  function animalSheet(scene, key, drawer) {
    const frames = HFRAMES.map((name) => ({
      name,
      draw: (x) => {
        if (name === 'down') {
          const [c, cx] = mk(40, 40); drawer(cx, QPOSES.hurt);
          x.save(); x.translate(40, 40); x.scale(1, -1); x.translate(0, 0); x.drawImage(c, -40, 0); x.restore();
          return;
        }
        drawer(x, { ...QPOSES[name], atk: name.startsWith('atk') });
      },
    }));
    return sheet(scene, key, 40, 40, frames);
  }

  // ======================================================== МАШИНЫ И РОБОТЫ
  function wheel(x, cx, cy, r, spin) {
    circ(x, '#1e1e24', cx, cy, r); circ(x, '#6a6a76', cx, cy, Math.max(1, r - 2));
    const a = spin * Math.PI / 2;
    P(x, '#2a2a30', cx + Math.round(Math.cos(a) * (r - 2)), cy + Math.round(Math.sin(a) * (r - 2)));
  }
  function genSheet(scene, key, fw, fh, drawFn) {
    const frames = HFRAMES.map((name, i) => ({ name, draw: (x) => drawFn(x, name, i) }));
    return sheet(scene, key, fw, fh, frames);
  }
  function bikeDraw(riderDef, gunner) {
    return (x, name, i) => {
      const spin = i % 4, bob = name.startsWith('walk') && i % 2 ? 1 : 0;
      const g = 39;
      // коляска
      R(x, '#3a5a2a', 2, g - 14 + bob, 18, 8); R(x, '#4f7a3a', 2, g - 14 + bob, 18, 2);
      wheel(x, 8, g - 4, 4, spin);
      // мотоцикл
      R(x, '#2f4a2a', 20, g - 14 + bob, 22, 6); R(x, '#9aa0aa', 22, g - 9 + bob, 12, 3);
      R(x, '#1b1b1b', 40, g - 18 + bob, 2, 6); R(x, '#c8c8d0', 38, g - 19 + bob, 6, 1);
      wheel(x, 24, g - 5, 5, spin); wheel(x, 44, g - 5, 5, spin);
      R(x, '#ff6a1a', 45, g - 15 + bob, 3, 2);
      // водитель
      const [c, cx] = mk(40, 40);
      humanoid(cx, { ...riderDef, weapon: null }, { lf: 4, lb: 2, crouch: 4, armF: 'fwd', armB: 'fwd', lean: name === 'hurt' ? -2 : 0 });
      x.drawImage(c, 10, -10 + bob);
      if (gunner) {
        const [c2, cx2] = mk(40, 40);
        humanoid(cx2, { ...ENEMY_H.bandit, weapon: null }, { crouch: 6, armF: name.startsWith('atk') ? 'fwd' : 'diagUp', armB: 'down' });
        x.drawImage(c2, -9, -12 + bob);
        R(x, '#555', 14, g - 20 + bob, 10, 2); R(x, '#f4f4f4', 23, g - 21 + bob, 3, 3);
      }
      if (name === 'windup') R(x, '#ffcc33', 46, g - 22, 2, 5);
    };
  }
  function tractorDraw(x, name, i) {
    const g = 55, spin = i % 4, bob = name.startsWith('walk') && i % 2 ? 1 : 0;
    // прицеп-клетка (пустой)
    R(x, '#6a4a2a', 0, g - 20, 22, 2); R(x, '#6a4a2a', 0, g - 34, 22, 2);
    for (let k = 0; k < 6; k++) R(x, '#8a6a3a', k * 4, g - 34, 1, 16);
    wheel(x, 11, g - 5, 5, spin);
    R(x, '#4a4a4a', 20, g - 12, 6, 2);
    // кузов трактора
    R(x, '#d63a2a', 26, g - 24 + bob, 40, 12); R(x, '#f05a3a', 26, g - 24 + bob, 40, 2);
    R(x, '#d63a2a', 52, g - 30 + bob, 14, 8); R(x, '#222', 54, g - 27 + bob, 10, 1);
    // кабина
    R(x, '#d63a2a', 28, g - 46 + bob, 22, 3); R(x, '#d63a2a', 28, g - 44 + bob, 2, 20); R(x, '#d63a2a', 48, g - 44 + bob, 2, 20);
    R(x, '#9fd8f0', 30, g - 43 + bob, 18, 10);
    // водитель Болат
    const [c, cx] = mk(40, 40);
    humanoid(cx, ENEMY_H.bolat, { crouch: 6, armF: name.startsWith('atk') || name === 'windup' ? 'fwd' : 'diagDown', armB: 'fwd', lean: name === 'hurt' ? -2 : 0 });
    x.drawImage(c, 19, -6 + bob);
    // выхлоп
    R(x, '#333', 58, g - 40 + bob, 3, 12);
    if (name === 'atk0' || name === 'atk1' || name === 'walk1') { circ(x, '#555560', 60, g - 44, 3); circ(x, '#77777f', 63, g - 48, 2); }
    wheel(x, 36, g - 10, 10, spin); circ(x, '#c8a020', 36, g - 10, 3);
    wheel(x, 60, g - 6, 6, spin);
    R(x, '#fff7a0', 66, g - 22 + bob, 2, 3);
  }
  function robotDraw(x, name, i) {
    const g = 39, bob = name.startsWith('walk') && i % 2 ? 1 : 0;
    const lean = name === 'atk1' || name === 'atk2' || name === 'atk3' ? 2 : name === 'hurt' ? -2 : 0;
    const l1 = name === 'walk0' ? 2 : name === 'walk2' ? -2 : 0;
    R(x, '#3a3a44', 14 + l1, g - 9, 4, 9); R(x, '#3a3a44', 22 - l1, g - 9, 4, 9);
    R(x, '#e8b820', 11 + lean, g - 24 + bob, 18, 15); R(x, '#ffd84a', 11 + lean, g - 24 + bob, 18, 2); R(x, '#b88a10', 26 + lean, g - 22 + bob, 3, 13);
    for (let k = 0; k < 4; k++) R(x, '#1b1b1b', 12 + k * 4 + lean, g - 12 + bob, 2, 2);
    R(x, '#5a5a66', 13 + lean, g - 33 + bob, 13, 9); R(x, '#ff3030', 21 + lean, g - 30 + bob, 4, 2);
    R(x, '#fff7a0', 15 + lean, g - 36 + bob, 4, 3);
    const armDir = name === 'atk0' ? -6 : name.startsWith('atk') ? 6 : 2;
    line(x, '#6a6a76', 27 + lean, g - 20 + bob, 33 + lean + armDir * 0.3, g - 18 + bob, 3);
    R(x, '#9aa0aa', 32 + lean + armDir * 0.3, g - 21 + bob, 5, 6); line(x, '#cfd6e0', 37 + lean + armDir * 0.3, g - 19 + bob, 40 + lean, g - 18 + bob, 2);
    P(x, '#1b1b1b', 18 + lean, g - 31 + bob);
  }
  function droneDraw(x, name, i) {
    const y = 18 + (i % 2);
    R(x, '#3a3a44', 12, y, 16, 5); R(x, '#5a5a66', 12, y, 16, 1);
    R(x, '#ff3030', 25, y + 2, 2, 2);
    const blade = i % 2 ? 6 : 3;
    R(x, '#aaa', 8 - blade / 2, y - 3, blade + 2, 1); R(x, '#aaa', 30 - blade / 2, y - 3, blade + 2, 1);
    R(x, '#222', 10, y - 2, 2, 3); R(x, '#222', 29, y - 2, 2, 3);
    R(x, '#444', 18, y + 5, 4, 3);
    if (name === 'windup') P(x, '#ff8080', 26, y + 2);
  }
  function drillDraw(x, name, i) {
    const g = 39, sp = i % 3;
    R(x, '#2a2a30', 6, g - 7, 26, 7); for (let k = 0; k < 6; k++) R(x, '#55555f', 7 + ((k * 4 + sp) % 24), g - 6, 2, 5);
    R(x, '#c86a1a', 8, g - 19, 22, 12); R(x, '#e88a3a', 8, g - 19, 22, 2);
    R(x, '#5a5a66', 10, g - 25, 10, 6); R(x, '#9fd8f0', 12, g - 24, 6, 3);
    for (let k = 0; k < 10; k++) R(x, k % 2 === sp % 2 ? '#cfd6e0' : '#8a929e', 30 + k, g - 16 + Math.floor(k / 3), 1, 8 - Math.floor(k * 0.7));
  }
  function cartDraw(x, name, i) {
    const g = 31;
    R(x, '#5a4a3a', 4, g - 16, 30, 12); R(x, '#7a6a5a', 4, g - 16, 30, 2);
    for (let k = 0; k < 7; k++) circ(x, k % 2 ? '#1b1b1b' : '#33333a', 8 + k * 4, g - 17, 2);
    wheel(x, 10, g - 3, 3, i % 4); wheel(x, 28, g - 3, 3, i % 4);
  }
  function excavatorDraw(x, name, i) {
    const g = 79, step = name.startsWith('walk') ? (i % 2) * 3 : 0;
    const atk = name === 'windup' || name === 'atk0' ? -1 : name.startsWith('atk') || name === 'attack' ? 1 : 0;
    // ноги
    R(x, '#3a3a44', 24 + step, g - 22, 10, 22); R(x, '#3a3a44', 56 - step, g - 22, 10, 22);
    R(x, '#55555f', 20 + step, g - 4, 18, 4); R(x, '#55555f', 52 - step, g - 4, 18, 4);
    // корпус
    R(x, '#e8b820', 14, g - 52, 62, 30); R(x, '#ffd84a', 14, g - 52, 62, 3); R(x, '#b88a10', 14, g - 25, 62, 3);
    R(x, '#1b1b1b', 18, g - 44, 50, 2);
    for (let k = 0; k < 5; k++) R(x, '#b88a10', 20 + k * 10, g - 40, 6, 12);
    // кабина-лицо
    R(x, '#5a5a66', 50, g - 70, 24, 18); R(x, '#9fd8f0', 54, g - 67, 16, 7);
    R(x, '#ff3030', 58, g - 64, 3, 2); R(x, '#ff3030', 64, g - 64, 3, 2);
    R(x, '#fff7a0', 72, g - 60, 3, 3);
    R(x, '#e8b820', 16, g - 62, 6, 10); R(x, '#333', 17, g - 70, 4, 8);
    // стрела и ковш
    const ex = 92, ey = atk < 0 ? g - 74 : atk > 0 ? g - 22 : g - 46;
    line(x, '#d8a818', 70, g - 48, 84, g - 72, 4); line(x, '#d8a818', 84, g - 72, ex - 2, ey, 3);
    R(x, '#6a6a76', ex - 8, ey - 2, 10, 10); for (let k = 0; k < 4; k++) R(x, '#cfd6e0', ex - 8 + k * 3, ey + 8, 1, 3);
  }
  function yurtDraw(x, name, i) {
    const g = 79, step = name.startsWith('walk') ? (i % 2) * 3 : 0;
    // механические ноги
    line(x, '#6a6a76', 26, g - 26, 18 + step, g - 2, 4); line(x, '#6a6a76', 62, g - 26, 70 - step, g - 2, 4);
    line(x, '#9aa0aa', 36, g - 26, 32 - step, g - 2, 3); line(x, '#9aa0aa', 52, g - 26, 56 + step, g - 2, 3);
    // юрта
    R(x, '#f2ead8', 16, g - 50, 56, 26); R(x, '#d8cfb8', 66, g - 48, 6, 24);
    for (let k = 0; k < 7; k++) R(x, '#c83a3a', 18 + k * 8, g - 40, 4, 2), R(x, '#2a5ac8', 20 + k * 8, g - 36, 2, 2);
    R(x, '#c83a3a', 16, g - 28, 56, 3);
    ell(x, '#f2ead8', 44, g - 52, 28, 10); ell(x, '#ffcc33', 44, g - 60, 8, 3);
    R(x, '#7a4a20', 38, g - 46, 10, 20); R(x, '#ffcc33', 38, g - 46, 10, 2);
    // ракетницы
    R(x, '#555', 8, g - 46, 8, 6); R(x, '#555', 72, g - 46, 8, 6);
    if (name === 'windup' || name === 'atk0') { R(x, '#ff6a1a', 6, g - 44, 2, 2); R(x, '#ff6a1a', 80, g - 44, 2, 2); }
    // Жадыбек сверху
    const [c, cx] = mk(40, 40);
    humanoid(cx, ENEMY_H.zhadybek, { crouch: 2, armF: name.startsWith('atk') ? 'fwd' : 'up', armB: 'up' });
    x.drawImage(c, 24, -2 - 30 + 2);
  }

  // ======================================================== СНАРЯДЫ, ЭФФЕКТЫ, ИКОНКИ
  function projectiles(scene) {
    const P1 = (key, w, h, fn, noOut) => single(scene, 'p_' + key, w, h, fn, { noOutline: noOut });
    P1('arrow', 14, 5, (x) => { R(x, '#8a5a2b', 2, 2, 9, 1); R(x, '#dfe6f0', 11, 1, 2, 3); P(x, '#ffffff', 13, 2); R(x, '#e8e8e8', 0, 1, 2, 1); R(x, '#e8e8e8', 0, 3, 2, 1); });
    P1('firearrow', 18, 7, (x) => { R(x, '#ffcc33', 0, 2, 6, 3); R(x, '#ff6a1a', 3, 3, 4, 1); R(x, '#8a5a2b', 6, 3, 8, 1); R(x, '#7dff5a', 14, 2, 3, 3); P(x, '#ffffff', 17, 3); });
    P1('wave', 12, 20, (x) => { for (let i = 0; i < 20; i++) { const o = Math.round(5 * Math.sin((i / 19) * Math.PI)); R(x, '#bfe8ff', 2 + o, i, 3, 1); P(x, '#ffffff', 4 + o, i); } }, true);
    P1('rock', 6, 6, (x) => { circ(x, '#8a8a8a', 3, 3, 2); P(x, '#bbb', 2, 2); });
    P1('tomato', 7, 7, (x) => { circ(x, '#e8322a', 3, 3, 3); P(x, '#3c9c2c', 3, 0); P(x, '#ff9a8a', 2, 2); });
    P1('laser', 12, 3, (x) => { R(x, '#ff3030', 0, 0, 12, 3); R(x, '#ffd0d0', 1, 1, 10, 1); }, true);
    P1('flash', 9, 9, (x) => { R(x, '#ffffff', 4, 0, 1, 9); R(x, '#ffffff', 0, 4, 9, 1); R(x, '#fff7a0', 3, 3, 3, 3); }, true);
    P1('case', 8, 7, (x) => { R(x, '#6b3b1b', 0, 2, 8, 5); R(x, '#ffcc33', 3, 0, 2, 2); R(x, '#8a5a2b', 0, 2, 8, 1); });
    P1('nut', 6, 6, (x) => { R(x, '#8c949e', 1, 0, 4, 6); R(x, '#8c949e', 0, 1, 6, 4); R(x, '#33333a', 2, 2, 2, 2); });
    P1('kumys', 5, 9, (x) => { R(x, '#f4f4f4', 0, 3, 5, 6); R(x, '#f4f4f4', 1, 0, 3, 3); R(x, '#3a8ad0', 0, 5, 5, 2); });
    P1('shoe', 10, 6, (x) => { R(x, '#ffffff', 0, 1, 7, 4); R(x, '#ffffff', 5, 0, 4, 5); R(x, '#2a8a3a', 0, 5, 10, 1); R(x, '#2a2a2a', 2, 2, 3, 1); P(x, '#2a2a2a', 3, 3); });
    P1('tapok', 10, 6, (x) => { ell(x, '#3a7bd5', 5, 3, 4, 2); R(x, '#ffffff', 3, 1, 4, 1); P(x, '#ffcc33', 6, 3); });
    P1('coin', 6, 6, (x) => { circ(x, '#ffcc33', 3, 3, 2); P(x, '#fff7a0', 2, 2); P(x, '#b88a10', 4, 4); });
    P1('coal', 10, 9, (x) => { R(x, '#1e1e22', 1, 1, 8, 7); R(x, '#33333a', 2, 1, 3, 2); P(x, '#55555f', 6, 3); });
    P1('melon', 12, 10, (x) => { ell(x, '#2a8a2a', 6, 5, 5, 4); for (let i = 0; i < 4; i++) R(x, '#1a5a1a', 2 + i * 3, 2, 1, 6); });
    P1('rocket', 14, 6, (x) => { R(x, '#cfd6e0', 3, 1, 9, 4); R(x, '#c83a3a', 11, 1, 3, 4); R(x, '#ff8a1a', 0, 2, 3, 2); R(x, '#555', 3, 0, 2, 6); });
    P1('hay', 12, 10, (x) => { R(x, '#e8c850', 0, 0, 12, 10); for (let i = 0; i < 5; i++) R(x, '#c8a030', 1 + i * 2, 1, 1, 8); R(x, '#a07a20', 0, 4, 12, 1); });
    P1('tire', 12, 12, (x) => { circ(x, '#1e1e22', 6, 6, 5); circ(x, '#55555f', 6, 6, 2); });
    // эффекты
    single(scene, 'fx_spark', 9, 9, (x) => { R(x, '#ffffff', 4, 0, 1, 9); R(x, '#ffffff', 0, 4, 9, 1); P(x, '#fff7a0', 2, 2); P(x, '#fff7a0', 6, 6); P(x, '#fff7a0', 6, 2); P(x, '#fff7a0', 2, 6); }, { noOutline: true });
    for (let v = 0; v < 3; v++) single(scene, 'fx_slash' + v, 22, 30, (x) => {
      for (let i = 0; i < 26; i++) {
        const a = (-70 + i * 5.6 + v * 6) * Math.PI / 180;
        const r = 12 + (v === 2 ? 2 : 0);
        const px = 4 + Math.cos(a) * r, py = 15 + Math.sin(a) * r;
        R(x, i > 4 && i < 22 ? '#ffffff' : '#bfe8ff', px, py, 2 + (i > 8 && i < 18 ? 1 : 0), 2);
      }
    }, { noOutline: true });
    single(scene, 'fx_puff', 12, 12, (x) => { circ(x, '#d8d0c8', 6, 6, 5); circ(x, '#f0ece8', 5, 5, 3); }, { noOutline: true });
    single(scene, 'fx_star', 7, 7, (x) => { R(x, '#ffe84a', 3, 0, 1, 7); R(x, '#ffe84a', 0, 3, 7, 1); R(x, '#ffe84a', 2, 2, 3, 3); }, { noOutline: true });
    single(scene, 'fx_px', 2, 2, (x) => R(x, '#ffffff', 0, 0, 2, 2), { noOutline: true });
    { const [c, x] = mk(32, 10); x.fillStyle = 'rgba(0,0,0,0.32)'; x.beginPath(); x.ellipse(16, 5, 15, 4.5, 0, 0, Math.PI * 2); x.fill(); scene.textures.addCanvas('shadow', c); }
    single(scene, 'heart', 7, 6, (x) => { R(x, '#ff4a6a', 1, 0, 2, 1); R(x, '#ff4a6a', 4, 0, 2, 1); R(x, '#ff4a6a', 0, 1, 7, 2); R(x, '#ff4a6a', 1, 3, 5, 1); R(x, '#ff4a6a', 2, 4, 3, 1); P(x, '#ff4a6a', 3, 5); });
  }

  // Иконки предметов (и для мира, и для инвентаря)
  const ICON_URLS = {};
  function itemIcon(slot, look, rarity) {
    const col = CFG.RARITY[rarity].color;
    const [c, x] = mk(16, 16);
    const dir = [1, -1];
    if (slot === 'weapon') weapon(x, look || 'sword', 3, 13, dir, {});
    else if (slot === 'armor') { R(x, col, 3, 3, 10, 10); R(x, sh(col, 0.7), 3, 3, 2, 10); R(x, '#ffffff', 7, 4, 1, 8); R(x, col, 1, 3, 2, 5); R(x, col, 13, 3, 2, 5); }
    else if (slot === 'helmet') { R(x, col, 3, 6, 10, 6); R(x, col, 5, 4, 6, 2); R(x, '#222', 2, 11, 12, 2); P(x, '#ffffff', 6, 6); }
    else if (slot === 'amulet') { line(x, '#ffcc33', 4, 2, 8, 9); line(x, '#ffcc33', 12, 2, 8, 9); R(x, col, 6, 9, 5, 5); P(x, '#ffffff', 7, 10); }
    else if (slot === 'ring') { circ(x, '#ffcc33', 8, 9, 4); circ(x, 'rgba(0,0,0,0)', 8, 9, 2); x.clearRect(6, 7, 5, 5); R(x, col, 6, 2, 5, 4); P(x, '#ffffff', 7, 3); }
    outline(x, 16, 16);
    const [c2, x2] = mk(32, 32);
    x2.drawImage(c, 0, 0, 32, 32);
    return c2;
  }
  function iconURL(it) {
    const look = it.w ? it.w.look : '';
    const k = it.slot + look + it.rarity;
    if (!ICON_URLS[k]) ICON_URLS[k] = itemIcon(it.slot, look, it.rarity).toDataURL();
    return ICON_URLS[k];
  }
  function dropTextures(scene) {
    for (let r = 0; r < 6; r++) for (const slot of ['weapon', 'armor', 'helmet', 'amulet', 'ring']) {
      const c = itemIcon(slot, slot === 'weapon' ? 'sword' : '', r);
      scene.textures.addCanvas(`drop_${slot}_${r}`, c);
    }
  }

  // Портреты для катсцен
  const PORTRAITS = {};
  function portrait(face) {
    if (!face) return null;
    if (PORTRAITS[face]) return PORTRAITS[face];
    const [c, x] = mk(40, 40);
    let def = HEROES[face] || ENEMY_H[face];
    if (face === 'sheep') quadruped(x, { body: '#f4f4f4', head: '#2a2a2a', ear: '#2a2a2a', leg: '#2a2a2a', wool: true, w: 14, bh: 8, horns: '#c8b890' }, {});
    else if (face === 'robot') robotDraw(x, 'idle0', 0);
    else humanoid(x, { ...def, weapon: null }, HPOSES.idle0);
    outline(x, 40, 40);
    const [p, px] = mk(96, 96);
    px.fillStyle = '#2a2040'; px.fillRect(0, 0, 96, 96);
    const crop = face === 'sheep' ? [16, 14, 24, 24] : face === 'robot' ? [6, 2, 24, 24] : [8, 2, 24, 24];
    px.drawImage(c, crop[0], crop[1], crop[2], crop[3], 0, 0, 96, 96);
    PORTRAITS[face] = p.toDataURL();
    return PORTRAITS[face];
  }

  // ======================================================== ФОНЫ
  function bg(scene, theme) {
    const W = 640, GT = CFG.WORLD.groundTop;
    // небо (статичное)
    const skies = {
      aul: ['#5fb8ff', '#a8dcff', '#e8f6ff'], steppe: ['#ff9a5a', '#ffc87a', '#ffe8b0'], bazar: ['#6ac0ff', '#b0e0ff', '#f0f8ff'],
      mine: ['#7a6a5a', '#a8907a', '#d8c0a0'], lair: ['#3a1a5a', '#a03a8a', '#ff9a7a'],
    }[theme];
    const [sc, sx] = mk(W / 2, GT / 2);
    const bands = 12;
    for (let i = 0; i < bands; i++) {
      const t = i / (bands - 1);
      const col = t < 0.5 ? mix(skies[0], skies[1], t * 2) : mix(skies[1], skies[2], (t - 0.5) * 2);
      R(sx, col, 0, Math.floor((i * GT) / 2 / bands), W / 2, Math.ceil(GT / 2 / bands) + 1);
    }
    if (theme === 'steppe' || theme === 'lair') circ(sx, theme === 'lair' ? '#ffd0a0' : '#fff2b0', 250, 30, 14);
    if (theme === 'aul' || theme === 'bazar') { cloud(sx, 40, 20); cloud(sx, 170, 34); cloud(sx, 260, 14); }
    if (theme === 'lair') for (let i = 0; i < 30; i++) P(sx, '#ffffff', (i * 97) % 320, (i * 37) % 50);
    upTex(scene, 'bg_sky_' + theme, sc);

    // дальний слой (тайлится)
    const [fc, fx] = mk(W / 2, GT / 2);
    const rnd = U.seeded(theme.length * 999 + 7);
    if (theme === 'aul' || theme === 'steppe') {
      mount(fx, theme === 'aul' ? '#8aa8c8' : '#b08aa8', 60, rnd, 30);
      hills(fx, theme === 'aul' ? '#7ab060' : '#c8b060', 88, rnd);
    } else if (theme === 'bazar') {
      mount(fx, '#a8c0d8', 70, rnd, 20);
      for (let i = 0; i < 6; i++) panelka(fx, i * 56 + 4, 106 - 50 - (i % 2) * 10, 40, 50 + (i % 2) * 10);
    } else if (theme === 'mine') {
      for (let i = 0; i < 6; i++) R(fx, mix('#6a5a4a', '#3a3230', i / 6), 0, 50 + i * 9, W / 2, 9), R(fx, '#2a2420', 0, 50 + i * 9, W / 2, 1);
      for (let i = 0; i < 4; i++) pylon(fx, 30 + i * 80, 50);
    } else if (theme === 'lair') {
      mount(fx, '#5a2a6a', 70, rnd, 25);
      for (let i = 0; i < 3; i++) palace(fx, 20 + i * 110, 40);
    }
    upTex(scene, 'bg_far_' + theme, fc);

    // средний слой (тайлится, шире)
    const MW = 1280;
    const [mc, mx] = mk(MW / 2, GT / 2);
    const H = GT / 2;
    const rnd2 = U.seeded(theme.length * 31 + 3);
    if (theme === 'aul') {
      for (let i = 0; i < 6; i++) {
        const bx = i * 108 + 6;
        if (i % 3 === 0) yurt(mx, bx, H);
        else house(mx, bx, H, ['#2a8ad0', '#3aa04a', '#c83a3a'][i % 3]);
        fence(mx, bx + 52, H, 46);
        if (i % 2) poplar(mx, bx + 90, H);
      }
      lada(mx, 300, H);
      hay(mx, 520, H);
    } else if (theme === 'steppe') {
      for (let i = 0; i < 8; i++) { const bx = i * 80; pole(mx, bx + 10, H); }
      line(mx, '#333', 0, H - 46, MW / 2, H - 46, 1);
      busStop(mx, 120, H); balbal(mx, 300, H); balbal(mx, 330, H); tree(mx, 450, H); tumble(mx, 220, H); tumble(mx, 560, H); balbal(mx, 600, H);
    } else if (theme === 'bazar') {
      const cols = [['#e83a3a', '#ffffff'], ['#2a8ad0', '#ffffff'], ['#f0c020', '#c83a3a'], ['#3aa04a', '#ffffff']];
      for (let i = 0; i < 9; i++) stall(mx, i * 70 + 4, H, cols[i % 4], i);
    } else if (theme === 'mine') {
      conveyor(mx, 0, H); belaz(mx, 120, H); for (let i = 0; i < 4; i++) pylon(mx, 60 + i * 160, H - 80);
      tower(mx, 360, H); belaz(mx, 500, H);
    } else if (theme === 'lair') {
      for (let i = 0; i < 10; i++) column(mx, i * 64 + 10, H);
      goldRam(mx, 160, H); goldRam(mx, 480, H);
      for (let i = 0; i < 5; i++) palm(mx, i * 128 + 44, H);
    }
    void rnd2;
    upTex(scene, 'bg_mid_' + theme, mc, (x) => {
      // вывески
      x.font = 'bold 10px monospace'; x.textAlign = 'center';
      if (theme === 'bazar') {
        const signs = ['ОПТОМ', 'АБИБАС', 'КУРТ', 'ДЁШЕВО', 'ВСЁ ПО 500', 'ОРИГИНАЛ', 'ТАПКИ', 'КУМЫС', 'ДОМБРЫ'];
        signs.forEach((s, i) => { x.fillStyle = '#1b1226'; x.fillText(s, (i * 70 + 4 + 30) * 2, (H - 62) * 2 + 1); x.fillStyle = '#fff'; x.fillText(s, (i * 70 + 4 + 30) * 2 - 1, (H - 62) * 2); });
      }
      if (theme === 'mine') { x.fillStyle = '#ffd84a'; x.fillText('ЖАДЫБЕК ГРУПП', 380 * 2, (H - 70) * 2); x.fillText('ПЛАН — 300%', 400 * 2 + 300, (H - 40) * 2); }
      if (theme === 'aul') { x.fillStyle = '#1b1226'; x.fillText('МАГАЗИН «АЙГЕРИМ»', 114 * 2 + 50, (H - 40) * 2); }
      if (theme === 'steppe') { x.fillStyle = '#1b1226'; x.fillText('АЯЛДАМА', 140 * 2, (H - 50) * 2); }
      if (theme === 'lair') { x.fillStyle = '#ffcc33'; x.fillText('ЖАДЫБЕК — ЛУЧШИЙ', 320 * 2, 20 * 2); }
    });

    // пол
    const FH = CFG.WORLD.H - GT;
    const [gc, gx] = mk(64, FH / 2);
    const fh = FH / 2;
    const r3 = U.seeded(theme.length * 77 + 1);
    if (theme === 'aul') {
      R(gx, '#c8a060', 0, 0, 64, fh); R(gx, '#6aa040', 0, 0, 64, 6); R(gx, '#5a9030', 0, 5, 64, 2);
      for (let i = 0; i < 40; i++) P(gx, r3() < 0.5 ? '#b08850' : '#d8b878', Math.floor(r3() * 64), 8 + Math.floor(r3() * (fh - 8)));
      for (let i = 0; i < 6; i++) { const a = Math.floor(r3() * 60), b = 10 + Math.floor(r3() * (fh - 12)); R(gx, '#6aa040', a, b, 1, 2); R(gx, '#6aa040', a + 2, b - 1, 1, 3); }
    } else if (theme === 'steppe') {
      R(gx, '#d8c070', 0, 0, 64, fh); R(gx, '#b8a050', 0, 0, 64, 3);
      for (let i = 0; i < 50; i++) P(gx, r3() < 0.5 ? '#c0a858' : '#e8d898', Math.floor(r3() * 64), Math.floor(r3() * fh));
      for (let i = 0; i < 5; i++) { const a = Math.floor(r3() * 58), b = 6 + Math.floor(r3() * (fh - 8)); line(gx, '#a89040', a, b, a + 5, b + 2, 1); }
    } else if (theme === 'bazar') {
      R(gx, '#7a7a82', 0, 0, 64, fh); R(gx, '#9a9aa2', 0, 0, 64, 4);
      for (let i = 0; i < 40; i++) P(gx, r3() < 0.5 ? '#6a6a72' : '#8a8a92', Math.floor(r3() * 64), 4 + Math.floor(r3() * (fh - 4)));
      line(gx, '#5a5a62', 10, 20, 22, 28, 1); line(gx, '#5a5a62', 40, 50, 50, 46, 1);
      R(gx, '#e8e8e8', 0, fh / 2, 10, 1); R(gx, '#e8e8e8', 32, fh / 2, 10, 1);
    } else if (theme === 'mine') {
      R(gx, '#2a2628', 0, 0, 64, fh); R(gx, '#4a3a30', 0, 0, 64, 4);
      for (let i = 0; i < 40; i++) P(gx, r3() < 0.5 ? '#1a1618' : '#3a3438', Math.floor(r3() * 64), 4 + Math.floor(r3() * (fh - 4)));
      for (const ry of [18, 46]) { R(gx, '#6a6a76', 0, ry, 64, 1); R(gx, '#6a6a76', 0, ry + 6, 64, 1); for (let k = 0; k < 64; k += 8) R(gx, '#5a4030', k, ry - 1, 3, 9); }
    } else if (theme === 'lair') {
      for (let yy = 0; yy < fh; yy += 8) for (let xx = 0; xx < 64; xx += 8) R(gx, ((xx + yy) / 8) % 2 ? '#f0e6c8' : '#d8b860', xx, yy, 8, 8);
      R(gx, '#a82a3a', 0, fh / 2 - 6, 64, 12); R(gx, '#ffcc33', 0, fh / 2 - 6, 64, 1); R(gx, '#ffcc33', 0, fh / 2 + 5, 64, 1);
    }
    upTex(scene, 'bg_ground_' + theme, gc);
  }
  function upTex(scene, key, c, after) {
    const [b, bx] = mk(c.width * S, c.height * S);
    bx.drawImage(c, 0, 0, c.width * S, c.height * S);
    if (after) after(bx);
    if (scene.textures.exists(key)) scene.textures.remove(key);
    scene.textures.addCanvas(key, b);
  }
  function mix(a, b, t) {
    const A = U.hex2rgb(a), B = U.hex2rgb(b);
    const c = A.map((v, i) => Math.round(v + (B[i] - v) * t));
    return '#' + ((1 << 24) + (c[0] << 16) + (c[1] << 8) + c[2]).toString(16).slice(1);
  }
  function cloud(x, cx, cy) { ell(x, '#ffffff', cx, cy, 14, 4); ell(x, '#ffffff', cx - 6, cy - 3, 7, 4); ell(x, '#ffffff', cx + 5, cy - 4, 6, 4); R(x, '#dceeff', cx - 14, cy + 2, 28, 2); }
  function mount(x, col, base, rnd, amp) {
    let h = base;
    for (let i = 0; i < 320; i++) { h += (rnd() - 0.5) * 3; h = U.clamp(h, base - amp, base + 10); R(x, col, i, Math.round(h), 1, 106 - Math.round(h)); R(x, sh(col, 1.25), i, Math.round(h), 1, 1); }
    // снег
  }
  function hills(x, col, base, rnd) { for (let i = 0; i < 320; i++) { const h = base + Math.round(Math.sin(i / 23) * 4 + Math.sin(i / 7) * 1.5); R(x, col, i, h, 1, 106 - h); } void rnd; }
  function panelka(x, bx, by, w, h) { R(x, '#b8b8c0', bx, by, w, h); R(x, '#9a9aa2', bx + w - 3, by, 3, h); for (let yy = by + 3; yy < by + h - 3; yy += 6) for (let xx = bx + 3; xx < bx + w - 4; xx += 6) R(x, Math.random() < 0.3 ? '#ffe8a0' : '#5a7a9a', xx, yy, 3, 3); }
  function pylon(x, bx, gy) { line(x, '#3a3a44', bx, gy, bx + 6, gy - 40, 1); line(x, '#3a3a44', bx + 12, gy, bx + 6, gy - 40, 1); R(x, '#3a3a44', bx - 2, gy - 34, 16, 1); R(x, '#3a3a44', bx, gy - 24, 12, 1); }
  function palace(x, bx, by) { R(x, '#e8c860', bx, by + 20, 70, 46); ell(x, '#ffcc33', bx + 35, by + 18, 18, 14); R(x, '#ffcc33', bx + 34, by - 4, 2, 10); for (let k = 0; k < 5; k++) R(x, '#c8a040', bx + 6 + k * 14, by + 30, 6, 30); ell(x, '#ffcc33', bx + 6, by + 18, 5, 6); ell(x, '#ffcc33', bx + 64, by + 18, 5, 6); }
  function yurt(x, bx, gy) { R(x, '#f2ead8', bx, gy - 26, 46, 26); ell(x, '#f2ead8', bx + 23, gy - 26, 24, 9); R(x, '#c83a3a', bx, gy - 18, 46, 2); for (let k = 0; k < 5; k++) R(x, '#2a5ac8', bx + 3 + k * 9, gy - 22, 3, 2); R(x, '#7a4a20', bx + 18, gy - 16, 10, 16); R(x, '#ffcc33', bx + 18, gy - 16, 10, 1); R(x, '#d8cfb8', bx + 40, gy - 26, 6, 26); }
  function house(x, bx, gy, roof) { R(x, '#f0ece0', bx, gy - 30, 46, 30); R(x, '#d8d0c0', bx + 40, gy - 30, 6, 30); for (let k = 0; k < 6; k++) R(x, roof, bx - 3 + k * 2, gy - 30 - k * 2, 52 - k * 4, 2); R(x, '#6ab0e0', bx + 6, gy - 22, 10, 9); R(x, '#2a8ad0', bx + 5, gy - 23, 12, 1); R(x, '#7a4a20', bx + 26, gy - 20, 10, 20); R(x, '#cfd6e0', bx + 38, gy - 44, 6, 5); P(x, '#888', bx + 40, gy - 40); }
  function fence(x, bx, gy, w) { R(x, '#a07a40', bx, gy - 10, w, 1); R(x, '#a07a40', bx, gy - 5, w, 1); for (let k = 0; k < w; k += 5) R(x, '#8a6a30', bx + k, gy - 13, 2, 13); }
  function poplar(x, bx, gy) { R(x, '#6a4a2a', bx + 3, gy - 16, 2, 16); ell(x, '#3a8a3a', bx + 4, gy - 40, 5, 26); ell(x, '#4aa04a', bx + 3, gy - 44, 3, 16); }
  function lada(x, bx, gy) { R(x, '#f0f0f0', bx, gy - 12, 30, 8); R(x, '#f0f0f0', bx + 7, gy - 19, 15, 7); R(x, '#6ab0e0', bx + 9, gy - 17, 5, 4); R(x, '#6ab0e0', bx + 16, gy - 17, 5, 4); wheel(x, bx + 6, gy - 3, 3, 0); wheel(x, bx + 24, gy - 3, 3, 0); R(x, '#ffe84a', bx + 28, gy - 10, 2, 2); }
  function hay(x, bx, gy) { ell(x, '#e8c850', bx, gy - 10, 14, 10); for (let k = 0; k < 5; k++) line(x, '#c8a030', bx - 10 + k * 5, gy - 16, bx - 8 + k * 5, gy - 4, 1); }
  function pole(x, bx, gy) { R(x, '#6a4a2a', bx, gy - 50, 2, 50); R(x, '#6a4a2a', bx - 5, gy - 48, 12, 1); }
  function busStop(x, bx, gy) { R(x, '#b8b8c0', bx, gy - 36, 48, 4); R(x, '#b8b8c0', bx + 2, gy - 32, 3, 32); R(x, '#b8b8c0', bx + 43, gy - 32, 3, 32); R(x, '#4a8ad0', bx + 6, gy - 32, 36, 22); for (let k = 0; k < 6; k++) R(x, ['#ffcc33', '#c83a3a', '#ffffff'][k % 3], bx + 8 + k * 6, gy - 28 + (k % 2) * 6, 4, 4); R(x, '#8a8a92', bx + 6, gy - 10, 36, 2); }
  function balbal(x, bx, gy) { R(x, '#9a9088', bx, gy - 22, 8, 22); R(x, '#b0a8a0', bx + 1, gy - 26, 6, 5); P(x, '#3a3230', bx + 2, gy - 24); P(x, '#3a3230', bx + 5, gy - 24); R(x, '#7a7068', bx + 2, gy - 14, 4, 1); }
  function tree(x, bx, gy) { R(x, '#5a3a1a', bx, gy - 20, 3, 20); line(x, '#5a3a1a', bx + 1, gy - 14, bx + 8, gy - 22, 1); ell(x, '#6a8a3a', bx + 2, gy - 26, 12, 7); }
  function tumble(x, bx, gy) { circ(x, '#a08a50', bx, gy - 6, 6); circ(x, 'rgba(0,0,0,0)', bx, gy - 6, 3); for (let k = 0; k < 6; k++) line(x, '#806a30', bx - 5, gy - 6 + k - 3, bx + 5, gy - 6 - k + 3, 1); }
  function stall(x, bx, gy, cols, i) {
    R(x, '#6a4a2a', bx + 2, gy - 50, 2, 50); R(x, '#6a4a2a', bx + 60, gy - 50, 2, 50);
    for (let k = 0; k < 8; k++) R(x, cols[k % 2], bx + k * 8, gy - 56, 8, 8);
    R(x, '#1b1226', bx, gy - 48, 64, 1);
    R(x, '#8a6a3a', bx + 4, gy - 20, 56, 4); R(x, '#6a4a2a', bx + 4, gy - 16, 56, 16);
    const goods = [['#e8322a', '#3c9c2c'], ['#ffffff', '#3a6'], ['#f4f0e0', '#e8e0c8'], ['#ff8a1a', '#ffcc33']][i % 4];
    for (let k = 0; k < 9; k++) circ(x, goods[k % 2], bx + 8 + k * 6, gy - 23, 2);
    R(x, '#f2ead8', bx + 4, gy - 66, 52, 9);
  }
  function conveyor(x, bx, gy) { line(x, '#3a3a44', bx, gy - 20, bx + 200, gy - 70, 3); for (let k = 0; k < 10; k++) R(x, '#1b1b1b', bx + k * 20, gy - 24 - k * 5, 6, 3); R(x, '#55555f', bx + 30, gy - 30, 2, 30); R(x, '#55555f', bx + 120, gy - 52, 2, 52); }
  function belaz(x, bx, gy) { R(x, '#e8b820', bx, gy - 30, 56, 18); R(x, '#b88a10', bx, gy - 30, 56, 3); R(x, '#5a5a66', bx + 44, gy - 42, 14, 12); R(x, '#9fd8f0', bx + 47, gy - 40, 8, 5); R(x, '#1e1e22', bx + 2, gy - 38, 40, 8); wheel(x, bx + 10, gy - 8, 8, 0); wheel(x, bx + 46, gy - 8, 8, 0); }
  function tower(x, bx, gy) { R(x, '#55555f', bx, gy - 80, 4, 80); R(x, '#55555f', bx + 20, gy - 80, 4, 80); for (let k = 0; k < 8; k++) line(x, '#55555f', bx, gy - k * 10, bx + 24, gy - k * 10 - 10, 1); R(x, '#c83a3a', bx - 2, gy - 84, 28, 4); circ(x, '#3a3a44', bx + 12, gy - 90, 8); }
  function column(x, bx, gy) { R(x, '#f0e0a0', bx, gy - 80, 12, 80); R(x, '#d8c070', bx + 9, gy - 80, 3, 80); R(x, '#ffcc33', bx - 2, gy - 84, 16, 4); R(x, '#ffcc33', bx - 2, gy - 4, 16, 4); }
  function goldRam(x, bx, gy) { R(x, '#a07a20', bx - 12, gy - 16, 36, 16); const [c, cx] = mk(40, 40); quadruped(cx, { body: '#ffcc33', head: '#e8b820', ear: '#c89a10', leg: '#c89a10', wool: true, w: 14, bh: 8, horns: '#fff0a0' }, {}); outline(cx, 40, 40, '#5a3a10'); x.drawImage(c, bx - 14, gy - 52); }
  function palm(x, bx, gy) { R(x, '#c8a040', bx - 5, gy - 10, 12, 10); R(x, '#7a5a2a', bx, gy - 40, 3, 30); for (let k = 0; k < 5; k++) line(x, '#3a8a3a', bx + 1, gy - 40, bx - 12 + k * 6, gy - 46 + Math.abs(k - 2) * 4, 2); }

  // ======================================================== СБОРКА
  function build(scene) {
    for (const cls in HEROES) for (const look of LOOKS[cls]) humanoidSheet(scene, `hero_${cls}_${look}`, { ...HEROES[cls], weapon: look });
    for (const k in ENEMY_H) if (!['ataman', 'rider', 'aksakal', 'bolat'].includes(k)) humanoidSheet(scene, 'en_' + k, ENEMY_H[k]);
    humanoidSheet(scene, 'npc_aksakal', ENEMY_H.aksakal);
    humanoidSheet(scene, 'npc_bolat', ENEMY_H.bolat);
    animalSheet(scene, 'en_goose', (x, p) => goose(x, p));
    animalSheet(scene, 'en_dog', (x, p) => quadruped(x, { body: '#a87a4a', belly: '#e8d8c0', head: '#a87a4a', ear: '#6a4a2a', leg: '#a87a4a', w: 13, bh: 6, tail: true, snout: 4 }, p));
    animalSheet(scene, 'en_jackal', (x, p) => quadruped(x, { body: '#c8a060', belly: '#e8d8b0', head: '#c8a060', ear: '#a07a40', leg: '#b08a50', w: 14, bh: 6, tail: true, pointy: true, snout: 5 }, p));
    animalSheet(scene, 'en_ram', (x, p) => quadruped(x, { body: '#f4f4f4', head: '#2a2a2a', ear: '#2a2a2a', leg: '#2a2a2a', wool: true, w: 14, bh: 8, horns: '#c8b890' }, p));
    genSheet(scene, 'en_goldram', 48, 64, (x, name, i) => {
      const pose = { ...QPOSES[name === 'down' ? 'hurt' : name], atk: name.startsWith('atk') };
      const [c, cx] = mk(40, 40);
      quadruped(cx, { body: '#ffcc33', head: '#e8b820', ear: '#c89a10', leg: '#c89a10', wool: true, w: 14, bh: 8, horns: '#fff0a0' }, pose);
      x.drawImage(c, 4, 24);
      const [c2, cx2] = mk(40, 40);
      humanoid(cx2, ENEMY_H.zhadybek, { crouch: 5, armF: pose.atk ? 'fwd' : 'up', armB: 'back', lf: 3, lb: -3 });
      x.drawImage(c2, 2, 3 + (pose.bob || 0));
      void i;
    });
    genSheet(scene, 'en_biker', 56, 40, bikeDraw(ENEMY_H.rider, false));
    genSheet(scene, 'en_ataman', 56, 40, bikeDraw(ENEMY_H.ataman, true));
    genSheet(scene, 'en_tractor', 72, 56, tractorDraw);
    genSheet(scene, 'en_minebot', 40, 40, robotDraw);
    genSheet(scene, 'en_drone', 40, 30, droneDraw);
    genSheet(scene, 'en_drillbot', 44, 40, drillDraw);
    genSheet(scene, 'en_cart', 38, 32, cartDraw);
    genSheet(scene, 'en_excavator', 100, 80, excavatorDraw);
    genSheet(scene, 'en_yurt', 90, 80, yurtDraw);
    projectiles(scene);
    dropTextures(scene);
    for (const t of ['aul', 'steppe', 'bazar', 'mine', 'lair']) bg(scene, t);
  }

  // Сопоставление типа врага с текстурой
  function enemyKey(type, form) {
    if (type === 'zhadybek') return ['en_zhadybek', 'en_yurt', 'en_goldram'][form || 0];
    return 'en_' + type;
  }
  function heroKey(cls, look) {
    const l = LOOKS[cls].includes(look) ? look : LOOKS[cls][0];
    return `hero_${cls}_${l}`;
  }
  return { build, enemyKey, heroKey, iconURL, portrait, S };
})();
