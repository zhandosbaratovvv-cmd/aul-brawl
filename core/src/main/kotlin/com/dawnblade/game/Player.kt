package com.dawnblade.game

import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.math.MathUtils
import com.badlogic.gdx.math.Rectangle
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sign

class Player(val world: World, x: Float, y: Float) : Body(x, y, 11f, 26f) {
    enum class State { NORMAL, ATTACK, DASH, SPECIAL, HURT, DEAD }

    var state = State.NORMAL
    var hp = 100f
    var stateT = 0f
    var animT = 0f
    var anim = "hero_idle"
    var iframes = 0f
    var coyote = 0f
    var jumpBuffer = 0f
    var jumpsLeft = 1
    var flipping = false
    var dashCd = 0f
    var specialCd = 0f
    var specialMax = 7f
    var combo = 0
    var comboQueued = false
    var comboReset = 0f
    private var attackDur = 0.3f
    private var swingHit = HashSet<Int>()
    private var swingDone = false
    private var stepT = 0f
    private var wasOnGround = true
    private var deathT = 0f
    private var lastSafeX = x
    private var lastSafeY = y
    private var spikeCd = 0f
    private var dropT = 0f
    private var afterImageT = 0f
    val afterImages = ArrayList<FloatArray>()   // x, y, frameIdx, life, flip

    val dead get() = state == State.DEAD
    val invulnerable get() = iframes > 0f || state == State.DASH || state == State.SPECIAL
    val runSpeed get() = 112f * (1f + world.stats.move / 100f)

    fun heal(v: Float, show: Boolean = true) {
        if (dead || v <= 0f) return
        val before = hp
        hp = min(world.stats.maxHp, hp + v)
        val gained = hp - before
        if (show && gained >= 1f) world.texts.add(FloatText("+${gained.toInt()}", x, top + 6f, Pal.heal, false))
    }

    fun update(dt: Float, c: Controls) {
        stateT += dt
        animT += dt
        iframes = max(0f, iframes - dt)
        dashCd = max(0f, dashCd - dt)
        specialCd = max(0f, specialCd - dt)
        spikeCd = max(0f, spikeCd - dt)
        comboReset = max(0f, comboReset - dt)
        if (comboReset <= 0f && state != State.ATTACK) combo = 0
        specialMax = 7f * (1f - world.stats.cdr / 100f)
        afterImages.removeAll { it[3] -= dt; it[3] <= 0f }

        if (state == State.DEAD) {
            deathT += dt
            vx *= 0.9f
            world.move(this, dt)
            setAnim("hero_death", false)
            if (deathT > 1.8f && deathT - dt <= 1.8f) world.events.onPlayerDied()
            return
        }

        if (onGround) {
            coyote = 0.1f
            jumpsLeft = 1
            flipping = false
            if (!world.spikeAt(this) && abs(vx) < 400) { lastSafeX = x; lastSafeY = y }
        } else coyote = max(0f, coyote - dt)
        if (c.jump) jumpBuffer = 0.13f else jumpBuffer = max(0f, jumpBuffer - dt)
        if (c.potion) world.usePotion()

        when (state) {
            State.NORMAL -> normal(dt, c)
            State.ATTACK -> attacking(dt, c)
            State.DASH -> dashing(dt)
            State.SPECIAL -> special(dt)
            State.HURT -> {
                vx *= 0.92f
                if (stateT > 0.28f) state = State.NORMAL
                setAnim("hero_hurt", false)
            }
            State.DEAD -> {}
        }
        if (c.down && c.jump && onGround && standingOnPlatform()) dropT = 0.25f
        dropT = max(0f, dropT - dt)
        dropThrough = dropT > 0f
        world.move(this, dt)
        // landing
        if (onGround && !wasOnGround) {
            Audio.play("land", 0.6f)
            world.particles.burst(x, y, 6, Pal.dust, 50f, 0.35f, 2f, 50f, spread = 160f)
            world.fx.add(FxAnim("fx_dust", x, y + 5f, 16f, scale = 0.8f))
        }
        wasOnGround = onGround
        // spikes & pits
        if (spikeCd <= 0f && world.spikeAt(this)) {
            spikeCd = 0.6f
            if (!invulnerable) world.hurtPlayer(world.stats.maxHp * 0.12f / world.dmgScale, x - facing, 0f)
            vy = 360f
            jumpsLeft = 1
        }
        if (y < -40f) { // safety: fell out of the world
            x = lastSafeX; y = lastSafeY + 4f; vx = 0f; vy = 0f
            world.hurtPlayer(world.stats.maxHp * 0.1f / world.dmgScale, x, 0f)
        }
        if (state == State.DASH || flipping && vy > 0) {
            afterImageT -= dt
            if (afterImageT <= 0f) {
                afterImageT = 0.035f
                afterImages.add(floatArrayOf(x, y, frameIndex().toFloat(), 0.22f, if (facing < 0) 1f else 0f, animIdOf(anim)))
            }
        }
    }

