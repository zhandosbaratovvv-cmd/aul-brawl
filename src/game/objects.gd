class_name Obj
extends Node2D
## Объекты уровня: сундуки, тұмары, лавка, NPC, выходы, двери, ростки, телепорты,
## лор-камни, испытания, свет, декор, подбираемые теңге/нұр/еда/предметы/өрнек/руны/ингредиенты.

const T := 16
const FOOD := {"bauyrsaq": ["Бауырсақ", 0.15], "qurt": ["Құрт", 0.25], "qazy": ["Қазы", 0.45],
	"shuzhyq": ["Шұжық", 0.30], "kespe": ["Кеспе", 0.60]}
const PICKUPS := ["coin", "nur", "food", "blueprint", "rune", "ingredient"]

var level: Level
var kind := ""
var data := {}
var removed := false
var spr: Sprite2D
var spr2: Sprite2D
var label: Label
var glow: Sprite2D
var vel := Vector2.ZERO
var phys := false
var t := 0.0
var used := false
var iw := 22.0
var ih := 26.0
var bob := 0.0
var barrier_cells: Array = []
var linked: Array = []

static var _glow_tex: Texture2D

static func make(k: String, d: Dictionary) -> Obj:
	var o := Obj.new()
	o.kind = k
	o.data = d
	return o

static func make_food(fid: String) -> Obj:
	return make("food", {"food": fid})

static func glow_tex() -> Texture2D:
	if _glow_tex == null:
		var g := GradientTexture2D.new()
		g.width = 64
		g.height = 64
		g.fill = GradientTexture2D.FILL_RADIAL
		g.fill_from = Vector2(0.5, 0.5)
		g.fill_to = Vector2(1.0, 0.5)
		var gr := Gradient.new()
		gr.set_color(0, Color(1, 1, 1, 0.55))
		gr.set_color(1, Color(1, 1, 1, 0.0))
		g.gradient = gr
		_glow_tex = g
	return _glow_tex

func _sprite(path: String, sc := 1.0, bottom := true) -> Sprite2D:
	var s := Sprite2D.new()
	var tx: Texture2D = G.tex(path)
	s.texture = tx
	s.scale = Vector2(sc, sc)
	if tx and bottom:
		s.offset = Vector2(0, -tx.get_height() * 0.5)
	add_child(s)
	if tx == null and OS.is_debug_build():
		# заглушка до прихода картинки (только в отладочной сборке): пустой спрайт + подпись
		var lb := Label.new()
		lb.text = kind
		lb.add_theme_font_size_override("font_size", 8)
		lb.position = Vector2(-12, -18)
		add_child(lb)
	return s

func _add_glow(col: Color, size := 1.0) -> void:
	glow = Sprite2D.new()
	glow.texture = glow_tex()
	glow.modulate = col
	glow.scale = Vector2(size, size)
	var m := CanvasItemMaterial.new()
	m.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	glow.material = m
	glow.z_index = -1
	glow.position = Vector2(0, -10)
	add_child(glow)

func _price_label(txt: String, col := Color.WHITE, dy := 0.0) -> void:
	label = Label.new()
	label.text = txt
	label.add_theme_color_override("font_color", col)
	label.add_theme_color_override("font_outline_color", Color("1b1a2e"))
	label.add_theme_constant_override("outline_size", 4)
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.size = Vector2(60, 16)
	label.position = Vector2(-30, -44 + dy)
	add_child(label)

