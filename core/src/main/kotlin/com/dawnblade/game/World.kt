package com.dawnblade.game

import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.math.MathUtils
import com.badlogic.gdx.math.Rectangle
import kotlin.math.abs
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

const val GRAVITY = 950f
const val MAX_FALL = 460f

/** Axis-aligned body; x = centre, y = bottom (feet). */
open class Body(var x: Float, var y: Float, var w: Float, var h: Float) {
    var vx = 0f
    var vy = 0f
    var onGround = false
    var hitWallX = false
    var gravScale = 1f
    var useGravity = true
    var collides = true
    var dropThrough = false
    var maxFall = MAX_FALL
    var facing = 1
    val left get() = x - w / 2
    val right get() = x + w / 2
    val top get() = y + h
    val cy get() = y + h / 2

    fun overlaps(o: Body) = left < o.right && right > o.left && y < o.top && top > o.y
    fun overlaps(r: Rectangle) = left < r.x + r.width && right > r.x && y < r.y + r.height && top > r.y
}

class Controls {
    var moveX = 0f
    var down = false
    var jump = false        // pressed this frame
    var jumpHeld = false
    var attack = false
    var attackHeld = false
    var dash = false
    var special = false
    var potion = false

    fun clearEdges() {
        jump = false; attack = false; dash = false; special = false; potion = false
    }
}

interface WorldEvents {
    fun onLevelComplete()
    fun onPlayerDied()
    fun onLevelUp()
    fun onBossStart(name: String)
    fun onBossDefeated()
    fun onMessage(text: String, color: Color = Color.WHITE)
}

class World(val data: PlayerData, val stage: Int, val events: WorldEvents) {
    val level = LevelGen.generate(stage)
    var stats = data.stats()
    val player = Player(this, level.startX, level.startY)
    val enemies = ArrayList<Enemy>()
    val spawnQueue = ArrayList<Enemy>()
    var boss: Boss? = null
    val projectiles = ArrayList<Projectile>()
    val pickups = ArrayList<Pickup>()
    val chests = ArrayList<Chest>()
    val hazards = ArrayList<Hazard>()
    val fx = ArrayList<FxAnim>()
    val fxFront = ArrayList<FxAnim>()
    val particles = Particles(2400)
    val texts = ArrayList<FloatText>()
    private var goldText: FloatText? = null
    private var goldSum = 0
    var portal: Portal? = null
    val loop = (stage - 1) / 15
    val hpScale = (1f + 0.32f * (stage - 1)) * (1f + 0.25f * loop)
    val dmgScale = (1f + 0.2f * (stage - 1)) * (1f + 0.2f * loop)

    var camX = 0f
    var camY = 0f
    var viewW = 320f
    var viewH = 180f
    var shake = 0f
    var hitstop = 0f
    var time = 0f
    var bossStarted = false
    var arenaLocked = false
    var completed = false
    var kills = 0
    // kill streak / combo
    var streak = 0
    var streakT = 0f
    var bestStreak = 0
    var streakPop = 0f
    private val recentKills = ArrayList<Float>()
    var slowT = 0f
    var flash = 0f
    var flashColor = Color(1f, 1f, 1f, 1f)
    var goldEarned = 0
    var itemsFound = 0
    private var regenAcc = 0f

    init {
        for (s in level.spawns) {
            when {
                s.kind.startsWith("chest") -> chests.add(Chest(this, s.x, s.y, s.kind == "chest_gold"))
                s.kind.startsWith("boss_") -> boss = Boss(this, s.kind.removePrefix("boss_"), s.x, s.y)
                s.kind == "altar" -> pickups.add(Pickup(this, Pickup.Kind.ITEM, s.x, s.y + 18f, item = ItemGen.shrineWeapon(stage + loop * 3, data)).apply { vx = 0f; vy = 0f; altar = true })
                s.kind.startsWith("elite:") -> EnemyType.byKey(s.kind.removePrefix("elite:"))?.let { enemies.add(Enemy(this, it, s.x, s.y, elite = true)) }
                else -> EnemyType.byKey(s.kind)?.let { enemies.add(Enemy(this, it, s.x, s.y)) }
            }
        }
        if (!level.isBoss) portal = Portal(level.portalX, level.portalY, true)
        player.hp = stats.maxHp
        camX = player.x
        camY = player.y + 30f
    }

