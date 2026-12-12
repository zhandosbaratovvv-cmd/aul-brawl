package com.dawnblade.game

import com.badlogic.gdx.Gdx
import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.math.MathUtils
import com.badlogic.gdx.utils.Align
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sin

private val TITLE_C = Color.valueOf("ffe9b0")
private val DIM_C = Color.valueOf("a898b8")
private val GOLD_C = Color.valueOf("ffd84a")

/** Draws a strip of ground tiles + optional props in a static "diorama" (menu & camp). */
private fun drawGroundStrip(game: DawnbladeGame, biome: String, scroll: Float, rows: Int = 2) {
    val b = game.batch
    val v = game.view
    val top = Assets.anim("tile_${biome}_top")
    val mid = Assets.anim("tile_${biome}_mid")
    val off = -(scroll % Tile.SIZE)
    val first = (scroll / Tile.SIZE).toInt()
    var i = 0
    var x = off
    while (x < v.w + 16) {
        val h = ((first + i) * 7349) and 0x7fffffff
        for (r in 0 until rows) {
            val reg = if (r == rows - 1) top[h % top.size] else mid[(h + r) % mid.size]
            b.draw(reg.region, Math.round(x).toFloat(), r * Tile.SIZE)
        }
        x += Tile.SIZE; i++
    }
}

// =====================================================================================================================
class MenuScene(game: DawnbladeGame) : Scene(game) {
    private var t = 0f
    private val particles = Particles(500)
    var debugControls = false
    private val settings = SettingsPanel()
    private var confirmNew = false
    private val hasSave = SaveSystem.hasSave()

    override fun show() {
        Audio.playMusic("menu", 2f)
        Audio.playAmbience(null)
        if (debugControls) { settings.open = true; settings.editor.open = true }
    }

    override fun render(dt: Float) {
        t += dt
        val v = game.view
        val scroll = t * 32f
        batch.begin()
        Backdrop.draw(batch, v, "camp", scroll, v.h / 2)
        batch.projectionMatrix = v.screenCam.combined
        drawGroundStrip(game, "forest", scroll)
        // the hero runs towards adventure
        val hf = Assets.anim("hero_sword_run")
        Draw.frame(batch, hf[((t * 12).toInt()) % hf.size], v.w * 0.28f, 32f)
        if (MathUtils.randomBoolean(0.25f)) particles.spawn(v.w * 0.28f - 6, 33f, -40f, 20f, 0.4f, 2f, Pal.dust, 60f)
        if (MathUtils.randomBoolean(0.08f)) particles.spawn(MathUtils.random(v.w), MathUtils.random(30f, v.h * 0.7f), MathUtils.random(-8f, 8f), MathUtils.random(4f, 12f), 4f, 2f, Color.valueOf("ffe68a"), 0f, true)
        // falling leaves drifting with the wind
        if (MathUtils.randomBoolean(0.2f)) particles.spawn(MathUtils.random(v.w + 80f), v.h + 4f, MathUtils.random(-45f, -15f), MathUtils.random(-28f, -12f), 9f,
            MathUtils.random(2f, 3f), if (MathUtils.randomBoolean()) Color.valueOf("e8743b") else Color.valueOf("c8e060"), 3f)
        particles.update(dt)
        Draw.additive(batch) { particles.draw(batch, true) }
        particles.draw(batch, false)
        batch.end()

        batch.projectionMatrix = ui.cam.combined
        batch.begin()
        val logo = Assets.frame("logo")
        val ls = if (ui.w > 520) 2f else 1.5f
        val lw = logo.w * ls
        val ly = ui.h - 30f - logo.h * ls + sin(t * 1.6f) * 3f
        Draw.additive(batch) {
            batch.setColor(1f, 0.7f, 0.3f, 0.35f + 0.1f * sin(t * 2f))
            batch.draw(Assets.frame("fx_glow").region, ui.w / 2 - lw * 0.65f, ly - 30f, lw * 1.3f, logo.h * ls + 60f)
            batch.color = Color.WHITE
        }
        batch.draw(logo.region, ui.w / 2 - lw / 2, ly, lw, logo.h * ls)
        // twinkling sparkles over the title
        Draw.additive(batch) {
            for (i in 0 until 6) {
                val ph = t * 0.9f + i * 0.37f
                val cyc = ph.toInt()
                val loc = ph - cyc
                val hx = ((cyc * 73 + i * 151) % 97) / 97f
                val hy = ((cyc * 37 + i * 89) % 61) / 61f
                val sxp = ui.w / 2 - lw / 2 + 8f + hx * (lw - 16f)
                val syp = ly + 6f + hy * (logo.h * ls - 12f)
                val a = sin(loc * MathUtils.PI)
                val sz = 3f + 7f * a
                batch.setColor(1f, 0.95f, 0.75f, a)
                batch.draw(Assets.white, sxp - sz, syp - 0.5f, sz * 2, 1f)
                batch.draw(Assets.white, sxp - 0.5f, syp - sz, 1f, sz * 2)
                batch.draw(Assets.frame("fx_glow").region, sxp - 5f, syp - 5f, 10f, 10f)
            }
            batch.color = Color.WHITE
        }
        ui.text("Пиксельная action-RPG", 0f, ly - 6f, TITLE_C, align = Align.center, width = ui.w)

        val bw = 190f
        val bx = ui.w / 2 - bw / 2
        var by = ly - 56f
        val interactive = !settings.open && !confirmNew
        if (interactive) {
            if (hasSave) {
                val d = game.data
                if (ui.button("continue", bx, by, bw, 30f, "Продолжить", "ui_button_green", "ui_play", big = true)) {
                    game.data = SaveSystem.load() ?: game.data
                    game.go { CampScene(game) }
                }
                ui.text("Этап ${d.stage} · Ур. героя ${d.level} · ${d.gold} зол.", 0f, by - 6f, DIM_C, align = Align.center, width = ui.w)
                by -= 50f
            }
            if (ui.button("new", bx, by, bw, 28f, "Новая игра", if (hasSave) "ui_button" else "ui_button_green", big = !hasSave)) {
                if (hasSave) confirmNew = true else startNew()
            }
            by -= 36f
            if (ui.button("settings", bx, by, bw, 26f, "Настройки", "ui_button_blue", "ui_gear")) settings.open = true
            if (ui.back) Gdx.app.exit()
        }
        ui.text("v1.0 · вся графика и музыка сгенерированы кодом", 6f, 12f, Color(1f, 1f, 1f, 0.45f))
        if (confirmNew) {
            ui.dim(0.6f)
            val w = 320f; val h = 130f; val x = (ui.w - w) / 2; val y = (ui.h - h) / 2
            ui.panel(x, y, w, h)
            ui.text("Начать заново?", x, y + h - 14, TITLE_C, big = true, align = Align.center, width = w)
            ui.text("Текущий прогресс будет удалён.", x, y + h - 44, Color.WHITE, align = Align.center, width = w)
            if (ui.button("yes", x + 16, y + 14, w / 2 - 24, 28f, "Да", "ui_button_red")) { confirmNew = false; startNew() }
            if (ui.button("no", x + w / 2 + 8, y + 14, w / 2 - 24, 28f, "Нет", "ui_button_green") || ui.back) confirmNew = false
        }
        settings.draw(ui)
        batch.end()
    }

