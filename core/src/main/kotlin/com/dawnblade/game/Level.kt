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

enum class RoomType { START, PATH, CORRIDOR, EXIT, TREASURE, SHRINE, AMBUSH, ARENA }

/** One cell of the level grid. Rooms are carved out of solid rock and linked by side passages or vertical shafts. */
class Room(val c: Int, val r: Int) {
    var active = false
    var type = RoomType.PATH
    var onPath = false
    var openL = false
    var openR = false
    var shaftD = -1          // absolute tile x of the hole in this room's floor
    var shaftU = -1          // absolute tile x of the hole in this room's ceiling
    var arenaRight = false   // right half of the 2-cell boss arena
    var visited = false
    var seen = false
}

class LevelData(val stage: Int, val w: Int, val h: Int, val cols: Int, val rows: Int) {
    val biome = Biome.of(stage)
    val isBoss = stage % 5 == 0
    val tiles = IntArray(w * h) { Tile.SOLID }
    val back = BooleanArray(w * h)
    val decos = ArrayList<Deco>()
    val spawns = ArrayList<Spawn>()
    val rooms = Array(cols * rows) { Room(it % cols, it / cols) }
    var startX = 48f
    var startY = 100f
    var portalX = 0f
    var portalY = 0f
    var arenaX0 = 0       // boss arena, tiles (inclusive interior bounds)
    var arenaX1 = 0
    var arenaFloor = 0
    var arenaTop = 0
    val seal = ArrayList<Int>()   // tiles that close the arena when the fight begins
    var exitRoom: Room? = null
    val title get() = if (isBoss) "${biome.title}: логово босса" else "${biome.title} — ${(stage - 1) % 5 + 1}"
    val loop get() = (stage - 1) / 15  // new-game-plus cycle

    fun get(tx: Int, ty: Int): Int = if (tx < 0 || tx >= w) Tile.SOLID else if (ty < 0) Tile.SOLID else if (ty >= h) Tile.EMPTY else tiles[ty * w + tx]
    fun set(tx: Int, ty: Int, v: Int) {
        if (tx in 0 until w && ty in 0 until h) tiles[ty * w + tx] = v
    }

    fun solid(tx: Int, ty: Int) = get(tx, ty) == Tile.SOLID
    fun isBack(tx: Int, ty: Int) = tx in 0 until w && ty in 0 until h && back[ty * w + tx]
    fun room(c: Int, r: Int) = rooms[r * cols + c]
    fun roomAt(px: Float, py: Float): Room? {
        val c = (px / (LevelGen.RW * Tile.SIZE)).toInt()
        val r = rows - 1 - (py / (LevelGen.RH * Tile.SIZE)).toInt()
        return if (c in 0 until cols && r in 0 until rows && px >= 0 && py >= 0) room(c, r) else null
    }

    fun neighbors(rm: Room): List<Room> {
        val out = ArrayList<Room>()
        if (rm.openL && rm.c > 0) out.add(room(rm.c - 1, rm.r))
        if (rm.openR && rm.c < cols - 1) out.add(room(rm.c + 1, rm.r))
        if (rm.shaftU >= 0 && rm.r > 0) out.add(room(rm.shaftU / LevelGen.RW, rm.r - 1))
        if (rm.shaftD >= 0 && rm.r < rows - 1) out.add(room(rm.shaftD / LevelGen.RW, rm.r + 1))
        return out
    }

    val pixelW get() = w * Tile.SIZE
    val pixelH get() = h * Tile.SIZE
}

object LevelGen {
    const val RW = 30
    const val RH = 20
    private const val EDGE = 2            // floor height at side passages, so neighbouring rooms line up

    private class Geo(val room: Room, val ox: Int, val oy: Int, val w: Int, val f: IntArray, val ce: IntArray, val prot: BooleanArray, val sky: Boolean)