func _ready() -> void:
	match kind:
		"chest":
			spr = _sprite("res://assets/props/chest.png")
		"sandyq":
			spr = _sprite("res://assets/props/chest.png")
			spr.modulate = Color(1.0, 0.86, 0.8)
		"cursed":
			spr = _sprite("res://assets/props/chest_cursed.png")
			_add_glow(Color("9550a8"), 0.9)
		"tumar":
			spr2 = _sprite("res://assets/props/pedestal.png")
			spr = _sprite("res://assets/icons/misc/tumar.png", 1.0, false)
			spr.position = Vector2(0, -26)
			_add_glow(Color("eebd47"), 0.8)
			glow.position = Vector2(0, -26)
		"kydyr", "usta", "aldar":
			spr = _sprite("res://assets/sprites/npc/%s.png" % kind)
			iw = 40
		"shop_item", "item_drop":
			if kind == "shop_item": spr2 = _sprite("res://assets/props/pedestal.png")
			var it: Dictionary = data["item"]
			spr = _sprite(_item_icon(it), 1.0, false)
			spr.position = Vector2(0, -24 if kind == "shop_item" else -12)
			var qc: Color = [Color("c8d0e8"), Color("74c96a"), Color("4aa3df"), Color("eebd47")][int(it["q"])]
			_add_glow(qc, 0.7)
			glow.position = spr.position
			# соседние ценники — на разной высоте, чтобы не налезали
			if kind == "shop_item": _price_label("%d ₸" % int(data["price"]), G.COLOR_GOLD, -12.0 * (int(data.get("slot", 0)) % 2))
		"shop_food":
			spr2 = _sprite("res://assets/props/pedestal.png")
			spr = _sprite("res://assets/icons/food/%s.png" % data["food"], 1.0, false)
			spr.position = Vector2(0, -24)
			_price_label("%d ₸" % int(data["price"]), G.COLOR_GOLD)
		"exit":
			spr = _sprite("res://assets/props/exit_gate.png")
			iw = 30
			ih = 50
			_add_glow(Color("ffd890"), 1.4)
			glow.position = Vector2(0, -32)
		"altexit":
			spr = _sprite("res://assets/props/exit_gate.png")
			spr.modulate = Color(0.75, 0.7, 1.0)
			iw = 30
			ih = 50
			_add_glow(Color("9a80ff"), 1.4)
			glow.position = Vector2(0, -32)
		"tandoor":
			var open := float(G.run.get("time", 0.0)) <= float(data["limit"])
			data["open"] = open
			spr = _sprite("res://assets/props/tan_door.png" if open else "res://assets/props/tan_door_closed.png")
			if not open: _make_barrier()
			else:
				_add_glow(Color("ffc860"), 1.2)
				glow.position = Vector2(0, -24)
				_price_label(G.fmt_time(float(data["limit"]) - float(G.run.get("time", 0.0))), Color("ffc860"))
				label.position = Vector2(-30, -66)
			iw = 30
			ih = 48
		"sprout":
			spr = _sprite("res://assets/props/vine.png", 0.5)
			spr.region_enabled = true
			var tx: Texture2D = spr.texture
			if tx:
				spr.region_rect = Rect2(0, tx.get_height() - 24, tx.get_width(), 24)
				spr.offset = Vector2(0, -12)
		"teleport":
			spr = _sprite("res://assets/props/shanyraq_tp.png")
			_add_glow(Color("80c8ff"), 0.8)
		"lore":
			spr = _sprite("res://assets/props/balbal.png" if int(data.get("biome", 0)) % 2 == 0 else "res://assets/props/petroglyph.png")
			iw = 30
		"challenge":
			spr2 = _sprite("res://assets/props/pedestal.png")
			spr = _sprite("res://assets/icons/misc/key.png", 1.0, false)
			spr.position = Vector2(0, -26)
			_add_glow(Color("e8614a"), 0.8)
			glow.position = spr.position
		"light":
			var indoor := true
			spr = _sprite("res://assets/props/lantern.png" if indoor and level.biome_id in ["saray", "hub", "zhailau"] else "res://assets/props/torch.png", 1.0, false)
			_add_glow(Color("ffb050"), 1.6)
			glow.position = Vector2.ZERO
		"deco":
			var list := _deco_list(data["biome"])
			if list.is_empty():
				removed = true
				return
			# первый из списка (начиная со случайного), которому хватает места: крупный декор
			# (юрта, мельница) не должен залезать в стены и потолок
			var p := ""
			for k in list.size():
				var cand: String = list[(int(data["i"]) + k) % list.size()]
				var tx0: Texture2D = G.tex(cand)
				if tx0 == null: continue
				var w0 := float(tx0.get_width())
				var h0 := float(tx0.get_height())
				if data["biome"] == "hub" or not level.rect_solid(Rect2(position.x - w0 * 0.5 + 2.0, position.y - h0 + 2.0, w0 - 4.0, h0 - 4.0)):
					p = cand
					break
			if p == "":
				removed = true
				return
			spr = _sprite(p)
			spr.modulate = Color(0.85, 0.85, 0.92)
			z_index = -2
		"coin":
			spr = _sprite("res://assets/icons/misc/tenge.png", 0.5, false)
			phys = true
			vel = Vector2(randf_range(-90, 90), randf_range(-220, -120))
		"nur":
			spr = _sprite("res://assets/icons/misc/nur.png", 0.5, false)
			_add_glow(Color("a8e6f0"), 0.4)
			glow.position = Vector2.ZERO
			vel = Vector2(randf_range(-70, 70), randf_range(-160, -80))
		"food":
			spr = _sprite("res://assets/icons/food/%s.png" % data["food"], 0.75, false)
			phys = true
			vel = Vector2(randf_range(-40, 40), -160)
		"blueprint":
			spr = _sprite("res://assets/icons/misc/ornek.png", 0.75, false)
			_add_glow(Color("eebd47"), 0.6)
			glow.position = Vector2.ZERO
			phys = true
			vel = Vector2(0, -180)
		"rune":
			spr = _sprite("res://assets/icons/runes/%s.png" % data["id"], 1.0, false)
			spr.position = Vector2(0, -20)
			_add_glow(Color("a8e6f0"), 1.2)
			glow.position = spr.position
		"ingredient":
			spr = _sprite("res://assets/icons/ingredients/%s.png" % G.ING_IDS[int(data["i"])], 1.5, false)
			spr.position = Vector2(0, -24)
			_add_glow(Color("fff0a0"), 1.5)
			glow.position = spr.position
		"lock":
			spr = _sprite("res://assets/props/ice_crystals.png", 0.8)
			spr.modulate = Color(0.8, 0.9, 1.2)
			level.fx.ice_shards(position + Vector2(0, -8), 6)
		"boss_spawn":
			pass
	if kind in ["coin", "nur", "food", "blueprint"]:
		z_index = 5