    // ------------------------------------------------------------------ physics
    fun move(b: Body, dt: Float) {
        if (b.useGravity) b.vy = max(b.vy - GRAVITY * b.gravScale * dt, -b.maxFall)
        b.hitWallX = false
        // X axis (sub-stepped for fast movers)
        val dx = b.vx * dt
        val steps = max(1, (abs(dx) / 6f).toInt() + 1)
        for (i in 0 until steps) {
            b.x += dx / steps
            if (b.collides) collideX(b, dx)
        }
        val prevBottom = b.y
        val dy = b.vy * dt
        val stepsY = max(1, (abs(dy) / 6f).toInt() + 1)
        b.onGround = false
        for (i in 0 until stepsY) {
            val pb = b.y
            b.y += dy / stepsY
            if (b.collides) collideY(b, pb)
        }
        if (b.collides && !b.onGround && b.vy <= 0f) {
            // ground probe so standing bodies stay grounded
            if (solidAt(b.left + 1, b.y - 0.5f) || solidAt(b.right - 1, b.y - 0.5f) || platAt(b.left + 1, b.y - 0.5f, prevBottom, b) || platAt(b.right - 1, b.y - 0.5f, prevBottom, b)) {
                if (abs(b.y - (floor(b.y / Tile.SIZE) * Tile.SIZE)) < 0.6f) b.onGround = true
            }
        }
        // invisible ceiling above the level: no escaping by wall-jumping off the map edges
        val ceil = level.pixelH - 2f
        if (b.top > ceil) { b.y = ceil - b.h; if (b.vy > 0f) b.vy = 0f }
        // keep inside level horizontally
        if (b.left < 0f) { b.x = b.w / 2; b.vx = max(0f, b.vx); b.hitWallX = true }
        if (b.right > level.pixelW) { b.x = level.pixelW - b.w / 2; b.vx = min(0f, b.vx); b.hitWallX = true }
    }

    private fun collideX(b: Body, dx: Float) {
        val y0 = ((b.y + 1f) / Tile.SIZE).toInt()
        val y1 = ((b.top - 1f) / Tile.SIZE).toInt()
        if (dx > 0) {
            val tx = (b.right / Tile.SIZE).toInt()
            for (ty in y0..y1) if (level.solid(tx, ty)) {
                b.x = tx * Tile.SIZE - b.w / 2 - 0.01f; b.vx = 0f; b.hitWallX = true; return
            }
        } else if (dx < 0) {
            val tx = floor(b.left / Tile.SIZE).toInt()
            for (ty in y0..y1) if (level.solid(tx, ty)) {
                b.x = (tx + 1) * Tile.SIZE + b.w / 2 + 0.01f; b.vx = 0f; b.hitWallX = true; return
            }
        }
    }

    private fun collideY(b: Body, prevBottom: Float) {
        val x0 = floor((b.left + 1f) / Tile.SIZE).toInt()
        val x1 = floor((b.right - 1f) / Tile.SIZE).toInt()
        if (b.vy <= 0f) {
            val ty = floor(b.y / Tile.SIZE).toInt()
            val tileTop = (ty + 1) * Tile.SIZE
            for (tx in x0..x1) {
                val t = level.get(tx, ty)
                if (t == Tile.SOLID || (t == Tile.PLAT && !b.dropThrough && prevBottom >= tileTop - 0.5f)) {
                    b.y = tileTop; b.vy = 0f; b.onGround = true; return
                }
            }
        } else {
            val ty = floor(b.top / Tile.SIZE).toInt()
            for (tx in x0..x1) if (level.solid(tx, ty)) {
                b.y = ty * Tile.SIZE - b.h - 0.01f; b.vy = 0f; return
            }
        }
    }