    private fun startNew() {
        game.data = PlayerData().also { it.newGame() }
        SaveSystem.save(game.data)
        game.go { GameScene(game, 1) }
    }
}

// =====================================================================================================================
class CampScene(game: DawnbladeGame, private val debugOpen: String? = null) : Scene(game) {
    private var t = 0f
    private val particles = Particles(300)
    private val items = ItemPanel(game)
    private val shop = ShopPanel(game)
    private val perks = PerkPanel(game)
    private val settings = SettingsPanel()
    private var toast = ""
    private var toastT = 0f

    override fun show() {
        shop.restock()
        Audio.playMusic("camp", 2f)
        Audio.playAmbience("forest")
        SaveSystem.save(data)
        perks.openIfPending()
        when (debugOpen) {
            "shop" -> shop.open = true
            "inv" -> items.show(ItemPanel.Mode.INVENTORY)
            "sell" -> items.show(ItemPanel.Mode.SELL)
            "smith" -> items.show(ItemPanel.Mode.SMITH)
        }
        if (debugOpen != null && debugOpen != "perk") {
            data.inventory.firstOrNull()?.let { if (debugOpen == "shop") shop.sel = data.shop.firstOrNull() else items.sel = it }
        }
        val save = { SaveSystem.save(data) }
        items.onChanged = save
        shop.onChanged = save
        perks.onChanged = save
    }

    private val overlayOpen get() = items.open || shop.open || perks.open || settings.open

