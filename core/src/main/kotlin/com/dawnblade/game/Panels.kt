package com.dawnblade.game

import com.badlogic.gdx.Gdx
import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.math.MathUtils
import com.badlogic.gdx.utils.Align
import kotlin.math.abs
import kotlin.math.floor
import kotlin.math.min
import kotlin.math.roundToInt

private val GREEN = Color.valueOf("7aff8a")
private val RED = Color.valueOf("ff6a6a")
private val DIM = Color.valueOf("a898b8")
private val GOLDC = Color.valueOf("ffd84a")
private val TITLE = Color.valueOf("ffe9b0")

object PanelBox {
    fun w(ui: UI) = min(ui.w - 12f, 720f)
    fun h(ui: UI) = min(ui.h - 10f, 346f)
    fun x(ui: UI) = (ui.w - w(ui)) / 2
    fun y(ui: UI) = (ui.h - h(ui)) / 2
}

/** Shared slot drawing: frame tinted by rarity, icon at 2x, optional markers. */
fun drawSlot(ui: UI, x: Float, y: Float, s: Float, item: Item?, selected: Boolean, placeholder: String? = null, upgradeMark: Boolean = false) {
    ui.nine("ui_slot", x, y, s, s, border = 4)
    if (item != null) {
        val c = item.rarity.color
        if (item.rarity != Rarity.COMMON) {
            Draw.additive(ui.batch) {
                ui.batch.setColor(c.r, c.g, c.b, 0.35f)
                ui.batch.draw(Assets.frame("fx_glow").region, x - 4, y - 4, s + 8, s + 8)
                ui.batch.color = Color.WHITE
            }
        }
        ui.nine("ui_slot_frame", x, y, s, s, Color(c.r, c.g, c.b, if (selected) 1f else 0.75f), border = 3)
        val isz = if (s >= 33f) 32f else 16f      // 2x pixel icon, or 1x in small slots (stays crisp)
        ui.icon(item.icon, x + floor((s - isz) / 2), y + floor((s - isz) / 2), isz)
        if (item.upgrade > 0) ui.text("+${item.upgrade}", x + 2, y + 11, GOLDC)
        if (item.isNew) ui.rect(x + s - 6, y + s - 6, 3f, 3f, Color.valueOf("ffe14d"))
        if (upgradeMark) ui.icon("ui_up", x + s - 12, y + 2, 10f)
    } else if (placeholder != null) ui.icon(placeholder, x + (s - 16f) / 2, y + (s - 16f) / 2, 16f, Color(1f, 1f, 1f, 0.18f))
    if (selected) {
        val a = 0.6f + 0.4f * MathUtils.sin(System.currentTimeMillis() / 150f)
        ui.nine("ui_slot_frame", x - 2, y - 2, s + 4, s + 4, Color(1f, 1f, 0.8f, a), border = 3)
    }
}

