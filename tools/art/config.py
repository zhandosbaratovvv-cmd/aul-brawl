"""Настройки арт-пайплайна: модели по категориям, размеры генерации, приоритеты, промпты."""
import json, os, zlib

R = os.path.abspath(os.path.dirname(os.path.abspath(__file__)) + "/../..")

# ---- модели (см. assets/ART_README.md — почему именно эти)
DEFAULT_MODEL = "AlbedoBase XL (SDXL)"
KIND_MODEL = {
    "char": "AlbedoBase XL (SDXL)",
    "portrait": "AlbedoBase XL (SDXL)",
    "enemy": "Z-Image-Turbo",          # AlbedoBase путал сюжет (сосулька/снежный ком); Z-Image точнее
    "boss": "Z-Image-Turbo",           # AlbedoBase нарисовал робота/огра вместо снеговика
    "prop": "AlbedoBase XL (SDXL)",
    "icon": "AlbedoBase XL (SDXL)",
    "tex": "AlbedoBase XL (SDXL)",     # SD-модели умеют tiling=true (настоящая бесшовность)
    "bg": "AlbedoBase XL (SDXL)",
    "bg_mid": "Z-Image-Turbo",         # AlbedoBase рисует цельную тёмную сцену вместо силуэтов на белом
    "scene": "Z-Image-Turbo",          # сюжетные сцены: нужна точность (Балауса, Жалмауыз, алтыбақан...)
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


PROP_PREFIX = "pixel art game prop sprite, "
MONSTER_TAIL = ", winter creature made of snow and ice, menacing but stylized"
WHITE_TAIL = ", isolated on plain flat white background"


def item_text(e):
    p = e["prompt"]
    for pre in (ICO_PREFIX, PRJ_PREFIX):
        if p.startswith(pre):
            return p[len(pre):]
    if "monster: " in p:
        return p.split("monster: ", 1)[1]
    if p.startswith(PROP_PREFIX):
        p = p[len(PROP_PREFIX):]
        return p.replace(WHITE_TAIL, "")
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
        sheets.append(dict(id="sheet_proj_01", kind="sheet", item_kind="proj", items=proj, rows=2, cols=4, w=1280, h=640,
                           texts=PROJ_TEXTS))
    # враги биомов 2–7 (биом 1 уже сделан поштучно): по 4 (2×2, 512 px на ячейку), остаток 3 -> 1×3, 2 -> 1×2
    groups = {}
    eb = {k: v.get("biome") for k, v in json.load(open(f"{R}/data/enemies.json")).items()}
    for i in ids:
        if kind[i] == "enemy" and eb.get(i) in ENEMY_SHEET_GROUPS:
            groups.setdefault(eb[i], []).append(i)
    for g in sorted(groups):
        lst = groups[g]
        n = 0
        while n < len(lst):
            rest = len(lst) - n
            take = 4 if rest >= 4 and rest != 5 else (3 if rest >= 3 else rest)
            chunk = lst[n:n + take]
            if len(chunk) == 1:
                break  # одиночка генерируется отдельно
            rows, cols, w, h = {4: (2, 2, 1024, 1024), 3: (1, 3, 1536, 512), 2: (1, 2, 1024, 512)}[len(chunk)]
            sheets.append(dict(id=f"sheet_enemy_{ENEMY_SHEET_GROUPS[g]}_{n // 4 + 1}", kind="sheet", item_kind="enemy",
                               items=chunk, rows=rows, cols=cols, w=w, h=h))
            n += take
    # листы-исправления: предметы, которые не получились на основных листах, с более явными описаниями
    for fx in FIX_SHEETS:
        its = [i for i in fx["items"] if i in kind]
        if its:
            sheets.append(dict(fx, kind="sheet", items=its))
    # пропсы, которые ещё не сделаны (по биомам, хаб и финал): листами по 4/3
    for k, chunk in enumerate(PROP_SHEETS):
        chunk = [i for i in chunk if i in kind]
        if len(chunk) < 2:
            continue
        rows, cols, w, h = {4: (2, 2, 1024, 1024), 3: (1, 3, 1536, 512), 2: (1, 2, 1024, 512)}[len(chunk)]
        sheets.append(dict(id=f"sheet_props_{k + 1:02d}", kind="sheet", item_kind="prop", items=chunk,
                           rows=rows, cols=cols, w=w, h=h, texts={i: PROP_TEXTS[i] for i in chunk if i in PROP_TEXTS}))
    return sheets


# фон листов: белый (по умолчанию для иконок) или хромакей — для листов с белыми предметами/существами
BG_PHRASE = {"white": "a plain white background",
             "green": "a plain flat solid bright green background (chroma key green)",
             "magenta": "a plain flat solid bright magenta background (chroma key magenta)"}
# первая попытка листа снарядов (4x2, слово «projectiles») дала 9 одинаковых кристаллов — описываем предметы явно
PROJ_TEXTS = {
    "proj_arrow": "a long thin wooden arrow lying horizontally, grey feather fletching on its left end and a steel arrowhead on its right end",
    "proj_bolt": "a short thick wooden crossbow bolt lying horizontally, with a heavy iron tip on its right end",
    "proj_stone": "a small round grey pebble stone",
    "proj_ice_arrow": "a long thin arrow made of translucent light blue ice lying horizontally, its icy tip on the right end",
    "proj_snowball": "a round white snowball",
    "proj_icicle": "a long sharp light blue icicle lying horizontally with its point to the right",
    "proj_note": "a glowing light blue musical eighth note",
    "proj_claw": "a curved copper claw blade like a long witch fingernail, lying horizontally with its sharp point to the right",
}

SHEET_BG = {"sheet_icons_06": "magenta", "sheet_icons_07": "magenta", "sheet_icons_08": "green", "sheet_proj_01": "green",
            "sheet_proj_02": "green", "sheet_proj_03": "green"}


def sheet_bg(sh):
    if sh["id"] in SHEET_BG:
        return SHEET_BG[sh["id"]]
    return "green" if sh["item_kind"] in ("enemy", "prop") else "white"


FIX_SHEETS = [
    dict(id="sheet_icons_fix1", item_kind="icon", rows=4, cols=4, w=1024, h=1024,
         items=["weapons_soyyl", "weapons_buzau_qamshy", "weapons_qanzhar", "weapons_quryq",
                "weapons_mergen_sadaq", "weapons_ush_zhebe", "weapons_shapshan_sadaq", "weapons_arbalet",
                "weapons_sapan", "weapons_laqtyru_nayza", "weapons_bumerang", "skills_berkut",
                "skills_uly_tiken", "skills_qobyz_saryny", "bata_tuyaq", "skills_kun_tasy"],
         texts={"weapons_soyyl": "a long straight wooden shepherd's fighting staff with a dark leather-wrapped grip",
                "weapons_buzau_qamshy": "a braided leather whip whose long tip is burning with bright orange fire",
                "weapons_qanzhar": "one ornate curved dagger with a golden hilt, its blade dripping with bright green poison",
                "weapons_quryq": "a long wooden pole with a rope lasso loop tied to its top end",
                "weapons_mergen_sadaq": "a tall elegant wooden longbow with a taut string, decorated with small white feathers",
                "weapons_ush_zhebe": "a wooden bow with three arrows nocked on its string at the same time",
                "weapons_shapshan_sadaq": "a small short curved wooden bow with a string and no arrow",
                "weapons_arbalet": "a wooden crossbow shown from the side with a loaded bolt",
                "weapons_sapan": "a forked wooden slingshot with a leather pouch strap",
                "weapons_laqtyru_nayza": "a short throwing javelin with a small steel tip",
                "weapons_bumerang": "a curved wooden boomerang bent in the middle",
                "skills_berkut": "a golden eagle with wide spread wings seen from the front",
                "skills_uly_tiken": "a small pile of spiky green poisonous thorns",
                "skills_qobyz_saryny": "a kobyz bowed string instrument with blue musical notes swirling around it",
                "bata_tuyaq": "a horse hoof with an iron horseshoe",
                "skills_kun_tasy": "a bright yellow glowing crystal shining like a small sun"}),
    # fix1 (4×4) снова перепутал половину предметов -> оставшиеся по 4 штуки (2×2, 512 px на ячейку)
    dict(id="sheet_icons_fix2", item_kind="icon", rows=2, cols=2, w=1024, h=1024,
         items=["weapons_buzau_qamshy", "weapons_arbalet", "weapons_sapan", "weapons_bumerang"],
         texts={"weapons_buzau_qamshy": "a long braided brown leather whip with a wooden handle, the end of the whip is burning with bright orange flames",
                "weapons_arbalet": "a wooden crossbow seen from the side: a horizontal wooden stock with a short steel bow mounted across its front end and a loaded bolt",
                "weapons_sapan": "a Y-shaped forked wooden slingshot with a red rubber band and a leather pouch",
                "weapons_bumerang": "a V-shaped curved wooden boomerang with a painted red stripe"}),
    dict(id="sheet_icons_fix3", item_kind="icon", rows=2, cols=2, w=1024, h=1024,
         items=["skills_berkut", "skills_uly_tiken", "skills_qobyz_saryny", "bata_tuyaq"],
         texts={"skills_berkut": "a golden eagle with wide spread wings and sharp talons, seen from the front",
                "skills_uly_tiken": "a small cluster of sharp green thorny spikes (caltrops) dripping purple poison",
                "skills_qobyz_saryny": "a kobyz, a Kazakh two-stringed bowed wooden instrument with a round body and a long neck, with blue musical notes floating around it",
                "bata_tuyaq": "a brown horse hoof with a shiny iron horseshoe nailed to its bottom"}),
    # снаряды: лист 4×2 дважды не получился (9 одинаковых кристаллов, потом патроны) — два листа 2×2
    dict(id="sheet_proj_02", item_kind="proj", rows=2, cols=2, w=1024, h=1024,
         items=["proj_arrow", "proj_bolt", "proj_stone", "proj_ice_arrow"],
         texts={k: PROJ_TEXTS[k] for k in ["proj_arrow", "proj_bolt", "proj_stone", "proj_ice_arrow"]}),
    dict(id="sheet_proj_03", item_kind="proj", rows=2, cols=2, w=1024, h=1024,
         items=["proj_snowball", "proj_icicle", "proj_note", "proj_claw"],
         texts={k: PROJ_TEXTS[k] for k in ["proj_snowball", "proj_icicle", "proj_note", "proj_claw"]}),
    # в fix3 вместо копыта вышла целая лошадь; метательное копьё из первого листа пёстрое, как ракета
    dict(id="sheet_icons_fix4", item_kind="icon", rows=1, cols=2, w=1024, h=512,
         items=["bata_tuyaq", "weapons_laqtyru_nayza"],
         texts={"bata_tuyaq": "one single horse leg below the knee with a brown hoof and a shiny iron horseshoe, "
                              "kicking, only the lower leg and hoof, no horse body",
                "weapons_laqtyru_nayza": "a short wooden throwing javelin with a steel leaf-shaped tip and a red "
                                         "cloth ribbon tied below the tip, lying diagonally"}),
]

ENEMY_SHEET_GROUPS = {2: "tuz", 3: "diirmen", 4: "dala", 5: "shatqal", 6: "zhailau", 7: "saray"}  # биом -> имя листа
PROP_TEXTS = {
    "prop_balbal": "an ancient turkic stone balbal statue: an upright grey stone slab carved with a stern face and two hands holding a cup",
    "prop_petroglyph": "a large flat brown rock with ancient petroglyph carvings of deer and hunters",
    "prop_kokzhal_ally": "a friendly ghostly blue spirit wolf with small ice crystals along its back, running",
    "prop_cloud_pillar": "a white marble pillar wrapped in soft white clouds",
    "prop_ice_pillar": "a tall purple ice palace pillar with a carved crystal top",
    "prop_kazan": "a big black iron cauldron kazan standing over a small campfire",
    "prop_altybaqan": "a kazakh altybakan swing: two tall wooden A-frame posts joined by a top beam, a rope swing seat hanging in the middle, decorated with colorful ribbons",
}
PROP_SHEETS = [["prop_yurt", "prop_mill", "prop_haystack", "prop_frozen_tree"],
               ["prop_balbal", "prop_petroglyph", "prop_kokzhal_ally", "prop_cloud_pillar"],
               ["prop_ice_pillar", "prop_kazan", "prop_altybaqan"]]


def sheet_prompt(sh, man):
    items = [sh.get("texts", {}).get(i) or item_text(man[i]) for i in sh["items"]]
    rows, cols = sh["rows"], sh["cols"]
    n = len(items)
    if sh["item_kind"] == "enemy":
        grid = (f"arranged in a grid of {rows} rows and {cols} columns" if rows > 1 else f"standing side by side in one row")
        head = (f"A sprite sheet of {n} different pixel art monster sprites for a 2D side-scrolling game, {grid}, "
                f"on {BG_PHRASE[sheet_bg(sh)]}. Each monster is shown in side view facing right, full body, a single separate "
                f"creature centered in its own cell with plenty of empty space around it; the monsters do not touch "
                f"or overlap, no ground, no shadows.")
    elif sh["item_kind"] == "prop":
        grid = (f"arranged in a grid of {rows} rows and {cols} columns" if rows > 1 else f"standing side by side in one row")
        head = (f"A sprite sheet of {n} different pixel art game props (objects) for a 2D side-scrolling game, {grid}, "
                f"on {BG_PHRASE[sheet_bg(sh)]}. Each object is shown in side view, whole and complete, a single separate "
                f"object centered in its own cell with plenty of empty space around it; the objects do not touch "
                f"or overlap, no ground, no shadows.")
    elif sh["item_kind"] == "proj":
        # слово «ammunition» Z-Image понимает как патроны (второй лист вышел из гильз) — не используем
        grid = (f"arranged in a grid of {rows} rows and {cols} columns" if rows > 1 else f"lying side by side in one row")
        head = (f"A sprite sheet of {n} different pixel art game objects for a 2D side-scrolling game (things that are "
                f"shot or thrown in battle), {grid}, on {BG_PHRASE[sheet_bg(sh)]}. Every long object lies horizontally "
                f"and points to the right. Each object is a single separate object centered in its own cell with plenty "
                f"of empty space around it; the objects do not touch or overlap, no ground, no shadows.")
    else:
        head = (f"A sprite sheet of {n} different pixel art game item icons arranged in a {cols}x{rows} grid ({rows} rows of {cols}) "
                f"on {BG_PHRASE[sheet_bg(sh)]}. Each icon is a single separate object centered in its own cell with plenty of empty "
                f"space around it; the icons do not touch or overlap.")
    parts = []
    if sh["item_kind"] == "enemy":
        items = [x.replace(MONSTER_TAIL, "") for x in items]
        head += " All of them are winter creatures made of snow and ice, menacing but stylized."
    if sh["item_kind"] in ("enemy", "prop", "proj") and (rows, cols) in ((2, 2), (1, 3), (1, 2)):
        names = {(2, 2): ["Top left", "Top right", "Bottom left", "Bottom right"],
                 (1, 3): ["Left", "Center", "Right"], (1, 2): ["Left", "Right"]}[(rows, cols)]
        for nm, it in zip(names, items):
            parts.append(f"{nm}: {it}.")
        rows = 0
    elif rows == 1:
        parts.append("Left to right: " + "; ".join(items) + ".")
        rows = 0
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
    if sh["item_kind"] in ("enemy", "prop", "proj"):
        tail = ("Retro 16-bit game sprite style, bold readable silhouettes, vibrant colors, clean dark outlines, flat shading. "
                "No text, no numbers, no labels, no grid lines, no frames, no borders.")
    else:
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
    """Порядок генерации (указания координатора, 2026-12-14; второе указание — с группы 10):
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
    for pref in ("weapons_", "skills_", "bata_", "food_", "ingr_", "rune_", "misc_", "ornament"):
        for i in ids:
            if i.startswith(pref) and kind[i] == "icon":
                put(i, "07")
    for i in ids:
        if kind[i] == "icon":
            put(i, "07")
    for i in ["bg_yurt", "bg_aul", "bg_passage", "tex_felt"]:
        put(i, "08")
    # --- порядок координатора (2026-12-14, 3-е указание): тайлы -> дальние фоны -> боссы -> враги ->
    # сцены -> средние слои -> пропсы и снаряды -> титул
    # 10: тайлы биомов 2–7 (dala первой — её стены использует и проход между биомами)
    for n in [4, 2, 3, 5, 6, 7]:
        b = biomes[n - 1]
        put(f"tex_{b['id']}", "10")
        put(f"back_{b['id']}", "10")
    # 11: дальние фоны
    for n in range(2, 8):
        put(f"far_{biomes[n - 1]['id']}", "11")
    # 12: боссы
    for n in range(2, 8):
        b = biomes[n - 1]
        put(b["boss"], "12")
        if b["boss"] == "zhalmauyz":
            put("zhalmauyz_p2", "12")
    # 13: враги биомов 2–7
    for n in range(2, 8):
        for i, e in enemies.items():
            if e.get("biome") == n:
                put(i, "13")
    # 14: сцены (у них есть запасной коллаж в игре, поэтому после врагов)
    for i in ids:
        if kind[i] == "scene" and i != "title":
            put(i, "14")
    # 4-е указание координатора (07:06): сцены -> пропсы -> снаряды -> средние слои -> титул
    # 15: пропсы (хаб, биомы, финал)
    for i in PROP_HUB + list(PROP_BIOME) + PROP_FINAL:
        put(i, "15")
    # 16: снаряды
    for i in ids:
        if kind[i] == "proj":
            put(i, "16")
    # 17: средние слои параллакса
    for n in range(2, 8):
        put(f"mid_{biomes[n - 1]['id']}", "17")
    # 18: титул; иконка приложения (уже готова)
    put("title", "18")
    put("app_icon", "18")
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
        p += ", single subject only, entire figure visible with empty margin around it, clean flat colors, crisp edges"
        neg = f"{neg}, {NEG_EXTRA['sprite']}"
    elif kind == "portrait":
        p += ", single character only, head and shoulders, clean flat colors, crisp edges"
        neg = f"{neg}, {NEG_EXTRA['sprite']}"
    elif kind == "icon":
        p += ", one single item only, whole object visible with empty margin around it, clean flat colors, crisp edges"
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
    # одиночные враги/боссы на Z-Image: зелёный хромакей (белые снежные существа на белом теряются)
    if kind in ("enemy", "boss") and model == "Z-Image-Turbo":
        p = p.replace("isolated on plain flat white background", "isolated on a plain flat solid bright green background")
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