    override fun render(dt: Float) {
        t += dt
        val v = game.view
        val cx = v.w / 2
        batch.begin()
        Backdrop.draw(batch, v, "camp", 40f + t * 2f, v.h / 2)
        batch.projectionMatrix = v.screenCam.combined
        drawGroundStrip(game, "forest", 0f)
        val gy = 32f
        Draw.frame(batch, Assets.frame("camp_tent"), cx - 125f, gy)
        Draw.frame(batch, Assets.frame("camp_cart"), cx + 92f, gy)
        Draw.frame(batch, Assets.frame("camp_anvil"), cx + 150f, gy)
        val fire = Assets.anim("camp_fire")
        Draw.frame(batch, fire[((t * 10).toInt()) % fire.size], cx - 30f, gy - 2f)
        val mf = Assets.anim("camp_merchant")
        Draw.frame(batch, mf[((t * 3).toInt()) % mf.size], cx + 55f, gy, flip = true)
        val hf = Assets.anim("hero_${(data.equipped[Slot.WEAPON]?.base?.cls ?: WeaponClass.SWORD).anim}_idle")
        Draw.frame(batch, hf[((t * 5).toInt()) % hf.size], cx - 62f, gy)
        Draw.frame(batch, Assets.frame("chest"), cx - 165f, gy)
        if (MathUtils.randomBoolean(0.35f)) particles.spawn(cx - 30f + MathUtils.random(-5f, 5f), gy + 12f, MathUtils.random(-10f, 10f), MathUtils.random(30f, 60f), 1.2f, 2f, Pal.ember, -10f, true)
        if (MathUtils.randomBoolean(0.05f)) particles.spawn(MathUtils.random(v.w), MathUtils.random(40f, v.h * 0.8f), MathUtils.random(-6f, 6f), MathUtils.random(3f, 9f), 4f, 2f, Color.valueOf("ffe68a"), 0f, true)
        // campfire smoke curling up and leaves drifting down
        if (MathUtils.randomBoolean(0.25f)) particles.spawn(cx - 30f + MathUtils.random(-3f, 3f), gy + 22f, MathUtils.random(-4f, 8f), MathUtils.random(12f, 22f), 3.2f,
            MathUtils.random(3f, 5f), Color(0.45f, 0.42f, 0.5f, 1f), -2f)
        if (MathUtils.randomBoolean(0.08f)) particles.spawn(MathUtils.random(v.w + 60f), v.h + 4f, MathUtils.random(-30f, -10f), MathUtils.random(-20f, -10f), 9f,
            MathUtils.random(2f, 3f), if (MathUtils.randomBoolean()) Color.valueOf("e8743b") else Color.valueOf("c8a040"), 2f)
        particles.update(dt)
        Draw.additive(batch) {
            val fl = 0.85f + 0.15f * sin(t * 11f) * sin(t * 7.3f)
            batch.setColor(1f, 0.55f, 0.2f, 0.55f * fl)
            batch.draw(Assets.frame("fx_glow").region, cx - 30f - 70f, gy - 50f, 140f, 120f)
            particles.draw(batch, true)
            batch.color = Color.WHITE
        }
        particles.draw(batch, false)
        batch.end()

        // ------------------------------------------------------------- UI
        batch.projectionMatrix = ui.cam.combined
        batch.begin()
        val d = data
        val st = d.stats()
        // top bar
        ui.panel(6f, ui.h - 46f, 250f, 40f, dark = true)
        ui.text("Ур. ${d.level}", 14f, ui.h - 13f, TITLE_C, big = true)
        ui.bar(70f, ui.h - 22f, 176f, 5f, d.xp / d.xpToNext().toFloat(), Color.valueOf("7fc8ff"))
        ui.text("Опыт ${d.xp}/${d.xpToNext()}", 70f, ui.h - 30f, DIM_C)
        ui.icon("ui_gold", 260f + 4f, ui.h - 26f, 16f)
        ui.text("${d.gold}", 282f, ui.h - 14f, GOLD_C, big = true)
        ui.icon("icon_potion", 350f, ui.h - 28f, 16f)
        ui.text("${d.potions}/${d.maxPotions()}", 368f, ui.h - 14f, Color.WHITE, big = true)
        ui.text("Лагерь путника", 0f, ui.h - 54f, TITLE_C, big = true, align = Align.center, width = ui.w)
        // next stage card
        val lvTitle = LevelPreview.title(d.stage)
        val boss = d.stage % 5 == 0
        ui.panel(ui.w / 2 - 140f, ui.h - 122f, 280f, 44f, dark = true)
        ui.text("Следующий этап ${d.stage}", ui.w / 2 - 140f, ui.h - 86f, DIM_C, align = Align.center, width = 280f)
        ui.text(lvTitle, ui.w / 2 - 140f, ui.h - 100f, if (boss) Color.valueOf("ff7a6e") else Color.WHITE, align = Align.center, width = 280f)
        if (boss) ui.text("Впереди босс! Запаситесь зельями.", ui.w / 2 - 140f, ui.h - 112f, Color.valueOf("ffb02e"), align = Align.center, width = 280f)
        ui.text("Урон в сек.: ~${st.avgDps.roundToInt()}   Здоровье: ${st.maxHp.roundToInt()}", 0f, ui.h - 134f, DIM_C, align = Align.center, width = ui.w)

        if (!overlayOpen) {
            if (ui.button("menu", ui.w - 30f, ui.h - 30f, 24f, 24f, icon = "ui_home", style = "ui_button_gray")) { SaveSystem.save(d); game.go { MenuScene(game) } }
            if (ui.button("cset", ui.w - 58f, ui.h - 30f, 24f, 24f, icon = "ui_gear", style = "ui_button_gray")) settings.open = true
            val bw = min(130f, (ui.w - 40f) / 5f)
            val by = 8f
            var bx = (ui.w - (bw * 5 + 4 * 6)) / 2
            if (ui.button("buy", bx, by, bw, 30f, "Купить", "ui_button_blue", "ui_gold")) { shop.open = true; shop.sel = null }
            bx += bw + 6
            if (ui.button("sellb", bx, by, bw, 30f, "Продать", "ui_button_blue", "ui_bag")) items.show(ItemPanel.Mode.SELL)
            bx += bw + 6
            if (ui.button("smith", bx, by, bw, 30f, "Кузнец", "ui_button_blue", "ui_anvil")) items.show(ItemPanel.Mode.SMITH)
            bx += bw + 6
            if (ui.button("gear", bx, by, bw, 30f, "Снаряжение", "ui_button_blue", "ui_shield")) items.show(ItemPanel.Mode.INVENTORY)
            bx += bw + 6
            val pulse = 0.85f + 0.15f * sin(t * 4f)
            if (ui.button("go", bx, by, bw, 30f, "В путь!", "ui_button_green", "ui_play", textColor = Color(1f, 1f, pulse, 1f), big = true)) {
                SaveSystem.save(d)
                game.go { GameScene(game, d.stage) }
            }
            // tap the merchant / anvil in the scene
            val scale = game.view.scale / ui.scale
            if (ui.zone("merchant_zone", (cx + 35f) * scale, 32f * scale, 70f * scale, 50f * scale)) { shop.open = true }
            if (ui.zone("anvil_zone", (cx + 135f) * scale, 32f * scale, 30f * scale, 30f * scale)) items.show(ItemPanel.Mode.SMITH)
            val newCount = d.inventory.count { it.isNew }
            if (newCount > 0) ui.text("Новых предметов: $newCount", 0f, 52f, GOLD_C, align = Align.center, width = ui.w)
            if (ui.back) { SaveSystem.save(d); game.go { MenuScene(game) } }
        }
        items.draw(ui)
        shop.draw(ui)
        perks.draw(ui)
        settings.draw(ui)
        if (toastT > 0f) { toastT -= dt; ui.text(toast, 0f, 70f, GOLD_C, align = Align.center, width = ui.w) }
        batch.end()
    }
}

object DebugLog {
    fun log(s: String) = Gdx.app.log("DB", s)
}

object LevelPreview {
    fun title(stage: Int): String {
        val b = Biome.of(stage)
        val loop = (stage - 1) / 15
        val base = if (stage % 5 == 0) "${b.title}: логово босса" else "${b.title} — ${(stage - 1) % 5 + 1}"
        return if (loop > 0) "$base  (НГ+$loop)" else base
    }
}

