"""Строит assets/art_manifest.json — список всех картинок, которые генерирует нейросеть."""
import json, os
R = os.path.dirname(os.path.abspath(__file__)) + "/../.."
D = lambda f: json.load(open(f"{R}/data/{f}"))
NEG = "text, letters, words, watermark, signature, logo, frame, border, blurry, jpeg artifacts, cropped, multiple views, collage, grid, nsfw, gore, blood"
SPR = "pixel art game sprite, 16-bit style, side view, full body, facing right, bold readable silhouette, vibrant colors, centered, isolated on plain flat white background"
ICO = "pixel art game item icon, single object centered, bold simple shape, vibrant colors, isolated on plain flat white background"
M = []
def add(id, kind, out, prompt, **kw):
    e = {"id": id, "kind": kind, "out": out, "prompt": prompt, "negative": NEG}
    e.update(kw); M.append(e)

# --- Героиня (для cut-out анимации) ---
add("hero", "char", "assets/sprites/hero/hero.png",
    "pixel art game sprite, side view, full body, facing right, cute 10 year old kazakh girl Balausa, round red embroidered taqiya cap with a tuft of white owl feathers on top, "
    "red velvet kamzol vest with golden kazakh ornament over long white shirt, dark blue trousers, soft red boots, one long black braid hanging down her back, "
    "standing straight in neutral pose, arms hanging slightly away from body, legs slightly apart, isolated on plain flat white background",
    target_h=44, variants=4)
for id, d in [("kydyr", "wise old kazakh man Kydyr ata with long white beard, white robe and white felt hat, wooden staff, kind face, gentle glow"),
              ("aldar", "cunning cheerful kazakh trickster merchant Aldar Kose, beardless young man, patched colorful chapan robe, fur hat, sly smile"),
              ("usta", "strong kazakh blacksmith with leather apron, mustache, holding hammer, sleeves rolled up")]:
    add(id, "char", f"assets/sprites/npc/{id}.png", f"{SPR}, {d}", target_h=48, variants=2)
    add(id+"_portrait", "portrait", f"assets/portraits/{id}.png",
        f"pixel art character portrait bust, {d}, facing viewer, warm lighting, isolated on plain flat white background", target=96, variants=2)
add("balausa_portrait", "portrait", "assets/portraits/balausa.png",
    "pixel art character portrait bust, cute 10 year old kazakh girl, round red embroidered taqiya cap with white owl feathers, red vest with gold ornament, black braid, brave smile, isolated on plain flat white background", target=96, variants=2)

# --- Враги ---
SIZE = {"xs": 14, "s": 22, "m": 32, "l": 46}
for id, e in D("enemies.json").items():
    add(id, "enemy", f"assets/sprites/enemies/{id}.png",
        f"{SPR}, monster: {e['art']}, winter creature made of snow and ice, menacing but stylized", target_h=SIZE[e["size"]], variants=1)
# --- Боссы ---
for id, b in D("bosses.json").items():
    add(id, "boss", f"assets/sprites/bosses/{id}.png", f"{SPR}, huge boss monster: {b['art']}, epic, detailed", target_h=120 if id != "aidahar" else 110, variants=2)
add("zhalmauyz_p2", "boss", "assets/sprites/bosses/zhalmauyz_p2.png",
    f"{SPR}, huge boss monster: seven-headed ice serpent dragon form of an evil witch, purple and ice blue, seven snake heads, epic", target_h=140, variants=2)

# --- Иконки ---
for f, folder in [("weapons.json", "weapons"), ("skills.json", "skills"), ("batas.json", "bata")]:
    for id, w in D(f).items():
        add(f"{folder}_{id}", "icon", f"assets/icons/{folder}/{id}.png", f"{ICO}, {w['art']}", target=24)
for id, a in [("baishesh", "magic blooming spring flower with green vine sprout"), ("tulpar", "golden winged horse hoof"),
              ("barys", "snow leopard claw"), ("samuryq", "glowing golden phoenix feather"),
              ("shanyraq", "kazakh yurt crown shanyraq wooden circle glowing"), ("temirqazyq", "bright north star with compass")]:
    add(f"rune_{id}", "icon", f"assets/icons/runes/{id}.png", f"{ICO}, magic rune stone glowing with symbol of {a}", target=24)
