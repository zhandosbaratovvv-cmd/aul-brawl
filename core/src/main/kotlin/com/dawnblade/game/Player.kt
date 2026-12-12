package com.dawnblade.game

import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.math.MathUtils
import com.badlogic.gdx.math.Rectangle
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sign

class Player(val world: World, x: Float, y: Float) : Body(x, y, 11f, 26f) {
    enum class State { NORMAL, ATTACK, DASH, ROLL, SPECIAL, HURT, DEAD }

    companion object {
        // ---- movement tuning (pixels, seconds). Momentum-heavy, Super-Meat-Boy-like feel.
        const val RUN_MAX = 150f          // top run speed
        const val GROUND_ACCEL = 1050f    // speeding up on the ground
        const val GROUND_FRICTION = 1500f // releasing the stick
        const val SKID_ACCEL = 1650f      // input against momentum: hard skid
        const val AIR_ACCEL = 820f
        const val AIR_TURN = 1500f
        const val AIR_DRAG = 160f         // air keeps momentum when no input
        const val OVERSPEED_DECAY = 260f  // speed above max (roll-jumps, wall-jumps) bleeds off slowly
        const val JUMP_V = 335f
        const val DJUMP_V = 295f
        const val WALL_JUMP_VX = 215f
        const val WALL_JUMP_VY = 315f
        const val WALL_SLIDE_MAX = 75f
        const val FALL_MAX = 430f
        const val FAST_FALL_MAX = 600f
        const val ROLL_TIME = 0.36f
        const val ROLL_SPEED0 = 300f
        const val ROLL_SPEED1 = 165f
        const val STAND_H = 26f
        const val ROLL_H = 13f
    }

    var state = State.NORMAL
    var hp = 100f
    var stateT = 0f
    var animT = 0f
    var anim = "hero_idle"
    var iframes = 0f
    var coyote = 0f
    var jumpBuffer = 0f
    var jumpsLeft = 1
    var airDashes = 1
    var flipping = false
    var dashCd = 0f
    var rollCd = 0f
    var specialCd = 0f
    var specialMax = 7f
    var combo = 0
    var comboQueued = false
    var comboReset = 0f
    // squash & stretch, applied around the feet when drawing
    var sx = 1f
    var sy = 1f
    var wallDir = 0
    var wallSliding = false
    private var wallCoyote = 0f
    private var lastWallDir = 0
    private var wallJumpLock = 0f
    private var jumping = false      // vertical speed comes from a player jump (can be cut short)
    private var skidding = false
    private var skidT = 0f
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
    private var preVy = 0f
    private var airTime = 0f
    val afterImages = ArrayList<FloatArray>()   // x, y, frameIdx, life, flip, animId

    val dead get() = state == State.DEAD
    val rollInvuln get() = state == State.ROLL && stateT < ROLL_TIME * 0.85f
    val invulnerable get() = iframes > 0f || state == State.DASH || state == State.SPECIAL || rollInvuln
    val runSpeed get() = RUN_MAX * (1f + world.stats.move / 100f)

    fun heal(v: Float, show: Boolean = true) {
        if (dead || v <= 0f) return
        val before = hp
        hp = min(world.stats.maxHp, hp + v)
        val gained = hp - before
        if (show && gained >= 1f) world.texts.add(FloatText("+${gained.toInt()}", x, top + 6f, Pal.heal, false))
    }

    fun squash(ax: Float, ay: Float) { sx = ax; sy = ay }