// =====================================================================================================================
class GameScene(game: DawnbladeGame, val stage: Int) : Scene(game), WorldEvents {
    val world = World(game.data, stage, this)
    private val renderer = WorldRenderer(world, game.view)
    private val controls = Controls()
    private val touch = TouchControls(game.ui)
    private val items = ItemPanel(game).apply { inField = true }
    private val perks = PerkPanel(game)
    private val settings = SettingsPanel()
    private var paused = false
    private var completeT = -1f
    private var deathT = -1f
    private var goldLost = 0
    private var bannerT = 4.5f
    private var bossBanner = ""
    private var bossBannerT = 0f
    private val msgs = ArrayList<Triple<String, Color, Float>>()
    private val tmp = FloatArray(2)
    private var t = 0f
    private var autoPerkT = 0f
    private var ghostHp = 1f
    private var prevFrac = 1f
    private var lastHurtT = -10f

    init {
        items.onChanged = { world.refreshStats() }
        perks.onChanged = { world.refreshStats() }
        if (game.dbgBot) touch.bot = { c -> bot(c) }
        if (System.getenv("DB_MOVE") != null) touch.bot = { c -> moveTest(c) }
    }

    override fun show() {
        Audio.playMusic(world.level.biome.key, 2f)
        Audio.playAmbience(world.level.biome.key)
        touch.reset()
    }

    override fun pause() {
        if (completeT < 0 && deathT < 0) paused = true
    }

    override fun hide() {
        renderer.dispose()   // free the light-map framebuffer
    }

    private val overlay get() = paused || items.open || perks.open || settings.open || completeT >= 0f || deathT >= 0f

    override fun render(dt: Float) {
        t += dt
        if (!overlay) {
            touch.poll(controls)
            world.update(dt, controls)
            controls.clearEdges()
            if (game.dbgGod) world.player.hp = world.stats.maxHp
            if (game.data.pendingLevelUps > 0 && !world.player.dead) {
                autoPerkT += dt
                if (autoPerkT > 0.7f) { perks.openIfPending(); autoPerkT = 0f }
            }
        } else {
            touch.reset()
            // keep particles & juice alive behind overlays
            world.particles.update(dt * 0.3f)
        }
        if (completeT >= 0f) completeT += dt
        if (deathT >= 0f) deathT += dt
        if (game.dbgBot && perks.open && t % 1f < dt) perks.pick(0)
        if (game.dbgBot && completeT > 2f) { DebugLog.log("COMPLETE stage=$stage t=$t kills=${world.kills} lvl=${game.data.level} gold=${game.data.gold}"); completeT = -100f; if (System.getenv("DB_REG") != null) Gdx.app.exit() }
        if (lootTest) lootTestStep(dt)
        if (game.dbgBot && deathT > 1f) { DebugLog.log("DIED stage=$stage t=$t x=${world.player.x}"); deathT = -100f }
        renderer.render(batch)
        drawUi(dt)
    }

    private fun drawUi(dt: Float) {
        batch.projectionMatrix = ui.cam.combined
        batch.begin()
        // floating damage numbers
        for (ft in world.texts) {
            game.view.worldToUi(ft.x, ft.y, ui, tmp)
            val c = ft.color
            ui.text(ft.text, tmp[0] - 150f, tmp[1], Color(c.r, c.g, c.b, ft.alpha), big = ft.big, scl = if (ft.big) ft.pop else 1f, align = Align.center, width = 300f)
        }
        hud(dt)
        if (!overlay && !world.player.dead) touch.draw()
        if (paused && !items.open && !settings.open) pauseMenu()
        items.draw(ui)
        perks.draw(ui)
        settings.draw(ui)
        if (completeT >= 0.8f) completePanel()
        if (deathT >= 0.3f) deathPanel()
        if (ui.back && !items.open && !settings.open && !perks.open && completeT < 0 && deathT < 0) paused = !paused
        batch.end()
    }

