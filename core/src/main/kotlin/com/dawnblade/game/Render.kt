package com.dawnblade.game

import com.badlogic.gdx.Gdx
import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.graphics.GL20
import com.badlogic.gdx.graphics.OrthographicCamera
import com.badlogic.gdx.graphics.Pixmap
import com.badlogic.gdx.graphics.Texture
import com.badlogic.gdx.graphics.g2d.TextureRegion
import com.badlogic.gdx.graphics.glutils.FrameBuffer
import com.badlogic.gdx.graphics.g2d.SpriteBatch
import com.badlogic.gdx.math.MathUtils
import com.badlogic.gdx.math.Vector3
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin

/** Pixel-perfect world camera: integer scale so the visible height is 180..~215 world pixels. */
class PixelView {
    val cam = OrthographicCamera()
    val screenCam = OrthographicCamera()
    var scale = 1f
    var w = 320f
    var h = 180f

    fun resize(sw: Int, sh: Int) {
        scale = max(1f, floor(sh / 180f))
        w = sw / scale
        h = sh / scale
        cam.setToOrtho(false, w, h)
        screenCam.setToOrtho(false, w, h)
    }

    fun look(x: Float, y: Float) {
        // snap to the screen-pixel grid to avoid shimmering
        cam.position.set(Math.round(x * scale) / scale, Math.round(y * scale) / scale, 0f)
        cam.update()
    }

    private val v = Vector3()
    fun worldToUi(x: Float, y: Float, ui: UI, out: FloatArray) {
        v.set(x, y, 0f)
        cam.project(v, 0f, 0f, Gdx.graphics.width.toFloat(), Gdx.graphics.height.toFloat())
        out[0] = v.x / ui.scale
        out[1] = v.y / ui.scale
    }
}

object Backdrop {
    private val factors = floatArrayOf(0f, 0.12f, 0.3f, 0.55f)

    /** Draws the 4 parallax layers in screen space of the given view (world pixel units). */
    fun draw(b: SpriteBatch, view: PixelView, biome: String, camX: Float, camY: Float, minY: Float = 0f) {
        b.projectionMatrix = view.screenCam.combined
        val layers = Assets.bg[biome] ?: return
        val vh = view.h
        val vw = view.w
        for (i in 0..3) {
            val tex = layers[i]
            val tw = tex.width.toFloat()
            val th = tex.height.toFloat()
            if (i == 0) {
                b.draw(tex, 0f, 0f, vw, vh)
                continue
            }
            val f = factors[i]
            // vertical parallax: layers sink slightly as the camera rises
            val baseY = if (biome == "cave" || biome == "castle") ((vh - th) / 2).coerceAtMost(0f) else 0f
            val y = baseY - ((camY - minY) * f * 0.25f).coerceIn(0f, th * 0.15f)
            // manual horizontal tiling (NPOT textures can't use GL_REPEAT on every GLES2 device)
            val off = ((camX * f) % tw + tw) % tw
            var x = -Math.round(off).toFloat()
            while (x < vw) {
                b.draw(tex, x, y, tw, th)
                x += tw
            }
        }
    }
}

/** Light map: an off-screen buffer cleared to the ambient colour, lights added on top, multiplied over the scene. */
class LightMap {
    private var fbo: FrameBuffer? = null
    private var region: TextureRegion? = null
    private var fw = 0
    private var fh = 0
    var ok = true
    private var texOrNull: Texture? = null
    val tex: Texture
        get() = texOrNull ?: Texture(Gdx.files.internal("gfx/light.png")).apply {
            setFilter(Texture.TextureFilter.Linear, Texture.TextureFilter.Linear)
            texOrNull = this
        }

    private fun ensure(w: Int, h: Int) {
        if (fbo != null && w == fw && h == fh) return
        fbo?.dispose()
        fbo = try {
            FrameBuffer(Pixmap.Format.RGBA8888, w, h, false)
        } catch (e: Exception) {
            try { FrameBuffer(Pixmap.Format.RGB565, w, h, false) } catch (e2: Exception) { ok = false; null }
        }
        fw = w; fh = h
        fbo?.let {
            it.colorBufferTexture.setFilter(Texture.TextureFilter.Linear, Texture.TextureFilter.Linear)
            region = TextureRegion(it.colorBufferTexture).apply { flip(false, true) }
        }
    }

    fun render(b: SpriteBatch, view: PixelView, ambient: Color, lights: (SpriteBatch) -> Unit) {
        if (!ok) return
        ensure(max(1, view.w.toInt()), max(1, view.h.toInt()))
        val f = fbo ?: return
        f.begin()
        Gdx.gl.glClearColor(ambient.r, ambient.g, ambient.b, 1f)
        Gdx.gl.glClear(GL20.GL_COLOR_BUFFER_BIT)
        b.projectionMatrix = view.cam.combined
        b.setBlendFunction(GL20.GL_SRC_ALPHA, GL20.GL_ONE)
        b.begin()
        lights(b)
        b.end()
        b.setBlendFunction(GL20.GL_SRC_ALPHA, GL20.GL_ONE_MINUS_SRC_ALPHA)
        f.end()
        // multiply the light map over everything drawn so far
        b.projectionMatrix = view.screenCam.combined
        b.setBlendFunction(GL20.GL_DST_COLOR, GL20.GL_ZERO)
        b.begin()
        b.color = Color.WHITE
        b.draw(region, 0f, 0f, view.w, view.h)
        b.end()
        b.setBlendFunction(GL20.GL_SRC_ALPHA, GL20.GL_ONE_MINUS_SRC_ALPHA)
    }

