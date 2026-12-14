#!/usr/bin/env python3
"""Расчёт баланса: DPS оружия против здоровья врагов и боссов по биомам → docs/BALANCE.md.

Модель (повторяет формулы игры):
  урон удара = dmg[idx] × мощность предмета (уровень, качество) × (1 + 0.15 × лучший цвет)
  крит = ×2 (оружие с критом «finisher» критует финальным ударом серии; остальные условия
  считаем выполненными в 35% ударов — средняя игра);
  ближний бой: время серии = Σ(замах + удар + восстановление) по ударам архетипа;
  дальний бой: время выстрела = натяжение + восстановление.
Прогрессия героини к биому N (1..7): предметы уровня N качества «+», лучший цвет 2N−1,
здоровье 100 + 8·(Күш+Айла) + 18·Төзім при распределении тұмаров 50/25/25.
Доля времени атаки: обычные враги 50%, боссы 30%.
Цели: обычный враг — 0,8–3,5 с стандартным оружием, босс — 40–110 с, обычный враг
убивает героиню за 6–14 ударов, босс — за 5–10.
"""
import json, re, statistics, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = lambda n: json.load(open(ROOT / "data" / n, encoding="utf-8"))
W, E, B, BI = D("weapons.json"), D("enemies.json"), D("bosses.json"), D("biomes.json")

src = (ROOT / "src/autoload/game.gd").read_text(encoding="utf-8")
BIOME_HP = [float(x) for x in re.search(r"const BIOME_HP := \[(.*?)\]", src).group(1).split(",")]
BIOME_DMG = [float(x) for x in re.search(r"const BIOME_DMG := \[(.*?)\]", src).group(1).split(",")]

comb = (ROOT / "src/game/combat.gd").read_text(encoding="utf-8")
ARCH = {}
for m in re.finditer(r'"(\w+)": \{"chain": [\d.]+, "hits": \[(.*?)\]\},?\n(?=\t"|\})', comb, re.S):
    hits = re.findall(r'"w": ([\d.]+), "a": ([\d.]+), "r": ([\d.]+)', m.group(2))
    ARCH[m.group(1)] = [sum(map(float, h)) for h in hits]
RANGED = {m.group(1): float(m.group(2)) + float(m.group(3))
          for m in re.finditer(r'"(\w+)": \{"draw": ([\d.]+), "rec": ([\d.]+)', comb)}
# у щита — удар краем (как дубина) и парирование; оценка как у «club» с половинным уроном
SHIELD_CYCLE = 0.55


def power(tier, q=1):
    return (1.0 + 0.3 * (tier - 1)) * [1.0, 1.15, 1.3, 1.5][q]


def stat_best(n):
    return 2 * n - 1


def hero_hp(n):
    t = 3 * (n - 1)              # тұмаров к началу биома
    k, a, tt = t * 0.5, t * 0.25, t * 0.25
    return 100 + 8 * (k + a) + 18 * tt


# крит по статусу, который оружие накладывает само, срабатывает почти всегда
SELF_CRIT = {("poison", "poisoned"), ("burn", "burning"), ("root", "rooted"), ("stun", "stunned"),
             ("slow_freeze", "frozen")}
HALF_SELF = {("stun_finisher", "stunned"), ("hot_finisher", "burning")}
MULTI = {"spirits": 3.0, "spread3": 2.0, "chain": 1.5}


def crit_factor(w):
    crit, eff = w.get("crit", "none"), w.get("effect", "")
    if crit in ("none", "", None): return 1.0
    if (eff, crit) in SELF_CRIT: return 1.85
    if (eff, crit) in HALF_SELF: return 1.5
    return 1.35


def weapon_dps(wid, n):
    w = W[wid]
    arch = w.get("arch")
    dm = w["dmg"]
    mult = power(n) * (1 + 0.15 * stat_best(n))
    crit = w.get("crit", "none")
    if arch in ARCH:
        times = ARCH[arch]
        dmg = 0.0
        for i, _ in enumerate(times):
            base = dm[min(i, len(dm) - 1)]
            fin = i == len(times) - 1
            if crit == "finisher": c = 2.0 if fin else 1.0
            elif crit == "second": c = 2.0 if i == 1 else 1.0
            else: c = crit_factor(w)
            dmg += base * c
        return dmg * mult / sum(times)
    if arch == "charge_bow":
        return dm[-1] * 2.0 * mult / RANGED[arch]
    if arch in RANGED and w.get("effect") == "return":
        # возвратный снаряд (копьё, бумеранг) бьёт дважды: туда и обратно; «returning» — крит на обратном пути
        out = dm[0] * (1.0 if crit == "returning" else crit_factor(w))
        back = dm[0] * (2.0 if crit == "returning" else crit_factor(w))
        return (out + back) * mult / RANGED[arch]
    if arch in RANGED:
        return dm[0] * crit_factor(w) * MULTI.get(w.get("effect", ""), 1.0) * mult / RANGED[arch]
    if arch == "shield":
        return dm[0] * 0.5 * mult / SHIELD_CYCLE
    return 0.0


