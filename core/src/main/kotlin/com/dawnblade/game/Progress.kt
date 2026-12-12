package com.dawnblade.game

import com.badlogic.gdx.Gdx
import com.badlogic.gdx.math.MathUtils
import com.badlogic.gdx.utils.JsonReader
import com.badlogic.gdx.utils.JsonValue
import com.badlogic.gdx.utils.JsonWriter
import java.io.StringWriter
import kotlin.math.pow
import kotlin.math.roundToInt

enum class Perk(val title: String, val desc: String, val icon: String) {
    MIGHT("Мощь", "+10% урона", "ui_sword"),
    VITALITY("Живучесть", "+25 к здоровью", "ui_heart"),
    KEEN("Острота", "+4% шанс крита", "ui_crit"),
    FURY("Ярость", "+30% крит. урона", "ui_critdmg"),
    SWIFT("Быстрые руки", "+8% скорости атаки", "ui_speed"),
    LEECH("Кровопийца", "+2% вампиризма", "ui_lifesteal"),
    AGILE("Ловкость", "+6% скорости бега", "ui_move"),
    FOCUS("Концентрация", "-10% перезарядки умения", "ui_cdr"),
    REGEN("Регенерация", "+1.2 здоровья в секунду", "ui_regen"),
    STONE("Каменная кожа", "+8 брони", "ui_shield"),
    LUCK("Удача", "+20% поиска предметов", "ui_luck"),
    GREED("Жадность", "+25% золота", "ui_gold"),
    ALCHEMY("Алхимик", "+1 зелье в запасе, зелья лечат сильнее", "icon_potion"),
    STORM("Буря клинков", "+35% урона умения «Луч Зари»", "ui_special"),
}

/** Everything that persists between sessions. */
class PlayerData {
    var stage = 1                 // next level to play
    var maxStage = 1
    var level = 1
    var xp = 0
    var gold = 30
    var potions = 2
    var deaths = 0
    var bossKills = 0
    val inventory = ArrayList<Item>()
    val equipped = HashMap<Slot, Item>()
    val perks = HashMap<Perk, Int>()
    var shopStage = -1            // stage for which the shop stock was rolled
    val shop = ArrayList<Item>()
    var pendingLevelUps = 0

    fun xpToNext() = (45 * level.toDouble().pow(1.45)).roundToInt()
    fun perk(p: Perk) = perks[p] ?: 0
    fun maxPotions() = 5 + perk(Perk.ALCHEMY)

    val invCap get() = 24

    fun addXp(v: Int): Int {
        xp += v
        var ups = 0
        while (xp >= xpToNext()) {
            xp -= xpToNext()
            level++
            ups++
        }
        pendingLevelUps += ups
        return ups
    }

    fun stats(): Stats = Stats.compute(this)

    fun newGame() {
        stage = 1; maxStage = 1; level = 1; xp = 0; gold = 30; potions = 2; deaths = 0; bossKills = 0
        inventory.clear(); equipped.clear(); perks.clear(); shop.clear(); shopStage = -1; pendingLevelUps = 0
        equipped[Slot.WEAPON] = ItemGen.starterWeapon().also { it.isNew = false }
    }

    fun rollPerkChoices(): List<Perk> = Perk.values().toList().shuffled().take(3)
}

class Stats {
    var maxHp = 100f
    var dmgMin = 4f
    var dmgMax = 7f
    var dmgPct = 0f
    var flatDmg = 0f
    var atkSpeed = 1f
    var crit = 5f
    var critDmg = 150f
    var armor = 0f
    var lifesteal = 0f
    var move = 0f
    var cdr = 0f
    var regen = 0f
    var gold = 0f
    var magic = 0f
    var specialPct = 0f
    var potionHeal = 0.4f

    fun rollDamage(): Float = (MathUtils.random(dmgMin, dmgMax) + flatDmg) * (1 + dmgPct / 100f)
    fun damageReduction(stage: Int) = armor / (armor + 40f + 9f * stage)
    val avgDps get() = (dmgMin + dmgMax) / 2f * (1 + dmgPct / 100f) * atkSpeed * (1 + crit / 100f * (critDmg / 100f - 1))

