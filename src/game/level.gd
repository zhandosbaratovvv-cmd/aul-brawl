class_name Level
extends Node2D
## Игровая сцена: уровень биома / хаб (юрта) / Тоқтау. Тайлы, фон, камера, ручной цикл
## обновления с хит-стопом, спавн объектов и врагов, бой, переходы.

const T := 16


var params := {}
var kind := "biome"          # hub, passage, biome, alt
var bi := 0                  # индекс биома 0..6
var bdata := {}
var biome_id := "bulaq"
var L := {}
var W := 0
var H := 0
var cells := PackedByteArray()
var back := PackedByteArray()
var room_of := PackedInt32Array()
var rng := RandomNumberGenerator.new()

var bg_layer: CanvasLayer
var bg_far: Array = []
var bg_mid: Array = []
var world: Node2D
var layer_back: TileMapLayer
var layer_tiles: TileMapLayer
var layer_props: Node2D
var layer_actors: Node2D
var layer_front: Node2D
var fx: Fx
var cam: Camera2D
var ui: CanvasLayer
var hud: Hud
var touch: TouchControls
var player: Player
var enemies: Array = []
var projs: Array = []
var objs: Array = []
var allies: Array = []
var hitstop := 0.0
var shake_amp := 0.0
var slowmo_t := 0.0
var boss: Node = null
var boss_room := -1
var deco_n := 0
var hub_floor_y := 0.0
var boss_done := false
var room_seen := PackedByteArray()
var cur_room := -1
var finished := false
var cam_pos := Vector2.ZERO
var lock_cells: Array = []
var food_cells := {}
var level_time := 0.0
var challenge_active: Node = null
var _deep := PackedByteArray()
var map_img: Image
var map_tex: ImageTexture
var curse_kills := 0

signal enemy_killed(e)

func _ready() -> void:
	params = get_meta("params", {})
	kind = params.get("kind", "biome")
	if G.run.is_empty():
		G.new_run()
	bi = clampi(int(G.run.get("biome", 0)), 0, 6)
	bdata = G.biomes[bi]
	biome_id = bdata["id"]
	_make_layers()
	_generate()
	_build_bg()
	_build_tiles()
	_spawn_player()
	_spawn_entities()
	_make_ui()
	if G.run.get("ally", false): spawn_kokzhal()
	cam_pos = player.position + Vector2(0, -30)
	_update_camera(0.0, true)
	match kind:
		"hub": Snd.music("yurt")
		"passage": Snd.music("passage")
		_: Snd.music(bdata["music"])
	if kind == "biome" or kind == "alt":
		G.run["phase"] = kind
		G.mark_level_entry()
		hud.title_card(bdata["name"] if kind == "biome" else bdata["alt"]["name"], "%d · %s" % [bi + 1, bdata["ingredient"]])
	elif kind == "passage":
		G.run["phase"] = "passage"
		G.mark_level_entry()
		hud.title_card("Тоқтау", "Стоянка Қыдыр ата")
	else:
		G.run["phase"] = "hub"
		G.mark_level_entry()
		hud.title_card("Киіз үй", "Родная юрта Балаусы")

# ------------------------------------------------------------------ построение
func _make_layers() -> void:
	bg_layer = CanvasLayer.new()
	bg_layer.layer = -10
	add_child(bg_layer)
	world = Node2D.new()
	world.name = "World"
	add_child(world)
	layer_back = TileMapLayer.new()
	layer_back.z_index = -10
	world.add_child(layer_back)
	layer_props = Node2D.new()
	layer_props.z_index = -5
	world.add_child(layer_props)
	layer_tiles = TileMapLayer.new()
	layer_tiles.z_index = 0
	world.add_child(layer_tiles)
	layer_actors = Node2D.new()
	layer_actors.z_index = 10
	world.add_child(layer_actors)
	layer_front = Node2D.new()
	layer_front.z_index = 40
	world.add_child(layer_front)
	fx = Fx.new()
	world.add_child(fx)
	cam = Camera2D.new()
	cam.position_smoothing_enabled = false
	add_child(cam)
	cam.make_current()