    fun light(b: SpriteBatch, x: Float, y: Float, r: Float, cr: Float, cg: Float, cb: Float, a: Float) {
        b.setColor(cr, cg, cb, a)
        b.draw(tex, x - r, y - r, r * 2, r * 2)
    }

    fun dispose() {
        fbo?.dispose()
        fbo = null
        texOrNull?.dispose()
        texOrNull = null
    }
}

class WorldRenderer(val world: World, val view: PixelView) {
    private val lv = world.level
    private val biome = lv.biome.key
    private val tTop = Assets.anim("tile_${biome}_top")
    private val tMid = Assets.anim("tile_${biome}_mid")
    private val tL = Assets.frame("tile_${biome}_sideL")
    private val tR = Assets.frame("tile_${biome}_sideR")
    private val tB = Assets.frame("tile_${biome}_bottom")
    private val tPlat = Assets.frame("tile_${biome}_plat")
    private val tSpike = Assets.frame("tile_${biome}_spike")
    private val tUnder = Assets.frame("tile_${biome}_under")
    private val tLipL = Assets.frame("tile_${biome}_lipL")
    private val tLipR = Assets.frame("tile_${biome}_lipR")
    private val bgw = Assets.anim("bgwall_$biome")
    private val aoL = Assets.frame("ao_l")
    private val aoR = Assets.frame("ao_r")
    private val aoT = Assets.frame("ao_t")
    private val aoB = Assets.frame("ao_b")
    private val glow = Assets.frame("fx_glow")
    private val beam = Assets.frame("fx_beam")
    private val laser = Assets.frame("fx_laser")
    private val scythe = Assets.frame("proj_scythe")
    private val doorAnim = Assets.anim("exit_door")
    val lights = LightMap()
    private val amb = Color()
    private var x0 = 0f
    private var x1 = 0f
    private var y0 = 0f
    private var y1 = 0f

    fun render(b: SpriteBatch) {
        val shakeX = if (world.shake > 0f) MathUtils.random(-1f, 1f) * world.shake * world.shake * 6f else 0f
        val shakeY = if (world.shake > 0f) MathUtils.random(-1f, 1f) * world.shake * world.shake * 6f else 0f
        world.viewW = view.w
        world.viewH = view.h
        val camX = world.camX + shakeX
        val camY = world.camY + shakeY
        x0 = camX - view.w / 2 - 32
        x1 = camX + view.w / 2 + 32
        y0 = camY - view.h / 2 - 32
        y1 = camY + view.h / 2 + 48

        // ---------------------------------------------------------------- pass 1: the scene
        b.begin()
        Backdrop.draw(b, view, biome, camX, camY, view.h / 2)
        drawRays(b, camX)
        view.look(camX, camY)
        b.projectionMatrix = view.cam.combined
        drawBackWalls(b)
        for (d in lv.decos) {
            if (d.front || d.x < x0 - 40 || d.x > x1 + 40 || d.y < y0 - 60 || d.y > y1 + 60) continue
            drawDeco(b, d)
        }
        drawTiles(b)
        world.portal?.let { p -> Draw.frame(b, doorAnim[((world.time * 8).toInt()) % doorAnim.size], p.x, p.y) }
        for (c in world.chests) if (c.x in x0..x1 && c.y in y0..y1) Draw.frame(b, c.frame(), c.x, c.y)
        drawHazards(b)
        drawPickups(b)
        for (e in world.enemies) if (e.x in x0..x1 && e.y in y0 - 40..y1) drawEnemy(b, e)
        world.boss?.let { drawBoss(b, it) }
        drawPlayer(b)
        for (p in world.projectiles) if (p.x in x0..x1 && p.y in y0..y1) drawProjectile(b, p)
        for (f in world.fx) if (!f.additive) f.draw(b)
        world.particles.draw(b, false)
        for (d in lv.decos) if (d.front && d.x in x0..x1 && d.y in y0 - 20..y1) drawDeco(b, d)
        b.end()

        // ---------------------------------------------------------------- pass 2: lighting
        ambient(camY)
        lights.render(b, view, amb) { lb -> addLights(lb) }

        // ---------------------------------------------------------------- pass 3: glows, slashes, overlays
        b.projectionMatrix = view.cam.combined
        b.begin()
        Draw.additive(b) {
            drawGlows(b)
            for (f in world.fx) if (f.additive) f.draw(b)
            world.particles.draw(b, true)
            b.color = Color.WHITE
        }
        for (f in world.fxFront) f.draw(b)
        drawOverlay(b)
        b.end()
    }