/** Item details with comparison against the equipped item of the same slot. Returns the y below the text. */
fun drawItemCard(ui: UI, item: Item, other: Item?, x: Float, top: Float, w: Float, showCompare: Boolean): Float {
    var y = top
    y -= ui.text(item.displayName, x, y, item.rarity.color, big = true, width = w, wrap = true) + 6
    ui.text("${item.rarity.title} · ${item.slot.title} · ур. ${item.ilvl}", x, y, DIM)
    y -= 16
    if (item.slot == Slot.WEAPON) {
        val cls = item.base.cls
        ui.text("Тип: ${cls.title}", x, y, Color.valueOf("ffd08a"))
        y -= 11
        y -= ui.text(cls.desc, x, y, DIM, width = w, wrap = true) + 4
    }
    val mine = item.statLines()
    val theirs = if (showCompare && other != null) other.statLines().associateBy { it.first } else emptyMap()
    for ((key, v, txt) in mine) {
        ui.text(txt, x, y, Color.WHITE, width = w)
        if (showCompare && other != null) {
            val o = theirs[key]?.second ?: 0f
            val d = v - o
            if (abs(d) > 0.01f) {
                val s = if (key == "aspd") String.format("%.2f", abs(d)) else if (key == "REGEN") String.format("%.1f", abs(d)) else abs(d).roundToInt().toString()
                if (s != "0" && s != "0.0" && s != "0.00") {
                    val up = d > 0
                    ui.text(if (up) "▲+$s" else "▼-$s", x, y, if (up) GREEN else RED, width = w, align = Align.right)
                }
            }
        }
        y -= 12
    }
    if (showCompare && other != null) {
        val keys = mine.map { it.first }.toSet()
        for ((key, t) in theirs) {
            if (key in keys) continue
            ui.text(t.third, x, y, Color(0.6f, 0.5f, 0.6f, 1f), width = w)
            val lost = if (ui.textWidth(t.third) + ui.textWidth("▼ теряется") + 6f <= w) "▼ теряется" else "▼"
            ui.text(lost, x, y, RED, width = w, align = Align.right)
            y -= 12
        }
    }
    y -= 4
    val pw = item.power.roundToInt()
    ui.text("Сила предмета: $pw", x, y, TITLE)
    if (showCompare) {
        if (other == null) ui.text("▲ новый слот", x, y, GREEN, width = w, align = Align.right)
        else {
            val d = pw - other.power.roundToInt()
            if (d != 0) ui.text(if (d > 0) "▲+$d" else "▼$d", x, y, if (d > 0) GREEN else RED, width = w, align = Align.right)
        }
    }
    y -= 14
    return y
}

class ItemPanel(val game: DawnbladeGame) {
    enum class Mode { INVENTORY, SELL, SMITH }

    var mode = Mode.INVENTORY
    var open = false
    var sel: Item? = null
    var selEquipped = false
    var inField = false
    var onChanged: () -> Unit = {}
    private val data get() = game.data

    fun show(m: Mode) {
        mode = m; open = true; sel = null
    }

    fun draw(ui: UI) {
        if (!open) return
        if (ui.back) { open = false; return }
        ui.animated("items", 0.55f) { drawInner(ui) }
    }

