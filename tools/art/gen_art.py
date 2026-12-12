"""Generate every image asset: sprite atlas + json, parallax backgrounds, bitmap fonts, launcher icon."""
import os
import sys
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(__file__))
from common import Atlas, Spr, hx, mix  # noqa: E402
import hero, enemies, enemies2, bosses, world, world2, ui  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(ROOT, 'assets', 'gfx')
FONTS = os.path.join(ROOT, 'assets', 'fonts')


def origin_for(name, f):
    w, h = f.w, f.h
    if name.startswith('hero_'):
        return (31, 2)
    if name.startswith(('bat_', 'ghost_', 'proj_', 'fx_', 'coin', 'icon_', 'ui_', 'px', 'logo')):
        if name.startswith(('fx_slash1', 'fx_slash2')):
            return (40, h - 40)
        if name.startswith('fx_slash3'):
            return (40, h - 46)
        if name.startswith('fx_eslash'):
            return (18, h - 24)
        if name == 'proj_root':
            return (w / 2, 0)
        return (w / 2, h / 2)
    if name.startswith(('tile_', 'bgwall_', 'ao_')):
        return (0, 0)
    if name == 'exit_door':
        return (w / 2, 0)
    if name.startswith(('deco_', 'chest', 'portal', 'camp_')):
        return (w / 2, 0)
    return (w / 2, 2)


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(FONTS, exist_ok=True)
    atlas = Atlas()
    total = 0
    for mod in (hero, enemies, enemies2, bosses, world, world2, ui):
        for name, frames in mod.frames().items():
            if isinstance(frames, Spr):
                frames = [frames]
            atlas.add(name, frames, origin_for(name, frames[0]))
            total += len(frames)
    size = atlas.pack(os.path.join(OUT, 'atlas.png'), os.path.join(OUT, 'atlas.json'))
    print(f'atlas: {len(atlas.anims)} animations, {total} frames, sheet {size}')
    for biome, layers in world.backgrounds().items():
        for i, L in enumerate(layers):
            Image.fromarray(L.astype(np.uint8), 'RGBA').save(os.path.join(OUT, f'bg_{biome}_{i}.png'), optimize=True)
    vw, vh = 256, 144
    va = np.zeros((vh, vw, 4), np.uint8)
    yy, xx = np.mgrid[0:vh, 0:vw]
    d = np.sqrt(((xx - vw / 2 + 0.5) / (vw / 2)) ** 2 + ((yy - vh / 2 + 0.5) / (vh / 2)) ** 2)
    va[:, :, 3] = (np.clip((d - 0.55) / 0.75, 0, 1) ** 1.6 * 255).astype(np.uint8)
    va[:, :, 0:3] = (8, 4, 16)
    Image.fromarray(va, 'RGBA').save(os.path.join(OUT, 'vignette.png'))
    # smooth radial light for the light map (linear filtered in the engine)
    L = 128
    yy, xx = np.mgrid[0:L, 0:L]
    d = np.sqrt((xx - L / 2 + 0.5) ** 2 + (yy - L / 2 + 0.5) ** 2) / (L / 2)
    la = np.zeros((L, L, 4), np.uint8)
    la[:, :, 0:3] = 255
    la[:, :, 3] = (np.clip(1 - d, 0, 1) ** 1.8 * 255).astype(np.uint8)
    Image.fromarray(la, 'RGBA').save(os.path.join(OUT, 'light.png'))
    ui.build_font(os.path.join(FONTS, 'small.png'), os.path.join(FONTS, 'small.fnt'), 'DejaVuSans-Bold.ttf', 10, 'small')
    ui.build_font(os.path.join(FONTS, 'big.png'), os.path.join(FONTS, 'big.fnt'), 'DejaVuSans-Bold.ttf', 16, 'big')
    # launcher icon: hero portrait on a dawn-coloured disc
    for dname, px in (('drawable', 192),):
        icon = Image.new('RGBA', (48, 48), (0, 0, 0, 0))
        bg = Spr(48, 48)
        for r in range(23, 0, -1):
            bg.ellipse(23.5, 23.5, r, r, mix(hx('ffd27a'), hx('8e4fc9'), r / 23))
        bg.outline()
        icon.alpha_composite(bg.img)
        h = hero.hero(hero.Pose(arm=70, sword=80, scarf=1))
        icon.alpha_composite(h.img, (-7, -2))
        d = os.path.join(ROOT, 'android', 'res', dname)
        os.makedirs(d, exist_ok=True)
        icon.resize((px, px), Image.NEAREST).save(os.path.join(d, 'ic_launcher.png'))


if __name__ == '__main__':
    main()