    private fun hud(dt: Float) {
        val p = world.player
        val st = world.stats
        val d = game.data
        // health & xp
        val frac = (p.hp / st.maxHp).coerceIn(0f, 1f)
        // delayed "ghost" bar shows the chunk of health just lost
        if (ghostHp < frac) ghostHp = frac else ghostHp = max(frac, ghostHp - dt * (if (t - lastHurtT > 0.5f) 0.6f else 0f))
        if (frac < prevFrac - 0.001f) lastHurtT = t
        prevFrac = frac
        val beat = if (frac < 0.3f) 1f + 0.15f * max(0f, sin(t * 9f)) else 1f
        ui.icon("ui_heart", 8f - (beat - 1f) * 8f, ui.h - 24f - (beat - 1f) * 8f, 16f * beat)
        ui.bar(28f, ui.h - 21f, 130f, 9f, ghostHp, Color(1f, 0.95f, 0.8f, 0.85f))
        ui.rect(28f, ui.h - 21f, 130f * frac, 9f, if (frac < 0.3f) Color.valueOf("ff3a4a") else Color.valueOf("e8434f"))
        ui.rect(28f, ui.h - 13f, 130f * frac, 1f, Color(1f, 1f, 1f, 0.35f))
        ui.text("${p.hp.roundToInt()}/${st.maxHp.roundToInt()}", 28f, ui.h - 12f, Color.WHITE, width = 130f, align = Align.center)
        ui.bar(28f, ui.h - 29f, 130f, 3f, d.xp / d.xpToNext().toFloat(), Color.valueOf("7fc8ff"))
        ui.text("Ур.${d.level}", 162f, ui.h - 12f, TITLE_C)
        ui.icon("ui_gold", 8f, ui.h - 46f, 12f)
        ui.text("${d.gold}", 24f, ui.h - 36f, GOLD_C)
        // pause / bag / potion
        if (!overlay) {
            if (ui.button("pause", ui.w - 32f, ui.h - 32f, 26f, 26f, icon = "ui_pause", style = "ui_button_gray")) paused = true
            if (ui.button("bag", ui.w - 64f, ui.h - 32f, 26f, 26f, icon = "ui_bag", style = "ui_button_gray")) items.show(ItemPanel.Mode.INVENTORY)
            if (ui.button("potion", ui.w - 108f, ui.h - 32f, 38f, 26f, "${d.potions}", "ui_button_red", "icon_potion", enabled = d.potions > 0)) world.usePotion()
            if (d.inventory.any { it.isNew }) ui.rect(ui.w - 42f, ui.h - 12f, 4f, 4f, Color.valueOf("ffe14d"))
        }
        touch.specialFrac = 1f - p.specialCd / max(0.1f, p.specialMax)
        drawMinimap()
        // stage banner
        if (bannerT > 0f) {
            bannerT -= dt
            val a = min(1f, bannerT)
            ui.text(world.level.title.let { if (world.loop > 0) "$it (НГ+${world.loop})" else it }, 0f, ui.h - 60f, Color(1f, 0.92f, 0.7f, a), big = true, align = Align.center, width = ui.w)
            ui.text("Этап $stage", 0f, ui.h - 80f, Color(0.8f, 0.75f, 0.9f, a), align = Align.center, width = ui.w)
            ui.text(if (world.level.isBoss) "Спуститесь в логово и победите босса" else "Найдите дверь выхода — путь петляет вниз",
                0f, ui.h - 94f, Color(1f, 0.88f, 0.4f, a), align = Align.center, width = ui.w)
        }
        // boss bar
        world.boss?.let { b ->
            if (world.bossStarted && !b.dead) {
                val bw = min(300f, ui.w - 300f)
                val bx = (ui.w - bw) / 2
                ui.text(b.title + if (b.phase > 1) "  · фаза ${b.phase}" else "", bx, ui.h - 40f, Color.valueOf("ffb0a0"), width = bw, align = Align.center)
                ui.bar(bx, ui.h - 62f, bw, 8f, b.hp / b.maxHp, Color.valueOf("c8283c"))
                for (ph in listOf(0.66f, 0.33f)) ui.rect(bx + bw * ph, ui.h - 62f, 1f, 8f, Color(0f, 0f, 0f, 0.7f))
            }
        }
        if (bossBannerT > 0f) {
            bossBannerT -= dt
            val a = min(1f, bossBannerT)
            val s = 1f + max(0f, bossBannerT - 2.2f) * 0.6f
            ui.text(bossBanner, 0f, ui.h / 2 + 40f, Color(1f, 0.4f, 0.35f, a), big = true, scl = s.coerceAtMost(2f), align = Align.center, width = ui.w)
        }
        // pickup messages
        var my = ui.h - 64f - world.level.rows * 8f - 10f
        val it = msgs.listIterator()
        while (it.hasNext()) {
            val (txt, c, tt) = it.next()
            val nt = tt - dt
            if (nt <= 0f) { it.remove(); continue }
            it.set(Triple(txt, c, nt))
            ui.text(txt, 8f, my, Color(c.r, c.g, c.b, min(1f, nt)))
            my -= 12f
        }
        if (d.pendingLevelUps > 0 && !perks.open) ui.text("Новый уровень!", 0f, ui.h - 100f, GOLD_C, big = true, align = Align.center, width = ui.w)
        // kill streak counter
        if (world.streak >= 2) {
            val k = world.streak
            val pop = 1f + world.streakPop * world.streakPop * 0.8f
            val heat = (k / 30f).coerceIn(0f, 1f)
            val col = Color(1f, 0.9f - heat * 0.5f, 0.45f - heat * 0.35f, min(1f, world.streakT))
            val sx = ui.w - 120f
            val sy = ui.h - 52f
            ui.text("×$k", sx, sy, col, big = true, scl = (1.4f * pop).coerceAtMost(2.6f), align = Align.right, width = 110f)
            ui.text("СЕРИЯ", sx, sy - 26f, Color(1f, 1f, 1f, min(1f, world.streakT) * 0.8f), align = Align.right, width = 110f)
            ui.bar(sx + 50f, sy - 42f, 60f, 3f, world.streakT / 2.6f, col)
        }
    }

    private fun drawMinimap() {
        val lv = world.level
        val cw = 9f
        val ch = 6f
        val gap = 2f
        val mw = lv.cols * (cw + gap) + 6f
        val mh = lv.rows * (ch + gap) + 6f
        val ox = 6f
        val oy = ui.h - 52f - mh
        ui.rect(ox, oy, mw, mh, Color(0.05f, 0.03f, 0.09f, 0.6f))
        ui.rect(ox, oy + mh - 1f, mw, 1f, Color(1f, 1f, 1f, 0.15f))
        val hint = t > 90f
        val blink = (t * 3f).toInt() % 2 == 0
        fun cell(rm: Room): Pair<Float, Float> = (ox + 3f + rm.c * (cw + gap)) to (oy + 3f + (lv.rows - 1 - rm.r) * (ch + gap))
        for (rm in lv.rooms) {
            if (!rm.active) continue
            val showExit = rm === lv.exitRoom && (rm.seen || hint)
            if (!rm.seen && !showExit) continue
            val (cx, cy) = cell(rm)
            val col = when (rm.type) {
                RoomType.TREASURE -> Color.valueOf("ffd84a")
                RoomType.SHRINE -> Color.valueOf("5fe0e8")
                RoomType.AMBUSH -> Color.valueOf("ff6a6a")
                RoomType.EXIT, RoomType.ARENA -> Color.valueOf("7aff8a")
                RoomType.START -> Color.valueOf("c8b8ff")
                else -> Color.valueOf("8a84a8")
            }
            if (rm.visited) {
                ui.rect(cx, cy, cw, ch, Color(col.r, col.g, col.b, 0.85f))
                // doorways towards neighbours
                if (rm.openR) ui.rect(cx + cw, cy + 2f, gap, 2f, Color(1f, 1f, 1f, 0.6f))
                if (rm.shaftD >= 0) ui.rect(cx + cw / 2 - 1f, cy - gap, 2f, gap, Color(1f, 1f, 1f, 0.6f))
            } else {
                ui.rect(cx, cy, cw, 1f, Color(col.r, col.g, col.b, 0.6f)); ui.rect(cx, cy + ch - 1f, cw, 1f, Color(col.r, col.g, col.b, 0.6f))
                ui.rect(cx, cy, 1f, ch, Color(col.r, col.g, col.b, 0.6f)); ui.rect(cx + cw - 1f, cy, 1f, ch, Color(col.r, col.g, col.b, 0.6f))
            }
            if (showExit && (rm.seen || blink)) {
                ui.rect(cx + cw / 2 - 1.5f, cy + 1f, 3f, ch - 2f, Color.valueOf("ffe14d"))
            }
            if (rm === world.currentRoom && blink) {
                ui.rect(cx - 1f, cy - 1f, cw + 2f, 1f, Color.WHITE); ui.rect(cx - 1f, cy + ch, cw + 2f, 1f, Color.WHITE)
                ui.rect(cx - 1f, cy - 1f, 1f, ch + 2f, Color.WHITE); ui.rect(cx + cw, cy - 1f, 1f, ch + 2f, Color.WHITE)
            }
        }
        if (hint && lv.exitRoom?.seen == false && blink) ui.text("Ищите дверь (жёлтая метка)", ox, oy - 4f, Color.valueOf("ffe14d"))
    }

