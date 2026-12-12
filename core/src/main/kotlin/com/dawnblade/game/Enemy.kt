package com.dawnblade.game

import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.math.MathUtils
import com.badlogic.gdx.math.Rectangle
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sign
import kotlin.math.sin
import kotlin.math.sqrt

enum class Ai { SLIME, MELEE, ARCHER, BAT, SPIDER, KNIGHT, MAGE, GHOST, BRUTE, ASSASSIN, SPEARMAN, BOMBER, EYE }

enum class EnemyType(val key: String, val anim: String, val ai: Ai, val hp: Float, val dmg: Float, val speed: Float, val w: Float, val h: Float,
                     val xp: Int, val gold: Int, val blood: Color, val flying: Boolean = false, val heavy: Boolean = false) {
    SLIME_F("slime_forest", "slime_forest", Ai.SLIME, 22f, 8f, 70f, 16f, 12f, 6, 4, Pal.slimeG),
    SLIME_C("slime_cave", "slime_cave", Ai.SLIME, 24f, 9f, 75f, 16f, 12f, 7, 4, Pal.slimeB),
    SLIME_K("slime_castle", "slime_castle", Ai.SLIME, 26f, 10f, 80f, 16f, 12f, 8, 5, Pal.slimeP),
    GOBLIN("goblin", "goblin", Ai.MELEE, 34f, 11f, 52f, 11f, 18f, 9, 6, Pal.green),
    ARCHER("archer", "archer", Ai.ARCHER, 26f, 9f, 40f, 10f, 20f, 10, 6, Pal.bone),
    BAT_F("bat_forest", "bat_forest", Ai.BAT, 16f, 8f, 60f, 14f, 10f, 8, 4, Pal.blood, flying = true),
    BAT_C("bat_cave", "bat_cave", Ai.BAT, 18f, 9f, 65f, 14f, 10f, 8, 4, Pal.blood, flying = true),
    BAT_K("bat_castle", "bat_castle", Ai.BAT, 20f, 10f, 70f, 14f, 10f, 9, 5, Pal.blood, flying = true),
    SPIDER("spider", "spider", Ai.SPIDER, 28f, 10f, 75f, 18f, 11f, 9, 6, Pal.magic),
    KNIGHT("knight", "knight", Ai.KNIGHT, 72f, 14f, 34f, 13f, 24f, 18, 12, Pal.blood, heavy = true),
    MAGE("mage", "mage", Ai.MAGE, 30f, 12f, 0f, 11f, 24f, 14, 10, Pal.magic),
    GHOST("ghost", "ghost", Ai.GHOST, 32f, 11f, 42f, 14f, 16f, 12, 8, Pal.ghost, flying = true),
    BRUTE("brute", "brute", Ai.BRUTE, 110f, 18f, 38f, 20f, 28f, 26, 18, Color.valueOf("8a5a3a"), heavy = true),
    ASSASSIN("assassin", "assassin", Ai.ASSASSIN, 36f, 13f, 100f, 10f, 20f, 16, 10, Pal.blood),
    SPEARMAN("spearman", "spearman", Ai.SPEARMAN, 50f, 14f, 42f, 12f, 24f, 16, 10, Pal.blood),
    BOMBER("bomber", "bomber", Ai.BOMBER, 30f, 18f, 48f, 11f, 18f, 13, 9, Pal.green),
    EYE("eye", "eye", Ai.EYE, 34f, 16f, 55f, 16f, 16f, 15, 10, Pal.magic, flying = true);

    companion object {
        fun byKey(k: String) = values().firstOrNull { it.key == k }
    }
}

private var nextHitId = 1
private fun hx(c: String) = Color.valueOf(c)