    fun generate(stage: Int): LevelData {
        val rnd = Random(stage * 7919 + 1337)
        val biome = Biome.of(stage)
        val isBoss = stage % 5 == 0
        val loop = (stage - 1) / 15
        val difficulty = ((stage - 1) % 15) + loop * 4
        val cols = if (isBoss) 4 else (4 + difficulty / 5).coerceAtMost(6)
        val rows = if (isBoss) 4 else (4 + difficulty / 6).coerceAtMost(6)
        val lv = LevelData(stage, cols * RW, rows * RH, cols, rows)

        // ------------------------------------------------------------ critical path: winds down, left, down, right...
        val path = ArrayList<Room>()
        val pathRows = if (isBoss) rows - 1 else rows
        var c = rnd.nextInt(cols)
        var r = 0
        fun add(rm: Room) { rm.active = true; rm.onPath = true; rm.type = RoomType.PATH; path.add(rm) }
        add(lv.room(c, r))
        var dir = if (rnd.nextBoolean()) 1 else -1
        while (true) {
            val last = r == pathRows - 1
            val steps = if (last || r == 0) rnd.nextInt(1, 3) else rnd.nextInt(0, 3)
            for (i in 0 until steps) {
                var nc = c + dir
                if (nc !in 0 until cols) { dir = -dir; nc = c + dir }
                if (nc !in 0 until cols || lv.room(nc, r).active) break
                connect(lv, lv.room(c, r), lv.room(nc, r), rnd)
                c = nc
                add(lv.room(c, r))
            }
            if (last) break
            val upper = lv.room(c, r)
            r++
            val lower = lv.room(c, r)
            connect(lv, upper, lower, rnd)
            add(lower)
            dir = when { c == 0 -> 1; c == cols - 1 -> -1; rnd.nextFloat() < 0.65f -> -dir; else -> dir }
        }
        path.first().type = RoomType.START
        if (!isBoss) { path.last().type = RoomType.EXIT; lv.exitRoom = path.last() }

        // ------------------------------------------------------------ boss arena: two cells wide, under the last room
        var arena: Room? = null
        if (isBoss) {
            val ar = rows - 1
            val ac = if (c + 1 < cols) c else c - 1
            val a = lv.room(ac, ar)
            val b = lv.room(ac + 1, ar)
            a.active = true; a.type = RoomType.ARENA; a.onPath = true
            b.active = true; b.type = RoomType.ARENA; b.arenaRight = true; b.onPath = true
            val sx = c * RW + rnd.nextInt(8, RW - 12)
            path.last().shaftD = sx
            a.shaftU = sx
            arena = a
            lv.exitRoom = a
        }

        // ------------------------------------------------------------ side branches: treasure, shrines, ambushes
        var shrines = 0
        var treasures = 0
        val branchFrom = path.filter { it.type == RoomType.PATH }.shuffled(rnd)
        for (pr in branchFrom) {
            if (rnd.nextFloat() > 0.6f) continue
            val dirs = listOf(-1 to 0, 1 to 0, 0 to -1, 0 to 1).shuffled(rnd)
            for ((dc, dr) in dirs) {
                val nc = pr.c + dc
                val nr = pr.r + dr
                if (nc !in 0 until cols || nr !in 0 until rows) continue
                if (isBoss && nr >= rows - 1) continue
                val nb = lv.room(nc, nr)
                if (nb.active) continue
                if (dr == 1 && pr.shaftD >= 0) continue
                if (dr == -1 && pr.shaftU >= 0) continue
                nb.active = true
                connect(lv, pr, nb, rnd)
                // sometimes the branch is a corridor leading one room further
                var end = nb
                if (rnd.nextFloat() < 0.35f) {
                    val fc = nc + dc
                    val fr = nr + dr
                    if (fc in 0 until cols && fr in 0 until rows && !(isBoss && fr >= rows - 1) && !lv.room(fc, fr).active &&
                        !(dr == 1 && nb.shaftD >= 0) && !(dr == -1 && nb.shaftU >= 0)) {
                        val far = lv.room(fc, fr)
                        far.active = true
                        connect(lv, nb, far, rnd)
                        nb.type = RoomType.CORRIDOR
                        end = far
                    }
                }
                end.type = when {
                    shrines == 0 && rnd.nextFloat() < 0.45f -> { shrines++; RoomType.SHRINE }
                    treasures < 2 && rnd.nextFloat() < 0.55f -> { treasures++; RoomType.TREASURE }
                    else -> RoomType.AMBUSH
                }
                break
            }
        }

        // ------------------------------------------------------------ carve rooms
        val geos = ArrayList<Geo>()
        for (rm in lv.rooms) if (rm.active && !rm.arenaRight) geos.add(carve(lv, rm, rnd, difficulty))
        // forest: the top row is the surface -- hills over unused cells, no rock pillars poking into the sky
        if (biome == Biome.FOREST) {
            val oy0 = (rows - 1) * RH
            for (cc in 0 until cols) {
                val rm = lv.room(cc, 0)
                if (!rm.active) {
                    var sh = rnd.nextInt(11, 14)
                    for (x in 0 until RW) {
                        if (x % 5 == 0) sh = (sh + rnd.nextInt(-1, 2)).coerceIn(10, 14)
                        for (y in sh until RH) lv.set(cc * RW + x, oy0 + y, Tile.EMPTY)
                        if (rnd.nextFloat() < 0.4f) lv.decos.add(Deco("deco_forest_grass${rnd.nextInt(3)}", (cc * RW + x) * Tile.SIZE + 8f, (oy0 + sh) * Tile.SIZE))
                        else if (rnd.nextFloat() < 0.08f) lv.decos.add(Deco("deco_forest_tree${rnd.nextInt(2)}", (cc * RW + x) * Tile.SIZE + 8f, (oy0 + sh) * Tile.SIZE))
                    }
                } else {
                    for (y in 12 until RH) { lv.set(cc * RW, oy0 + y, Tile.EMPTY); lv.set(cc * RW + RW - 1, oy0 + y, Tile.EMPTY) }
                }
            }
        }
        // open the walls between connected outdoor (sky) rooms completely
        for (g in geos) if (g.sky && g.room.openR) for (y in EDGE until RH) lv.set(g.ox + g.w - 1, g.oy + y, Tile.EMPTY)
        for (g in geos) if (g.sky && g.room.openL) for (y in EDGE until RH) lv.set(g.ox, g.oy + y, Tile.EMPTY)

        // ------------------------------------------------------------ back walls
        for (g in geos) {
            if (g.sky) continue
            for (x in 1 until g.w - 1) for (y in 1 until RH) {
                val tx = g.ox + x
                val ty = g.oy + y
                if (lv.get(tx, ty) != Tile.SOLID) lv.back[ty * lv.w + tx] = true
            }
            // shafts and side passages also get a back wall
            if (g.room.openL) for (y in EDGE until EDGE + 5) lv.back[(g.oy + y) * lv.w + g.ox] = true
            if (g.room.openR) for (y in EDGE until EDGE + 5) lv.back[(g.oy + y) * lv.w + g.ox + g.w - 1] = true
            if (g.room.shaftD >= 0) for (x in g.room.shaftD until g.room.shaftD + 4) lv.back[g.oy * lv.w + x] = true
            if (g.room.shaftU >= 0) for (x in g.room.shaftU until g.room.shaftU + 4) lv.back[(g.oy + RH - 1) * lv.w + x] = true
            // windows / holes that show the parallax world outside
            val holes = when (lv.biome) { Biome.CASTLE -> rnd.nextInt(1, 3); Biome.CAVE -> rnd.nextInt(0, 2); Biome.FOREST -> rnd.nextInt(0, 2) }
            repeat(holes) {
                val hx = rnd.nextInt(4, g.w - 7)
                val hy = rnd.nextInt(8, RH - 6)
                val hw = if (lv.biome == Biome.CASTLE) 2 else 3
                val hh = if (lv.biome == Biome.CASTLE) 3 else 2
                var ok = true
                for (x in hx - 1..hx + hw) for (y in hy - 1..hy + hh) if (lv.get(g.ox + x, g.oy + y) == Tile.SOLID) ok = false
                if (ok) {
                    for (x in hx until hx + hw) for (y in hy until hy + hh) lv.back[(g.oy + y) * lv.w + g.ox + x] = false
                    val cx = (g.ox + hx) * Tile.SIZE + hw * Tile.SIZE / 2
                    val cy = (g.oy + hy) * Tile.SIZE
                    lv.decos.add(Deco(when (lv.biome) { Biome.CASTLE -> "deco_window_frame"; Biome.CAVE -> "deco_hole_cave"; Biome.FOREST -> "deco_hole_forest" }, cx, cy - 4f))
                }
            }
        }

        // ------------------------------------------------------------ contents
        val pool = pool(biome, stage)
        val elites = HashSet<Room>()
        val eliteCandidates = geos.map { it.room }.filter { it.type == RoomType.PATH || it.type == RoomType.AMBUSH || it.type == RoomType.SHRINE }.shuffled(rnd)
        val eliteCount = (1 + difficulty / 5).coerceAtMost(4)
        for (i in 0 until min(eliteCount, eliteCandidates.size)) elites.add(eliteCandidates[i])
        for (g in geos) populate(lv, g, rnd, pool, difficulty, g.room in elites)
        arena?.let { setupArena(lv, geos.first { it.room === arena }, rnd, biome) }
        return lv
    }

