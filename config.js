/* =====================================================================
 *  АУЛ-БРАВЛ: Пацаны против Жадыбека — КОНФИГ БАЛАНСА
 *  Все цифры игры здесь. Меняйте смело, перезагрузите страницу.
 * =====================================================================
 *
 *  ФОРМУЛА РАСЧЁТА УРОНА (игрок → враг), см. js/combat.js
 *  ---------------------------------------------------------------
 *  1. Бросок оружия:      roll = случайное(weapon.min .. weapon.max)
 *  2. Части по типам:     parts[weapon.type] = roll
 *                         parts[t] += flat[t]       (аффиксы «+N огненного урона» и т.п.)
 *  3. Множитель статов:   statMult = 1 + Σ stat_i * CLASSES[cls].scaling[stat_i]
 *                         (Сила/Ловкость/Выносливость, зависит от класса)
 *  4. Общий множитель:    M = statMult * skill.mult
 *                             * (1 + dmgPct + [bossDmg, если босс/мини-босс] + talentDmg)
 *                             * comboMult            (серия ударов без получения урона)
 *                             * teamMult             (союзники рядом)
 *                             * buffMult             (ульта, «последний рубеж» и т.п.)
 *  5. Каждая часть:       part_t *= M * (1 + typePct[t])
 *  6. Крит:               если rand < critChance → всё *= critMult
 *  7. Сопротивления:      part_t *= (1 - resist[t])          resist ∈ [-1 .. 0.9]
 *  8. Броня (физика):     effArmor = max(0, armor * (1 - penPct) - armorPen)
 *                         reduce   = effArmor / (effArmor + ARMOR.K * (1 + ARMOR.perLevel * attackerLevel))
 *                         part_phys *= (1 - reduce)
 *  9. Цель:               total *= (1 - targetDR)   (щит танка, бонус команды и т.д., кап DR_CAP)
 *  Итог округляется, минимум 1.
 *
 *  Враг → игрок: тот же порядок, roll = enemy.dmg * skill, броня игрока по формуле п.8,
 *  сопротивления игрока = resAll, затем DR (щит/команда/таланты).
 *
 *  Эффекты типов:  огонь — горение (DoT), лёд — замедление, яд — сильный DoT,
 *                  электричество — цепь по нескольким целям, физика — пробивается бронёй.
 * ===================================================================== */