    fun solidAt(px: Float, py: Float) = level.solid(floor(px / Tile.SIZE).toInt(), floor(py / Tile.SIZE).toInt())
    private fun platAt(px: Float, py: Float, prevBottom: Float, b: Body): Boolean {
        val ty = floor(py / Tile.SIZE).toInt()
        return !b.dropThrough && level.get(floor(px / Tile.SIZE).toInt(), ty) == Tile.PLAT && prevBottom >= (ty + 1) * Tile.SIZE - 0.5f
    }

    fun standable(px: Float, py: Float): Boolean {
        val t = level.get(floor(px / Tile.SIZE).toInt(), floor(py / Tile.SIZE).toInt())
        return t == Tile.SOLID || t == Tile.PLAT
    }

    fun spikeAt(b: Body): Boolean {
        val x0 = floor((b.left + 2) / Tile.SIZE).toInt()
        val x1 = floor((b.right - 2) / Tile.SIZE).toInt()
        val y0 = floor((b.y + 1) / Tile.SIZE).toInt()
        val y1 = floor((b.y + 8) / Tile.SIZE).toInt()
        for (tx in x0..x1) for (ty in y0..y1) if (level.get(tx, ty) == Tile.SPIKE) return true
        return false
    }

    /** Line of sight between two points using tile sampling. */
    fun los(x0: Float, y0: Float, x1: Float, y1: Float): Boolean {
        val d = max(abs(x1 - x0), abs(y1 - y0))
        val n = (d / 8f).toInt() + 1
        for (i in 1 until n) {
            val t = i / n.toFloat()
            if (solidAt(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)) return false
        }
        return true
    }

    // ------------------------------------------------------------------ update
    fun update(dt0: Float, c: Controls) {
        time += dt0
        // juice timers run in real time
        shake = max(0f, shake - dt0 * 2.2f)
        particles.update(dt0)
        texts.removeAll { it.update(dt0); it.done }
        streakT -= dt0
        if (streakT <= 0f && streak > 0) { bestStreak = max(bestStreak, streak); streak = 0 }
        streakPop = max(0f, streakPop - dt0 * 4f)
        flash = max(0f, flash - dt0 * 3f)
        if (hitstop > 0f) {
            hitstop -= dt0
            return
        }
        slowT = max(0f, slowT - dt0)
        val dt = if (slowT > 0f) dt0 * 0.35f else dt0
        player.update(dt, c)
        regenAcc += dt
        if (regenAcc >= 0.5f) {
            if (stats.regen > 0f && !player.dead) player.heal(stats.regen * regenAcc, show = false)
            regenAcc = 0f
        }
        enemies.forEach { it.update(dt) }
        enemies.removeAll { it.removed }
        if (spawnQueue.isNotEmpty()) { enemies.addAll(spawnQueue); spawnQueue.clear() }
        boss?.let { b ->
            if (!bossStarted && player.onGround && player.x > level.arenaX0 * Tile.SIZE && player.x < (level.arenaX1 + 1) * Tile.SIZE &&
                player.y < level.arenaTop * Tile.SIZE - 30f && player.y >= level.arenaFloor * Tile.SIZE - 4f) startBoss()
            if (bossStarted) b.update(dt)
        }
        projectiles.forEach { it.update(dt) }
        projectiles.removeAll { it.dead }
        hazards.forEach { it.update(dt) }
        hazards.removeAll { it.dead }
        pickups.forEach { it.update(dt) }
        pickups.removeAll { it.dead }
        chests.forEach { it.update(dt) }
        portal?.let { p ->
            p.t += dt
            if (p.active && !completed && !player.dead && p.overlaps(player)) {
                completed = true
                Audio.play("portal")
                particles.burst(p.x, p.y + 24f, 40, Pal.cyan, 160f, 0.9f, 3f, 0f, true)
                events.onLevelComplete()
            }
            if (p.active && MathUtils.randomBoolean(0.3f)) particles.spawn(p.x + MathUtils.random(-12f, 12f), p.y + MathUtils.random(4f, 44f), 0f, 25f, 0.8f, 2f, Pal.cyan, 0f, true)
        }
        fx.removeAll { it.update(dt); it.done }
        fxFront.removeAll { it.update(dt); it.done }
        ambientParticles(dt)
        updateCamera(dt)
        trackRooms()
    }