    private fun pauseMenu() = ui.animated("pause", 0.6f) { pauseInner() }

    private fun pauseInner() {
        val w = 240f; val h = 232f; val x = (ui.w - w) / 2; val y = (ui.h - h) / 2
        ui.panel(x, y, w, h)
        ui.text("Пауза", x, y + h - 12, TITLE_C, big = true, align = Align.center, width = w)
        var by = y + h - 64f
        if (ui.button("resume", x + 20, by, w - 40, 28f, "Продолжить", "ui_button_green", "ui_play")) { paused = false; touch.reset() }
        by -= 36f
        if (ui.button("p_gear", x + 20, by, w - 40, 26f, "Снаряжение", "ui_button_blue", "ui_bag")) items.show(ItemPanel.Mode.INVENTORY)
        by -= 34f
        if (ui.button("p_set", x + 20, by, w - 40, 26f, "Настройки", "ui_button_blue", "ui_gear")) settings.open = true
        by -= 34f
        if (ui.button("p_camp", x + 20, by, w - 40, 26f, "Вернуться в лагерь", "ui_button", "ui_home")) {
            SaveSystem.save(game.data); game.go { CampScene(game) }
        }
        by -= 34f
        if (ui.button("p_menu", x + 20, by, w - 40, 26f, "Главное меню", "ui_button_gray")) {
            SaveSystem.save(game.data); game.go { MenuScene(game) }
        }
    }

    private fun completePanel() {
        ui.dim(min(0.6f, (completeT - 0.8f) * 2f))
        val w = 320f; val h = 200f; val x = (ui.w - w) / 2; val y = (ui.h - h) / 2
        ui.panel(x, y, w, h)
        val finalWin = stage % 15 == 0
        ui.text(if (finalWin) "Король-Лич повержен!" else if (world.level.isBoss) "Босс повержен!" else "Этап пройден!", x, y + h - 12, TITLE_C, big = true, align = Align.center, width = w)
        var ly = y + h - 44f
        ui.text("Врагов побеждено: ${world.kills}", x + 30, ly, Color.WHITE); ly -= 14f
        ui.text("Золота собрано: ${world.goldEarned}", x + 30, ly, GOLD_C); ly -= 14f
        ui.text("Предметов найдено: ${world.itemsFound}", x + 30, ly, Color.valueOf("9fd8ff")); ly -= 14f
        if (finalWin) ui.text("Мир спасён... но тьма возвращается сильнее. Впереди Новая игра+ с лучшей добычей!", x + 20, ly - 2, Color.valueOf("ffb02e"), width = w - 40, wrap = true)
        if (completeT > 1.3f && ui.button("to_camp", x + 40, y + 14, w - 80, 30f, "В лагерь", "ui_button_green", "ui_play", big = true)) game.go { CampScene(game) }
    }

    private fun deathPanel() {
        ui.dim(min(0.65f, deathT))
        val w = 300f; val h = 160f; val x = (ui.w - w) / 2; val y = (ui.h - h) / 2
        ui.panel(x, y, w, h)
        ui.text("Вы пали...", x, y + h - 12, Color.valueOf("ff7a6e"), big = true, align = Align.center, width = w)
        ui.text("Вы потеряли $goldLost золота, но сохранили\nвсё снаряжение и опыт.", x + 14, y + h - 46, Color.WHITE, width = w - 28, align = Align.center, wrap = true)
        if (deathT > 0.9f && ui.button("death_camp", x + 30, y + 16, w - 60, 30f, "Вернуться в лагерь", "ui_button_green", "ui_home", big = true)) game.go { CampScene(game) }
    }

    // ------------------------------------------------------------------ events
    override fun onLevelComplete() {
        completeT = 0f
        val d = game.data
        d.stage = stage + 1
        d.maxStage = max(d.maxStage, d.stage)
        SaveSystem.save(d)
    }

    override fun onPlayerDied() {
        deathT = 0f
        val d = game.data
        goldLost = (d.gold * 0.2f).roundToInt()
        d.gold -= goldLost
        d.deaths++
        SaveSystem.save(d)
        Audio.playMusic("camp", 3f)
    }

    override fun onLevelUp() {
        msgs.add(0, Triple("Уровень повышен! Ур. ${game.data.level}", GOLD_C, 3f))
        world.refreshStats()
    }

    override fun onBossStart(name: String) {
        Audio.playMusic("boss", 1.2f)
        bossBanner = name
        bossBannerT = 3f
    }

    override fun onBossDefeated() {
        Audio.playMusic(world.level.biome.key, 3f)
        msgs.add(0, Triple("Портал открыт! Соберите добычу.", Color.valueOf("7ff0ff"), 5f))
    }

