package com.dawnblade.game

import com.badlogic.gdx.Gdx
import com.badlogic.gdx.InputAdapter
import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.graphics.OrthographicCamera
import com.badlogic.gdx.graphics.g2d.BitmapFont
import com.badlogic.gdx.graphics.g2d.GlyphLayout
import com.badlogic.gdx.graphics.g2d.NinePatch
import com.badlogic.gdx.graphics.g2d.SpriteBatch
import com.badlogic.gdx.utils.Align
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min

/** Small immediate-mode UI in virtual pixels (height ~360, integer scaled). */
class UI(val batch: SpriteBatch) : InputAdapter() {
    val cam = OrthographicCamera()
    var scale = 1f
    var w = 640f
    var h = 360f
    private val nines = HashMap<String, NinePatch>()
    private val layout = GlyphLayout()

    // input state (UI coordinates)
    private class Ev(val down: Boolean, val x: Float, val y: Float, val pointer: Int)
    private val queue = ArrayList<Ev>()
    var pressX = -1f; var pressY = -1f; var pressed = false
    var releaseX = -1f; var releaseY = -1f; var released = false
    var active: String? = null
    var back = false           // android back / escape pressed this frame
    private var backQueued = false
    var blockGameInput = false

    fun resize(sw: Int, sh: Int) {
        scale = if (sh >= 360) max(1f, floor(sh / 360f)) else sh / 360f
        w = sw / scale
        h = sh / scale
        cam.setToOrtho(false, w, h)
        cam.update()
    }

    fun toUiX(sx: Int) = sx / scale
    fun toUiY(sy: Int) = (Gdx.graphics.height - sy) / scale

    override fun touchDown(screenX: Int, screenY: Int, pointer: Int, button: Int): Boolean {
        synchronized(queue) { queue.add(Ev(true, toUiX(screenX), toUiY(screenY), pointer)) }
        return false
    }

    override fun touchUp(screenX: Int, screenY: Int, pointer: Int, button: Int): Boolean {
        synchronized(queue) { queue.add(Ev(false, toUiX(screenX), toUiY(screenY), pointer)) }
        return false
    }

    override fun keyDown(keycode: Int): Boolean {
        if (keycode == com.badlogic.gdx.Input.Keys.BACK || keycode == com.badlogic.gdx.Input.Keys.ESCAPE) backQueued = true
        return false
    }

    fun begin() {
        clock += Gdx.graphics.deltaTime
        val tmp = seenPrev; seenPrev = seenNow; seenNow = tmp; seenNow.clear()
        pressed = false; released = false
        back = backQueued; backQueued = false
        synchronized(queue) {
            // consume events in order: at most one press and one release per frame
            while (queue.isNotEmpty()) {
                val e = queue[0]
                if (e.down) {
                    if (pressed || released) break
                    pressed = true; pressX = e.x; pressY = e.y
                } else {
                    if (released) break
                    released = true; releaseX = e.x; releaseY = e.y
                }
                queue.removeAt(0)
            }
        }
        cam.update()
        batch.projectionMatrix = cam.combined
    }

    fun end() {
        if (released) active = null
    }

    // ---------------------------------------------------------------- enter animations
    var clock = 0f
    private val enterStart = HashMap<String, Float>()
    private var seenNow = HashSet<String>()
    private var seenPrev = HashSet<String>()

    /** Progress 0..1 of the "appear" animation of a panel; restarts whenever the panel was not drawn last frame. */
    fun enter(key: String, dur: Float = 0.22f): Float {
        seenNow.add(key)
        if (key !in seenPrev && enterStart[key]?.let { it == clock } != true) enterStart[key] = clock
        val p = ((clock - (enterStart[key] ?: clock)) / dur).coerceIn(0f, 1f)
        if (p < 1f) { pressed = false }   // ignore taps while the panel is still flying in
        return p
    }

    fun easeOut(p: Float) = 1f - (1f - p) * (1f - p) * (1f - p)

    fun offset(dx: Float, dy: Float) {
        cam.position.set(w / 2 - dx, h / 2 - dy, 0f)
        cam.update()
        batch.projectionMatrix = cam.combined
    }

    fun resetOffset() = offset(0f, 0f)

    /** Draws [body] sliding up and fading in when it first appears. */
    inline fun animated(key: String, dimAlpha: Float, body: () -> Unit) {
        val p = enter(key)
        if (dimAlpha > 0f) dim(dimAlpha * easeOut(p))
        offset(0f, -(1f - easeOut(p)) * 34f)
        try { body() } finally { resetOffset() }
    }

    fun pointerDownIn(x: Float, y: Float, ww: Float, hh: Float): Boolean {
        for (i in 0 until 5) if (Gdx.input.isTouched(i)) {
            val px = toUiX(Gdx.input.getX(i)); val py = toUiY(Gdx.input.getY(i))
            if (px >= x && px <= x + ww && py >= y && py <= y + hh) return true
        }
        return false
    }

    // ----------------------------------------------------------------- drawing
    fun nine(name: String, x: Float, y: Float, ww: Float, hh: Float, color: Color = Color.WHITE, border: Int = 6) {
        val np = nines.getOrPut("$name/$border") { NinePatch(Assets.frame(name).region, border, border, border, border) }
        batch.color = color
        np.draw(batch, x, y, ww, hh)
        batch.color = Color.WHITE
    }