    // ------------------------------------------------------------------ lighting
    private fun ambient(camY: Float) {
        val rowPx = LevelGen.RH * Tile.SIZE
        val surfaceY = (lv.rows - 1) * rowPx
        var a = when (biome) {
            "forest" -> {
                val t = ((surfaceY + 40f - camY) / 160f).coerceIn(0f, 1f)
                1f - t * 0.42f - (1f - camY / lv.pixelH) * 0.06f
            }
            "cave" -> 0.47f
            else -> 0.52f
        }
        if (world.arenaLocked) a += 0.12f
        a = (a + world.flash * 0.5f).coerceIn(0f, 1f)
        when (biome) {
            "forest" -> amb.set(a, a * 0.96f, a * 0.9f, 1f)
            "cave" -> amb.set(a * 0.85f, a * 0.85f, a * 1.15f, 1f)
            else -> amb.set(a, a * 0.85f, a * 0.95f, 1f)
        }
    }

    private fun addLights(b: SpriteBatch) {
        val p = world.player
        val t = world.time
        lights.light(b, p.x, p.cy, 135f, 1f, 0.92f, 0.8f, 0.9f)
        for (d in lv.decos) {
            if (d.x < x0 - 80 || d.x > x1 + 80 || d.y < y0 - 80 || d.y > y1 + 80) continue
            val fl = 0.85f + 0.15f * sin(t * 13f + d.x) * sin(t * 7.7f + d.y)
            when (d.name) {
                "deco_castle_torch" -> lights.light(b, d.x, d.y + 18f, 96f * fl, 1f, 0.62f, 0.3f, 0.95f)
                "deco_brazier" -> lights.light(b, d.x, d.y + 16f, 120f * fl, 1f, 0.55f, 0.25f, 1f)
                "deco_lantern" -> lights.light(b, d.x, d.y - 20f, 84f * fl, 1f, 0.82f, 0.5f, 0.9f)
                "deco_lantern_post" -> lights.light(b, d.x, d.y + 30f, 90f * fl, 1f, 0.82f, 0.5f, 0.9f)
                "deco_cave_mushroom" -> lights.light(b, d.x, d.y + 6f, 58f, 0.3f, 0.9f, 1f, 0.8f)
                "deco_mushroom_big" -> lights.light(b, d.x, d.y + 18f, 82f, 0.65f, 0.45f, 1f, 0.85f)
                "deco_glowworms" -> lights.light(b, d.x, d.y - 22f, 60f * (0.9f + 0.1f * sin(t * 2f + d.x)), 0.4f, 0.85f, 1f, 0.75f)
                "deco_minecart" -> lights.light(b, d.x, d.y + 16f, 40f, 0.4f, 0.9f, 1f, 0.5f)
                "deco_altar" -> lights.light(b, d.x, d.y + 12f, 80f, 0.4f, 0.9f, 1f, 0.9f)
                "deco_window_frame" -> lights.light(b, d.x, d.y + 26f, 80f, 0.6f, 0.7f, 1f, 0.75f)
                "deco_hole_cave", "deco_hole_forest" -> lights.light(b, d.x, d.y + 20f, 60f, 0.6f, 0.7f, 0.9f, 0.55f)
                "deco_castle_window" -> lights.light(b, d.x, d.y + 16f, 64f, 1f, 0.75f, 0.45f, 0.6f)
                else -> if (d.name.startsWith("deco_cave_crystal")) lights.light(b, d.x, d.y + 6f, 52f, 0.45f, 0.85f, 1f, 0.7f)
            }
        }
        world.portal?.let { lights.light(b, it.x, it.y + 26f, 130f, 0.45f, 0.85f, 1f, 1f) }
        for (c in world.chests) if (!c.opened && c.x in x0..x1) lights.light(b, c.x, c.y + 8f, 34f, 1f, 0.85f, 0.4f, 0.5f)
        for (pk in world.pickups) {
            if (pk.x !in x0..x1) continue
            when (pk.kind) {
                Pickup.Kind.ITEM -> { val c = pk.item!!.rarity.color; lights.light(b, pk.x, pk.y + 10f, 46f + pk.item.rarity.ordinal * 10f, c.r, c.g, c.b, 0.8f) }
                Pickup.Kind.GOLD -> lights.light(b, pk.x, pk.y + 4f, 16f, 1f, 0.85f, 0.4f, 0.5f)
                Pickup.Kind.POTION -> lights.light(b, pk.x, pk.y + 6f, 26f, 1f, 0.3f, 0.3f, 0.6f)
            }
        }
        for (pr in world.projectiles) pr.glow?.let { g -> if (pr.x in x0..x1) lights.light(b, pr.x, pr.y + pr.h / 2, 44f, g.r, g.g, g.b, 0.9f) }
        for (f in world.fx) if (f.additive && f.x in x0..x1) lights.light(b, f.x, f.y, 60f * f.scale, f.color.r, f.color.g, f.color.b, 0.6f)
        for (f in world.fx) if (f.name == "fx_explosion") lights.light(b, f.x, f.y, 100f, 1f, 0.6f, 0.3f, 1f)
        for (e in world.enemies) {
            if (!e.alive || e.x !in x0..x1) continue
            if (e.elite) lights.light(b, e.x, e.cy, 54f, 1f, 0.75f, 0.3f, 0.8f)
            if (e.beamState > 0) {
                val c = if (e.beamState == 2) 1f else 0.5f
                drawLightLine(b, e.x, e.cy, e.beamX, e.beamY, 1f, 0.35f, 0.3f, c)
            }
        }
        world.boss?.let { bs -> if (world.bossStarted && !bs.dead) lights.light(b, bs.x, bs.y + bs.h * 0.6f, 110f, 1f, 0.7f, 0.6f, 0.5f) }
        for (i in 0 until p.orbitCount) lights.light(b, p.orbitPos[i * 2], p.orbitPos[i * 2 + 1], 34f, 0.5f, 0.9f, 1f, 0.7f)
    }