    fun update(dt: Float, c: Controls) {
        stateT += dt
        animT += dt
        iframes = max(0f, iframes - dt)
        dashCd = max(0f, dashCd - dt)
        rollCd = max(0f, rollCd - dt)
        specialCd = max(0f, specialCd - dt)
        spikeCd = max(0f, spikeCd - dt)
        comboReset = max(0f, comboReset - dt)
        wallJumpLock = max(0f, wallJumpLock - dt)
        wallCoyote = max(0f, wallCoyote - dt)
        if (comboReset <= 0f && state != State.ATTACK) combo = 0
        specialMax = 7f * (1f - world.stats.cdr / 100f)
        afterImages.removeAll { it[3] -= dt; it[3] <= 0f }
        // squash & stretch spring back
        val k = min(1f, dt * 13f)
        sx += (1f - sx) * k
        sy += (1f - sy) * k

        if (state == State.DEAD) {
            deathT += dt
            vx *= 0.9f
            gravScale = 1f
            world.move(this, dt)
            setAnim("hero_death", false)
            if (deathT > 1.8f && deathT - dt <= 1.8f) world.events.onPlayerDied()
            return
        }

        if (onGround) {
            coyote = 0.1f
            jumpsLeft = 1
            airDashes = 1
            flipping = false
            airTime = 0f
            if (!world.spikeAt(this) && abs(vx) < 400) { lastSafeX = x; lastSafeY = y }
        } else { coyote = max(0f, coyote - dt); airTime += dt }
        if (c.jump) jumpBuffer = 0.13f else jumpBuffer = max(0f, jumpBuffer - dt)
        if (c.potion) world.usePotion()

        // wall contact (only meaningful in the air)
        wallDir = 0
        if (!onGround && state != State.ROLL) {
            if (wallAt(1)) wallDir = 1 else if (wallAt(-1)) wallDir = -1
        }

        when (state) {
            State.NORMAL -> normal(dt, c)
            State.ATTACK -> attacking(dt, c)
            State.DASH -> dashing(dt, c)
            State.ROLL -> rolling(dt, c)
            State.SPECIAL -> special(dt)
            State.HURT -> {
                vx *= 0.92f
                gravScale = 1f
                if (stateT > 0.28f) state = State.NORMAL
                setAnim("hero_hurt", false)
            }
            State.DEAD -> {}
        }
        if (c.down && c.jump && onGround && standingOnPlatform()) dropT = 0.25f
        dropT = max(0f, dropT - dt)
        dropThrough = dropT > 0f
        cornerCorrection(dt)
        preVy = vy
        world.move(this, dt)
        // landing
        if (onGround && !wasOnGround) land(preVy)
        wasOnGround = onGround
        // spikes & pits
        if (spikeCd <= 0f && world.spikeAt(this)) {
            spikeCd = 0.6f
            if (!invulnerable) world.hurtPlayer(world.stats.maxHp * 0.12f / world.dmgScale, x - facing, 0f)
            vy = 380f
            jumpsLeft = 1
            airDashes = 1
            squash(0.7f, 1.35f)
        }
        if (y < -40f) { // safety: fell out of the world
            x = lastSafeX; y = lastSafeY + 4f; vx = 0f; vy = 0f
            world.hurtPlayer(world.stats.maxHp * 0.1f / world.dmgScale, x, 0f)
        }
        // speed trails
        val fast = abs(vx) > runSpeed * 1.05f
        if (state == State.DASH || state == State.ROLL || (flipping && vy > 0) || fast) {
            afterImageT -= dt
            if (afterImageT <= 0f) {
                afterImageT = if (state == State.DASH) 0.03f else 0.05f
                afterImages.add(floatArrayOf(x, y, frameIndex().toFloat(), if (fast && state == State.NORMAL) 0.14f else 0.22f, if (facing < 0) 1f else 0f, animIdOf(anim)))
            }
        }
    }

    private fun wallAt(dir: Int): Boolean {
        val px = if (dir > 0) right + 1.5f else left - 1.5f
        return world.solidAt(px, y + 5f) && world.solidAt(px, y + h - 5f)
    }

    /** Nudge around ceiling corners so jumps don't get eaten by a 1-3 px overlap. */
    private fun cornerCorrection(dt: Float) {
        if (vy <= 0f) return
        val ahead = top + vy * dt + 1f
        val l = world.solidAt(left + 0.5f, ahead)
        val r = world.solidAt(right - 0.5f, ahead)
        if (l && !r && !world.solidAt(left + 4.5f, ahead)) x += 4f
        else if (r && !l && !world.solidAt(right - 4.5f, ahead)) x -= 4f
    }