    // ================================================================== connections
    private fun connect(lv: LevelData, a: Room, b: Room, rnd: Random) {
        if (a.r == b.r) {
            val left = if (a.c < b.c) a else b
            val right = if (a.c < b.c) b else a
            left.openR = true
            right.openL = true
        } else {
            val upper = if (a.r < b.r) a else b
            val lower = if (a.r < b.r) b else a
            // keep the new shaft well away from other shafts in either room, so falls land inside each room
            val avoid = listOf(upper.shaftU, lower.shaftD).filter { it >= 0 }
            var sx = upper.c * RW + rnd.nextInt(7, RW - 10)
            for (attempt in 0 until 40) {
                if (avoid.all { abs(it - sx) >= 6 }) break
                sx = upper.c * RW + rnd.nextInt(7, RW - 10)
            }
            upper.shaftD = sx
            lower.shaftU = sx
        }
    }

    // ================================================================== carving
    private fun carve(lv: LevelData, rm: Room, rnd: Random, difficulty: Int): Geo {
        val w = if (rm.type == RoomType.ARENA) RW * 2 else RW
        val ox = rm.c * RW
        val oy = (lv.rows - 1 - rm.r) * RH
        val f = IntArray(w) { 2 }
        val ce = IntArray(w) { RH - 1 }
        val prot = BooleanArray(w)
        val sky = lv.biome == Biome.FOREST && rm.r == 0
        if (rm.type == RoomType.ARENA) {
            for (x in 0 until w) { f[x] = 2; ce[x] = RH - 2 }
        } else {
            var h = rnd.nextInt(2, 5)
            var x = 1
            while (x < w - 1) {
                val seg = rnd.nextInt(3, 8)
                repeat(seg) { if (x < w - 1) { f[x] = h; x++ } }
                h = (h + rnd.nextInt(-2, 3)).coerceIn(1, 6)
            }
            when (lv.biome) {
                Biome.CAVE -> { var cc = RH - 2; for (i in 1 until w - 1) { if (rnd.nextFloat() < 0.3f) cc = (cc + rnd.nextInt(-1, 2)).coerceIn(RH - 5, RH - 1); ce[i] = cc } }
                Biome.CASTLE -> for (i in 1 until w - 1) ce[i] = if ((i + rm.c * 3) % 10 in 0..1) RH - 3 else RH - 1
                Biome.FOREST -> { var cc = RH - 2; for (i in 1 until w - 1) { if (rnd.nextFloat() < 0.25f) cc = (cc + rnd.nextInt(-1, 2)).coerceIn(RH - 4, RH - 1); ce[i] = cc } }
            }
        }
        if (sky) for (i in 0 until w) ce[i] = RH
        if (rm.openL) for (i in 1..5) { f[i] = EDGE; ce[i] = max(ce[i], EDGE + 8); prot[i] = true }
        if (rm.openR) for (i in w - 6..w - 2) { f[i] = EDGE; ce[i] = max(ce[i], EDGE + 8); prot[i] = true }
        if (rm.shaftD >= 0) {
            val sx = rm.shaftD - ox
            for (i in sx - 3..sx + 6) if (i in 1 until w - 1) { prot[i] = true; f[i] = 1 }
            for (i in sx until sx + 4) f[i] = 0
        }
        if (rm.shaftU >= 0) {
            val sx = rm.shaftU - ox
            for (i in sx - 3..sx + 6) if (i in 1 until w - 1) { prot[i] = true; ce[i] = max(ce[i], RH - 1) }
            for (i in sx until sx + 4) ce[i] = RH
        }
        for (i in 1 until w - 1) if (f[i] > 0 && ce[i] - f[i] < 8) f[i] = max(1, ce[i] - 8)
        // carve the interior
        for (i in 1 until w - 1) for (y in f[i] until min(ce[i], RH)) lv.set(ox + i, oy + y, Tile.EMPTY)
        if (rm.openL) for (y in EDGE until EDGE + 5) lv.set(ox, oy + y, Tile.EMPTY)
        if (rm.openR) for (y in EDGE until EDGE + 5) lv.set(ox + w - 1, oy + y, Tile.EMPTY)
        // climbing platforms beside an up-shaft (alternating sides, 3 tiles apart)
        if (rm.shaftU >= 0 && rm.type != RoomType.ARENA) {
            val sx = rm.shaftU - ox
            var y = RH - 4
            var right = rnd.nextBoolean()
            while (y >= 3) {
                val px0 = if (right) sx + 4 else sx - 3
                val base = f.getOrElse(px0 + 1) { 2 }
                if (y >= base + 2) for (i in px0 until px0 + 3) if (i in 1 until w - 1 && lv.get(ox + i, oy + y) == Tile.EMPTY) lv.set(ox + i, oy + y, Tile.PLAT)
                y -= 3
                right = !right
            }
        }
        if (rm.type == RoomType.ARENA) return Geo(rm, ox, oy, w, f, ce, prot, sky)

        // ---------------------------------------------------------- features
        val combat = rm.type == RoomType.PATH || rm.type == RoomType.AMBUSH || rm.type == RoomType.CORRIDOR
        // spike pits
        if (combat && rnd.nextFloat() < 0.55f) repeat(rnd.nextInt(1, 3)) {
            for (attempt in 0 until 8) {
                val x0 = rnd.nextInt(3, w - 6)
                val pw = rnd.nextInt(2, 4)
                if ((x0 until x0 + pw).all { it in 1 until w - 1 && !prot[it] && f[it] >= 3 } && !prot[x0 - 1] && !prot[x0 + pw]) {
                    for (i in x0 until x0 + pw) {
                        for (y in 1 until f[i]) lv.set(ox + i, oy + y, Tile.EMPTY)
                        lv.set(ox + i, oy + 1, Tile.SPIKE)
                        f[i] = 1
                        prot[i] = true
                    }
                    // a stepping platform over wide pits
                    if (pw >= 3) lv.set(ox + x0 + 1, oy + f[x0 - 1] + 2, Tile.PLAT)
                    break
                }
            }
        }
        // pillars / boulders to vault over
        repeat(rnd.nextInt(0, 3)) {
            val x0 = rnd.nextInt(3, w - 5)
            val ph = rnd.nextInt(2, 4)
            if (!prot[x0] && !prot[x0 + 1] && f[x0] == f[x0 + 1] && ce[x0] - f[x0] - ph >= 7) {
                for (i in x0..x0 + 1) for (y in f[i] until f[i] + ph) lv.set(ox + i, oy + y, Tile.SOLID)
                f[x0] += ph; f[x0 + 1] += ph
                prot[x0] = true; prot[x0 + 1] = true
            }
        }
        // floating one-way platforms for vertical play
        repeat(rnd.nextInt(1, 4)) {
            val len = rnd.nextInt(3, 7)
            val x0 = rnd.nextInt(2, w - len - 2)
            val span = x0 until x0 + len
            if (span.any { prot[it] }) return@repeat
            val y = span.maxOf { f[it] } + rnd.nextInt(3, 6)
            if (span.all { ce[it] - y >= 4 } && span.all { lv.get(ox + it, oy + y) == Tile.EMPTY }) for (i in span) lv.set(ox + i, oy + y, Tile.PLAT)
        }
        // spikes lying on the floor
        if (combat && difficulty >= 2 && rnd.nextFloat() < 0.35f) {
            val x0 = rnd.nextInt(4, w - 7)
            val n = rnd.nextInt(2, 4)
            if ((x0 until x0 + n).all { !prot[it] && f[it] == f[x0] }) for (i in x0 until x0 + n) lv.set(ox + i, oy + f[i], Tile.SPIKE)
        }
        return Geo(rm, ox, oy, w, f, ce, prot, sky)
    }