def mismatched():
    bad = []
    for wid, w in W.items():
        a = w.get("arch")
        if a in ARCH and len(w["dmg"]) != len(ARCH[a]):
            bad.append(f"{w['name']} ({a}: ударов {len(ARCH[a])}, значений урона {len(w['dmg'])})")
    return bad


def model_dummy(wid):
    """Модель в условиях замера: уровень 1, обычное качество, цвета 0, условные криты не выполняются."""
    w = W[wid]
    th = weapon_dps(wid, 1) / (power(1) * (1 + 0.15 * stat_best(1)))
    crit = w.get("crit", "none")
    # у лука с зарядом крит — полный заряд, он в модели уже учтён (×2)
    if crit not in ("finisher", "second", "returning") and crit_factor(w) == 1.35 \
            and w.get("arch") != "charge_bow":
        th /= 1.35
    return th


def measured_section():
    """Раздел с замером DPS в самой игре (лог `--scene=content --only=dps`), если он есть."""
    arg = [a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--measured=")]
    path = pathlib.Path(arg[0]) if arg else ROOT / "builds/test-logs/dps.log"
    if not path.exists():
        return []
    meas = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"CONTENT_DPS (\S+) (\S+) ([\d.]+)", line)
        if m and m.group(1) in W:
            meas[m.group(1)] = float(m.group(3))
    if not meas:
        return []
    out = ["", "## Замер в игре", "",
           "Бот 10 с бьёт неподвижный манекен (`--scene=content --only=dps`): оружие уровня 1 обычного "
           "качества, цвета 0; условные криты не выполняются (кроме финального удара и статусов, которые "
           "оружие накладывает само — их урон со временем тоже входит в замер). «Модель» — расчёт выше в "
           "тех же условиях. Ближний бой в игре быстрее модели примерно на 15–20%: следующий удар серии "
           "можно начать до конца восстановления.", "",
           "| Оружие | Архетип | Замер | Модель | Замер/модель |", "|---|---|---|---|---|"]
    for wid in sorted(meas, key=lambda k: -meas[k]):
        th = model_dummy(wid)
        out.append(f"| {W[wid]['name']} | {W[wid].get('arch')} | {meas[wid]:.0f} | {th:.0f} | {meas[wid] / th:.2f} |")
    # ближний и дальний бой сравниваем внутри своей группы: дальнее оружие безопаснее и слабее
    multi = {"spread3", "chain", "spirits"}
    strong, weak, meds = [], [], []
    for grp, title in (("melee", "ближний бой"), ("ranged", "дальний бой")):
        ks = [k for k in meas if W[k].get("arch") != "shield"
              and ((W[k].get("arch") in ARCH) == (grp == "melee"))]
        if not ks:
            continue
        med = statistics.median(meas[k] for k in ks)
        meds.append(f"{title} — {med:.0f}")
        strong += [W[k]["name"] for k in ks if meas[k] > med * 1.7]
        weak += [W[k]["name"] for k in ks if meas[k] < med / 1.6 and W[k].get("effect") not in multi]
    out += ["", "Медианы замера: " + ", ".join(meds) + " (щиты — только парирование)."]
    if strong: out.append("- ⚠ В игре слишком сильные (> медиана группы ×1,7): " + ", ".join(strong))
    if weak: out.append("- ⚠ В игре слишком слабые (< медиана группы /1,6): " + ", ".join(weak))
    if not strong and not weak:
        out.append("- ✓ Замеры в пределах медиана группы /1,6 … ×1,7 (оружие по нескольким целям — "
                   "тройная стрела, цепной посох — на одиночном манекене слабее, это ожидаемо).")
    return out