    private fun drawLightLine(b: SpriteBatch, ax: Float, ay: Float, bx: Float, by: Float, cr: Float, cg: Float, cb: Float, a: Float) {
        val dx = bx - ax
        val dy = by - ay
        val len = kotlin.math.sqrt(dx * dx + dy * dy)
        val n = (len / 40f).toInt() + 1
        for (i in 0..n) {
            val k = i / n.toFloat()
            lights.light(b, ax + dx * k, ay + dy * k, 34f, cr, cg, cb, a * 0.6f)
        }
    }

    // ------------------------------------------------------------------ pass 3 glows
    private fun drawGlows(b: SpriteBatch) {
        // light sources
        for (d in lv.decos) {
            if (d.x < x0 || d.x > x1 || d.y < y0 - 40 || d.y > y1 + 40) continue
            val n = d.name
            when {
                n == "deco_castle_torch" || n == "deco_brazier" -> {
                    val fl = 0.85f + 0.15f * sin(world.time * 13f + d.x)
                    b.setColor(1f, 0.6f, 0.25f, 0.5f * fl)
                    b.draw(glow.region, d.x - 28f, d.y + (if (n == "deco_brazier") -8f else -10f), 56f, 56f)
                    if (MathUtils.randomBoolean(0.05f)) world.particles.spawn(d.x, d.y + 20f, MathUtils.random(-6f, 6f), 30f, 0.8f, 1.5f, Pal.ember, -10f, true)
                }
                n == "deco_lantern" -> { b.setColor(1f, 0.8f, 0.45f, 0.45f); b.draw(glow.region, d.x - 16f, d.y - 36f, 32f, 32f) }
                n == "deco_lantern_post" -> { b.setColor(1f, 0.8f, 0.45f, 0.45f); b.draw(glow.region, d.x - 16f, d.y + 14f, 32f, 32f) }
                n.startsWith("deco_cave_crystal") -> { b.setColor(0.4f, 0.9f, 1f, 0.25f + 0.1f * sin(world.time * 2f + d.x)); b.draw(glow.region, d.x - 22f, d.y - 14f, 44f, 44f) }
                n == "deco_cave_mushroom" -> { b.setColor(0.3f, 0.9f, 1f, 0.3f); b.draw(glow.region, d.x - 16f, d.y - 8f, 32f, 32f) }
                n == "deco_mushroom_big" -> {
                    b.setColor(0.7f, 0.45f, 1f, 0.28f + 0.08f * sin(world.time * 1.7f + d.x)); b.draw(glow.region, d.x - 26f, d.y + 2f, 52f, 40f)
                    if (MathUtils.randomBoolean(0.03f)) world.particles.spawn(d.x + MathUtils.random(-10f, 10f), d.y + 18f, MathUtils.random(-5f, 5f), -8f, 2.2f, 1.2f, Pal.cyan, -4f, true)
                }
                n == "deco_glowworms" -> { b.setColor(0.4f, 0.85f, 1f, 0.22f + 0.08f * sin(world.time * 2f + d.x)); b.draw(glow.region, d.x - 14f, d.y - 34f, 28f, 30f) }
                n == "deco_altar" -> { b.setColor(0.4f, 0.9f, 1f, 0.3f + 0.15f * sin(world.time * 3f)); b.draw(glow.region, d.x - 26f, d.y - 4f, 52f, 40f) }
            }
        }
        // exit door
        world.portal?.let { p ->
            b.setColor(0.4f, 0.8f, 1f, 0.35f + 0.15f * sin(world.time * 3f))
            b.draw(glow.region, p.x - 44f, p.y - 10f, 88f, 90f)
            if (MathUtils.randomBoolean(0.3f)) world.particles.spawn(p.x + MathUtils.random(-14f, 14f), p.y + MathUtils.random(4f, 50f), 0f, 22f, 0.8f, 2f, Pal.cyan, 0f, true)
        }
        // loot beams
        for (p in world.pickups) {
            if (p.x !in x0..x1) continue
            when (p.kind) {
                Pickup.Kind.ITEM -> {
                    val it = p.item!!
                    val c = it.rarity.color
                    val pulse = 0.75f + 0.25f * sin(world.time * 4f + p.x)
                    val bh = when (it.rarity) { Rarity.COMMON -> 34f; Rarity.RARE -> 50f; Rarity.EPIC -> 66f; Rarity.LEGENDARY -> 96f }
                    val ba = when (it.rarity) { Rarity.COMMON -> 0.25f; Rarity.RARE -> 0.45f; Rarity.EPIC -> 0.55f; Rarity.LEGENDARY -> 0.75f }
                    if (!p.homing) {
                        b.setColor(c.r, c.g, c.b, ba * pulse)
                        b.draw(beam.region, p.x - 7f, p.y, 14f, bh)
                    }
                    b.setColor(c.r, c.g, c.b, (ba + 0.2f) * pulse)
                    b.draw(glow.region, p.x - 16f, p.y - 10f, 32f, 32f)
                    if (it.rarity.ordinal >= 2 && MathUtils.randomBoolean(0.15f)) world.particles.spawn(p.x + MathUtils.random(-5f, 5f), p.y + 4f, 0f, MathUtils.random(20f, 45f), 0.9f, 1.5f, c, 0f, true)
                }
                Pickup.Kind.GOLD -> {
                    b.setColor(1f, 0.85f, 0.3f, 0.3f + 0.15f * sin(world.time * 6f + p.x))
                    b.draw(glow.region, p.x - 8f, p.y - 4f, 16f, 16f)
                    if (MathUtils.randomBoolean(0.01f)) world.particles.spawn(p.x + MathUtils.random(-3f, 3f), p.y + 6f, 0f, 20f, 0.4f, 1.5f, Pal.spark, 0f, true)
                }
                Pickup.Kind.POTION -> { b.setColor(1f, 0.3f, 0.3f, 0.35f); b.draw(glow.region, p.x - 12f, p.y - 6f, 24f, 24f) }
            }
        }
        // projectiles
        for (p in world.projectiles) p.glow?.let { g ->
            b.setColor(g.r, g.g, g.b, 0.5f)
            b.draw(glow.region, p.x - 14f, p.y + p.h / 2 - 14f, 28f, 28f)
        }
        // enemies: telegraphs, elite auras, eye beams
        for (e in world.enemies) {
            if (!e.alive || e.x !in x0..x1 || e.y !in y0 - 40..y1) continue
            val f = e.currentFrame()
            val sc = e.drawScale
            if (e.s == Enemy.S.WINDUP) {
                val pulse = 0.5f + 0.5f * sin(e.st * 30f)
                b.setColor(1f, 0.15f, 0.1f, 0.35f + 0.35f * pulse)
                Draw.frame(b, f, e.x, e.y, e.facing < 0, sc, sc)
                b.setColor(1f, 0.3f, 0.2f, 0.25f * pulse)
                b.draw(glow.region, e.x - 16f, e.y + e.h - 8f, 32f, 32f)
            }
            if (e.elite) {
                val pulse = 0.5f + 0.5f * sin(world.time * 4f + e.hitId)
                b.setColor(1f, 0.75f, 0.25f, 0.3f + 0.2f * pulse)
                b.draw(glow.region, e.x - e.w * 1.6f, e.y - 6f, e.w * 3.2f, e.h * 2.2f)
                if (MathUtils.randomBoolean(0.2f)) world.particles.spawn(e.x + MathUtils.random(-e.w / 2, e.w / 2), e.y + MathUtils.random(0f, e.h), 0f, 25f, 0.6f, 1.5f, Pal.gold, 0f, true)
            }
            if (e.beamState > 0) drawBeam(b, e)
        }
        // hero
        val pl = world.player
        if (pl.state == Player.State.SPECIAL) { b.setColor(0.4f, 0.9f, 1f, 0.6f); b.draw(glow.region, pl.x - 24f, pl.y - 6f, 48f, 48f) }
        for (i in 0 until pl.orbitCount) {
            b.setColor(0.45f, 0.9f, 1f, 0.45f)
            b.draw(glow.region, pl.orbitPos[i * 2] - 12f, pl.orbitPos[i * 2 + 1] - 12f, 24f, 24f)
        }
        world.boss?.let { bs ->
            if (world.bossStarted && bs.invuln > 0f) { b.setColor(1f, 0.3f, 0.3f, 0.4f * bs.invuln); b.draw(glow.region, bs.x - 60f, bs.y - 10f, 120f, 110f) }
        }
        b.color = Color.WHITE
    }

