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

class Boss(val world: World, val kind: String, x: Float, y: Float) : Body(x, y, 40f, 66f), Damageable {
    override val hitId = 777777
    val title = when (kind) { "treant" -> "Древний Корень"; "golem" -> "Кристальный Голем"; else -> "Король-Лич Моргрим" }
    private val baseHp = when (kind) { "treant" -> 600f; "golem" -> 680f; else -> 760f }
    val maxHp = baseHp * world.hpScale
    var hp = maxHp
    var phase = 1
    var action = "intro"
    var at = 0f
    var animT = 0f
    var anim = "idle"
    var flash = 0f
    var dead = false
    var deathT = 0f
    var invuln = 0f
    var alpha = 1f
    private var cd = 1.5f
    private var step = 0
    private var hitDone = false
    private var spiralAng = 0f
    private var lastAction = ""
    private var dropped = false
    val dmgBase = when (kind) { "treant" -> 13f; "golem" -> 15f; else -> 14f }

    override val alive get() = !dead
    private val p get() = world.player
    private val arenaL get() = (world.level.arenaX0 + 1) * Tile.SIZE
    private val arenaR get() = (world.level.arenaX1 - 1) * Tile.SIZE
    private val floorY get() = world.level.arenaFloor * Tile.SIZE

    init {
        when (kind) {
            "golem" -> { w = 46f; h = 62f }
            "lich" -> { w = 26f; h = 58f; useGravity = false }
        }
        facing = -1
    }

    fun roar() {
        Audio.play("boss_roar", 1f, 0.05f)
        world.addShake(0.7f)
        world.fx.add(FxAnim("fx_ring", x, cy, 10f, scale = 1.4f, color = Color(1f, 1f, 1f, 0.6f), additive = true))
        action = "roar"; at = 0f; animT = 0f
    }

    override fun hitX(fromX: Float) = x - sign(x - fromX) * w * 0.35f
    override fun hitY() = y + h * 0.55f
    override fun bloodColor() = when (kind) { "treant" -> Pal.leaf; "golem" -> Pal.crystal; else -> Pal.magic }

    override fun takeHit(dmg: Float, knock: Float, fromX: Float) {
        if (dead) return
        if (invuln > 0f) return
        hp -= dmg
        flash = 0.1f
        if (kind == "treant" && MathUtils.randomBoolean(0.5f)) world.particles.burst(x, y + h * 0.8f, 4, Pal.leaf, 80f, 1.2f, 2f, 60f)
        if (hp <= 0f) { die(); return }
        val newPhase = if (hp < maxHp * 0.33f) 3 else if (hp < maxHp * 0.66f) 2 else 1
        if (newPhase > phase) {
            phase = newPhase
            invuln = 1.2f
            roar()
            world.events.onMessage(if (phase == 2) "$title впадает в ярость!" else "$title на грани — берегись!", Pal.hurt)
        }
    }

    private fun die() {
        dead = true
        hp = 0f
        deathT = 0f
        animT = 0f
        Audio.play("boss_roar", 1f, pitch = 0.8f)
        Audio.play("explosion")
        world.addShake(1f)
        world.hitstop = 0.25f
        world.data.bossKills++
        world.enemies.forEach { if (it.alive) it.takeHit(99999f, 0f, x) }
        world.projectiles.forEach { if (!it.fromPlayer) it.dead = true }
        world.hazards.clear()
    }

    private fun lootDrop() {
        val firstKill = world.data.maxStage <= world.stage
        world.enemyKilled(this, x, y + 30f, 220 + 40 * (world.stage / 5), 160, 1f, Rarity.EPIC, MathUtils.random(3, 4))
        if (firstKill || MathUtils.randomBoolean(0.35f)) world.dropItem(x, y + 30f, Rarity.LEGENDARY)
        world.dropItem(x, y + 30f, Rarity.RARE)
        repeat(2) { world.pickups.add(Pickup(world, Pickup.Kind.POTION, x, y + 30f)) }
        world.dropGold(x, y + 30f, (200 * (1f + 0.35f * (world.stage - 1))).toInt())
    }

    private fun doAction(a: String) {
        action = a; at = 0f; animT = 0f; step = 0; hitDone = false; lastAction = a
    }