    // ================================================================== spawning & decoration
    /** Standable cells (absolute tiles) inside a room: solid/platform below, two free tiles above. */
    private fun stands(lv: LevelData, g: Geo): List<Pair<Int, Int>> {
        val out = ArrayList<Pair<Int, Int>>()
        for (x in 1 until g.w - 1) for (y in 1 until RH - 1) {
            val tx = g.ox + x
            val ty = g.oy + y
            val below = lv.get(tx, ty - 1)
            if ((below == Tile.SOLID || below == Tile.PLAT) && lv.get(tx, ty) == Tile.EMPTY && lv.get(tx, ty + 1) == Tile.EMPTY) out.add(tx to ty)
        }
        return out
    }

    private fun populate(lv: LevelData, g: Geo, rnd: Random, pool: List<String>, difficulty: Int, elite: Boolean) {
        val rm = g.room
        val st = stands(lv, g)
        if (st.isEmpty()) return
        val cx = g.ox + g.w / 2
        val center = st.minByOrNull { abs(it.first - cx) + abs(it.second - g.oy - g.f.getOrElse(g.w / 2) { 2 }) * 2 }!!
        fun px(t: Pair<Int, Int>) = t.first * Tile.SIZE + 8f
        fun py(t: Pair<Int, Int>) = t.second * Tile.SIZE
        val ground = st.filter { lv.get(it.first, it.second - 1) == Tile.SOLID && it.first - g.ox in 2 until g.w - 2 }

        fun pack(anchor: Pair<Int, Int>, kind: String? = null, big: Boolean = false) {
            val lead = kind ?: pool.random(rnd)
            val flyer = isFlyer(lead)
            val n = if (flyer) rnd.nextInt(2, 4) else rnd.nextInt(3, 6) + difficulty / 6 + (if (big) 2 else 0)
            val near = st.filter { abs(it.first - anchor.first) <= 5 && abs(it.second - anchor.second) <= 1 }.ifEmpty { listOf(anchor) }
            for (i in 0 until n) {
                val k = if (i == 0 || rnd.nextFloat() < 0.65f) lead else pool.random(rnd)
                val s = near.random(rnd)
                val y = py(s) + if (isFlyer(k)) rnd.nextInt(3, 7) * Tile.SIZE else 0f
                lv.spawns.add(Spawn(k, px(s) + rnd.nextInt(-5, 6), y))
            }
        }

        fun farFromStart(t: Pair<Int, Int>) = abs(t.first * Tile.SIZE - lv.startX) > 140f || abs(t.second * Tile.SIZE - lv.startY) > 120f

        when (rm.type) {
            RoomType.START -> {
                lv.startX = px(center)
                lv.startY = py(center)
                lv.decos.add(Deco("deco_lantern_post", px(center) - 28f, py(center)))
            }
            RoomType.EXIT -> {
                lv.portalX = px(center)
                lv.portalY = py(center)
                val guards = ground.filter { abs(it.first - center.first) > 6 }
                if (guards.isNotEmpty()) repeat(1 + difficulty / 6) { pack(guards.random(rnd)) }
            }
            RoomType.TREASURE -> {
                lv.spawns.add(Spawn(if (rnd.nextFloat() < 0.35f + difficulty * 0.02f) "chest_gold" else "chest", px(center), py(center)))
                st.filter { abs(it.first - center.first) > 5 }.randomOrNullR(rnd)?.let { lv.spawns.add(Spawn("chest", px(it), py(it))) }
                ground.filter { abs(it.first - center.first) > 7 }.randomOrNullR(rnd)?.let { pack(it) }
            }
            RoomType.SHRINE -> {
                lv.spawns.add(Spawn("altar", px(center), py(center)))
                lv.decos.add(Deco("deco_altar", px(center), py(center)))
                ground.filter { abs(it.first - center.first) > 6 }.randomOrNullR(rnd)?.let { pack(it) }
            }
            RoomType.AMBUSH -> {
                lv.spawns.add(Spawn("chest_gold", px(center), py(center)))
                repeat(rnd.nextInt(2, 4)) { ground.randomOrNullR(rnd)?.let { pack(it, big = true) } }
            }
            RoomType.PATH, RoomType.CORRIDOR -> {
                val packs = rnd.nextInt(1, 3) + (if (difficulty >= 6) 1 else 0)
                repeat(packs) { ground.filter { farFromStart(it) }.randomOrNullR(rnd)?.let { pack(it) } }
                // a sniper or flyers up on the platforms
                st.filter { lv.get(it.first, it.second - 1) == Tile.PLAT && farFromStart(it) }.randomOrNullR(rnd)?.let {
                    if (rnd.nextFloat() < 0.6f) lv.spawns.add(Spawn(if (rnd.nextBoolean()) "archer" else pool.random(rnd), px(it), py(it)))
                }
                if (rnd.nextFloat() < 0.25f) st.filter { farFromStart(it) }.randomOrNullR(rnd)?.let { lv.spawns.add(Spawn("chest", px(it), py(it))) }
            }
            else -> {}
        }
        if (elite) ground.filter { farFromStart(it) }.randomOrNullR(rnd)?.let {
            val k = pool.filter { !isFlyer(it) }.random(rnd)
            lv.spawns.add(Spawn("elite:$k", px(it), py(it)))
        }
        decorate(lv, g, rnd, st)
    }

