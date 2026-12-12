package com.dawnblade.game

import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.math.MathUtils
import kotlin.math.max
import kotlin.math.pow
import kotlin.math.roundToInt

enum class Rarity(val title: String, val color: Color, val hex: String, val affixes: Int, val valueMult: Float, val statMult: Float) {
    COMMON("Обычный", Color.valueOf("b8b8c0"), "b8b8c0", 1, 1f, 1f),
    RARE("Редкий", Color.valueOf("4f9dff"), "4f9dff", 2, 3f, 1.15f),
    EPIC("Эпический", Color.valueOf("b65cff"), "b65cff", 3, 8f, 1.3f),
    LEGENDARY("Легендарный", Color.valueOf("ff9a2e"), "ff9a2e", 4, 20f, 1.5f);
}

enum class Slot(val title: String) { WEAPON("Оружие"), HELMET("Шлем"), ARMOR("Броня"), AMULET("Амулет") }

/** pct = shown with % ; inv = lower is better (unused) */
enum class Stat(val label: String, val pct: Boolean, val icon: String, val perIlvl: Float, val base: Float) {
    DMG_PCT("урона", true, "ui_sword", 0.6f, 6f),
    FLAT_DMG("к урону", false, "ui_sword", 0.9f, 2f),
    ATK_SPEED("скорости атаки", true, "ui_speed", 0.25f, 5f),
    CRIT("шанс крита", true, "ui_crit", 0.15f, 3f),
    CRIT_DMG("крит. урона", true, "ui_critdmg", 0.8f, 12f),
    HP("здоровья", false, "ui_heart", 3.5f, 10f),
    ARMOR("брони", false, "ui_shield", 1.1f, 3f),
    LIFESTEAL("вампиризма", true, "ui_lifesteal", 0.08f, 1.5f),
    MOVE("скорости бега", true, "ui_move", 0.15f, 4f),
    CDR("перезарядки", true, "ui_cdr", 0.2f, 5f),
    REGEN("здоровья/сек", false, "ui_regen", 0.12f, 0.6f),
    GOLD("золота", true, "ui_gold", 0.8f, 10f),
    MAGIC("поиска предметов", true, "ui_luck", 0.7f, 8f);

    fun format(v: Float): String {
        val num = if (this == REGEN) String.format("%.1f", v) else v.roundToInt().toString()
        return when (this) {
            CDR -> "-$num% $label"
            else -> "+$num${if (pct) "%" else ""} $label"
        }
    }
}

/** How a weapon is wielded: drives the hero's animations and the attack mechanics. */
enum class WeaponClass(val anim: String, val title: String, val desc: String) {
    SWORD("sword", "Клинок", "Комбо из 3 ударов широкой дугой"),
    HEAVY("axe", "Тяжёлое", "Медленные сокрушительные удары; второй бьёт ударной волной"),
    SPEAR("spear", "Копьё", "Длинные выпады; третий удар — рывок насквозь"),
    DAGGER("dagger", "Кинжалы", "Шквал быстрых ударов; удар в спину ×1.6"),
    ORBIT("none", "Парящие косы", "Косы кружат вокруг героя и режут всех рядом; атака — вихрь"),
    BOW("bow", "Лук", "Стрелы издалека с автоприцелом; каждый 3-й выстрел — веер"),
    STAFF("staff", "Посох", "Самонаводящиеся заряды с цепной молнией"),
}

/** Base templates: name, grammatical gender (true = feminine), icon, damage multiplier, attack speed, weapon class. */
class BaseType(val name: String, val fem: Boolean, val icon: String, val dmg: Float = 1f, val speed: Float = 1f, val cls: WeaponClass = WeaponClass.SWORD,
               val plural: Boolean = false)