for id, a in [("su", "bowl of clear spring water"), ("tuz", "pile of white salt crystals"), ("un", "small sack of flour"),
              ("dan", "handful of golden wheat grains"), ("et", "piece of dried meat"), ("sut", "wooden bowl of milk"), ("mai", "golden butter in small dish")]:
    add(f"ingr_{id}", "icon", f"assets/icons/ingredients/{id}.png", f"{ICO}, {a}, glowing magical ingredient", target=24)
for id, a in [("bauyrsaq", "golden fried dough balls baursak"), ("qurt", "white dried cheese balls kurt"), ("qazy", "kazakh horse meat sausage kazy slices"),
              ("shuzhyq", "smoked sausage"), ("kespe", "bowl of noodle soup")]:
    add(f"food_{id}", "icon", f"assets/icons/food/{id}.png", f"{ICO}, {a}", target=24)
for id, a in [("tenge", "shiny gold coin with ornament"), ("nur", "glowing white blue light orb spirit"), ("ornek", "rolled parchment blueprint scroll with kazakh ornament"),
              ("flask", "kazakh porcelain teapot with blue pattern"), ("tumar", "triangular amulet tumar with ornament"), ("key", "ornate golden key"),
              ("bag", "mysterious cloth sack tied with rope")]:
    add(f"misc_{id}", "icon", f"assets/icons/misc/{id}.png", f"{ICO}, {a}", target=24)

# --- Тайлы-текстуры ---
for b in D("biomes.json"):
    add(f"tex_{b['id']}", "tex", f"assets/tiles/{b['id']}_wall.png", f"seamless tileable texture, pixel art, {b['art_tex']}, top down flat, game tileset", target=64)
    add(f"back_{b['id']}", "tex", f"assets/tiles/{b['id']}_back.png", f"seamless tileable texture, pixel art, {b['art_back']}, dark, low contrast, game background tileset", target=64)
    add(f"far_{b['id']}", "bg", f"assets/bg/{b['id']}_far.png", f"pixel art game background, wide landscape, {b['art_far']}, atmospheric depth, no characters", w=960, h=360)
    add(f"mid_{b['id']}", "bg_mid", f"assets/bg/{b['id']}_mid.png",
        f"pixel art game parallax layer, silhouettes of foreground scenery for {b['art_far']}, dark shapes at the bottom, isolated on plain flat white background", w=960, h=360)
add("tex_wood", "tex", "assets/tiles/wood.png", "seamless tileable texture, pixel art, horizontal wooden planks, warm brown", target=64)
add("tex_felt", "tex", "assets/tiles/felt.png", "seamless tileable texture, pixel art, kazakh felt carpet with red and white ornament", target=64)
add("bg_yurt", "bg", "assets/bg/yurt_in.png", "pixel art game background, interior of a cozy kazakh yurt, wooden lattice walls, colorful felt carpets, dombra on wall, warm stove light, winter night", w=960, h=360)
add("bg_passage", "bg", "assets/bg/passage.png", "pixel art game background, quiet snowy campfire place on a hill under starry sky, old sacred tree with ribbons, distant mountains", w=960, h=360)
add("bg_aul", "bg", "assets/bg/aul.png", "pixel art game background, kazakh village aul in winter night with yurts covered in snow, frozen, blue moonlight", w=960, h=360)

# --- Пропсы ---
for id, a, h in [("chest", "wooden chest with kazakh ornament and iron bands", 20), ("chest_cursed", "wooden chest wrapped in purple glowing chains with a skull", 20),
                 ("shop", "colorful merchant cart stall with goods and small canopy", 48), ("forge", "blacksmith anvil with glowing forge fire", 32),
                 ("exit_gate", "magic arch gate made of ice and wood with glowing light inside", 64), ("tan_door", "golden door with sunrise ornament", 48),
                 ("tan_door_closed", "door covered in thick ice, closed", 48), ("pedestal", "small stone pedestal altar with ornament", 16),
                 ("balbal", "ancient turkic stone balbal statue with carved face", 40), ("petroglyph", "large flat rock with ancient petroglyph carvings of deer and hunters", 36),
                 ("yurt", "white kazakh yurt with red ornament door, snow on top", 72), ("kazan", "big black cauldron kazan on fire", 28),
                 ("altybaqan", "kazakh swing altybakan wooden frame with ribbons", 64), ("torch", "wall torch with warm flame", 20), ("lantern", "hanging oil lantern", 18),
                 ("ice_crystals", "cluster of blue ice crystals", 24), ("frozen_tree", "small frozen tree covered in ice", 48), ("mill", "old wooden windmill", 96),
                 ("haystack", "frosty haystack", 24), ("cloud_pillar", "white marble pillar with clouds", 64), ("ice_pillar", "purple ice palace pillar", 80),
                 ("shanyraq_tp", "glowing magic circle made of yurt crown shanyraq lying on ground", 20), ("vine", "green spring vine with small leaves, vertical", 48),
                 ("spikes", "row of sharp icicle spikes pointing up", 12), ("frozen_villager", "kazakh villager frozen inside block of ice, sleeping", 44),
                 ("ladder", "wooden ladder vertical", 48), ("breakable", "cracked stone block with cracks", 16), ("kokzhal_ally", "ghostly blue spirit wolf running", 30)]:
    add(f"prop_{id}", "prop", f"assets/props/{id}.png", f"pixel art game prop sprite, {a}, isolated on plain flat white background", target_h=h)

