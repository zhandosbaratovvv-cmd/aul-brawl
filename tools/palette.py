"""Единая палитра игры «Наурыз: Жеті дәм» (52 цвета).
Зима (холодные синие/белые) + тёплые весенние акценты (красный, золото, зелень).
Используется ВСЕМИ скриптами генерации ассетов."""
HEX = [
 # 0-8 нейтральные (ночь → снег)
 "0f0b1a","1c1a2e","2b2a45","3d3f5e","565a7a","7a7f9e","a3a9c2","cfd5e6","f4f6fb",
 # 9-16 лёд
 "0d2a40","14415e","1e6082","2c84a8","45a8c8","74cbe0","a8e6f0","d6f6fa",
 # 17-23 зелень/бирюза (весна)
 "0e3b33","17594a","23805f","3fa86b","74c96a","b2e07a","e4f59a",
 # 24-29 красные (камзол, огонь)
 "3a0f1d","66172a","99243a","c93a3e","e8614a","f49b6c",
 # 30-35 золото
 "6b3a12","9e5a1a","cf8a2a","eebd47","f9e27d","fff4c2",
 # 36-41 земля/дерево/войлок
 "2e1c16","4a2e22","6e4632","966448","bd8a63","dfb894",
 # 42-47 фиолетовые (магия, Жалмауыз)
 "2a1640","47215e","6b3584","9550a8","c07fcf","e2b8ea",
 # 48-51 кожа/розовые
 "7a3a4a","b5626b","e09a8f","f6c9b0",
]
RGB = [tuple(int(h[i:i+2],16) for i in (0,2,4)) for h in HEX]
OUTLINE = RGB[0]

def nearest(rgb):
    r,g,b = rgb[:3]
    best = None; bd = 1e18
    for c in RGB:
        d = (c[0]-r)**2*0.30 + (c[1]-g)**2*0.59 + (c[2]-b)**2*0.11
        if d < bd: bd = d; best = c
    return best

def quantize_image(img, dither=False):
    """PIL RGBA image -> RGBA квантованное в палитру (альфа бинаризуется)."""
    from PIL import Image
    pal_img = Image.new("P", (1,1))
    flat = []
    for c in RGB: flat += list(c)
    flat += list(RGB[0]) * (256-len(RGB))
    pal_img.putpalette(flat)
    rgba = img.convert("RGBA")
    a = rgba.getchannel("A")
    q = rgba.convert("RGB").quantize(palette=pal_img, dither=Image.Dither.FLOYDSTEINBERG if dither else Image.Dither.NONE).convert("RGBA")
    a = a.point(lambda v: 255 if v >= 128 else 0)
    q.putalpha(a)
    return q

if __name__ == "__main__":
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (len(RGB)*8, 8))
    d = ImageDraw.Draw(im)
    for i,c in enumerate(RGB): d.rectangle([i*8,0,i*8+7,7], fill=c)
    im.save("palette.png")
