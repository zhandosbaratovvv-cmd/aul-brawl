package com.dawnblade.game

import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.math.MathUtils
import com.badlogic.gdx.math.Rectangle
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sign

class Player(val world: World, x: Float, y: Float) : Body(x, y, 11f, 26f) {
    enum class State { NORMAL, ATTACK, DASH, ROLL, SPECIAL, HURT, DEAD, LEDGE, CLIMB }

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
    var anim = "hero_sword_idle"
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
    // status
    var slowT = 0f
    // ledge grab
    private var ledgeDir = 0
    private var ledgeTop = 0f
    private var ledgeTx = 0
    private var regrabCd = 0f
    private var climbX0 = 0f
    private var climbY0 = 0f
    private var climbX1 = 0f
    // weapons
    val weapon get() = world.data.equipped[Slot.WEAPON]
    val wclass get() = weapon?.base?.cls ?: WeaponClass.SWORD
    private fun A(n: String) = "hero_${wclass.anim}_$n"
    private var shots = 0
    // orbiting scythes
    var orbitCount = 0
    val orbitPos = FloatArray(16)
    var orbitSpin = 0f
    private var orbitAng = 0f
    private var orbitR = 30f
    private var vortexT = 0f
    private val orbitHits = HashMap<Int, Float>()

    val dead get() = state == State.DEAD
    val rollInvuln get() = state == State.ROLL && stateT < ROLL_TIME * 0.85f
    val invulnerable get() = iframes > 0f || state == State.DASH || state == State.SPECIAL || state == State.CLIMB || rollInvuln
    val runSpeed get() = RUN_MAX * (1f + world.stats.move / 100f) * (if (slowT > 0f) 0.55f else 1f)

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
        regrabCd = max(0f, regrabCd - dt)
        if (slowT > 0f) {
            slowT -= dt
            if (MathUtils.randomBoolean(0.25f)) world.particles.spawn(x + MathUtils.random(-6f, 6f), y + MathUtils.random(2f, 22f), 0f, -10f, 0.5f, 1.5f, Color.valueOf("d8d8e8"), 30f)
        }
        updateOrbit(dt)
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
            setAnim(A("death"), false)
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
        if (!onGround && state != State.ROLL && state != State.LEDGE) {
            if (wallAt(1)) wallDir = 1 else if (wallAt(-1)) wallDir = -1
        }

