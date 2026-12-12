package com.dawnblade.game

import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

/**
 * Debug tool: conservative reachability analysis of a generated level.
 * Nodes are "stand cells" (ground below, two free tiles for the body); edges model walking,
 * falling (with a little air control), single/double jumps and dropping through platforms.
 */
object LevelCheck {
    private fun standable(lv: LevelData, x: Int, y: Int): Boolean {
        val below = lv.get(x, y - 1)
        val here = lv.get(x, y)
        val above = lv.get(x, y + 1)
        return (below == Tile.SOLID || below == Tile.PLAT) && here != Tile.SOLID && here != Tile.SPIKE && above != Tile.SOLID
    }

    private fun free(lv: LevelData, x: Int, y: Int) = lv.get(x, y) != Tile.SOLID

    /** Walking at height y across column x is fine as long as the body fits (gaps are handled by the jump itself). */
    private fun standableGapBlocked(lv: LevelData, x: Int, y: Int) = false

    /** Column x is open from y0 to y1 (inclusive) for a 2-tile-tall body. */
    private fun colClear(lv: LevelData, x: Int, y0: Int, y1: Int): Boolean {
        for (y in min(y0, y1)..max(y0, y1) + 1) if (!free(lv, x, y)) return false
        return true
    }

    /** Where a body falling in column x from height y lands (stand cell y), or -1. */
    private fun landing(lv: LevelData, x: Int, yStart: Int, throughPlat: Boolean): Int {
        var y = yStart
        var first = true
        while (y > 0) {
            if (!free(lv, x, y) || !free(lv, x, y + 1)) return -1
            val below = lv.get(x, y - 1)
            if (below == Tile.SOLID) return y
            if (below == Tile.PLAT && !(first && throughPlat)) return y
            first = false
            y--
        }
        return -1
    }

    /** A fall in column x from yStart; the player can steer up to 3 columns sideways on the way down. */
    private fun fall(lv: LevelData, x: Int, yStart: Int, throughPlat: Boolean, push: (Int, Int) -> Unit) {
        var y = yStart
        var first = true
        while (y > 0) {
            if (!free(lv, x, y) || !free(lv, x, y + 1)) return
            for (s in intArrayOf(-1, 1)) for (d in 1..3) {
                val cx = x + s * d
                if (!free(lv, cx, y) || !free(lv, cx, y + 1)) break
                if (standable(lv, cx, y)) push(cx, y)
            }
            val below = lv.get(x, y - 1)
            if (below == Tile.SOLID || (below == Tile.PLAT && !(first && throughPlat))) { push(x, y); return }
            first = false
            y--
        }
    }

    fun reachable(lv: LevelData, sx: Int, sy: Int): BooleanArray = search(lv, sx, sy, null)

    /** Shortest path of stand cells from (sx,sy) to the cell nearest (gx,gy); empty when unreachable. */
    fun path(lv: LevelData, sx: Int, sy: Int, gx: Int, gy: Int): List<Int> {
        val parent = IntArray(lv.w * lv.h) { -2 }
        val seen = search(lv, sx, sy, parent)
        var best = -1
        var bd = Int.MAX_VALUE
        for (y in max(0, gy - 3)..min(lv.h - 1, gy + 3)) for (x in max(0, gx - 4)..min(lv.w - 1, gx + 4)) {
            val i = y * lv.w + x
            if (seen[i]) { val d = abs(x - gx) + abs(y - gy); if (d < bd) { bd = d; best = i } }
        }
        if (best < 0) return emptyList()
        val out = ArrayList<Int>()
        var cur = best
        while (cur >= 0) { out.add(cur); cur = parent[cur] }
        out.reverse()
        return out
    }

    fun isStand(lv: LevelData, x: Int, y: Int) = standable(lv, x, y)