func _generate() -> void:
	match kind:
		"hub":
			L = LevelGen.single_room("hub_yurt", {"biome_id": "hub"})
			biome_id = "hub"
		"passage":
			L = LevelGen.single_room("passage_camp", {"biome_id": "passage"})
			biome_id = "passage"
		_:
			var seed_v := int(hash([int(G.run["seed"]), bi, kind]))
			G.run["level_seed"] = seed_v
			var opts := {"biome_id": biome_id, "n": bi + 1, "seed": seed_v}
			if kind == "alt":
				opts["alt"] = true
			elif bdata.get("alt") != null:
				opts["alt_rune"] = bdata["alt"]["rune"]
			L = LevelGen.generate(opts)
			if L.is_empty():
				opts.erase("alt_rune")
				L = LevelGen.generate(opts)
	rng.seed = int(L.get("seed", 1)) + 17
	W = L["w"]
	H = L["h"]
	cells = L["cells"]
	back = L["back"]
	room_of = L["room_of"]
	room_seen = PackedByteArray()
	room_seen.resize(L["rooms"].size())
	room_seen.fill(0)

func _wall_paths() -> Array:
	match biome_id:
		"hub": return ["res://assets/tiles/felt.png", "res://assets/tiles/felt.png"]
		"passage": return ["res://assets/tiles/dala_wall.png", "res://assets/tiles/dala_back.png"]
	return ["res://assets/tiles/%s_wall.png" % biome_id, "res://assets/tiles/%s_back.png" % biome_id]

func _build_bg() -> void:
	var far_path := ""
	var mid_path := ""
	match biome_id:
		"hub": far_path = "res://assets/bg/yurt_in.png"
		"passage": far_path = "res://assets/bg/passage.png"
		_:
			far_path = "res://assets/bg/%s_far.png" % biome_id
			mid_path = "res://assets/bg/%s_mid.png" % biome_id
	var col := ColorRect.new()
	col.color = Color("12101f")
	col.size = Vector2(2000, 1000)
	col.position = Vector2(-500, -300)
	bg_layer.add_child(col)
	for pair in [[far_path, bg_far], [mid_path, bg_mid]]:
		var tx: Texture2D = G.tex(pair[0]) if pair[0] != "" else null
		if tx == null: continue
		for i in 3:
			var s := Sprite2D.new()
			s.texture = tx
			s.centered = false
			bg_layer.add_child(s)
			(pair[1] as Array).append(s)

## Юрта и стоянка Қыдыр ата — сцены-«диорамы» из одной картинки (без тайловой графики).
func _diorama() -> bool:
	return biome_id == "hub" or biome_id == "passage"

func _update_bg() -> void:
	var vs := get_viewport_rect().size
	var cx := cam.get_screen_center_position()
	if _diorama() and not bg_far.is_empty():
		# юрта и стоянка — «диорама»: одна картинка во весь экран, пол — на земле картинки
		var hs: Sprite2D = bg_far[1]
		var hsc: float = max(vs.y / hs.texture.get_height(), vs.x / hs.texture.get_width())
		hs.scale = Vector2(hsc, hsc)
		var room_cx := float(W * T) * 0.5
		var sw: float = hs.texture.get_width() * hsc
		var k := 0.12 if biome_id == "hub" else 0.8
		hs.position = Vector2(clampf(vs.x * 0.5 - sw * 0.5 - (cx.x - room_cx) * k, vs.x - sw, 0.0), vs.y - hs.texture.get_height() * hsc)
		bg_far[0].visible = false
		bg_far[2].visible = false
		return
	for arr_k in [[bg_far, 0.12, 0.03, 1.0], [bg_mid, 0.35, 0.08, 1.08]]:
		var arr: Array = arr_k[0]
		if arr.is_empty(): continue
		var tw: float = (arr[0] as Sprite2D).texture.get_width()
		var th: float = (arr[0] as Sprite2D).texture.get_height()
		var sc := vs.y / th
		var scl: float = sc * float(arr_k[3])
		var w: float = tw * scl
		# картинки нейросети не бесшовные: соседние копии чередуются с зеркальной, поэтому край
		# переходит сам в себя. Период — две ширины, чтобы чётность копии не прыгала при сдвиге.
		var off: float = fposmod(-cx.x * float(arr_k[1]), 2.0 * w)
		var oy: float = clampf(-(cx.y - H * T * 0.5) * float(arr_k[2]), -30.0, 30.0)
		for i in arr.size():
			var s: Sprite2D = arr[i]
			s.scale = Vector2(scl, scl)
			s.flip_h = i != 1
			s.position = Vector2(off + (i - 2) * w, oy - (scl - sc) * th * 0.5)