    fun update(dt: Float) {
        animT += dt
        at += dt
        flash = max(0f, flash - dt)
        invuln = max(0f, invuln - dt)
        if (dead) {
            deathT += dt
            if (MathUtils.randomBoolean(0.5f)) {
                world.particles.burst(x + MathUtils.random(-w / 2, w / 2), y + MathUtils.random(0f, h), 3, bloodColor(), 120f, 0.8f, 3f, 0f, true)
                if (MathUtils.randomBoolean(0.15f)) world.fx.add(FxAnim("fx_explosion", x + MathUtils.random(-w / 2, w / 2), y + MathUtils.random(10f, h), 14f))
            }
            if (deathT > 1.0f && !dropped) { dropped = true; lootDrop(); world.addShake(0.8f) }
            if (deathT > 2.4f && deathT - dt <= 2.4f) world.bossDefeated()
            if (useGravity) world.move(this, dt)
            return
        }
        val speedMul = 1f + 0.25f * (phase - 1)
        cd -= dt * speedMul
        when (kind) {
            "treant" -> treant(dt, speedMul)
            "golem" -> golem(dt, speedMul)
            else -> lich(dt, speedMul)
        }
        if (kind != "lich") world.move(this, dt)
        x = x.coerceIn(arenaL + w / 2, arenaR - w / 2)
        // contact damage
        if (!p.dead && overlaps(p) && action != "stun") world.hurtPlayer(dmgBase * (if (action == "charge") 1.4f else 0.7f), x, 220f)
    }

    // ===================================================== TREANT
    private fun treant(dt: Float, sp: Float) {
        when (action) {
            "intro", "roar" -> { anim = "cast"; vx = 0f; if (at > 1.3f) doAction("walk") }
            "walk" -> {
                anim = "move"
                facing = sign(p.x - x).toInt().let { if (it == 0) facing else it }
                vx = if (abs(p.x - x) > 50f) facing * 28f * sp else 0f
                if (cd <= 0f) pickTreant()
            }
            "roots" -> {
                anim = "cast"; vx = 0f
                if (at > 0.4f && step == 0) {
                    step = 1
                    val n = when (phase) { 1 -> 1; 2 -> 3; else -> 5 }
                    for (i in 0 until n) {
                        val off = (i - (n - 1) / 2f) * 38f
                        world.hazards.add(Hazard(world, "root", p.x + off, floorY, 16f, 30f, 0.75f + i * 0.08f, 0.45f, dmgBase))
                    }
                    Audio.play("magic", 0.8f, pitch = 0.6f)
                }
                if (at > 1.4f) endAction(1.6f)
            }
            "seeds" -> {
                anim = "attack"; vx = 0f
                if (at > 0.5f && step == 0) {
                    step = 1
                    val n = if (phase == 1) 3 else 5
                    for (i in 0 until n) {
                        val tx = p.x + (i - (n - 1) / 2f) * 30f
                        val t = 1.1f
                        val sx = x + facing * 10f
                        val sy = y + 60f
                        val g = GRAVITY * 0.55f
                        world.projectiles.add(Projectile.seed(world, sx, sy, (tx - sx) / t, (floorY + 4f - sy) / t + 0.5f * g * t, dmgBase * 0.8f))
                    }
                    Audio.play("shoot", 0.9f, pitch = 0.6f)
                    world.addShake(0.2f)
                }
                if (at > 1.1f) endAction(1.4f)
            }
            "slam" -> {
                anim = "attack"; vx = 0f
                if (at > 0.65f && step == 0) {
                    step = 1
                    Audio.play("boss_slam")
                    world.addShake(0.6f)
                    world.particles.burst(x, y, 30, Pal.dust, 160f, 0.8f, 3f, 300f, spread = 150f)
                    world.projectiles.add(Projectile.shock(world, x + 20f, floorY, 1, dmgBase))
                    world.projectiles.add(Projectile.shock(world, x - 20f, floorY, -1, dmgBase))
                    if (phase == 3) {
                        world.projectiles.add(Projectile.shock(world, x + 20f, floorY, 1, dmgBase).apply { vx *= 0.6f })
                        world.projectiles.add(Projectile.shock(world, x - 20f, floorY, -1, dmgBase).apply { vx *= 0.6f })
                    }
                }
                if (at > 1.2f) endAction(1.3f)
            }
            "summon" -> {
                anim = "cast"; vx = 0f
                if (at > 0.6f && step == 0) {
                    step = 1
                    for (s in listOf(-1, 1)) {
                        val e = Enemy(world, EnemyType.SLIME_F, (x + s * 50f).coerceIn(arenaL + 10, arenaR - 10), floorY + 10f)
                        world.enemies.add(e)
                        world.particles.burst(e.x, e.y + 6f, 14, Pal.leaf, 90f, 0.6f, 2f)
                    }
                    Audio.play("magic", 0.8f)
                }
                if (at > 1.2f) endAction(1.5f)
            }
        }
    }