    private fun <T> List<T>.randomOrNullR(rnd: Random): T? = if (isEmpty()) null else this[rnd.nextInt(size)]

    fun isFlyer(k: String) = k.startsWith("bat") || k == "ghost" || k == "eye"

    private fun setupArena(lv: LevelData, g: Geo, rnd: Random, biome: Biome) {
        lv.arenaX0 = g.ox + 1
        lv.arenaX1 = g.ox + g.w - 2
        lv.arenaFloor = g.oy + 2
        lv.arenaTop = g.oy + RH - 2
        for ((ax, ay) in listOf(7 to 7, g.w - 12 to 7, g.w / 2 - 2 to 11, 14 to 12, g.w - 19 to 12)) for (i in 0 until 5) lv.set(g.ox + ax + i, g.oy + ay, Tile.PLAT)
        val sx = g.room.shaftU
        for (x in sx until sx + 4) for (y in lv.arenaTop until lv.arenaTop + 3) lv.seal.add(y * lv.w + x)
        val bossKind = when (biome) { Biome.FOREST -> "boss_treant"; Biome.CAVE -> "boss_golem"; Biome.CASTLE -> "boss_lich" }
        lv.spawns.add(Spawn(bossKind, (g.ox + g.w - 14) * Tile.SIZE, lv.arenaFloor * Tile.SIZE))
        lv.portalX = (g.ox + g.w / 2) * Tile.SIZE
        lv.portalY = lv.arenaFloor * Tile.SIZE
        // braziers & banners make the arena feel like a lair
        for (x in listOf(4, g.w - 5)) lv.decos.add(Deco(if (biome == Biome.CASTLE) "deco_brazier" else "deco_lantern_post", (g.ox + x) * Tile.SIZE + 8f, lv.arenaFloor * Tile.SIZE))
    }