func _build_tiles() -> void:
	var p := _wall_paths()
	var ts := TileArt.tileset_for(p[0], p[1], 0.45)
	layer_tiles.tile_set = ts
	layer_back.tile_set = ts
	# глубина скалы: расстояние до воздуха (0..3)
	_deep = PackedByteArray()
	_deep.resize(W * H)
	_deep.fill(3)
	var q: Array = []
	for y in H:
		for x in W:
			if not LevelGen.solid(cells[y * W + x]):
				_deep[y * W + x] = 0
	for it in 3:
		var nd := _deep.duplicate()
		for y in H:
			for x in W:
				var i := y * W + x
				if _deep[i] == 0: continue
				var m := 3
				for d in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1), Vector2i(1, 1), Vector2i(-1, -1), Vector2i(1, -1), Vector2i(-1, 1)]:
					var xx: int = x + d.x
					var yy: int = y + d.y
					if xx < 0 or yy < 0 or xx >= W or yy >= H: continue
					m = min(m, _deep[yy * W + xx] + 1)
				nd[i] = m
		_deep = nd
	# «окна» в задней стене — шум
	var noise := FastNoiseLite.new()
	noise.seed = int(L.get("seed", 1))
	noise.frequency = 0.07
	var indoor: bool = bdata.get("indoor", true) if kind in ["biome", "alt"] else true
	var thr := 0.28 if indoor else -0.15
	if biome_id == "hub": thr = 2.0
	for y in H:
		for x in W:
			var i := y * W + x
			if back[i] == 1 and noise.get_noise_2d(x, y) > thr:
				back[i] = 0
	for y in H:
		for x in W:
			_paint(x, y)

func _hv(x: int, y: int) -> int:
	return int(abs((x * 73856093) ^ (y * 19349663))) % 16

func _paint(x: int, y: int) -> void:
	var i := y * W + x
	var t: int = cells[i]
	var c := Vector2i(x, y)
	if _diorama():
		# юрта и стоянка нарисованы картинкой фона — тайлы только для столкновений
		layer_back.erase_cell(c)
		layer_tiles.erase_cell(c)
		return
	if back[i] == 1:
		var m := 0
		if not _back_at(x, y - 1): m |= 1
		if not _back_at(x + 1, y): m |= 2
		if not _back_at(x, y + 1): m |= 4
		if not _back_at(x - 1, y): m |= 8
		layer_back.set_cell(c, 1, Vector2i(_hv(x, y), m))
	else:
		layer_back.erase_cell(c)
	match t:
		LevelGen.T_SOLID, LevelGen.T_SECRET:
			var d: int = _deep[i]
			var row := 0
			if d >= 3: row = 17
			elif d == 2: row = 16
			else:
				if not _solid_vis(x, y - 1): row |= 1
				if not _solid_vis(x + 1, y): row |= 2
				if not _solid_vis(x, y + 1): row |= 4
				if not _solid_vis(x - 1, y): row |= 8
			layer_tiles.set_cell(c, 0, Vector2i(_hv(x, y), row))
		LevelGen.T_PLAT: layer_tiles.set_cell(c, 2, Vector2i(_hv(x, y) % 4, 0))
		LevelGen.T_LADDER: layer_tiles.set_cell(c, 3, Vector2i(posmod(y, 4), 0))
		LevelGen.T_VINE: layer_tiles.set_cell(c, 4, Vector2i(posmod(y, 4), 0))
		LevelGen.T_SPIKE: layer_tiles.set_cell(c, 5, Vector2i(_hv(x, y) % 4, 0))
		LevelGen.T_BREAK: layer_tiles.set_cell(c, 6, Vector2i(_hv(x, y) % 4, 0))
		LevelGen.T_CRACK: layer_tiles.set_cell(c, 7, Vector2i(_hv(x, y) % 4, 0))
		_: layer_tiles.erase_cell(c)

func _back_at(x: int, y: int) -> bool:
	if x < 0 or y < 0 or x >= W or y >= H: return true
	return back[y * W + x] == 1 or LevelGen.solid(cells[y * W + x])

func _solid_vis(x: int, y: int) -> bool:
	if x < 0 or y < 0 or x >= W or y >= H: return true
	var t: int = cells[y * W + x]
	return t == LevelGen.T_SOLID or t == LevelGen.T_SECRET or t == LevelGen.T_BREAK or t == LevelGen.T_CRACK

# ------------------------------------------------------------------ API тайлов
func tile(tx: int, ty: int) -> int:
	if tx < 0 or ty < 0 or tx >= W or ty >= H: return LevelGen.T_SOLID
	return cells[ty * W + tx]

func solid_t(t: int) -> bool:
	return t == LevelGen.T_SOLID or t == LevelGen.T_BREAK or t == LevelGen.T_CRACK or t == LevelGen.T_BARRIER or t == LevelGen.T_SECRET

func is_solid(tx: int, ty: int) -> bool:
	return solid_t(tile(tx, ty))