    private fun pickTreant() {
        val opts = ArrayList<String>()
        opts.add("roots"); opts.add("seeds")
        if (phase >= 2) { opts.add("slam"); if (world.enemies.count { it.alive } < 3) opts.add("summon") }
        if (phase >= 3) opts.add("slam")
        if (abs(p.x - x) < 70f) opts.add("slam")
        doAction(opts.filter { it != lastAction }.ifEmpty { opts }.random())
    }

    // ===================================================== GOLEM
    private fun golem(dt: Float, sp: Float) {
        when (action) {
            "intro", "roar" -> { anim = "cast"; vx = 0f; if (at > 1.3f) doAction("walk") }
            "walk" -> {
                anim = "move"
                facing = sign(p.x - x).toInt().let { if (it == 0) facing else it }
                vx = if (abs(p.x - x) > 40f) facing * 34f * sp else 0f
                if (cd <= 0f) pickGolem()
            }
            "charge" -> {
                if (step == 0) {
                    anim = "charge"; vx = 0f
                    facing = sign(p.x - x).toInt().let { if (it == 0) facing else it }
                    if (MathUtils.randomBoolean(0.5f)) world.particles.spawn(x - facing * 20f, y + 2f, -facing * 40f, 30f, 0.4f, 3f, Pal.dust, 100f)
                    if (at > 0.7f / sp) { step = 1; Audio.play("boss_roar", 0.6f, pitch = 1.3f) }
                } else if (step == 1) {
                    anim = "charge"
                    vx = facing * (230f + 40f * phase)
                    if (MathUtils.randomBoolean(0.6f)) world.particles.spawn(x - facing * 20f, y + 2f, -facing * 60f, 40f, 0.4f, 3f, Pal.dust, 200f)
                    if (hitWallX || x <= arenaL + w / 2 + 1 || x >= arenaR - w / 2 - 1) {
                        step = 2
                        setActionKeep("stun")
                        Audio.play("boss_slam")
                        Audio.play("explosion", 0.6f)
                        world.addShake(0.9f)
                        val n = 3 + phase * 2
                        for (i in 0 until n) {
                            val sx = MathUtils.random(arenaL + 16f, arenaR - 16f)
                            world.hazards.add(Hazard(world, "warn", sx, floorY, 10f, 4f, 0.01f, 0.01f, 0f))
                            world.projectiles.add(Projectile.stalactite(world, sx, (world.level.arenaTop - 1) * Tile.SIZE, dmgBase * 0.8f).apply { life = 4f; t = -i * 0.12f })
                        }
                    }
                }
            }
            "stun" -> {
                anim = "hurt"; vx = 0f
                if (MathUtils.randomBoolean(0.3f)) world.particles.spawn(x + MathUtils.random(-10f, 10f), top, 0f, 30f, 0.5f, 2f, Pal.spark, 0f, true)
                if (at > 1.5f - 0.2f * phase) endAction(0.8f)
            }
            "slam" -> {
                anim = "attack"; vx = 0f
                val impacts = if (phase == 3) 2 else 1
                if (step < impacts && at > 0.65f + step * 0.6f) {
                    step++
                    animT = 0f
                    Audio.play("boss_slam")
                    world.addShake(0.7f)
                    world.particles.burst(x + facing * 20f, y, 30, Pal.stone, 170f, 0.8f, 3f, 350f, spread = 150f)
                    world.projectiles.add(Projectile.shock(world, x + 26f, floorY, 1, dmgBase))
                    world.projectiles.add(Projectile.shock(world, x - 26f, floorY, -1, dmgBase))
                }
                if (at > 0.8f + impacts * 0.6f) endAction(1.1f)
            }
            "shards" -> {
                anim = "cast"; vx = 0f
                val bursts = if (phase == 3) 2 else 1
                if (step < bursts && at > 0.6f + step * 0.5f) {
                    val n = if (phase == 1) 8 else 12
                    for (i in 0 until n) {
                        val a = i / n.toFloat() * MathUtils.PI2 + step * 0.26f
                        world.projectiles.add(Projectile.shard(world, x, y + 40f, cos(a) * 120f, sin(a) * 120f, dmgBase * 0.75f))
                    }
                    step++
                    Audio.play("magic", 0.9f, pitch = 1.3f)
                    world.addShake(0.25f)
                }
                if (at > 0.8f + bursts * 0.5f) endAction(1.3f)
            }
        }
    }