func _deco_list(bid: String) -> Array:
	match bid:
		"bulaq": return ["res://assets/props/ice_crystals.png", "res://assets/props/frozen_tree.png", "res://assets/props/ice_crystals.png"]
		"tuz": return ["res://assets/props/ice_crystals.png", "res://assets/props/torch.png"]
		"diirmen": return ["res://assets/props/haystack.png", "res://assets/props/frozen_villager.png", "res://assets/props/mill.png", "res://assets/props/frozen_tree.png"]
		"dala": return ["res://assets/props/balbal.png", "res://assets/props/frozen_tree.png", "res://assets/props/haystack.png"]
		"shatqal": return ["res://assets/props/frozen_tree.png", "res://assets/props/yurt.png", "res://assets/props/frozen_villager.png"]
		"zhailau": return ["res://assets/props/cloud_pillar.png", "res://assets/props/frozen_tree.png"]
		"saray": return ["res://assets/props/ice_pillar.png", "res://assets/props/ice_crystals.png"]
		"hub": return ["res://assets/props/frozen_villager.png"]
		"passage": return ["res://assets/props/haystack.png", "res://assets/props/yurt.png"]
	return []

func _item_icon(it: Dictionary) -> String:
	if it["kind"] == "w": return "res://assets/icons/weapons/%s.png" % it["id"]
	return "res://assets/icons/skills/%s.png" % it["id"]

func _close_tandoor() -> void:
	data["open"] = false
	if spr: spr.texture = G.tex("res://assets/props/tan_door_closed.png")
	if glow: glow.visible = false
	if label: label.visible = false
	_make_barrier()
	if level.player and level.player.center().distance_to(global_position) < 320.0:
		Snd.play("door_locked")
		level.hud.toast("Таң есігі закрылась: рассвет прошёл.", 2.5)

func _make_barrier() -> void:
	var tx := int(position.x / T) + 1
	var ty := int((position.y - 1.0) / T)
	while ty > 0 and not level.is_solid(tx, ty):
		level.set_tile(tx, ty, LevelGen.T_BARRIER)
		barrier_cells.append(Vector2i(tx, ty))
		ty -= 1

func rect() -> Rect2:
	return Rect2(position.x - iw * 0.5, position.y - ih, iw, ih)