    private fun drawInner(ui: UI) {
        val px = PanelBox.x(ui); val py = PanelBox.y(ui); val pw = PanelBox.w(ui); val ph = PanelBox.h(ui)
        ui.panel(px, py, pw, ph)
        val title = when (mode) { Mode.INVENTORY -> "Снаряжение"; Mode.SELL -> "Торговец — продажа"; Mode.SMITH -> "Кузнец — улучшение" }
        ui.text(title, px + 12, py + ph - 10, TITLE, big = true)
        ui.icon("ui_gold", px + pw - 120, py + ph - 26, 14f)
        ui.text("${data.gold}", px + pw - 102, py + ph - 14, GOLDC)
        if (ui.button("close_items", px + pw - 30, py + ph - 30, 22f, 22f, icon = "ui_close", style = "ui_button_red")) { open = false; return }
        val top = py + ph - 40
        // ---------------- equipment (2x2)
        val s = 34f
        val ex = px + 14
        ui.text("Надето", ex, top, DIM)
        val slots = listOf(Slot.WEAPON, Slot.HELMET, Slot.ARMOR, Slot.AMULET)
        val ph2 = listOf("ui_sword", "ui_shield", "ui_shield", "ui_xp")
        for ((i, sl) in slots.withIndex()) {
            val sx = ex + (i % 2) * (s + 6)
            val sy = top - 12 - s - (i / 2) * (s + 6)
            val it = data.equipped[sl]
            drawSlot(ui, sx, sy, s, it, it != null && sel === it, ph2[i])
            if (ui.zone("eq_$i", sx, sy, s, s) && it != null) { sel = it; selEquipped = true; it.isNew = false; Audio.play("click", 0.5f) }
        }
        // stats summary
        val st = data.stats()
        var y = top - 12 - 2 * (s + 6) - 6
        val dr = (st.damageReduction(game.data.stage) * 100).roundToInt()
        val lines = arrayListOf(
            "Уровень ${data.level}",
            "Урон ${(st.dmgMin * (1 + st.dmgPct / 100)).roundToInt()}-${(st.dmgMax * (1 + st.dmgPct / 100)).roundToInt()}",
            "Здоровье ${st.maxHp.roundToInt()}",
            "Броня ${st.armor.roundToInt()} -$dr%",
            "Крит ${st.crit.roundToInt()}% ×${String.format("%.1f", st.critDmg / 100)}",
            "Атака ${String.format("%.2f", st.atkSpeed)}/с",
        )
        if (st.lifesteal > 0) lines.add("Вампиризм ${st.lifesteal.roundToInt()}%")
        if (st.regen > 0) lines.add("Реген ${String.format("%.1f", st.regen)}/с")
        if (st.move > 0) lines.add("Бег +${st.move.roundToInt()}%")
        if (st.cdr > 0) lines.add("Перезар. -${st.cdr.roundToInt()}%")
        if (st.magic > 0) lines.add("Поиск +${st.magic.roundToInt()}%")
        if (st.gold > 0) lines.add("Золото +${st.gold.roundToInt()}%")
        for (l in lines) {
            if (y < py + 12) break
            ui.text(l, ex, y, if (l.startsWith("Уровень")) TITLE else Color.WHITE)
            y -= 11
        }
        // ---------------- inventory grid: 8 columns, slots shrink only when the screen is too narrow
        val gx = px + 124
        val cols = 8
        val rowsN = (data.invCap + cols - 1) / cols
        val pitch = floor(min(36f, min((pw - 124f - 20f - 190f) / cols, (top - py - 12f - 64f) / rowsN)))
        val bs = pitch - 2f
        ui.text("Сумка ${data.inventory.size}/${data.invCap}", gx, top, DIM)
        for (i in 0 until data.invCap) {
            val sx = gx + (i % cols) * pitch
            val sy = top - 12 - bs - (i / cols) * pitch
            val it = data.inventory.getOrNull(i)
            val better = it != null && (data.equipped[it.slot]?.power ?: 0f) < it.power
            drawSlot(ui, sx, sy, bs, it, it != null && sel === it, upgradeMark = better)
            if (it != null && ui.zone("inv_$i", sx, sy, bs, bs)) { sel = it; selEquipped = false; it.isNew = false; Audio.play("click", 0.5f) }
        }
        val gridBottom = top - 12 - rowsN * pitch
        if (mode == Mode.SELL) {
            val junk = data.inventory.filter { it.rarity == Rarity.COMMON }
            val sum = junk.sumOf { it.sellPrice }
            if (ui.button("sell_junk", gx, gridBottom - 30, cols * pitch - 3, 24f, if (junk.isEmpty()) "Хлама нет" else "Продать весь хлам (${junk.size}) +$sum",
                    "ui_button_green", "ui_gold", enabled = junk.isNotEmpty())) {
                data.inventory.removeAll(junk.toSet())
                data.gold += sum
                Audio.play("sell")
                if (sel in junk) sel = null
                onChanged()
            }
        } else if (mode == Mode.SMITH) {
            ui.text("Каждое улучшение: +10% к свойствам", gx, gridBottom - 10, DIM, width = cols * pitch, wrap = true)
        }
        // ---------------- details card
        val cx = gx + cols * pitch + 8
        val cw = px + pw - cx - 12
        ui.panel(cx - 4, py + 8, cw + 8, top - py + 2, dark = true)
        val item = sel
        if (item == null || (!data.inventory.contains(item) && !data.equipped.values.contains(item))) {
            sel = null
            ui.text(when (mode) {
                Mode.INVENTORY -> "Выберите предмет.\n\n▲ на ячейке — предмет сильнее надетого.\n\nНовые предметы помечены жёлтой точкой."
                Mode.SELL -> "Выберите предмет для продажи.\n\nОбычные (серые) предметы можно продать одной кнопкой."
                Mode.SMITH -> "Выберите предмет для улучшения — из сумки или надетый."
            }, cx + 4, top - 6, DIM, width = cw - 8, wrap = true)
            return
        }
        val other = if (selEquipped) null else data.equipped[item.slot]
        drawItemCard(ui, item, other, cx + 4, top - 4, cw - 8, !selEquipped)
        // buttons
        val by = py + 14
        val bw = cw - 8
        when (mode) {
            Mode.INVENTORY -> {
                if (!selEquipped) {
                    if (ui.button("equip", cx + 4, by + 28, bw, 24f, "Надеть", "ui_button_green")) equip(item)
                    if (ui.button("drop", cx + 4, by, bw, 22f, "Выбросить", "ui_button_red")) {
                        data.inventory.remove(item); sel = null; Audio.play("click")
                    }
                } else if (item.slot != Slot.WEAPON) {
                    if (ui.button("unequip", cx + 4, by, bw, 24f, "Снять", enabled = data.inventory.size < data.invCap)) {
                        data.equipped.remove(item.slot); data.inventory.add(item); selEquipped = false; onChanged(); Audio.play("pickup", 0.5f)
                    }
                }
            }
            Mode.SELL -> {
                if (!selEquipped) {
                    if (ui.button("sell", cx + 4, by + 28, bw, 24f, "Продать за ${item.sellPrice}", "ui_button_green", "ui_gold")) {
                        data.inventory.remove(item); data.gold += item.sellPrice; sel = null; Audio.play("sell"); onChanged()
                    }
                    if (ui.button("equip2", cx + 4, by, bw, 22f, "Надеть")) equip(item)
                } else ui.text("Надетое нельзя продать", cx + 4, by + 16, DIM)
            }
            Mode.SMITH -> {
                if (item.upgrade >= item.maxUpgrade) ui.text("Максимальное улучшение", cx + 4, by + 16, GOLDC)
                else {
                    val cost = item.upgradeCost
                    if (ui.button("upgrade", cx + 4, by, bw, 26f, "Улучшить до +${item.upgrade + 1} за $cost", "ui_button_blue", "ui_anvil", enabled = data.gold >= cost)) {
                        data.gold -= cost
                        item.upgrade++
                        Audio.play("upgrade")
                        onChanged()
                    }
                }
            }
        }
    }