    private fun setActionKeep(a: String) { action = a; at = 0f; animT = 0f }

    private fun pickGolem() {
        val opts = ArrayList<String>()
        opts.add("charge"); opts.add("slam")
        if (phase >= 2) { opts.add("shards"); opts.add("charge") }
        if (abs(p.x - x) < 60f) opts.add("slam")
        doAction(opts.filter { it != lastAction }.ifEmpty { opts }.random())
    }

    // ===================================================== LICH
    private var hoverX = 0f
    private var hoverY = 0f
    private fun lich(dt: Float, sp: Float) {
        val bob = sin(world.time * 2f) * 4f
        when (action) {
            "intro", "roar" -> { anim = "cast"; if (at > 1.3f) { doAction("float"); pickHover() } }
            "float" -> {
                anim = "idle"
                x += (hoverX - x) * min(1f, dt * 1.5f)
                y += (hoverY + bob - y) * min(1f, dt * 2f)
                facing = sign(p.x - x).toInt().let { if (it == 0) facing else it }
                if (cd <= 0f) pickLich()
            }
            "skulls" -> {
                anim = "cast"
                y += (hoverY + bob - y) * min(1f, dt * 2f)
                val n = if (phase == 3) 5 else 3
                if (step < n && at > 0.5f + step * 0.22f) {
                    val a = atan2(p.cy - (y + 40f), p.x - x) + (step - (n - 1) / 2f) * 0.25f
                    world.projectiles.add(Projectile.skull(world, x, y + 44f, cos(a) * 110f, sin(a) * 110f, dmgBase * 0.8f))
                    Audio.play("magic", 0.7f, pitch = 0.8f)
                    step++
                }
                if (at > 0.7f + n * 0.22f) endAction(1.2f)
            }
            "teleport" -> {
                anim = "teleport"
                alpha = if (step == 0) (1f - at / 0.4f).coerceIn(0f, 1f) else (at / 0.4f).coerceIn(0f, 1f)
                if (step == 0 && at > 0.4f) {
                    step = 1; at = 0f
                    val above = MathUtils.randomBoolean(if (phase >= 2) 0.6f else 0.35f)
                    if (above) { x = p.x.coerceIn(arenaL + 30f, arenaR - 30f); y = floorY + 6f } else { pickHover(); x = hoverX; y = hoverY }
                    world.particles.burst(x, y + 30f, 20, Pal.magic, 100f, 0.5f, 2f, 0f, true)
                    Audio.play("teleport", 0.8f)
                    if (above) { setActionKeep("swipe"); alpha = 1f }
                }
                if (step == 1 && at > 0.4f) { alpha = 1f; endAction(0.6f) }
            }
            "swipe" -> {
                anim = "attack"
                facing = if (step == 0) sign(p.x - x).toInt().let { if (it == 0) facing else it } else facing
                if (step == 0 && at > 0.45f) { step = 1; Audio.play("swing_heavy", 1f, pitch = 0.7f) }
                if (step == 1) {
                    x += facing * 260f * dt
                    if (!hitDone) {
                        val hb = Rectangle(if (facing > 0) x else x - 48f, y, 48f, 50f)
                        if (p.overlaps(hb)) { hitDone = true; world.hurtPlayer(dmgBase * 1.2f, x, 220f) }
                    }
                    if (MathUtils.randomBoolean(0.6f)) world.particles.spawn(x, y + 30f, -facing * 30f, 0f, 0.3f, 3f, Pal.magic, 0f, true)
                    if (at > 0.85f) { pickHover(); endAction(1f) }
                }
                y += (floorY + 6f + bob * 0.3f - y) * min(1f, dt * 4f)
            }
            "ring" -> {
                anim = "cast"
                y += (hoverY + bob - y) * min(1f, dt * 2f)
                if (step == 0 && at > 0.6f) {
                    step = 1
                    val n = if (phase == 3) 18 else 14
                    for (i in 0 until n) {
                        val a = i / n.toFloat() * MathUtils.PI2
                        world.projectiles.add(Projectile.fire(world, x, y + 36f, cos(a) * 85f, sin(a) * 85f, dmgBase * 0.75f))
                    }
                    Audio.play("explosion", 0.5f, pitch = 1.4f)
                    world.addShake(0.3f)
                }
                if (at > 1.2f) endAction(1.2f)
            }
            "summon" -> {
                anim = "cast"
                if (step == 0 && at > 0.6f) {
                    step = 1
                    for (s in listOf(-1, 1)) {
                        val e = Enemy(world, EnemyType.GHOST, (x + s * 60f).coerceIn(arenaL + 10, arenaR - 10), y + 20f)
                        world.enemies.add(e)
                        world.particles.burst(e.x, e.y + 8f, 14, Pal.ghost, 90f, 0.6f, 2f, 0f, true)
                    }
                    Audio.play("magic", 0.8f, pitch = 0.7f)
                }
                if (at > 1.1f) endAction(1.4f)
            }
            "spiral" -> {
                anim = "cast"
                y += (hoverY + bob - y) * min(1f, dt * 2f)
                x += ((arenaL + arenaR) / 2 - x) * min(1f, dt * 1.5f)
                if (at > 0.5f) {
                    spiralAng += dt * 2.6f
                    if ((at * 9f).toInt() != ((at - dt) * 9f).toInt()) {
                        for (k in 0 until 3) {
                            val a = spiralAng + k * MathUtils.PI2 / 3
                            world.projectiles.add(Projectile.fire(world, x, y + 36f, cos(a) * 90f, sin(a) * 90f, dmgBase * 0.6f))
                        }
                    }
                }
                if (at > 3.2f) endAction(1.5f)
            }
        }
    }

