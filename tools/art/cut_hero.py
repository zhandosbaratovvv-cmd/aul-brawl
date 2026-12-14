#!/usr/bin/env python3
"""Нарезка героини (картинка нейросети assets/_src/hero.png) на части cut-out рига.

Код ничего не рисует: каждый пиксель части — пиксель исходной картинки нейросети.
Шаги: разметка пикселей по частям (многоугольники + приоритет) → вырезка части →
«выпрямление» конечностей (поворот вокруг сустава, чтобы угол 0 = вертикально вниз) →
уменьшение в общем масштабе (по большинству цветов, палитра) → assets/sprites/hero/parts/*.png
и assets/sprites/hero/rig.json (опоры, позиции суставов относительно родителя, порядок слоёв).

python3 tools/art/cut_hero.py [--debug]   (отладка: tools/cache/hero_cut_debug.png)
"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import process as P  # noqa: E402

R = os.path.abspath(HERE + "/../..")
SRC = f"{R}/assets/_src/hero.png"
OUT = f"{R}/assets/sprites/hero"
CFG = f"{HERE}/hero_cut.json"


def load_cfg():
    return json.load(open(CFG))


def poly_mask(shape, poly):
    h, w = shape
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).polygon([tuple(p) for p in poly], fill=255)
    return np.asarray(im) > 0


def label_pixels(src, cfg):
    """Каждому непрозрачному пикселю — одна часть (первая подходящая по порядку)."""
    a = np.asarray(src)[..., 3] > 127
    h, w = a.shape
    lab = np.full((h, w), -1, np.int32)
    names = cfg["order"]
    rgb = np.asarray(src)[..., :3].astype(np.int32)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = rgb.max(axis=2)
    mn = rgb.min(axis=2)
    light = (mn > 150) & (mx - mn < 70)                                   # белый/серый рукав
    skin = (r > 185) & (g > 110) & (b > 80) & (r > g) & (g > b) & (r - b < 120)   # кисть
    dark = (0.3 * r + 0.59 * g + 0.11 * b) < 70                            # обводка
    from scipy import ndimage as ndi
    for i, n in enumerate(names):
        pc = cfg["parts"][n]
        if pc.get("same_as"):
            continue
        m = poly_mask((h, w), pc["poly"]) & a & (lab < 0)
        if pc.get("filter") == "sleeve":
            core = m & (light | skin)
            core = ndi.binary_closing(core, iterations=2) & m
            near = ndi.binary_dilation(core, iterations=3)
            m = m & (core | (dark & near))
        lab[m] = i
    # непокрытые пиксели — ближайшей части (по расстоянию) — чтобы ничего не потерять
    rest = a & (lab < 0)
    if rest.any():
        from scipy import ndimage as ndi
        known = lab >= 0
        _, (iy, ix) = ndi.distance_transform_edt(~known, return_indices=True)
        lab[rest] = lab[iy[rest], ix[rest]]
    return lab


def rotate_about(img, pivot, deg):
    """Поворот RGBA вокруг точки (PIL: против часовой для положительного угла)."""
    return img.rotate(deg, resample=Image.NEAREST, center=tuple(pivot), expand=False)


def main():
    debug = "--debug" in sys.argv
    cfg = load_cfg()
    src = Image.open(SRC).convert("RGBA")
    W, H = src.size
    k = cfg["target_h"] / float(H)
    lab = label_pixels(src, cfg)
    names = cfg["order"]
    arr = np.asarray(src)
    os.makedirs(f"{OUT}/parts", exist_ok=True)
    origin = np.array(cfg["origin"], float)
    rig = {"parts": {}, "hand": "fore_f", "scale": 1.0, "src": "assets/_src/hero.png"}
    rot_of = {}
    if debug:
        dbg = Image.new("RGBA", (W * 2, H * 2), (40, 44, 60, 255))
        cols = [(230, 80, 80), (80, 200, 90), (80, 120, 240), (240, 200, 60), (200, 90, 220), (60, 210, 210),
                (250, 140, 40), (150, 150, 150), (255, 255, 255), (120, 60, 30), (90, 255, 160), (255, 120, 180), (160, 120, 255)]
        tint = np.zeros((H, W, 4), np.uint8)
        for i in range(len(names)):
            m = lab == i
            tint[m, :3] = (arr[m, :3] * 0.45 + np.array(cols[i % len(cols)]) * 0.55).astype(np.uint8)
            tint[m, 3] = 255
        dbg.alpha_composite(Image.fromarray(tint, "RGBA").resize((W * 2, H * 2), Image.NEAREST))
        dr = ImageDraw.Draw(dbg)
    for i, n in enumerate(names):
        pc = cfg["parts"][n]
        if pc.get("same_as"):
            src_n = pc["same_as"]
            sp = cfg["parts"][src_n]
            m = lab == names.index(src_n)
            pc = dict(sp, **{k2: v2 for k2, v2 in pc.items() if k2 not in ("poly",)})
            cfg["parts"][n] = pc
        else:
            m = lab == i
        # расширение маски «внахлёст» в сторону родителя (скрывает щели при повороте)
        for ov in pc.get("overlap", []):
            m = m | (poly_mask((H, W), ov) & (arr[..., 3] > 127))
        part = np.zeros_like(arr)
        part[m] = arr[m]
        img = Image.fromarray(part, "RGBA")
        pivot = np.array(pc["pivot"], float)
        rot = 0.0
        if "end" in pc:
            # выпрямляем: ось pivot→end должна смотреть вниз (или вверх для пера/головы — up: true)
            v = np.array(pc["end"], float) - pivot
            ang = math.degrees(math.atan2(v[0], v[1]))     # 0 = вниз, + = вправо
            if pc.get("up"):
                ang = math.degrees(math.atan2(v[0], -v[1]))
                rot = -ang
            else:
                rot = ang
            if abs(rot) > 0.5 and pc.get("straighten", True):
                img = rotate_about(img, pivot, -rot if pc.get("up") else rot)
            else:
                rot = 0.0
        rot_of[n] = rot
        bb = img.getbbox()
        if bb is None:
            print("пустая часть", n)
            continue
        x0, y0, x1, y1 = bb
        x0 = int(math.floor(x0)); y0 = int(math.floor(y0))
        crop = img.crop((x0, y0, x1, y1))
        cw = max(1, round((x1 - x0) * k))
        ch = max(1, round((y1 - y0) * k))
        small = P.mode_downscale(crop, cw, ch, sat=1.12, con=1.06, alpha_min=0.4)
        small = P.binarize_alpha(small)
        small.save(f"{OUT}/parts/{n}.png")
        piv_small = [(pivot[0] - x0) * k, (pivot[1] - y0) * k]
        par = pc["parent"]
        if par == "root":
            pos = (pivot - origin) * k
        else:
            pp = np.array(cfg["parts"][par]["pivot"], float)
            d = pivot - pp
            # родитель выпрямлен на rot_of[par]: точка крепления поворачивается вместе с ним
            pr = rot_of.get(par, 0.0)
            if cfg["parts"][par].get("up"):
                pr = -pr
            t = math.radians(pr)
            # PIL rotate(deg) крутит против часовой на экране (y вниз): x' = x cos + y sin, y' = -x sin + y cos
            dx = d[0] * math.cos(t) + d[1] * math.sin(t)
            dy = -d[0] * math.sin(t) + d[1] * math.cos(t)
            pos = np.array([dx, dy]) * k
        rig["parts"][n] = {"img": f"parts/{n}.png", "pivot": [round(piv_small[0], 2), round(piv_small[1], 2)],
                           "parent": par, "pos": [round(float(pos[0]), 2), round(float(pos[1]), 2)],
                           "z": int(pc.get("z", 0)), "dark": bool(pc.get("dark", False))}
        if debug:
            dr.ellipse([pivot[0] * 2 - 4, pivot[1] * 2 - 4, pivot[0] * 2 + 4, pivot[1] * 2 + 4], outline=(255, 255, 0, 255), width=2)
            dr.text((pivot[0] * 2 + 6, pivot[1] * 2 - 6), n, fill=(255, 255, 255, 255))
    # точка хвата оружия в системе fore_f
    fp = np.array(cfg["parts"]["fore_f"]["pivot"], float)
    hd = np.array(cfg["hand"], float) - fp
    t = math.radians(rot_of.get("fore_f", 0.0))
    hx = hd[0] * math.cos(t) + hd[1] * math.sin(t)
    hy = -hd[0] * math.sin(t) + hd[1] * math.cos(t)
    rig["hand_tip"] = [round(hx * k, 2), round(hy * k, 2)]
    json.dump(rig, open(f"{OUT}/rig.json", "w"), ensure_ascii=False, indent=1)
    if debug:
        os.makedirs(f"{R}/tools/cache", exist_ok=True)
        dbg.save(f"{R}/tools/cache/hero_cut_debug.png")
    print("ok: частей", len(rig["parts"]), "масштаб", round(k, 4))


if __name__ == "__main__":
    main()
