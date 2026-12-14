"""Настройки арт-пайплайна: модели по категориям, размеры генерации, приоритеты, промпты."""
import json, os, zlib

R = os.path.abspath(os.path.dirname(os.path.abspath(__file__)) + "/../..")

# ---- модели (см. assets/ART_README.md — почему именно эти)
DEFAULT_MODEL = "AlbedoBase XL (SDXL)"
KIND_MODEL = {
    "char": "AlbedoBase XL (SDXL)",
    "portrait": "AlbedoBase XL (SDXL)",
    "enemy": "AlbedoBase XL (SDXL)",
    "boss": "AlbedoBase XL (SDXL)",
    "prop": "AlbedoBase XL (SDXL)",
    "icon": "AlbedoBase XL (SDXL)",
    "tex": "AlbedoBase XL (SDXL)",     # SD-модели умеют tiling=true (настоящая бесшовность)
    "bg": "AlbedoBase XL (SDXL)",
    "bg_mid": "Z-Image-Turbo",         # AlbedoBase рисует цельную тёмную сцену вместо силуэтов на белом
    "scene": "AlbedoBase XL (SDXL)",
    "appicon": "AlbedoBase XL (SDXL)",
    "proj": "AlbedoBase XL (SDXL)",
}
# листы иконок/снарядов: нужна точность следования списку предметов -> модель с сильным текстовым энкодером
SHEET_MODEL = "Z-Image-Turbo"
# запасные модели, если у основной нет воркеров
FALLBACK = {
    "AlbedoBase XL (SDXL)": ["AlbedoBase XL 3.1", "Juggernaut XL", "SDXL 1.0"],
    "Z-Image-Turbo": ["AlbedoBase XL (SDXL)"],
    "Flux.1-Schnell fp8 (Compact)": ["Z-Image-Turbo", "AlbedoBase XL (SDXL)"],
}

# ---- размеры генерации (≈1 Мпикс, SDXL-совместимые, кратные 64)
GEN_SIZE = {
    "char": (832, 1216), "enemy": (768, 768), "boss": (1024, 1024), "prop": (768, 768),
    "portrait": (1024, 1024), "icon": (768, 768), "tex": (1024, 1024), "bg": (1536, 576),
    "bg_mid": (1536, 576), "scene": (1344, 768), "appicon": (1024, 1024), "proj": (768, 768),
}
# сколько картинок просить в одном запросе (seed, seed+1, …)
N_PER_REQUEST = 2

MAX_ATTEMPTS = 6          # максимум осмысленных попыток на запись (варианты + перегенерации)
MAX_TECH_FAILS = 8        # технические сбои (цензура, чёрные, таймауты)

NEG_EXTRA = {
    "sprite": "photo, realistic, 3d render, multiple characters, two characters, duplicate, character sheet, "
              "turnaround, cut off, out of frame, cropped feet, scenery, landscape, detailed background, ground, "
              "shadow, gradient background, text, caption, signature, watermark, logo, border, frame",
    "icon": "photo, realistic, 3d render, multiple objects, duplicate, collage, sheet, grid, cut off, scenery, "
            "background details, gradient background, text, letters, signature, watermark, logo, border, frame, hand",
    "tex": "text, watermark, signature, logo, border, frame, vignette, perspective, objects, characters, seam",
    "bg": "text, letters, watermark, signature, logo, border, frame, characters, people, person, ui, hud",
    "scene": "text, letters, words, speech bubble, watermark, signature, logo, border, frame, ui, collage, grid, "
             "multiple panels, comic panels, nsfw, gore, blood, deformed, extra limbs",
}


ICO_PREFIX = "pixel art game item icon, single object centered, bold simple shape, vibrant colors, isolated on plain flat white background, "
PRJ_PREFIX = "pixel art game projectile sprite, side view, lying horizontally and pointing to the right, isolated on plain flat white background, "


def item_text(e):
    p = e["prompt"]
    for pre in (ICO_PREFIX, PRJ_PREFIX):
        if p.startswith(pre):
            return p[len(pre):]
    return p


def build_sheets(manifest, order):
    """Листы: иконки по 16 (сетка 4×4, 1024×1024 -> 256 px на ячейку), снаряды — один лист 4×2."""
    ids = sorted([e["id"] for e in manifest], key=lambda i: order[i][1])
    kind = {e["id"]: e["kind"] for e in manifest}
    icons = [i for i in ids if kind[i] == "icon"]
    proj = [i for i in ids if kind[i] == "proj"]
    sheets = []
    for n in range(0, len(icons), 16):
        chunk = icons[n:n + 16]
        if len(chunk) > 9:
            rows, cols = 4, 4
        elif len(chunk) > 6:
            rows, cols = 3, 3
        elif len(chunk) > 4:
            rows, cols = 2, 3
        else:
            rows, cols = 2, 2
        w = 1024
        h = int(round(1024 * rows / cols / 64.0)) * 64
        sheets.append(dict(id=f"sheet_icons_{n // 16 + 1:02d}", kind="sheet", item_kind="icon", items=chunk,
                           rows=rows, cols=cols, w=w, h=h))
    if proj:
        sheets.append(dict(id="sheet_proj_01", kind="sheet", item_kind="proj", items=proj, rows=4, cols=2, w=1024, h=1024))
    return sheets