    private fun pickHover() {
        hoverX = MathUtils.random(arenaL + 40f, arenaR - 40f)
        if (abs(hoverX - p.x) < 60f) hoverX = if (p.x < (arenaL + arenaR) / 2) arenaR - 60f else arenaL + 60f
        hoverY = floorY + MathUtils.random(50f, 80f)
    }

    private fun pickLich() {
        val opts = ArrayList<String>()
        opts.add("skulls"); opts.add("teleport")
        if (phase >= 2) { opts.add("ring"); if (world.enemies.count { it.alive } < 2) opts.add("summon") }
        if (phase >= 3) { opts.add("spiral"); opts.add("teleport") }
        doAction(opts.filter { it != lastAction }.ifEmpty { opts }.random())
    }

    private fun endAction(cool: Float) {
        cd = cool
        doAction(if (kind == "lich") "float" else "walk")
        alpha = 1f
    }

    fun currentFrame(): Frame {
        val a = if (dead) "death" else anim
        val name = "boss_${kind}_$a"
        val frames = Assets.anim(if (Assets.has(name)) name else "boss_${kind}_idle")
        val fps = when {
            dead -> 4.5f
            a == "attack" -> 8f
            a == "cast" -> 7f
            a == "teleport" -> 10f
            a == "charge" -> 10f
            a == "move" -> 6f
            else -> 5f
        }
        val loop = !dead && a != "attack" && a != "teleport"
        var i = (animT * fps).toInt()
        if (a == "teleport" && step == 1) i = frames.size - 1 - min(i, frames.size - 1)
        i = if (loop) i % frames.size else min(i, frames.size - 1)
        return frames[i]
    }
}