    /** Minimap bookkeeping: rooms the hero entered, and the doorways seen from them. */
    var currentRoom: Room? = null
    private fun trackRooms() {
        val rm = level.roomAt(player.x, player.cy) ?: return
        currentRoom = rm
        if (rm.visited) return
        rm.visited = true
        rm.seen = true
        if (rm.type == RoomType.ARENA) level.rooms.forEach { if (it.type == RoomType.ARENA) { it.visited = true; it.seen = true } }
        for (n in level.neighbors(rm)) n.seen = true
    }

    private fun ambientParticles(dt: Float) {
        val l = camX - viewW / 2
        val t = camY + viewH / 2
        when (level.biome) {
            Biome.FOREST -> {
                if (MathUtils.random() < 6f * dt) particles.spawn(l + MathUtils.random(viewW + 60f), t + 4f, MathUtils.random(-30f, -8f), MathUtils.random(-25f, -10f), 6f, 2.5f,
                    if (MathUtils.randomBoolean()) Pal.leaf else Color.valueOf("c8e060"), 4f, false, 0f)
                if (MathUtils.random() < 3f * dt) particles.spawn(l + MathUtils.random(viewW), camY + MathUtils.random(-viewH / 2, viewH / 2), MathUtils.random(-10f, 10f), MathUtils.random(-4f, 10f), 3f, 2f, Color.valueOf("e8ff9a"), 0f, true)
            }
            Biome.CAVE -> {
                if (MathUtils.random() < 5f * dt) particles.spawn(l + MathUtils.random(viewW), t, 0f, -20f, 1.4f, 1.5f, Pal.crystal, 380f, true)
                if (MathUtils.random() < 4f * dt) particles.spawn(l + MathUtils.random(viewW), camY + MathUtils.random(-viewH / 2, viewH / 2), 0f, MathUtils.random(4f, 10f), 4f, 2f, Pal.crystal, 0f, true)
            }
            Biome.CASTLE -> {
                if (MathUtils.random() < 6f * dt) particles.spawn(l + MathUtils.random(viewW), camY - viewH / 2, MathUtils.random(-10f, 10f), MathUtils.random(15f, 40f), 4f, 2f, Pal.ember, -3f, true)
                if (MathUtils.random() < 4f * dt) particles.spawn(l + MathUtils.random(viewW + 40f), t, MathUtils.random(-20f, -5f), MathUtils.random(-15f, -5f), 6f, 1.5f, Color.valueOf("8a8496"), 2f, false)
            }
        }
    }

    private var lookAhead = 0f
    private var lookDown = 0f
    private fun updateCamera(dt: Float) {
        lookAhead += (player.facing * 28f + player.vx * 0.28f - lookAhead) * min(1f, dt * 3f)
        val lookX = lookAhead
        val tx = player.x + lookX
        // look further down while falling through shafts
        lookDown += ((if (player.vy < -220f && !player.onGround) -56f else 0f) - lookDown) * min(1f, dt * 3f)
        val ty = player.y + 24f + lookDown
        camX += (tx - camX) * min(1f, dt * 6f)
        camY += (ty - camY) * min(1f, dt * (if (player.vy < -300f) 8f else 4.5f))
        val halfW = viewW / 2
        val halfH = viewH / 2
        if (arenaLocked) {
            val ax0 = level.arenaX0 * Tile.SIZE
            val ax1 = (level.arenaX1 + 1) * Tile.SIZE
            camX = if (ax1 - ax0 > viewW) camX.coerceIn(ax0 + halfW - 8f, ax1 - halfW + 8f) else (ax0 + ax1) / 2
            val ay0 = (level.arenaFloor - 1) * Tile.SIZE
            val ay1 = (level.arenaTop + 1) * Tile.SIZE
            camY = if (ay1 - ay0 > viewH) camY.coerceIn(ay0 + halfH, ay1 - halfH) else (ay0 + ay1) / 2
        }
        camX = camX.coerceIn(halfW, max(halfW, level.pixelW - halfW))
        camY = camY.coerceIn(halfH, max(halfH, level.pixelH - halfH))
    }