    fun panel(x: Float, y: Float, ww: Float, hh: Float, dark: Boolean = false) = nine(if (dark) "ui_panel_dark" else "ui_panel", x, y, ww, hh)

    fun rect(x: Float, y: Float, ww: Float, hh: Float, c: Color) {
        batch.color = c
        batch.draw(Assets.white, x, y, ww, hh)
        batch.color = Color.WHITE
    }

    fun icon(name: String, x: Float, y: Float, size: Float = 16f, color: Color = Color.WHITE) {
        val f = Assets.frame(name)
        batch.color = color
        batch.draw(f.region, x, y, size * f.w / max(f.w, f.h), size * f.h / max(f.w, f.h))
        batch.color = Color.WHITE
    }

    fun text(s: String, x: Float, y: Float, color: Color = Color.WHITE, big: Boolean = false, scl: Float = 1f, align: Int = Align.left,
             width: Float = 0f, wrap: Boolean = false): Float {
        val f: BitmapFont = if (big) Assets.big else Assets.small
        f.data.setScale(scl)
        f.color = color
        layout.setText(f, s, color, width, align, wrap)
        f.draw(batch, layout, x, y)
        f.data.setScale(1f)
        return layout.height
    }

    fun textWidth(s: String, big: Boolean = false, scl: Float = 1f): Float {
        val f = if (big) Assets.big else Assets.small
        f.data.setScale(scl)
        layout.setText(f, s)
        f.data.setScale(1f)
        return layout.width
    }

    fun bar(x: Float, y: Float, ww: Float, hh: Float, frac: Float, c: Color, back: Color = Color(0.1f, 0.06f, 0.12f, 0.9f)) {
        rect(x - 1, y - 1, ww + 2, hh + 2, Pal.dark)
        rect(x, y, ww, hh, back)
        rect(x, y, ww * frac.coerceIn(0f, 1f), hh, c)
        rect(x, y + hh - 1, ww * frac.coerceIn(0f, 1f), 1f, Color(1f, 1f, 1f, 0.35f))
    }

    // ----------------------------------------------------------------- widgets
    fun hit(x: Float, y: Float, ww: Float, hh: Float, px: Float, py: Float) = px >= x && px <= x + ww && py >= y && py <= y + hh

    /** Returns true when clicked (released inside after pressing inside). */
    fun button(id: String, x: Float, y: Float, ww: Float, hh: Float, label: String = "", style: String = "ui_button", icon: String? = null,
               enabled: Boolean = true, textColor: Color = Color.WHITE, big: Boolean = false, sound: Boolean = true): Boolean {
        if (pressed && hit(x, y, ww, hh, pressX, pressY)) active = id
        val down = active == id && pointerDownIn(x, y, ww, hh)
        val st = if (!enabled) "ui_button_gray" else if (down) (if (style == "ui_button") "ui_button_down" else style) else style
        val oy = if (down) -1f else 0f
        nine(st, x, y + oy, ww, hh, if (down && style != "ui_button") Color(0.8f, 0.8f, 0.8f, 1f) else Color.WHITE)
        var tx = x
        var tw = ww
        if (icon != null) {
            val isz = 16f
            if (label.isEmpty()) icon(icon, x + (ww - isz) / 2, y + (hh - isz) / 2 + oy, isz)
            else { icon(icon, x + 6, y + (hh - isz) / 2 + oy, isz); tx = x + 20; tw = ww - 22 }
        }
        if (label.isNotEmpty()) {
            val f = if (big) Assets.big else Assets.small
            text(label, tx, y + hh / 2 + f.capHeight / 2 + oy + 1, if (enabled) textColor else Color.GRAY, big, align = Align.center, width = tw)
        }
        val clicked = released && active == id && hit(x, y, ww, hh, releaseX, releaseY) && enabled
        if (clicked && sound) Audio.play("click", 0.6f)
        if (released && active == id && !enabled && hit(x, y, ww, hh, releaseX, releaseY)) Audio.play("error", 0.4f)
        return clicked
    }

    /** Invisible hit-zone; returns true on click. */
    fun zone(id: String, x: Float, y: Float, ww: Float, hh: Float): Boolean {
        if (pressed && hit(x, y, ww, hh, pressX, pressY)) active = id
        return released && active == id && hit(x, y, ww, hh, releaseX, releaseY)
    }

    fun slider(id: String, x: Float, y: Float, ww: Float, value: Float): Float {
        var v = value
        if (pressed && hit(x - 6, y - 8, ww + 12, 22f, pressX, pressY)) active = id
        if (active == id) {
            for (i in 0 until 5) if (Gdx.input.isTouched(i)) {
                val px = toUiX(Gdx.input.getX(i))
                v = ((px - x) / ww).coerceIn(0f, 1f)
                break
            }
        }
        rect(x, y + 2, ww, 4f, Pal.dark)
        rect(x, y + 3, ww * v, 2f, Pal.gold)
        val kx = x + ww * v
        nine("ui_button", kx - 6, y - 4, 12f, 14f, border = 5)
        return v
    }

    fun dim(a: Float = 0.6f) = rect(0f, 0f, w, h, Color(0f, 0f, 0.02f, a))
}
