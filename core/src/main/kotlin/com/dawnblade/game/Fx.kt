package com.dawnblade.game

import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.graphics.GL20
import com.badlogic.gdx.graphics.g2d.SpriteBatch
import com.badlogic.gdx.math.MathUtils

/** Draw helper: frame anchored at (x, y), optional horizontal flip, scale, rotation and tint. */
object Draw {
    fun frame(b: SpriteBatch, f: Frame, x: Float, y: Float, flip: Boolean = false, sx: Float = 1f, sy: Float = 1f, rot: Float = 0f) {
        val px = Math.round(x).toFloat()
        val py = Math.round(y).toFloat()
        b.draw(f.region, px - f.ox, py - f.oy, f.ox, f.oy, f.w, f.h, if (flip) -sx else sx, sy, rot)
    }

    fun rect(b: SpriteBatch, x: Float, y: Float, w: Float, h: Float) {
        b.draw(Assets.white, x, y, w, h)
    }

    inline fun additive(b: SpriteBatch, block: () -> Unit) {
        b.setBlendFunction(GL20.GL_SRC_ALPHA, GL20.GL_ONE)
        block()
        b.setBlendFunction(GL20.GL_SRC_ALPHA, GL20.GL_ONE_MINUS_SRC_ALPHA)
    }
}

class FxAnim(val name: String, var x: Float, var y: Float, val fps: Float = 18f, val flip: Boolean = false, val rot: Float = 0f,
             val scale: Float = 1f, val color: Color = Color.WHITE, val additive: Boolean = false, val follow: Body? = null,
             val ox: Float = 0f, val oy: Float = 0f) {
    var t = 0f
    val frames = Assets.anim(name)
    val done get() = t * fps >= frames.size
    fun update(dt: Float) {
        t += dt
        if (follow != null) { x = follow.x + ox; y = follow.y + oy }
    }

    fun draw(b: SpriteBatch) {
        val i = (t * fps).toInt().coerceIn(0, frames.size - 1)
        b.color = color
        Draw.frame(b, frames[i], x, y, flip, scale, scale, rot)
        b.color = Color.WHITE
    }
}

/** Struct-of-arrays particle pool: squares with gravity, drag, fade and optional additive glow. */
class Particles(val cap: Int = 900) {
    val x = FloatArray(cap); val y = FloatArray(cap); val vx = FloatArray(cap); val vy = FloatArray(cap)
    val life = FloatArray(cap); val maxLife = FloatArray(cap); val size = FloatArray(cap); val grav = FloatArray(cap)
    val r = FloatArray(cap); val g = FloatArray(cap); val bl = FloatArray(cap); val glow = BooleanArray(cap); val drag = FloatArray(cap)
    var n = 0

    fun spawn(px: Float, py: Float, pvx: Float, pvy: Float, l: Float, s: Float, c: Color, gravity: Float = 400f, additive: Boolean = false, dr: Float = 0f) {
        if (n >= cap) return
        val i = n++
        x[i] = px; y[i] = py; vx[i] = pvx; vy[i] = pvy; life[i] = l; maxLife[i] = l; size[i] = s; grav[i] = gravity
        r[i] = c.r; g[i] = c.g; bl[i] = c.b; glow[i] = additive; drag[i] = dr
    }

    fun burst(px: Float, py: Float, count: Int, c: Color, speed: Float = 120f, l: Float = 0.5f, s: Float = 2f, gravity: Float = 400f,
              additive: Boolean = false, up: Float = 0f, spread: Float = 360f, dir: Float = 90f) {
        repeat(count) {
            val a = (dir + MathUtils.random(-spread / 2, spread / 2)) * MathUtils.degreesToRadians
            val sp = MathUtils.random(0.3f, 1f) * speed
            spawn(px, py, MathUtils.cos(a) * sp, MathUtils.sin(a) * sp + up, l * MathUtils.random(0.6f, 1.2f), s * MathUtils.random(0.7f, 1.3f), c, gravity, additive, 1.5f)
        }
    }

    fun update(dt: Float) {
        var i = 0
        while (i < n) {
            life[i] -= dt
            if (life[i] <= 0f) {
                n--
                if (i != n) copy(n, i)
                continue
            }
            vy[i] -= grav[i] * dt
            if (drag[i] > 0f) { val d = 1f - drag[i] * dt; vx[i] *= d; vy[i] *= d }
            x[i] += vx[i] * dt
            y[i] += vy[i] * dt
            i++
        }
    }

    private fun copy(a: Int, b: Int) {
        x[b] = x[a]; y[b] = y[a]; vx[b] = vx[a]; vy[b] = vy[a]; life[b] = life[a]; maxLife[b] = maxLife[a]; size[b] = size[a]
        grav[b] = grav[a]; r[b] = r[a]; g[b] = g[a]; bl[b] = bl[a]; glow[b] = glow[a]; drag[b] = drag[a]
    }

    fun draw(b: SpriteBatch, additivePass: Boolean) {
        for (i in 0 until n) {
            if (glow[i] != additivePass) continue
            val t = life[i] / maxLife[i]
            b.setColor(r[i], g[i], bl[i], if (additivePass) t else minOf(1f, t * 2f))
            val s = size[i] * (if (additivePass) 0.5f + t * 0.5f else 1f)
            b.draw(Assets.white, Math.round(x[i] - s / 2).toFloat(), Math.round(y[i] - s / 2).toFloat(), s, s)
        }
        b.color = Color.WHITE
    }
}

class FloatText(var text: String, var x: Float, var y: Float, val color: Color, val big: Boolean, val life: Float = 0.9f) {
    var t = 0f
    var vy = if (big) 70f else 55f
    val vx = MathUtils.random(-18f, 18f)
    fun update(dt: Float) {
        t += dt
        y += vy * dt
        x += vx * dt
        vy -= 90f * dt
    }

    val done get() = t >= life
    val alpha get() = if (t < life * 0.6f) 1f else 1f - (t - life * 0.6f) / (life * 0.4f)
    val pop get() = if (t < 0.08f) 1f + (0.08f - t) * 6f else 1f
}

object Pal {
    val white = Color(1f, 1f, 1f, 1f)
    val dmg = Color.valueOf("fff3d6")
    val crit = Color.valueOf("ffb02e")
    val hurt = Color.valueOf("ff5a5a")
    val heal = Color.valueOf("7aff8a")
    val gold = Color.valueOf("ffd84a")
    val xp = Color.valueOf("9fd8ff")
    val blood = Color.valueOf("c8283c")
    val spark = Color.valueOf("fff6c0")
    val magic = Color.valueOf("c08cf0")
    val cyan = Color.valueOf("7ff0ff")
    val dust = Color.valueOf("d8ccb4")
    val leaf = Color.valueOf("6fbf4a")
    val slimeG = Color.valueOf("6fd35a")
    val slimeB = Color.valueOf("5aa8e8")
    val slimeP = Color.valueOf("c45ad3")
    val bone = Color.valueOf("e8e0c8")
    val ghost = Color.valueOf("b8e8f0")
    val ember = Color.valueOf("ff9a3c")
    val stone = Color.valueOf("8c8a99")
    val crystal = Color.valueOf("5fe0e8")
    val dark = Color.valueOf("1a1428")
    val green = Color.valueOf("4fc95a")
    val red = Color.valueOf("d1424f")
}