    fun startBoss() {
        val b = boss ?: return
        bossStarted = true
        arenaLocked = true
        for (idx in level.seal) {
            level.tiles[idx] = Tile.SOLID
            val tx = idx % level.w
            val ty = idx / level.w
            if (MathUtils.randomBoolean(0.5f)) particles.burst(tx * Tile.SIZE + 8f, ty * Tile.SIZE, 6, Pal.dust, 90f, 0.7f, 3f, 300f)
        }
        addShake(0.6f)
        b.roar()
        events.onBossStart(b.title)
    }

    // ------------------------------------------------------------------ combat
    fun explosionFx(x: Float, y: Float, scale: Float) {
        fx.add(FxAnim("fx_explosion", x, y, 14f, scale = scale * 1.3f))
        particles.burst(x, y, 24, Pal.ember, 200f, 0.6f, 3f, 200f, true)
        particles.burst(x, y, 14, Pal.dark, 120f, 0.8f, 4f, -30f)
        Audio.play("explosion", 0.8f)
        addShake(0.35f * scale)
        flash = max(flash, 0.12f); flashColor.set(1f, 0.6f, 0.3f, 1f)
    }

    fun addShake(v: Float) {
        if (Settings.shake) shake = min(1f, shake + v)
    }

    fun damageNumber(x: Float, y: Float, v: Float, crit: Boolean, color: Color? = null) {
        texts.add(FloatText(if (crit) "${v.roundToInt()}!" else v.roundToInt().toString(), x, y, color ?: if (crit) Pal.crit else Pal.dmg, crit))
    }

    /** Player deals damage; returns final damage. */
    fun hitEnemy(target: Damageable, base: Float, knock: Float, fromX: Float, heavy: Boolean = false, canCrit: Boolean = true,
                 critBonus: Float = 0f, quiet: Boolean = false): Float {
        val crit = canCrit && MathUtils.random(100f) < stats.crit + critBonus
        var dmg = base * (if (crit) stats.critDmg / 100f else 1f) * MathUtils.random(0.95f, 1.05f)
        val blocked = target.isBlocking(fromX)
        if (blocked) dmg *= 0.15f
        dmg = max(1f, dmg)
        target.takeHit(dmg, knock * (if (blocked) 0.3f else 1f), fromX)
        val hx = target.hitX(fromX)
        val hy = target.hitY()
        if (blocked) {
            Audio.play("block")
            particles.burst(hx, hy, 10, Pal.spark, 140f, 0.25f, 2f, 300f, true)
            fx.add(FxAnim("fx_hit", hx, hy, 24f, scale = 0.8f, additive = true))
            damageNumber(hx, hy + 10, dmg, false, Color.LIGHT_GRAY)
        } else {
            Audio.play(if (crit) "crit" else "hit", if (crit) 1f else if (quiet) 0.55f else 0.9f, minGapMs = if (quiet) 70 else 35)
            damageNumber(hx, hy + 10, dmg, crit)
            particles.burst(hx, hy, if (crit) 16 else if (quiet) 4 else 8, target.bloodColor(), if (crit) 170f else 120f, 0.5f, 2.5f, 450f)
            particles.burst(hx, hy, if (crit) 10 else if (quiet) 3 else 5, Pal.spark, 160f, 0.2f, 1.5f, 0f, true)
            if (!quiet || crit) fx.add(FxAnim("fx_hit", hx, hy, 24f, scale = if (crit) 1.3f else 1f, rot = MathUtils.random(360f)))
            if (!quiet) hitstop = max(hitstop, if (crit) 0.075f else if (heavy) 0.06f else 0.035f)
            if (crit && !quiet) { flash = max(flash, 0.12f); flashColor.set(1f, 0.95f, 0.8f, 1f) }
            addShake(if (quiet) (if (crit) 0.1f else 0.03f) else if (crit) 0.28f else if (heavy) 0.22f else 0.12f)
            if (stats.lifesteal > 0f) player.heal(dmg * stats.lifesteal / 100f, show = false)
        }
        return dmg
    }