    private fun land(impactVy: Float) {
        jumping = false
        val hard = impactVy < -380f
        val k = ((-impactVy) / 520f).coerceIn(0.12f, 0.45f)
        squash(1f + k, 1f - k * 0.9f)
        Audio.play("land", if (hard) 0.9f else 0.5f, pitch = if (hard) 0.85f else 1.05f)
        world.particles.burst(x, y, if (hard) 14 else 6, Pal.dust, if (hard) 90f else 55f, 0.4f, 2f, 60f, spread = 70f, dir = if (facing > 0) 160f else 20f)
        world.particles.burst(x, y, if (hard) 14 else 6, Pal.dust, if (hard) 90f else 55f, 0.4f, 2f, 60f, spread = 70f, dir = if (facing > 0) 20f else 160f)
        world.fx.add(FxAnim("fx_dust", x, y + 5f, 16f, scale = if (hard) 1.2f else 0.8f))
        if (hard) world.addShake(0.12f)
        if (state == State.NORMAL && abs(vx) < 30f) { setAnim("hero_land", false); animT = 0f }
    }

    private fun groundJump() {
        vy = JUMP_V
        // a running jump carries a little extra momentum
        if (abs(vx) > runSpeed * 0.8f) vx *= 1.06f
        coyote = 0f; jumpBuffer = 0f; jumping = true
        squash(0.72f, 1.32f)
        Audio.play("jump", 0.7f)
        world.particles.burst(x, y, 8, Pal.dust, 70f, 0.3f, 2f, 0f, spread = 120f)
    }