    private fun drawBeam(b: SpriteBatch, e: Enemy) {
        val dx = e.beamX - e.x
        val dy = e.beamY - e.cy
        val len = kotlin.math.sqrt(dx * dx + dy * dy)
        val ang = kotlin.math.atan2(dy, dx) * MathUtils.radiansToDegrees
        val firing = e.beamState == 2
        val w = if (firing) 7f + 2f * sin(world.time * 40f) else 1.5f
        val a = if (firing) 1f else 0.35f + 0.35f * sin(world.time * 25f)
        b.setColor(1f, if (firing) 0.45f else 0.2f, 0.35f, a)
        b.draw(laser.region, e.x, e.cy - w / 2, 0f, w / 2, len, w, 1f, 1f, ang)
        if (firing) {
            b.setColor(1f, 0.95f, 0.9f, 1f)
            b.draw(laser.region, e.x, e.cy - w / 4, 0f, w / 4, len, w / 2, 1f, 1f, ang)
            b.setColor(1f, 0.5f, 0.4f, 0.8f)
            b.draw(glow.region, e.beamX - 14f, e.beamY - 14f, 28f, 28f)
        }
    }

    private fun drawRays(b: SpriteBatch, camX: Float) {
        if (biome == "cave") return
        val col = if (biome == "forest") Color(1f, 0.95f, 0.7f, 1f) else Color(1f, 0.55f, 0.35f, 1f)
        Draw.additive(b) {
            for (i in 0 until 5) {
                val span = view.w + 160f
                val px = ((i * 137f - camX * 0.18f) % span + span) % span - 80f
                val a = (0.075f + 0.045f * sin(world.time * 0.6f + i * 1.7f)) * (if (biome == "forest") 1f else 0.7f)
                b.setColor(col.r, col.g, col.b, a)
                b.draw(beam.region, px, -20f, 0f, 0f, 26f + (i % 3) * 14f, view.h + 80f, 1f, 1f, -18f)
            }
            b.color = Color.WHITE
        }
    }