object ItemBases {
    // order matters for save compatibility: only append new entries
    val weapons = listOf(
        BaseType("Меч", false, "icon_weapon0"), BaseType("Длинный меч", false, "icon_weapon1", 1.15f, 0.9f),
        BaseType("Топор", false, "icon_weapon2", 1.3f, 0.82f, WeaponClass.HEAVY), BaseType("Булава", true, "icon_weapon3", 1.35f, 0.8f, WeaponClass.HEAVY),
        BaseType("Рапира", true, "icon_weapon4", 0.85f, 1.22f), BaseType("Палаш", false, "icon_weapon5", 1.2f, 0.92f),
        BaseType("Сабля", true, "icon_weapon6", 0.95f, 1.12f), BaseType("Глефа", true, "icon_weapon7", 1.2f, 0.9f, WeaponClass.SPEAR),
        BaseType("Копьё", false, "icon_weapon8", 1.05f, 1f, WeaponClass.SPEAR), BaseType("Боевой молот", false, "icon_weapon9", 1.45f, 0.75f, WeaponClass.HEAVY),
        BaseType("Кинжалы", false, "icon_weapon10", 0.6f, 1f, WeaponClass.DAGGER, plural = true), BaseType("Парные клинки", false, "icon_weapon11", 0.68f, 0.95f, WeaponClass.DAGGER, plural = true),
        BaseType("Парящие косы", true, "icon_weapon12", 0.8f, 1f, WeaponClass.ORBIT, plural = true), BaseType("Призрачные серпы", false, "icon_weapon13", 0.9f, 0.92f, WeaponClass.ORBIT, plural = true),
        BaseType("Лук", false, "icon_weapon14", 0.9f, 1f, WeaponClass.BOW), BaseType("Арбалет", false, "icon_weapon15", 1.3f, 0.75f, WeaponClass.BOW),
        BaseType("Посох", false, "icon_weapon16", 1f, 1f, WeaponClass.STAFF), BaseType("Жезл молний", false, "icon_weapon17", 0.85f, 1.15f, WeaponClass.STAFF),
    )
    val helmets = listOf(BaseType("Капюшон", false, "icon_helmet0"), BaseType("Шлем", false, "icon_helmet1"),
        BaseType("Рогатая маска", true, "icon_helmet2"), BaseType("Корона", true, "icon_helmet3"))
    val armors = listOf(BaseType("Куртка", true, "icon_armor0"), BaseType("Кольчуга", true, "icon_armor1"),
        BaseType("Кираса", true, "icon_armor2"), BaseType("Мантия", true, "icon_armor3"))
    val amulets = listOf(BaseType("Амулет", false, "icon_amulet0"), BaseType("Талисман", false, "icon_amulet1"),
        BaseType("Оберег", false, "icon_amulet2"), BaseType("Кулон", false, "icon_amulet3"))

    fun list(s: Slot) = when (s) {
        Slot.WEAPON -> weapons; Slot.HELMET -> helmets; Slot.ARMOR -> armors; Slot.AMULET -> amulets
    }

    // [masc, fem]
    val adjCommon = listOf("Простой" to "Простая", "Старый" to "Старая", "Потёртый" to "Потёртая", "Ржавый" to "Ржавая")
    val adjRare = listOf("Закалённый" to "Закалённая", "Добротный" to "Добротная", "Острый" to "Острая", "Крепкий" to "Крепкая")
    val adjEpic = listOf("Рунический" to "Руническая", "Зачарованный" to "Зачарованная", "Сияющий" to "Сияющая", "Грозовой" to "Грозовая")
    val adjLeg = listOf("Легендарный" to "Легендарная", "Древний" to "Древняя", "Небесный" to "Небесная", "Пламенный" to "Пламенная")
    val suffixes = listOf("Зари", "Бури", "Вечности", "Короля", "Дракона", "Теней", "Рассвета", "Звёзд", "Феникса", "Титана")
}