    private fun pool(b: Biome, stage: Int): List<String> {
        val s = (stage - 1) % 5
        return when (b) {
            Biome.FOREST -> listOf("slime_forest", "slime_forest", "goblin", "goblin", "bat_forest", "bomber") +
                (if (s >= 1) listOf("archer", "spearman") else emptyList()) + (if (s >= 2) listOf("brute", "goblin") else emptyList())
            Biome.CAVE -> listOf("slime_cave", "bat_cave", "spider", "spider", "archer", "bomber", "eye", "brute") +
                (if (s >= 2) listOf("knight", "spearman") else emptyList())
            Biome.CASTLE -> listOf("knight", "mage", "ghost", "archer", "bat_castle", "assassin", "spearman", "eye") +
                (if (s >= 2) listOf("brute", "assassin", "mage") else emptyList())
        }
    }

    private fun decorate(lv: LevelData, g: Geo, rnd: Random, st: List<Pair<Int, Int>>) {
        val b = lv.biome
        var lastTree = -10
        var lastBig = -10
        // wide props need solid ground under every column and clear air above
        fun roomy(tx: Int, ty: Int, wTiles: Int, hTiles: Int): Boolean {
            if (tx - lastBig < 4) return false
            for (i in 0 until wTiles) {
                if (lv.get(tx + i, ty - 1) != Tile.SOLID) return false
                for (j in 0 until hTiles) if (lv.get(tx + i, ty + j) != Tile.EMPTY) return false
            }
            return true
        }
        for ((tx, ty) in st) {
            if (lv.get(tx, ty - 1) != Tile.SOLID) continue
            val px = tx * Tile.SIZE + 8f
            val py = ty * Tile.SIZE
            val r = rnd.nextFloat()
            // larger set pieces first (back layer, never block movement)
            if (!g.sky && r > 0.955f) {
                val big = when (b) {
                    Biome.CASTLE -> if (rnd.nextBoolean()) "deco_statue" else "deco_bookshelf"
                    Biome.CAVE -> if (rnd.nextBoolean()) "deco_minecart" else "deco_mushroom_big"
                    Biome.FOREST -> if (rnd.nextBoolean()) "deco_crate" else "deco_mushroom_big"
                }
                val wT = if (big == "deco_minecart" || big == "deco_bookshelf") 3 else 2
                val hT = if (big == "deco_statue") 4 else 3
                if (roomy(tx, ty, wT, hT)) {
                    val cx = (tx + wT / 2f) * Tile.SIZE
                    lv.decos.add(Deco(big, cx, py))
                    if (big == "deco_crate") {          // a little stack of supplies
                        lv.decos.add(Deco("deco_crate", cx + 15f, py))
                        if (rnd.nextBoolean()) lv.decos.add(Deco("deco_crate", cx + 7f, py + 14f))
                    }
                    lastBig = tx
                    continue
                }
            }
            when (b) {
                Biome.FOREST -> {
                    if (g.sky && r < 0.08f && tx - lastTree > 5 && lv.get(tx, ty + 4) == Tile.EMPTY) { lv.decos.add(Deco("deco_forest_tree${rnd.nextInt(2)}", px, py)); lastTree = tx }
                    else if (r < 0.42f) lv.decos.add(Deco("deco_forest_grass${rnd.nextInt(3)}", px, py, front = rnd.nextBoolean()))
                    else if (r < 0.5f) lv.decos.add(Deco("deco_forest_flower${rnd.nextInt(3)}", px, py))
                    else if (r < 0.55f) lv.decos.add(Deco("deco_forest_bush", px, py))
                    else if (r < 0.59f) lv.decos.add(Deco("deco_forest_mushroom", px, py))
                    else if (r < 0.62f) lv.decos.add(Deco("deco_forest_rock", px, py))
                    else if (!g.sky && r < 0.65f) lv.decos.add(Deco("deco_bones", px, py))
                }
                Biome.CAVE -> {
                    if (r < 0.13f) lv.decos.add(Deco("deco_cave_crystal${rnd.nextInt(3)}", px, py, front = rnd.nextFloat() < 0.3f))
                    else if (r < 0.19f) lv.decos.add(Deco("deco_cave_mushroom", px, py))
                    else if (r < 0.25f) lv.decos.add(Deco("deco_cave_stalagmite", px, py))
                    else if (r < 0.29f) lv.decos.add(Deco("deco_cave_skulls", px, py))
                    else if (r < 0.32f) lv.decos.add(Deco("deco_bones", px, py))
                }
                Biome.CASTLE -> {
                    if (r < 0.06f) lv.decos.add(Deco("deco_castle_torch", px, py + 40f))
                    else if (r < 0.1f) lv.decos.add(Deco("deco_castle_banner${rnd.nextInt(2)}", px, py + 40f))
                    else if (r < 0.13f) lv.decos.add(Deco("deco_castle_pillar", px, py))
                    else if (r < 0.17f) lv.decos.add(Deco("deco_castle_barrel", px, py))
                    else if (r < 0.19f) lv.decos.add(Deco("deco_brazier", px, py))
                    else if (r < 0.22f) lv.decos.add(Deco("deco_bones", px, py))
                    else if (r < 0.26f && roomy(tx, ty, 1, 2)) {
                        lv.decos.add(Deco("deco_crate", px, py))
                        if (rnd.nextFloat() < 0.4f) lv.decos.add(Deco("deco_crate", px + 2f, py + 14f))
                    }
                }
            }
        }
        // hanging details under ceilings, torches on walls
        for (x in 1 until g.w - 1) {
            val tx = g.ox + x
            if (g.sky) continue
            var ty = g.oy + RH - 2
            while (ty > g.oy + 2 && lv.get(tx, ty) == Tile.SOLID) ty--
            if (lv.get(tx, ty + 1) != Tile.SOLID || lv.get(tx, ty) != Tile.EMPTY) continue
            val px = tx * Tile.SIZE + 8f
            val py = (ty + 1) * Tile.SIZE
            val r = rnd.nextFloat()
            when (b) {
                Biome.FOREST -> if (r < 0.14f) lv.decos.add(Deco("deco_roots", px, py, hanging = true)) else if (r < 0.24f) lv.decos.add(Deco("deco_vine", px, py, hanging = true))
                Biome.CAVE -> if (r < 0.16f) lv.decos.add(Deco("deco_cave_stalactite", px, py, hanging = true)) else if (r < 0.22f) lv.decos.add(Deco("deco_vine", px, py, hanging = true))
                    else if (r < 0.3f && lv.get(tx, ty - 1) == Tile.EMPTY) lv.decos.add(Deco("deco_glowworms", px, py, hanging = true))
                Biome.CASTLE -> if (r < 0.07f) lv.decos.add(Deco("deco_castle_chain", px, py, hanging = true)) else if (r < 0.11f) lv.decos.add(Deco("deco_lantern", px, py, hanging = true))
            }
            // cobwebs tucked into ceiling corners
            if (r > 0.9f && (lv.solid(tx - 1, ty) || lv.solid(tx + 1, ty))) lv.decos.add(Deco("deco_cobweb", px, py, hanging = true))
        }
        if (b != Biome.CASTLE && !g.sky) {
            // wall torches / lanterns light the underground rooms
            repeat(rnd.nextInt(1, 3)) {
                st.filter { lv.get(it.first, it.second - 1) == Tile.SOLID }.randomOrNullR(rnd)?.let { (tx, ty) ->
                    if (lv.get(tx, ty + 3) == Tile.EMPTY) lv.decos.add(Deco(if (b == Biome.CAVE) "deco_cave_mushroom" else "deco_castle_torch", tx * Tile.SIZE + 8f, ty * Tile.SIZE + if (b == Biome.CAVE) 0f else 36f))
                }
            }
        }
    }
}