    private fun drawOverlay(b: SpriteBatch) {
        b.projectionMatrix = view.screenCam.combined
        val p = world.player
        val low = (1f - p.hp / world.stats.maxHp / 0.35f).coerceIn(0f, 1f)
        val baseA = when (biome) { "forest" -> 0.4f; "cave" -> 0.7f; else -> 0.65f }
        b.setColor(1f, 1f, 1f, baseA)
        b.draw(Assets.vignette, -2f, -2f, view.w + 4f, view.h + 4f)
        if (low > 0f && !p.dead) {
            val pulse = 0.5f + 0.5f * sin(world.time * 7f)
            b.setColor(1f, 0.1f, 0.1f, low * (0.35f + 0.35f * pulse))
            Draw.additive(b) { b.draw(Assets.vignette, -2f, -2f, view.w + 4f, view.h + 4f) }
        }
        if (world.flash > 0f) {
            val c = world.flashColor
            b.setColor(c.r, c.g, c.b, world.flash * 0.6f)
            Draw.additive(b) { b.draw(Assets.white, 0f, 0f, view.w, view.h) }
        }
        b.color = Color.WHITE
    }

    // ------------------------------------------------------------------ tiles
    private fun drawBackWalls(b: SpriteBatch) {
        val tx0 = max(0, (x0 / Tile.SIZE).toInt())
        val tx1 = min(lv.w - 1, (x1 / Tile.SIZE).toInt())
        val ty0 = max(0, (y0 / Tile.SIZE).toInt())
        val ty1 = min(lv.h - 1, (y1 / Tile.SIZE).toInt())
        for (ty in ty0..ty1) for (tx in tx0..tx1) {
            val i = ty * lv.w + tx
            if (!lv.back[i] || lv.tiles[i] == Tile.SOLID) continue
            val px = tx * Tile.SIZE
            val py = ty * Tile.SIZE
            val h = (tx * 7349 + ty * 1931) and 0x7fffffff
            b.draw(bgw[h % bgw.size].region, px, py)
            if (lv.solid(tx - 1, ty)) b.draw(aoL.region, px, py)
            if (lv.solid(tx + 1, ty)) b.draw(aoR.region, px, py)
            if (lv.solid(tx, ty + 1)) b.draw(aoT.region, px, py)
            if (lv.solid(tx, ty - 1)) b.draw(aoB.region, px, py)
        }
    }

    private fun drawTiles(b: SpriteBatch) {
        val tx0 = max(0, (x0 / Tile.SIZE).toInt())
        val tx1 = min(lv.w - 1, (x1 / Tile.SIZE).toInt())
        val ty0 = max(0, (y0 / Tile.SIZE).toInt())
        val ty1 = min(lv.h - 1, (y1 / Tile.SIZE).toInt())
        for (ty in ty0..ty1) for (tx in tx0..tx1) {
            val t = lv.tiles[ty * lv.w + tx]
            if (t == Tile.EMPTY) continue
            val px = tx * Tile.SIZE
            val py = ty * Tile.SIZE
            when (t) {
                Tile.SOLID -> {
                    val h = (tx * 7349 + ty * 1931) and 0x7fffffff
                    val top = lv.get(tx, ty + 1) != Tile.SOLID && ty + 1 < lv.h
                    val reg = if (top) tTop[h % tTop.size] else tMid[h % tMid.size]
                    b.draw(reg.region, px, py)
                    val openL = tx > 0 && lv.get(tx - 1, ty) != Tile.SOLID
                    val openR = tx < lv.w - 1 && lv.get(tx + 1, ty) != Tile.SOLID
                    if (openL) b.draw(tL.region, px, py)
                    if (openR) b.draw(tR.region, px, py)
                    if (ty > 0 && lv.get(tx, ty - 1) != Tile.SOLID) {
                        b.draw(tB.region, px, py)
                        if (lv.get(tx, ty - 1) == Tile.EMPTY && (h shr 3) % 3 != 0) b.draw(tUnder.region, px, py - tUnder.h)
                    }
                    if (top) {
                        if (openL) b.draw(tLipL.region, px - tLipL.w + 1f, py + Tile.SIZE - tLipL.h)
                        if (openR) b.draw(tLipR.region, px + Tile.SIZE - 1f, py + Tile.SIZE - tLipR.h)
                    }
                }
                Tile.PLAT -> b.draw(tPlat.region, px, py)
                Tile.SPIKE -> b.draw(tSpike.region, px, py)
            }
        }
    }