    private fun normal(dt: Float, c: Controls) {
        val input = if (wallJumpLock > 0f) c.moveX * 0.15f else c.moveX
        val max = runSpeed
        val target = input * max
        val opposing = input != 0f && abs(vx) > 10f && sign(input) != sign(vx)
        val accel = if (onGround) {
            if (input == 0f) GROUND_FRICTION else if (opposing) SKID_ACCEL else GROUND_ACCEL
        } else {
            if (input == 0f) AIR_DRAG else if (opposing) AIR_TURN else AIR_ACCEL
        }
        vx = if (abs(vx) > max && !opposing && abs(input) > 0.1f) approach(vx, sign(vx) * max, (if (onGround) OVERSPEED_DECAY * 1.6f else OVERSPEED_DECAY * 0.55f) * dt)
        else approach(vx, target, accel * dt)
        if (abs(input) > 0.2f) facing = sign(input).toInt()

        // skid: turning against fast momentum on the ground
        val wasSkid = skidding
        skidding = onGround && opposing && abs(vx) > 70f
        if (skidding) {
            skidT -= dt
            if (!wasSkid) { squash(1.15f, 0.88f); Audio.play("step", 0.6f, pitch = 1.6f) }
            if (MathUtils.randomBoolean(0.7f)) world.particles.spawn(x + sign(vx) * 4f, y + 1f, -vx * 0.2f + MathUtils.random(-15f, 15f), MathUtils.random(10f, 40f), 0.35f, 2f, Pal.dust, 120f)
            if (skidT <= 0f) { skidT = 0.09f; Audio.play("step", 0.3f, pitch = 1.8f, minGapMs = 60) }
        }

        // wall slide
        wallSliding = wallDir != 0 && vy < 0f && c.moveX * wallDir > 0.3f && wallJumpLock <= 0f
        if (wallDir != 0) { wallCoyote = 0.12f; lastWallDir = wallDir }
        if (wallSliding) {
            jumpsLeft = 1
            airDashes = 1
            flipping = false
            facing = -wallDir
            if (MathUtils.randomBoolean(0.5f)) world.particles.spawn(x + wallDir * 6f, y + h - 6f, -wallDir * 10f, 20f, 0.3f, 2f, Pal.dust, 60f)
            stepT -= dt
            if (stepT <= 0f) { stepT = 0.12f; Audio.play("step", 0.2f, pitch = 1.4f, minGapMs = 80) }
        }

        // ---- jumping (buffered + coyote, wall jumps, double jump)
        if (jumpBuffer > 0f && !(c.down && onGround && standingOnPlatform())) {
            if (coyote > 0f) groundJump()
            else if (wallCoyote > 0f && lastWallDir != 0) {
                vx = -lastWallDir * WALL_JUMP_VX
                vy = WALL_JUMP_VY
                facing = -lastWallDir
                wallJumpLock = 0.13f
                wallCoyote = 0f; jumpBuffer = 0f; jumping = true
                jumpsLeft = 1
                squash(0.75f, 1.3f)
                Audio.play("jump", 0.75f, pitch = 1.15f)
                world.particles.burst(x + lastWallDir * 6f, y + 10f, 10, Pal.dust, 80f, 0.35f, 2f, 0f, spread = 90f, dir = if (lastWallDir > 0) 180f else 0f)
                world.fx.add(FxAnim("fx_ring", x + lastWallDir * 6f, y + 12f, 18f, scale = 0.3f, color = Color(1f, 1f, 1f, 0.6f), additive = true))
            } else if (jumpsLeft > 0) {
                vy = DJUMP_V; jumpsLeft--; jumpBuffer = 0f; flipping = true; animT = 0f; jumping = true
                squash(0.8f, 1.25f)
                Audio.play("djump", 0.7f)
                world.fx.add(FxAnim("fx_ring", x, y, 18f, scale = 0.35f, color = Color(0.8f, 0.95f, 1f, 0.7f), additive = true))
                world.particles.burst(x, y, 10, Pal.cyan, 90f, 0.35f, 2f, 0f, true, spread = 180f, dir = -90f)
            }
        }
        applyGravity(c)

        if (c.dash) {
            if (onGround && rollCd <= 0f) { startRoll(c); return }
            if (!onGround && airDashes > 0 && dashCd <= 0f) { startDash(c); return }
        }
        if (c.special && specialCd <= 0f) { startSpecial(); return }
        if (c.attack) { startAttack(); return }

        // ---- animation
        if (!onGround) {
            when {
                wallSliding -> setAnim("hero_wall", true, 8f)
                flipping && vy > -40f -> setAnim("hero_flip", true, 18f)
                else -> setAnim("hero_jump", false).also { animT = if (vy > 40f) 0f else 0.2f }
            }
        } else if (skidding) {
            setAnim("hero_skid", false)
        } else if (anim == "hero_land" && animT < 0.08f && abs(vx) < 30f) {
            // brief crouch after landing
        } else if (abs(vx) > 12f) {
            val sp = abs(vx) / runSpeed
            setAnim("hero_run", true, 9f + 9f * sp.coerceIn(0f, 1.4f))
            val fi = frameIndex()
            if ((fi == 1 || fi == 5) && fi != lastStepFrame) {
                Audio.play("step", 0.3f + 0.15f * sp, 0.15f)
                world.particles.spawn(x - facing * 4, y + 1, -facing * 25f * sp, 12f, 0.3f, 2f, Pal.dust, 60f)
            }
            lastStepFrame = fi
            if (sp > 0.95f && MathUtils.randomBoolean(0.3f)) world.particles.spawn(x - facing * 6, y + 2, -facing * 40f, MathUtils.random(5f, 25f), 0.3f, 2f, Pal.dust, 40f)
        } else setAnim("hero_idle", true, 6f)
    }

    private var lastStepFrame = -1

    /** Gravity shaping: snappy rise, floaty apex while holding jump, heavy fall, fast-fall with down. */
    private fun applyGravity(c: Controls) {
        if (jumping && !c.jumpHeld && vy > 0f) { vy *= 0.45f; jumping = false }   // short hop
        maxFall = FALL_MAX
        gravScale = when {
            wallSliding -> { maxFall = WALL_SLIDE_MAX; 0.8f }
            vy > 0f && abs(vy) < 55f && c.jumpHeld -> 0.5f            // apex hang
            vy > 0f -> 1.0f
            c.down && !onGround -> { maxFall = FAST_FALL_MAX; 2.1f }  // fast fall
            else -> 1.45f
        }
        if (vy < -FAST_FALL_MAX * 0.9f && !onGround) sy = max(sy, 1.12f).also { sx = min(sx, 0.9f) }
    }