const CFG = {
  VERSION: 'aul-1.0',

  // ---------- Сеть ----------
  NET: {
    peerPrefix: 'aulbrawl-v1-',     // префикс ID комнаты на сервере PeerJS
    snapshotHz: 20,                 // сколько раз в секунду хост шлёт состояние
    inputHz: 30,                    // сколько раз в секунду клиент шлёт ввод
    interpDelay: 90,                // мс задержки интерполяции на клиенте
    timeoutMs: 6000,                // через сколько мс без пакетов игрок «отвалился»
    // Запасной сервер Socket.io (Render/Railway). Пусто = отключено.
    // Можно задать и в ссылке: ?server=https://my-aul.onrender.com
    socketServer: '',
    maxPlayers: 3,
  },

  // ---------- Мир ----------
  WORLD: {
    W: 640, H: 360,         // размер экрана в пикселях
    groundTop: 212,         // экранная Y дальней кромки «пола»
    depth: 128,             // глубина «пола» (2.5D)
    gravity: 1400,
    depthTol: 20,           // допуск по глубине для попадания
    playerScale: { 1: 1.0, 2: 1.45, 3: 1.9 },   // HP врагов от числа игроков
  },

  // ---------- Броня ----------
  ARMOR: { K: 60, perLevel: 0.12 },
  DR_CAP: 0.85,

  // ---------- Командная механика ----------
  TEAM: {
    radius: 170,            // «рядом» — в пикселях
    dmgPerAlly: 0.10,       // +10% урона за каждого союзника рядом
    drPerAlly: 0.08,        // +8% снижения урона за каждого союзника рядом
  },
  REVIVE: {
    radius: 56,             // встать рядом с упавшим
    time: 2.2,              // секунд подъёма (2 союзника — вдвое быстрее)
    hpFrac: 0.45,           // с каким HP поднимается
    bleedout: 22,           // через сколько секунд встанет сам
    selfHpFrac: 0.25,
    wipeRestartDelay: 3.5,
  },

  // ---------- Комбо ----------
  COMBO: {
    window: 3.0,            // сек. без попаданий — комбо сброшено
    stepHits: 5,            // каждые 5 ударов…
    stepBonus: 0.05,        // …+5% урона
    maxBonus: 0.60,         // максимум +60%
  },

  // ---------- Ульта ----------
  ULT: {
    perEnemyHpPct: 0.075,   // урон = 100% HP обычного врага даёт 7.5% шкалы
    bossFactor: 0.25,       // по боссам копится медленнее (их HP огромное, считаем от 1/4)
    hitMin: 0.25,           // минимум за попадание
  },

  // ---------- Уровни персонажа ----------
  LEVELING: {
    maxLevel: 15,
    xpNeed: (L) => Math.round(120 * L * (1 + 0.2 * L)),
    hpPerLevel: 12,
    hpPerVit: 9,
    critPerDex: 0.0015,     // +0.15% крит за ловкость
    talentPointsPerLevel: 1,
  },

  // ---------- Рост силы монстров ----------
  MONSTER: {
    hpMult: 3.0,            // общий множитель HP обычных врагов
    countMult: 1.6,         // множитель числа врагов в волнах
    hpGrowth: 1.29,         // HP *= hpGrowth^(уровень-1)
    dmgMult: 2.0,           // общий множитель урона врагов
    dmgGrowth: 1.19,
    armorGrowth: 1.10,
    xpGrowth: 0.25,         // XP *= 1 + xpGrowth*(уровень-1)
    eliteChance: 0.10,
    elite: { hp: 3.5, dmg: 1.45, scale: 1.25, xp: 3 },
    maxAttackers: 4,
    bossHpMult: 10,        // общий множитель HP боссов        // сколько врагов одновременно лезут бить (остальные кружат)
  },

  // ---------- Классы ----------
  CLASSES: {
    archer: {
      name: 'Лучник', hero: 'Мерген', color: '#5fd35f',
      hp: 90, speed: 158, armor: 6,
      stats: { str: 5, dex: 12, vit: 6 }, perLevel: { str: 1, dex: 3, vit: 1 },
      scaling: { str: 0.004, dex: 0.016, vit: 0 },
      skills: {
        j: { name: 'Залп', cd: 6, mult: 0.75, arrows: 5, spread: 120 },
        k: { name: 'Отскок', cd: 5, dist: 165, iframes: 0.45, shotMult: 1.2 },
        l: { name: 'Огне-ядовитая стрела', cd: 8, mult: 2.0, fireFlatMult: 0.6, poisonMult: 0.7 },
        u: { name: 'Дождь стрел', dur: 3.6, radius: 120, tick: 0.2, mult: 0.55 },
      },
    },
    tank: {
      name: 'Танк', hero: 'Палуан', color: '#5fa8ff',
      hp: 175, speed: 112, armor: 32,
      stats: { str: 10, dex: 4, vit: 12 }, perLevel: { str: 2, dex: 0, vit: 3 },
      scaling: { str: 0.011, dex: 0, vit: 0.005 },
      skills: {
        j: { name: 'Провокация', cd: 11, radius: 260, dur: 5, dr: 0.35 },
        k: { name: 'Казан-щит', cd: 13, dur: 4.5, dr: 0.7, reflect: 0.3, allyRadius: 130, allyDr: 0.3 },
        l: { name: 'Удар по площади', cd: 7, mult: 2.3, radius: 115, stun: 1.2 },
        u: { name: 'Землетрясение аула', slams: 3, mult: 2.6, radius: 230, stun: 2.2, heal: 0.25 },
      },
    },
    sword: {
      name: 'Мечник', hero: 'Батыр', color: '#ff6060',
      hp: 120, speed: 136, armor: 16,
      stats: { str: 12, dex: 7, vit: 8 }, perLevel: { str: 3, dex: 1, vit: 1 },
      scaling: { str: 0.014, dex: 0.005, vit: 0 },
      skills: {
        j: { name: 'Рывок', cd: 5, mult: 1.7, dist: 185, iframes: 0.3 },
        k: { name: 'Вихрь клинков', cd: 9, dur: 1.6, radius: 85, tick: 0.18, mult: 0.55 },
        l: { name: 'Серия комбо', cd: 8, hits: 7, mult: 0.6, finisher: 2.2 },
        u: { name: 'Гнев батыра', dur: 7, dmg: 0.8, atkSpeed: 0.5, lifesteal: 0.1, waveMult: 0.8 },
      },
    },
  },

  // ---------- Таланты (простое дерево): tier 2 — после 3 очков, tier 3 — после 6 ----------
  TALENTS: {
    archer: [
      { id: 'eye', tier: 1, max: 3, name: 'Зоркий глаз', desc: '+4% шанс крита', stat: 'critChance', per: 0.04 },
      { id: 'hands', tier: 1, max: 3, name: 'Быстрые руки', desc: '+8% скорость атаки', stat: 'atkSpeed', per: 0.08 },
      { id: 'volley', tier: 2, max: 3, name: 'Широкий залп', desc: '+2 стрелы в залпе', skill: 'volleyArrows', per: 2 },
      { id: 'trap', tier: 2, max: 3, name: 'Подарочек', desc: 'Отскок оставляет капкан (взрыв 120% за ранг)', skill: 'trap', per: 1.2 },
      { id: 'venom', tier: 3, max: 3, name: 'Яд степной гадюки', desc: '+35% урона ядом и огнём', stat: 'dotPct', per: 0.35 },
      { id: 'rain', tier: 3, max: 3, name: 'Ливень', desc: 'Ульта: +25% урона и +0.6 сек', skill: 'ultBoost', per: 0.25 },
    ],
    tank: [
      { id: 'thick', tier: 1, max: 3, name: 'Толстокожий', desc: '+8% макс. HP', stat: 'hpPct', per: 0.08 },
      { id: 'kazan', tier: 1, max: 3, name: 'Чугунный казан', desc: '+15% брони', stat: 'armorPct', per: 0.15 },
      { id: 'voice', tier: 2, max: 3, name: 'Голос с минарета', desc: 'Провокация: союзники рядом получают +10% снижения урона', skill: 'tauntAlly', per: 0.10 },
      { id: 'spikes', tier: 2, max: 3, name: 'Шипы на тулупе', desc: 'Отражение 8% урона', stat: 'reflect', per: 0.08 },
      { id: 'quake', tier: 3, max: 3, name: 'Тяжёлая поступь', desc: 'Удар по площади +25% урона и +0.3 сек оглушения', skill: 'slamBoost', per: 0.25 },
      { id: 'wall', tier: 3, max: 3, name: 'Стена аула', desc: 'Ульта лечит команду ещё на 10%', skill: 'ultHeal', per: 0.10 },
    ],
    sword: [
      { id: 'steel', tier: 1, max: 3, name: 'Острая сталь', desc: '+7% урона', stat: 'dmgPct', per: 0.07 },
      { id: 'blood', tier: 1, max: 3, name: 'Кровопийца', desc: '+2% вампиризма', stat: 'lifesteal', per: 0.02 },
      { id: 'dash', tier: 2, max: 3, name: 'Конский рывок', desc: 'Рывок: +30% урона и −0.7 сек перезарядки', skill: 'dashBoost', per: 0.3 },
      { id: 'spin', tier: 2, max: 3, name: 'Карусель', desc: 'Вихрь: +0.4 сек', skill: 'spinBoost', per: 0.4 },
      { id: 'flurry', tier: 3, max: 3, name: 'Ещё разок!', desc: 'Серия: +2 удара', skill: 'flurryHits', per: 2 },
      { id: 'rage', tier: 3, max: 3, name: 'Батырский гнев', desc: 'Ульта: +2 сек', skill: 'ultTime', per: 2 },
    ],
  },

  // ---------- Базовые атаки ----------
  BASIC: {
    archer: { arrowSpeed: 720 },
    tank: { steps: [1.0, 1.5], knockStep: 1 },
    sword: { steps: [1.0, 1.1, 1.7], knockStep: 2 },
  },
  DODGE: { dist: 120, time: 0.32, iframes: 0.32, cd: 0.7 },

  // ---------- Типы урона ----------
  DMG_TYPES: {
    phys:   { name: 'Физ.',   color: '#ffffff' },
    fire:   { name: 'Огонь',  color: '#ff8a2a' },
    ice:    { name: 'Лёд',    color: '#7fd8ff' },
    poison: { name: 'Яд',     color: '#7dff5a' },
    elec:   { name: 'Молния', color: '#ffe84a' },
  },
  STATUS: {
    burn:   { chance: 0.5, dpsFrac: 0.30, dur: 3 },
    poison: { chance: 1.0, dpsFrac: 0.45, dur: 4 },
    slow:   { chance: 1.0, amount: 0.35, dur: 2 },
    chain:  { chance: 0.35, targets: 2, frac: 0.5, range: 160 },
    stunDur: 0.8,
  },

  // ---------- Лут ----------
  RARITY: [
    { id: 'common',    name: 'Обычный',        color: '#b0b0b0', affixes: 1, mult: 1.00 },
    { id: 'good',      name: 'Хороший',        color: '#4ade4a', affixes: 2, mult: 1.15 },
    { id: 'rare',      name: 'Редкий',         color: '#4a9dff', affixes: 3, mult: 1.32 },
    { id: 'epic',      name: 'Эпический',      color: '#b45aff', affixes: 4, mult: 1.55 },
    { id: 'legendary', name: 'Легендарный',    color: '#ff9a1a', affixes: 5, mult: 1.85 },
    { id: 'mythic',    name: 'Мифический',     color: '#ff2a3a', affixes: 6, mult: 2.25, title: 'Аульская легенда' },
  ],
  // Веса редкостей (обычн, хорош, редк, эпик, лега, миф) по силе моба. Специально щедро!
  DROP: {
    normal:   { chance: 0.32, count: [1, 1], weights: [30, 26, 20, 15, 7, 2],  minRarity: 0, ilvlBonus: 0 },
    elite:    { chance: 1.00, count: [1, 2], weights: [0, 15, 30, 32, 18, 5],  minRarity: 1, ilvlBonus: 1 },
    miniboss: { chance: 1.00, count: [3, 3], weights: [0, 0, 25, 40, 27, 8],   minRarity: 2, ilvlBonus: 2 },
    boss:     { chance: 1.00, count: [3, 4], weights: [0, 0, 10, 40, 38, 12],  minRarity: 3, ilvlBonus: 3, guaranteedLegendary: true },
    slotWeights: { weapon: 36, armor: 16, helmet: 16, amulet: 16, ring: 16 },
    bagSize: 24,
    pickupRadius: 34,
    elementChance: 0.30,   // шанс стихийного оружия (от Редкого и выше)
  },
  ITEM: {
    ilvlGrowth: 1.125,     // урон оружия *= ilvlGrowth^(ilvl-1)
    armorPerIlvl: 3.2,     // броня брони/шлема
  },

  // Аффиксы: v = [min, max] на ilvl 1, s = рост за ilvl (линейно, доля), int = округлять
  AFFIXES: {
    dmgPct:     { name: '+{v}% урона',              v: [5, 12],   s: 0.06, pct: true, slots: ['weapon', 'amulet', 'ring', 'helmet'] },
    critChance: { name: '+{v}% шанс крита',         v: [2, 5],    s: 0.03, pct: true, slots: ['weapon', 'ring', 'amulet', 'helmet'] },
    critMult:   { name: '+{v}% крит. урона',        v: [10, 25],  s: 0.05, pct: true, slots: ['weapon', 'amulet', 'ring'] },
    atkSpeed:   { name: '+{v}% скорость атаки',     v: [4, 9],    s: 0.03, pct: true, slots: ['weapon', 'ring', 'amulet'] },
    lifesteal:  { name: '+{v}% вампиризм',          v: [1, 3],    s: 0.03, pct: true, slots: ['weapon', 'ring', 'amulet'] },
    stunChance: { name: '+{v}% шанс оглушить',      v: [3, 7],    s: 0.02, pct: true, slots: ['weapon', 'helmet'] },
    bossDmg:    { name: '+{v}% урона по боссам',    v: [10, 22],  s: 0.05, pct: true, slots: ['weapon', 'amulet', 'helmet'] },
    fireFlat:   { name: '+{v} огненного урона',     v: [1, 3],    s: 0.16, int: true, slots: ['weapon', 'ring', 'amulet'] },
    iceFlat:    { name: '+{v} ледяного урона',      v: [1, 3],    s: 0.16, int: true, slots: ['weapon', 'ring', 'amulet'] },
    poisonFlat: { name: '+{v} урона ядом',          v: [1, 3],    s: 0.16, int: true, slots: ['weapon', 'ring', 'amulet'] },
    elecFlat:   { name: '+{v} урона молнией',       v: [1, 3],    s: 0.16, int: true, slots: ['weapon', 'ring', 'amulet'] },
    armorPen:   { name: '+{v} пробития брони',      v: [3, 8],    s: 0.14, int: true, slots: ['weapon', 'ring'] },
    str:        { name: '+{v} Силы',                v: [2, 5],    s: 0.12, int: true, slots: ['weapon', 'armor', 'helmet', 'amulet', 'ring'] },
    dex:        { name: '+{v} Ловкости',            v: [2, 5],    s: 0.12, int: true, slots: ['weapon', 'armor', 'helmet', 'amulet', 'ring'] },
    vit:        { name: '+{v} Выносливости',        v: [2, 5],    s: 0.12, int: true, slots: ['armor', 'helmet', 'amulet', 'ring'] },
    hp:         { name: '+{v} HP',                  v: [10, 25],  s: 0.15, int: true, slots: ['armor', 'helmet', 'amulet'] },
    armor:      { name: '+{v} брони',               v: [4, 10],   s: 0.14, int: true, slots: ['armor', 'helmet', 'ring'] },
    cdr:        { name: '−{v}% перезарядки',        v: [3, 7],    s: 0.02, pct: true, max: 30, slots: ['helmet', 'amulet', 'ring'] },
    moveSpeed:  { name: '+{v}% скорость бега',      v: [3, 7],    s: 0.01, pct: true, max: 25, slots: ['armor', 'ring'] },
    ultGain:    { name: '+{v}% заряд ульты',        v: [6, 14],   s: 0.03, pct: true, slots: ['amulet', 'helmet', 'weapon'] },
    resAll:     { name: '+{v}% ко всем сопротивл.', v: [3, 7],    s: 0.02, pct: true, max: 40, slots: ['armor', 'helmet', 'amulet'] },
  },

  // Особые свойства легендарок/мификов — меняют геймплей (логика в world.js)
  SPECIALS: {
    explode5:   { desc: 'Каждая 5-я атака взрывается (огонь, 120%)' },
    reflect:    { desc: 'Отражает 30% полученного урона атакующему', reflect: 0.3 },
    critBurn:   { desc: 'Криты поджигают врага' },
    killHeal:   { desc: 'Убийство лечит 6% HP' },
    chain:      { desc: '25% шанс: молния бьёт ещё 3 врагов' },
    fireTrail:  { desc: 'Рывки и уклоны оставляют огненный след' },
    ultCharge:  { desc: 'Ульта копится на 50% быстрее' },
    cdr25:      { desc: 'Перезарядка умений −25%' },
    ramSummon:  { desc: 'Каждый 12-й удар призывает барана-камикадзе' },
    wave:       { desc: 'Базовые атаки пускают ударную волну' },
    lastStand:  { desc: 'При HP < 35%: +60% урона и +15% вампиризма' },
    shatter:    { desc: 'Замедленные враги получают +40% урона' },
    frostNova:  { desc: 'Получая урон, 15% шанс заморозить врагов вокруг' },
    bossSlayer: { desc: '+60% урона по боссам и элиткам' },
    doubleHit:  { desc: '20% шанс ударить дважды' },
    kumys:      { desc: 'Каждые 10 сек. глоток кумыса: +8% HP' },
  },
  MYTHIC_BONUS: 0.10,      // «Аульская легенда»: +10% ко всем статам

  // ---------- Враги ----------
  // tier: normal | elite | miniboss | boss.  res: сопротивления (−0.5 = уязвим, 0.9 = почти иммунитет)
  ENEMIES: {
    goose:     { name: 'Злой гусь',          hp: 26,  dmg: 5,  armor: 0,  speed: 150, range: 34, atkCd: 1.1, xp: 6,  ai: 'melee',   res: { fire: -0.3 } },
    gopnik:    { name: 'Гопник с семечками', hp: 55,  dmg: 8,  armor: 5,  speed: 95,  range: 44, atkCd: 1.4, xp: 10, ai: 'melee',   res: {} },
    dog:       { name: 'Пёс Актос',          hp: 40,  dmg: 7,  armor: 0,  speed: 175, range: 36, atkCd: 1.0, xp: 8,  ai: 'melee',   res: { poison: -0.2 } },
    jackal:    { name: 'Шакал',              hp: 48,  dmg: 8,  armor: 2,  speed: 185, range: 36, atkCd: 0.9, xp: 9,  ai: 'melee',   res: { fire: -0.4 } },
    bandit:    { name: 'Разбойник',          hp: 75,  dmg: 10, armor: 10, speed: 100, range: 48, atkCd: 1.3, xp: 12, ai: 'melee',   res: { phys: 0.1 } },
    slinger:   { name: 'Пращник',            hp: 50,  dmg: 9,  armor: 4,  speed: 100, range: 260, atkCd: 2.2, xp: 11, ai: 'ranged', proj: 'rock',  res: {} },
    biker:     { name: 'Байкер на «Урале»',  hp: 90,  dmg: 14, armor: 18, speed: 330, range: 40, atkCd: 2.5, xp: 15, ai: 'charger', res: { elec: -0.3, poison: 0.3 } },
    swindler:  { name: 'Наперсточник',       hp: 70,  dmg: 10, armor: 8,  speed: 115, range: 44, atkCd: 1.1, xp: 12, ai: 'melee',   res: { ice: -0.2 } },
    tomato:    { name: 'Торговец помидорами',hp: 60,  dmg: 9,  armor: 6,  speed: 95,  range: 250, atkCd: 1.9, xp: 12, ai: 'ranged', proj: 'tomato', res: {} },
    runner:    { name: 'Сумочник',           hp: 45,  dmg: 8,  armor: 0,  speed: 200, range: 36, atkCd: 0.8, xp: 10, ai: 'melee',   res: {} },
    guard:     { name: 'Охранник базара',    hp: 140, dmg: 14, armor: 30, speed: 85,  range: 50, atkCd: 1.6, xp: 20, ai: 'melee',   res: { phys: 0.15, fire: 0.2 } },
    minebot:   { name: 'Робот-шахтёр КЗ-3000',hp: 110, dmg: 13, armor: 35, speed: 90,  range: 48, atkCd: 1.4, xp: 16, ai: 'melee',  res: { elec: -0.5, poison: 0.9, fire: 0.2 } },
    drone:     { name: 'Дрон-комар',         hp: 55,  dmg: 9,  armor: 10, speed: 140, range: 240, atkCd: 1.8, xp: 13, ai: 'ranged', proj: 'laser', fly: true, res: { elec: -0.5, poison: 0.9 } },
    drillbot:  { name: 'Бур-бот',            hp: 100, dmg: 16, armor: 30, speed: 300, range: 40, atkCd: 2.4, xp: 16, ai: 'charger', res: { elec: -0.4, poison: 0.9 } },
    cart:      { name: 'Вагонетка',          hp: 1,   dmg: 18, armor: 0,  speed: 260, range: 30, atkCd: 9,   xp: 0,  ai: 'hazard', invuln: true, res: {} },
    bodyguard: { name: 'Телохранитель',      hp: 150, dmg: 16, armor: 34, speed: 105, range: 50, atkCd: 1.3, xp: 20, ai: 'melee',   res: { phys: 0.1, ice: 0.2 } },
    prman:     { name: 'Пиарщик с селфи-палкой', hp: 70, dmg: 10, armor: 8, speed: 110, range: 230, atkCd: 2.4, xp: 14, ai: 'ranged', proj: 'flash', res: { elec: 0.3 } },
    lawyer:    { name: 'Юрист с портфелем',  hp: 80,  dmg: 11, armor: 12, speed: 100, range: 240, atkCd: 2.0, xp: 14, ai: 'ranged', proj: 'case', res: { poison: -0.3 } },
    ram:       { name: 'Баран',              hp: 30,  dmg: 0,  armor: 0,  speed: 120, range: 30, atkCd: 9,   xp: 0,  ai: 'sheep', invuln: true, res: {} },
  },

  // Боссы: hp на «уровне монстра 1», дальше растёт формулой MONSTER
  BOSSES: {
    tractor:   { name: 'Бригадир Болат на «Беларусе»', tier: 'boss', hp: 1100, dmg: 13, armor: 25, speed: 95,  res: { poison: 0.5, elec: -0.2 }, scale: 1.0 },
    apai:      { name: 'Апай с тапком',               tier: 'miniboss', hp: 1400, dmg: 14, armor: 15, speed: 140, res: { fire: 0.2 }, scale: 1.35 },
    ataman:    { name: 'Атаман Жолбарыс на «Урале»',  tier: 'boss', hp: 1600, dmg: 15, armor: 25, speed: 130, res: { elec: -0.2 }, scale: 1.25 },
    bazarking: { name: 'Тұрсынбай, Король Контрафакта', tier: 'boss', hp: 1800, dmg: 15, armor: 30, speed: 105, res: { ice: -0.2 }, scale: 1.45 },
    excavator: { name: 'Шагающий экскаватор ЭШ-Жан',  tier: 'boss', hp: 1350, dmg: 16, armor: 45, speed: 70,  res: { elec: -0.4, poison: 0.9, fire: 0.3 }, scale: 1.0 },
    zhadybek:  { name: 'Жадыбек Миллиардерович',      tier: 'boss', hp: 1500, dmg: 16, armor: 35, speed: 120, res: { phys: 0.1 }, scale: 1.35 },
  },
};