# ------------------------------------------------------------------ взаимодействие
func can_interact() -> bool:
	if used or removed: return false
	match kind:
		"sandyq": return true
		"chest", "cursed", "tumar", "shop_item", "shop_food", "item_drop", "kydyr", "usta", "aldar", "exit", "altexit", "lore", "challenge":
			return true
		"teleport": return G.has_rune("shanyraq")
		"sprout": return G.has_rune("baishesh")
		"tandoor": return false
	return false

func prompt() -> String:
	match kind:
		"chest": return "Открыть сундук"
		"sandyq": return "Әженің сандығы"
		"cursed": return "Проклятый сундук"
		"tumar": return "Взять тұмар"
		"shop_item": return "%s — %d ₸" % [G.item_name(data["item"]), int(data["price"])]
		"shop_food": return "%s — %d ₸" % [FOOD[data["food"]][0], int(data["price"])]
		"item_drop": return G.item_name(data["item"])
		"kydyr": return "Қыдыр ата"
		"usta": return "Ұста"
		"aldar": return "Алдар Көсе"
		"exit":
			if level.kind == "hub": return "В путь!"
			return "Дальше →"
		"altexit": return "Тайный путь →"
		"lore": return "Прочитать"
		"challenge": return "Начать испытание"
		"teleport": return "Шаңырақ"
		"sprout": return "Вырастить лозу"
	return ""

func interact(p: Player) -> void:
	match kind:
		"chest": _open_chest(p)
		"sandyq": _open_sandyq()
		"cursed":
			level.hud.confirm("Проклятый сундук", "Внутри — ценная вещь. Но на нём қарғыс: пока не победишь 10 врагов, любой удар смертелен.\nОткрыть?", func(): _open_cursed(p))
		"tumar":
			level.hud.choose_tumar(func(c: String): _take_tumar(p, c))
		"shop_item":
			var price: int = data["price"]
			if int(G.run["tenge"]) < price:
				Snd.play("ui_error")
				level.hud.toast("Не хватает теңге")
				return
			G.run["tenge"] = int(G.run["tenge"]) - price
			Snd.play("shop_buy")
			used = true
			removed = true
			var drop := Obj.make("item_drop", {"item": data["item"]})
			level.add_obj(drop, position)
			level.hud.item_popup(drop)
		"shop_food":
			var price2: int = data["price"]
			if int(G.run["tenge"]) < price2:
				Snd.play("ui_error")
				level.hud.toast("Не хватает теңге")
				return
			G.run["tenge"] = int(G.run["tenge"]) - price2
			Snd.play("shop_buy")
			p.heal_pct(FOOD[data["food"]][1])
			removed = true
		"item_drop":
			level.hud.item_popup(self)
		"kydyr":
			level.hud.open_kydyr()
		"usta":
			level.hud.open_usta()
		"aldar":
			var lines := ["Алдар Көсе: «Покупай, қызым! Дёшево — но не для меня!»",
				"Алдар Көсе: «Замёрзла? Есть у меня тон, что греет... только он не продаётся!»",
				"Алдар Көсе: «Есть теңге — есть разговор. Нет теңге — есть анекдот!»",
				"Алдар Көсе: «Самого бая обманул — а с тобой торгуюсь честно. Почти.»"]
			level.hud.toast(lines[randi() % lines.size()], 3.0)
		"exit":
			if level.kind in ["biome", "alt"] and level.boss_room >= 0 and not level.boss_done and level.kind == "biome":
				Snd.play("door_locked")
				level.hud.toast("Сначала победи стража!")
				return
			Snd.play("door_open")
			level.goto_next()
		"altexit":
			Snd.play("door_open")
			level.goto_alt()
		"lore":
			var txt := Lore.text(int(data.get("biome", 0)), int(position.x) + int(position.y))
			level.hud.message("Балбал тас", txt)
			if not used:
				used = true
				for i in 5: level.add_obj(Obj.make("nur", {"v": 1}), position + Vector2(0, -20))
		"challenge":
			_start_challenge()
		"teleport":
			level.hud.choose_teleport(self)
		"sprout":
			_grow_vine()