    companion object {
        fun compute(d: PlayerData): Stats {
            val s = Stats()
            s.maxHp = 100f + 10f * (d.level - 1)
            val w = d.equipped[Slot.WEAPON]
            if (w != null) {
                s.dmgMin = w.curDmgMin
                s.dmgMax = w.curDmgMax
                s.atkSpeed = w.atkSpeed
            }
            for (it in d.equipped.values) {
                s.armor += it.curArmor
                s.maxHp += it.curHp
                for ((st, _) in it.affixes.distinctBy { a -> a.first }) {
                    val v = it.affix(st)
                    when (st) {
                        Stat.DMG_PCT -> s.dmgPct += v; Stat.FLAT_DMG -> s.flatDmg += v; Stat.ATK_SPEED -> s.atkSpeed *= 1 + v / 100f
                        Stat.CRIT -> s.crit += v; Stat.CRIT_DMG -> s.critDmg += v; Stat.HP -> s.maxHp += v; Stat.ARMOR -> s.armor += v
                        Stat.LIFESTEAL -> s.lifesteal += v; Stat.MOVE -> s.move += v; Stat.CDR -> s.cdr += v; Stat.REGEN -> s.regen += v
                        Stat.GOLD -> s.gold += v; Stat.MAGIC -> s.magic += v
                    }
                }
            }
            s.dmgPct += 10f * d.perk(Perk.MIGHT) + 2f * (d.level - 1)
            s.maxHp += 25f * d.perk(Perk.VITALITY)
            s.crit += 4f * d.perk(Perk.KEEN)
            s.critDmg += 30f * d.perk(Perk.FURY)
            s.atkSpeed *= 1f + 0.08f * d.perk(Perk.SWIFT)
            s.lifesteal += 2f * d.perk(Perk.LEECH)
            s.move += 6f * d.perk(Perk.AGILE)
            s.cdr += 10f * d.perk(Perk.FOCUS)
            s.regen += 1.2f * d.perk(Perk.REGEN)
            s.armor += 8f * d.perk(Perk.STONE)
            s.magic += 20f * d.perk(Perk.LUCK)
            s.gold += 25f * d.perk(Perk.GREED)
            s.specialPct += 35f * d.perk(Perk.STORM)
            s.potionHeal += 0.1f * d.perk(Perk.ALCHEMY)
            s.crit = s.crit.coerceAtMost(75f)
            s.cdr = s.cdr.coerceAtMost(60f)
            s.lifesteal = s.lifesteal.coerceAtMost(25f)
            s.atkSpeed = s.atkSpeed.coerceIn(0.5f, 2.5f)
            s.move = s.move.coerceAtMost(60f)
            return s
        }
    }
}

object SaveSystem {
    private const val FILE = "dawnblade_save.json"
    private const val SETTINGS = "dawnblade_settings.json"

    fun hasSave() = Gdx.files.local(FILE).exists()

    fun delete() {
        Gdx.files.local(FILE).delete()
    }

    fun save(d: PlayerData) {
        try {
            val sw = StringWriter()
            val w = com.badlogic.gdx.utils.Json()
            w.setOutputType(JsonWriter.OutputType.json)
            w.setWriter(sw)
            w.writeObjectStart()
            w.writeValue("v", 1)
            w.writeValue("stage", d.stage); w.writeValue("maxStage", d.maxStage); w.writeValue("level", d.level); w.writeValue("xp", d.xp)
            w.writeValue("gold", d.gold); w.writeValue("potions", d.potions); w.writeValue("deaths", d.deaths); w.writeValue("bossKills", d.bossKills)
            w.writeValue("pendingLevelUps", d.pendingLevelUps); w.writeValue("shopStage", d.shopStage)
            w.writeArrayStart("inventory"); d.inventory.forEach { writeItem(w, it) }; w.writeArrayEnd()
            w.writeArrayStart("shop"); d.shop.forEach { writeItem(w, it) }; w.writeArrayEnd()
            w.writeArrayStart("equipped"); d.equipped.values.forEach { writeItem(w, it) }; w.writeArrayEnd()
            w.writeObjectStart("perks"); d.perks.forEach { (k, v) -> w.writeValue(k.name, v) }; w.writeObjectEnd()
            w.writeObjectEnd()
            // write atomically: temp file then move
            val tmp = Gdx.files.local("$FILE.tmp")
            tmp.writeString(sw.toString(), false, "UTF-8")
            tmp.moveTo(Gdx.files.local(FILE))
        } catch (e: Exception) {
            Gdx.app.error("Save", "save failed", e)
        }
    }