    private fun standingOnPlatform(): Boolean = !world.solidAt(x, y - 1) && world.standable(x, y - 1)

    // ------------------------------------------------------------------ roll (ground)
    private fun startRoll(c: Controls) {
        state = State.ROLL
        stateT = 0f
        if (abs(c.moveX) > 0.2f) facing = sign(c.moveX).toInt()
        vx = facing * max(ROLL_SPEED0, abs(vx) * 1.05f)
        h = ROLL_H
        rollCd = 0.22f
        jumping = false
        squash(1.25f, 0.75f)
        Audio.play("dash", 0.7f, pitch = 0.8f)
        Audio.play("land", 0.35f, pitch = 1.3f)
        world.particles.burst(x, y + 2f, 10, Pal.dust, 90f, 0.35f, 2f, 60f, spread = 50f, dir = if (facing > 0) 160f else 20f)
        setAnim("hero_roll", true, 18f)
    }

    private fun canStand(): Boolean {
        val probeY = y + STAND_H - 1f
        return !world.solidAt(left + 1f, probeY) && !world.solidAt(right - 1f, probeY) && !world.solidAt(x, probeY)
    }

    private fun endRoll() {
        h = STAND_H
        state = State.NORMAL
        stateT = 0f
        squash(0.9f, 1.12f)
    }

    private fun rolling(dt: Float, c: Controls) {
        val t = (stateT / ROLL_TIME).coerceIn(0f, 1f)
        val speed = ROLL_SPEED0 + (ROLL_SPEED1 - ROLL_SPEED0) * t
        if (onGround) vx = facing * max(speed, if (stateT > ROLL_TIME) 60f else 0f)
        maxFall = FALL_MAX
        gravScale = 1.45f
        setAnim("hero_roll", true, 18f * (abs(vx) / ROLL_SPEED1).coerceIn(0.5f, 1.6f))
        if (onGround && MathUtils.randomBoolean(0.5f)) world.particles.spawn(x - facing * 5f, y + 1f, -facing * 30f, MathUtils.random(10f, 30f), 0.3f, 2f, Pal.dust, 80f)
        // roll-jump: keep the roll's momentum for a long, fast jump
        if (jumpBuffer > 0f && (onGround || coyote > 0f) && stateT > 0.05f && canStand()) {
            endRoll()
            vx = facing * max(abs(vx), runSpeed * 1.25f)
            groundJump()
            world.particles.burst(x, y, 8, Pal.cyan, 70f, 0.3f, 2f, 0f, true, spread = 90f, dir = if (facing > 0) 180f else 0f)
            return
        }
        if (c.attack && stateT > ROLL_TIME * 0.5f && canStand()) { endRoll(); startAttack(); return }
        if (hitWallX && onGround) {
            vx = 0f
            if (canStand()) { endRoll(); squash(1.2f, 0.8f); return }
        }
        if (stateT >= ROLL_TIME && canStand()) {
            endRoll()
            vx = facing * min(abs(vx), runSpeed)
        }
    }

    // ------------------------------------------------------------------ air dash
    private fun startDash(c: Controls) {
        state = State.DASH
        stateT = 0f
        if (abs(c.moveX) > 0.2f) facing = sign(c.moveX).toInt()
        vx = facing * 340f
        vy = 0f
        dashCd = 0.35f
        airDashes--
        jumping = false
        squash(1.35f, 0.7f)
        Audio.play("dash", 0.8f)
        world.particles.burst(x, cy, 10, Pal.dust, 80f, 0.3f, 2f, 0f, spread = 60f, dir = if (facing > 0) 180f else 0f)
        setAnim("hero_dash", true, 18f)
    }

