package com.dawnblade.game

import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.math.MathUtils
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sqrt

class Projectile(val world: World, val anim: String, x: Float, y: Float, w: Float, h: Float, val dmg: Float, val fromPlayer: Boolean) : Body(x, y, w, h) {
    var life = 3f
    var t = 0f
    var dead = false
    var pierce = false
    var rotate = true
    var homing = 0f
    var throughWalls = false
    var trail: Color? = null
    var additiveTrail = true
    var scale = 1f
    var glow: Color? = null
    var groundWave = false
    var hitPlayerKnock = 150f
    var spin = 0f            // degrees/second for spinning sprites
    var bounce = false       // physical bomb: bounces, rolls, explodes when the fuse runs out
    var fuse = -1f
    var slow = 0f            // seconds of slow applied to the hero on hit (webs)
    var pierceLeft = 0       // player projectiles: extra enemies they can pass through
    private val hitIds = HashSet<Int>()
    var onHitEnemy: ((Damageable) -> Unit)? = null

    init {
        useGravity = false
        collides = false
    }

    fun update(dt: Float) {
        t += dt
        life -= dt
        if (bounce) {
            val pvy = vy
            collides = true
            world.move(this, dt)
            if (onGround) {
                if (pvy < -70f) { vy = -pvy * 0.35f; Audio.play("land", 0.25f, pitch = 1.8f, minGapMs = 80) }
                vx *= 0.88f
            }
            if (hitWallX) vx = 0f
            if (MathUtils.randomBoolean(0.6f)) world.particles.spawn(x + 2f, y + h + 2f, MathUtils.random(-20f, 20f), 30f, 0.25f, 1.5f, Pal.ember, 0f, true)
            fuse -= dt
            if (fuse <= 0f) {
                dead = true
                world.hazards.add(Hazard(world, "blast", x, y - 4f, 56f, 40f, 0.01f, 0.12f, dmg))
            }
            return
        }
        if (life <= 0f) { dead = true; return }
        if (homing > 0f) {
            var tx = world.player.x
            var ty = world.player.cy
            if (fromPlayer) {
                // seek the nearest enemy ahead
                var best: Enemy? = null
                var bd = 180f * 180f
                for (e in world.enemies) {
                    if (!e.alive) continue
                    val dx = e.x - x
                    val dy = e.cy - y
                    val d = dx * dx + dy * dy
                    if (d < bd && dx * vx >= -10f) { bd = d; best = e }
                }
                val bs = world.boss
                if (bs != null && world.bossStarted && !bs.dead) { val d = (bs.x - x) * (bs.x - x) + (bs.cy - y) * (bs.cy - y); if (d < bd) { bd = d; tx = bs.x; ty = bs.cy } }
                if (best != null) { tx = best.x; ty = best.cy } else if (bd >= 180f * 180f) { tx = x + vx; ty = y + vy }
            }
            val ang = atan2(ty - y, tx - x)
            val sp = sqrt(vx * vx + vy * vy)
            val cur = atan2(vy, vx)
            var d = ang - cur
            while (d > MathUtils.PI) d -= MathUtils.PI2
            while (d < -MathUtils.PI) d += MathUtils.PI2
            val n = cur + d.coerceIn(-homing * dt, homing * dt)
            vx = MathUtils.cos(n) * sp; vy = MathUtils.sin(n) * sp
        }
        if (useGravity) vy -= GRAVITY * gravScale * dt
        x += vx * dt
        y += vy * dt
        if (groundWave) {
            // ride along the floor; die at walls / ledges
            if (world.solidAt(x + kotlin.math.sign(vx) * w / 2, y + 4f) || !world.standable(x, y - 2f)) { burst(); return }
        } else if (!throughWalls && world.solidAt(x, y + h / 2)) { burst(); return }
        trail?.let { c -> if (MathUtils.randomBoolean(0.7f)) world.particles.spawn(x + MathUtils.random(-2f, 2f), y + h / 2 + MathUtils.random(-2f, 2f), -vx * 0.05f, -vy * 0.05f, 0.35f, 2f, c, 0f, additiveTrail) }
        if (fromPlayer) {
            for (e in world.player.targets()) {
                if (!e.alive || e.hitId in hitIds || e !is Body) continue
                if (e.left < right && e.right > left && e.y < top && e.top > y) {
                    hitIds.add(e.hitId)
                    world.hitEnemy(e, dmg, 160f, x - kotlin.math.sign(vx) * 20f, heavy = true)
                    onHitEnemy?.invoke(e)
                    if (!pierce) {
                        if (pierceLeft > 0) pierceLeft-- else { burst(); return }
                    }
                }
            }
        } else {
            val p = world.player
            if (!p.dead && overlaps(p)) {
                if (!p.invulnerable) {
                    world.hurtPlayer(dmg, x - vx, hitPlayerKnock)
                    if (slow > 0f) { p.slowT = slow; world.texts.add(FloatText("Замедление!", p.x, p.top + 14f, Color.valueOf("d8d8e8"), false)) }
                }
                burst()
            }
        }
    }