        when (state) {
            State.NORMAL -> normal(dt, c)
            State.ATTACK -> if (wclass == WeaponClass.BOW || wclass == WeaponClass.STAFF) shotUpdate(dt, c) else attacking(dt, c)
            State.DASH -> dashing(dt, c)
            State.ROLL -> rolling(dt, c)
            State.SPECIAL -> special(dt)
            State.LEDGE -> hanging(dt, c)
            State.CLIMB -> { climbing(dt); return }
            State.HURT -> {
                vx *= 0.92f
                gravScale = 1f
                if (stateT > 0.28f) state = State.NORMAL
                setAnim(A("hurt"), false)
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
        if (state == State.NORMAL && abs(vx) < 30f) { setAnim(A("land"), false); animT = 0f }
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
        if (!onGround && tryLedgeGrab(c)) return

        if (c.dash) {
            if (onGround && rollCd <= 0f) { startRoll(c); return }
            if (!onGround && airDashes > 0 && dashCd <= 0f) { startDash(c); return }
        }
        if (c.special && specialCd <= 0f) { startSpecial(); return }
        if (c.attack) { startAttack(); return }

        // ---- animation
        if (!onGround) {
            when {
                wallSliding -> setAnim(A("wall"), true, 8f)
                flipping && vy > -40f -> setAnim(A("flip"), true, 18f)
                else -> setAnim(A("jump"), false).also { animT = if (vy > 40f) 0f else 0.2f }
            }
        } else if (skidding) {
            setAnim(A("skid"), false)
        } else if (anim == A("land") && animT < 0.08f && abs(vx) < 30f) {
            // brief crouch after landing
        } else if (abs(vx) > 12f) {
            val sp = abs(vx) / runSpeed
            setAnim(A("run"), true, 9f + 9f * sp.coerceIn(0f, 1.4f))
            val fi = frameIndex()
            if ((fi == 1 || fi == 5) && fi != lastStepFrame) {
                Audio.play("step", 0.3f + 0.15f * sp, 0.15f)
                world.particles.spawn(x - facing * 4, y + 1, -facing * 25f * sp, 12f, 0.3f, 2f, Pal.dust, 60f)
            }
            lastStepFrame = fi
            if (sp > 0.95f && MathUtils.randomBoolean(0.3f)) world.particles.spawn(x - facing * 6, y + 2, -facing * 40f, MathUtils.random(5f, 25f), 0.3f, 2f, Pal.dust, 40f)
        } else setAnim(A("idle"), true, 6f)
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
        setAnim(A("roll"), true, 18f)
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
        setAnim(A("roll"), true, 18f * (abs(vx) / ROLL_SPEED1).coerceIn(0.5f, 1.6f))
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
        setAnim(A("dash"), true, 18f)
    }

    private fun dashing(dt: Float, c: Controls) {
        vy = 0f
        useGravity = false
        vx = facing * 340f
        setAnim(A("dash"), true, 18f)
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

    // ================================================================== weapons
    /** Per-class swing tables: duration, reach, height, damage multiplier, knockback. */
    private class Swing(val dur: Float, val reach: Float, val height: Float, val mult: Float, val knock: Float, val heavy: Boolean = false, val fx: String? = null,
                        val fxScale: Float = 1f, val back: Float = 14f, val yOff: Float = -10f)

    private val swingTable = mapOf(
        WeaponClass.SWORD to listOf(
            Swing(0.28f, 58f, 52f, 1f, 110f, fx = "fx_slash1"), Swing(0.28f, 58f, 52f, 1.15f, 110f, fx = "fx_slash2"),
            Swing(0.40f, 68f, 62f, 1.9f, 190f, heavy = true, fx = "fx_slash3")),
        WeaponClass.HEAVY to listOf(
            Swing(0.48f, 68f, 62f, 1.7f, 230f, heavy = true, fx = "fx_slash3", fxScale = 1.1f),
            Swing(0.62f, 78f, 56f, 2.6f, 300f, heavy = true, fx = "fx_slash2", fxScale = 1.25f)),
        WeaponClass.SPEAR to listOf(
            Swing(0.30f, 94f, 22f, 1.0f, 120f, fx = "fx_thrust", back = 4f, yOff = 6f), Swing(0.30f, 94f, 22f, 1.05f, 120f, fx = "fx_thrust", back = 4f, yOff = 8f),
            Swing(0.46f, 104f, 26f, 1.75f, 200f, heavy = true, fx = "fx_thrust", back = 4f, yOff = 6f)),
        WeaponClass.DAGGER to listOf(
            Swing(0.15f, 42f, 40f, 0.55f, 60f, fx = "fx_slash1", fxScale = 0.7f), Swing(0.15f, 42f, 40f, 0.55f, 60f, fx = "fx_slash2", fxScale = 0.7f),
            Swing(0.16f, 44f, 40f, 0.6f, 60f, fx = "fx_slash1", fxScale = 0.7f), Swing(0.28f, 50f, 48f, 1.25f, 150f, heavy = true, fx = "fx_slash3", fxScale = 0.85f)),
    )

    private val curSwing get() = swingTable[wclass]?.getOrNull(combo - 1)

    private fun startAttack() {
        when (wclass) {
            WeaponClass.ORBIT -> { startVortex(); return }
            WeaponClass.BOW, WeaponClass.STAFF -> { startShot(); return }
            else -> {}
        }
        assistTarget()?.let { t ->
            val b = t as Body
            val dx = b.x - x
            if (abs(dx) > 2f) facing = sign(dx).toInt()
            val reachHint = if (wclass == WeaponClass.SPEAR) 60f else 34f
            if (onGround && abs(dx) > reachHint) vx = facing * min(260f, (abs(dx) - reachHint + 8f) * 6f)
        }
        val table = swingTable[wclass]!!
        if (comboReset <= 0f) combo = 0
        combo = combo % table.size + 1
        val sw = table[combo - 1]
        state = State.ATTACK
        stateT = 0f
        comboQueued = false
        swingHit.clear()
        swingDone = false
        attackDur = sw.dur / world.stats.atkSpeed.coerceAtLeast(0.5f)
        val last = combo == table.size
        Audio.play(if (sw.heavy) "swing_heavy" else "swing", 0.8f, pitch = (if (wclass == WeaponClass.DAGGER) 1.3f else if (wclass == WeaponClass.HEAVY) 0.8f else 1f) + (combo - 1) * 0.06f)
        if (onGround && abs(vx) < 60f) vx = facing * (if (sw.heavy) 90f else 45f)
        if (wclass == WeaponClass.SWORD && last && onGround) vy = 120f
        if (wclass == WeaponClass.SPEAR && last) vx = facing * 340f          // lunge straight through
        squash(if (sw.heavy) 1.2f else 1.08f, if (sw.heavy) 0.85f else 0.95f)
        sw.fx?.let { fxName ->
            val fy = if (wclass == WeaponClass.SPEAR) 13f else 15f
            val fxX = if (wclass == WeaponClass.SPEAR) facing * 44f else 0f
            world.fxFront.add(FxAnim(fxName, x + fxX, y + fy, Assets.anim(fxName).size / (attackDur * 0.85f), flip = facing < 0, follow = this, ox = fxX, oy = fy,
                scale = sw.fxScale, color = if (sw.heavy) Color(1f, 0.95f, 0.75f, 0.95f) else Color(0.85f, 1f, 1f, 0.9f)))
        }
        setAnim(A("atk$combo"), false, Assets.anim(A("atk$combo")).size / attackDur)
    }

    private fun attacking(dt: Float, c: Controls) {
        val p = stateT / attackDur
        val spearLunge = wclass == WeaponClass.SPEAR && combo == 3 && p < 0.45f
        if (spearLunge) vx = facing * 340f * (1f - p)
        else if (onGround) vx = approach(vx, c.moveX * runSpeed * 0.25f, 1100f * dt) else vx = approach(vx, c.moveX * runSpeed * 0.8f, 600f * dt)
        maxFall = FALL_MAX
        gravScale = if (!onGround && vy < 0f) 1.2f else 1f
        if (c.attack && p > 0.35f) comboQueued = true
        if (c.dash && p > 0.25f) {
            if (onGround && rollCd <= 0f) { startRoll(c); return }
            if (!onGround && airDashes > 0 && dashCd <= 0f) { startDash(c); return }
        }
        if (c.jump && coyote > 0f && p > 0.45f) { state = State.NORMAL; groundJump(); return }
        val sw = curSwing
        if (sw != null && p in 0.12f..0.7f && !swingDone) {
            val hb = Rectangle(if (facing > 0) x - sw.back else x - sw.reach, y + sw.yOff, sw.reach + sw.back, sw.height)
            for (e in targets()) {
                if (!e.alive || e.hitId in swingHit) continue
                if (overlapsTarget(e, hb)) {
                    swingHit.add(e.hitId)
                    var dmg = world.stats.rollDamage() * sw.mult
                    // daggers: stab them in the back
                    if (wclass == WeaponClass.DAGGER && e is Enemy && e.facing == facing) {
                        dmg *= 1.6f
                        if (MathUtils.randomBoolean(0.3f)) world.texts.add(FloatText("В спину!", e.x, e.top + 14f, Pal.crit, false, 0.7f))
                    }
                    world.hitEnemy(e, dmg, sw.knock, x, sw.heavy, critBonus = if (wclass == WeaponClass.DAGGER) 15f else 0f)
                }
            }
            // heavy weapons: the finisher sends shockwaves along the floor
            if (wclass == WeaponClass.HEAVY && combo == 2 && p > 0.45f && !swingDone && onGround) {
                val dmg = world.stats.rollDamage() * 1.1f
                world.projectiles.add(Projectile.playerShock(world, x + facing * 30f, y, facing, dmg))
                world.projectiles.add(Projectile.playerShock(world, x - facing * 18f, y, -facing, dmg * 0.7f))
                world.addShake(0.35f)
                world.particles.burst(x + facing * 30f, y, 18, Pal.dust, 140f, 0.6f, 3f, 300f, spread = 160f)
                Audio.play("boss_slam", 0.55f, pitch = 1.4f)
                swingDone = true
            }
            if (p > 0.66f) swingDone = true
        }
        if (stateT >= attackDur) {
            val n = swingTable[wclass]?.size ?: 1
            comboReset = 0.35f
            state = State.NORMAL
            stateT = 0f
            if (comboQueued && combo < n) startAttack()
            else if (combo >= n) combo = 0
        }
    }

    // ---------------------------------------------------------------- ranged: bow & staff
    private fun startShot() {
        state = State.ATTACK
        stateT = 0f
        swingDone = false
        combo = 0
        val base = if (wclass == WeaponClass.BOW) (if (weapon?.baseIdx == 15) 0.5f else 0.34f) else 0.42f
        attackDur = base / world.stats.atkSpeed.coerceAtLeast(0.5f)
        setAnim(A("atk1"), false, Assets.anim(A("atk1")).size / attackDur)
        aimTarget()?.let { if (abs(it.x - x) > 2f) facing = sign(it.x - x).toInt() }
    }

    /** Nearest enemy roughly in front for ranged auto-aim. */
    private fun aimTarget(): Body? {
        var best: Body? = null
        var bd = Float.MAX_VALUE
        for (e in targets()) {
            if (!e.alive || e !is Body || e is Chest) continue
            val dx = e.x - x
            val dy = e.cy - cy
            if (abs(dx) > 300f || abs(dy) > 140f) continue
            if (abs(dy) > abs(dx) * 0.9f + 20f) continue
            val d = abs(dx) + abs(dy) * 1.5f + (if (dx * facing < 0) 120f else 0f)
            if (d < bd && world.los(x, cy, e.x, e.cy)) { bd = d; best = e }
        }
        return best
    }

    private fun shotUpdate(dt: Float, c: Controls) {
        val p = stateT / attackDur
        vx = approach(vx, c.moveX * runSpeed * 0.45f, 900f * dt)
        if (c.dash && p > 0.2f) {
            if (onGround && rollCd <= 0f) { startRoll(c); return }
            if (!onGround && airDashes > 0 && dashCd <= 0f) { startDash(c); return }
        }
        if (c.jump && coyote > 0f) { state = State.NORMAL; groundJump(); return }
        val fireAt = if (wclass == WeaponClass.BOW) 0.55f else 0.4f
        if (!swingDone && p >= fireAt) {
            swingDone = true
            val t = aimTarget()
            var ang = if (facing > 0) 0f else MathUtils.PI
            if (t != null) ang = kotlin.math.atan2(t.cy - (cy + 2f), t.x - x)
            if (wclass == WeaponClass.BOW) fireArrows(ang) else fireBolt(ang, t)
        }
        if (stateT >= attackDur) { state = State.NORMAL; stateT = 0f }
    }

    private fun fireArrows(ang: Float) {
        shots++
        val crossbow = weapon?.baseIdx == 15
        val dmg = world.stats.rollDamage() * (if (crossbow) 1.15f else 0.9f)
        val spread = if (shots % 3 == 0 && !crossbow) floatArrayOf(-0.12f, 0f, 0.12f) else floatArrayOf(0f)
        for (d in spread) {
            val a = ang + d
            val sp = if (crossbow) 520f else 440f
            world.projectiles.add(Projectile.playerArrow(world, x + facing * 8f, cy + 2f, MathUtils.cos(a) * sp, MathUtils.sin(a) * sp, dmg).apply {
                pierceLeft = (weapon?.rarity?.ordinal ?: 0) / 2 + (if (crossbow) 1 else 0)
            })
        }
        Audio.play("shoot", 0.8f, pitch = if (crossbow) 0.8f else 1.1f)
        vx -= facing * (if (crossbow) 60f else 25f)
        world.particles.burst(x + facing * 10f, cy + 2f, 4, Pal.spark, 60f, 0.2f, 1.5f, 0f, true, spread = 40f, dir = if (facing > 0) 0f else 180f)
    }

    private fun fireBolt(ang: Float, target: Body?) {
        shots++
        val dmg = world.stats.rollDamage() * 1.05f
        val sp = 260f
        world.projectiles.add(Projectile.playerBolt(world, x + facing * 12f, cy + 6f, MathUtils.cos(ang) * sp, MathUtils.sin(ang) * sp, dmg).apply {
            onHitEnemy = { hit -> chainLightning(hit, dmg * 0.5f) }
        })
        Audio.play("magic", 0.7f, pitch = 1.3f)
        world.particles.burst(x + facing * 12f, cy + 8f, 8, Pal.cyan, 80f, 0.3f, 2f, 0f, true)
    }

    /** Staff bolts arc to up to two more enemies nearby. */
    private fun chainLightning(from: Damageable, dmg: Float) {
        val src = from as? Body ?: return
        var cur: Body = src
        val hit = HashSet<Int>().apply { add(from.hitId) }
        repeat(if (weapon?.baseIdx == 17) 3 else 2) {
            val next = world.enemies.filter { it.alive && it.hitId !in hit && kotlin.math.hypot(it.x - cur.x, it.cy - cur.cy) < 80f }.minByOrNull { kotlin.math.hypot(it.x - cur.x, it.cy - cur.cy) } ?: return
            hit.add(next.hitId)
            // zig-zag spark line
            val n = 6
            for (i in 0..n) {
                val k = i / n.toFloat()
                world.particles.spawn(cur.x + (next.x - cur.x) * k + MathUtils.random(-3f, 3f), cur.cy + (next.cy - cur.cy) * k + MathUtils.random(-3f, 3f), 0f, 0f, 0.25f, 2f, Pal.cyan, 0f, true)
            }
            world.hitEnemy(next, dmg, 40f, cur.x, quiet = true)
            cur = next
        }
    }

    // ---------------------------------------------------------------- orbiting scythes
    private fun startVortex() {
        state = State.ATTACK
        stateT = 0f
        combo = 0
        swingDone = true
        attackDur = 0.3f / world.stats.atkSpeed.coerceAtLeast(0.5f)
        vortexT = 0.75f / world.stats.atkSpeed.coerceAtLeast(0.5f)
        setAnim(A("atk1"), false, Assets.anim(A("atk1")).size / attackDur)
        Audio.play("swing_heavy", 0.7f, pitch = 1.5f)
        world.particles.burst(x, cy, 14, Pal.cyan, 120f, 0.4f, 2f, 0f, true)
    }

    private fun updateOrbit(dt: Float) {
        if (wclass != WeaponClass.ORBIT || dead) { orbitCount = 0; vortexT = 0f; return }
        val n = (2 + (weapon?.rarity?.ordinal ?: 0)).coerceAtMost(6)
        orbitCount = n
        vortexT -= dt
        val vortex = vortexT > 0f
        orbitR += ((if (vortex) 56f else 30f) - orbitR) * min(1f, dt * 10f)
        orbitAng += dt * (if (vortex) 11f else 4.2f)
        orbitSpin = orbitAng * MathUtils.radiansToDegrees * 2.2f
        val now = world.time
        val tg = if (state != State.LEDGE && state != State.CLIMB) targets() else emptyList()
        for (i in 0 until n) {
            val a = orbitAng + i * MathUtils.PI2 / n
            val px = x + MathUtils.cos(a) * orbitR
            val py = cy + MathUtils.sin(a) * orbitR * 0.8f
            orbitPos[i * 2] = px
            orbitPos[i * 2 + 1] = py
            if (vortex && MathUtils.randomBoolean(0.3f)) world.particles.spawn(px, py, 0f, 0f, 0.25f, 2f, Pal.cyan, 0f, true)
            for (e in tg) {
                if (!e.alive || e !is Body) continue
                if (px < e.left - 8f || px > e.right + 8f || py < e.y - 8f || py > e.top + 8f) continue
                val last = orbitHits[e.hitId] ?: -10f
                if (now - last < (if (vortex) 0.18f else 0.33f)) continue
                orbitHits[e.hitId] = now
                world.hitEnemy(e, world.stats.rollDamage() * (if (vortex) 0.72f else 0.42f), 70f, x, quiet = true)
            }
        }
    }

    // ---------------------------------------------------------------- ledge grab
    private fun tryLedgeGrab(c: Controls): Boolean {
        if (vy > 160f || regrabCd > 0f || state != State.NORMAL) return false
        if (abs(c.moveX) < 0.3f || c.down) return false
        val dir = sign(c.moveX).toInt()
        val fx = if (dir > 0) right + 2f else left - 2f
        val tx = kotlin.math.floor(fx / Tile.SIZE).toInt()
        val ownTx = kotlin.math.floor(x / Tile.SIZE).toInt()
        val rLo = kotlin.math.floor((y + h * 0.45f) / Tile.SIZE).toInt()
        val rHi = kotlin.math.floor((y + h + 10f) / Tile.SIZE).toInt()
        for (r in rLo..rHi) {
            val lv = world.level
            if (!lv.solid(tx, r) || lv.solid(tx, r + 1) || lv.solid(tx, r + 2)) continue
            if (lv.solid(ownTx, r + 1) || lv.solid(ownTx, r + 2)) continue
            val topY = (r + 1) * Tile.SIZE
            if (topY < y + h * 0.5f || topY > y + h + 10f) continue
            // grab!
            state = State.LEDGE
            stateT = 0f
            ledgeDir = dir
            ledgeTop = topY
            ledgeTx = tx
            facing = dir
            x = if (dir > 0) tx * Tile.SIZE - w / 2 - 0.3f else (tx + 1) * Tile.SIZE + w / 2 + 0.3f
            y = topY - 24f
            vx = 0f; vy = 0f
            useGravity = false
            jumping = false
            flipping = false
            jumpsLeft = 1
            airDashes = 1
            squash(0.9f, 1.12f)
            Audio.play("land", 0.45f, pitch = 1.4f)
            world.particles.burst(x + dir * 6f, topY, 6, Pal.dust, 50f, 0.3f, 2f, 100f, spread = 120f)
            setAnim("hero_hang", true, 3f)
            return true
        }
        return false
    }

    private fun hanging(dt: Float, c: Controls) {
        vx = 0f; vy = 0f
        useGravity = false
        setAnim("hero_hang", true, 3f)
        val toward = c.moveX * ledgeDir
        when {
            c.jump && toward < -0.4f -> {                     // kick off the wall
                state = State.NORMAL; useGravity = true; regrabCd = 0.3f
                vx = -ledgeDir * WALL_JUMP_VX; vy = WALL_JUMP_VY; facing = -ledgeDir; jumping = true
                wallJumpLock = 0.13f
                Audio.play("jump", 0.7f, pitch = 1.15f)
            }
            c.jump || (toward > 0.5f && stateT > 0.1f) -> startClimb()
            c.down || (toward < -0.5f && stateT > 0.08f) -> {   // let go
                state = State.NORMAL; useGravity = true; regrabCd = 0.35f
            }
        }
    }

    private fun startClimb() {
        state = State.CLIMB
        stateT = 0f
        climbX0 = x
        climbY0 = y
        climbX1 = if (ledgeDir > 0) ledgeTx * Tile.SIZE + 7f else (ledgeTx + 1) * Tile.SIZE - 7f
        setAnim("hero_climb", false, 4f / 0.26f)
        Audio.play("jump", 0.45f, pitch = 0.85f)
        squash(1.1f, 0.92f)
    }

    private fun climbing(dt: Float) {
        val t = (stateT / 0.26f).coerceIn(0f, 1f)
        // first pull the body up, then roll it over the edge
        val ty = (t / 0.6f).coerceIn(0f, 1f)
        val txp = ((t - 0.45f) / 0.55f).coerceIn(0f, 1f)
        y = climbY0 + (ledgeTop - climbY0) * (1f - (1f - ty) * (1f - ty))
        x = climbX0 + (climbX1 - climbX0) * txp
        vx = 0f; vy = 0f
        if (t >= 1f) {
            state = State.NORMAL
            useGravity = true
            y = ledgeTop
            onGround = true
            vx = ledgeDir * 40f
            squash(1.12f, 0.9f)
            world.particles.burst(x, y, 6, Pal.dust, 50f, 0.3f, 2f, 60f, spread = 140f)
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
        setAnim(A("special"), false, 12f)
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
        if (state == State.LEDGE || state == State.CLIMB) { state = State.NORMAL; regrabCd = 0.4f }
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
