#!/usr/bin/env python3
"""Контактный лист готовых картинок для просмотра глазами.

python3 tools/art_sheet.py <папка или маска> <out.png> [--scale=3] [--cols=8] [--bg=383c50]
Пример: python3 tools/art_sheet.py assets/sprites/enemies /tmp/enemies.png --scale=3
Подписи — имя файла; рядом серая клетка 16×16 px (масштаб героини ~26 px) для сравнения размеров.
"""
import glob, os, sys
from PIL import Image, ImageDraw


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
    src, out = args[0], args[1]
    scale = int(opts.get("scale", 3))
    cols = int(opts.get("cols", 8))
    bg = tuple(int(opts.get("bg", "383c50")[i:i + 2], 16) for i in (0, 2, 4))
    files = sorted(glob.glob(os.path.join(src, "*.png")) if os.path.isdir(src) else glob.glob(src))
    if not files:
        print("нет файлов")
        return
    ims = [(os.path.splitext(os.path.basename(f))[0], Image.open(f).convert("RGBA")) for f in files]
    cw = max(i.width for _, i in ims) * scale + 12
    ch = max(i.height for _, i in ims) * scale + 26
    cw = min(cw, 420)
    ch = min(ch, 420)
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGBA", (cw * cols, ch * rows), bg + (255,))
    d = ImageDraw.Draw(sheet)
    for k, (name, im) in enumerate(ims):
        x0, y0 = (k % cols) * cw, (k // cols) * ch
        s = scale
        while (im.width * s > cw - 12 or im.height * s > ch - 26) and s > 1:
            s -= 1
        j = im.resize((im.width * s, im.height * s), Image.NEAREST)
        sheet.alpha_composite(j, (x0 + (cw - j.width) // 2, y0 + 4 + (ch - 26 - j.height)))
        d.rectangle([x0 + 2, y0 + ch - 22 - 16 * s, x0 + 2 + 16 * s, y0 + ch - 22], outline=(120, 120, 140))
        d.text((x0 + 4, y0 + ch - 18), f"{name} {im.width}x{im.height}", fill=(230, 230, 240))
    sheet.save(out)
    print(out, len(ims), "картинок")


if __name__ == "__main__":
    main()