func set_tile(tx: int, ty: int, t: int) -> void:
	if tx < 0 or ty < 0 or tx >= W or ty >= H: return
	cells[ty * W + tx] = t
	if t != LevelGen.T_SOLID and t != LevelGen.T_SECRET:
		_deep[ty * W + tx] = 0
		if back[ty * W + tx] == 0 and room_of[ty * W + tx] >= 0: back[ty * W + tx] = 1
	for dy in range(-1, 2):
		for dx in range(-1, 2):
			var x := tx + dx
			var y := ty + dy
			if x >= 0 and y >= 0 and x < W and y < H:
				if LevelGen.solid(cells[y * W + x]) and _deep[y * W + x] > 1 and (dx != 0 or dy != 0):
					_deep[y * W + x] = 1
				_paint(x, y)

func point_solid(p: Vector2) -> bool:
	return is_solid(int(floor(p.x / T)), int(floor(p.y / T)))

func rect_solid(r: Rect2) -> bool:
	var x0 := int(floor(r.position.x / T))
	var x1 := int(floor((r.end.x - 0.01) / T))
	var y0 := int(floor(r.position.y / T))
	var y1 := int(floor((r.end.y - 0.01) / T))
	for y in range(y0, y1 + 1):
		for x in range(x0, x1 + 1):
			if is_solid(x, y): return true
	return false

## Луч по тайлам: есть ли прямая видимость между точками
func los(a: Vector2, b: Vector2) -> bool:
	var d := b - a
	var n := int(d.length() / 8.0) + 1
	for i in range(1, n):
		var p := a + d * (float(i) / n)
		if point_solid(p): return false
	return true

## Разрушение стен в прямоугольнике (атака, удар сверху). Возвращает число разрушенных.
func break_tiles(r: Rect2, crack_too := false) -> int:
	var x0 := int(floor(r.position.x / T))
	var x1 := int(floor((r.end.x - 0.01) / T))
	var y0 := int(floor(r.position.y / T))
	var y1 := int(floor((r.end.y - 0.01) / T))
	var n := 0
	for y in range(y0, y1 + 1):
		for x in range(x0, x1 + 1):
			var t := tile(x, y)
			if t == LevelGen.T_BREAK or t == LevelGen.T_SECRET or (crack_too and t == LevelGen.T_CRACK):
				_break_cell(x, y, t)
				n += 1
	return n

func _break_cell(x: int, y: int, t: int) -> void:
	set_tile(x, y, LevelGen.T_EMPTY)
	var c := Vector2(x * T + 8, y * T + 8)
	var tx: Texture2D = G.tex(_wall_paths()[0])
	fx.burst(c, 16, Color("8a8fb0"), 140.0, 0.6, 500.0, 2.0, 0.4)
	fx.snow_puff(c, 10)
	Snd.play("wall_break", -2.0)
	shake(3.0)
	if t == LevelGen.T_SECRET:
		Snd.play("rune_unlock", -4.0)
		hud.toast("Тайник найден!")
	var key := Vector2i(x, y)
	if food_cells.has(key):
		food_cells.erase(key)
		var fid: String = ["bauyrsaq", "bauyrsaq", "qurt", "qurt", "qazy"][rng.randi() % 5]
		add_obj(Obj.make_food(fid), c + Vector2(0, 8))
	# соседние треснувшие клетки рушатся цепочкой
	if t == LevelGen.T_CRACK:
		for dx in [-1, 1]:
			if tile(x + dx, y) == LevelGen.T_CRACK: _break_cell(x + dx, y, LevelGen.T_CRACK)

# ------------------------------------------------------------------ спавн
func _spawn_player() -> void:
	player = Player.new()
	player.level = self
	player.position = L["spawn"]
	layer_actors.add_child(player)

func add_obj(o: Node2D, pos: Vector2) -> Node2D:
	o.position = pos
	o.set("level", self)
	layer_props.add_child(o)
	objs.append(o)
	return o

func add_enemy(id: String, pos: Vector2, elite := false) -> Enemy:
	var e := Enemy.new()
	e.level = self
	e.setup(id, bi, elite)
	e.position = pos
	layer_actors.add_child(e)
	enemies.append(e)
	return e

func add_proj(p: Node2D) -> void:
	p.set("level", self)
	layer_actors.add_child(p)
	projs.append(p)

## Призрачный Көкжал — союзник после победы над вожаком (в этом и следующих забегах).
func spawn_kokzhal(announce := false) -> void:
	if kind == "hub" or player == null: return
	for a in allies:
		if is_instance_valid(a) and a.kind == "kokzhal": return
	var al := Ally.make("kokzhal", player, {}, 14.0 * float(G.BIOME_DMG[bi]), player.position + Vector2(-24, 0))
	add_ally(al)
	if announce:
		hud.toast("Көкжал освобождён от чар — теперь он твой союзник!", 4.0)