    fun hurtPlayer(raw: Float, fromX: Float, knock: Float = 160f) {
        val p = player
        if (p.invulnerable || p.dead || completed) return
        val dmg = max(1f, raw * dmgScale * (1f - stats.damageReduction(stage)) * MathUtils.random(0.9f, 1.1f))
        p.hurt(dmg, fromX, knock)
        texts.add(FloatText(dmg.roundToInt().toString(), p.x, p.top + 4f, Pal.hurt, false))
        particles.burst(p.x, p.cy, 10, Pal.blood, 130f, 0.5f, 2.5f)
        hitstop = max(hitstop, 0.06f)
        addShake(0.35f)
    }

    fun enemyKilled(e: Damageable, x: Float, y: Float, xp: Int, goldBase: Int, dropChance: Float, minRarity: Rarity = Rarity.COMMON, items: Int = 1) {
        kills++
        // gibs: chunky debris that tumbles away
        val gc = e.bloodColor()
        repeat(10) {
            val a = MathUtils.random(20f, 160f) * MathUtils.degreesToRadians
            val sp = MathUtils.random(90f, 230f)
            particles.spawn(x, y, MathUtils.cos(a) * sp, MathUtils.sin(a) * sp, MathUtils.random(0.6f, 1.1f), MathUtils.random(2.5f, 4.5f),
                if (it % 3 == 0) Pal.dark else gc, 620f)
        }
        fx.add(FxAnim("fx_ring", x, y, 20f, scale = 0.45f, color = Color(gc.r, gc.g, gc.b, 0.6f), additive = true))
        // kill streak
        streak++
        streakT = 2.6f
        streakPop = 1f
        recentKills.add(time)
        recentKills.removeAll { time - it > 0.45f }
        if (recentKills.size >= 3) {
            slowT = 0.22f
            addShake(0.25f)
            texts.add(FloatText(if (recentKills.size >= 5) "МЯСОРУБКА!" else "МУЛЬТИ-УБИЙСТВО!", player.x, player.top + 16f, Pal.crit, true, 1.2f))
            recentKills.clear()
        }
        if (streak % 10 == 0) {
            val bonus = ((10 + streak) * (1f + 0.3f * (stage - 1))).roundToInt()
            dropGold(player.x, player.top, bonus)
            Audio.play("levelup", 0.6f, pitch = 1.3f)
            texts.add(FloatText("СЕРИЯ ×$streak  +$bonus", player.x, player.top + 26f, Pal.gold, true, 1.4f))
            flash = 0.25f; flashColor.set(1f, 0.85f, 0.4f, 1f)
            player.heal(stats.maxHp * 0.05f)
        }
        val xpGain = (xp * (1f + 0.25f * (stage - 1))).roundToInt()
        texts.add(FloatText("+$xpGain XP", x, y + 20f, Pal.xp, false, 1.1f))
        val ups = data.addXp(xpGain)
        if (ups > 0) {
            Audio.play("levelup")
            fx.add(FxAnim("fx_ring", player.x, player.cy, 10f, scale = 0.5f, color = Color(1f, 0.9f, 0.4f, 0.8f), additive = true, follow = player, oy = player.h / 2))
            particles.burst(player.x, player.cy, 40, Pal.gold, 180f, 1f, 3f, 100f, true)
            player.heal(stats.maxHp * 0.3f)
            events.onLevelUp()
        }
        val gold = (goldBase * MathUtils.random(0.8f, 1.3f) * (1f + 0.3f * (stage - 1)) * (1f + stats.gold / 100f)).roundToInt()
        dropGold(x, y + 8f, gold)
        var drops = 0
        repeat(items) { if (MathUtils.random() < dropChance) { dropItem(x, y + 10f, ItemGen.rollRarity(stats.magic, minRarity)); drops++ } }
        if (MathUtils.random() < 0.07f) pickups.add(Pickup(this, Pickup.Kind.POTION, x, y + 10f))
    }