    private fun equip(item: Item) {
        val old = data.equipped[item.slot]
        data.inventory.remove(item)
        data.equipped[item.slot] = item
        if (old != null) data.inventory.add(old)
        sel = item
        selEquipped = true
        Audio.play("pickup", 0.6f, pitch = 0.9f)
        onChanged()
    }
}

class ShopPanel(val game: DawnbladeGame) {
    var open = false
    var sel: Item? = null
    var onChanged: () -> Unit = {}
    private val data get() = game.data
    val stage get() = data.stage
    val potionPrice get() = 20 + stage * 4
    val boxPrice get() = 45 + stage * 18
    val bigBoxPrice get() = 140 + stage * 45

    fun restock() {
        if (data.shopStage == data.stage && data.shop.isNotEmpty()) return
        data.shop.clear()
        val ilvl = data.stage + (data.stage - 1) / 15 * 3
        repeat(5) { data.shop.add(ItemGen.generate(ilvl, ItemGen.rollRarity(data.stats().magic, Rarity.RARE, 0.4f)).also { it.isNew = false }) }
        data.shopStage = data.stage
    }

    fun price(it: Item) = (it.value * 1.5f).roundToInt()

    fun draw(ui: UI) {
        if (!open) return
        if (ui.back) { open = false; return }
        ui.animated("shop", 0.55f) { drawInner(ui) }
    }