class Item(
    val slot: Slot,
    val rarity: Rarity,
    val baseIdx: Int,
    val ilvl: Int,
    var name: String,
    val dmgMin: Float = 0f,
    val dmgMax: Float = 0f,
    val atkSpeed: Float = 1f,
    val armor: Float = 0f,
    val hp: Float = 0f,
    val affixes: MutableList<Pair<Stat, Float>> = ArrayList(),
    var upgrade: Int = 0,
    var isNew: Boolean = true,
) {
    val base get() = ItemBases.list(slot)[baseIdx]
    val icon get() = base.icon
    val mult get() = 1f + 0.1f * upgrade

    val curDmgMin get() = dmgMin * mult
    val curDmgMax get() = dmgMax * mult
    val curArmor get() = armor * mult
    val curHp get() = hp * mult
    fun affix(s: Stat) = affixes.filter { it.first == s }.sumOf { it.second.toDouble() }.toFloat() * mult

    val value: Int get() = ((12 + ilvl * 7) * rarity.valueMult * (1 + upgrade * 0.35f)).roundToInt()
    val sellPrice get() = max(1, (value * 0.35f).roundToInt())
    val upgradeCost get() = ((15 + ilvl * 6) * (rarity.ordinal + 1.5f) * (1 + upgrade) * 0.6f).roundToInt()
    val maxUpgrade get() = 5 + rarity.ordinal * 2

    val displayName get() = if (upgrade > 0) "$name +$upgrade" else name

    /** Single number used for quick comparisons ("item power"). */
    val power: Float
        get() {
            var p = (curDmgMin + curDmgMax) * 1.5f * atkSpeed + curArmor * 2.2f + curHp * 0.5f
            for ((s, v) in affixes) {
                val vv = v * mult
                p += when (s) {
                    Stat.DMG_PCT -> vv * 0.9f; Stat.FLAT_DMG -> vv * 2.5f; Stat.ATK_SPEED -> vv * 1.1f
                    Stat.CRIT -> vv * 1.6f; Stat.CRIT_DMG -> vv * 0.35f; Stat.HP -> vv * 0.5f; Stat.ARMOR -> vv * 2.2f
                    Stat.LIFESTEAL -> vv * 4f; Stat.MOVE -> vv * 0.8f; Stat.CDR -> vv * 0.9f; Stat.REGEN -> vv * 6f
                    Stat.GOLD -> vv * 0.25f; Stat.MAGIC -> vv * 0.3f
                }
            }
            return p
        }

    /** All stat lines for the tooltip / comparison: key -> (value, text) */
    fun statLines(): List<Triple<String, Float, String>> {
        val out = ArrayList<Triple<String, Float, String>>()
        if (slot == Slot.WEAPON) {
            out.add(Triple("dmg", (curDmgMin + curDmgMax) / 2f, "Урон: ${curDmgMin.roundToInt()}-${curDmgMax.roundToInt()}"))
            out.add(Triple("aspd", atkSpeed, "Скорость: ${String.format("%.2f", atkSpeed)}"))
        }
        if (armor > 0) out.add(Triple("armor", curArmor, "Броня: ${curArmor.roundToInt()}"))
        if (hp > 0) out.add(Triple("hp", curHp, "Здоровье: +${curHp.roundToInt()}"))
        val merged = LinkedHashMap<Stat, Float>()
        for ((s, v) in affixes) merged[s] = (merged[s] ?: 0f) + v * mult
        for ((s, v) in merged) out.add(Triple(s.name, v, s.format(v)))
        return out
    }
}

object ItemGen {
    fun rollRarity(magicFind: Float, minRarity: Rarity = Rarity.COMMON, bonus: Float = 0f): Rarity {
        val mf = 1f + magicFind / 100f + bonus
        val wLeg = 1.6f * mf
        val wEpic = 8f * mf
        val wRare = 27f * mf
        val wCom = 63f
        var r = MathUtils.random(wLeg + wEpic + wRare + wCom)
        val res = when {
            r < wLeg -> Rarity.LEGENDARY
            r < wLeg + wEpic -> Rarity.EPIC
            r < wLeg + wEpic + wRare -> Rarity.RARE
            else -> Rarity.COMMON
        }
        return if (res.ordinal < minRarity.ordinal) minRarity else res
    }

    fun randomSlot(): Slot {
        val r = MathUtils.random(99)
        return when {
            r < 34 -> Slot.WEAPON; r < 56 -> Slot.ARMOR; r < 78 -> Slot.HELMET; else -> Slot.AMULET
        }
    }