    fun dropGold(x: Float, y: Float, amount: Int) {
        if (amount <= 0) return
        val coins = min(8, max(1, amount / 6))
        var left = amount
        for (i in 0 until coins) {
            val v = if (i == coins - 1) left else amount / coins
            left -= v
            pickups.add(Pickup(this, Pickup.Kind.GOLD, x, y, value = v))
        }
    }

    fun dropItem(x: Float, y: Float, rarity: Rarity, slot: Slot? = null) {
        val ilvl = stage + loop * 3
        val it = if (slot != null) ItemGen.generate(ilvl, rarity, slot) else ItemGen.generate(ilvl, rarity)
        pickups.add(Pickup(this, Pickup.Kind.ITEM, x, y, item = it))
        if (rarity == Rarity.LEGENDARY) {
            particles.burst(x, y, 30, rarity.color, 160f, 1f, 3f, 100f, true)
            addShake(0.2f)
        }
    }

    fun collect(p: Pickup) {
        when (p.kind) {
            Pickup.Kind.GOLD -> {
                data.gold += p.value
                goldEarned += p.value
                Audio.play("coin", 0.55f, 0.12f, minGapMs = 30)
                // coins stream in from the whole level: one running total over the hero's head
                val gt = goldText
                if (gt != null && !gt.done && gt.t < 0.45f) {
                    goldSum += p.value
                    gt.text = "+$goldSum"
                    gt.t = 0f; gt.vy = 40f; gt.x = player.x; gt.y = player.top + 8f
                } else {
                    goldSum = p.value
                    goldText = FloatText("+${p.value}", player.x, player.top + 8f, Pal.gold, false, 0.8f).also { texts.add(it) }
                }
            }
            Pickup.Kind.POTION -> {
                if (data.potions >= data.maxPotions()) {
                    player.heal(stats.maxHp * 0.2f)
                    Audio.play("heal")
                } else {
                    data.potions++
                    Audio.play("pickup")
                    texts.add(FloatText("+1 зелье", p.x, p.y + 10f, Pal.heal, false))
                }
            }
            Pickup.Kind.ITEM -> {
                val item = p.item!!
                if (data.inventory.size >= data.invCap) {
                    if (!p.warned) { events.onMessage("Сумка полна! Выбросьте или продайте хлам", Pal.hurt); Audio.play("error", 0.5f) }
                    p.warned = true
                    return
                }
                data.inventory.add(item)
                itemsFound++
                if (item.rarity == Rarity.LEGENDARY) {
                    Audio.play("pickup_legend")
                    addShake(0.3f)
                    particles.burst(p.x, p.y, 50, item.rarity.color, 200f, 1.2f, 3f, 0f, true)
                } else Audio.play("pickup", pitch = 1f + item.rarity.ordinal * 0.08f)
                events.onMessage(item.displayName, item.rarity.color)
            }
        }
        p.dead = true
    }

    fun usePotion() {
        if (data.potions <= 0 || player.dead) { Audio.play("error"); return }
        if (player.hp >= stats.maxHp - 0.5f) { events.onMessage("Здоровье уже полное"); return }
        data.potions--
        Audio.play("potion")
        player.heal(stats.maxHp * stats.potionHeal)
        particles.burst(player.x, player.cy, 24, Pal.heal, 80f, 0.8f, 2.5f, -60f, true)
    }

    fun refreshStats() {
        val ratio = player.hp / stats.maxHp
        stats = data.stats()
        player.hp = (ratio * stats.maxHp).coerceAtMost(stats.maxHp)
    }

    fun bossDefeated() {
        val p = Portal(level.portalX, level.portalY, true)
        portal = p
        particles.burst(p.x, p.y + 24f, 60, Pal.cyan, 200f, 1.2f, 3f, 0f, true)
        events.onBossDefeated()
    }
}

/** Something the player can hit. */
interface Damageable {
    fun takeHit(dmg: Float, knock: Float, fromX: Float)
    fun isBlocking(fromX: Float): Boolean = false
    fun hitX(fromX: Float): Float
    fun hitY(): Float
    fun bloodColor(): Color
    val alive: Boolean
    val hitId: Int
}