    private fun drawInner(ui: UI) {
        val px = PanelBox.x(ui); val py = PanelBox.y(ui); val pw = PanelBox.w(ui); val ph = PanelBox.h(ui)
        ui.panel(px, py, pw, ph)
        ui.text("Торговец — покупка", px + 12, py + ph - 10, TITLE, big = true)
        ui.icon("ui_gold", px + pw - 120, py + ph - 26, 14f)
        ui.text("${data.gold}", px + pw - 102, py + ph - 14, GOLDC)
        if (ui.button("close_shop", px + pw - 30, py + ph - 30, 22f, 22f, icon = "ui_close", style = "ui_button_red")) { open = false; return }
        val top = py + ph - 40
        val lw = 250f
        ui.text("Товары", px + 14, top, DIM)
        for ((i, it) in data.shop.withIndex()) {
            val ry = top - 10 - 36 - i * 39
            val selected = sel === it
            ui.nine(if (selected) "ui_panel" else "ui_panel_dark", px + 12, ry, lw, 36f)
            drawSlot(ui, px + 14, ry + 1, 34f, it, false)
            ui.text(it.name, px + 52, ry + 30, it.rarity.color, width = lw - 44)
            val better = (data.equipped[it.slot]?.power ?: 0f) < it.power
            ui.text("${it.slot.title}${if (better) "  ▲" else ""}", px + 52, ry + 17, if (better) GREEN else DIM)
            ui.icon("ui_gold", px + lw - 52, ry + 6, 10f)
            ui.text("${price(it)}", px + lw - 40, ry + 15, if (data.gold >= price(it)) GOLDC else RED)
            if (ui.zone("shop_$i", px + 12, ry, lw, 36f)) { sel = it; Audio.play("click", 0.5f) }
        }
        // consumables
        val cy = py + 14
        val bw = (lw - 8) / 3
        if (ui.button("buy_potion", px + 12, cy, bw, 34f, "", "ui_button_blue", enabled = data.gold >= potionPrice && data.potions < data.maxPotions())) {
            data.gold -= potionPrice; data.potions++; Audio.play("buy")
        }
        ui.icon("icon_potion", px + 14, cy + 9, 16f)
        ui.text("Зелье", px + 30, cy + 27, Color.WHITE)
        ui.text("$potionPrice", px + 30, cy + 14, GOLDC)
        if (ui.button("buy_box", px + 16 + bw, cy, bw, 34f, "", "ui_button_blue", enabled = data.gold >= boxPrice && data.inventory.size < data.invCap)) {
            data.gold -= boxPrice
            val it = ItemGen.generate(data.stage, ItemGen.rollRarity(data.stats().magic, Rarity.RARE, 0.6f))
            data.inventory.add(it); sel = null
            Audio.play(if (it.rarity == Rarity.LEGENDARY) "pickup_legend" else "chest")
            lastBought = it; lastT = 3f
        }
        ui.icon("icon_box", px + 18 + bw, cy + 9, 16f)
        ui.text("Сундук", px + 34 + bw, cy + 27, Color.WHITE)
        ui.text("$boxPrice", px + 34 + bw, cy + 14, GOLDC)
        if (ui.button("buy_big", px + 20 + bw * 2, cy, bw, 34f, "", "ui_button_blue", enabled = data.gold >= bigBoxPrice && data.inventory.size < data.invCap)) {
            data.gold -= bigBoxPrice
            val it = ItemGen.generate(data.stage, ItemGen.rollRarity(data.stats().magic, Rarity.EPIC, 1f))
            data.inventory.add(it); sel = null
            Audio.play(if (it.rarity == Rarity.LEGENDARY) "pickup_legend" else "chest")
            lastBought = it; lastT = 3f
        }
        ui.icon("icon_box", px + 22 + bw * 2, cy + 9, 16f, Color(1f, 0.8f, 1f, 1f))
        ui.text("Героя", px + 38 + bw * 2, cy + 27, Color.valueOf("f0c8ff"))
        ui.text("$bigBoxPrice", px + 38 + bw * 2, cy + 14, GOLDC)
        ui.text("Зелий: ${data.potions}/${data.maxPotions()}", px + 14, cy + 46, DIM)
        // details
        val cx = px + lw + 26
        val cw = px + pw - cx - 12
        ui.panel(cx - 4, py + 8, cw + 8, top - py + 2, dark = true)
        lastT -= 1f / 60f
        val show = sel ?: (if (lastT > 0) lastBought else null)
        if (show == null) {
            ui.text("Выберите товар, чтобы увидеть свойства и сравнить с надетым.\n\nСундук — случайный предмет: редкий или лучше.\nСундук героя — эпический или легендарный!",
                cx + 4, top - 6, DIM, width = cw - 8, wrap = true)
            return
        }
        if (show === lastBought && sel == null) ui.text("Получено:", cx + 4, top + 8, GREEN)
        drawItemCard(ui, show, data.equipped[show.slot], cx + 4, top - 4, cw - 8, true)
        if (sel != null && data.shop.contains(show)) {
            val p = price(show)
            if (ui.button("buy_item", cx + 4, py + 14, cw - 8, 26f, "Купить за $p", "ui_button_green", "ui_gold", enabled = data.gold >= p && data.inventory.size < data.invCap)) {
                data.gold -= p
                data.shop.remove(show)
                show.isNew = true
                data.inventory.add(show)
                sel = null
                Audio.play("buy")
                onChanged()
            }
        }
    }