    private fun drawDeco(b: SpriteBatch, d: Deco) {
        val frames = Assets.anim(d.name)
        val f = if (frames.size > 1) frames[((world.time * 8f).toInt() + d.x.toInt()) % frames.size] else frames[0]
        if (d.hanging) {
            // vines and roots sway a little
            val sway = if (d.name == "deco_vine" || d.name == "deco_roots" || d.name == "deco_lantern" || d.name == "deco_castle_chain")
                sin(world.time * 1.6f + d.x * 0.2f) * 3f else 0f
            b.draw(f.region, Math.round(d.x - f.w / 2).toFloat(), d.y - f.h, f.w / 2, f.h, f.w, f.h, 1f, 1f, sway)
            return
        }
        val n = d.name
        val plant = (n.contains("grass") || n.contains("flower") || n.contains("bush") || n.contains("mushroom")) && !n.endsWith("_big")
        if (plant) {
            var rot = sin(world.time * 2.1f + d.x * 0.37f) * (if (n.contains("bush")) 1.5f else 4f)
            val p = world.player
            val dx = d.x - p.x
            if (kotlin.math.abs(dx) < 14f && kotlin.math.abs(p.y - d.y) < 10f) {
                rot += -kotlin.math.sign(dx) * (1f - kotlin.math.abs(dx) / 14f) * (12f + kotlin.math.abs(p.vx) * 0.12f)
                if (kotlin.math.abs(p.vx) > 80f && MathUtils.randomBoolean(0.08f) && n.contains("grass")) world.particles.spawn(d.x, d.y + 4f, -kotlin.math.sign(dx) * 30f, 50f, 0.6f, 2f, Pal.leaf, 300f)
            }
            Draw.frame(b, f, d.x, d.y, rot = rot)
        } else if (n.startsWith("deco_forest_tree")) {
            Draw.frame(b, f, d.x, d.y, rot = sin(world.time * 0.9f + d.x * 0.1f) * 0.8f)
        } else Draw.frame(b, f, d.x, d.y)
    }

    private fun drawPickups(b: SpriteBatch) {
        for (p in world.pickups) {
            if (p.x !in x0..x1 || p.y !in y0..y1) continue
            when (p.kind) {
                Pickup.Kind.ITEM -> {
                    val bob = sin(world.time * 3f + p.x) * 1.5f
                    val f = Assets.frame(p.item!!.icon)
                    b.draw(f.region, Math.round(p.x - 8f).toFloat(), Math.round(p.y + 1f + bob).toFloat())
                }
                Pickup.Kind.GOLD -> {
                    val fr = Assets.anim("coin")
                    Draw.frame(b, fr[((world.time * 10 + p.x).toInt()) % fr.size], p.x, p.y + 4f)
                }
                Pickup.Kind.POTION -> {
                    val f = Assets.frame("icon_potion")
                    b.draw(f.region, Math.round(p.x - 8f).toFloat(), Math.round(p.y + sin(world.time * 3f) * 1f).toFloat())
                }
            }
        }
    }

    private fun drawHazards(b: SpriteBatch) {
        for (hz in world.hazards) {
            if (hz.t < hz.delay) {
                val a = 0.4f + 0.4f * sin(hz.t * 30f)
                b.setColor(1f, 0.25f, 0.2f, a)
                b.draw(Assets.white, hz.x - hz.w / 2 - 2f, hz.y, hz.w + 4f, 2f)
                b.color = Color.WHITE
            } else if (hz.kind == "root") {
                val f = Assets.frame("proj_root")
                val r = hz.rise
                b.draw(f.region, Math.round(hz.x - f.w / 2).toFloat(), hz.y - f.h * (1f - r), f.w, f.h)
            } else if (hz.kind == "blast") {
                // bomb blast: fiery ring that grows fast
                val k = ((hz.t - hz.delay) / hz.active).coerceIn(0f, 1f)
                b.setColor(1f, 0.6f, 0.2f, 1f - k)
                val r = hz.w * (0.5f + k * 0.6f)
                b.draw(Assets.frame("fx_ring").region, hz.x - r, hz.y + hz.h / 2 - r, r * 2, r * 2)
                b.color = Color.WHITE
            }
        }
    }