def sheet_prompt(sh, man):
    items = [item_text(man[i]) for i in sh["items"]]
    rows, cols = sh["rows"], sh["cols"]
    n = len(items)
    if sh["item_kind"] == "proj":
        head = (f"A sprite sheet of {n} different pixel art game projectiles arranged in a grid of {rows} rows and {cols} columns "
                f"on a plain white background. Each projectile is shown from the side, lying horizontally and pointing to the right, "
                f"a single separate object centered in its own cell with plenty of empty white space around it; nothing touches or overlaps.")
    else:
        head = (f"A sprite sheet of {n} different pixel art game item icons arranged in a {cols}x{rows} grid ({rows} rows of {cols}) "
                f"on a plain white background. Each icon is a single separate object centered in its own cell with plenty of empty "
                f"white space around it; the icons do not touch or overlap.")
    parts = []
    for r in range(rows):
        row = []
        for c in range(cols):
            k = r * cols + c
            if k < n:
                row.append(items[k])
        if not row:
            continue
        txt = f"Row {r + 1}, left to right: " + "; ".join(row)
        if len(row) < cols:
            txt += "; the rest of this row is empty white space"
        parts.append(txt + ".")
    tail = ("Retro 16-bit game icon style, bold simple shapes, vibrant colors, clean dark outlines, flat shading. "
            "No text, no numbers, no labels, no grid lines, no frames, no borders.")
    return head + " " + " ".join(parts) + " " + tail


SHEET_NEG = "text, letters, numbers, labels, watermark, signature, grid lines, frame, border, photo, realistic, 3d render, overlapping items, cropped"


def seed_for(entry_id):
    return zlib.crc32(entry_id.encode("utf-8")) & 0x3FFFFFFF


# пропсы по биомам (остальные — общие, нужны уже в биоме 1)
PROP_BIOME = {"prop_mill": 3, "prop_haystack": 3, "prop_frozen_tree": 3, "prop_balbal": 4, "prop_petroglyph": 4,
              "prop_kokzhal_ally": 5, "prop_cloud_pillar": 6, "prop_ice_pillar": 7}
PROP_HUB = ["prop_yurt"]
PROP_FINAL = ["prop_kazan", "prop_altybaqan"]


def priority_groups(manifest):
    """Строгий порядок генерации (указание координатора, 2026-12-14):
    tex/back биома 1 -> far/mid биома 1 -> героиня (+NPC, портреты) -> враги биома 1 -> босс aqqala ->
    пропсы биома 1 -> иконки (листами) -> хаб (юрта, аул, иконка приложения) -> биомы 2–7 по порядку
    (tex/back/bg -> враги -> босс -> пропсы) -> титул и сцены в самом конце.
    Возвращает dict id -> (group, order)."""
    enemies = json.load(open(f"{R}/data/enemies.json"))
    biomes = json.load(open(f"{R}/data/biomes.json"))
    ids = [e["id"] for e in manifest]
    kind = {e["id"]: e["kind"] for e in manifest}
    groups = {}
    seq = []

    def put(i, g):
        if i in kind and i not in groups:
            groups[i] = g
            seq.append(i)

    b1 = biomes[0]
    put(f"tex_{b1['id']}", "01")
    put(f"back_{b1['id']}", "01")
    put(f"far_{b1['id']}", "02")
    put(f"mid_{b1['id']}", "02")
    for i in ["hero", "balausa_portrait", "kydyr", "aldar", "usta", "kydyr_portrait", "aldar_portrait", "usta_portrait"]:
        put(i, "03")
    for i, e in enemies.items():
        if e.get("biome") == 1:
            put(i, "04")
    put(b1["boss"], "05")
    put("tex_wood", "06")
    for i in ids:
        if kind[i] == "prop" and i not in PROP_BIOME and i not in PROP_HUB and i not in PROP_FINAL:
            put(i, "06")
    for pref in ("weapons_", "skills_", "bata_", "food_", "ingr_", "rune_", "misc_", "proj_", "ornament"):
        for i in ids:
            if i.startswith(pref) and kind[i] in ("icon", "proj"):
                put(i, "07")
    for i in ids:
        if kind[i] in ("icon", "proj"):
            put(i, "07")
    for i in ["app_icon", "bg_yurt", "bg_aul", "bg_passage", "tex_felt"] + PROP_HUB:
        put(i, "08")
    for n in range(2, 8):
        b = biomes[n - 1]
        g = f"1{n}"
        for i in [f"tex_{b['id']}", f"back_{b['id']}", f"far_{b['id']}", f"mid_{b['id']}"]:
            put(i, g)
        for i, e in enemies.items():
            if e.get("biome") == n:
                put(i, g)
        put(b["boss"], g)
        if b["boss"] == "zhalmauyz":
            put("zhalmauyz_p2", g)
        for i, bn in PROP_BIOME.items():
            if bn == n:
                put(i, g)
    for i in PROP_FINAL + ["title"]:
        put(i, "20")
    for i in ids:
        if kind[i] == "scene":
            put(i, "21")
    for i in ids:
        put(i, "99")
    return {i: (groups[i], n) for n, i in enumerate(seq)}