func add_ally(a: Node2D) -> void:
	a.set("level", self)
	layer_actors.add_child(a)
	allies.append(a)

func _enemy_pool(air: bool) -> Array:
	var ground := []
	var flying := []
	for id in G.enemies:
		var d: Dictionary = G.enemies[id]
		if int(d["biome"]) != bi + 1: continue
		if d["ai"] == "flyer": flying.append(id)
		else: ground.append(id)
	if air and not flying.is_empty(): return flying
	return ground

func _spawn_entities() -> void:
	var z: Dictionary = G.ZHULDYZ[int(G.run.get("zhuldyz", 0))]
	var elite_p: float = z["elite"]
	var count_m: float = z["count"]
	var spawn: Vector2 = L["spawn"]
	var rooms: Array = L["rooms"]
	for e in L["entities"]:
		var pos := Vector2(e["x"], e["y"]) if e.has("x") else Vector2.ZERO
		var room: Dictionary = rooms[e["room"]] if e.has("room") else {}
		match e["t"]:
			"enemy":
				if kind == "hub" or kind == "passage": continue
				if room.get("type", "") == "entrance": continue
				if pos.distance_to(spawn) < 160: continue
				var air: bool = e["air"]
				var pool := _enemy_pool(air)
				if pool.is_empty(): continue
				var id: String = pool[rng.randi() % pool.size()]
				var elite: bool = e.get("elite", false) and rng.randf() < 0.5 + elite_p
				if not elite and rng.randf() < elite_p * 0.25: elite = true
				var en := add_enemy(id, pos, elite)
				en.room = e["room"]
				if rng.randf() < count_m - 1.0:
					var id2: String = pool[rng.randi() % pool.size()]
					add_enemy(id2, pos + Vector2(rng.randf_range(-20, 20), 0)).room = e["room"]
			"chest":
				if rng.randf() < float(e["chance"]):
					add_obj(Obj.make("chest", {"tier": bi + 1 + (1 if kind == "alt" else 0)}), pos)
			"cursed": add_obj(Obj.make("cursed", {"tier": bi + 1}), pos)
			"tumar": add_obj(Obj.make("tumar", {}), pos)
			"shop": _spawn_shop(pos)
			"kydyr": add_obj(Obj.make("kydyr", {}), pos)
			"usta": add_obj(Obj.make("usta", {}), pos)
			"sandyq": add_obj(Obj.make("sandyq", {}), pos)
			"exit": add_obj(Obj.make("exit", {}), pos)
			"altexit": add_obj(Obj.make("altexit", {}), pos)
			"boss":
				boss_room = e["room"]
				add_obj(Obj.make("boss_spawn", {"room": e["room"]}), pos)
			"tandoor": add_obj(Obj.make("tandoor", {"limit": float(bdata["door_time"])}), pos)
			"sprout": add_obj(Obj.make("sprout", {}), pos)
			"teleport": add_obj(Obj.make("teleport", {}), pos)
			"lore": add_obj(Obj.make("lore", {"biome": bi}), pos)
			"challenge": add_obj(Obj.make("challenge", {"room": e["room"]}), pos)
			"light": add_obj(Obj.make("light", {}), pos)
			"deco":
				# в юрте декор по порядку (спящая әже, казан, спящий ата), в биомах — случайный
				var di := deco_n if biome_id == "hub" else rng.randi()
				deco_n += 1
				add_obj(Obj.make("deco", {"biome": biome_id, "kind": kind, "i": di}), pos)
			"ingredient": pass
			"food_wall": food_cells[Vector2i(int(pos.x / T), int((pos.y - 1.0) / T))] = true
			"lock":
				lock_cells.append(Vector2i(e["gx"], e["gy"]))
	# декор по комнатам (свет, кристаллы) — немного случайных объектов на полу
	if kind == "biome" or kind == "alt":
		for ri in rooms.size():
			var r: Rect2i = rooms[ri]["rect"]
			if rng.randf() < 0.55:
				var p := _random_floor(r)
				if p != Vector2.ZERO:
					add_obj(Obj.make("deco", {"biome": biome_id, "kind": kind, "i": rng.randi()}), p)

func _random_floor(r: Rect2i) -> Vector2:
	for k in 12:
		var x := rng.randi_range(r.position.x + 2, r.end.x - 3)
		var y := rng.randi_range(r.position.y + 1, r.end.y - 2)
		while y < r.end.y - 1 and not is_solid(x, y + 1): y += 1
		if is_solid(x, y + 1) and not is_solid(x, y) and not is_solid(x, y - 1) and tile(x, y) == LevelGen.T_EMPTY:
			return Vector2(x * T + 8, (y + 1) * T)
	return Vector2.ZERO