def main():
    out = ["# Баланс: DPS оружия против здоровья врагов и боссов", "",
           "Сгенерировано `tools/balance.py` из `data/*.json` и формул `combat.gd`/`game.gd`.", "",
           "Модель: к биому N у героини предметы уровня N качества «+», лучший цвет 2N−1, тұмары "
           "50/25/25. Крит ×2 (финишер — финальным ударом серии; прочие условия — в 35% ударов; "
           "крит по статусу, который оружие накладывает само, — почти всегда, ×1,85). "
           "Дальнее оружие и навыки добавляют ~35% к урону основного. Доля времени атаки: "
           "обычные враги — 50%, боссы — 30% (уклонение от телеграфов, сближение).", ""]
    report_ok = True
    out += ["## DPS оружия (без бат и аффиксов)", "", "| Оружие | Архетип | Б1 | Б4 | Б7 |", "|---|---|---|---|---|"]
    dps_all = {}
    for wid, w in sorted(W.items(), key=lambda kv: -weapon_dps(kv[0], 1)):
        row = [weapon_dps(wid, n) for n in (1, 4, 7)]
        dps_all[wid] = row
        out.append(f"| {w['name']} | {w.get('arch')} | {row[0]:.0f} | {row[1]:.0f} | {row[2]:.0f} |")
    out.append("")
    out += ["## Время убийства (TTK) и выживаемость по биомам", "",
            "Медианное оружие с учётом доли времени атаки; «удары до смерти» — сколько ударов "
            "врага/босса выдерживает героиня.", "",
            "| Биом | DPS медиана | Враг HP ср. | TTK врага, с | Ударов врага до смерти | Босс | HP босса | TTK босса, с | Ударов босса до смерти |",
            "|---|---|---|---|---|---|---|---|---|"]
    warn = []
    for i, b in enumerate(BI):
        n = i + 1
        dps = statistics.median(weapon_dps(w, n) for w in W)
        es = [e for e in E.values() if int(e.get("biome", 0)) == n]
        if not es:
            continue
        ehp = statistics.mean(e["hp"] for e in es) * BIOME_HP[i]
        edmg = statistics.mean(e["dmg"] for e in es) * BIOME_DMG[i]
        boss = B[b["boss"]]
        # дальний бой и навыки добавляют ~35% к урону основного оружия
        total = dps * 1.35
        # доля времени, когда героиня реально бьёт: обычные враги — 50%, босс — 30%
        # (уклонение от телеграфов, сближение, смена фаз)
        ttk = ehp / (total * 0.5)
        bttk = boss["hp"] / (total * 0.3)
        hp = hero_hp(n)
        hits = hp / edmg
        bhits = hp / boss["dmg"]
        out.append(f"| {n}. {b['name']} | {total:.0f} | {ehp:.0f} | {ttk:.1f} | {hits:.1f} | {boss['name']} | {boss['hp']} | {bttk:.0f} | {bhits:.1f} |")
        if not (0.8 <= ttk <= 3.5): warn.append(f"Биом {n}: TTK врага {ttk:.1f} с вне 0,8–3,5")
        if not (40 <= bttk <= 110): warn.append(f"Биом {n}: TTK босса {bttk:.0f} с вне 40–110")
        if not (6 <= hits <= 14): warn.append(f"Биом {n}: врагу нужно {hits:.1f} ударов (цель 6–14)")
        if not (5 <= bhits <= 10): warn.append(f"Биом {n}: боссу нужно {bhits:.1f} ударов (цель 5–10)")
    out.append("")
    # разброс оружия: самое слабое не должно отставать от медианы больше чем в 1,6 раза
    med1 = statistics.median(r[0] for r in dps_all.values())
    weak = [W[w]["name"] for w, r in dps_all.items() if r[0] < med1 / 1.6 and W[w].get("arch") != "shield"]
    strong = [W[w]["name"] for w, r in dps_all.items() if r[0] > med1 * 1.6]
    out += ["## Проверки", ""]
    mm = mismatched()
    if warn or weak or strong or mm:
        report_ok = False
    for x in mm: out.append("- ⚠ Число значений урона не равно числу ударов: " + x)
    for x in warn: out.append("- ⚠ " + x)
    if weak: out.append("- ⚠ Слишком слабые (DPS < медиана/1,6): " + ", ".join(weak))
    if strong: out.append("- ⚠ Слишком сильные (DPS > медиана×1,6): " + ", ".join(strong))
    if report_ok: out.append("- ✓ Все показатели в целевых диапазонах.")
    out.append("")
    out.append("Щиты наносят урон только парированием (×1,5 базового урона + оглушение 1,5 с; в таблице — условная оценка «урон/0,55 с ÷ 2»): их сила — парирование и блок, а не DPS; "
               "оружие с особым поведением (кнут — крит кончиком, лук с зарядом — крит заряженным "
               "выстрелом) в игре сильнее, если условие выполнено.")
    out += measured_section()
    (ROOT / "docs/BALANCE.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out[-12:]))
    return 0 if report_ok else 1


if __name__ == "__main__":
    sys.exit(main())
