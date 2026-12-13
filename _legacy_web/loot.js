// Генерация лута: базы, названия (префикс + база + суффикс), аффиксы, особые свойства
const Loot = (() => {
  // g: род для согласования прилагательных (m, f, n, p)
  const WEAPONS = {
    archer: [
      { n: 'Лук', g: 'm', min: 6, max: 11, speed: 2.2, range: 420, crit: 0.08, critMult: 1.8, look: 'bow' },
      { n: 'Лук из оглобли', g: 'm', min: 9, max: 15, speed: 1.75, range: 450, crit: 0.08, critMult: 1.9, look: 'bow' },
      { n: 'Рогатка', g: 'f', min: 4, max: 8, speed: 3.1, range: 330, crit: 0.10, critMult: 1.7, look: 'sling' },
      { n: 'Самострел', g: 'm', min: 10, max: 16, speed: 1.5, range: 480, crit: 0.15, critMult: 2.1, look: 'xbow' },
    ],
    tank: [
      { n: 'Половник', g: 'm', min: 7, max: 12, speed: 1.6, range: 50, crit: 0.05, critMult: 1.6, look: 'ladle' },
      { n: 'Кетмень', g: 'm', min: 10, max: 16, speed: 1.25, range: 56, crit: 0.06, critMult: 1.7, look: 'hoe' },
      { n: 'Совхозная лопата', g: 'f', min: 9, max: 14, speed: 1.4, range: 58, crit: 0.05, critMult: 1.7, look: 'shovel' },
      { n: 'Кувалда', g: 'f', min: 13, max: 21, speed: 1.0, range: 52, crit: 0.07, critMult: 1.9, look: 'hammer' },
    ],
    sword: [
      { n: 'Меч', g: 'm', min: 9, max: 14, speed: 2.4, range: 56, crit: 0.10, critMult: 2.0, look: 'sword' },
      { n: 'Сабля', g: 'f', min: 8, max: 13, speed: 2.7, range: 54, crit: 0.11, critMult: 1.9, look: 'saber' },
      { n: 'Камча', g: 'f', min: 6, max: 11, speed: 3.0, range: 74, crit: 0.12, critMult: 1.9, look: 'whip' },
      { n: 'Шампур', g: 'm', min: 6, max: 10, speed: 3.3, range: 58, crit: 0.16, critMult: 2.2, look: 'skewer' },
      { n: 'Кылыш', g: 'm', min: 12, max: 18, speed: 1.9, range: 60, crit: 0.10, critMult: 2.0, look: 'sword' },
    ],
  };
  const ARMORS = [
    { n: 'Шапан', g: 'm', a: 1.0 }, { n: 'Тулуп', g: 'm', a: 1.15 }, { n: 'Броня из казана', g: 'f', a: 1.35 },
    { n: 'Спортивка «Абибас»', g: 'f', a: 0.85 }, { n: 'Ватник', g: 'm', a: 1.1 }, { n: 'Жилетка', g: 'f', a: 0.9 },
  ];
  const HELMETS = [
    { n: 'Тюбетейка', g: 'f', a: 0.8 }, { n: 'Малахай', g: 'm', a: 1.1 }, { n: 'Кепка-аэродром', g: 'f', a: 0.75 },
    { n: 'Каска шахтёра', g: 'f', a: 1.3 }, { n: 'Калпак', g: 'm', a: 0.95 }, { n: 'Шапка-ушанка', g: 'f', a: 1.05 },
  ];
  const AMULETS = [
    { n: 'Тумар', g: 'm' }, { n: 'Бусы из курта', g: 'p' }, { n: 'Ключи от «Жигулей»', g: 'p' }, { n: 'Медаль за бешбармак', g: 'f' },
  ];
  const RINGS = [
    { n: 'Перстень', g: 'm' }, { n: 'Кольцо от банки кумыса', g: 'n' }, { n: 'Печатка', g: 'f' }, { n: 'Колечко', g: 'n' },
  ];
  const CLASS_ARMOR = { archer: 0.7, tank: 1.45, sword: 1.0 };

  // Прилагательные по родам [м, ж, ср, мн]
  const ADJ = (s) => { const b = s.slice(0, -2); const e = s.slice(-2); // «Ржавый» → основа
    if (e === 'ий' && /[кгх]ий$/.test(s)) return [s, b + 'ая', b + 'ое', b + 'ие'];
    if (e === 'ий') return [s, b + 'яя', b + 'ее', b + 'ие'];
    if (e === 'ой') return [s, b + 'ая', b + 'ое', /[кгхжшщч]$/.test(b) ? b + 'ие' : b + 'ые'];
    return [s, b + 'ая', b + 'ое', b + 'ые']; };
  const PREFIX = [
    ['Ржавый', 'Пыльный', 'Китайский', 'Базарный', 'Кривой', 'Потёртый'],
    ['Дедовский', 'Свадебный', 'Совхозный', 'Степной', 'Модный', 'Кумысный', 'Блатной'],
    ['Боевой', 'Аульский', 'Счастливый', 'Отцовский', 'Начищенный'],
    ['Батырский', 'Ханский', 'Золотой', 'Непобедимый', 'Небесный'],
  ];
  const ELEM_PREFIX = { fire: 'Огненный', ice: 'Ледяной', poison: 'Ядовитый', elec: 'Электрический' };
  const SUFFIX = [
    'деда Жумабека', 'с базара', 'тёщи', 'из Экибастуза', 'последнего барана', 'бабушки Айгерим',
    'аульского акима', 'Великой Степи', 'дяди Серика', 'с той самой свадьбы', 'из райцентра',
    'чемпиона по кокпару', 'из девяностых', 'соседа Ерлана', 'победителя айтыса', 'вечного студента',
  ];
  // Уникальные легендарки: фиксированное название + свойство
  const UNIQUES = [
    { n: 'Камча деда Жумабека', cls: 'sword', slot: 'weapon', base: 'Камча', spec: 'chain' },
    { n: 'Меч Батыра с базара', cls: 'sword', slot: 'weapon', base: 'Меч', spec: 'doubleHit' },
    { n: 'Лук из оглобли прадеда', cls: 'archer', slot: 'weapon', base: 'Лук из оглобли', spec: 'explode5' },
    { n: 'Самострел «Кайрат-2000»', cls: 'archer', slot: 'weapon', base: 'Самострел', spec: 'critBurn' },
    { n: 'Половник тёти Бибигуль', cls: 'tank', slot: 'weapon', base: 'Половник', spec: 'killHeal' },
    { n: 'Кувалда бригадира', cls: 'tank', slot: 'weapon', base: 'Кувалда', spec: 'wave' },
    { n: 'Броня из казана', slot: 'armor', base: 'Броня из казана', spec: 'reflect' },
    { n: 'Тюбетейка аксакала', slot: 'helmet', base: 'Тюбетейка', spec: 'cdr25' },
    { n: 'Тумар от сглаза', slot: 'amulet', base: 'Тумар', spec: 'lastStand' },
    { n: 'Кольцо от банки кумыса', slot: 'ring', base: 'Кольцо от банки кумыса', spec: 'kumys' },
    { n: 'Бусы из курта бабушки', slot: 'amulet', base: 'Бусы из курта', spec: 'ramSummon' },
    { n: 'Малахай бурана', slot: 'helmet', base: 'Малахай', spec: 'frostNova' },
  ];
  const SPEC_ALL = Object.keys(CFG.SPECIALS);
  const SPEC_NOT = { archer: ['wave'], tank: [], sword: [] };

  const SLOT_BASES = { armor: ARMORS, helmet: HELMETS, amulet: AMULETS, ring: RINGS };
  const SLOT_NAMES = { weapon: 'Оружие', armor: 'Броня', helmet: 'Шлем', amulet: 'Амулет', ring: 'Кольцо' };

  let idc = 1;
  const gi = (g) => ({ m: 0, f: 1, n: 2, p: 3 }[g]);

  function affixValue(key, ilvl, rmult) {
    const A = CFG.AFFIXES[key];
    let v = U.rand(A.v[0], A.v[1]) * (0.85 + rmult * 0.3);
    if (key.endsWith('Flat')) v *= Math.pow(CFG.ITEM.ilvlGrowth, ilvl - 1) * rmult;
    else v *= 1 + A.s * (ilvl - 1);
    if (A.max) v = Math.min(v, A.max);
    return A.int ? Math.max(1, Math.round(v)) : Math.round(v * 10) / 10;
  }

  function make(slot, cls, rarity, ilvl, opts = {}) {
    const R = CFG.RARITY[rarity];
    const item = { id: 'i' + (idc++) + '_' + Math.floor(Math.random() * 1e4), slot, cls, rarity, ilvl, aff: [], spec: [] };
    let base;
    let unique = null;
    if (rarity >= 4 && !opts.noUnique && Math.random() < 0.45) {
      const pool = UNIQUES.filter((u) => u.slot === slot && (!u.cls || u.cls === cls));
      if (pool.length) unique = U.pick(pool);
    }
    if (slot === 'weapon') {
      const list = WEAPONS[cls];
      base = unique ? list.find((b) => b.n === unique.base) || U.pick(list) : U.pick(list);
      const g = Math.pow(CFG.ITEM.ilvlGrowth, ilvl - 1) * R.mult;
      let type = 'phys';
      if (rarity >= 2 && Math.random() < CFG.DROP.elementChance) type = U.pick(['fire', 'ice', 'poison', 'elec']);
      item.w = {
        min: Math.max(1, Math.round(base.min * g * U.rand(0.92, 1.08))),
        max: 0, speed: base.speed, range: base.range, crit: base.crit, critMult: base.critMult, type, look: base.look,
      };
      item.w.max = Math.max(item.w.min + 1, Math.round(base.max * g * U.rand(0.92, 1.08)));
    } else {
      const list = SLOT_BASES[slot];
      base = unique ? list.find((b) => b.n === unique.base) || U.pick(list) : U.pick(list);
      if (slot === 'armor' || slot === 'helmet') {
        const k = slot === 'armor' ? 1 : 0.55;
        item.armor = Math.round((6 + CFG.ITEM.armorPerIlvl * ilvl) * k * base.a * CLASS_ARMOR[cls] * R.mult);
      }
    }
    // Аффиксы
    const pool = Object.keys(CFG.AFFIXES).filter((k) => CFG.AFFIXES[k].slots.includes(slot));
    const nAff = Math.min(R.affixes, pool.length);
    const used = new Set();
    // на оружии почти всегда +урон — «сильные шмотки на урон»
    if (slot === 'weapon' && rarity >= 1) { used.add('dmgPct'); item.aff.push(['dmgPct', affixValue('dmgPct', ilvl, R.mult)]); }
    while (item.aff.length < nAff) {
      const k = U.pick(pool);
      if (used.has(k)) continue;
      used.add(k);
      item.aff.push([k, affixValue(k, ilvl, R.mult)]);
    }
    // Особые свойства
    if (rarity >= 4) {
      const nSpec = rarity === 5 ? 2 : 1;
      if (unique) item.spec.push(unique.spec);
      const sp = SPEC_ALL.filter((s) => !SPEC_NOT[cls].includes(s) && !item.spec.includes(s));
      while (item.spec.length < nSpec) { const s = U.pick(sp); if (!item.spec.includes(s)) item.spec.push(s); }
    }
    // Имя
    if (unique) item.name = unique.n;
    else {
      const forms = (w) => ADJ(w)[gi(base.g)];
      let pre = '';
      if (item.w && item.w.type !== 'phys') pre = forms(ELEM_PREFIX[item.w.type]);
      else if (Math.random() < 0.8) pre = forms(U.pick(PREFIX[Math.min(3, Math.floor(rarity * 0.75))]));
      let name = (pre ? pre + ' ' + base.n.charAt(0).toLowerCase() + base.n.slice(1) : base.n);
      if (rarity >= 2 || Math.random() < 0.35) name += ' ' + U.pick(SUFFIX);
      item.name = name;
    }
    if (rarity === 5) item.name = CFG.RARITY[5].title + ': ' + item.name;
    item.power = power(item);
    return item;
  }

  function starter(cls) {
    const w = make('weapon', cls, 0, 1, { noUnique: true });
    const list = WEAPONS[cls];
    const b = list[0];
    w.w = { min: b.min, max: b.max, speed: b.speed, range: b.range, crit: b.crit, critMult: b.critMult, type: 'phys', look: b.look };
    w.aff = [];
    w.name = { archer: 'Дедушкин лук', tank: 'Мамин половник', sword: 'Палка-махалка' }[cls];
    w.power = power(w);
    const a = make('armor', cls, 0, 1, { noUnique: true });
    a.aff = []; a.name = 'Старая спортивка'; a.power = power(a);
    return { weapon: w, armor: a };
  }

  // Вес аффиксов для «силы предмета»
  const PW = { dmgPct: 2.5, critChance: 3, critMult: 1, atkSpeed: 2.5, lifesteal: 4, stunChance: 1.5, bossDmg: 0.8,
    fireFlat: 3, iceFlat: 3, poisonFlat: 3, elecFlat: 3, armorPen: 1.5, str: 2.5, dex: 2.5, vit: 2.5, hp: 0.35, armor: 1.2,
    cdr: 3, moveSpeed: 2, ultGain: 1, resAll: 2 };
  function weaponDps(w) { return ((w.min + w.max) / 2) * w.speed * (1 + w.crit * (w.critMult - 1)); }
  function power(it) {
    let p = 0;
    if (it.w) p += weaponDps(it.w) * 2.2;
    if (it.armor) p += it.armor * 1.4;
    for (const [k, v] of it.aff) p += v * (PW[k] || 1);
    p += it.spec.length * 60;
    if (it.rarity === 5) p *= 1.1;
    return Math.round(p);
  }

  // Строки статов предмета для сравнения
  function statLines(it) {
    const m = {};
    if (it.w) {
      m['Урон в сек.'] = Math.round(weaponDps(it.w) * 10) / 10;
      m['Урон'] = (it.w.min + it.w.max) / 2;
      m['Скорость атаки'] = it.w.speed;
      m['Шанс крита %'] = Math.round(it.w.crit * 100);
    }
    if (it.armor) m['Броня'] = it.armor;
    for (const [k, v] of it.aff) {
      const label = CFG.AFFIXES[k].name.replace('{v}', '').replace(/^[+−]\s*%?\s*/, '').trim();
      m[label] = (m[label] || 0) + v;
    }
    return m;
  }
  function compare(it, eq) {
    const a = statLines(it), b = eq ? statLines(eq) : {};
    const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
    const out = [];
    for (const k of keys) {
      const d = Math.round(((a[k] || 0) - (b[k] || 0)) * 10) / 10;
      if (d !== 0) out.push({ k, d });
    }
    const pd = it.power - (eq ? eq.power : 0);
    return { lines: out, powerDiff: pd };
  }
  function affixText(k, v) { return CFG.AFFIXES[k].name.replace('{v}', v); }

  // Бросок дропа для игрока
  function roll(tier, ilvl, cls) {
    const D = CFG.DROP[tier];
    if (!D || Math.random() > D.chance) return [];
    const n = U.randi(D.count[0], D.count[1]);
    const out = [];
    for (let i = 0; i < n; i++) {
      let r = Math.max(D.minRarity, U.weighted(D.weights));
      if (i === 0 && D.guaranteedLegendary) r = Math.max(4, r);
      const slot = i === 0 && tier === 'boss' ? 'weapon' : U.weightedKey(CFG.DROP.slotWeights);
      out.push(make(slot, cls, r, Math.max(1, ilvl + D.ilvlBonus + U.randi(-1, 1))));
    }
    return out;
  }

  return { make, roll, starter, power, compare, statLines, affixText, weaponDps, SLOT_NAMES };
})();