    private fun flashDraw(b: SpriteBatch, f: Frame, x: Float, y: Float, flip: Boolean, flash: Float, alpha: Float = 1f, sx: Float = 1f, sy: Float = 1f) {
        b.setColor(1f, 1f, 1f, alpha)
        Draw.frame(b, f, x, y, flip, sx, sy)
        if (flash > 0f) Draw.additive(b) {
            b.setColor(1f, 1f, 1f, min(1f, flash * 10f))
            Draw.frame(b, f, x, y, flip, sx, sy)
            Draw.frame(b, f, x, y, flip, sx, sy)
        }
        b.color = Color.WHITE
    }

    private fun drawEnemy(b: SpriteBatch, e: Enemy) {
        val f = e.currentFrame()
        val hs = e.hitSquash * e.hitSquash
        val bob = if (e.alive && !e.type.flying) 1f + 0.04f * sin(world.time * 5f + e.hitId) else 1f
        val sc = e.drawScale
        if (e.elite && e.alive) {
            // golden rim for elites
            b.setColor(1f, 0.8f, 0.3f, 0.9f)
            for ((ox, oy) in arrayOf(1f to 0f, -1f to 0f, 0f to 1f, 0f to -1f)) Draw.frame(b, f, e.x + ox, e.y + oy, e.facing < 0, sc * (1f + hs * 0.3f), sc * (1f - hs * 0.22f) * bob)
            b.color = Color.WHITE
        }
        flashDraw(b, f, e.x, e.y, e.facing < 0, e.flash, e.drawAlpha, sc * (1f + hs * 0.3f), sc * (1f - hs * 0.22f) * bob)
        if (e.hpShow > 0f && e.alive) {
            val bw = max(16f, e.w + 4f)
            val by = e.y + (f.h - f.oy) * sc + 2f
            b.setColor(0.1f, 0.05f, 0.1f, 0.85f)
            b.draw(Assets.white, e.x - bw / 2 - 1, by - 1, bw + 2, 4f)
            b.setColor(if (e.elite) 1f else 0.85f, if (e.elite) 0.7f else 0.2f, 0.25f, 1f)
            b.draw(Assets.white, e.x - bw / 2, by, bw * (e.hp / e.maxHp).coerceIn(0f, 1f), 2f)
            b.color = Color.WHITE
        }
    }

    private fun drawBoss(b: SpriteBatch, bs: Boss) {
        val f = bs.currentFrame()
        if (!world.bossStarted) {
            flashDraw(b, f, bs.x, bs.y, bs.facing < 0, 0f, 1f)
            return
        }
        flashDraw(b, f, bs.x, bs.y, bs.facing < 0, bs.flash, bs.alpha)
    }

    private fun drawPlayer(b: SpriteBatch) {
        val p = world.player
        val names = p.animNames
        for (a in p.afterImages) {
            val n = names.getOrNull(a[5].toInt()) ?: continue
            val fr = Assets.anim(n)
            val f = fr[a[2].toInt().coerceIn(0, fr.size - 1)]
            Draw.additive(b) {
                b.setColor(0.4f, 0.85f, 1f, a[3] / 0.22f * 0.55f)
                Draw.frame(b, f, a[0], a[1], a[4] > 0.5f)
                b.color = Color.WHITE
            }
        }
        val frames = Assets.anim(p.anim)
        val f = frames[p.frameIndex().coerceIn(0, frames.size - 1)]
        val blink = p.iframes > 0f && p.state != Player.State.DEAD && ((p.iframes * 20).toInt() % 2 == 0)
        b.setColor(1f, 1f, 1f, if (blink) 0.35f else 1f)
        Draw.frame(b, f, p.x, p.y, p.facing < 0, p.sx, p.sy)
        b.color = Color.WHITE
        // orbiting scythes
        for (i in 0 until p.orbitCount) {
            val ox = p.orbitPos[i * 2]
            val oy = p.orbitPos[i * 2 + 1]
            b.draw(scythe.region, ox - scythe.w / 2, oy - scythe.h / 2, scythe.w / 2, scythe.h / 2, scythe.w, scythe.h, 1f, 1f, p.orbitSpin + i * 137f)
        }
    }

    private fun drawProjectile(b: SpriteBatch, p: Projectile) {
        val frames = Assets.anim(p.anim)
        val f = frames[((p.t * 12f).toInt()) % frames.size]
        val cx = p.x
        val cy = p.y + p.h / 2
        if (p.anim == "proj_shock") {
            Draw.frame(b, f, cx, p.y + 10f, p.vx < 0)
            return
        }
        val rot = if (p.spin != 0f) p.t * p.spin else p.angle
        b.draw(f.region, cx - f.w / 2, cy - f.h / 2, f.w / 2, f.h / 2, f.w, f.h, p.scale, p.scale, rot)
    }

    fun dispose() = lights.dispose()
}