    fun generate(ilvl: Int, rarity: Rarity, slot: Slot = randomSlot(), forceBase: Int = -1): Item {
        val bases = ItemBases.list(slot)
        val bi = if (forceBase >= 0) forceBase else MathUtils.random(bases.size - 1)
        val b = bases[bi]
        val rm = rarity.statMult
        var dmin = 0f
        var dmax = 0f
        var armor = 0f
        var hp = 0f
        when (slot) {
            Slot.WEAPON -> {
                val baseDmg = (7f + ilvl * 3.3f) * b.dmg * rm * MathUtils.random(0.88f, 1.12f)
                dmin = baseDmg * 0.8f
                dmax = baseDmg * 1.2f
            }
            Slot.HELMET -> {
                armor = (2f + ilvl * 1.1f) * rm * MathUtils.random(0.85f, 1.15f)
                hp = (4f + ilvl * 2.5f) * rm * MathUtils.random(0.8f, 1.2f)
            }
            Slot.ARMOR -> {
                armor = (4f + ilvl * 1.9f) * rm * MathUtils.random(0.85f, 1.15f)
                hp = (8f + ilvl * 4.5f) * rm * MathUtils.random(0.8f, 1.2f)
            }
            Slot.AMULET -> {}
        }
        var n = rarity.affixes + (if (slot == Slot.AMULET) 1 else 0)
        if (rarity == Rarity.COMMON && slot != Slot.AMULET && MathUtils.randomBoolean(0.4f)) n = 0
        val pool = Stat.values().toMutableList()
        if (slot == Slot.WEAPON) { pool.remove(Stat.ARMOR) }
        if (slot != Slot.WEAPON) { pool.remove(Stat.FLAT_DMG) }
        pool.shuffle()
        val affixes = ArrayList<Pair<Stat, Float>>()
        for (i in 0 until n.coerceAtMost(pool.size)) {
            val s = pool[i]
            var v = (s.base + s.perIlvl * ilvl) * rm * MathUtils.random(0.7f, 1.15f)
            if (s == Stat.CRIT) v = v.coerceAtMost(12f)
            if (s == Stat.LIFESTEAL) v = v.coerceAtMost(6f)
            if (s == Stat.CDR) v = v.coerceAtMost(15f)
            if (s == Stat.ATK_SPEED) v = v.coerceAtMost(25f)
            if (s == Stat.MOVE) v = v.coerceAtMost(12f)
            affixes.add(s to (if (s == Stat.REGEN) v else v.roundToInt().toFloat().coerceAtLeast(1f)))
        }
        val adj = when (rarity) {
            Rarity.COMMON -> ItemBases.adjCommon; Rarity.RARE -> ItemBases.adjRare
            Rarity.EPIC -> ItemBases.adjEpic; Rarity.LEGENDARY -> ItemBases.adjLeg
        }.random()
        val adjWord = if (b.plural) plural(adj.first) else if (b.fem) adj.second else adj.first
        var name = "$adjWord ${b.name.lowercase().replaceFirstChar { it }}"
        name = name.split(" ").let { parts -> parts[0] + " " + parts.drop(1).joinToString(" ") { it.lowercase() } }
        if (rarity == Rarity.LEGENDARY || (rarity == Rarity.EPIC && MathUtils.randomBoolean(0.5f))) name += " " + ItemBases.suffixes.random()
        return Item(slot, rarity, bi, ilvl, name, dmin, dmax, b.speed, armor, hp, affixes)
    }

    /** Weapon offered on a shrine altar: always rare or better. */
    fun shrineWeapon(ilvl: Int, d: PlayerData): Item {
        val r = rollRarity(d.stats().magic, Rarity.RARE, 0.8f)
        val cur = d.equipped[Slot.WEAPON]?.base?.cls
        // altars offer a weapon of a different style than the one in hand
        val choices = ItemBases.weapons.indices.filter { ItemBases.weapons[it].cls != cur }
        return generate(ilvl, r, Slot.WEAPON, choices.random())
    }

    /** "Острый" -> "Острые", "Древний" -> "Древние". */
    private fun plural(m: String): String = when {
        m.endsWith("ий") -> m.dropLast(2) + "ие"
        m.endsWith("ый") || m.endsWith("ой") -> m.dropLast(2) + "ые"
        else -> m
    }

    fun starterWeapon() = Item(Slot.WEAPON, Rarity.COMMON, 0, 1, "Учебный меч", 7f, 11f, 1f)
}