func _open_chest(p: Player) -> void:
	used = true
	Snd.play("chest_open")
	level.fx.burst(position + Vector2(0, -10), 18, G.COLOR_GOLD, 120, 0.6, 300, 1.0, 0.6)
	if spr: spr.modulate = Color(0.6, 0.6, 0.7)
	var r := level.rng
	var tier: int = int(data.get("tier", 1))
	if r.randf() < 0.65:
		level.add_obj(Obj.make("item_drop", {"item": G.random_item(tier, r)}), position + Vector2(0, -2))
	var coins := 6 + r.randi() % 8
	for i in coins:
		level.add_obj(Obj.make("coin", {"v": 4 + tier * 3}), position + Vector2(0, -12))
	if r.randf() < 0.3:
		level.add_obj(Obj.make_food(["bauyrsaq", "qurt", "qazy"][r.randi() % 3]), position + Vector2(0, -12))

## Бабушкин сундук в юрте: выбор стартового оружия (открывает улучшение Қыдыр ата).
const SECONDARY_ARCH := ["shield", "bow", "charge_bow", "rapid_bow", "crossbow", "sling", "javelin",
	"dombra", "kobyz", "flute", "ring", "drum", "fireball", "staff_bolt", "boomerang"]

func _open_sandyq() -> void:
	if int(G.meta["upgrades"].get("start_choice", 0)) < 1:
		level.hud.message("Әженің сандығы", "Бабушкин сундук заперт. Қыдыр ата знает, как его открыть: улучшение «Стартовое оружие на выбор» за нұр на стоянке.")
		return
	var r := RandomNumberGenerator.new()
	r.seed = hash([int(G.run["seed"]), "sandyq"])
	var main_ids := []
	var sec_ids := []
	for i in 80:
		var id := G.random_item_id("w", r)
		if id == "ata_qylyshy": continue
		var sec: bool = str(G.weapons[id].get("arch", "")) in SECONDARY_ARCH
		if sec and sec_ids.size() < 2 and not (id in sec_ids): sec_ids.append(id)
		elif not sec and main_ids.size() < 2 and not (id in main_ids): main_ids.append(id)
	var vb: VBoxContainer = level.hud._open("Әженің сандығы", 440)
	vb.add_child(UI.wrap_label("«Возьми, балам, что по руке». Можно сменить основное и второе оружие — по разу.", 420, UI.DIM))
	for pair in [[main_ids, 0, "w0"], [sec_ids, 1, "w1"]]:
		var slot: int = pair[1]
		var flag: String = "start_pick_" + str(pair[2])
		for id in pair[0]:
			var b := UI.button("%s → слот %d (%s)" % [G.weapons[id]["name"], slot + 1, G.weapons[id].get("ru", "")], func():
				var it := G.make_item(id, 1, 0)
				G.run["weapons"][slot] = it
				G.run[flag] = true
				if slot == 0: level.player._set_weapon_sprite(it)
				Snd.play("pickup_item")
				level.hud.close_modal()
				level.hud.toast("%s — в руке!" % G.weapons[id]["name"]), 420)
			b.disabled = G.run.get(flag, false)
			vb.add_child(b)
	vb.add_child(UI.button("Закрыть", level.hud.close_modal, 420))
	UI.focus_first(vb)

func _open_cursed(p: Player) -> void:
	used = true
	Snd.play("curse")
	G.run["curse"] = 10
	level.hud.toast("Қарғыс! Победи 10 врагов — иначе любой удар смертелен", 3.0)
	level.fx.burst(position + Vector2(0, -10), 30, Color("9550a8"), 140, 0.8, 100, 2.0, 0.6)
	if glow: glow.visible = false
	var tier: int = int(data.get("tier", 1)) + 1
	var r := level.rng
	var q := 3 if r.randf() < 0.3 else 2
	var it := G.make_item(G.random_item_id("w" if r.randf() < 0.6 else "s", r), tier, q, r)
	level.add_obj(Obj.make("item_drop", {"item": it}), position + Vector2(0, -2))
	for i in 12:
		level.add_obj(Obj.make("coin", {"v": int(500 * (tier - 1) / 12.0) + 1}), position + Vector2(0, -12))