    private fun search(lv: LevelData, sx: Int, sy: Int, parent: IntArray?): BooleanArray {
        val seen = BooleanArray(lv.w * lv.h)
        val q = ArrayDeque<Int>()
        var from = -1
        fun push(x: Int, y: Int) {
            if (x !in 0 until lv.w || y !in 0 until lv.h) return
            val i = y * lv.w + x
            if (!seen[i] && standable(lv, x, y)) { seen[i] = true; parent?.set(i, from); q.addLast(i) }
        }
        push(sx, sy)
        while (q.isNotEmpty()) {
            val i = q.removeFirst()
            from = i
            val x = i % lv.w
            val y = i / lv.w
            // walk
            for (d in intArrayOf(-1, 1)) {
                if (standable(lv, x + d, y)) push(x + d, y)
                else if (free(lv, x + d, y) && free(lv, x + d, y + 1)) {
                    // walk off a ledge: fall with some air control
                    for (drift in 0..3) {
                        val fx = x + d * (1 + drift)
                        if (!colClear(lv, fx, y, y)) break
                        fall(lv, fx, y, false) { a, b -> push(a, b) }
                    }
                }
            }
            // drop through a one-way platform
            if (lv.get(x, y - 1) == Tile.PLAT) fall(lv, x, y - 1, true) { a, b -> push(a, b) }
            // jumps (single up to 3 tiles high, double up to 5; ledge grab covers the rest)
            for (dy in -6..5) for (dx in -6..6) {
                if (dx == 0 && dy == 0) continue
                val tx = x + dx
                val ty = y + dy
                val maxDx = if (dy <= 3) 6 else 4
                if (abs(dx) > maxDx) continue
                if (!standable(lv, tx, ty)) continue
                var found = false
                // take-off column mx: walk there at the start height, rise, glide at the peak, drop onto the target
                peaks@ for (peak in intArrayOf(max(y, ty), max(y, ty) + 1)) {
                    for (mx in min(x, tx) - 4..max(x, tx) + 4) {
                        if (abs(mx - x) + abs(mx - tx) > 10) continue
                        var ok = true
                        val s1 = if (mx > x) 1 else -1
                        var cx = x
                        while (cx != mx) { cx += s1; if (!free(lv, cx, y) || !free(lv, cx, y + 1) || standableGapBlocked(lv, cx, y)) { ok = false; break } }
                        if (!ok || !colClear(lv, mx, y, peak)) continue
                        val s2 = if (tx > mx) 1 else -1
                        cx = mx
                        while (cx != tx) { cx += s2; if (!free(lv, cx, peak) || !free(lv, cx, peak + 1)) { ok = false; break } }
                        if (ok && colClear(lv, tx, ty, peak)) { found = true; break@peaks }
                    }
                }
                if (found) push(tx, ty)
            }
        }
        return seen
    }

    /** Returns null when the exit is reachable from the start, else a description of the problem. */
    fun check(lv: LevelData): String? {
        val sx = (lv.startX / Tile.SIZE).toInt()
        val sy = (lv.startY / Tile.SIZE).toInt()
        if (!standable(lv, sx, sy)) return "start not standable at $sx,$sy"
        val seen = reachable(lv, sx, sy)
        val gx = (lv.portalX / Tile.SIZE).toInt()
        val gy = (lv.portalY / Tile.SIZE).toInt()
        val ok = (gx - 2..gx + 2).any { x -> (gy - 1..gy + 1).any { y -> x in 0 until lv.w && y in 0 until lv.h && seen[y * lv.w + x] } }
        // every active room should be enterable
        val badRooms = ArrayList<String>()
        var bad = 0
        for (rm in lv.rooms) {
            if (!rm.active || rm.arenaRight) continue
            val ox = rm.c * LevelGen.RW
            val oy = (lv.rows - 1 - rm.r) * LevelGen.RH
            val w = if (rm.type == RoomType.ARENA) LevelGen.RW * 2 else LevelGen.RW
            var any = false
            loop@ for (x in ox until ox + w) for (y in oy until oy + LevelGen.RH) if (seen[y * lv.w + x]) { any = true; break@loop }
            if (!any) { bad++; badRooms.add("(${rm.c},${rm.r} ${rm.type})") }
        }
        if (!ok) return "exit at $gx,$gy unreachable; bad rooms: $badRooms"
        return if (bad > 0) "$bad room(s) unreachable: $badRooms" else null
    }

    fun dump(lv: LevelData): String {
        val sb = StringBuilder()
        sb.append("${lv.w} ${lv.h} ${(lv.startX / 16).toInt()} ${(lv.startY / 16).toInt()} ${(lv.portalX / 16).toInt()} ${(lv.portalY / 16).toInt()}\n")
        val sx = (lv.startX / Tile.SIZE).toInt()
        val sy = (lv.startY / Tile.SIZE).toInt()
        val seen = reachable(lv, sx, sy)
        for (y in lv.h - 1 downTo 0) {
            for (x in 0 until lv.w) {
                val t = lv.get(x, y)
                sb.append(when {
                    t == Tile.SOLID -> '#'
                    t == Tile.PLAT -> '='
                    t == Tile.SPIKE -> '^'
                    seen[y * lv.w + x] -> 'r'
                    lv.isBack(x, y) -> 'b'
                    else -> '.'
                })
            }
            sb.append('\n')
        }
        for (s in lv.spawns) sb.append("S ${s.kind} ${(s.x / 16).toInt()} ${(s.y / 16).toInt()}\n")
        for (rm in lv.rooms) if (rm.active) sb.append("R ${rm.c} ${rm.r} ${rm.type} L=${rm.openL} R=${rm.openR} U=${rm.shaftU} D=${rm.shaftD} path=${rm.onPath}\n")
        return sb.toString()
    }
}