    private fun normal(dt: Float, c: Controls) {
        val target = c.moveX * runSpeed
        val accel = if (onGround) 1500f else 950f
        vx = approach(vx, target, accel * dt)
        if (abs(c.moveX) > 0.2f) facing = sign(c.moveX).toInt()
        // jump
        if (jumpBuffer > 0f && !(c.down && onGround && standingOnPlatform())) {
            if (coyote > 0f) {
                vy = 300f; coyote = 0f; jumpBuffer = 0f
                Audio.play("jump", 0.7f)
                world.particles.burst(x, y, 6, Pal.dust, 60f, 0.3f, 2f, 0f, spread = 120f)
            } else if (jumpsLeft > 0) {
                vy = 275f; jumpsLeft--; jumpBuffer = 0f; flipping = true; animT = 0f
                Audio.play("djump", 0.7f)
                world.fx.add(FxAnim("fx_ring", x, y, 18f, scale = 0.35f, color = Color(0.8f, 0.95f, 1f, 0.7f), additive = true))
                world.particles.burst(x, y, 10, Pal.cyan, 90f, 0.35f, 2f, 0f, true, spread = 180f, dir = -90f)
            }
        }
        if (!c.jumpHeld && vy > 120f) vy -= 1400f * dt   // variable jump height
        if (c.dash && dashCd <= 0f) { startDash(c); return }
        if (c.special && specialCd <= 0f) { startSpecial(); return }
        if (c.attack) { startAttack(); return }
        // animation
        if (!onGround) {
            if (flipping && vy > -40f) setAnim("hero_flip", true, 16f)
            else setAnim("hero_jump", false).also { animT = if (vy > 0) 0f else 0.2f }
        } else if (abs(vx) > 15f) {
            setAnim("hero_run", true, 13f * (abs(vx) / 112f).coerceIn(0.7f, 1.5f))
            stepT -= dt
            if (stepT <= 0f) {
                stepT = 0.3f
                Audio.play("step", 0.35f, 0.15f)
                if (MathUtils.randomBoolean(0.5f)) world.particles.spawn(x - facing * 4, y + 1, -facing * 20f, 15f, 0.3f, 2f, Pal.dust, 60f)
            }
        } else setAnim("hero_idle", true, 6f)
    }

    private fun standingOnPlatform(): Boolean = !world.solidAt(x, y - 1) && world.standable(x, y - 1)

    private fun startDash(c: Controls) {
        state = State.DASH
        stateT = 0f
        if (abs(c.moveX) > 0.2f) facing = sign(c.moveX).toInt()
        vx = facing * 320f
        vy = 0f
        dashCd = 0.55f
        Audio.play("dash", 0.8f)
        world.particles.burst(x, cy, 10, Pal.dust, 80f, 0.3f, 2f, 0f, spread = 60f, dir = if (facing > 0) 180f else 0f)
        setAnim("hero_dash", true, 18f)
    }

    private fun dashing(dt: Float) {
        vy = 0f
        useGravity = false
        vx = facing * 320f
        setAnim("hero_dash", true, 18f)
        if (stateT > 0.17f || hitWallX) {
            useGravity = true
            state = State.NORMAL
            vx = facing * runSpeed * 0.8f
            iframes = max(iframes, 0.08f)
        }
    }

    private fun startAttack() {
        if (comboReset <= 0f) combo = 0
        combo = combo % 3 + 1
        state = State.ATTACK
        stateT = 0f
        comboQueued = false
        swingHit.clear()
        swingDone = false
        val base = when (combo) { 1 -> 0.28f; 2 -> 0.28f; else -> 0.4f }
        attackDur = base / world.stats.atkSpeed.coerceAtLeast(0.5f)
        Audio.play(if (combo == 3) "swing_heavy" else "swing", 0.8f, pitch = 1f + (combo - 1) * 0.06f)
        if (onGround) vx = facing * (if (combo == 3) 90f else 45f)
        if (combo == 3 && onGround) vy = 120f
        val slash = when (combo) { 1 -> "fx_slash1"; 2 -> "fx_slash2"; else -> "fx_slash3" }
        world.fxFront.add(FxAnim(slash, x, y + 4f, Assets.anim(slash).size / (attackDur * 0.85f), flip = facing < 0, follow = this, oy = 4f,
            color = if (combo == 3) Color(1f, 0.95f, 0.75f, 0.95f) else Color(0.85f, 1f, 1f, 0.9f)))
        setAnim("hero_atk$combo", false, Assets.anim("hero_atk$combo").size / attackDur)
    }