func _spawn_shop(pos: Vector2) -> void:
	add_obj(Obj.make("aldar", {}), pos)
	var tier := bi + 1
	var r := RandomNumberGenerator.new()
	r.seed = int(L.get("seed", 1)) + int(pos.x)
	var n := 3
	var left_used := false
	for i in n:
		var it := G.random_item(tier, r)
		var p := pos + Vector2(38 + i * 40, 0)
		if is_solid(int(p.x / T), int((p.y - 1) / T)):
			p = pos + Vector2(-38 - i * 40, 0)
			left_used = true
		add_obj(Obj.make("shop_item", {"item": it, "price": G.item_price(it), "slot": i}), p)
	# еда — с другой стороны от Алдара, чем предметы
	var fp := pos + Vector2(-40, 0)
	if left_used: fp = pos + Vector2(38, 0)
	if is_solid(int(fp.x / T), int((fp.y - 1) / T)): fp = pos + Vector2(-38 - n * 40, 0)
	add_obj(Obj.make("shop_food", {"food": "kespe", "price": 60 * tier}), fp)

# ------------------------------------------------------------------ UI
func _make_ui() -> void:
	ui = CanvasLayer.new()
	ui.layer = 10
	add_child(ui)
	hud = Hud.new()
	hud.level = self
	ui.add_child(hud)
	touch = TouchControls.new()
	touch.level = self
	ui.add_child(touch)
	_init_map()

func _init_map() -> void:
	map_img = Image.create(W, H, false, Image.FORMAT_RGBA8)
	map_img.fill(Color(0, 0, 0, 0))
	map_tex = ImageTexture.create_from_image(map_img)
	if G.has_rune("temirqazyq") or kind != "biome" and kind != "alt":
		for ri in L["rooms"].size(): _reveal_room(ri, false)
		map_tex.update(map_img)

func _reveal_room(ri: int, update := true) -> void:
	if ri < 0 or ri >= room_seen.size() or room_seen[ri] == 1: return
	room_seen[ri] = 1
	var r: Rect2i = L["rooms"][ri]["rect"]
	var typ: String = L["rooms"][ri]["type"]
	for y in range(r.position.y, r.end.y):
		for x in range(r.position.x, r.end.x):
			var t := tile(x, y)
			var c := Color(0, 0, 0, 0)
			if t == LevelGen.T_SOLID or t == LevelGen.T_SECRET: c = Color("4b5680")
			elif t == LevelGen.T_PLAT or t == LevelGen.T_LADDER or t == LevelGen.T_VINE: c = Color("8a6a4a")
			elif t == LevelGen.T_SPIKE: c = Color("c93a3e")
			elif t == LevelGen.T_BREAK or t == LevelGen.T_CRACK: c = Color("7a6a5a")
			else:
				c = Color("1c2140")
				match typ:
					"shop": c = Color("4a3a1a")
					"treasure": c = Color("3a3a10")
					"tumar": c = Color("1a3a2a")
					"boss": c = Color("3a1420")
			map_img.set_pixel(x, y, c)
	if update: map_tex.update(map_img)

# ------------------------------------------------------------------ цикл
func _physics_process(dt: float) -> void:
	player.read_input()
	fx.step(dt)
	if slowmo_t > 0.0:
		slowmo_t -= dt
		dt *= 0.3
	if hitstop > 0.0:
		hitstop -= dt
		_update_camera(dt)
		return
	if not finished and (kind == "biome" or kind == "alt"):
		G.run["time"] = float(G.run["time"]) + dt
	level_time += dt
	player.step(dt)
	var pp := player.position
	for i in range(enemies.size() - 1, -1, -1):
		var e: Enemy = enemies[i]
		if e.removed:
			enemies.remove_at(i)
			e.queue_free()
			continue
		var d := e.position - pp
		e.active = abs(d.x) < 460 and abs(d.y) < 300 or e.is_boss or e.aggro_forced
		if e.active: e.step(dt)
	for i in range(projs.size() - 1, -1, -1):
		var p: Node2D = projs[i]
		if p.get("removed"):
			projs.remove_at(i)
			p.queue_free()
			continue
		p.call("step", dt)
	for i in range(allies.size() - 1, -1, -1):
		var a: Node2D = allies[i]
		if a.get("removed"):
			allies.remove_at(i)
			a.queue_free()
			continue
		a.call("step", dt)
	for i in range(objs.size() - 1, -1, -1):
		var o: Node2D = objs[i]
		if o.get("removed"):
			objs.remove_at(i)
			o.queue_free()
			continue
		o.call("step", dt)
	_check_room()
	_update_camera(dt)
	hud.step(dt)

