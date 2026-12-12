package com.dawnblade.game

import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.random.Random

object Tile {
    const val EMPTY = 0
    const val SOLID = 1
    const val PLAT = 2
    const val SPIKE = 3
    const val SIZE = 16f
}

enum class Biome(val key: String, val title: String) {
    FOREST("forest", "Шепчущий лес"), CAVE("cave", "Кристальные пещеры"), CASTLE("castle", "Замок Моргрима");

    companion object {
        fun of(stage: Int) = values()[((stage - 1) / 5) % 3]
    }
}

class Deco(val name: String, val x: Float, val y: Float, val front: Boolean = false, val hanging: Boolean = false)
class Spawn(val kind: String, val x: Float, val y: Float)

class LevelData(val stage: Int, val w: Int, val h: Int) {
    val biome = Biome.of(stage)
    val isBoss = stage % 5 == 0
    val tiles = IntArray(w * h)
    val decos = ArrayList<Deco>()
    val spawns = ArrayList<Spawn>()
    var startX = 48f
    var startY = 100f
    var portalX = 0f
    var portalY = 0f
    var arenaX0 = 0       // boss arena tile range
    var arenaX1 = 0
    var arenaFloor = 0
    val title get() = if (isBoss) "${biome.title}: логово босса" else "${biome.title} — ${(stage - 1) % 5 + 1}"
    val loop get() = (stage - 1) / 15  // new-game-plus cycle

    fun get(tx: Int, ty: Int): Int = if (tx < 0 || tx >= w) Tile.SOLID else if (ty < 0) Tile.SOLID else if (ty >= h) Tile.EMPTY else tiles[ty * w + tx]
    fun set(tx: Int, ty: Int, v: Int) {
        if (tx in 0 until w && ty in 0 until h) tiles[ty * w + tx] = v
    }

    fun solid(tx: Int, ty: Int) = get(tx, ty) == Tile.SOLID
    val pixelW get() = w * Tile.SIZE
    val pixelH get() = h * Tile.SIZE
}

object LevelGen {
    private const val H = 22

