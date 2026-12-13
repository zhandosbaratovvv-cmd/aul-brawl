// Расчёт характеристик и урона. Формула подробно описана в начале js/config.js
const Combat = (() => {
  const TYPES = ['phys', 'fire', 'ice', 'poison', 'elec'];

  function talentRank(p, id) { return (p.talents && p.talents[id]) || 0; }
  function talentVal(p, id) {
    const t = CFG.TALENTS[p.cls].find((x) => x.id === id);
    return t ? t.per * talentRank(p, id) : 0;
  }

  // Пересчёт производных характеристик игрока
  function derive(p) {
    const C = CFG.CLASSES[p.cls];
    const L = CFG.LEVELING;
    const aff = {};
    const specials = new Set();
    let itemArmor = 0;
    let mythics = 0;
    for (const slot in p.equip) {
      const it = p.equip[slot];
      if (!it) continue;
      if (it.armor) itemArmor += it.armor;
      for (const [k, v] of it.aff) aff[k] = (aff[k] || 0) + v;
      for (const s of it.spec) specials.add(s);
      if (it.rarity === 5) mythics++;
    }
    const sm = 1 + mythics * CFG.MYTHIC_BONUS;
    const st = {};
    for (const s of ['str', 'dex', 'vit']) st[s] = Math.round((C.stats[s] + C.perLevel[s] * (p.level - 1) + (aff[s] || 0)) * sm);
    const tv = (stat) => {
      let v = 0;
      for (const t of CFG.TALENTS[p.cls]) if (t.stat === stat) v += t.per * talentRank(p, t.id);
      return v;
    };
    const w = (p.equip.weapon && p.equip.weapon.w) || { min: 2, max: 4, speed: 2, range: 40, crit: 0.05, critMult: 1.5, type: 'phys', look: 'none' };
    const d = {
      ...st,
      maxHp: Math.round((C.hp + p.level * L.hpPerLevel + st.vit * L.hpPerVit + (aff.hp || 0)) * (1 + tv('hpPct')) * sm),
      armor: Math.round((C.armor + itemArmor + (aff.armor || 0)) * (1 + tv('armorPct'))),
      w,
      critChance: Math.min(0.9, w.crit + st.dex * L.critPerDex + (aff.critChance || 0) / 100 + tv('critChance')),
      critMult: w.critMult + (aff.critMult || 0) / 100,
      atkSpeed: 1 + (aff.atkSpeed || 0) / 100 + tv('atkSpeed'),
      dmgPct: (aff.dmgPct || 0) / 100 + tv('dmgPct'),
      lifesteal: (aff.lifesteal || 0) / 100 + tv('lifesteal'),
      stunChance: (aff.stunChance || 0) / 100,
      bossDmg: (aff.bossDmg || 0) / 100 + (specials.has('bossSlayer') ? 0.6 : 0),
      flat: { fire: aff.fireFlat || 0, ice: aff.iceFlat || 0, poison: aff.poisonFlat || 0, elec: aff.elecFlat || 0 },
      armorPen: aff.armorPen || 0,
      cdr: Math.min(0.6, (aff.cdr || 0) / 100 + (specials.has('cdr25') ? 0.25 : 0)),
      moveSpeed: 1 + Math.min(0.4, (aff.moveSpeed || 0) / 100),
      ultGain: 1 + (aff.ultGain || 0) / 100 + (specials.has('ultCharge') ? 0.5 : 0),
      resAll: Math.min(0.6, (aff.resAll || 0) / 100),
      reflect: tv('reflect') + (specials.has('reflect') ? CFG.SPECIALS.reflect.reflect : 0),
      dotPct: tv('dotPct'),
      specials,
      statMult: 1,
    };
    d.statMult = 1 + st.str * C.scaling.str + st.dex * C.scaling.dex + st.vit * C.scaling.vit;
    p.d = d;
    if (p.hp > d.maxHp) p.hp = d.maxHp;
    return d;
  }

  function armorReduce(armor, pen, penPct, attackerLevel) {
    const eff = Math.max(0, armor * (1 - (penPct || 0)) - (pen || 0));
    return eff / (eff + CFG.ARMOR.K * (1 + CFG.ARMOR.perLevel * attackerLevel));
  }

  /*
   * Игрок бьёт врага.
   * p — игрок (с p.d), e — враг, mult — множитель умения
   * o: { flat:{fire:..} доп. урон, type — сменить тип основной части, noCrit, extraMult, ignoreArmor }
   */
  function playerHit(p, e, mult, o = {}) {
    const d = p.d;
    const w = d.w;
    const parts = { phys: 0, fire: 0, ice: 0, poison: 0, elec: 0 };
    const roll = U.rand(w.min, w.max);
    parts[o.type || w.type] += roll;
    for (const t in d.flat) parts[t] += d.flat[t];
    if (o.flat) for (const t in o.flat) parts[t] += o.flat[t];
    const isBossy = e.tier === 'boss' || e.tier === 'miniboss' || (e.elite && d.specials.has('bossSlayer'));
    let M = d.statMult * mult * (1 + d.dmgPct + (isBossy ? d.bossDmg : 0));
    M *= p.comboMult || 1;
    M *= p.teamMult || 1;
    M *= p.buffMult || 1;
    if (o.extraMult) M *= o.extraMult;
    if (d.specials.has('shatter') && e.st && e.st.slowT > 0) M *= 1.4;
    let crit = false;
    if (!o.noCrit && Math.random() < d.critChance) crit = true;
    let total = 0;
    let best = 'phys', bestV = -1;
    for (const t of TYPES) {
      if (!parts[t]) continue;
      let v = parts[t] * M;
      if (crit) v *= d.critMult;
      v *= 1 - U.clamp((e.res && e.res[t]) || 0, -1, 0.9);
      if (t === 'phys' && !o.ignoreArmor) v *= 1 - armorReduce(e.armor, d.armorPen, o.penPct, p.level);
      parts[t] = v;
      total += v;
      if (v > bestV) { bestV = v; best = t; }
    }
    total *= 1 - Math.min(CFG.DR_CAP, e.dr || 0);
    return { total: Math.max(1, Math.round(total)), parts, crit, type: best };
  }

  // Враг бьёт игрока
  function enemyHit(e, p, mult, type = 'phys') {
    let v = e.dmg * mult * U.rand(0.9, 1.1);
    v *= 1 - p.d.resAll * (type === 'phys' ? 0.5 : 1);
    if (type === 'phys') v *= 1 - armorReduce(p.d.armor, 0, 0, e.ml);
    v *= 1 - Math.min(CFG.DR_CAP, p.dr || 0);
    return Math.max(1, Math.round(v));
  }

  function comboMult(n) {
    const C = CFG.COMBO;
    return 1 + Math.min(C.maxBonus, Math.floor(n / C.stepHits) * C.stepBonus);
  }

  return { derive, playerHit, enemyHit, comboMult, talentRank, talentVal, armorReduce, TYPES };
})();