# Средние слои параллакса: манифестный промпт («тёмный фон пещеры … на белом фоне») противоречив,
# AlbedoBase рисует цельную сцену на тёмном фоне. Явно описываем силуэты у нижнего края на белом.
MID_PROMPTS = {
    "mid_bulaq": "a continuous row of dark navy-blue ice cave rocks along the bottom edge with stalagmites, frozen "
                 "waterfall columns and clusters of light blue ice crystals, a few long icicles hanging down from the "
                 "top edge, the middle of the image is pure white",
    "mid_tuz": "a continuous row of dark plum-purple salt cave rocks along the bottom edge with wooden mine support "
               "beams, a mine cart on rails and clusters of pale pink salt crystals, the top half of the image is pure white",
    "mid_diirmen": "a continuous row of dark indigo silhouettes along the bottom edge: ruined adobe village houses with "
                   "snowy roofs, broken wooden fences, a bare leafless tree and an old wooden windmill, the top half of "
                   "the image is pure white",
    "mid_dala": "a continuous row of dark slate-blue silhouettes along the bottom edge: low snowy burial mounds, ancient "
                "stone statues standing on the steppe and tufts of dry steppe grass, the top half of the image is pure white",
    "mid_shatqal": "a continuous row of dark blue-green silhouettes along the bottom edge: snowy pine trees, jagged "
                   "rocks and a small wooden shepherd hut, the top half of the image is pure white",
    "mid_zhailau": "a continuous row of dark lilac silhouettes along the bottom edge: soft rounded cloud banks, small "
                   "floating grassy islands and grazing horses, the top half of the image is pure white",
    "mid_saray": "a row of tall dark purple ice palace pillars and crystal spires along the bottom edge, frozen "
                 "chandeliers hanging down from the top edge, the middle of the image is pure white",
}


def build_prompt(e, model):
    """Финальный промпт и негатив для записи манифеста под выбранную модель."""
    kind = e["kind"]
    p = e["prompt"]
    neg = e.get("negative", "")
    if kind in ("char", "enemy", "boss", "prop"):
        p += ", single subject only, entire figure visible with empty white margin around it, clean flat colors, crisp edges"
        neg = f"{neg}, {NEG_EXTRA['sprite']}"
    elif kind == "portrait":
        p += ", single character only, head and shoulders, clean flat colors, crisp edges"
        neg = f"{neg}, {NEG_EXTRA['sprite']}"
    elif kind == "icon":
        p += ", one single item only, whole object visible with empty white margin around it, clean flat colors, crisp edges"
        neg = f"{neg}, {NEG_EXTRA['icon']}"
    elif kind == "tex":
        p += ", seamless repeating pattern, uniform even lighting, fills the whole image"
        neg = f"{neg}, {NEG_EXTRA['tex']}"
    elif kind == "bg":
        p += ", wide panoramic side-scrolling game background, rich colors, clear depth layers"
        neg = f"{neg}, {NEG_EXTRA['bg']}"
    elif kind == "bg_mid":
        if e["id"] in MID_PROMPTS:
            p = ("Pixel art parallax foreground layer for a 2D side-scrolling game, a wide panorama strip. " +
                 MID_PROMPTS[e["id"]][0].upper() + MID_PROMPTS[e["id"]][1:] +
                 ". Flat shapes with a few small highlights and clean dark outlines; everything else is empty plain white "
                 "background. Retro 16-bit game art, no characters")
            neg = f"{neg}, {NEG_EXTRA['bg']}, gradient sky, colorful sky, dark background, filled background, full scene"
        else:
            p += ", flat dark silhouettes only, pure white empty sky above, side-scrolling game layer"
            neg = f"{neg}, {NEG_EXTRA['bg']}, gradient sky, clouds, colorful sky"
    elif kind in ("scene", "appicon"):
        neg = f"{neg}, {NEG_EXTRA['scene']}"
    # у моделей с cfg=1 негатив не работает — переносим ключевые запреты в позитив
    if model in ("Z-Image-Turbo", "Flux.1-Schnell fp8 (Compact)"):
        p += ". No text, no letters, no watermark, no border."
    return p, _dedupe(neg)


def _dedupe(neg):
    seen, out = set(), []
    for t in [x.strip() for x in neg.split(",")]:
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return ", ".join(out)
