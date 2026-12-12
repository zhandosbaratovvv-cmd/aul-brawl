package com.dawnblade.game

import com.badlogic.gdx.Gdx
import com.badlogic.gdx.graphics.Texture
import com.badlogic.gdx.graphics.g2d.BitmapFont
import com.badlogic.gdx.graphics.g2d.TextureRegion
import com.badlogic.gdx.utils.JsonReader

/** One animation frame: region plus anchor point (pixels from the left / bottom of the frame). */
class Frame(val region: TextureRegion, val ox: Float, val oy: Float) {
    val w get() = region.regionWidth.toFloat()
    val h get() = region.regionHeight.toFloat()
}

object Assets {
    lateinit var atlasTex: Texture
    private val anims = HashMap<String, Array<Frame>>()
    val bg = HashMap<String, List<Texture>>()
    lateinit var small: BitmapFont
    lateinit var big: BitmapFont
    lateinit var white: TextureRegion
    lateinit var vignette: Texture
    private lateinit var missing: Array<Frame>

    fun load() {
        atlasTex = Texture(Gdx.files.internal("gfx/atlas.png")).apply { setFilter(Texture.TextureFilter.Nearest, Texture.TextureFilter.Nearest) }
        val json = JsonReader().parse(Gdx.files.internal("gfx/atlas.json"))
        var e = json.child
        while (e != null) {
            val frames = ArrayList<Frame>()
            var f = e.child
            while (f != null) {
                val a = f.asFloatArray()
                val r = TextureRegion(atlasTex, a[0].toInt(), a[1].toInt(), a[2].toInt(), a[3].toInt())
                frames.add(Frame(r, a[4], a[5]))
                f = f.next
            }
            anims[e.name] = frames.toTypedArray()
            e = e.next
        }
        val px = anims["px"]!![0].region
        white = TextureRegion(atlasTex, px.regionX + 1, px.regionY + 1, 2, 2)
        missing = anims["px"]!!
        for (b in listOf("forest", "cave", "castle", "camp")) {
            bg[b] = (0..3).map { i ->
                Texture(Gdx.files.internal("gfx/bg_${b}_$i.png")).apply {
                    setFilter(Texture.TextureFilter.Nearest, Texture.TextureFilter.Nearest)
                    setWrap(Texture.TextureWrap.ClampToEdge, Texture.TextureWrap.ClampToEdge)
                }
            }
        }
        vignette = Texture(Gdx.files.internal("gfx/vignette.png")).apply { setFilter(Texture.TextureFilter.Linear, Texture.TextureFilter.Linear) }
        small = font("small")
        big = font("big")
    }

    private fun font(name: String): BitmapFont {
        val f = BitmapFont(Gdx.files.internal("fonts/$name.fnt"))
        f.regions.forEach { it.texture.setFilter(Texture.TextureFilter.Nearest, Texture.TextureFilter.Nearest) }
        f.setUseIntegerPositions(true)
        f.data.markupEnabled = true
        return f
    }

    fun anim(name: String): Array<Frame> = anims[name] ?: run {
        Gdx.app.error("Assets", "missing anim $name")
        anims[name] = missing
        missing
    }

    fun has(name: String) = anims.containsKey(name)
    fun frame(name: String, i: Int = 0): Frame = anim(name).let { it[i.coerceIn(0, it.size - 1)] }

    fun dispose() {
        atlasTex.dispose()
        bg.values.flatten().forEach { it.dispose() }
        small.dispose()
        big.dispose()
    }
}