    fun burst() {
        dead = true
        val c = trail ?: glow ?: Pal.spark
        world.particles.burst(x, y + h / 2, 8, c, 90f, 0.35f, 2f, 200f, true)
    }

    val angle get() = if (rotate) atan2(vy, vx) * MathUtils.radiansToDegrees else 0f

    companion object {
        fun arrow(w: World, x: Float, y: Float, vx: Float, vy: Float, dmg: Float) = Projectile(w, "proj_arrow", x, y, 6f, 4f, dmg, false).apply {
            this.vx = vx; this.vy = vy; useGravity = true; gravScale = 260f / GRAVITY; life = 2.5f
        }

        fun orb(w: World, x: Float, y: Float, vx: Float, vy: Float, dmg: Float) = Projectile(w, "proj_orb", x, y, 8f, 8f, dmg, false).apply {
            this.vx = vx; this.vy = vy; homing = 1.2f; rotate = false; trail = Pal.magic; life = 3.2f; glow = Pal.magic; throughWalls = false
        }

        fun heroWave(w: World, x: Float, y: Float, dir: Int, dmg: Float) = Projectile(w, "fx_wave", x, y - 16f, 22f, 32f, dmg, true).apply {
            vx = dir * 290f; pierce = true; trail = Pal.cyan; life = 0.85f; glow = Pal.cyan; throughWalls = true; rotate = true
        }

        fun seed(w: World, x: Float, y: Float, vx: Float, vy: Float, dmg: Float) = Projectile(w, "proj_seed", x, y, 7f, 7f, dmg, false).apply {
            this.vx = vx; this.vy = vy; useGravity = true; gravScale = 0.55f; rotate = true; life = 4f
        }

        fun shard(w: World, x: Float, y: Float, vx: Float, vy: Float, dmg: Float) = Projectile(w, "proj_shard", x, y, 7f, 5f, dmg, false).apply {
            this.vx = vx; this.vy = vy; trail = Pal.crystal; life = 3f; glow = Pal.crystal
        }

        fun stalactite(w: World, x: Float, y: Float, dmg: Float) = Projectile(w, "proj_stalactite", x, y, 8f, 18f, dmg, false).apply {
            vy = -20f; useGravity = true; gravScale = 0.9f; rotate = false; life = 4f; trail = Pal.crystal
        }

        fun shock(w: World, x: Float, y: Float, dir: Int, dmg: Float) = Projectile(w, "proj_shock", x, y, 18f, 16f, dmg, false).apply {
            vx = dir * 170f; groundWave = true; rotate = false; life = 3f; trail = Pal.dust; additiveTrail = false; hitPlayerKnock = 220f
        }

        fun fire(w: World, x: Float, y: Float, vx: Float, vy: Float, dmg: Float) = Projectile(w, "proj_fire", x, y, 9f, 9f, dmg, false).apply {
            this.vx = vx; this.vy = vy; trail = Pal.green; life = 4f; glow = Pal.green; throughWalls = true
        }

        fun playerArrow(w: World, x: Float, y: Float, vx: Float, vy: Float, dmg: Float) = Projectile(w, "proj_parrow", x, y, 8f, 4f, dmg, true).apply {
            this.vx = vx; this.vy = vy; useGravity = true; gravScale = 0.12f; life = 1.4f; trail = Pal.gold; additiveTrail = true
        }

        fun playerBolt(w: World, x: Float, y: Float, vx: Float, vy: Float, dmg: Float) = Projectile(w, "proj_bolt", x, y, 9f, 9f, dmg, true).apply {
            this.vx = vx; this.vy = vy; homing = 4f; rotate = false; trail = Pal.cyan; glow = Pal.cyan; life = 1.8f
        }

        fun playerShock(w: World, x: Float, y: Float, dir: Int, dmg: Float) = Projectile(w, "proj_shock", x, y, 18f, 16f, dmg, true).apply {
            vx = dir * 210f; groundWave = true; rotate = false; life = 0.8f; pierce = true; trail = Pal.gold
        }

        fun bomb(w: World, x: Float, y: Float, vx: Float, vy: Float, dmg: Float, fuse: Float) = Projectile(w, "proj_bomb", x, y, 8f, 8f, dmg, false).apply {
            this.vx = vx; this.vy = vy; useGravity = true; gravScale = 0.8f; bounce = true; this.fuse = fuse; life = fuse + 1f; rotate = false; spin = -vx * 2.5f
        }

        fun web(w: World, x: Float, y: Float, vx: Float, vy: Float, dmg: Float) = Projectile(w, "proj_web", x, y, 9f, 9f, dmg, false).apply {
            this.vx = vx; this.vy = vy; useGravity = true; gravScale = 0.3f; slow = 1.8f; rotate = false; spin = 240f; life = 2.5f
        }

        fun skull(w: World, x: Float, y: Float, vx: Float, vy: Float, dmg: Float) = Projectile(w, "proj_skull", x, y, 9f, 9f, dmg, false).apply {
            this.vx = vx; this.vy = vy; homing = 1.6f; rotate = false; trail = Pal.green; life = 3.5f; throughWalls = true; glow = Pal.green
        }
    }
}

