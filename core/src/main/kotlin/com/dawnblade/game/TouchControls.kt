package com.dawnblade.game

import com.badlogic.gdx.Gdx
import com.badlogic.gdx.Input.Keys
import com.badlogic.gdx.graphics.Color
import kotlin.math.abs
import kotlin.math.sqrt

/** Floating virtual joystick (left half) + four big action buttons (right), multi-touch, plus keyboard. */
class TouchControls(val ui: UI) {
    class Btn(val id: String, val icon: String, var x: Float = 0f, var y: Float = 0f, val r: Float) {
        var pointer = -1
        var down = false
        var justDown = false
    }

    val attack = Btn("attack", "ui_sword", r = 30f)
    val jump = Btn("jump", "ui_jump", r = 26f)
    val dash = Btn("dash", "ui_dash", r = 22f)
    val special = Btn("special", "ui_special", r = 22f)
    private val btns = listOf(attack, jump, dash, special)

    var joyPointer = -1
    var joyBaseX = 0f
    var joyBaseY = 0f
    var joyX = 0f
    var joyY = 0f
    val joyR = 30f
    private val wasTouched = BooleanArray(10)
    var specialFrac = 1f     // cooldown fraction for drawing (1 = ready)
    var bot: ((Controls) -> Unit)? = null
    var usedTouch = false

    fun layout() {
        val w = ui.w
        attack.x = w - 58f; attack.y = 60f
        jump.x = w - 130f; jump.y = 40f
        dash.x = w - 40f; dash.y = 132f
        special.x = w - 108f; special.y = 118f
        joyBaseX = 70f; joyBaseY = 62f
    }

    fun reset() {
        joyPointer = -1
        btns.forEach { it.pointer = -1; it.down = false; it.justDown = false }
        for (i in wasTouched.indices) wasTouched[i] = Gdx.input.isTouched(i)
    }

    fun poll(c: Controls) {
        layout()
        btns.forEach { it.justDown = false }
        for (i in 0 until 10) {
            val t = Gdx.input.isTouched(i)
            val x = ui.toUiX(Gdx.input.getX(i))
            val y = ui.toUiY(Gdx.input.getY(i))
            if (t && !wasTouched[i]) {
                usedTouch = true
                // new touch: buttons first (generous radius), then joystick zone
                var taken = false
                for (b in btns) {
                    val dx = x - b.x; val dy = y - b.y
                    if (dx * dx + dy * dy < (b.r + 10f) * (b.r + 10f) && b.pointer == -1) {
                        b.pointer = i; b.down = true; b.justDown = true; taken = true; break
                    }
                }
                if (!taken && joyPointer == -1 && x < ui.w * 0.48f && y < ui.h - 52f) {
                    joyPointer = i
                    joyBaseX = x.coerceIn(joyR + 6f, ui.w * 0.48f - joyR)
                    joyBaseY = y.coerceIn(joyR + 6f, ui.h - 80f)
                    joyX = 0f; joyY = 0f
                }
            }
            if (t && joyPointer == i) {
                var dx = x - joyBaseX
                var dy = y - joyBaseY
                val d = sqrt(dx * dx + dy * dy)
                if (d > joyR) {
                    // drag the base along so the stick never "sticks"
                    val over = d - joyR
                    joyBaseX += dx / d * over; joyBaseY += dy / d * over
                    dx = dx / d * joyR; dy = dy / d * joyR
                }
                joyX = dx / joyR; joyY = dy / joyR
            }
            if (!t && wasTouched[i]) {
                if (joyPointer == i) { joyPointer = -1; joyX = 0f; joyY = 0f }
                btns.forEach { if (it.pointer == i) { it.pointer = -1; it.down = false } }
            }
            wasTouched[i] = t
        }
        if (joyPointer == -1) { joyBaseX = 70f; joyBaseY = 62f }
        val mx = if (abs(joyX) < 0.18f) 0f else joyX.coerceIn(-1f, 1f)
        c.moveX = if (abs(mx) > 0.85f) Math.signum(mx) else mx / 0.85f
        c.down = joyY < -0.6f && abs(joyX) < 0.6f
        c.jump = jump.justDown
        c.jumpHeld = jump.down
        c.attack = attack.down          // holding attack chains the combo
        c.attackHeld = attack.down
        c.dash = dash.justDown
        c.special = special.justDown
        keyboard(c)
        bot?.invoke(c)
    }

    private fun keyboard(c: Controls) {
        val inp = Gdx.input
        var kx = 0f
        if (inp.isKeyPressed(Keys.A) || inp.isKeyPressed(Keys.LEFT)) kx -= 1f
        if (inp.isKeyPressed(Keys.D) || inp.isKeyPressed(Keys.RIGHT)) kx += 1f
        if (kx != 0f) c.moveX = kx
        if (inp.isKeyPressed(Keys.S) || inp.isKeyPressed(Keys.DOWN)) c.down = true
        if (inp.isKeyJustPressed(Keys.SPACE) || inp.isKeyJustPressed(Keys.W) || inp.isKeyJustPressed(Keys.UP)) c.jump = true
        if (inp.isKeyPressed(Keys.SPACE) || inp.isKeyPressed(Keys.W) || inp.isKeyPressed(Keys.UP)) c.jumpHeld = true
        if (inp.isKeyPressed(Keys.J)) { c.attack = true; c.attackHeld = true }
        if (inp.isKeyJustPressed(Keys.K) || inp.isKeyJustPressed(Keys.SHIFT_LEFT)) c.dash = true
        if (inp.isKeyJustPressed(Keys.L)) c.special = true
        if (inp.isKeyJustPressed(Keys.Q)) c.potion = true
    }

    fun draw() {
        layout()
        val b = ui.batch
        // joystick
        val base = Assets.frame("ui_joy_base")
        val knob = Assets.frame("ui_joy_knob")
        val active = joyPointer != -1
        b.setColor(1f, 1f, 1f, if (active) 0.9f else 0.45f)
        b.draw(base.region, joyBaseX - 41f, joyBaseY - 41f, 82f, 82f)
        b.draw(knob.region, joyBaseX + joyX * joyR - 17f, joyBaseY + joyY * joyR - 17f, 34f, 34f)
        b.color = Color.WHITE
        for (bt in btns) {
            val f = Assets.frame(if (bt.down) "ui_touch_btn_down" else "ui_touch_btn")
            val s = bt.r * 2 + 2
            b.setColor(1f, 1f, 1f, if (bt.down) 0.95f else 0.7f)
            b.draw(f.region, bt.x - s / 2, bt.y - s / 2, s, s)
            val isz = if (bt === attack) 32f else if (bt === jump) 24f else 16f
            if (bt === special && specialFrac < 1f) {
                // cooldown: dark fill rising from the bottom
                ui.rect(bt.x - bt.r * 0.7f, bt.y - bt.r * 0.7f, bt.r * 1.4f, bt.r * 1.4f * (1f - specialFrac), Color(0f, 0f, 0f, 0.55f))
                b.setColor(0.5f, 0.5f, 0.6f, 0.7f)
            } else b.setColor(1f, 1f, 1f, 0.9f)
            val fi = Assets.frame(bt.icon)
            b.draw(fi.region, bt.x - isz / 2, bt.y - isz / 2, isz, isz)
            b.color = Color.WHITE
        }
    }
}