    override fun onMessage(text: String, color: Color) {
        val i = msgs.indexOfFirst { it.first == text }
        if (i >= 0) { msgs[i] = Triple(text, color, 3f); return }
        msgs.add(0, Triple(text, color, 3f))
        while (msgs.size > 6) msgs.removeAt(msgs.size - 1)
    }

    // ------------------------------------------------------------------ test bot (desktop only)
    private var mt = 0f
    private var mLog = 0f
    private var wallHold = 0f
    private var prevJump = false
    private fun moveTest(c: Controls) {
        val dt = 1f / 60f
        mt += dt
        val p = world.player
        c.moveX = 0f; c.jump = false; c.jumpHeld = false; c.dash = false; c.attack = false; c.down = false
        when {
            mt < 1.0f -> c.moveX = 1f
            mt < 1.3f -> c.moveX = -1f                       // skid
            mt < 1.5f -> c.moveX = 1f
            mt < 1.52f -> { c.moveX = 1f; c.dash = true }     // roll
            mt < 1.7f -> c.moveX = 1f
            mt < 1.72f -> { c.moveX = 1f; c.jump = true; c.jumpHeld = true }   // roll-jump
            mt < 2.1f -> { c.moveX = 1f; c.jumpHeld = true }
            else -> {
                // free run with wall slides / wall jumps
                c.moveX = 1f
                if (p.wallDir != 0 && !p.onGround) {
                    wallHold += dt
                    c.moveX = p.wallDir.toFloat()
                    if (wallHold > 0.25f) { c.jump = !prevJump; c.jumpHeld = true; wallHold = 0f }
                } else wallHold = 0f
                val wall = world.solidAt(p.x + 10f * p.facing, p.y + 8f)
                if (wall && p.onGround) { c.jump = !prevJump; c.jumpHeld = true }
                if (p.vy > 0) c.jumpHeld = true
                if (mt % 3f < dt) c.dash = true
            }
        }
        prevJump = c.jump
        mLog += dt
        if (mLog >= 0.1f) { mLog = 0f; DebugLog.log(String.format("t=%.1f st=%s anim=%s x=%.0f vx=%.0f vy=%.0f g=%s wall=%d slide=%s h=%.0f s=%.2f/%.2f", mt, p.state, p.anim, p.x, p.vx, p.vy, p.onGround, p.wallDir, p.wallSliding, p.h, p.sx, p.sy)) }
    }

    // debug: drop loot at the far-away exit door and log how it reaches the hero
    private val lootTest = System.getenv("DB_LOOTTEST") != null
    private var lootT = 0f
    private var lootStep = 0
    private fun lootTestStep(dt: Float) {
        lootT += dt
        val lv = world.level
        if (lootStep == 0 && lootT > 1f) {
            lootStep = 1
            repeat(10) { world.dropGold(lv.portalX + it * 6f, lv.portalY + 10f, 60) }
            repeat(3) { world.dropItem(lv.portalX, lv.portalY + 12f, Rarity.EPIC) }
            world.pickups.add(Pickup(world, Pickup.Kind.POTION, lv.portalX, lv.portalY + 10f))
            DebugLog.log("LOOT dropped at ${lv.portalX.toInt()},${lv.portalY.toInt()} hero ${world.player.x.toInt()},${world.player.y.toInt()} gold=${data.gold} items=${data.inventory.size} potions=${data.potions} left=${world.pickups.size}")
        } else if (lootStep >= 1 && lootT > lootStep + 1f) {
            lootStep++
            DebugLog.log("LOOT t=${lootT.toInt()} gold=${data.gold} items=${data.inventory.size} potions=${data.potions} left=${world.pickups.size} flying=${world.pickups.count { it.homing }}")
        }
    }

    private var botJumpT = 0f
    private var botLogT = 0f
    private var navPath: List<Int> = emptyList()
    private var navIdx = 0
    private var navReplan = 0f
    private var navStuck = 0f
    private var navLastX = 0f
    private var navLastY = 0f
    private var navDropT = 0f
    private var botFight = 0f
    private var navJumpGoal = -1f