class Pickup(val world: World, val kind: Kind, x: Float, y: Float, val value: Int = 0, val item: Item? = null) : Body(x, y, 8f, 8f) {
    enum class Kind { GOLD, POTION, ITEM }

    var dead = false
    var t = 0f
    var bounced = 0
    var warned = false
    var altar = false
    /** Flying to the hero: loot is collected from anywhere on the level. */
    var homing = false
    private var rest = 0f

    init {
        vx = MathUtils.random(-70f, 70f)
        vy = MathUtils.random(160f, 260f)
        if (kind == Kind.ITEM) { vy = 280f; vx = MathUtils.random(-50f, 50f) }
    }

    /** Short pause after the drop so the burst and the rarity beam can be seen before the loot flies off. */
    private val delay get() = when (kind) { Kind.GOLD -> 0.35f; Kind.POTION -> 0.6f; Kind.ITEM -> 0.9f }

    /** Whether the hero can take it right now: items need a free bag slot, potions room in the belt. */
    private fun wanted(): Boolean = when (kind) {
        Kind.GOLD -> true
        Kind.ITEM -> world.data.inventory.size < world.data.invCap
        Kind.POTION -> world.data.potions < world.data.maxPotions()
    }

    fun update(dt: Float) {
        t += dt
        rest -= dt
        val p = world.player
        val dx = p.x - x
        val dy = p.cy - cy
        val d = sqrt(dx * dx + dy * dy)
        if (!homing && !p.dead && rest <= 0f && t > delay && wanted()) {
            // a shrine weapon is the reward for finding its room: it comes once the hero walks in
            if (!altar || d < 200f || world.currentRoom === world.level.roomAt(x, y)) homing = true
        }
        if (homing && !p.dead) {
            collides = false
            useGravity = false
            if (d > 0.5f) {
                val sp = MathUtils.clamp(d * 3.2f, 260f, 1500f)
                val k = if (d < 48f) 1f else min(1f, dt * 7f)   // steer straight in at close range: no orbiting
                vx += (dx / d * sp - vx) * k
                vy += (dy / d * sp - vy) * k
            }
            x += vx * dt; y += vy * dt
            if (kind != Kind.POTION && MathUtils.randomBoolean(if (kind == Kind.ITEM) 0.5f else 0.12f))
                world.particles.spawn(x, cy, 0f, 0f, 0.35f, 1.5f, if (kind == Kind.ITEM) item!!.rarity.color else Pal.spark, 0f, true)
        } else if (altar) {
            y += kotlin.math.sin(t * 2.5f) * 0.15f       // floats above the shrine
        } else {
            homing = false
            collides = true
            useGravity = true
            val wasAir = !onGround
            val pvy = vy
            world.move(this, dt)
            if (onGround && wasAir && pvy < -60f && bounced < 2) { vy = -pvy * 0.4f; bounced++ }
            if (onGround) vx *= 0.85f
        }
        val touching = abs(dx) < 12f && abs(dy) < 20f
        if (!touching) warned = false
        if (t > 0.4f && !p.dead && touching) {
            world.collect(this)
            if (!dead && homing) {
                // the bag filled up on the way: drop it at the hero's feet until there is room again
                homing = false; altar = false
                vx = MathUtils.random(-40f, 40f); vy = 120f; bounced = 0; rest = 1.5f
            }
        }
        if (t > 60f && kind == Kind.GOLD && !homing) dead = true
    }
}