# --- Сцены ---
SC = "pixel art illustration, cinematic, storybook, kazakh folklore fairy tale, no text"
scenes = [
 ("intro1", "night before Nauryz, kazakh village with yurts, a terrible old witch with glowing purple eyes flying over and stealing seven glowing ingredients"),
 ("intro2", "the steppe frozen in eternal winter, people of the village frozen in ice, blizzard, blue night"),
 ("intro3", "a little kazakh girl in a red vest and taqiya cap with white owl feathers waking up, the owl feather glowing warmly protecting her from frost, inside a yurt"),
 ("intro4", "the little girl stepping out of the yurt into the frozen steppe, old wise man with white beard and staff pointing to the far mountains"),
 ("trans1", "the girl holding a glowing bowl of spring water, ice cave melting behind her"),
 ("trans2", "the girl holding glowing salt crystals, defeated giant sleeping in salt mine"),
 ("trans3", "the girl with a sack of flour leaving an old village with a windmill at dawn"),
 ("trans4", "the girl holding golden wheat on snowy steppe with stone balbal statues, blizzard calming"),
 ("trans5", "the girl and a great blue wolf standing together on a mountain, friendship"),
 ("trans6", "the girl holding a bowl of milk on a plateau above clouds with white mares"),
 ("final1", "the witch defeated, ice palace shattering into spring light, the girl holding golden butter"),
 ("final2", "the kazakh village waking up, ice melting, people hugging, first spring flowers on the steppe, sunrise"),
 ("final3", "big cauldron of nauryz kozhe soup, villagers gathering around, bowls, steam, festive"),
 ("final4", "children swinging on altybakan swing, festive kazakh yurts, colorful ribbons, spring"),
 ("final5", "old man playing dombra by the yurt, the girl dancing, sunrise over spring steppe, celebration of Nauryz"),
]
for id, a in scenes:
    add(f"scene_{id}", "scene", f"assets/scenes/{id}.png", f"{SC}, {a}", w=640, h=360, variants=2)
add("title", "scene", "assets/ui/title.png", f"{SC}, epic key art, little kazakh girl with owl feather taqiya and red vest standing on a snowy hill looking at a distant ice palace, steppe, aurora, spring flowers breaking through the snow", w=640, h=360, variants=3)
add("app_icon", "appicon", "assets/ui/icon.png", "pixel art app icon, cute kazakh girl face with red taqiya cap and white owl feathers, bright blue background, centered, bold", w=512, h=512, variants=3)
add("ornament", "icon", "assets/ui/ornament.png", f"{ICO}, kazakh koshkar muiz ram horn ornament symbol, gold", target=32)

# --- Снаряды (генерируются одним листом; вид сбоку, направлены вправо; box_w×box_h — рамка вписывания) ---
PRJ = "pixel art game projectile sprite, side view, lying horizontally and pointing to the right, isolated on plain flat white background"
for id, a, bw, bh in [("arrow", "wooden arrow with feather fletching", 20, 7), ("bolt", "short crossbow bolt with metal tip", 16, 7),
                      ("stone", "small round grey sling stone", 8, 8), ("ice_arrow", "arrow made of blue ice crystal", 20, 7),
                      ("snowball", "round white snowball", 10, 10), ("icicle", "sharp blue icicle with its point to the right", 16, 7),
                      ("note", "glowing light blue musical note with a small sound wave", 12, 12),
                      ("claw", "curved copper witch claw blade with its sharp point to the right", 12, 8)]:
    add(f"proj_{id}", "proj", f"assets/sprites/proj/{id}.png", f"{PRJ}, {a}", box_w=bw, box_h=bh)
json.dump(M, open(f"{R}/assets/art_manifest.json", "w"), ensure_ascii=False, indent=1)
print(len(M), "entries")