    /** Debug bot: follows a BFS path through the room maze to the exit door, fighting on the way. */
    private fun navigate(c: Controls): Boolean {
        val p = world.player
        val lv = world.level
        navReplan -= 1f / 60f
        val ptx = (p.x / Tile.SIZE).toInt()
        val pty = ((p.y + 2f) / Tile.SIZE).toInt()
        if ((navReplan <= 0f || navIdx >= navPath.size) && p.onGround && LevelCheck.isStand(lv, ptx, pty)) {
            navReplan = 1.2f
            val gx = (world.portal?.x ?: lv.portalX) / Tile.SIZE
            val gy = (world.portal?.y ?: lv.portalY) / Tile.SIZE
            navPath = LevelCheck.path(lv, ptx, pty, gx.toInt(), gy.toInt())
            navIdx = 0
        }
        if (navPath.isEmpty()) return false
        // advance along the path while we are at (or past) the next node
        while (navIdx < navPath.size - 1) {
            val n = navPath[navIdx]
            val nx = n % lv.w
            val ny = n / lv.w
            if (abs(nx - ptx) <= 0 && abs(ny - pty) <= 0 && p.onGround) navIdx++ else break
        }
        val tgt = navPath[min(navIdx, navPath.size - 1)]
        val tx = tgt % lv.w
        val ty = tgt / lv.w
        val dxp = tx * Tile.SIZE + 8f - p.x
        val dy = ty - pty
        c.moveX = if (abs(dxp) > 3f) Math.signum(dxp) else 0f
        // a lower node is reached by walking off an edge, and that edge can lie away from the node
        // (drop into a shaft, then drift back under the floor): head for an edge the fall can steer from
        if (dy < 0 && p.onGround && lv.get(ptx, pty - 1) == Tile.SOLID) {
            val best = listOf(-1, 1).map { d -> d to edgeDist(lv, ptx, pty, d) }
                .filter { (d, e) -> e < 99 && abs(ptx + d * e - tx) <= 4 }
                .minByOrNull { (d, e) -> abs(ptx + d * e - tx) * 2 + e }
            if (best != null) c.moveX = best.first.toFloat()
        }
        val targetY = ty * Tile.SIZE
        // a higher node behind a ceiling: step into the nearest open column (a shaft), jump inside it, then step over
        if (p.onGround && botJumpT <= 0f) navShaftJump = false
        var shaft = false
        if (dy > 0 && p.y < targetY - 2f && !openAbove(lv, ptx, pty, ty)) {
            val col = (1..4).flatMap { listOf(ptx + it, ptx - it) }.firstOrNull { openAbove(lv, it, pty, ty) }
            if (col != null) {
                shaft = true
                val cx = col * Tile.SIZE + 8f
                c.moveX = if (abs(cx - p.x) > 2f) Math.signum(cx - p.x) else 0f
                val inside = abs(p.x - cx) <= Tile.SIZE / 2f - p.w / 2f + 1f
                if (inside && !navShaftJump && (p.coyote > 0f || p.jumpsLeft > 0 || p.onGround)) {
                    c.jump = true; c.jumpHeld = true; botJumpT = 0.3f; navJumpGoal = targetY; navShaftJump = true
                }
                if (!p.onGround) c.jumpHeld = true
            }
        }
        if (!shaft && dy > 0 && p.onGround && abs(dxp) < 16f * (dy + 3)) { c.jump = botJumpT <= 0f; c.jumpHeld = true; botJumpT = 0.25f; navJumpGoal = targetY }
        if (!p.onGround && p.y < navJumpGoal + 2f) {
            c.jumpHeld = true
            if (p.vy < 60f && botJumpT <= 0f && p.jumpsLeft > 0) { c.jump = true; botJumpT = 0.3f }
        }
        if (p.onGround && dy <= 0) navJumpGoal = -1f
        if (dy < 0 && p.onGround && abs(dxp) < 10f && lv.get(ptx, pty - 1) == Tile.PLAT) { c.down = true; c.jump = navDropT <= 0f; navDropT = 0.4f }
        if (p.state == Player.State.LEDGE) { c.jump = true }
        navDropT -= 1f / 60f
        // unstick: if no progress for a while, jump and replan
        if (abs(p.x - navLastX) + abs(p.y - navLastY) < 0.5f) navStuck += 1f / 60f else navStuck = 0f
        navLastX = p.x; navLastY = p.y
        if (navStuck > 0.8f) { c.jump = true; c.jumpHeld = true; navReplan = 0f; navStuck = 0f; if (MathUtils.randomBoolean()) c.moveX = -c.moveX }
        return true
    }

    private var navShaftJump = false

    /** No solid tile in column x from row y0 up to one row above y1 (one-way platforms can be jumped through). */
    private fun openAbove(lv: LevelData, x: Int, y0: Int, y1: Int): Boolean {
        for (y in y0..y1 + 1) if (lv.solid(x, y)) return false
        return true
    }

    /** Tiles to walk from x0 in direction d before the floor ends (99: a wall comes first or no edge nearby). */
    private fun edgeDist(lv: LevelData, x0: Int, y: Int, d: Int): Int {
        var x = x0
        for (k in 1..10) {
            x += d
            if (lv.solid(x, y) || lv.solid(x, y + 1)) return 99
            val g = lv.get(x, y - 1)
            if (g != Tile.SOLID && g != Tile.PLAT) return k
        }
        return 99
    }

    private fun bot(c: Controls) {
        val p = world.player
        botLogT += 1f / 60f
        if (botLogT > 5f) { botLogT = 0f; DebugLog.log("t=${t.toInt()} x=${p.x.toInt()} y=${p.y.toInt()} room=${world.currentRoom?.let { "${it.c},${it.r} ${it.type}" }} hp=${p.hp.toInt()} st=${p.state} enemies=${world.enemies.size} path=${navIdx}/${navPath.size}${world.boss?.let { " boss=${it.hp.toInt()}/${it.maxHp.toInt()} ph=${it.phase}" } ?: ""} fps=${Gdx.graphics.framesPerSecond}") }
        botJumpT -= 1f / 60f
        c.moveX = 1f
        val navOk = navigate(c)
        val near = world.enemies.firstOrNull { it.alive && abs(it.x - p.x) < 45f && abs(it.cy - p.cy) < 40f }
        val bossNear = world.boss?.let { world.bossStarted && !it.dead && abs(it.x - p.x) < 60f } ?: false
        if (near != null) botFight += 1f / 60f else botFight = 0f
        if (near != null && botFight > 3.5f) {
            // stuck trading blows with a tank: roll through it and keep going
            c.dash = true
            if (botFight > 4.2f) botFight = 0f
        } else if (near != null || bossNear) {
            c.moveX = if (near != null) Math.signum(near.x - p.x) * 0.2f else Math.signum(world.boss!!.x - p.x) * 0.2f
            c.attack = true
        }
        world.boss?.let { b -> if (world.bossStarted && !b.dead && !bossNear) { c.moveX = Math.signum(b.x - p.x); c.attack = abs(b.x - p.x) < 90f } }
        if (!navOk) {
            val wall = world.solidAt(p.x + 10f, p.y + 8f) || world.solidAt(p.x + 10f, p.y + 20f)
            val gap = !world.standable(p.x + 14f, p.y - 4f) && p.onGround
            if ((wall || gap) && botJumpT <= 0f) { c.jump = true; c.jumpHeld = true; botJumpT = 0.25f }
            if (p.vy > 0) c.jumpHeld = true
        }
        if (MathUtils.randomBoolean(0.004f)) c.dash = true
        if (p.specialCd <= 0f && (near != null || bossNear)) c.special = true
        if (p.hp < world.stats.maxHp * 0.35f) c.potion = true
    }
}