    private var lastBought: Item? = null
    private var lastT = 0f
}

class PerkPanel(val game: DawnbladeGame) {
    var choices: List<Perk> = emptyList()
    val open get() = choices.isNotEmpty()
    var onChanged: () -> Unit = {}
    private var t = 0f

    fun openIfPending() {
        if (!open && game.data.pendingLevelUps > 0) { choices = game.data.rollPerkChoices(); t = 0f }
    }

    fun pick(i: Int) {
        val d = game.data
        val p = choices[i]
        d.perks[p] = d.perk(p) + 1
        if (p == Perk.ALCHEMY) d.potions = min(d.potions + 1, d.maxPotions())
        d.pendingLevelUps--
        Audio.play("upgrade")
        choices = emptyList()
        onChanged()
        openIfPending()
    }

    fun draw(ui: UI) {
        if (!open) return
        t += 1f / 60f
        ui.dim(0.65f)
        val d = game.data
        val title = "Новый уровень ${d.level - d.pendingLevelUps + 1}! Выберите улучшение"
        ui.text(title, 0f, ui.h - 40f, TITLE, big = true, align = Align.center, width = ui.w)
        if (d.pendingLevelUps > 1) ui.text("Ещё выборов: ${d.pendingLevelUps - 1}", 0f, ui.h - 62f, DIM, align = Align.center, width = ui.w)
        val cw = min(186f, (ui.w - 40f) / 3f)
        val chh = 190f
        val gap = 14f
        val total = cw * 3 + gap * 2
        for ((i, p) in choices.withIndex()) {
            val appear = ((t - i * 0.08f) * 5f).coerceIn(0f, 1f)
            val x = (ui.w - total) / 2 + i * (cw + gap)
            val y = (ui.h - chh) / 2 - 20f - (1f - appear) * 30f
            ui.panel(x, y, cw, chh)
            Draw.additive(ui.batch) {
                ui.batch.setColor(1f, 0.85f, 0.4f, 0.35f + 0.15f * MathUtils.sin(t * 3f + i))
                ui.batch.draw(Assets.frame("fx_glow").region, x + cw / 2 - 40, y + chh - 90, 80f, 80f)
                ui.batch.color = Color.WHITE
            }
            ui.icon(p.icon, x + cw / 2 - 16, y + chh - 66, 32f)
            ui.text(p.title, x, y + chh - 78, TITLE, big = true, align = Align.center, width = cw)
            ui.text(p.desc, x + 10, y + chh - 104, Color.WHITE, align = Align.center, width = cw - 20, wrap = true)
            val have = d.perk(p)
            if (have > 0) ui.text("Уже есть: $have", x, y + 44, DIM, align = Align.center, width = cw)
            if (ui.button("perk_$i", x + 14, y + 10, cw - 28, 26f, "Выбрать", "ui_button_green") && t > 0.4f) pick(i)
        }
    }
}

class SettingsPanel {
    var open = false
    val editor = ControlsEditor()

    fun draw(ui: UI) {
        if (!open) return
        if (editor.open) { editor.draw(ui); return }
        if (ui.back) { close(); return }
        ui.animated("settings", 0.6f) { drawInner(ui) }
    }

