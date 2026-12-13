// DOM-интерфейс: меню, лобби, HUD, инвентарь (без паузы), катсцены, титры
const UI = (() => {
  const $ = (s) => document.querySelector(s);
  const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html !== undefined) e.innerHTML = html; return e; };
  const RC = (r) => CFG.RARITY[r].color;
  const SKILL_DESC = {
    archer: ['Быстрый, дальний бой, мало HP.', 'H — выстрел', 'J — Залп: веер стрел', 'K — Отскок назад + выстрел', 'L — Огне-ядовитая стрела насквозь', 'U — Дождь стрел по площади'],
    tank: ['Много HP и брони, медленный.', 'H — удар половником', 'J — Провокация: враги бьют его', 'K — Казан-щит: −70% урона, отражение, защищает рядом стоящих', 'L — Удар по площади с оглушением', 'U — Землетрясение аула + лечение команды'],
    sword: ['Ближний бой, высокий урон, комбо.', 'H — серия из 3 ударов', 'J — Рывок сквозь врагов', 'K — Вихрь клинков', 'L — Серия комбо из 7+ ударов', 'U — Гнев батыра: урон, скорость, вампиризм'],
  };
  let invOpen = false, invTab = 'gear';
  let hintT = 0;

  function show(id) { for (const s of ['#menu', '#lobby', '#pick', '#cut', '#credits']) $(s).classList.toggle('hidden', s !== id); }
  function hideScreens() { show(null); }

  // ------------------------------------------------------------ меню
  function menu(opts) {
    show('#menu');
    $('#name').value = localStorage.getItem('aul_name') || '';
    const save = opts.save;
    $('#btn-continue').classList.toggle('hidden', !save);
    if (save) $('#btn-continue').textContent = `Продолжить (уровень ${save.levelIdx + 1}, ${save.players.map((p) => p.name).join(', ')})`;
    $('#btn-create').onclick = () => opts.onCreate(getName());
    $('#btn-continue').onclick = () => opts.onContinue(getName());
    $('#btn-join').onclick = () => { const c = $('#code').value.trim().toUpperCase(); if (c.length === 4) opts.onJoin(getName(), c); else status('Код — 4 буквы'); };
    $('#code').onkeydown = (e) => { if (e.key === 'Enter') $('#btn-join').click(); };
  }
  function getName() {
    let n = $('#name').value.trim().slice(0, 14);
    if (!n) n = U.pick(['Ержан', 'Асхат', 'Нурик', 'Дамир', 'Бекзат', 'Санжар', 'Алмас', 'Ерлан', 'Арман', 'Айдос']);
    localStorage.setItem('aul_name', n);
    $('#name').value = n;
    return n;
  }
  function status(t) { $('#menu-status').textContent = t || ''; $('#lobby-status').textContent = t || ''; }

  // ------------------------------------------------------------ лобби
  let lobbyBuilt = false, onLobby = null;
  function lobby(st, me, isHost, link, handlers) {
    show('#lobby');
    onLobby = handlers;
    if (!lobbyBuilt) {
      lobbyBuilt = true;
      const cc = $('#classes');
      for (const cls of ['archer', 'tank', 'sword']) {
        const C = CFG.CLASSES[cls];
        const card = el('div', 'cls-card');
        card.dataset.cls = cls;
        const img = new Image(); img.src = Sprites.portrait(cls); img.className = 'cls-img';
        card.appendChild(img);
        card.appendChild(el('div', 'cls-name', `<b style="color:${C.color}">${C.name}</b> «${C.hero}»`));
        card.appendChild(el('div', 'cls-desc', SKILL_DESC[cls].map((s, i) => (i === 0 ? `<i>${s}</i>` : s)).join('<br>')));
        card.onclick = () => { Audio8.fx('click'); onLobby.pick(cls); };
        cc.appendChild(card);
      }
      $('#btn-ready').onclick = () => onLobby.ready();
      $('#btn-start').onclick = () => onLobby.start();
      $('#btn-copy').onclick = () => {
        navigator.clipboard.writeText($('#link').value).then(() => { $('#btn-copy').textContent = 'Скопировано!'; setTimeout(() => ($('#btn-copy').textContent = 'Копировать'), 1500); });
      };
    }
    $('#room-code').textContent = st.code || '----';
    $('#link').value = link;
    const list = $('#players');
    list.innerHTML = '';
    for (let i = 0; i < 3; i++) {
      const p = st.players[i];
      const row = el('div', 'pl-row' + (p && p.pid === me ? ' me' : ''));
      if (!p) row.innerHTML = '<span class="muted">Ждём пацана…</span>';
      else {
        const C = p.cls ? CFG.CLASSES[p.cls] : null;
        row.innerHTML = `<b>${U.esc(p.name)}</b>${p.host ? ' 👑' : ''} — ${C ? `<span style="color:${C.color}">${C.name}</span>` : '<span class="muted">выбирает класс</span>'}`
          + (p.level > 1 ? ` <span class="muted">ур.${p.level}</span>` : '')
          + `<span class="rd ${p.ready ? 'ok' : ''}">${!p.connected ? 'отключён' : p.ready ? 'ГОТОВ' : 'не готов'}</span>`;
      }
      list.appendChild(row);
    }
    const mine = st.players.find((p) => p.pid === me);
    document.querySelectorAll('.cls-card').forEach((c) => {
      c.classList.toggle('sel', mine && mine.cls === c.dataset.cls);
      const taken = st.players.filter((p) => p.cls === c.dataset.cls && p.pid !== me).map((p) => p.name);
      c.dataset.taken = taken.length ? 'Уже: ' + taken.join(', ') : '';
    });
    const locked = mine && mine.locked;
    document.querySelectorAll('.cls-card').forEach((c) => c.classList.toggle('locked', !!locked));
    $('#btn-ready').textContent = mine && mine.ready ? 'Не готов' : 'ГОТОВ!';
    $('#btn-ready').disabled = !mine || !mine.cls;
    const conn = st.players.filter((p) => p.connected);
    const allReady = conn.length > 0 && conn.every((p) => p.ready);
    $('#btn-start').classList.toggle('hidden', !isHost || st.inProgress);
    $('#btn-start').disabled = !allReady;
    $('#btn-start').textContent = conn.length < 3 ? `Начать без ожидания (${conn.length}/3)` : 'Начать!';
    $('#lobby-hint').textContent = st.inProgress ? 'Игра уже идёт — выберите класс и нажмите «Готов», чтобы влететь в бой.'
      : st.countdown ? `Старт через ${st.countdown}…` : 'Когда все трое нажмут «Готов» — игра стартует сама.';
  }

  function pick(slots, onPick) {
    show('#pick');
    const box = $('#pick-list');
    box.innerHTML = '';
    for (const s of slots) {
      const b = el('button', 'btn', `Вернуться как <b>${U.esc(s.name)}</b> (${s.cls ? CFG.CLASSES[s.cls].name : '?'}, ур. ${s.level})`);
      b.onclick = () => onPick(s.pid);
      box.appendChild(b);
    }
    if (slots.canNew) { const b = el('button', 'btn alt', 'Новый персонаж'); b.onclick = () => onPick(null); box.appendChild(b); }
  }

  // ------------------------------------------------------------ HUD
  function hud(v, me, inv, pid) {
    const H = $('#hud');
    if (!v || v.ph !== 'play') { H.classList.add('hidden'); $('#hint').classList.add('hidden'); hintT = 0; return; }
    H.classList.remove('hidden');
    // командные панели
    const team = $('#team');
    let html = '';
    for (const p of v.P) {
      const [ppid, , , , , , cls, hp, maxHp, fl, , , ult, level, name, allies] = p;
      const C = CFG.CLASSES[cls];
      const away = fl & PF.AWAY, down = fl & PF.DOWN;
      html += `<div class="tm ${ppid === pid ? 'me' : ''} ${away ? 'away' : ''}">
        <img src="${Sprites.portrait(cls)}"><div class="tm-b"><div class="tm-n" style="color:${C.color}">${U.esc(name)} <small>ур.${level}</small>${allies ? ' <span class="team-ic" title="Бауырлар бірге!">🤝</span>' : ''}</div>
        <div class="bar hp"><i style="width:${(100 * hp) / maxHp}%"></i><span>${down ? 'УПАЛ!' : away ? 'отключён' : hp + '/' + maxHp}</span></div>
        <div class="bar ult"><i style="width:${ult}%"></i></div></div></div>`;
    }
    team.innerHTML = html;
    // босс
    const bb = $('#bossbar');
    if (v.boss) {
      bb.classList.remove('hidden');
      bb.querySelector('.bn').textContent = v.boss[0] + (v.boss[3] > 1 ? `  — фаза ${v.boss[2] + 1}/${v.boss[3]}` : '');
      bb.querySelector('i').style.width = v.boss[1] / 10 + '%';
    } else bb.classList.add('hidden');
    // свои умения
    if (me) {
      const cls = inv ? inv.cls : null;
      const C = cls ? CFG.CLASSES[cls] : null;
      const keys = ['J', 'K', 'L'];
      let sk = '';
      if (C) {
        ['j', 'k', 'l'].forEach((k, i) => {
          const cd = me.cds[i], mx = me.cdMax[i];
          sk += `<div class="sk ${cd > 0 ? 'cd' : ''}"><b>${keys[i]}</b><span>${C.skills[k].name}</span>${cd > 0 ? `<em style="height:${(100 * cd) / mx}%"></em><u>${cd.toFixed(1)}</u>` : ''}</div>`;
        });
        sk += `<div class="sk ult ${me.ult >= 100 ? 'ready' : 'cd'}"><b>U</b><span>${C.skills.u.name}</span>${me.ult < 100 ? `<em style="height:${100 - me.ult}%"></em><u>${me.ult}%</u>` : ''}</div>`;
        sk += `<div class="sk dodge ${me.dodge > 0 ? 'cd' : ''}"><b>␣</b><span>Уклон</span></div>`;
      }
      $('#skills').innerHTML = sk;
      $('#xp i').style.width = (100 * me.xp) / me.xpNeed + '%';
      $('#xp span').textContent = `Уровень ${me.level}` + (me.level >= CFG.LEVELING.maxLevel ? ' (макс.)' : ` — ${me.xp}/${me.xpNeed} XP`) + (me.tp ? `  •  Очки талантов: ${me.tp} (I)` : '');
      const cb = $('#combo');
      if (me.combo >= 5) { cb.classList.remove('hidden'); cb.innerHTML = `КОМБО <b>×${me.combo}</b><br><small>+${Math.round((me.comboMult - 1) * 100)}% урона</small>`; }
      else cb.classList.add('hidden');
      $('#teamtag').classList.toggle('hidden', !me.allies);
      $('#teamtag').textContent = `Бауырлар бірге! +${Math.round(me.allies * CFG.TEAM.dmgPerAlly * 100)}% урона, +${Math.round(me.allies * CFG.TEAM.drPerAlly * 100)}% защиты`;
      $('#rage').classList.toggle('hidden', !me.rage);
      $('#rage').textContent = me.rage ? `ГНЕВ БАТЫРА ${me.rage.toFixed(1)}с` : '';
    }
    if (hintT > 0) { hintT -= 0.1; if (hintT <= 0) $('#hint').classList.add('hidden'); }
  }
  let bannerTO = null;
  function banner(text, sub, dur) {
    const b = $('#banner');
    b.innerHTML = (text ? `<div class="bt">${U.esc(text)}</div>` : '') + (sub ? `<div class="bs">${U.esc(sub)}</div>` : '');
    b.classList.remove('hidden');
    b.classList.remove('pop'); void b.offsetWidth; b.classList.add('pop');
    clearTimeout(bannerTO);
    bannerTO = setTimeout(() => b.classList.add('hidden'), (dur || 2.5) * 1000);
  }
  function hint(key) {
    const h = $('#hint');
    h.innerHTML = '💡 ' + U.esc(HINTS[key] || key);
    h.classList.remove('hidden');
    hintT = 12;
  }
  function conn(text) {
    const c = $('#connmsg');
    if (!text) { c.classList.add('hidden'); return; }
    c.innerHTML = text; c.classList.remove('hidden');
  }

  // ------------------------------------------------------------ предметы
  function itemTitle(it) { return `<div class="it-name" style="color:${RC(it.rarity)}">${U.esc(it.name)}</div><div class="it-sub">${CFG.RARITY[it.rarity].name} • ${Loot.SLOT_NAMES[it.slot]} • ур. предмета ${it.ilvl}</div>`; }
  function itemBody(it) {
    let h = '';
    if (it.w) {
      const T = CFG.DMG_TYPES[it.w.type];
      h += `<div class="it-base">Урон <b>${it.w.min}–${it.w.max}</b> <span style="color:${T.color}">${T.name}</span><br>Скорость ${it.w.speed}/с • Дальность ${it.w.range}<br>Крит ${Math.round(it.w.crit * 100)}% ×${it.w.critMult.toFixed(1)}<br><small>Урон в сек: ${Loot.weaponDps(it.w).toFixed(1)}</small></div>`;
    }
    if (it.armor) h += `<div class="it-base">Броня <b>${it.armor}</b></div>`;
    if (it.aff.length) h += '<div class="it-aff">' + it.aff.map(([k, v]) => '• ' + Loot.affixText(k, v)).join('<br>') + '</div>';
    if (it.spec.length) h += '<div class="it-spec">' + it.spec.map((s) => '★ ' + CFG.SPECIALS[s].desc).join('<br>') + '</div>';
    if (it.rarity === 5) h += `<div class="it-spec" style="color:${RC(5)}">«Аульская легенда»: +${CFG.MYTHIC_BONUS * 100}% ко всем статам</div>`;
    h += `<div class="it-pow">Сила предмета: ${it.power}</div>`;
    return h;
  }
  function cmpHTML(it, eq, max = 8) {
    if (!eq) return '<div class="cmp up">▲ Слот пуст — сразу лучше!</div>';
    if (eq.id === it.id) return '<div class="cmp muted">Надето</div>';
    const c = Loot.compare(it, eq);
    const pct = eq.power ? Math.round((c.powerDiff / eq.power) * 100) : 100;
    let h = `<div class="cmp ${c.powerDiff >= 0 ? 'up' : 'dn'}">${c.powerDiff >= 0 ? '▲' : '▼'} ${pct >= 0 ? '+' : ''}${pct}% силы против «${U.esc(eq.name)}»</div>`;
    h += '<div class="cmp-l">' + c.lines.slice(0, max).map((l) => `<span class="${l.d > 0 ? 'up' : 'dn'}">${l.d > 0 ? '▲' : '▼'} ${l.k} ${l.d > 0 ? '+' : ''}${l.d}</span>`).join('') + '</div>';
    return h;
  }

  // ------------------------------------------------------------ тосты лута
  function lootToast(it, inv, full) {
    const box = $('#toasts');
    const eq = inv && inv.equip ? inv.equip[it.slot] : null;
    const t = el('div', 'toast r' + it.rarity);
    t.style.borderColor = RC(it.rarity);
    t.innerHTML = `<img src="${Sprites.iconURL(it)}">` + `<div>${itemTitle(it)}${full ? '<div class="cmp dn">Сумка полна — предмет оставлен</div>' : cmpHTML(it, eq && eq.id !== it.id ? eq : null, 4)}${!full && eq && eq.id !== it.id ? '<div class="it-sub">E — надеть • I — инвентарь</div>' : ''}</div>`;
    box.prepend(t);
    while (box.children.length > 4) box.lastChild.remove();
    setTimeout(() => { t.classList.add('fade'); setTimeout(() => t.remove(), 600); }, it.rarity >= 4 ? 6500 : 4200);
  }

  // ------------------------------------------------------------ инвентарь
  let invData = null, onAction = null;
  function setInv(inv, action) { invData = inv; onAction = action; if (invOpen) renderInv(); }
  function toggleInv() { invOpen = !invOpen; $('#inv').classList.toggle('hidden', !invOpen); $('#toasts').classList.toggle('shift', invOpen); if (invOpen) renderInv(); Audio8.fx('blip'); }
  function renderInv() {
    const box = $('#inv-body');
    if (!invData) { box.innerHTML = 'Загрузка…'; return; }
    const inv = invData;
    document.querySelectorAll('#inv .tab').forEach((t) => t.classList.toggle('on', t.dataset.tab === invTab));
    if (invTab === 'gear') {
      const s = inv.stats;
      let h = '<div class="inv-cols"><div class="eq">';
      for (const slot of ['weapon', 'helmet', 'armor', 'amulet', 'ring']) {
        const it = inv.equip[slot];
        h += `<div class="slot ${it ? '' : 'empty'}" data-eq="${slot}" ${it ? `style="border-color:${RC(it.rarity)}"` : ''}>${it ? `<img src="${Sprites.iconURL(it)}">` : ''}<span>${Loot.SLOT_NAMES[slot]}</span></div>`;
      }
      h += `</div><div class="stats"><b>${CFG.CLASSES[inv.cls].name}, уровень ${inv.level}</b><br>
        Сила ${s.str} • Ловкость ${s.dex} • Выносл. ${s.vit}<br>HP ${s.maxHp} • Броня ${s.armor}<br>
        Урон в сек ≈ <b>${s.dps}</b> (статы ×${s.statMult.toFixed(2)})<br>
        Крит ${Math.round(s.crit * 100)}% ×${s.critMult.toFixed(2)} • Скор. атаки ×${s.atkSpeed.toFixed(2)}<br>
        +Урон ${Math.round(s.dmgPct * 100)}% • Вампиризм ${Math.round(s.lifesteal * 100)}%<br>
        Перезарядка −${Math.round(s.cdr * 100)}% • Сопротивл. ${Math.round(s.resAll * 100)}% • Пробитие ${s.armorPen}<br>
        Стихии: <span style="color:#ff8a2a">${s.flat.fire}</span> / <span style="color:#7fd8ff">${s.flat.ice}</span> / <span style="color:#7dff5a">${s.flat.poison}</span> / <span style="color:#ffe84a">${s.flat.elec}</span>
        ${s.specials.length ? '<div class="it-spec">' + s.specials.map((x) => '★ ' + CFG.SPECIALS[x].desc).join('<br>') + '</div>' : ''}</div></div>`;
      h += `<div class="bag-h">Сумка ${inv.bag.length}/${CFG.DROP.bagSize} <small>ЛКМ — надеть, ПКМ — выбросить</small></div><div class="bag">`;
      for (const it of inv.bag) {
        const eq = inv.equip[it.slot];
        const better = !eq || it.power > eq.power;
        h += `<div class="slot" data-id="${it.id}" style="border-color:${RC(it.rarity)}"><img src="${Sprites.iconURL(it)}">${better ? '<i class="up">▲</i>' : '<i class="dn">▼</i>'}</div>`;
      }
      for (let i = inv.bag.length; i < CFG.DROP.bagSize; i++) h += '<div class="slot empty"></div>';
      h += '</div>';
      box.innerHTML = h;
      box.querySelectorAll('.slot[data-id]').forEach((s) => {
        const it = inv.bag.find((x) => x.id === s.dataset.id);
        s.onmouseenter = (e) => tip(e, it, inv.equip[it.slot]);
        s.onmousemove = moveTip;
        s.onmouseleave = hideTip;
        s.onclick = () => { hideTip(); onAction({ a: 'equip', id: it.id }); };
        s.oncontextmenu = (e) => { e.preventDefault(); hideTip(); onAction({ a: 'drop', id: it.id }); };
      });
      box.querySelectorAll('.slot[data-eq]').forEach((s) => {
        const it = inv.equip[s.dataset.eq];
        if (!it) return;
        s.onmouseenter = (e) => tip(e, it, null, true);
        s.onmousemove = moveTip;
        s.onmouseleave = hideTip;
      });
    } else {
      const T = CFG.TALENTS[inv.cls];
      const spent = Object.values(inv.talents).reduce((a, b) => a + b, 0);
      let h = `<div class="tal-h">Свободных очков: <b>${inv.tp}</b> • Вложено: ${spent}. Ряд 2 — после 3 очков, ряд 3 — после 6.</div><div class="tal">`;
      for (const tier of [1, 2, 3]) {
        h += `<div class="tal-row"><span class="tier">${tier}</span>`;
        for (const t of T.filter((x) => x.tier === tier)) {
          const r = inv.talents[t.id] || 0;
          const need = tier === 1 ? 0 : tier === 2 ? 3 : 6;
          const can = inv.tp > 0 && spent >= need && r < t.max;
          h += `<div class="tl ${can ? 'can' : ''} ${spent < need ? 'lock' : ''}" data-t="${t.id}"><b>${t.name}</b> <span>${r}/${t.max}</span><br><small>${t.desc}</small></div>`;
        }
        h += '</div>';
      }
      h += '</div>';
      box.innerHTML = h;
      box.querySelectorAll('.tl.can').forEach((d) => (d.onclick = () => onAction({ a: 'talent', id: d.dataset.t })));
    }
  }
  function tip(e, it, eq, equipped) {
    const t = $('#tip');
    t.innerHTML = itemTitle(it) + itemBody(it) + (equipped ? '<div class="cmp muted">Надето</div>' : cmpHTML(it, eq));
    t.style.borderColor = RC(it.rarity);
    t.classList.remove('hidden');
    moveTip(e);
  }
  function moveTip(e) {
    const t = $('#tip');
    const x = Math.min(window.innerWidth - t.offsetWidth - 10, e.clientX + 16);
    const y = Math.min(window.innerHeight - t.offsetHeight - 10, e.clientY + 10);
    t.style.left = x + 'px'; t.style.top = y + 'px';
  }
  function hideTip() { $('#tip').classList.add('hidden'); }

  // ------------------------------------------------------------ катсцены
  function cutscene(cs) {
    if (!cs) { $('#cut').classList.add('hidden'); return; }
    $('#cut').classList.remove('hidden');
    const [line, i, n, votes, total, myVote] = cs;
    const sp = SPEAKERS[line[0]] || SPEAKERS.narrator;
    const img = $('#cut-img');
    const src = Sprites.portrait(sp.face);
    img.style.visibility = src ? 'visible' : 'hidden';
    if (src) img.src = src;
    $('#cut-name').textContent = sp.name;
    $('#cut-name').style.color = sp.face && CFG.CLASSES[sp.face] ? CFG.CLASSES[sp.face].color : '#ffe08a';
    const tEl = $('#cut-text');
    if (tEl.dataset.key !== i + line[1]) { tEl.dataset.key = i + line[1]; tEl.textContent = line[1]; tEl.classList.remove('type'); void tEl.offsetWidth; tEl.classList.add('type'); }
    $('#cut-foot').textContent = `${i + 1}/${n}  •  ПРОБЕЛ/Enter — дальше  •  Esc — пропустить (${votes}/${total})${myVote ? ' — вы проголосовали' : ''}`;
    $('#cut').classList.toggle('narr', !sp.face);
  }

  // ------------------------------------------------------------ титры
  function credits(data, onAgain) {
    show('#credits');
    const box = $('#cr-stats');
    const best = (k) => Math.max(...data.map((p) => p[k]));
    let h = '<table><tr><th></th>' + data.map((p) => `<th style="color:${CFG.CLASSES[p.cls].color}">${U.esc(p.name)}<br><small>${CFG.CLASSES[p.cls].name}, ур.${p.level}</small></th>`).join('') + '</tr>';
    const rows = [['Урон', 'dmg', (v) => U.fmt(v)], ['Убийства', 'kills', (v) => v], ['Макс. комбо', 'maxCombo', (v) => v], ['Поднял друзей', 'revives', (v) => v], ['Падений', 'downs', (v) => v], ['Получено урона', 'taken', (v) => U.fmt(v)]];
    for (const [label, k, f] of rows) h += `<tr><td>${label}</td>` + data.map((p) => `<td class="${p[k] === best(k) && k !== 'downs' && k !== 'taken' ? 'top' : ''}">${f(p[k])}</td>`).join('') + '</tr>';
    h += '<tr><td>Лучший лут</td>' + data.map((p) => `<td>${p.best ? `<span style="color:${RC(p.best.rarity)}">${U.esc(p.best.name)}</span>` : '—'}</td>`).join('') + '</tr></table>';
    const mvp = data.slice().sort((a, b) => b.dmg - a.dmg)[0];
    h += mvp ? `<p class="mvp">Главный батыр аула: <b>${U.esc(mvp.name)}</b>!</p>` : '';
    box.innerHTML = h;
    $('#btn-again').onclick = onAgain;
  }

  function init(handlers) {
    document.querySelectorAll('#inv .tab').forEach((t) => (t.onclick = () => { invTab = t.dataset.tab; renderInv(); }));
    $('#inv-close').onclick = toggleInv;
    $('#btn-mute').onclick = () => { const m = Audio8.toggleMute(); $('#btn-mute').textContent = m ? '🔇' : '🔊'; };
    $('#cut').onclick = () => handlers.next();
    $('#btn-skip').onclick = (e) => { e.stopPropagation(); handlers.skip(); };
  }
  return { init, menu, lobby, pick, hud, banner, hint, conn, lootToast, setInv, toggleInv, cutscene, credits, status, hideScreens, show, get invOpen() { return invOpen; } };
})();