    private fun writeItem(w: com.badlogic.gdx.utils.Json, it: Item) {
        w.writeObjectStart()
        w.writeValue("slot", it.slot.name); w.writeValue("rarity", it.rarity.name); w.writeValue("base", it.baseIdx); w.writeValue("ilvl", it.ilvl)
        w.writeValue("name", it.name); w.writeValue("dmin", it.dmgMin); w.writeValue("dmax", it.dmgMax); w.writeValue("aspd", it.atkSpeed)
        w.writeValue("armor", it.armor); w.writeValue("hp", it.hp); w.writeValue("upg", it.upgrade); w.writeValue("new", it.isNew)
        w.writeArrayStart("aff")
        for ((s, v) in it.affixes) { w.writeObjectStart(); w.writeValue("s", s.name); w.writeValue("v", v); w.writeObjectEnd() }
        w.writeArrayEnd()
        w.writeObjectEnd()
    }

    private fun readItem(j: JsonValue): Item? = try {
        val aff = ArrayList<Pair<Stat, Float>>()
        j.get("aff")?.forEach { a -> aff.add(Stat.valueOf(a.getString("s")) to a.getFloat("v")) }
        Item(Slot.valueOf(j.getString("slot")), Rarity.valueOf(j.getString("rarity")), j.getInt("base"), j.getInt("ilvl"), j.getString("name"),
            j.getFloat("dmin"), j.getFloat("dmax"), j.getFloat("aspd"), j.getFloat("armor"), j.getFloat("hp"), aff, j.getInt("upg"), j.getBoolean("new", false))
    } catch (e: Exception) { null }

    fun load(): PlayerData? {
        val fh = Gdx.files.local(FILE)
        if (!fh.exists()) return null
        return try {
            val j = JsonReader().parse(fh.readString("UTF-8"))
            val d = PlayerData()
            d.stage = j.getInt("stage", 1); d.maxStage = j.getInt("maxStage", d.stage); d.level = j.getInt("level", 1); d.xp = j.getInt("xp", 0)
            d.gold = j.getInt("gold", 0); d.potions = j.getInt("potions", 2); d.deaths = j.getInt("deaths", 0); d.bossKills = j.getInt("bossKills", 0)
            d.pendingLevelUps = j.getInt("pendingLevelUps", 0); d.shopStage = j.getInt("shopStage", -1)
            j.get("inventory")?.forEach { readItem(it)?.let { i -> d.inventory.add(i) } }
            j.get("shop")?.forEach { readItem(it)?.let { i -> d.shop.add(i) } }
            j.get("equipped")?.forEach { readItem(it)?.let { i -> d.equipped[i.slot] = i } }
            j.get("perks")?.forEach { p -> runCatching { d.perks[Perk.valueOf(p.name)] = p.asInt() } }
            if (d.equipped[Slot.WEAPON] == null) d.equipped[Slot.WEAPON] = ItemGen.starterWeapon()
            d
        } catch (e: Exception) {
            Gdx.app.error("Save", "load failed", e)
            null
        }
    }

    fun saveSettings() {
        try {
            val lay = Settings.layout.entries.joinToString(",") { (k, v) -> "\"$k\":[${v[0]},${v[1]}]" }
            Gdx.files.local(SETTINGS).writeString("{\"music\":${Audio.musicVol},\"sfx\":${Audio.sfxVol},\"shake\":${Settings.shake}," +
                "\"ctrlScale\":${Settings.ctrlScale},\"ctrlAlpha\":${Settings.ctrlAlpha},\"floatingJoy\":${Settings.floatingJoy},\"layout\":{$lay}}", false)
        } catch (e: Exception) { }
    }

    fun loadSettings() {
        val fh = Gdx.files.local(SETTINGS)
        if (!fh.exists()) return
        try {
            val j = JsonReader().parse(fh.readString())
            Audio.musicVol = j.getFloat("music", 0.7f)
            Audio.sfxVol = j.getFloat("sfx", 0.85f)
            Settings.shake = j.getBoolean("shake", true)
            Settings.ctrlScale = j.getFloat("ctrlScale", 1f)
            Settings.ctrlAlpha = j.getFloat("ctrlAlpha", 0.75f)
            Settings.floatingJoy = j.getBoolean("floatingJoy", true)
            j.get("layout")?.forEach { e -> runCatching { Settings.layout[e.name] = floatArrayOf(e.getFloat(0), e.getFloat(1)) } }
        } catch (e: Exception) { }
    }
}

object Settings {
    var shake = true
    var ctrlScale = 1f
    var ctrlAlpha = 0.75f
    var floatingJoy = true
    /** custom positions of touch controls: id -> (x, y) as fractions of the UI width/height */
    val layout = HashMap<String, FloatArray>()
}