func _take_tumar(p: Player, c: String) -> void:
	used = true
	removed = true
	var before := G.max_hp()
	G.run["stats"][c] = int(G.run["stats"][c]) + 1
	G.run["tumars"] = int(G.run.get("tumars", 0)) + 1
	var gain := G.max_hp() - before
	p.max_hp = G.max_hp()
	p.hp = min(p.max_hp, p.hp + gain)
	Snd.play("tumar_pickup")
	level.fx.burst(position + Vector2(0, -26), 30, G.stat_color(c), 160, 0.8, 50, 2.0, 0.5)
	level.hud.toast("%s +1  ·  здоровье +%d" % [G.STAT_NAMES[c], int(gain)])

func _grow_vine() -> void:
	used = true
	Snd.play("level_up", -4.0)
	var tx := int(position.x / T)
	var ty := int((position.y - 1.0) / T)
	var y := ty
	while y > 0:
		var tt := level.tile(tx, y)
		if level.solid_t(tt): break
		if tt == LevelGen.T_EMPTY or tt == LevelGen.T_LADDER:
			level.set_tile(tx, y, LevelGen.T_VINE)
			level.fx.burst(Vector2(tx * T + 8, y * T + 8), 3, G.COLOR_T, 50, 0.5, 0, 1.0, 0.2)
		y -= 1
	if spr: spr.visible = false

func _start_challenge() -> void:
	used = true
	if glow: glow.modulate = Color("74c96a")
	Snd.play("boss_telegraph")
	level.hud.toast("Испытание! Отбейся от трёх волн", 2.5)
	data["wave"] = 0
	data["alive"] = []
	_next_wave()

func _next_wave() -> void:
	var w: int = int(data["wave"])
	if w >= 3:
		Snd.play("level_up")
		level.hud.toast("Испытание пройдено!")
		for o in level.objs:
			if o.kind == "chest" and o.data.get("locked_by") == self:
				o.data.erase("locked_by")
		for i in 3: level.add_obj(Obj.make("nur", {"v": 4}), position + Vector2(0, -24))
		level.add_obj(Obj.make("item_drop", {"item": G.random_item(level.bi + 1, level.rng, 1)}), position + Vector2(20, -4))
		return
	data["wave"] = w + 1
	var pool := level._enemy_pool(false)
	var n := 3 + w
	var alive := []
	for i in n:
		var id: String = pool[level.rng.randi() % pool.size()]
		var px := position.x + level.rng.randf_range(-120, 120)
		var p := Vector2(px, position.y - 40)
		# опускаем до пола
		var tx := int(p.x / T)
		var ty := int(p.y / T)
		if level.is_solid(tx, ty): p = position + Vector2(0, -40)
		var e := level.add_enemy(id, p, w == 2 and i == 0)
		e.aggro_forced = true
		level.fx.snow_puff(p + Vector2(0, -10), 14)
		alive.append(e)
	data["alive"] = alive

# ------------------------------------------------------------------ обновление
func step(dt: float) -> void:
	t += dt
	if removed: return
	var p := level.player
	match kind:
		"tumar", "rune", "ingredient", "challenge", "shop_item", "shop_food":
			if spr and spr.texture: spr.position.y = (-26 if kind != "ingredient" else -24) + sin(t * 2.5) * 2.0
		"light":
			if glow: glow.modulate.a = 0.75 + 0.15 * sin(t * 9.0) + 0.1 * sin(t * 23.0)
		"challenge":
			pass
	if kind == "challenge" and used and data.has("alive"):
		var all_dead := true
		for e in data["alive"]:
			if is_instance_valid(e) and not e.dead: all_dead = false
		if all_dead and int(data.get("wave", 3)) <= 3 and not data.get("done", false):
			if int(data["wave"]) >= 3:
				data["done"] = true
			_next_wave()
	if kind == "tandoor" and data["open"]:
		# Таң есігі закрывается вживую, когда время забега выходит за предел (но не запирает
		# героиню внутри сокровищницы: ждём, пока она выйдет)
		var left := float(data["limit"]) - float(G.run.get("time", 0.0))
		if label: label.text = G.fmt_time(max(left, 0.0))
		if left <= 0.0:
			var bx := int(position.x / T) + 1
			var by := int((position.y - 1.0) / T)
			var inside := false
			if bx >= 0 and by >= 0 and bx < level.W and by < level.H:
				var ri: int = level.room_of[by * level.W + bx]
				if ri >= 0 and ri == level.cur_room:
					# сокровищница — сторона барьера, где стоят сундук/тұмар этой комнаты
					var bxw := float(bx * T) + T * 0.5
					var side := 0.0
					for o in level.objs:
						if o.kind in ["chest", "tumar"] and not o.removed:
							var ox := int(o.position.x / T)
							var oy := int((o.position.y - 1.0) / T)
							if ox >= 0 and oy >= 0 and ox < level.W and oy < level.H and level.room_of[oy * level.W + ox] == ri:
								side = sign(o.position.x - bxw)
								break
					if side == 0.0: inside = true
					else: inside = sign(level.player.center().x - bxw) == side or absf(level.player.center().x - bxw) < 14.0
			if not inside:
				_close_tandoor()
	var magnetized := false
	if kind in PICKUPS:
		var d := p.center().distance_to(global_position)
		var mrange := 70.0 if kind == "coin" else (110.0 if kind == "nur" else 0.0)
		if t > 0.45 and (d < mrange or data.get("magnet", false)):
			# притяжение к героине: летит к ней, игнорируя гравитацию
			data["magnet"] = true
			magnetized = true
			var dir := (p.center() - global_position).normalized()
			vel = vel.lerp(dir * 340.0, 0.25)
			phys = false
			position += vel * dt
		if d < 14.0 and t > 0.25:
			_collect(p)
			return
	if not magnetized and (phys or kind == "nur"):
		_pickup_physics(dt)

