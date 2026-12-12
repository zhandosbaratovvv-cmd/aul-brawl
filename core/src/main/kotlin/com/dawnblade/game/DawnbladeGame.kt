package com.dawnblade.game

import com.badlogic.gdx.ApplicationAdapter
import com.badlogic.gdx.Gdx
import com.badlogic.gdx.Input
import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.graphics.GL20
import com.badlogic.gdx.graphics.Pixmap
import com.badlogic.gdx.graphics.PixmapIO
import com.badlogic.gdx.graphics.g2d.SpriteBatch
import java.util.zip.Deflater
import kotlin.math.min

abstract class Scene(val game: DawnbladeGame) {
    val ui get() = game.ui
    val batch get() = game.batch
    val data get() = game.data
    open fun show() {}
    abstract fun render(dt: Float)
    open fun resize(w: Int, h: Int) {}
    open fun hide() {}
    open fun pause() {}
}

class DawnbladeGame : ApplicationAdapter() {
    lateinit var batch: SpriteBatch
    lateinit var ui: UI
    val view = PixelView()
    var data = PlayerData()
    var scene: Scene? = null
    private var pending: (() -> Scene)? = null
    private var fade = 1f
    private var fadeOut = false
    private var time = 0f
    private var shotIdx = 0

    // ---- desktop test hooks (env variables; ignored on Android)
    private val dbgScene = env("DB_SCENE")
    private val dbgShots = env("DB_SHOTS")?.split(",")?.mapNotNull { it.toFloatOrNull() } ?: emptyList()
    private val dbgOut = env("DB_OUT") ?: "."
    private val dbgQuit = env("DB_QUIT")?.toFloatOrNull()
    val dbgBot = env("DB_BOT") != null
    val dbgGod = env("DB_GOD") != null

    private fun env(k: String): String? = try { System.getenv(k) } catch (e: Exception) { null }

    override fun create() {
        Gdx.input.setCatchKey(Input.Keys.BACK, true)
        batch = SpriteBatch(4000)
        ui = UI(batch)
        Assets.load()
        Audio.load()
        SaveSystem.loadSettings()
        data = SaveSystem.load() ?: PlayerData().also { it.newGame() }
        Gdx.input.inputProcessor = ui
        resize(Gdx.graphics.width, Gdx.graphics.height)
        env("DB_CHECK")?.let { spec ->
            val parts = spec.split("-").map { it.trim().toInt() }
            for (st in parts[0]..parts.last()) {
                val t0 = System.currentTimeMillis()
                val lv = LevelGen.generate(st)
                val t1 = System.currentTimeMillis()
                val err = LevelCheck.check(lv)
                val rooms = lv.rooms.count { it.active }
                DebugLog.log("CHECK stage=$st grid=${lv.cols}x${lv.rows} rooms=$rooms spawns=${lv.spawns.size} gen=${t1 - t0}ms -> ${err ?: "OK"}")
                Gdx.files.absolute("$dbgOut/map_$st.txt").writeString(LevelCheck.dump(lv), false)
            }
            Gdx.app.exit()
            return
        }
        scene = when {
            dbgScene == null -> MenuScene(this)
            dbgScene == "camp" -> CampScene(this)
            dbgScene == "controls" -> MenuScene(this).apply { debugControls = true }
            dbgScene.startsWith("game") -> {
                val st = dbgScene.substringAfter(":", "1").toIntOrNull() ?: 1
                data.stage = st
                if (env("DB_GEAR") != null) debugGear(st)
                env("DB_WEAPON")?.toIntOrNull()?.let { data.equipped[Slot.WEAPON] = ItemGen.generate(st, Rarity.LEGENDARY, Slot.WEAPON, it) }
                GameScene(this, st)
            }
            dbgScene.startsWith("shop") || dbgScene.startsWith("sell") || dbgScene.startsWith("inv") || dbgScene.startsWith("smith") || dbgScene.startsWith("perk") -> {
                debugGear(4)
                CampScene(this, dbgScene)
            }
            else -> MenuScene(this)
        }
        scene!!.show()
    }

    private fun debugGear(st: Int) {
        data.level = 3 + st
        data.gold = 2500
        val n = System.getenv("DB_INV")?.toIntOrNull() ?: 14
        for (i in 0 until n) data.inventory.add(ItemGen.generate(st, Rarity.values()[i % 4]))
        data.equipped[Slot.ARMOR] = ItemGen.generate(st, Rarity.RARE, Slot.ARMOR)
        data.equipped[Slot.WEAPON] = ItemGen.generate(st, Rarity.EPIC, Slot.WEAPON)
        if (dbgScene?.startsWith("perk") == true) data.pendingLevelUps = 1
    }

    fun go(next: () -> Scene) {
        if (pending != null) return
        pending = next
        fadeOut = true
    }

    override fun resize(width: Int, height: Int) {
        if (width <= 0 || height <= 0) return
        ui.resize(width, height)
        view.resize(width, height)
        scene?.resize(width, height)
    }

    override fun render() {
        val dt = min(Gdx.graphics.deltaTime, 1f / 30f)
        time += dt
        Audio.update(dt)
        Gdx.gl.glClearColor(0.05f, 0.03f, 0.08f, 1f)
        Gdx.gl.glClear(GL20.GL_COLOR_BUFFER_BIT)
        ui.begin()
        if (fadeOut || fade > 0.5f) { ui.pressed = false; ui.released = false; ui.back = false }
        scene?.render(dt)
        // transition overlay
        if (fadeOut) {
            fade = min(1f, fade + dt * 3.2f)
            if (fade >= 1f) {
                scene?.hide()
                scene = pending!!.invoke()
                pending = null
                fadeOut = false
                scene!!.resize(Gdx.graphics.width, Gdx.graphics.height)
                scene!!.show()
            }
        } else if (fade > 0f) fade = maxOf(0f, fade - dt * 2.6f)
        if (fade > 0f) {
            batch.projectionMatrix = ui.cam.combined
            batch.begin()
            ui.rect(0f, 0f, ui.w, ui.h, Color(0.02f, 0.01f, 0.04f, fade))
            batch.end()
        }
        ui.end()
        debugHooks()
    }

    private fun debugHooks() {
        if (shotIdx < dbgShots.size && time >= dbgShots[shotIdx]) {
            val w = Gdx.graphics.backBufferWidth
            val h = Gdx.graphics.backBufferHeight
            val pm = Pixmap.createFromFrameBuffer(0, 0, w, h)
            PixmapIO.writePNG(Gdx.files.absolute("$dbgOut/shot_${shotIdx}.png"), pm, Deflater.DEFAULT_COMPRESSION, true)
            pm.dispose()
            shotIdx++
        }
        if (dbgQuit != null && time >= dbgQuit) Gdx.app.exit()
    }

    fun saveNow() {
        if (scene !is MenuScene) SaveSystem.save(data)
        SaveSystem.saveSettings()
    }

    override fun pause() {
        saveNow()
        scene?.pause()
        Audio.pauseAll()
    }

    override fun resume() {
        Audio.resumeAll()
    }

    override fun dispose() {
        saveNow()
        Audio.dispose()
        Assets.dispose()
        batch.dispose()
    }
}