    private fun dashing(dt: Float, c: Controls) {
        vy = 0f
        useGravity = false
        vx = facing * 340f
        setAnim("hero_dash", true, 18f)
        if (MathUtils.randomBoolean(0.6f)) world.particles.spawn(x - facing * 6f, cy + MathUtils.random(-6f, 6f), -facing * 60f, 0f, 0.25f, 2f, Pal.cyan, 0f, true)
        if (stateT > 0.16f || hitWallX) {
            useGravity = true
            state = State.NORMAL
            // keep most of the dash momentum: feels fast, not floaty
            vx = facing * max(runSpeed, 230f)
            iframes = max(iframes, 0.06f)
        }
    }

    /** Aim assist: turn toward (and lunge at) the nearest enemy in front-ish range. */
    private fun assistTarget(): Damageable? {
        var best: Damageable? = null
        var bd = Float.MAX_VALUE
        for (e in targets()) {
            if (!e.alive || e !is Body) continue
            val dx = e.x - x
            val dy = e.cy - cy
            if (abs(dy) > 56f || abs(dx) > 96f) continue
            // prefer what we're facing, but accept targets just behind us
            val d = abs(dx) + abs(dy) * 0.6f + (if (dx * facing < 0) 40f else 0f)
            if (d < bd) { bd = d; best = e }
        }
        return best
    }

    private fun startAttack() {
        assistTarget()?.let { t ->
            val b = t as Body
            val dx = b.x - x
            if (abs(dx) > 2f) facing = sign(dx).toInt()
            if (onGround && abs(dx) > 34f) vx = facing * min(260f, (abs(dx) - 26f) * 6f)
        }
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
        if (onGround && abs(vx) < 60f) vx = facing * (if (combo == 3) 90f else 45f)
        if (combo == 3 && onGround) vy = 120f
        squash(if (combo == 3) 1.2f else 1.08f, if (combo == 3) 0.85f else 0.95f)
        val slash = when (combo) { 1 -> "fx_slash1"; 2 -> "fx_slash2"; else -> "fx_slash3" }
        world.fxFront.add(FxAnim(slash, x, y + 15f, Assets.anim(slash).size / (attackDur * 0.85f), flip = facing < 0, follow = this, oy = 15f,
            color = if (combo == 3) Color(1f, 0.95f, 0.75f, 0.95f) else Color(0.85f, 1f, 1f, 0.9f)))
        setAnim("hero_atk$combo", false, Assets.anim("hero_atk$combo").size / attackDur)
    }

    private fun attacking(dt: Float, c: Controls) {
        val p = stateT / attackDur
        if (onGround) vx = approach(vx, c.moveX * runSpeed * 0.25f, 1100f * dt) else vx = approach(vx, c.moveX * runSpeed * 0.8f, 600f * dt)
        maxFall = FALL_MAX
        gravScale = if (!onGround && vy < 0f) 1.2f else 1f
        if (c.attack && p > 0.35f) comboQueued = true
        if (c.dash && p > 0.25f) {
            if (onGround && rollCd <= 0f) { startRoll(c); return }
            if (!onGround && airDashes > 0 && dashCd <= 0f) { startDash(c); return }
        }
        if (c.jump && coyote > 0f && p > 0.45f) { state = State.NORMAL; groundJump(); return }
        if (p in 0.12f..0.7f && !swingDone) {
            // wide, generous arc: reaches far forward, a bit behind, above and below
            val reach = if (combo == 3) 68f else 58f
            val back = 14f
            val hbH = if (combo == 3) 62f else 52f
            val hb = Rectangle(if (facing > 0) x - back else x - reach, y - 10f, reach + back, hbH)
            val heavy = combo == 3
            val mult = when (combo) { 1 -> 1f; 2 -> 1.15f; else -> 1.9f }
            for (e in targets()) {
                if (!e.alive || e.hitId in swingHit) continue
                if (overlapsTarget(e, hb)) {
                    swingHit.add(e.hitId)
                    world.hitEnemy(e, world.stats.rollDamage() * mult, if (heavy) 190f else 110f, x, heavy)
                }
            }
            if (p > 0.66f) swingDone = true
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
        if (state == State.ROLL) h = STAND_H
        useGravity = true
        squash(0.8f, 1.2f)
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