    private fun attacking(dt: Float, c: Controls) {
        val p = stateT / attackDur
        if (onGround) vx = approach(vx, c.moveX * runSpeed * 0.25f, 900f * dt) else vx = approach(vx, c.moveX * runSpeed * 0.7f, 600f * dt)
        if (c.attack && p > 0.35f) comboQueued = true
        if (c.dash && dashCd <= 0f && p > 0.3f) { startDash(c); return }
        if (c.jump && coyote > 0f && p > 0.5f) { state = State.NORMAL; return }
        if (p in 0.22f..0.62f && !swingDone) {
            val reach = if (combo == 3) 40f else 34f
            val hb = Rectangle(if (facing > 0) x - 4f else x - reach, y - 2f, reach + 4f, if (combo == 3) 40f else 34f)
            val heavy = combo == 3
            val mult = when (combo) { 1 -> 1f; 2 -> 1.15f; else -> 1.9f }
            for (e in targets()) {
                if (!e.alive || e.hitId in swingHit) continue
                if (overlapsTarget(e, hb)) {
                    swingHit.add(e.hitId)
                    world.hitEnemy(e, world.stats.rollDamage() * mult, if (heavy) 190f else 110f, x, heavy)
                }
            }
            if (p > 0.55f) swingDone = true
        }
        if (stateT >= attackDur) {
            comboReset = 0.35f
            state = State.NORMAL
            stateT = 0f
            if (comboQueued && combo < 3) startAttack()
            else if (combo >= 3) combo = 0
        }
    }

    fun targets(): List<Damageable> {
        val list = ArrayList<Damageable>(world.enemies.size + 1)
        list.addAll(world.enemies)
        world.boss?.let { if (world.bossStarted) list.add(it) }
        world.chests.forEach { if (!it.opened) list.add(it) }
        return list
    }

    private fun overlapsTarget(e: Damageable, r: Rectangle): Boolean = when (e) {
        is Body -> e.overlaps(r)
        else -> false
    }

    private fun startSpecial() {
        state = State.SPECIAL
        stateT = 0f
        specialCd = specialMax
        vx = 0f
        Audio.play("special")
        world.particles.burst(x, cy, 20, Pal.cyan, 60f, 0.5f, 2f, 0f, true)
        setAnim("hero_special", false, 12f)
    }

    private var waveFired = false
    private fun special(dt: Float) {
        vx = approach(vx, 0f, 800f * dt)
        if (stateT < 0.22f) {
            useGravity = false
            vy = 10f
            if (MathUtils.randomBoolean(0.6f)) world.particles.spawn(x + MathUtils.random(-14f, 14f), y + MathUtils.random(0f, 30f), 0f, 0f, 0.3f, 2f, Pal.cyan, -40f, true)
            waveFired = false
        } else if (!waveFired) {
            waveFired = true
            useGravity = true
            val dmg = world.stats.rollDamage() * 3.2f * (1f + world.stats.specialPct / 100f)
            world.projectiles.add(Projectile.heroWave(world, x + facing * 14f, y + 14f, facing, dmg))
            world.addShake(0.3f)
            vx = -facing * 60f
        }
        if (stateT > 0.42f) { useGravity = true; state = State.NORMAL }
    }

    fun hurt(dmg: Float, fromX: Float, knock: Float) {
        hp -= dmg
        iframes = 0.9f
        Audio.play("hurt")
        if (hp <= 0f) {
            hp = 0f
            state = State.DEAD
            stateT = 0f
            deathT = 0f
            vx = if (fromX < x) 80f else -80f
            vy = 150f
            animT = 0f
            world.addShake(0.6f)
            return
        }
        if (state != State.SPECIAL) {
            state = State.HURT
            stateT = 0f
            vx = if (fromX < x) knock else -knock
            vy = if (knock > 0) 140f else vy
            animT = 0f
        }
    }

    fun revive() {
        state = State.NORMAL
        hp = world.stats.maxHp * 0.5f
        iframes = 2f
    }

    // ------------------------------------------------------------------ animation
    private fun setAnim(name: String, loop: Boolean, fps: Float = 10f) {
        if (anim != name) { anim = name; animT = 0f }
        animLoop = loop
        animFps = fps
    }

    var animLoop = true
    var animFps = 10f
    fun frameIndex(): Int {
        val n = Assets.anim(anim).size
        val i = (animT * animFps).toInt()
        return if (animLoop) i % n else min(i, n - 1)
    }

    private val animIds = HashMap<String, Int>()
    val animNames = ArrayList<String>()
    private fun animIdOf(n: String): Float = animIds.getOrPut(n) { animNames.add(n); animNames.size - 1 }.toFloat()

    private fun approach(v: Float, t: Float, d: Float) = if (v < t) min(v + d, t) else max(v - d, t)
}
