package com.dawnblade.game

import com.badlogic.gdx.Gdx
import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.graphics.OrthographicCamera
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
    private val glow = Assets.frame("fx_glow")
    private val beam = Assets.frame("fx_beam")
    private val tmp = Color()

    fun render(b: SpriteBatch) {
        val shakeX = if (world.shake > 0f) MathUtils.random(-1f, 1f) * world.shake * world.shake * 6f else 0f
        val shakeY = if (world.shake > 0f) MathUtils.random(-1f, 1f) * world.shake * world.shake * 6f else 0f
        world.viewW = view.w
        world.viewH = view.h
        val camX = world.camX + shakeX
        val camY = world.camY + shakeY
        b.begin()
        Backdrop.draw(b, view, biome, camX, camY, view.h / 2)
        drawRays(b, camX)
        view.look(camX, camY)
        b.projectionMatrix = view.cam.combined
        val x0 = camX - view.w / 2 - 32
        val x1 = camX + view.w / 2 + 32
        val y0 = camY - view.h / 2 - 32
        val y1 = camY + view.h / 2 + 48
        // background decorations
        for (d in lv.decos) {
            if (d.front || d.x < x0 - 40 || d.x > x1 + 40 || d.y < y0 - 60 || d.y > y1 + 60) continue
            drawDeco(b, d)
        }
        drawTiles(b, x0, x1, y0, y1)
        // portal
        world.portal?.let { p ->
            Draw.frame(b, Assets.frame("portal_base"), p.x, p.y - 4f)
            val fr = Assets.anim("portal")
            Draw.additive(b) {
                b.setColor(0.4f, 0.8f, 1f, 0.45f + 0.15f * sin(world.time * 3f))
                b.draw(glow.region, p.x - 40f, p.y - 16f, 80f, 90f)
                b.color = Color.WHITE
            }
            Draw.frame(b, fr[((world.time * 10).toInt()) % fr.size], p.x, p.y + 2f)
        }
        for (c in world.chests) if (c.x in x0..x1) Draw.frame(b, c.frame(), c.x, c.y)
        drawHazards(b)
        drawPickups(b)
        for (e in world.enemies) if (e.x in x0..x1) drawEnemy(b, e)
        world.boss?.let { drawBoss(b, it) }
        drawPlayer(b)
        for (p in world.projectiles) drawProjectile(b, p)
        for (f in world.fx) if (!f.additive) f.draw(b)
        Draw.additive(b) {
            for (f in world.fx) if (f.additive) f.draw(b)
            world.particles.draw(b, true)
            for (p in world.projectiles) p.glow?.let { g ->
                b.setColor(g.r, g.g, g.b, 0.5f)
                b.draw(glow.region, p.x - 14f, p.y + p.h / 2 - 14f, 28f, 28f)
            }
            drawLightSources(b, x0, x1)
            b.color = Color.WHITE
        }
        world.particles.draw(b, false)
        for (f in world.fxFront) f.draw(b)
        for (d in lv.decos) if (d.front && d.x in x0..x1) drawDeco(b, d)
        drawOverlay(b)
        b.end()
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
        val baseA = when (biome) { "forest" -> 0.45f; "cave" -> 0.9f; else -> 0.8f }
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

    private fun drawTiles(b: SpriteBatch, x0: Float, x1: Float, y0: Float, y1: Float) {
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
                    if (tx > 0 && lv.get(tx - 1, ty) != Tile.SOLID) b.draw(tL.region, px, py)
                    if (tx < lv.w - 1 && lv.get(tx + 1, ty) != Tile.SOLID) b.draw(tR.region, px, py)
                    if (ty > 0 && lv.get(tx, ty - 1) != Tile.SOLID) b.draw(tB.region, px, py)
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
            b.draw(f.region, Math.round(d.x - f.w / 2).toFloat(), d.y - f.h)
            return
        }
        val n = d.name
        val plant = n.contains("grass") || n.contains("flower") || n.contains("bush") || n.contains("mushroom") || n.contains("crystal") && false
        if (plant) {
            var rot = sin(world.time * 2.1f + d.x * 0.37f) * (if (n.contains("bush")) 1.5f else 4f)
            val p = world.player
            val dx = d.x - p.x
            if (kotlin.math.abs(dx) < 14f && kotlin.math.abs(p.y - d.y) < 10f) {
                // brushed aside by the hero
                rot += -kotlin.math.sign(dx) * (1f - kotlin.math.abs(dx) / 14f) * (12f + kotlin.math.abs(p.vx) * 0.12f)
                if (kotlin.math.abs(p.vx) > 80f && MathUtils.randomBoolean(0.08f) && n.contains("grass")) world.particles.spawn(d.x, d.y + 4f, -kotlin.math.sign(dx) * 30f, 50f, 0.6f, 2f, Pal.leaf, 300f)
            }
            Draw.frame(b, f, d.x, d.y, rot = rot)
        } else if (n.startsWith("deco_forest_tree")) {
            Draw.frame(b, f, d.x, d.y, rot = sin(world.time * 0.9f + d.x * 0.1f) * 0.8f)
        } else Draw.frame(b, f, d.x, d.y)
    }

    private fun drawLightSources(b: SpriteBatch, x0: Float, x1: Float) {
        for (d in lv.decos) {
            if (d.x < x0 || d.x > x1) continue
            val n = d.name
            when {
                n == "deco_castle_torch" -> {
                    val fl = 0.85f + 0.15f * sin(world.time * 13f + d.x)
                    b.setColor(1f, 0.6f, 0.25f, 0.45f * fl)
                    b.draw(glow.region, d.x - 32f, d.y + 6f - 26f, 64f, 64f)
                    if (MathUtils.randomBoolean(0.04f)) world.particles.spawn(d.x, d.y + 20f, MathUtils.random(-6f, 6f), 30f, 0.8f, 1.5f, Pal.ember, -10f, true)
                }
                n.startsWith("deco_cave_crystal") -> {
                    b.setColor(0.4f, 0.9f, 1f, 0.25f + 0.1f * sin(world.time * 2f + d.x))
                    b.draw(glow.region, d.x - 22f, d.y - 14f, 44f, 44f)
                }
                n == "deco_cave_mushroom" -> {
                    b.setColor(0.3f, 0.9f, 1f, 0.3f)
                    b.draw(glow.region, d.x - 16f, d.y - 8f, 32f, 32f)
                }
                n == "deco_castle_window" -> {
                    b.setColor(1f, 0.75f, 0.4f, 0.18f)
                    b.draw(glow.region, d.x - 30f, d.y - 10f, 60f, 60f)
                }
            }
        }
        b.color = Color.WHITE
    }

    private fun drawPickups(b: SpriteBatch) {
        for (p in world.pickups) {
            when (p.kind) {
                Pickup.Kind.ITEM -> {
                    val it = p.item!!
                    val c = it.rarity.color
                    val bob = sin(world.time * 3f + p.x) * 1.5f
                    val pulse = 0.75f + 0.25f * sin(world.time * 4f + p.x)
                    Draw.additive(b) {
                        val bh = when (it.rarity) { Rarity.COMMON -> 34f; Rarity.RARE -> 50f; Rarity.EPIC -> 66f; Rarity.LEGENDARY -> 96f }
                        val ba = when (it.rarity) { Rarity.COMMON -> 0.25f; Rarity.RARE -> 0.45f; Rarity.EPIC -> 0.55f; Rarity.LEGENDARY -> 0.75f }
                        b.setColor(c.r, c.g, c.b, ba * pulse)
                        b.draw(beam.region, p.x - 7f, p.y, 14f, bh)
                        b.setColor(c.r, c.g, c.b, (ba + 0.2f) * pulse)
                        b.draw(glow.region, p.x - 16f, p.y - 10f, 32f, 32f)
                        if (it.rarity.ordinal >= 2 && MathUtils.randomBoolean(0.15f)) world.particles.spawn(p.x + MathUtils.random(-5f, 5f), p.y + 4f, 0f, MathUtils.random(20f, 45f), 0.9f, 1.5f, c, 0f, true)
                        b.color = Color.WHITE
                    }
                    val f = Assets.frame(it.icon)
                    b.draw(f.region, Math.round(p.x - 8f).toFloat(), Math.round(p.y + 1f + bob).toFloat())
                }
                Pickup.Kind.GOLD -> {
                    Draw.additive(b) {
                        b.setColor(1f, 0.85f, 0.3f, 0.3f + 0.15f * sin(world.time * 6f + p.x))
                        b.draw(glow.region, p.x - 8f, p.y - 4f, 16f, 16f)
                        b.color = Color.WHITE
                    }
                    if (MathUtils.randomBoolean(0.01f)) world.particles.spawn(p.x + MathUtils.random(-3f, 3f), p.y + 6f, 0f, 20f, 0.4f, 1.5f, Pal.spark, 0f, true)
                    val fr = Assets.anim("coin")
                    Draw.frame(b, fr[((world.time * 10 + p.x).toInt()) % fr.size], p.x, p.y + 4f)
                }
                Pickup.Kind.POTION -> {
                    Draw.additive(b) { b.setColor(1f, 0.3f, 0.3f, 0.35f); b.draw(glow.region, p.x - 12f, p.y - 6f, 24f, 24f); b.color = Color.WHITE }
                    val f = Assets.frame("icon_potion")
                    b.draw(f.region, Math.round(p.x - 8f).toFloat(), Math.round(p.y + sin(world.time * 3f) * 1f).toFloat())
                }
            }
        }
    }

    private fun drawHazards(b: SpriteBatch) {
        for (hz in world.hazards) {
            if (hz.t < hz.delay) {
                // warning marker on the floor
                val a = 0.4f + 0.4f * sin(hz.t * 30f)
                b.setColor(1f, 0.25f, 0.2f, a)
                b.draw(Assets.white, hz.x - hz.w / 2 - 2f, hz.y, hz.w + 4f, 2f)
                b.color = Color.WHITE
            } else if (hz.kind == "root") {
                val f = Assets.frame("proj_root")
                val r = hz.rise
                b.draw(f.region, Math.round(hz.x - f.w / 2).toFloat(), hz.y - f.h * (1f - r), f.w, f.h)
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
        flashDraw(b, f, e.x, e.y, e.facing < 0, e.flash, e.drawAlpha, 1f + hs * 0.3f, (1f - hs * 0.22f) * bob)
        if (e.s == Enemy.S.WINDUP) {
            // attack telegraph: pulsing red glow + outline flash
            val pulse = 0.5f + 0.5f * sin(e.st * 30f)
            Draw.additive(b) {
                b.setColor(1f, 0.15f, 0.1f, 0.35f + 0.35f * pulse)
                Draw.frame(b, f, e.x, e.y, e.facing < 0, 1f + hs * 0.3f, (1f - hs * 0.22f) * bob)
                b.setColor(1f, 0.3f, 0.2f, 0.25f * pulse)
                b.draw(glow.region, e.x - 16f, e.y + e.h - 8f, 32f, 32f)
                b.color = Color.WHITE
            }
        }
        if (e.hpShow > 0f && e.alive) {
            val bw = max(16f, e.w + 4f)
            val by = e.y + f.h - f.oy + 2f
            b.setColor(0.1f, 0.05f, 0.1f, 0.85f)
            b.draw(Assets.white, e.x - bw / 2 - 1, by - 1, bw + 2, 4f)
            b.setColor(0.85f, 0.2f, 0.25f, 1f)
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
        if (bs.invuln > 0f) Draw.additive(b) {
            b.setColor(1f, 0.3f, 0.3f, 0.4f * bs.invuln)
            b.draw(glow.region, bs.x - 60f, bs.y - 10f, 120f, 110f)
            b.color = Color.WHITE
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
        if (p.state == Player.State.SPECIAL) Draw.additive(b) {
            b.setColor(0.4f, 0.9f, 1f, 0.6f)
            b.draw(glow.region, p.x - 24f, p.y - 6f, 48f, 48f)
            b.color = Color.WHITE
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
        b.draw(f.region, cx - f.w / 2, cy - f.h / 2, f.w / 2, f.h / 2, f.w, f.h, p.scale, p.scale, p.angle)
    }
}
