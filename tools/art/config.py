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
    "bg_mid": "AlbedoBase XL (SDXL)",
    "scene": "AlbedoBase XL (SDXL)",
    "appicon": "AlbedoBase XL (SDXL)",
}
# запасные модели, если у основной нет воркеров
FALLBACK = {
    "AlbedoBase XL (SDXL)": ["AlbedoBase XL 3.1", "Juggernaut XL", "SDXL 1.0"],
    "Z-Image-Turbo": ["AlbedoBase XL (SDXL)"],
    "Flux.1-Schnell fp8 (Compact)": ["Z-Image-Turbo", "AlbedoBase XL (SDXL)"],
}

# ---- размеры генерации (≈1 Мпикс, SDXL-совместимые, кратные 64)
GEN_SIZE = {
    "char": (832, 1216), "enemy": (1024, 1024), "boss": (1024, 1024), "prop": (1024, 1024),
    "portrait": (1024, 1024), "icon": (1024, 1024), "tex": (1024, 1024), "bg": (1536, 576),
    "bg_mid": (1536, 576), "scene": (1344, 768), "appicon": (1024, 1024),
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


def seed_for(entry_id):
    return zlib.crc32(entry_id.encode("utf-8")) & 0x3FFFFFFF


def priority_groups(manifest):
    """Порядок генерации (a)…(h). Возвращает dict id -> (group, order)."""
    enemies = json.load(open(f"{R}/data/enemies.json"))
    bosses = json.load(open(f"{R}/data/bosses.json"))
    biomes = json.load(open(f"{R}/data/biomes.json"))
    b1 = biomes[0]["id"]
    ids = [e["id"] for e in manifest]
    kind = {e["id"]: e["kind"] for e in manifest}
    groups = {}

    def put(i, g):
        if i in kind and i not in groups:
            groups[i] = g

    for i in ["hero", "kydyr", "aldar", "usta", "balausa_portrait", "kydyr_portrait", "aldar_portrait", "usta_portrait"]:
        put(i, "a")
    for i, e in enemies.items():
        if e.get("biome") == 1:
            put(i, "b")
    put(biomes[0]["boss"], "b")
    for i in [f"tex_{b1}", f"back_{b1}", f"far_{b1}", f"mid_{b1}", "tex_wood"]:
        put(i, "b")
    for i in ids:
        if kind[i] == "prop":
            put(i, "c")
    for i in ids:
        if kind[i] == "icon" and not i.startswith("bata_"):
            put(i, "d")
    for i in ["app_icon", "title", "bg_yurt", "bg_passage", "bg_aul", "tex_felt"]:
        put(i, "e")
    # биомы 2–7 по порядку
    for n in range(2, 8):
        for i, e in enemies.items():
            if e.get("biome") == n:
                put(i, "f")
        b = biomes[n - 1]
        put(b["boss"], "f")
        if b["boss"] == "zhalmauyz":
            put("zhalmauyz_p2", "f")
        for i in [f"tex_{b['id']}", f"back_{b['id']}", f"far_{b['id']}", f"mid_{b['id']}"]:
            put(i, "f")
    for i in ids:
        if i.startswith("bata_"):
            put(i, "g")
    for i in ids:
        if kind[i] == "scene":
            put(i, "h")
    for i in ids:
        put(i, "z")
    order = {}
    for n, i in enumerate(sorted(ids, key=lambda x: (groups[x], ids.index(x)))):
        order[i] = (groups[i], n)
    return order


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
