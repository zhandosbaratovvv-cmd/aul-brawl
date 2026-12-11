package com.dawnblade.game

import com.badlogic.gdx.backends.lwjgl3.Lwjgl3Application
import com.badlogic.gdx.backends.lwjgl3.Lwjgl3ApplicationConfiguration

fun main(args: Array<String>) {
    val config = Lwjgl3ApplicationConfiguration().apply {
        setTitle("Клинок Зари")
        val w = System.getenv("GAME_W")?.toIntOrNull() ?: 1280
        val h = System.getenv("GAME_H")?.toIntOrNull() ?: 600
        setWindowedMode(w, h)
        useVsync(true)
        setForegroundFPS(60)
    }
    Lwjgl3Application(DawnbladeGame(), config)
}