class Enemy(val world: World, val type: EnemyType, x: Float, y: Float, val elite: Boolean = false, val mini: Boolean = false) :
    Body(x, y, type.w, type.h), Damageable {
    enum class S { IDLE, MOVE, WINDUP, ATTACK, RECOVER, HURT, DEAD, TELEPORT_OUT, TELEPORT_IN, CHARGE, VANISH, LEAP }

    override val hitId = nextHitId++
    val drawScale = (if (elite) 1.3f else 1f) * (if (mini) 0.62f else 1f)
    val edmg = type.dmg * 0.8f * (if (elite) 1.35f else 1f) * (if (mini) 0.6f else 1f)
    var hitSquash = 0f
    var maxHp = type.hp * world.hpScale * (if (type.heavy) 0.8f else 0.6f) * (if (elite) 3.2f else 1f) * (if (mini) 0.35f else 1f)
    var hp = maxHp
    var s = S.IDLE
    var st = 0f
    var animT = 0f
    var anim = "idle"
    var flash = 0f
    var hpShow = 0f
    var removed = false
    var cd = MathUtils.random(0.5f, 1.5f)
    val homeX = x
    val homeY = y
    var phase = MathUtils.random(10f)
    var casts = 0
    var alpha = 1f
    private var attackHit = false
    private var aimX = 0f
    private var aimY = 0f
    private var deathFade = 0f
    private var stuck = 0f
    private var cd2 = MathUtils.random(1f, 3f)      // secondary ability cooldown
    private var flag = false                        // per-attack scratch flag (leap started, slam chosen...)
    private var comboDone = false
    private var panicCd = 0f
    var beamState = 0                               // eye: 0 none, 1 aiming, 2 firing
    var beamX = 0f
    var beamY = 0f
    val armored get() = type.heavy || elite

    override val alive get() = s != S.DEAD
    val player get() = world.player
    val dxp get() = player.x - x
    val dyp get() = player.cy - cy
    val distP get() = sqrt(dxp * dxp + dyp * dyp)

    init {
        w *= drawScale
        h *= drawScale
        if (type.flying) { useGravity = false }
        if (type.ai == Ai.GHOST) collides = false
        facing = if (MathUtils.randomBoolean()) 1 else -1
    }

    fun goS(n: S) {
        s = n; st = 0f; animT = 0f
    }

    override fun hitX(fromX: Float) = x - sign(x - fromX) * w * 0.3f
    override fun hitY() = cy
    override fun bloodColor() = type.blood
    override fun isBlocking(fromX: Float): Boolean {
        if (type.ai != Ai.KNIGHT || s == S.ATTACK || s == S.RECOVER || s == S.DEAD) return false
        val fromFront = (fromX - x) * facing > 0
        return fromFront
    }

    override fun takeHit(dmg: Float, knock: Float, fromX: Float) {
        if (!alive) return
        hp -= dmg
        flash = 0.12f
        hitSquash = 1f
        hpShow = 3f
        val dir = if (fromX < x) 1f else -1f
        var k = if (armored) knock * 0.35f else knock
        if (s == S.CHARGE) k = 0f                      // brutes shrug off hits while charging
        // assassins sometimes flip away instead of taking the stagger
        if (type.ai == Ai.ASSASSIN && (s == S.IDLE || s == S.MOVE) && hp - dmg > 0f && MathUtils.randomBoolean(0.3f)) {
            hp -= dmg; flash = 0.12f; hpShow = 3f
            vy = 230f; vx = dir * 170f; facing = -dir.toInt()
            world.particles.burst(x, cy, 8, Pal.dark, 80f, 0.4f, 2f, 0f)
            return
        }
        if (!isBlocking(fromX)) {
            vx = dir * k
            if (!type.flying && onGround) vy = 60f
            if (type.flying) vy = 30f
        } else {
            vx = dir * k
            anim = "block"
        }
        if (hp <= 0f) { die(); return }
        // stagger light enemies, interrupting windups
        if (!armored && s != S.TELEPORT_OUT && s != S.TELEPORT_IN && s != S.VANISH && !isBlocking(fromX)) { goS(S.HURT); beamState = 0 }
        else if (type.ai == Ai.KNIGHT && s == S.RECOVER) st = max(0f, st - 0.1f)
        facing = -dir.toInt()
    }

    private fun die() {
        goS(S.DEAD)
        beamState = 0
        alpha = 1f
        Audio.play("enemy_die", 0.9f)
        world.particles.burst(cx(), cy, 18, type.blood, 150f, 0.7f, 3f)
        world.particles.burst(cx(), cy, 8, Pal.spark, 120f, 0.3f, 2f, 0f, true)
        val xpMul = if (elite) 3.5f else if (mini) 0.3f else 1f
        world.enemyKilled(this, x, y + h / 2, (type.xp * 0.4f * xpMul).toInt().coerceAtLeast(1), (type.gold * 0.45f * (if (elite) 4f else 1f)).toInt().coerceAtLeast(1),
            if (elite) 1f else 0.045f + (if (type.heavy) 0.06f else 0f), if (elite) Rarity.RARE else Rarity.COMMON, if (elite) 2 else 1)
        if (elite) { world.addShake(0.3f); world.particles.burst(x, cy, 30, Pal.gold, 180f, 0.9f, 3f, 100f, true) }
        // big slimes burst into two little ones
        if (type.ai == Ai.SLIME && !mini && MathUtils.randomBoolean(0.45f)) {
            for (sgn in intArrayOf(-1, 1)) world.spawnQueue.add(Enemy(world, type, x + sgn * 6f, y + 2f, mini = true).apply { vx = sgn * 90f; vy = 200f; cd = 0.8f })
        }
        // bombers go off a moment after dying: step away!
        if (type.ai == Ai.BOMBER) world.hazards.add(Hazard(world, "blast", x, y, 56f, 40f, 0.55f, 0.12f, edmg))
        useGravity = !type.flying || type.ai == Ai.BAT
        if (type.ai == Ai.BAT) { useGravity = true; collides = true }
        vx *= 0.5f
    }

    private fun cx() = x

    fun update(dt: Float) {
        st += dt
        animT += dt
        flash = max(0f, flash - dt)
        hitSquash = max(0f, hitSquash - dt * 6f)
        hpShow = max(0f, hpShow - dt)
        cd -= dt
        cd2 -= dt
        panicCd -= dt
        phase += dt
        if (s == S.DEAD) {
            vx *= 0.9f
            if (useGravity || collides) world.move(this, dt)
            val n = Assets.anim(animName("death")).size
            if (animT * 10f >= n) {
                deathFade += dt
                if (deathFade > 0.6f) removed = true
            }
            return
        }
        // only think when near the camera to save work
        val near = abs(dxp) < world.viewW * 0.75f + 80f && abs(dyp) < world.viewH * 0.9f + 70f
        if (!near && s != S.HURT) {
            if (!type.flying) { vx = 0f; world.move(this, dt) }
            return
        }
        when (type.ai) {
            Ai.SLIME -> slime(dt)
            Ai.MELEE -> melee(dt)
            Ai.ARCHER -> archer(dt)
            Ai.BAT -> bat(dt)
            Ai.SPIDER -> spider(dt)
            Ai.KNIGHT -> knight(dt)
            Ai.MAGE -> mage(dt)
            Ai.GHOST -> ghost(dt)
            Ai.BRUTE -> brute(dt)
            Ai.ASSASSIN -> assassin(dt)
            Ai.SPEARMAN -> spearman(dt)
            Ai.BOMBER -> bomber(dt)
            Ai.EYE -> eye(dt)
        }
        if (s == S.HURT) {
            vx *= 0.88f
            anim = "hurt"
            if (st > 0.22f) goS(S.MOVE)
        }
        if (type.ai == Ai.EYE) { x += vx * dt; y += vy * dt; if (world.solidAt(x, cy)) { vy = -vy; vx = -vx; x += vx * dt * 2; y += vy * dt * 2 } }
        else world.move(this, dt)
        // contact damage
        if (s != S.HURT && contactDamage() && overlaps(player)) world.hurtPlayer(edmg * 0.8f, x)
    }

    private fun contactDamage() = when (type.ai) {
        Ai.SLIME, Ai.BAT, Ai.SPIDER, Ai.GHOST -> true
        Ai.BRUTE -> s == S.CHARGE
        else -> false
    }

    private fun groundAhead(dir: Int) = world.standable(x + dir * (w / 2 + 3f), y - 2f)
    private fun wallAhead(dir: Int) = world.solidAt(x + dir * (w / 2 + 2f), y + 4f) || world.solidAt(x + dir * (w / 2 + 2f), y + h - 2f)
    private fun sameLevel() = abs(player.y - y) < 40f

    private fun patrol(speed: Float) {
        if (!groundAhead(facing) || wallAhead(facing) || abs(x - homeX) > 64f && (x - homeX) * facing > 0) facing = -facing
        vx = facing * speed
        anim = "move"
    }

    private fun walkToward(dir: Int, speed: Float): Boolean {
        facing = dir
        if (onGround && (!groundAhead(dir) || wallAhead(dir))) { vx = 0f; anim = "idle"; return false }
        vx = dir * speed
        anim = "move"
        return true
    }

    // -------------------------------------------------------------- behaviours
    private fun slime(dt: Float) {
        when (s) {
            S.IDLE, S.MOVE -> {
                if (onGround) {
                    vx *= 0.8f
                    anim = "idle"
                    if (cd <= 0f) {
                        facing = if (distP < 150f) sign(dxp).toInt().let { if (it == 0) 1 else it } else -facing
                        goS(S.WINDUP)
                    }
                } else anim = "move"
            }
            S.WINDUP -> {
                anim = "attack"
                vx = 0f
                if (st > 0.3f) {
                    val chase = distP < 150f
                    if (!groundAhead(facing) && !chase) facing = -facing
                    vy = if (chase) 250f else 190f
                    vx = facing * type.speed * (if (chase) 1.3f else 0.8f)
                    goS(S.ATTACK)
                }
            }
            S.ATTACK -> {
                anim = "move"
                if (onGround && st > 0.1f) {
                    world.particles.burst(x, y, 5, type.blood, 50f, 0.3f, 2f, 200f, spread = 140f)
                    cd = MathUtils.random(0.6f, 1.4f)
                    goS(S.IDLE)
                }
            }
            else -> {}
        }
    }

    private fun melee(dt: Float) {
        val range = 26f
        when (s) {
            S.IDLE, S.MOVE -> {
                if (distP < 170f && sameLevel()) {
                    val dir = sign(dxp).toInt().let { if (it == 0) facing else it }
                    if (cd2 <= 0f && onGround && abs(dxp) in 60f..120f) { facing = dir; goS(S.LEAP); flag = false }
                    else if (abs(dxp) < range && cd <= 0f) { facing = dir; vx = 0f; comboDone = false; goS(S.WINDUP); Audio.play("swing", 0.4f, pitch = 0.7f) }
                    else if (abs(dxp) > range - 6f) walkToward(dir, type.speed * 1.35f) else { vx = 0f; anim = "idle"; facing = dir }
                } else patrol(type.speed * 0.6f)
            }
            S.WINDUP -> {
                vx = 0f
                anim = "attack"
                animT = min(st, 0.4f) / 0.4f * 0.15f
                if (st > 0.42f) { goS(S.ATTACK); attackHit = false; vx = facing * 70f }
            }
            S.ATTACK -> {
                anim = "attack"
                animT = 0.2f + st
                vx *= 0.85f
                if (!attackHit && st < 0.15f) {
                    val hb = Rectangle(if (facing > 0) x else x - 26f, y, 26f, 22f)
                    if (player.overlaps(hb)) { attackHit = true; world.hurtPlayer(edmg, x) }
                }
                if (st > 0.3f) {
                    // sometimes a quick follow-up swing
                    if (!comboDone && MathUtils.randomBoolean(0.45f)) { comboDone = true; goS(S.WINDUP); st = 0.24f; facing = sign(dxp).toInt().let { if (it == 0) facing else it } }
                    else goS(S.RECOVER)
                }
            }
            S.LEAP -> leapAttack(dt, 220f, 150f, 28f, false)
            S.RECOVER -> { vx = 0f; anim = "idle"; if (st > 0.55f) { cd = MathUtils.random(0.6f, 1.2f); goS(S.MOVE) } }
            else -> {}
        }
    }

    /** Shared jump attack: crouch, leap at the hero, hit on landing (optionally with shockwaves). */
    private fun leapAttack(dt: Float, vyUp: Float, maxVx: Float, hitW: Float, waves: Boolean) {
        anim = if (Assets.has("${type.anim}_leap")) "leap" else "attack"
        if (!flag) {
            vx = 0f
            animT = 0f
            if (st > 0.28f) {
                flag = true
                vy = vyUp
                vx = facing * min(maxVx, abs(dxp) * 1.6f + 30f)
                Audio.play("jump", 0.5f, pitch = 0.7f)
                world.particles.burst(x, y, 6, Pal.dust, 60f, 0.3f, 2f, 0f, spread = 120f)
            }
            return
        }
        animT = if (vy > 0) 0.15f else 0.3f
        if (onGround && st > 0.4f) {
            val hb = Rectangle(x - hitW, y, hitW * 2, h + 6f)
            if (player.overlaps(hb)) world.hurtPlayer(edmg, x, 200f)
            world.particles.burst(x, y, 12, Pal.dust, 110f, 0.5f, 3f, 300f, spread = 160f)
            if (waves) {
                world.projectiles.add(Projectile.shock(world, x + 16f, y, 1, edmg * 0.6f))
                world.projectiles.add(Projectile.shock(world, x - 16f, y, -1, edmg * 0.6f))
                Audio.play("boss_slam", 0.5f, pitch = 1.3f)
                world.addShake(0.2f)
            } else Audio.play("land", 0.7f, pitch = 0.8f)
            cd2 = MathUtils.random(2.5f, 4f)
            cd = MathUtils.random(0.5f, 1f)
            goS(S.RECOVER)
        }
    }

    private fun archer(dt: Float) {
        when (s) {
            S.IDLE, S.MOVE -> {
                val dir = sign(dxp).toInt().let { if (it == 0) facing else it }
                val visible = distP < 240f && world.los(x, y + 15f, player.x, player.cy)
                if (visible) {
                    facing = dir
                    when {
                        abs(dxp) < 52f && onGround && cd2 <= 0f -> { vy = 230f; vx = -dir * 130f; cd2 = MathUtils.random(2.5f, 3.5f); Audio.play("jump", 0.4f, pitch = 1.2f) }
                        abs(dxp) < 70f && cd > 0.3f -> { if (!walkToward(-dir, type.speed)) { vx = 0f; anim = "idle" }; facing = dir }
                        cd <= 0f -> { vx = 0f; goS(S.WINDUP) }
                        else -> { vx = 0f; anim = "idle" }
                    }
                } else patrol(type.speed * 0.5f)
            }
            S.WINDUP -> {
                vx = 0f
                anim = "attack"
                facing = sign(dxp).toInt().let { if (it == 0) facing else it }
                animT = min(st / 0.65f, 1f) * 0.35f
                if (st > 0.65f) {
                    val sx = x + facing * 8f
                    val sy = y + 14f
                    val t = (abs(player.x - sx) / 230f).coerceIn(0.2f, 1.2f)
                    val vxA = (player.x - sx) / t
                    val vyA = (player.cy - sy) / t + 0.5f * 260f * t
                    val sp = sqrt(vxA * vxA + vyA * vyA)
                    val scale = min(1f, 300f / sp)
                    world.projectiles.add(Projectile.arrow(world, sx, sy, vxA * scale, vyA * scale, edmg))
                    if (world.stage % 5 >= 2 && MathUtils.randomBoolean(0.4f) || elite) {
                        // volley: two more arrows fanned out
                        for (k in intArrayOf(-1, 1)) {
                            val a = atan2(vyA, vxA) + k * 0.13f
                            val sp2 = sqrt(vxA * vxA + vyA * vyA) * scale
                            world.projectiles.add(Projectile.arrow(world, sx, sy, cos(a) * sp2, sin(a) * sp2, edmg))
                        }
                    }
                    Audio.play("shoot", 0.7f)
                    goS(S.RECOVER)
                }
            }
            S.RECOVER -> { anim = "attack"; animT = 0.4f + st; if (st > 0.35f) { cd = MathUtils.random(1.6f, 2.4f); goS(S.MOVE) } }
            else -> {}
        }
    }

    private fun bat(dt: Float) {
        when (s) {
            S.IDLE, S.MOVE -> {
                anim = "idle"
                val engage = distP < 170f
                val tx = if (engage) player.x - sign(dxp) * 40f else homeX + sin(phase * 0.8f) * 40f
                val ty = if (engage) player.y + 50f else homeY + sin(phase * 1.7f) * 12f
                vx += ((tx - x) * 2.2f - vx) * min(1f, dt * 3f)
                vy += ((ty - y) * 2.2f + sin(phase * 6f) * 30f - vy) * min(1f, dt * 3f)
                facing = if (abs(dxp) > 4) sign(dxp).toInt() else facing
                if (engage && cd <= 0f && abs(dyp) < 90f) { goS(S.WINDUP); aimX = player.x; aimY = player.cy }
            }
            S.WINDUP -> {
                anim = "attack"
                vx *= 0.9f; vy = 20f
                if (st > 0.35f) {
                    val ang = atan2(aimY - cy, aimX - x)
                    vx = cos(ang) * 190f; vy = sin(ang) * 190f
                    goS(S.ATTACK)
                    Audio.play("dash", 0.35f, pitch = 1.6f)
                }
            }
            S.ATTACK -> {
                anim = "attack"
                if (st > 0.55f || hitWallX) { goS(S.RECOVER); vy = 120f }
            }
            S.RECOVER -> { anim = "idle"; vx *= 0.95f; vy *= 0.95f; if (st > 0.6f) { cd = MathUtils.random(1.8f, 2.8f); goS(S.MOVE) } }
            else -> {}
        }
        if (s != S.DEAD) {
            // keep bats out of solid tiles
            if (world.solidAt(x, cy)) { vy = 80f; vx = -vx }
        }
    }

    private fun spider(dt: Float) {
        when (s) {
            S.IDLE, S.MOVE -> {
                if (distP < 200f && cd2 <= 0f && abs(dxp) > 80f && world.los(x, cy, player.x, player.cy)) {
                    // spit a web that slows the hero down
                    facing = sign(dxp).toInt().let { if (it == 0) facing else it }
                    val t = (abs(dxp) / 200f).coerceIn(0.3f, 1f)
                    world.projectiles.add(Projectile.web(world, x + facing * 6f, cy, dxp / t, (dyp / t) + 0.5f * GRAVITY * 0.3f * t, edmg * 0.3f))
                    Audio.play("shoot", 0.5f, pitch = 1.6f)
                    cd2 = MathUtils.random(3.5f, 5f)
                }
                if (distP < 190f && sameLevel()) {
                    val dir = sign(dxp).toInt().let { if (it == 0) facing else it }
                    if (abs(dxp) < 95f && cd <= 0f && onGround) { facing = dir; vx = 0f; goS(S.WINDUP) }
                    else walkToward(dir, type.speed)
                } else patrol(type.speed * 0.5f)
            }
            S.WINDUP -> {
                anim = "attack"; animT = min(st, 0.3f) / 0.3f * 0.15f; vx = 0f
                if (st > 0.32f) { vy = 230f; vx = facing * 165f; goS(S.ATTACK) }
            }
            S.ATTACK -> {
                anim = "attack"; animT = 0.25f
                if (onGround && st > 0.1f) { cd = MathUtils.random(1.2f, 2f); goS(S.RECOVER) }
            }
            S.RECOVER -> { vx *= 0.8f; anim = "idle"; if (st > 0.35f) goS(S.MOVE) }
            else -> {}
        }
    }

    private fun knight(dt: Float) {
        when (s) {
            S.IDLE, S.MOVE -> {
                if (distP < 190f && sameLevel()) {
                    val dir = sign(dxp).toInt().let { if (it == 0) facing else it }
                    facing = dir
                    if (cd2 <= 0f && onGround && abs(dxp) in 70f..150f) { goS(S.LEAP); flag = false }
                    else if (abs(dxp) < 40f && cd <= 0f) { vx = 0f; goS(S.WINDUP) }
                    else if (abs(dxp) > 30f) walkToward(dir, type.speed) else { vx = 0f; anim = "idle" }
                } else patrol(type.speed * 0.6f)
                if (anim == "block" && st < 0.2f) {} // keep block pose briefly
            }
            S.WINDUP -> {
                vx = 0f; anim = "attack"; animT = min(st / 0.5f, 1f) * 0.15f
                if (st > 0.5f) { goS(S.ATTACK); attackHit = false; vx = facing * 160f; Audio.play("swing_heavy", 0.6f, pitch = 0.8f) }
            }
            S.ATTACK -> {
                anim = "attack"; animT = 0.2f + st * 1.2f
                vx *= 0.9f
                if (!attackHit) {
                    val hb = Rectangle(if (facing > 0) x else x - 32f, y, 32f, 26f)
                    if (player.overlaps(hb)) { attackHit = true; world.hurtPlayer(edmg, x, 200f) }
                }
                if (st > 0.3f) goS(S.RECOVER)
            }
            S.LEAP -> leapAttack(dt, 260f, 170f, 34f, true)
            S.RECOVER -> { vx = 0f; anim = "idle"; if (st > 0.8f) { cd = MathUtils.random(0.8f, 1.5f); goS(S.MOVE) } }
            else -> {}
        }
    }

    private fun mage(dt: Float) {
        vx = 0f
        when (s) {
            S.IDLE, S.MOVE -> {
                anim = "idle"
                facing = sign(dxp).toInt().let { if (it == 0) facing else it }
                if (distP < 55f && cd < 1f) { goS(S.TELEPORT_OUT); Audio.play("teleport", 0.6f) }
                else if (distP < 250f && cd <= 0f && world.los(x, y + 18f, player.x, player.cy)) goS(S.WINDUP)
            }
            S.WINDUP -> {
                anim = "attack"; animT = min(st / 0.6f, 1f) * 0.3f
                if (MathUtils.randomBoolean(0.5f)) world.particles.spawn(x + facing * 4f + MathUtils.random(-3f, 3f), y + 32f, 0f, 20f, 0.4f, 2f, Pal.magic, 0f, true)
                if (st > 0.6f) {
                    val ang = atan2(player.cy - (y + 26f), player.x - x)
                    val fan = if (world.stage % 5 >= 2 || elite) intArrayOf(-1, 0, 1) else intArrayOf(0)
                    for (k in fan) world.projectiles.add(Projectile.orb(world, x + facing * 6f, y + 26f, cos(ang + k * 0.35f) * 95f, sin(ang + k * 0.35f) * 95f, edmg))
                    Audio.play("magic", 0.7f)
                    casts++
                    goS(S.RECOVER)
                }
            }
            S.RECOVER -> {
                anim = "attack"; animT = 0.3f + st
                if (st > 0.4f) {
                    cd = MathUtils.random(1.8f, 2.6f)
                    if (casts >= 2) { casts = 0; goS(S.TELEPORT_OUT); Audio.play("teleport", 0.6f) } else goS(S.MOVE)
                }
            }
            S.TELEPORT_OUT -> {
                anim = "teleport"
                if (st > 0.4f) {
                    // pick a new standable spot near the player
                    for (i in 0 until 12) {
                        val nx = player.x + MathUtils.random(70f, 140f) * (if (MathUtils.randomBoolean()) 1 else -1)
                        val ty = ((player.y + 40f) / Tile.SIZE).toInt()
                        var found = -1
                        for (yy in ty downTo max(0, ty - 8)) {
                            if (world.standable(nx, yy * Tile.SIZE + 1f) && !world.solidAt(nx, (yy + 1) * Tile.SIZE + 2f) && !world.solidAt(nx, (yy + 2) * Tile.SIZE + 2f)) { found = yy; break }
                        }
                        if (found >= 0) { x = nx; y = (found + 1) * Tile.SIZE; break }
                    }
                    world.particles.burst(x, y + 16f, 14, Pal.magic, 90f, 0.5f, 2f, 0f, true)
                    goS(S.TELEPORT_IN)
                }
            }
            S.TELEPORT_IN -> { anim = "teleport"; if (st > 0.35f) { cd = 0.8f; goS(S.MOVE) } }
            else -> {}
        }
    }

    private fun ghost(dt: Float) {
        alpha = 0.75f + 0.2f * sin(phase * 3f)
        when (s) {
            S.IDLE, S.MOVE -> {
                anim = "idle"
                if (distP < 220f) {
                    val ang = atan2(dyp, dxp)
                    vx += (cos(ang) * type.speed - vx) * min(1f, dt * 2f)
                    vy += (sin(ang) * type.speed + sin(phase * 2.5f) * 20f - vy) * min(1f, dt * 2f)
                    facing = sign(dxp).toInt().let { if (it == 0) facing else it }
                    if (distP < 140f && cd2 <= 0f) { goS(S.VANISH); Audio.play("teleport", 0.4f, pitch = 0.8f) }
                    else if (distP < 60f && cd <= 0f) { goS(S.WINDUP); aimX = player.x; aimY = player.cy }
                } else {
                    vx = sin(phase) * 15f; vy = sin(phase * 1.3f) * 10f
                }
            }
            S.WINDUP -> { anim = "attack"; animT = min(st / 0.35f, 1f) * 0.15f; vx *= 0.85f; vy *= 0.85f; if (st > 0.35f) {
                val ang = atan2(aimY - cy, aimX - x); vx = cos(ang) * 150f; vy = sin(ang) * 150f; goS(S.ATTACK) } }
            S.ATTACK -> { anim = "attack"; animT = 0.2f + st; if (st > 0.4f) { cd = MathUtils.random(1.5f, 2.5f); goS(S.RECOVER) } }
            S.RECOVER -> { anim = "idle"; vx *= 0.93f; vy *= 0.93f; if (st > 0.5f) goS(S.MOVE) }
            S.VANISH -> {
                anim = "idle"
                vx *= 0.8f; vy *= 0.8f
                alpha = (1f - st / 0.4f).coerceIn(0.05f, 1f)
                if (st > 0.4f) {
                    x = player.x - player.facing * 42f
                    y = player.cy + 4f
                    alpha = 0.9f
                    world.particles.burst(x, cy, 12, Pal.ghost, 70f, 0.5f, 2f, 0f, true)
                    cd2 = MathUtils.random(4f, 6f)
                    aimX = player.x; aimY = player.cy
                    goS(S.WINDUP)
                }
            }
            else -> {}
        }
    }

    // ================================================================ new enemies
    private fun brute(dt: Float) {
        when (s) {
            S.IDLE, S.MOVE -> {
                if (distP < 230f && sameLevel()) {
                    val dir = sign(dxp).toInt().let { if (it == 0) facing else it }
                    facing = dir
                    if (cd <= 0f && abs(dxp) < 58f) { flag = true; vx = 0f; goS(S.WINDUP) }
                    else if (cd <= 0f && abs(dxp) in 90f..220f) { flag = false; vx = 0f; goS(S.WINDUP); Audio.play("boss_roar", 0.45f, pitch = 1.7f) }
                    else walkToward(dir, type.speed)
                } else patrol(type.speed * 0.6f)
            }
            S.WINDUP -> {
                vx = 0f
                if (flag) {
                    anim = "attack"; animT = min(st / 0.65f, 1f) * 0.32f
                    if (st > 0.65f) { goS(S.ATTACK); attackHit = false }
                } else {
                    anim = "charge"; animT = 0f
                    if (MathUtils.randomBoolean(0.5f)) world.particles.spawn(x - facing * 10f, y + 2f, -facing * 50f, 30f, 0.4f, 3f, Pal.dust, 120f)
                    if (st > 0.7f) goS(S.CHARGE)
                }
            }
            S.CHARGE -> {
                anim = "charge"
                vx = facing * 235f
                if (MathUtils.randomBoolean(0.6f)) world.particles.spawn(x - facing * 10f, y + 2f, -facing * 70f, 40f, 0.4f, 3f, Pal.dust, 200f)
                if (hitWallX || (onGround && !groundAhead(facing)) || st > 1.3f) {
                    if (hitWallX) { world.addShake(0.3f); Audio.play("boss_slam", 0.5f, pitch = 1.4f); world.particles.burst(x + facing * 10f, cy, 14, Pal.stone, 120f, 0.6f, 3f) }
                    vx = 0f
                    cd = MathUtils.random(1.6f, 2.4f)
                    goS(S.RECOVER)
                }
            }
            S.ATTACK -> {
                anim = "attack"; animT = 0.35f + st * 1.4f
                if (!attackHit) {
                    attackHit = true
                    val hb = Rectangle(x - 42f, y, 84f, 30f)
                    if (player.overlaps(hb)) world.hurtPlayer(edmg * 1.2f, x, 260f)
                    world.projectiles.add(Projectile.shock(world, x + 24f, y, 1, edmg * 0.7f))
                    world.projectiles.add(Projectile.shock(world, x - 24f, y, -1, edmg * 0.7f))
                    world.addShake(0.35f)
                    Audio.play("boss_slam", 0.6f, pitch = 1.2f)
                    world.particles.burst(x + facing * 14f, y, 18, Pal.dust, 140f, 0.6f, 3f, 300f, spread = 160f)
                }
                if (st > 0.5f) { cd = MathUtils.random(1.4f, 2f); goS(S.RECOVER) }
            }
            S.RECOVER -> { vx *= 0.8f; anim = "idle"; if (st > 0.9f) goS(S.MOVE) }
            else -> {}
        }
    }

    private fun assassin(dt: Float) {
        when (s) {
            S.IDLE, S.MOVE -> {
                alpha = 1f
                if (distP < 220f && abs(dyp) < 70f) {
                    val dir = sign(dxp).toInt().let { if (it == 0) facing else it }
                    facing = dir
                    when {
                        abs(dxp) > 120f -> walkToward(dir, type.speed)
                        cd <= 0f -> { vx = 0f; goS(S.VANISH); Audio.play("teleport", 0.5f, pitch = 1.4f) }
                        abs(dxp) < 70f -> { walkToward(-dir, type.speed * 0.7f); facing = dir }
                        else -> { vx = 0f; anim = "idle" }
                    }
                } else patrol(type.speed * 0.4f)
            }
            S.VANISH -> {
                anim = "vanish"
                vx = 0f
                alpha = (1f - st / 0.35f).coerceIn(0.1f, 1f)
                if (st > 0.35f) {
                    // reappear behind the hero
                    val bx = player.x - player.facing * 34f
                    if (world.standable(bx, player.y - 2f) && !world.solidAt(bx, player.y + 8f)) { x = bx; y = player.y }
                    else { x = player.x + (if (x < player.x) -36f else 36f); y = player.y }
                    facing = sign(player.x - x).toInt().let { if (it == 0) 1 else it }
                    alpha = 1f
                    world.particles.burst(x, cy, 14, hx("2a2438"), 80f, 0.5f, 2f, 0f)
                    goS(S.WINDUP)
                }
            }
            S.WINDUP -> { anim = "attack"; animT = 0f; vx = 0f; if (st > 0.3f) { goS(S.ATTACK); vx = facing * 330f; attackHit = false; Audio.play("dash", 0.6f, pitch = 1.3f) } }
            S.ATTACK -> {
                anim = "attack"; animT = 0.1f + st * 2f
                vx = facing * 330f
                if (MathUtils.randomBoolean(0.7f)) world.particles.spawn(x - facing * 6f, cy, -facing * 40f, 0f, 0.3f, 2f, Pal.red, 0f, true)
                if (!attackHit && Rectangle(x - 10f, y, 20f, h).let { player.overlaps(it) }) { attackHit = true; world.hurtPlayer(edmg, x - facing * 10f, 190f) }
                if (st > 0.22f || hitWallX || (onGround && !groundAhead(facing))) { vx = 0f; goS(S.RECOVER) }
            }
            S.RECOVER -> {
                anim = "idle"; vx *= 0.8f
                if (st > 0.65f) {
                    cd = MathUtils.random(1.6f, 2.4f)
                    if (onGround) { vy = 210f; vx = -facing * 140f }   // backflip out of reach
                    goS(S.MOVE)
                }
            }
            else -> {}
        }
    }

    private fun spearman(dt: Float) {
        when (s) {
            S.IDLE, S.MOVE -> {
                if (distP < 220f) {
                    val dir = sign(dxp).toInt().let { if (it == 0) facing else it }
                    facing = dir
                    val above = player.y - y > 30f
                    when {
                        cd2 <= 0f && onGround && (above || abs(dxp) in 100f..170f) && abs(dxp) < 170f -> { goS(S.LEAP); flag = false }
                        abs(dxp) < 74f && abs(dyp) < 36f && cd <= 0f -> { vx = 0f; goS(S.WINDUP); Audio.play("swing", 0.4f, pitch = 0.6f) }
                        abs(dxp) > 66f -> walkToward(dir, type.speed)
                        abs(dxp) < 40f -> { walkToward(-dir, type.speed * 0.8f); facing = dir }
                        else -> { vx = 0f; anim = "idle" }
                    }
                } else patrol(type.speed * 0.5f)
            }
            S.WINDUP -> {
                anim = "attack"; animT = min(st / 0.45f, 1f) * 0.12f
                vx = -facing * 14f
                if (st > 0.45f) { goS(S.ATTACK); attackHit = false; vx = facing * 90f }
            }
            S.ATTACK -> {
                anim = "attack"; animT = 0.15f + st * 1.5f
                vx *= 0.85f
                if (!attackHit && st < 0.16f) {
                    val hb = Rectangle(if (facing > 0) x else x - 78f, y + 6f, 78f, 14f)
                    if (player.overlaps(hb)) { attackHit = true; world.hurtPlayer(edmg, x, 220f) }
                    if (st < 0.02f) world.fx.add(FxAnim("fx_thrust", x + facing * 44f, y + 13f, 20f, flip = facing < 0, color = Color(1f, 0.9f, 0.8f, 0.8f)))
                }
                if (st > 0.22f) goS(S.RECOVER)
            }
            S.LEAP -> leapAttack(dt, 330f, 210f, 24f, false)
            S.RECOVER -> { vx = 0f; anim = "idle"; if (st > 0.55f) { cd = MathUtils.random(0.9f, 1.6f); goS(S.MOVE) } }
            else -> {}
        }
    }

    private fun bomber(dt: Float) {
        when (s) {
            S.IDLE, S.MOVE -> {
                if (distP < 240f && abs(dyp) < 120f) {
                    val dir = sign(dxp).toInt().let { if (it == 0) facing else it }
                    facing = dir
                    when {
                        abs(dxp) < 52f -> {
                            // panic: drop a bomb at the feet and run
                            if (panicCd <= 0f) {
                                world.projectiles.add(Projectile.bomb(world, x, y + 6f, 0f, 60f, edmg, 0.9f))
                                panicCd = 3f
                                Audio.play("click", 0.6f, pitch = 0.5f)
                            }
                            walkToward(-dir, type.speed * 1.35f)
                            facing = -dir
                        }
                        cd <= 0f && world.los(x, y + 14f, player.x, player.cy) -> { vx = 0f; goS(S.WINDUP) }
                        abs(dxp) < 100f -> { walkToward(-dir, type.speed); facing = dir }
                        abs(dxp) > 170f -> walkToward(dir, type.speed)
                        else -> { vx = 0f; anim = "idle" }
                    }
                } else patrol(type.speed * 0.5f)
            }
            S.WINDUP -> {
                anim = "attack"; animT = min(st / 0.5f, 1f) * 0.2f; vx = 0f
                facing = sign(dxp).toInt().let { if (it == 0) facing else it }
                if (st > 0.5f) {
                    val sx = x + facing * 6f
                    val sy = y + 20f
                    val tx = player.x + player.vx * 0.45f
                    val ty = player.y + 4f
                    val t = 0.85f
                    val g = GRAVITY * 0.8f
                    world.projectiles.add(Projectile.bomb(world, sx, sy, (tx - sx) / t, (ty - sy) / t + 0.5f * g * t, edmg, 1.25f))
                    Audio.play("shoot", 0.6f, pitch = 0.6f)
                    goS(S.RECOVER)
                }
            }
            S.RECOVER -> { anim = "attack"; animT = 0.3f + st; if (st > 0.4f) { cd = MathUtils.random(1.8f, 2.6f); goS(S.MOVE) } }
            else -> {}
        }
    }

    private fun eye(dt: Float) {
        when (s) {
            S.IDLE, S.MOVE -> {
                anim = "idle"
                if (distP < 260f) {
                    val side = if (x < player.x) -1f else 1f
                    var tx = player.x + side * 130f
                    val ty = player.cy + 50f
                    if (distP < 70f) tx = x + side * 120f   // keep away from blades
                    vx += ((tx - x) * 1.5f - vx) * min(1f, dt * 2f)
                    vy += ((ty - cy) * 1.5f + sin(phase * 3f) * 15f - vy) * min(1f, dt * 2f)
                    facing = sign(dxp).toInt().let { if (it == 0) facing else it }
                    if (cd <= 0f && distP < 240f && world.los(x, cy, player.x, player.cy)) {
                        goS(S.WINDUP)
                        beamState = 1
                        aimX = player.x; aimY = player.cy
                        Audio.play("magic", 0.6f, pitch = 1.6f)
                    }
                } else { vx = sin(phase) * 12f; vy = sin(phase * 1.3f) * 8f }
            }
            S.WINDUP -> {
                anim = "attack"; animT = min(st / 0.85f, 1f) * 0.2f
                vx *= 0.9f; vy *= 0.9f
                // the aim drags behind the hero: keep moving!
                aimX += (player.x - aimX) * min(1f, dt * 3.2f)
                aimY += (player.cy - aimY) * min(1f, dt * 3.2f)
                castBeam()
                if (st > 0.85f) { goS(S.ATTACK); beamState = 2; attackHit = false; Audio.play("special", 0.5f, pitch = 1.6f); world.addShake(0.1f) }
            }
            S.ATTACK -> {
                anim = "attack"; animT = 0.3f
                vx = 0f; vy = 0f
                castBeam()
                if (!attackHit && !player.invulnerable && segDist(player.x, player.cy, x, cy, beamX, beamY) < 9f) { attackHit = true; world.hurtPlayer(edmg, x, 140f) }
                if (MathUtils.randomBoolean(0.6f)) world.particles.spawn(beamX, beamY, MathUtils.random(-40f, 40f), MathUtils.random(-40f, 40f), 0.3f, 2f, Pal.red, 0f, true)
                if (st > 0.38f) { beamState = 0; goS(S.RECOVER) }
            }
            S.RECOVER -> { anim = "idle"; vx *= 0.9f; vy *= 0.9f; if (st > 0.5f) { cd = MathUtils.random(2.2f, 3f); goS(S.MOVE) } }
            else -> {}
        }
    }

    private fun castBeam() {
        var dx = aimX - x
        var dy = aimY - cy
        val d = sqrt(dx * dx + dy * dy).coerceAtLeast(1f)
        dx /= d; dy /= d
        var L = 0f
        while (L < 300f) { L += 5f; if (world.solidAt(x + dx * L, cy + dy * L)) break }
        beamX = x + dx * L
        beamY = cy + dy * L
    }

    private fun segDist(px: Float, py: Float, ax: Float, ay: Float, bx: Float, by: Float): Float {
        val vx_ = bx - ax
        val vy_ = by - ay
        val l2 = vx_ * vx_ + vy_ * vy_
        val t = if (l2 < 1f) 0f else (((px - ax) * vx_ + (py - ay) * vy_) / l2).coerceIn(0f, 1f)
        val cx_ = ax + vx_ * t - px
        val cy_ = ay + vy_ * t - py
        return sqrt(cx_ * cx_ + cy_ * cy_)
    }

    fun animName(a: String): String {
        val n = "${type.anim}_$a"
        return if (Assets.has(n)) n else "${type.anim}_idle"
    }

    fun currentFrame(): Frame {
        val name = animName(if (s == S.DEAD) "death" else anim)
        val frames = Assets.anim(name)
        val fps = when {
            s == S.DEAD -> 10f
            anim == "move" -> 9f
            anim == "attack" -> 14f
            anim == "charge" -> 12f
            anim == "vanish" -> 11f
            anim == "leap" -> 10f
            else -> 7f
        }
        val loop = s != S.DEAD && anim != "attack" && anim != "teleport" && anim != "vanish" && anim != "leap"
        var i = (animT * fps).toInt()
        if (anim == "teleport" && s == S.TELEPORT_IN) i = frames.size - 1 - min(i, frames.size - 1)
        i = if (loop) i % frames.size else min(i, frames.size - 1)
        return frames[i]
    }

    val drawAlpha get() = if (s == S.DEAD) (1f - deathFade / 0.6f).coerceIn(0f, 1f) * alpha else alpha
}