func _pickup_physics(dt: float) -> void:
	if kind == "nur":
		vel.y += 300 * dt
		vel *= 1.0 - 2.0 * dt
	else:
		vel.y += 900 * dt
	var np := position + vel * dt
	if level.point_solid(np + Vector2(0, 2)) and vel.y > 0:
		vel.y = -vel.y * 0.35
		vel.x *= 0.6
		if abs(vel.y) < 30: vel.y = 0
		np.y = floor((np.y + 2) / T) * T - 2
	if level.point_solid(np + Vector2(sign(vel.x) * 3, -2)):
		vel.x = -vel.x * 0.5
		np.x = position.x
	position = np

func _collect(p: Player) -> void:
	removed = true
	match kind:
		"coin":
			G.run["tenge"] = int(G.run["tenge"]) + int(data.get("v", 1))
			Snd.play("pickup_coin", -8.0, 1.0, 0.15)
		"nur":
			G.run["nur"] = int(G.run["nur"]) + int(data.get("v", 1))
			Snd.play("pickup_nur", -8.0, 1.0, 0.15)
		"food":
			p.heal_pct(FOOD[data["food"]][1])
			Snd.play("food_eat")
			level.hud.toast("%s  +%d%%" % [FOOD[data["food"]][0], int(FOOD[data["food"]][1] * 100)])
		"blueprint":
			var id: String = data["id"]
			if not (id in G.meta["blueprints"]): G.meta["blueprints"].append(id)
			G.save_meta()
			Snd.play("pickup_item")
			var nm: String = G.weapons[id]["name"] if G.weapons.has(id) else G.skills[id]["name"]
			level.hud.toast("Найден өрнек: %s (откроет Қыдыр ата)" % nm, 2.5)
		"rune":
			var rid: String = data["id"]
			if not G.has_rune(rid): G.meta["runes"].append(rid)
			G.save_meta()
			Snd.play("rune_unlock")
			level.slowmo(0.6)
			level.hud.message("Руна: " + G.RUNE_NAMES[rid], G.RUNE_DESC[rid])
		"ingredient":
			var i: int = int(data["i"])
			var ings: Array = G.run.get("ingredients", [])
			if not (G.ING_IDS[i] in ings): ings.append(G.ING_IDS[i])
			G.run["ingredients"] = ings
			if not (G.ING_IDS[i] in G.meta["ingredients_ever"]): G.meta["ingredients_ever"].append(G.ING_IDS[i])
			Snd.play("rune_unlock")
			level.fx.burst(global_position + Vector2(0, -20), 40, Color("fff0a0"), 180, 1.0, 50, 2.0, 0.5)
			level.hud.message("Ингредиент: " + G.ING_NAMES[i], "Один из жеті дәм возвращён! Осталось: %d из 7." % (7 - ings.size()))