class Chest(val world: World, x: Float, y: Float, val golden: Boolean) : Body(x, y, 18f, 14f), Damageable {
    override val hitId = 900000 + (x.toInt() * 31 + y.toInt())
    var opened = false
    var t = 0f
    override val alive get() = !opened

    fun update(dt: Float) {
        if (opened) t += dt
        if (!opened && world.player.overlaps(this)) open()
        if (!opened && MathUtils.randomBoolean(if (golden) 0.12f else 0.05f)) world.particles.spawn(x + MathUtils.random(-8f, 8f), y + MathUtils.random(4f, 14f), 0f, 12f, 0.7f, 1.5f, Pal.gold, 0f, true)
    }

    fun open() {
        if (opened) return
        opened = true
        t = 0f
        Audio.play("chest")
        world.addShake(0.15f)
        world.particles.burst(x, y + 12f, 24, Pal.gold, 140f, 0.8f, 2.5f, 200f, true)
        val n = if (golden) MathUtils.random(2, 3) else MathUtils.random(1, 2)
        val minR = if (golden) Rarity.RARE else Rarity.COMMON
        repeat(n) { world.dropItem(x, y + 14f, ItemGen.rollRarity(world.stats.magic, minR, if (golden) 0.8f else 0.3f)) }
        world.dropGold(x, y + 14f, ((if (golden) 40 else 15) * (1f + 0.35f * (world.stage - 1)) * (1f + world.stats.gold / 100f)).toInt())
        if (MathUtils.randomBoolean(0.35f)) world.pickups.add(Pickup(world, Pickup.Kind.POTION, x, y + 14f))
    }

    override fun takeHit(dmg: Float, knock: Float, fromX: Float) = open()
    override fun hitX(fromX: Float) = x
    override fun hitY() = y + 8f
    override fun bloodColor() = Pal.gold

    fun frame(): Frame {
        val frames = Assets.anim(if (golden) "chest_gold" else "chest")
        return if (!opened) frames[0] else frames[min(frames.size - 1, (t * 14f).toInt() + 1)]
    }
}

class Portal(x: Float, y: Float, val active: Boolean) : Body(x, y, 20f, 40f) {
    var t = 0f
}

/** Telegraphed area attack (boss roots, slams). Shows a warning, then becomes dangerous. */
class Hazard(val world: World, val kind: String, x: Float, y: Float, w: Float, h: Float, val delay: Float, val active: Float, val dmg: Float) : Body(x, y, w, h) {
    var t = 0f
    var dead = false
    private var hit = false

    fun update(dt: Float) {
        t += dt
        if (t < delay) {
            if (kind == "blast") {
                if (MathUtils.randomBoolean(0.6f)) world.particles.spawn(x + MathUtils.random(-6f, 6f), y + MathUtils.random(4f, 14f), MathUtils.random(-40f, 40f), MathUtils.random(10f, 60f), 0.3f, 2f, Pal.ember, 0f, true)
            } else if (MathUtils.randomBoolean(0.5f)) world.particles.spawn(x + MathUtils.random(-w / 2, w / 2), y + 1f, 0f, MathUtils.random(20f, 50f), 0.4f, 2f,
                if (kind == "root") Pal.dust else Pal.red, 80f, kind != "root")
        } else if (t < delay + active) {
            if (t - dt < delay) {
                if (kind == "blast") world.explosionFx(x, y + h / 2, 1f)
                else {
                    world.addShake(0.15f)
                    world.particles.burst(x, y + 4f, 10, Pal.dust, 120f, 0.5f, 3f, 300f, spread = 120f)
                }
                if (kind == "root") Audio.play("boss_slam", 0.35f, pitch = 1.5f, minGapMs = 60)
            }
            val p = world.player
            if (!hit && !p.invulnerable && overlaps(p)) { hit = true; world.hurtPlayer(dmg, x, 120f); p.vy = 280f }
        } else dead = true
    }

    val rise get() = ((t - delay) / 0.08f).coerceIn(0f, 1f) * (1f - ((t - delay - active + 0.15f) / 0.15f).coerceIn(0f, 1f))
}