func _check_room() -> void:
	var tx := int(player.position.x / T)
	var ty := int((player.position.y - 8) / T)
	if tx < 0 or ty < 0 or tx >= W or ty >= H: return
	var ri: int = room_of[ty * W + tx]
	if ri >= 0 and ri != cur_room:
		cur_room = ri
		_reveal_room(ri)
		if ri == boss_room and not boss_done and boss == null:
			_start_boss()

func _update_camera(dt: float, instant := false) -> void:
	var target := player.position + Vector2(player.facing * 36.0 + player.vel.x * 0.12, -34.0)
	if player.state == Player.S_LADDER or player.state == Player.S_WALL:
		target.y += player.vel.y * 0.25
	if player.vel.y > 300: target.y += 40
	if instant:
		cam_pos = target
	else:
		var k: float = 1.0 - pow(0.0005, dt)
		cam_pos.x = lerp(cam_pos.x, target.x, k * 0.9)
		cam_pos.y = lerp(cam_pos.y, target.y, k * (1.4 if player.vel.y > 200 else 0.7))
	var vs := get_viewport_rect().size
	var lim_r := float(W * T) - vs.x * 0.5
	var lim_b := float(H * T) - vs.y * 0.5
	var cp := cam_pos
	cp.x = clampf(cp.x, vs.x * 0.5, max(vs.x * 0.5, lim_r))
	cp.y = clampf(cp.y, vs.y * 0.5, max(vs.y * 0.5, lim_b))
	if _diorama():
		# пол — на земле картинки (~82% высоты экрана); юрта почти не скроллится
		if hub_floor_y == 0.0: hub_floor_y = player.position.y
		cp.y = hub_floor_y - vs.y * 0.32
		if biome_id == "hub": cp.x = clampf(cam_pos.x, float(W * T) * 0.5 - 40.0, float(W * T) * 0.5 + 40.0)
	cam.position = cp.round()
	if shake_amp > 0.05:
		var s: float = shake_amp * float(G.settings.get("shake", 1.0))
		cam.offset = Vector2(randf_range(-s, s), randf_range(-s, s)).round()
		shake_amp = move_toward(shake_amp, 0.0, (dt + 0.001) * 40.0)
	else:
		cam.offset = Vector2.ZERO
	_update_bg()

# ------------------------------------------------------------------ обратная связь боя
func do_hitstop(t: float) -> void:
	hitstop = max(hitstop, t)

func shake(a: float) -> void:
	shake_amp = max(shake_amp, a)

func slowmo(t: float) -> void:
	slowmo_t = max(slowmo_t, t)

## Все враги, пересекающие прямоугольник
func enemies_in(r: Rect2) -> Array:
	var res := []
	for e in enemies:
		if not e.dead and e.active and r.intersects(e.rect()):
			res.append(e)
	return res

func nearest_enemy(p: Vector2, max_d := 9999.0, need_los := false) -> Enemy:
	var best: Enemy = null
	var bd := max_d
	for e in enemies:
		if e.dead or not e.active: continue
		var d := p.distance_to(e.center())
		if d < bd and (not need_los or los(p, e.center())):
			bd = d
			best = e
	return best

func on_enemy_killed(e: Enemy) -> void:
	G.run["kills"] = int(G.run["kills"]) + 1
	G.bestiary_add(e.id, true)
	if int(G.run.get("curse", 0)) > 0:
		G.run["curse"] = int(G.run["curse"]) - 1
		if int(G.run["curse"]) <= 0:
			hud.toast("Проклятие (қарғыс) снято!")
			Snd.play("level_up")
	emit_signal("enemy_killed", e)
	if e.summoned:
		# призванные прислужники наград не дают — иначе призывателя можно «доить»
		player.on_kill(e)
		return
	# награды
	var n_coins := 1 + rng.randi() % 3
	if e.elite: n_coins += 6
	var tenge_m := 1.0 + 0.01 * (G.item_affix(G.run["weapons"][0], "tenge") + G.item_affix(G.run["weapons"][1], "tenge"))
	for i in n_coins:
		var o := Obj.make("coin", {"v": int(ceil((3 + bi * 2) * tenge_m))})
		add_obj(o, e.center())
	var nur := 1 + rng.randi() % 2
	if e.elite: nur = 30
	if e.is_boss: nur = 80
	for i in min(nur, 8):
		add_obj(Obj.make("nur", {"v": int(ceil(float(nur) / min(nur, 8)))}), e.center())
	if e.elite:
		add_obj(Obj.make("item_drop", {"item": G.random_item(bi + 1, rng, 1)}), e.center())
	var bp_chance := 0.004
	if e.elite: bp_chance = 0.25
	if rng.randf() < bp_chance: _drop_blueprint(e.center())
	player.on_kill(e)