    private fun drawInner(ui: UI) {
        val w = 300f
        val h = 222f
        val x = (ui.w - w) / 2
        val y = (ui.h - h) / 2
        ui.panel(x, y, w, h)
        ui.text("Настройки", x, y + h - 12, TITLE, big = true, align = Align.center, width = w)
        ui.icon("ui_music", x + 20, y + h - 62, 16f)
        ui.text("Музыка", x + 42, y + h - 49, Color.WHITE)
        Audio.musicVol = ui.slider("music", x + 120, y + h - 60, 150f, Audio.musicVol)
        ui.text("${(Audio.musicVol * 100).roundToInt()}%", x + 120, y + h - 44, DIM)
        ui.icon("ui_sfx", x + 20, y + h - 102, 16f)
        ui.text("Эффекты", x + 42, y + h - 89, Color.WHITE)
        val before = Audio.sfxVol
        Audio.sfxVol = ui.slider("sfx", x + 120, y + h - 100, 150f, Audio.sfxVol)
        if (ui.released && abs(before - Audio.sfxVol) < 0.0001f && ui.active == "sfx") Audio.play("coin")
        ui.text("${(Audio.sfxVol * 100).roundToInt()}%", x + 120, y + h - 84, DIM)
        if (ui.button("ctrl_edit", x + 20, y + 76, w - 40, 24f, "Настроить управление", "ui_button", "ui_gear")) editor.open = true
        if (ui.button("shake", x + 20, y + 44, w - 40, 24f, "Тряска экрана: " + if (Settings.shake) "вкл" else "выкл", "ui_button_blue")) Settings.shake = !Settings.shake
        if (ui.button("settings_back", x + 20, y + 12, w - 40, 26f, "Готово", "ui_button_green")) close()
    }

    private fun close() {
        open = false
        SaveSystem.saveSettings()
    }
}

/** Drag-and-drop editor for the on-screen controls: position, size, opacity and joystick mode. */
class ControlsEditor {
    var open = false
    private var touch: TouchControls? = null
    private var drag: String? = null
    private var offX = 0f
    private var offY = 0f
    private var t = 0f
    private val names = mapOf("attack" to "Атака", "jump" to "Прыжок", "dash" to "Перекат", "special" to "Умение", "joy" to "Джойстик")

