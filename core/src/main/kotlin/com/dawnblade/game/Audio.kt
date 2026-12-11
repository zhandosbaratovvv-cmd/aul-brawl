package com.dawnblade.game

import com.badlogic.gdx.Gdx
import com.badlogic.gdx.audio.Music
import com.badlogic.gdx.audio.Sound
import com.badlogic.gdx.math.MathUtils

/** Music with crossfades, looping biome ambience, and sound effects with variations + pitch jitter. */
object Audio {
    var musicVol = 0.7f
    var sfxVol = 0.85f

    private val sounds = HashMap<String, List<Sound>>()
    private val lastIdx = HashMap<String, Int>()
    private val lastTime = HashMap<String, Long>()

    private class Track(val name: String, val music: Music, val base: Float) {
        var vol = 0f
        var target = 1f
        var speed = 1f
    }

    private val music = ArrayList<Track>()
    private val amb = ArrayList<Track>()
    var currentMusic: String? = null
        private set
    private var currentAmb: String? = null

    val SFX = listOf(
        "step", "jump", "djump", "land", "swing", "swing_heavy", "hit", "crit", "dash", "hurt", "enemy_die", "coin", "pickup",
        "pickup_legend", "chest", "sell", "buy", "levelup", "boss_roar", "boss_slam", "click", "special", "shoot", "magic",
        "explosion", "block", "potion", "portal", "upgrade", "error", "teleport", "heal"
    )

    fun load() {
        for (n in SFX) {
            val list = ArrayList<Sound>()
            for (i in 0..3) {
                val fh = Gdx.files.internal("sfx/${n}_$i.ogg")
                if (fh.exists()) list.add(Gdx.audio.newSound(fh))
            }
            if (list.isNotEmpty()) sounds[n] = list
        }
    }

    fun play(name: String, vol: Float = 1f, pitchVar: Float = 0.07f, pitch: Float = 1f, minGapMs: Long = 35) {
        if (sfxVol <= 0.001f) return
        val list = sounds[name] ?: return
        val now = System.currentTimeMillis()
        if (now - (lastTime[name] ?: 0L) < minGapMs) return
        lastTime[name] = now
        var i = MathUtils.random(list.size - 1)
        if (list.size > 1 && i == lastIdx[name]) i = (i + 1) % list.size
        lastIdx[name] = i
        val p = (pitch * (1f + MathUtils.random(-pitchVar, pitchVar))).coerceIn(0.5f, 2f)
        list[i].play((vol * sfxVol).coerceIn(0f, 1f), p, 0f)
    }

    fun playMusic(name: String?, fade: Float = 1.5f) {
        if (name == currentMusic) return
        currentMusic = name
        crossfade(music, name?.let { "music/$it.ogg" }, name, fade, 1f)
    }

    fun playAmbience(name: String?, fade: Float = 2f) {
        if (name == currentAmb) return
        currentAmb = name
        crossfade(amb, name?.let { "sfx/amb_$it.ogg" }, name, fade, 0.55f)
    }

    private fun crossfade(list: ArrayList<Track>, path: String?, name: String?, fade: Float, base: Float) {
        for (t in list) {
            t.target = 0f
            t.speed = 1f / fade
        }
        if (path == null || name == null) return
        val fh = Gdx.files.internal(path)
        if (!fh.exists()) return
        val m = Gdx.audio.newMusic(fh)
        m.isLooping = true
        m.volume = 0f
        m.play()
        list.add(Track(name, m, base).apply { target = 1f; speed = 1f / fade })
    }

    /** Duck music (e.g. during the boss roar) by multiplying the target volume of the current track. */
    fun duck(f: Float) {
        music.lastOrNull()?.let { if (it.target > 0f) it.target = f }
    }

    fun update(dt: Float) {
        step(music, dt, musicVol)
        step(amb, dt, sfxVol)
    }

    private fun step(list: ArrayList<Track>, dt: Float, master: Float) {
        val it = list.iterator()
        while (it.hasNext()) {
            val t = it.next()
            if (t.vol < t.target) t.vol = minOf(t.target, t.vol + t.speed * dt)
            else if (t.vol > t.target) t.vol = maxOf(t.target, t.vol - t.speed * dt)
            t.music.volume = (t.vol * t.base * master).coerceIn(0f, 1f)
            if (t.target <= 0f && t.vol <= 0f) {
                t.music.stop()
                t.music.dispose()
                it.remove()
            }
        }
    }

    fun pauseAll() {
        music.forEach { it.music.pause() }
        amb.forEach { it.music.pause() }
    }

    fun resumeAll() {
        music.forEach { it.music.play() }
        amb.forEach { it.music.play() }
    }

    fun dispose() {
        sounds.values.flatten().forEach { it.dispose() }
        (music + amb).forEach { it.music.dispose() }
        music.clear()
        amb.clear()
    }
}