func _drop_blueprint(pos: Vector2) -> void:
	var locked := []
	for id in G.weapons:
		if not G.is_unlocked(id) and not (id in G.meta["blueprints"]): locked.append(id)
	for id in G.skills:
		if not G.is_unlocked(id) and not (id in G.meta["blueprints"]): locked.append(id)
	if locked.is_empty(): return
	var id: String = locked[rng.randi() % locked.size()]
	add_obj(Obj.make("blueprint", {"id": id}), pos)

# ------------------------------------------------------------------ босс
func _start_boss() -> void:
	var bid: String = bdata["boss"]
	if kind == "alt": return
	var spawn_pos := Vector2.ZERO
	for o in objs:
		if o.kind == "boss_spawn": spawn_pos = o.position
	if spawn_pos == Vector2.ZERO: return
	for c in lock_cells: set_tile(c.x, c.y, LevelGen.T_BARRIER)
	for c in lock_cells:
		var o := Obj.make("lock", {})
		add_obj(o, Vector2(c.x * T + 8, (c.y + 1) * T))
	boss = Boss.create(bid, self, spawn_pos)
	enemies.append(boss)
	layer_actors.add_child(boss)
	Snd.music("boss_final" if bi == 6 else "boss")
	hud.show_boss(boss)
	Snd.play("boss_roar")
	shake(6)

func on_boss_dead(b: Node) -> void:
	boss_done = true
	hud.hide_boss()
	slowmo(1.2)
	shake(10)
	for c in lock_cells: set_tile(c.x, c.y, LevelGen.T_EMPTY)
	for o in objs:
		if o.kind == "lock": o.removed = true
	G.meta["bosses_killed"] = G.meta.get("bosses_killed", [])
	if not (b.id in G.meta["bosses_killed"]): G.meta["bosses_killed"].append(b.id)
	var pos: Vector2 = b.position
	# ингредиент, руна, тұмар
	add_obj(Obj.make("ingredient", {"i": bi}), pos + Vector2(0, 0))
	add_obj(Obj.make("tumar", {}), pos + Vector2(-40, 0))
	var rune := str(bdata.get("rune", "")) if bdata.get("rune") != null else ""
	if rune != "" and not G.has_rune(rune):
		add_obj(Obj.make("rune", {"id": rune}), pos + Vector2(40, 0))
	_drop_blueprint(pos + Vector2(0, -20))
	Snd.music(bdata["music"])
	G.run["bata_pending"] = true
	G.save_meta()

# ------------------------------------------------------------------ переходы
func goto_next() -> void:
	## выход из уровня: биом → Тоқтау (+сцена) → следующий биом
	if finished: return
	finished = true
	G.run["hp"] = player.hp
	match kind:
		"hub":
			G.run["biome"] = 0
			G.goto("level", {"kind": "biome"})
		"passage":
			G.goto("level", {"kind": "biome"})
		_:
			var times: Array = G.run.get("biome_times", [])
			times.append(float(G.run["time"]))
			G.run["biome_times"] = times
			if bi >= 6:
				G.end_run(true)
				G.goto("cutscene", {"scene": "final", "then": "summary"})
				return
			G.run["biome"] = bi + 1
			G.run["flask"] = G.flask_max()
			G.save_run()
			G.goto("cutscene", {"scene": "trans%d" % (bi + 1), "then": "passage"})

func goto_alt() -> void:
	if finished: return
	finished = true
	G.run["hp"] = player.hp
	G.goto("level", {"kind": "alt"})

func on_player_dead() -> void:
	if finished: return
	finished = true
	var cause := "?"
	G.run["deaths_cause"] = cause
	G.end_run(false, cause)
	await get_tree().create_timer(1.6).timeout
	G.goto("summary", {})

func on_back() -> void:
	toggle_pause()

func on_system_pause() -> void:
	# снимок забега уже записан на входе в уровень (G.mark_level_entry) — его не трогаем
	if not finished and G.has_run():
		G.save_run_entry()
	if not get_tree().paused:
		toggle_pause()

func toggle_pause() -> void:
	if hud.modal_open():
		hud.close_modal()
		return
	hud.open_pause()

func _unhandled_input(ev: InputEvent) -> void:
	if ev.is_action_pressed("pause"):
		toggle_pause()
	elif ev.is_action_pressed("map"):
		hud.toggle_map()
