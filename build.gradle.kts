plugins {
    id("com.android.application") version "8.7.3" apply false
    kotlin("jvm") version "2.0.21" apply false
    kotlin("android") version "2.0.21" apply false
}

allprojects {
    repositories { maven("https://repo1.maven.org/maven2"); google() }
}

// Generates all game assets (pixel art, font, music, sfx) from code in tools/.
// Up-to-date checks mean this only re-runs when the generator scripts change.
val generateAssets by tasks.registering(Exec::class) {
    group = "build"
    description = "Generate sprites, tiles, backgrounds, font, music and sound effects"
    inputs.files(fileTree("tools") { exclude("**/__pycache__/**") })
    outputs.dirs("assets/gfx", "assets/fonts", "assets/music", "assets/sfx", "android/res/drawable")
    environment("PYTHONDONTWRITEBYTECODE", "1")
    workingDir = rootDir
    commandLine("python3", "tools/build_assets.py")
    onlyIf {
        val ok = try { ProcessBuilder("python3", "-c", "import PIL, numpy").start().waitFor() == 0 } catch (e: Exception) { false }
        if (!ok) logger.warn("python3 with Pillow+numpy not found: using pre-generated assets/ as is")
        ok
    }
}