    fun generate(stage: Int): LevelData {
        val rnd = Random(stage * 7919 + 1337)
        val biome = Biome.of(stage)
        val isBoss = stage % 5 == 0
        val mainLen = if (isBoss) 120 + (stage % 15) * 2 else min(330, 215 + stage * 7)
        val arenaLen = 34
        val w = mainLen + (if (isBoss) arenaLen + 4 else 16)
        val lv = LevelData(stage, w, H)
        val ground = IntArray(w) { 4 }
        val ceiling = IntArray(w) { H }        // first solid row from top (H = none)
        val pits = BooleanArray(w)
        val plats = ArrayList<Triple<Int, Int, Int>>()   // x, y, len
        val spikes = ArrayList<Pair<Int, Int>>()
        val enemyPool = pool(biome, stage)
        val inLoop = (stage - 1) / 15
        val difficulty = ((stage - 1) % 15) + inLoop * 4

        var x = 0
        var gh = 4
        fun flat(len: Int) {
            for (i in 0 until len) if (x < w) { ground[x] = gh; x++ }
        }

        fun enemy(at: Int, air: Boolean = false, kind: String? = null) {
            if (at < 22 || at >= mainLen - 6) return
            val lead = kind ?: enemyPool.random(rnd)
            val leadFlyer = lead.startsWith("bat") || lead == "ghost"
            // enemies come in packs: mostly the same kind plus the odd extra
            val n = if (leadFlyer) rnd.nextInt(2, 5) else rnd.nextInt(3, 7) + difficulty / 5
            val baseG = ground[at.coerceIn(0, w - 1)]
            for (i in 0 until n) {
                val k = if (i == 0 || rnd.nextFloat() < 0.65f) lead else enemyPool.random(rnd)
                val flyer = k.startsWith("bat") || k == "ghost"
                var col = at + rnd.nextInt(-4, 5)
                col = col.coerceIn(22, min(x - 1, mainLen - 7))
                if (pits[col] || abs(ground[col] - baseG) > 1) col = at.coerceIn(0, w - 1)
                val gy = ground[col]
                val y = (gy + if (flyer || air) rnd.nextInt(3, 7) else 0) * Tile.SIZE
                lv.spawns.add(Spawn(k, col * Tile.SIZE + rnd.nextInt(2, 14), y))
            }
        }

        flat(14)
        var chests = 0
        val density = 0.75f + difficulty * 0.03f
        while (x < mainLen - 14) {
            val r = rnd.nextInt(100)
            val start = x
            when {
                r < 18 -> { // flat stretch with enemies
                    val len = rnd.nextInt(6, 11)
                    flat(len)
                    if (rnd.nextFloat() < density) enemy(start + len / 2)
                    if (rnd.nextFloat() < density * 0.5f) enemy(start + len - 2)
                }
                r < 34 -> { // height step
                    val d = rnd.nextInt(-3, 4).let { if (it == 0) 2 else it }
                    gh = (gh + d).coerceIn(2, 10)
                    val len = rnd.nextInt(5, 9)
                    flat(len)
                    if (rnd.nextFloat() < density) enemy(start + len / 2)
                }
                r < 50 -> { // pit with spikes
                    val pw = rnd.nextInt(2, if (difficulty > 4) 6 else 5)
                    for (i in 0 until pw) if (x < w) { ground[x] = 1; pits[x] = true; x++ }
                    if (pw >= 4) plats.add(Triple(start + pw / 2 - 1, gh + 2, 2))
                    gh = (gh + rnd.nextInt(-1, 2)).coerceIn(2, 10)
                    flat(rnd.nextInt(3, 6))
                }
                r < 64 -> { // floating platforms, maybe a chest on top
                    val len = rnd.nextInt(11, 16)
                    flat(len)
                    var px = start + 1
                    var py = gh + 3
                    val n = rnd.nextInt(2, 4)
                    for (i in 0 until n) {
                        val pl = rnd.nextInt(3, 5)
                        if (px + pl >= x) break
                        plats.add(Triple(px, min(py, H - 6), pl))
                        if (i == n - 1 && rnd.nextFloat() < 0.55f && chests < 4) {
                            lv.spawns.add(Spawn(if (rnd.nextFloat() < 0.12f + difficulty * 0.01f) "chest_gold" else "chest", (px + pl / 2) * Tile.SIZE + 8f, (min(py, H - 6) + 1) * Tile.SIZE))
                            chests++
                        } else if (rnd.nextFloat() < density * 0.4f) {
                            lv.spawns.add(Spawn("archer", (px + 1) * Tile.SIZE + 8f, (min(py, H - 6) + 1) * Tile.SIZE))
                        }
                        px += pl + rnd.nextInt(1, 3)
                        py += rnd.nextInt(-1, 3)
                    }
                    if (rnd.nextFloat() < density) enemy(start + len / 2)
                }
                r < 74 -> { // raised wall to hop over
                    flat(2)
                    val bump = gh + rnd.nextInt(2, 4)
                    val bw = rnd.nextInt(2, 4)
                    for (i in 0 until bw) if (x < w) { ground[x] = min(bump, 12); x++ }
                    flat(rnd.nextInt(3, 6))
                    if (rnd.nextFloat() < density * 0.6f) enemy(x - 2)
                }
                r < 84 -> { // ambush arena
                    val len = rnd.nextInt(13, 17)
                    flat(len)
                    val n = 2 + (difficulty / 5) + rnd.nextInt(0, 2)
                    for (i in 0 until n) enemy(start + 3 + i * (len - 4) / max(1, n))
                    if (chests < 4 && rnd.nextFloat() < 0.3f) {
                        lv.spawns.add(Spawn("chest", (start + len - 2) * Tile.SIZE + 8f, gh * Tile.SIZE)); chests++
                    }
                }
                r < 92 -> { // ground spikes
                    val len = rnd.nextInt(7, 10)
                    flat(len)
                    val sw = rnd.nextInt(2, 4)
                    for (i in 0 until sw) spikes.add(start + 2 + i to gh)
                }
                else -> { // high ledge reached via a platform
                    flat(3)
                    plats.add(Triple(x - 2, gh + 3, 3))
                    gh = (gh + 4).coerceAtMost(11)
                    flat(rnd.nextInt(6, 10))
                    if (rnd.nextFloat() < density) enemy(x - 3)
                    gh = (gh - rnd.nextInt(2, 5)).coerceAtLeast(2)
                }
            }
        }
        // guarantee at least 2 chests
        while (chests < 2) {
            val cx = rnd.nextInt(30, mainLen - 20)
            if (!pits[cx]) { lv.spawns.add(Spawn("chest", cx * Tile.SIZE + 8f, ground[cx] * Tile.SIZE)); chests++ }
        }
        gh = gh.coerceIn(3, 6)
        if (!isBoss) {
            while (x < w) { ground[x] = gh; x++ }
            lv.portalX = (mainLen + 6) * Tile.SIZE
            lv.portalY = gh * Tile.SIZE
        } else {
            flat(4)
            gh = 3
            lv.arenaX0 = x
            lv.arenaFloor = gh
            while (x < w) { ground[x] = gh; x++ }
            lv.arenaX1 = w - 2
            lv.portalX = (lv.arenaX0 + arenaLen / 2) * Tile.SIZE
            lv.portalY = gh * Tile.SIZE
            val bossKind = when (biome) { Biome.FOREST -> "boss_treant"; Biome.CAVE -> "boss_golem"; Biome.CASTLE -> "boss_lich" }
            lv.spawns.add(Spawn(bossKind, (lv.arenaX0 + arenaLen - 8) * Tile.SIZE, gh * Tile.SIZE))
        }
        // ceilings for indoor biomes
        if (biome != Biome.FOREST) {
            var c = 2
            for (i in 0 until w) {
                if (rnd.nextFloat() < 0.15f) c = (c + rnd.nextInt(-1, 2)).coerceIn(1, 4)
                val minGap = 9
                val top = H - c
                ceiling[i] = max(top, ground[i] + minGap).coerceAtMost(H)
            }
            if (isBoss) for (i in lv.arenaX0 until w) ceiling[i] = H - 1
        }
        // write tiles
        for (i in 0 until w) {
            for (y in 0 until ground[i]) lv.set(i, y, Tile.SOLID)
            if (pits[i]) lv.set(i, 1, Tile.SPIKE)
            for (y in ceiling[i] until H) lv.set(i, y, Tile.SOLID)
        }
        for ((sx, sy) in spikes) if (lv.get(sx, sy) == Tile.EMPTY && lv.solid(sx, sy - 1)) lv.set(sx, sy, Tile.SPIKE)
        for ((px, py, pl) in plats) for (i in 0 until pl) if (lv.get(px + i, py) == Tile.EMPTY) lv.set(px + i, py, Tile.PLAT)
        // boss arena walls
        if (isBoss) {
            for (y in 0 until H) lv.set(w - 1, y, Tile.SOLID)
            for (y in 0 until H) lv.set(w - 2, y, Tile.SOLID)
            // a couple of platforms in the arena for dodging
            for ((ax, ay) in listOf(lv.arenaX0 + 8 to 7, lv.arenaX0 + 22 to 7, lv.arenaX0 + 15 to 10)) for (i in 0 until 4) lv.set(ax + i, ay, Tile.PLAT)
        }
        lv.startX = 5 * Tile.SIZE
        lv.startY = ground[5] * Tile.SIZE
        decorate(lv, rnd, ground, ceiling, pits)
        return lv
    }