    fun draw(ui: UI) {
        if (!open) return
        t += 1f / 60f
        val tc = touch ?: TouchControls(ui).also { touch = it }
        if (ui.back) { close(); return }
        ui.dim(0.72f)
        // faint safe-area grid for orientation
        var gx = 0f
        while (gx < ui.w) { ui.rect(gx, 0f, 1f, ui.h, Color(1f, 1f, 1f, 0.04f)); gx += 40f }
        var gy = 0f
        while (gy < ui.h) { ui.rect(0f, gy, ui.w, 1f, Color(1f, 1f, 1f, 0.04f)); gy += 40f }
        ui.text("Настройка управления", 0f, ui.h - 10f, TITLE, big = true, align = Align.center, width = ui.w)
        ui.text("Перетащите джойстик и кнопки пальцем в удобное место", 0f, ui.h - 30f, DIM, align = Align.center, width = ui.w)

        tc.layout()
        val pw = min(460f, ui.w - 20f)
        val ph = 80f
        val px = (ui.w - pw) / 2
        val py = ui.h - 50f - ph
        // start dragging (not when the press lands on the settings panel)
        if (ui.pressed && drag == null && !ui.hit(px, py, pw, ph, ui.pressX, ui.pressY)) {
            var best: String? = null
            var bd = Float.MAX_VALUE
            for (b in tc.btns) {
                val d = (ui.pressX - b.x) * (ui.pressX - b.x) + (ui.pressY - b.y) * (ui.pressY - b.y)
                if (d < (b.r + 12f) * (b.r + 12f) && d < bd) { bd = d; best = b.id }
            }
            val jd = (ui.pressX - tc.restX) * (ui.pressX - tc.restX) + (ui.pressY - tc.restY) * (ui.pressY - tc.restY)
            if (best == null && jd < (tc.joyR * 1.6f) * (tc.joyR * 1.6f)) best = "joy"
            if (best != null) {
                drag = best
                val (bx, by) = tc.posOf(best)
                offX = bx - ui.pressX
                offY = by - ui.pressY
                ui.active = "ctrl_drag"
                Audio.play("click", 0.5f)
            }
        }
        val d = drag
        if (d != null) {
            if (Gdx.input.isTouched) {
                val r = if (d == "joy") tc.joyR * 1.4f else (tc.btns.first { it.id == d }.r + 2f)
                val nx = (ui.toUiX(Gdx.input.x) + offX).coerceIn(r, ui.w - r)
                val ny = (ui.toUiY(Gdx.input.y) + offY).coerceIn(r, ui.h - 56f - r)
                Settings.layout[d] = floatArrayOf(nx / ui.w, ny / ui.h)
            } else {
                drag = null
                Audio.play("click", 0.4f, pitch = 0.8f)
            }
        }
        tc.layout()
        tc.specialFrac = 1f
        tc.draw(edit = true, highlight = drag)
        // labels + pulsing outline to show what is movable
        val pulse = 0.35f + 0.25f * MathUtils.sin(t * 4f)
        for (b in tc.btns) {
            ui.nine("ui_slot_frame", b.x - b.r - 3f, b.y - b.r - 3f, b.r * 2 + 6f, b.r * 2 + 6f, Color(1f, 0.9f, 0.5f, pulse), border = 3)
            val ly = if (b.y - b.r - 6f < 14f) b.y + b.r + 14f else b.y - b.r - 6f
            ui.text(names[b.id] ?: b.id, (b.x - 50f).coerceIn(2f, ui.w - 102f), ly, Color.WHITE, align = Align.center, width = 100f)
        }
        val jly = if (tc.restY - tc.joyR * 1.4f - 6f < 14f) tc.restY + tc.joyR * 1.4f + 14f else tc.restY - tc.joyR * 1.4f - 6f
        ui.text(names["joy"]!!, (tc.restX - 50f).coerceIn(2f, ui.w - 102f), jly, Color.WHITE, align = Align.center, width = 100f)

        // settings strip
        ui.panel(px, py, pw, ph)
        val cw = (pw - 24f) / 2
        ui.text("Размер ${(Settings.ctrlScale * 100).roundToInt()}%", px + 12f, py + ph - 10f, Color.WHITE, width = cw, align = Align.center)
        if (ui.button("ce_s_minus", px + 12f, py + 36f, 40f, 22f, "-", "ui_button_blue")) Settings.ctrlScale = (Settings.ctrlScale - 0.1f).coerceAtLeast(0.6f)
        if (ui.button("ce_s_plus", px + 12f + cw - 40f, py + 36f, 40f, 22f, "+", "ui_button_blue")) Settings.ctrlScale = (Settings.ctrlScale + 0.1f).coerceAtMost(1.6f)
        ui.bar(px + 58f, py + 44f, cw - 92f, 6f, (Settings.ctrlScale - 0.6f) / 1f, Pal.gold)
        ui.text("Прозрачность ${(Settings.ctrlAlpha * 100).roundToInt()}%", px + 12f + cw, py + ph - 10f, Color.WHITE, width = cw, align = Align.center)
        if (ui.button("ce_a_minus", px + 12f + cw, py + 36f, 40f, 22f, "-", "ui_button_blue")) Settings.ctrlAlpha = (Settings.ctrlAlpha - 0.1f).coerceAtLeast(0.2f)
        if (ui.button("ce_a_plus", px + 12f + cw * 2 - 40f, py + 36f, 40f, 22f, "+", "ui_button_blue")) Settings.ctrlAlpha = (Settings.ctrlAlpha + 0.1f).coerceAtMost(1f)
        ui.bar(px + 58f + cw, py + 44f, cw - 92f, 6f, (Settings.ctrlAlpha - 0.2f) / 0.8f, Pal.gold)
        val bw = (pw - 32f) / 3
        if (ui.button("ce_joy", px + 10f, py + 8f, bw, 22f, if (Settings.floatingJoy) "Джойстик: плавающий" else "Джойстик: на месте", "ui_button")) Settings.floatingJoy = !Settings.floatingJoy
        if (ui.button("ce_reset", px + 16f + bw, py + 8f, bw, 22f, "Сбросить", "ui_button_red")) {
            Settings.layout.clear(); Settings.ctrlScale = 1f; Settings.ctrlAlpha = 0.75f; Settings.floatingJoy = true
        }
        if (ui.button("ce_done", px + 22f + bw * 2, py + 8f, bw, 22f, "Готово", "ui_button_green")) close()
    }

    private fun close() {
        open = false
        drag = null
        SaveSystem.saveSettings()
    }
}