    private fun pool(b: Biome, stage: Int): List<String> {
        val s = (stage - 1) % 5
        return when (b) {
            Biome.FOREST -> listOf("slime_forest", "slime_forest", "goblin", "goblin", "bat_forest") + (if (s >= 1) listOf("archer") else emptyList()) +
                (if (s >= 2) listOf("goblin", "archer") else emptyList())
            Biome.CAVE -> listOf("slime_cave", "bat_cave", "bat_cave", "spider", "spider", "archer") + (if (s >= 2) listOf("knight") else emptyList())
            Biome.CASTLE -> listOf("knight", "mage", "ghost", "archer", "bat_castle", "slime_castle") + (if (s >= 2) listOf("mage", "knight", "ghost") else emptyList())
        }
    }

    private fun decorate(lv: LevelData, rnd: Random, ground: IntArray, ceiling: IntArray, pits: BooleanArray) {
        val b = lv.biome
        var lastTree = -10
        for (i in 1 until lv.w - 2) {
            if (pits[i]) continue
            val gy = ground[i]
            val px = i * Tile.SIZE + 8f
            val py = gy * Tile.SIZE
            if (lv.get(i, gy) != Tile.EMPTY) continue
            val r = rnd.nextFloat()
            when (b) {
                Biome.FOREST -> {
                    if (r < 0.09f && i - lastTree > 5) { lv.decos.add(Deco("deco_forest_tree${rnd.nextInt(2)}", px, py)); lastTree = i }
                    else if (r < 0.45f) lv.decos.add(Deco("deco_forest_grass${rnd.nextInt(3)}", px, py, front = rnd.nextBoolean()))
                    else if (r < 0.55f) lv.decos.add(Deco("deco_forest_flower${rnd.nextInt(3)}", px, py))
                    else if (r < 0.60f) lv.decos.add(Deco("deco_forest_bush", px, py))
                    else if (r < 0.63f) lv.decos.add(Deco("deco_forest_mushroom", px, py))
                    else if (r < 0.66f) lv.decos.add(Deco("deco_forest_rock", px, py))
                }
                Biome.CAVE -> {
                    if (r < 0.13f) lv.decos.add(Deco("deco_cave_crystal${rnd.nextInt(3)}", px, py, front = rnd.nextFloat() < 0.3f))
                    else if (r < 0.19f) lv.decos.add(Deco("deco_cave_mushroom", px, py))
                    else if (r < 0.25f) lv.decos.add(Deco("deco_cave_stalagmite", px, py))
                    else if (r < 0.29f) lv.decos.add(Deco("deco_cave_skulls", px, py))
                    if (ceiling[i] < lv.h && rnd.nextFloat() < 0.18f) lv.decos.add(Deco("deco_cave_stalactite", px, ceiling[i] * Tile.SIZE, hanging = true))
                }
                Biome.CASTLE -> {
                    if (r < 0.07f) lv.decos.add(Deco("deco_castle_torch", px, py + 40f))
                    else if (r < 0.12f) lv.decos.add(Deco("deco_castle_banner${rnd.nextInt(2)}", px, py + 40f))
                    else if (r < 0.16f) lv.decos.add(Deco("deco_castle_window", px, py + 48f))
                    else if (r < 0.20f) lv.decos.add(Deco("deco_castle_pillar", px, py))
                    else if (r < 0.24f) lv.decos.add(Deco("deco_castle_barrel", px, py))
                    if (ceiling[i] < lv.h && rnd.nextFloat() < 0.1f) lv.decos.add(Deco("deco_castle_chain", px, ceiling[i] * Tile.SIZE, hanging = true))
                }
            }
        }
    }
}
