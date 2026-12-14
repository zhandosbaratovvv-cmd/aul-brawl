class_name LevelGen
extends RefCounted
## Процедурная сборка биома из ручных комнат-шаблонов (data/rooms/*.txt).
##
## Формат шаблона:
##   @room <id>
##   types: normal            (entrance normal boss shop treasure tumar secret lore challenge tan alt cursed passage hub altentry)
##   biomes: all | bulaq tuz diirmen dala shatqal zhailau saray
##   weight: 3
##   mirror: yes|no
##   <строки карты>
##   @end
## Легенда: # стена, . пусто, - платформа, H лестница, h лестница только при открытом верт. выходе,
##  ^ шипы, B разрушаемая стена (еда), b разрушаемая стена-секрет, W треснувший пол (Тұлпар тұяғы),
##  | барьер босса, L/R выход (4 клетки по вертикали), U/D выход (3 клетки по горизонтали),
##  e враг (земля), f враг (воздух), E элита-кандидат, c сундук (шанс), C сундук, k проклятый сундук,
##  T тұмар, S лавка, K Қыдыр ата, F ұста, P старт, X выход из биома, a второй выход (руна),
##  O босс, Z Таң есігі, g росток Бәйшешек, z телепорт Шаңырақ, l лор-объект, q испытание,
##  o светильник, n NPC/декор юрты, i ингредиент.

const T_EMPTY := 0
const T_SOLID := 1
const T_PLAT := 2
const T_LADDER := 3
const T_VINE := 4
const T_SPIKE := 5
const T_BREAK := 6
const T_CRACK := 7
const T_BARRIER := 8
const T_SECRET := 9   # разрушаемая стена секрета (как BREAK, но не подсвечивается)

const HLEN := 4   # высота выхода L/R
const VLEN := 3   # ширина выхода U/D

static var _templates: Array = []

static func solid(t: int) -> bool:
	return t == T_SOLID or t == T_BREAK or t == T_CRACK or t == T_BARRIER or t == T_SECRET

# ------------------------------------------------------------------ загрузка шаблонов
static func templates() -> Array:
	if _templates.is_empty():
		_load_templates()
	return _templates

static func _load_templates() -> void:
	var dir := DirAccess.open("res://data/rooms")
	var files: Array = []
	if dir:
		for f in dir.get_files():
			if f.ends_with(".txt"): files.append("res://data/rooms/" + f)
	files.sort()
	for path in files:
		var txt := FileAccess.get_file_as_string(path)
		_parse(txt, path)

static func _parse(txt: String, path: String) -> void:
	var cur = null
	for raw in txt.split("\n"):
		var line: String = raw.rstrip("\r")
		if line.begins_with("@room"):
			cur = {"id": line.substr(5).strip_edges(), "types": ["normal"], "biomes": ["all"], "weight": 1.0, "mirror": true, "rows": []}
		elif line.begins_with("@end"):
			if cur != null:
				_finish(cur, path)
			cur = null
		elif cur != null:
			if line.begins_with("types:"): cur["types"] = Array(line.substr(6).strip_edges().split(" ", false))
			elif line.begins_with("biomes:"): cur["biomes"] = Array(line.substr(7).strip_edges().split(" ", false))
			elif line.begins_with("weight:"): cur["weight"] = float(line.substr(7).strip_edges())
			elif line.begins_with("mirror:"): cur["mirror"] = line.substr(7).strip_edges() == "yes"
			elif line.begins_with("entry:"): cur["entry"] = line.substr(6).strip_edges()
			elif line.strip_edges() != "":
				cur["rows"].append(line)

static func _finish(t: Dictionary, path: String) -> void:
	var rows: Array = t["rows"]
	var w := 0
	for r in rows: w = max(w, r.length())
	for i in rows.size():
		rows[i] = (rows[i] as String).rpad(w, ".")
	t["w"] = w
	t["h"] = rows.size()
	t["exits"] = _find_exits(rows)
	var err := _validate(t)
	if err != "":
		push_error("шаблон %s (%s): %s" % [t["id"], path, err])
		return
	_templates.append(t)
	if t["mirror"]:
		var m := t.duplicate(true)
		m["id"] = t["id"] + "~m"
		if t.has("entry"):
			m["entry"] = {"L": "R", "R": "L"}.get(t["entry"], t["entry"])
		var mr := []
		for r in rows:
			var s := ""
			for i in range((r as String).length() - 1, -1, -1):
				var c: String = r[i]
				if c == "L": c = "R"
				elif c == "R": c = "L"
				s += c
			mr.append(s)
		m["rows"] = mr
		m["exits"] = _find_exits(mr)
		_templates.append(m)

static func _find_exits(rows: Array) -> Array:
	var ex := []
	var h := rows.size()
	var w: int = (rows[0] as String).length()
	# L/R — столбцы 0 и w-1
	for side in ["L", "R"]:
		var x := 0 if side == "L" else w - 1
		var y := 0
		while y < h:
			if (rows[y] as String)[x] == side:
				var y0 := y
				while y < h and (rows[y] as String)[x] == side: y += 1
				ex.append({"dir": side, "x": x, "y": y0, "len": y - y0})
			else:
				y += 1
	for side in ["U", "D"]:
		var y := 0 if side == "U" else h - 1
		var x := 0
		var row: String = rows[y]
		while x < w:
			if row[x] == side:
				var x0 := x
				while x < w and row[x] == side: x += 1
				ex.append({"dir": side, "x": x0, "y": y, "len": x - x0})
			else:
				x += 1
	return ex

static func _validate(t: Dictionary) -> String:
	for e in t["exits"]:
		if (e["dir"] == "L" or e["dir"] == "R") and e["len"] != HLEN: return "выход %s длины %d (нужно %d)" % [e["dir"], e["len"], HLEN]
		if (e["dir"] == "U" or e["dir"] == "D") and e["len"] != VLEN: return "выход %s длины %d (нужно %d)" % [e["dir"], e["len"], VLEN]
	if t["exits"].is_empty() and not ("hub" in t["types"] or "passage" in t["types"]): return "нет выходов"
	return ""

static func biome_templates(biome_id: String, type: String) -> Array:
	var res := []
	for t in templates():
		if type in t["types"] and ("all" in t["biomes"] or biome_id in t["biomes"]):
			res.append(t)
	return res

static func count_for_biome(biome_id: String) -> int:
	var n := 0
	for t in templates():
		if "all" in t["biomes"] or biome_id in t["biomes"]:
			n += 1
	return n

## Уровень из одного шаблона (хаб, Тоқтау).
static func single_room(tpl_id: String, opts: Dictionary) -> Dictionary:
	for t in templates():
		if t["id"] == tpl_id:
			var placed := [{"rect": Rect2i(0, 0, t["w"], t["h"]), "tpl": t, "type": t["types"][0], "used": {}, "links": {}, "main": true, "depth": 0}]
			return _compose(placed, opts, RandomNumberGenerator.new())
	push_error("нет шаблона " + tpl_id)
	return {}

# ------------------------------------------------------------------ генерация
const OPP := {"L": "R", "R": "L", "U": "D", "D": "U"}

## opts: biome_id, n (номер биома 1..7), seed, alt (bool), main_len, specials (Array типов)
static func generate(opts: Dictionary) -> Dictionary:
	var rng := RandomNumberGenerator.new()
	rng.seed = int(opts.get("seed", 1))
	for attempt in 40:
		var res := _try_generate(opts, rng)
		if not res.is_empty():
			res["attempts"] = attempt + 1
			return res
	push_error("генерация не удалась: %s" % str(opts))
	return {}

static func _shuffle(arr: Array, rng: RandomNumberGenerator) -> void:
	for i in range(arr.size() - 1, 0, -1):
		var j := rng.randi_range(0, i)
		var tmp = arr[i]
		arr[i] = arr[j]
		arr[j] = tmp

static func _pick(arr: Array, rng: RandomNumberGenerator):
	var tot := 0.0
	for t in arr: tot += float(t.get("weight", 1.0))
	var x := rng.randf() * tot
	for t in arr:
		x -= float(t.get("weight", 1.0))
		if x <= 0.0: return t
	return arr[arr.size() - 1]

static func _overlaps(placed: Array, r: Rect2i) -> bool:
	for p in placed:
		if (p["rect"] as Rect2i).intersects(r):
			return true
	return false

## Пытается прикрепить комнату типа `type` к свободному выходу комнаты `parent`.
static func _attach(placed: Array, parent: Dictionary, type: String, biome_id: String, rng: RandomNumberGenerator, dirs_pref := [], secret := false) -> Dictionary:
	var cands: Array = biome_templates(biome_id, type)
	if cands.is_empty(): return {}
	var exits := []
	for i in parent["tpl"]["exits"].size():
		if not parent["used"].has(i): exits.append(i)
	if exits.is_empty(): return {}
	# перемешиваем, предпочтительные направления — первыми
	_shuffle(exits, rng)
	if not dirs_pref.is_empty():
		exits.sort_custom(func(a, b):
			var da: int = dirs_pref.find(parent["tpl"]["exits"][a]["dir"])
			var db: int = dirs_pref.find(parent["tpl"]["exits"][b]["dir"])
			if da < 0: da = 99
			if db < 0: db = 99
			return da < db)
	for ei in exits:
		var e: Dictionary = parent["tpl"]["exits"][ei]
		if secret and (e["dir"] == "U" or e["dir"] == "D"): continue
		var need: String = OPP[e["dir"]]
		var tries := cands.duplicate()
		for k in min(tries.size(), 14):
			var t: Dictionary = _pick(tries, rng)
			tries.erase(t)
			var tex := []
			for j in t["exits"].size():
				if t["exits"][j]["dir"] == need and (not t.has("entry") or t["entry"] == need): tex.append(j)
			_shuffle(tex, rng)
			for j in tex:
				var e2: Dictionary = t["exits"][j]
				var pr: Rect2i = parent["rect"]
				var nx := 0
				var ny := 0
				match e["dir"]:
					"R":
						nx = pr.position.x + pr.size.x
						ny = pr.position.y + e["y"] - e2["y"]
					"L":
						nx = pr.position.x - t["w"]
						ny = pr.position.y + e["y"] - e2["y"]
					"D":
						ny = pr.position.y + pr.size.y
						nx = pr.position.x + e["x"] - e2["x"]
					"U":
						ny = pr.position.y - t["h"]
						nx = pr.position.x + e["x"] - e2["x"]
				var r := Rect2i(nx, ny, t["w"], t["h"])
				if _overlaps(placed, r): continue
				var room := {"tpl": t, "rect": r, "used": {j: true}, "type": type, "idx": placed.size(),
					"parent": parent["idx"], "secret": secret, "depth": int(parent.get("depth", 0)) + 1}
				parent["used"][ei] = true
				room["link_from"] = {"room": parent["idx"], "exit": ei}
				parent.get_or_add("links", {})[ei] = {"room": room["idx"], "secret": secret}
				room.get_or_add("links", {})[j] = {"room": parent["idx"], "secret": secret}
				placed.append(room)
				return room
	return {}

## Отменяет последнее прикрепление (комната должна быть последней в списке).
static func _detach(placed: Array, room: Dictionary) -> void:
	if placed.is_empty() or placed[placed.size() - 1] != room: return
	var lf: Dictionary = room.get("link_from", {})
	if not lf.is_empty():
		var par: Dictionary = placed[lf["room"]]
		par["used"].erase(lf["exit"])
		par.get("links", {}).erase(lf["exit"])
	placed.pop_back()

static func _try_generate(opts: Dictionary, rng: RandomNumberGenerator) -> Dictionary:
	var biome_id: String = opts.get("biome_id", "bulaq")
	var n: int = int(opts.get("n", 1))
	var main_len: int = int(opts.get("main_len", 7 + min(n, 5) / 2 + rng.randi_range(0, 2)))
	var placed: Array = []
	var ent_t := biome_templates(biome_id, "altentry" if opts.get("alt", false) else "entrance")
	if ent_t.is_empty(): ent_t = biome_templates(biome_id, "entrance")
	var t0: Dictionary = _pick(ent_t, rng)
	placed.append({"tpl": t0, "rect": Rect2i(0, 0, t0["w"], t0["h"]), "used": {}, "type": "entrance", "idx": 0, "parent": -1, "depth": 0, "links": {}})
	# основной путь
	var cur: Dictionary = placed[0]
	var main := [cur]
	var pref_cycle := [["R", "D", "U"], ["R", "U", "D"], ["D", "R"], ["R"], ["U", "R"]]
	for i in main_len:
		var pref: Array = pref_cycle[rng.randi() % pref_cycle.size()]
		var nr := _attach(placed, cur, "normal", biome_id, rng, pref)
		if nr.is_empty():
			# откат к предыдущей комнате основного пути
			var ok := false
			for back in range(main.size() - 2, -1, -1):
				nr = _attach(placed, main[back], "normal", biome_id, rng, pref)
				if not nr.is_empty():
					ok = true
					break
			if not ok: return {}
		nr["main"] = true
		main.append(nr)
		cur = nr
	# арена босса в конце пути
	var boss_type := "boss"
	if opts.get("alt", false): boss_type = "altend"
	var br := {}
	for back in range(main.size() - 1, max(-1, main.size() - 4), -1):
		br = _attach(placed, main[back], boss_type, biome_id, rng, ["R", "D", "U"])
		if not br.is_empty(): break
	if br.is_empty(): return {}
	br["main"] = true
	# второй выход: рунные ворота + комната с аркой (после арены босса)
	var alt_rune: String = opts.get("alt_rune", "")
	if alt_rune != "":
		var gate := _attach(placed, br, "gate_" + alt_rune, biome_id, rng)
		if gate.is_empty(): return {}
		var altr := _attach(placed, gate, "alt", biome_id, rng)
		if altr.is_empty(): return {}
	# ответвления
	var specials: Array = opts.get("specials", ["shop", "tumar", "tumar", "treasure", "tan", "secret", "challenge", "lore", "cursed", "secret"])
	var mid_main := main.slice(1, main.size())
	for sp in specials:
		var done := false
		# хозяева: сначала комнаты основного пути, затем любые обычные (ответвления-переходы)
		var order := mid_main.duplicate()
		_shuffle(order, rng)
		var extra := []
		for pr in placed:
			if pr.get("type", "") == "normal" and not (pr in order): extra.append(pr)
		_shuffle(extra, rng)
		order.append_array(extra)
		for host in order:
			var r := {}
			if sp == "secret":
				r = _attach(placed, host, "secret", biome_id, rng, [], true)
			else:
				r = _attach(placed, host, sp, biome_id, rng)
				if r.is_empty():
					# переход из одной-двух обычных комнат
					var conn := _attach(placed, host, "normal", biome_id, rng)
					if not conn.is_empty():
						r = _attach(placed, conn, sp, biome_id, rng)
						if r.is_empty():
							var conn2 := _attach(placed, conn, "normal", biome_id, rng)
							if not conn2.is_empty():
								r = _attach(placed, conn2, sp, biome_id, rng)
								if r.is_empty(): _detach(placed, conn2)
						if r.is_empty():
							_detach(placed, conn)
			if not r.is_empty():
				done = true
				break
		if not done and sp in ["shop", "tumar"]:
			return {}  # обязательные комнаты должны быть
	return _compose(placed, opts, rng)

static func _compose(placed: Array, opts: Dictionary, rng: RandomNumberGenerator) -> Dictionary:
	var minx := 1 << 30
	var miny := 1 << 30
	var maxx := -(1 << 30)
	var maxy := -(1 << 30)
	for p in placed:
		var r: Rect2i = p["rect"]
		minx = min(minx, r.position.x); miny = min(miny, r.position.y)
		maxx = max(maxx, r.end.x); maxy = max(maxy, r.end.y)
	var pad := 3
	var W := maxx - minx + pad * 2
	var H := maxy - miny + pad * 2
	var cells := PackedByteArray(); cells.resize(W * H); cells.fill(T_SOLID)
	var back := PackedByteArray(); back.resize(W * H); back.fill(0)
	var room_of := PackedInt32Array(); room_of.resize(W * H); room_of.fill(-1)
	var ents := []
	var spawn := Vector2.ZERO
	var exitp := Vector2.ZERO
	var rooms := []
	for p in placed:
		var t: Dictionary = p["tpl"]
		var ox: int = p["rect"].position.x - minx + pad
		var oy: int = p["rect"].position.y - miny + pad
		var rows: Array = t["rows"]
		var used: Dictionary = p["used"]
		var links: Dictionary = p.get("links", {})
		# какие столбцы имеют открытый вертикальный выход
		var vcols := {}
		var vall := {}
		for i in t["exits"].size():
			var e: Dictionary = t["exits"][i]
			if used.has(i) and (e["dir"] == "U" or e["dir"] == "D"):
				vcols[e["x"] + 1] = true   # лестница — только средний столбец выхода
				for xx in range(e["x"], e["x"] + e["len"]): vall[xx] = true
		var exit_open := {}
		var exit_secret := {}
		for i in t["exits"].size():
			var e: Dictionary = t["exits"][i]
			var open := used.has(i)
			var sec: bool = open and links.has(i) and links[i]["secret"]
			if e["dir"] == "L" or e["dir"] == "R":
				for y in range(e["y"], e["y"] + e["len"]):
					exit_open[Vector2i(e["x"], y)] = open
					exit_secret[Vector2i(e["x"], y)] = sec
			else:
				for x in range(e["x"], e["x"] + e["len"]):
					exit_open[Vector2i(x, e["y"])] = open
					exit_secret[Vector2i(x, e["y"])] = sec
		var ri := rooms.size()
		rooms.append({"rect": Rect2i(ox, oy, t["w"], t["h"]), "type": p["type"], "tpl": t["id"], "main": p.get("main", false), "secret": p.get("secret", false), "depth": p.get("depth", 0)})
		for y in t["h"]:
			var row: String = rows[y]
			for x in t["w"]:
				var c: String = row[x]
				var gx: int = ox + x
				var gy: int = oy + y
				var gi: int = gy * W + gx
				room_of[gi] = ri
				var tt := T_EMPTY
				match c:
					"#": tt = T_SOLID
					"-": tt = T_PLAT
					"H": tt = T_LADDER
					"h": tt = T_LADDER if vcols.has(x) else T_EMPTY
					"d":
						# толща пола над нижним выходом: проём (с лестницей), если выход открыт
						if vall.has(x): tt = T_LADDER if vcols.has(x) else T_EMPTY
						else: tt = T_SOLID
					"^": tt = T_SPIKE
					"B": tt = T_BREAK
					"b": tt = T_SECRET
					"W": tt = T_CRACK
					"|": tt = T_EMPTY
					"L", "R":
						var k := Vector2i(x, y)
						if exit_open.get(k, false):
							tt = T_SECRET if exit_secret.get(k, false) else T_EMPTY
						else:
							tt = T_SOLID
					"U", "D":
						var k2 := Vector2i(x, y)
						if exit_open.get(k2, false):
							if exit_secret.get(k2, false): tt = T_SECRET
							else: tt = T_LADDER if vcols.has(x) else T_EMPTY
						else:
							tt = T_SOLID
					_:
						tt = T_EMPTY
				cells[gi] = tt
				if tt != T_SOLID:
					back[gi] = 1
				var wx: float = gx * 16.0 + 8.0
				var wy: float = gy * 16.0 + 16.0   # низ клетки (ноги)
				match c:
					"e": ents.append({"t": "enemy", "x": wx, "y": wy, "air": false, "room": ri})
					"E": ents.append({"t": "enemy", "x": wx, "y": wy, "air": false, "room": ri, "elite": true})
					"f": ents.append({"t": "enemy", "x": wx, "y": wy - 8.0, "air": true, "room": ri})
					"c": ents.append({"t": "chest", "x": wx, "y": wy, "room": ri, "chance": 0.45})
					"C": ents.append({"t": "chest", "x": wx, "y": wy, "room": ri, "chance": 1.0})
					"k": ents.append({"t": "cursed", "x": wx, "y": wy, "room": ri})
					"T": ents.append({"t": "tumar", "x": wx, "y": wy, "room": ri})
					"S": ents.append({"t": "shop", "x": wx, "y": wy, "room": ri})
					"K": ents.append({"t": "kydyr", "x": wx, "y": wy, "room": ri})
					"F": ents.append({"t": "usta", "x": wx, "y": wy, "room": ri})
					"P": spawn = Vector2(wx, wy)
					"X": exitp = Vector2(wx, wy); ents.append({"t": "exit", "x": wx, "y": wy, "room": ri})
					"a": ents.append({"t": "altexit", "x": wx, "y": wy, "room": ri})
					"O": ents.append({"t": "boss", "x": wx, "y": wy, "room": ri})
					"Z": ents.append({"t": "tandoor", "x": wx, "y": wy, "room": ri})
					"g": ents.append({"t": "sprout", "x": wx, "y": wy, "room": ri})
					"z": ents.append({"t": "teleport", "x": wx, "y": wy, "room": ri})
					"l": ents.append({"t": "lore", "x": wx, "y": wy, "room": ri})
					"q": ents.append({"t": "challenge", "x": wx, "y": wy, "room": ri})
					"o": ents.append({"t": "light", "x": wx, "y": wy - 8.0, "room": ri})
					"s": ents.append({"t": "sandyq", "x": wx, "y": wy, "room": ri})
					"n": ents.append({"t": "deco", "x": wx, "y": wy, "room": ri})
					"i": ents.append({"t": "ingredient", "x": wx, "y": wy, "room": ri})
					"B": ents.append({"t": "food_wall", "x": wx, "y": wy, "room": ri})
					"|": ents.append({"t": "lock", "gx": gx, "gy": gy, "room": ri})
	return {"w": W, "h": H, "cells": cells, "back": back, "room_of": room_of, "rooms": rooms,
		"entities": ents, "spawn": spawn, "exit": exitp, "biome_id": opts.get("biome_id", "bulaq"),
		"n": opts.get("n", 1), "seed": opts.get("seed", 1)}

# ------------------------------------------------------------------ проверка достижимости
## Приближённая проверка проходимости по клеткам (героиня 1×2 клетки, прыжок 4 тайла,
## захват уступа +1, пролёт ≤ 5–6). abilities: double, climb, tulpar, baishesh, shanyraq.
## Возвращает множество достижимых клеток (Vector2i ноги -> true).
static func reachable(L: Dictionary, start: Vector2, abilities := {}) -> Dictionary:
	var W: int = L["w"]
	var H: int = L["h"]
	var cells: PackedByteArray = (L["cells"] as PackedByteArray).duplicate()
	var tulpar: bool = abilities.get("tulpar", false)
	var dbl: bool = abilities.get("double", false)
	var climb: bool = abilities.get("climb", false)
	var tps: Array = []
	for e in L.get("entities", []):
		if e["t"] == "sprout" and abilities.get("baishesh", false):
			var sx := int(e["x"] / 16.0)
			var sy := int((e["y"] - 1.0) / 16.0)
			var yy := sy
			while yy > 0:
				var t: int = cells[yy * W + sx]
				if solid(t): break
				if t == T_EMPTY or t == T_LADDER: cells[yy * W + sx] = T_VINE
				yy -= 1
		elif e["t"] == "teleport" and abilities.get("shanyraq", false):
			tps.append(Vector2i(int(e["x"] / 16.0), int((e["y"] - 1.0) / 16.0)))
	var tt := func(x: int, y: int) -> int:
		if x < 0 or y < 0 or x >= W or y >= H: return T_SOLID
		var t: int = cells[y * W + x]
		if t == T_BREAK or t == T_SECRET or t == T_BARRIER: return T_EMPTY
		if t == T_CRACK: return T_EMPTY if tulpar else T_SOLID
		return t
	var pas := func(x: int, y: int) -> bool:
		return tt.call(x, y) != T_SOLID
	var fits := func(x: int, y: int) -> bool:
		return pas.call(x, y) and pas.call(x, y - 1)
	var climbable := func(x: int, y: int) -> bool:
		var t: int = tt.call(x, y)
		return t == T_LADDER or t == T_VINE
	var support := func(x: int, y: int) -> bool:
		var b: int = tt.call(x, y + 1)
		if b == T_SOLID or b == T_PLAT: return true
		if (b == T_LADDER or b == T_VINE) and not climbable.call(x, y): return true
		return climbable.call(x, y)
	var fall := func(x: int, y: int) -> Vector2i:
		if not fits.call(x, y): return Vector2i(-1, -1)
		var yy := y
		while yy < H - 1:
			if support.call(x, yy): return Vector2i(x, yy)
			if not fits.call(x, yy + 1): return Vector2i(x, yy)
			yy += 1
		return Vector2i(-1, -1)
	var max_dx := func(rise: int) -> int:
		if dbl:
			if rise <= 2: return 7
			if rise <= 6: return 5
			if rise <= 8: return 1
			return -1
		if rise <= 0: return 6
		if rise <= 2: return 5
		if rise == 3: return 4
		if rise == 4: return 3
		if rise == 5: return 1
		return -1
	var max_rise := 8 if dbl else 5
	var sx0 := int(start.x / 16.0)
	var sy0 := int((start.y - 1.0) / 16.0)
	var s0: Vector2i = fall.call(sx0, sy0)
	var seen := {}
	if s0.x < 0:
		# старт на лестнице/в узком месте — берём как есть
		s0 = Vector2i(sx0, sy0)
	var q := [s0]
	seen[s0] = true
	var tp_used := false
	while not q.is_empty():
		var c: Vector2i = q.pop_back()
		var x := c.x
		var y := c.y
		var nx := []
		var on_climb: bool = climbable.call(x, y)
		var grounded: bool = support.call(x, y)
		# ходьба / сход с края
		for dx in [-1, 1]:
			if fits.call(x + dx, y):
				var f: Vector2i = fall.call(x + dx, y)
				if f.x >= 0: nx.append(f)
		# вниз: платформа / лестница
		var below: int = tt.call(x, y + 1)
		if below == T_PLAT:
			var f2: Vector2i = fall.call(x, y + 1)
			if f2.x >= 0: nx.append(f2)
		if below == T_LADDER or below == T_VINE:
			nx.append(Vector2i(x, y + 1))
		if on_climb and not grounded:
			var f4: Vector2i = fall.call(x, y)
			if f4.x >= 0: nx.append(f4)
		# вверх по лестнице/лозе
		if (on_climb or climbable.call(x, y - 1)) and fits.call(x, y - 1):
			nx.append(Vector2i(x, y - 1))
		# прыжки
		if grounded or on_climb:
			# высота свободного подъёма над головой
			var free_up := 0
			while free_up < max_rise and pas.call(x, y - 2 - free_up):
				free_up += 1
			for rise in range(1, free_up + 1):
				var md: int = max_dx.call(rise)
				if md < 0: break
				var ty := y - rise
				for dx in range(-md, md + 1):
					var tx := x + dx
					if not fits.call(tx, ty) or not support.call(tx, ty): continue
					# горизонталь на высоте цели свободна
					var ok := true
					var st := 1 if dx > 0 else -1
					var xx := x
					while xx != tx:
						xx += st
						if not fits.call(xx, ty):
							ok = false
							break
					if ok: nx.append(Vector2i(tx, ty))
			# прыжки на том же уровне / вниз с пролётом
			for dx in range(-max_dx.call(0), max_dx.call(0) + 1):
				if abs(dx) < 2: continue
				var tx2 := x + dx
				for arc in [0, 1, 2]:
					var ok2 := true
					var st2 := 1 if dx > 0 else -1
					var xx2 := x
					if arc > 0 and arc > free_up: break
					while xx2 != tx2:
						xx2 += st2
						if not fits.call(xx2, y - arc):
							ok2 = false
							break
					if ok2:
						var f3: Vector2i = fall.call(tx2, y - arc)
						if f3.x >= 0: nx.append(f3)
						break
		# лазание по стенам (Барыс тырнағы)
		if climb:
			for dx in [-1, 1]:
				var yy := y
				while yy > 1 and fits.call(x, yy - 1) and (tt.call(x + dx, yy) == T_SOLID or tt.call(x + dx, yy - 1) == T_SOLID):
					yy -= 1
					nx.append(Vector2i(x, yy))
				var f5: Vector2i = fall.call(x + dx, yy - 1)
				if f5.x >= 0 and f5.y <= yy: nx.append(f5)
		# телепорты Шаңырақ
		if not tps.is_empty() and not tp_used:
			for tp in tps:
				if abs(tp.x - x) <= 1 and abs(tp.y - y) <= 1:
					tp_used = true
					for tp2 in tps:
						var f6: Vector2i = fall.call(tp2.x, tp2.y)
						if f6.x >= 0: nx.append(f6)
					break
		for n in nx:
			if n.x < 0 or n.y < 0 or n.x >= W or n.y >= H: continue
			if not seen.has(n):
				seen[n] = true
				q.append(n)
	return seen

## Проверка «сущность достижима»: есть достижимая клетка рядом (в пределах радиуса).
static func near_reachable(seen: Dictionary, p: Vector2, r := 2) -> bool:
	var cx := int(p.x / 16.0)
	var cy := int((p.y - 1.0) / 16.0)
	for dy in range(-r, r + 1):
		for dx in range(-r, r + 1):
			if seen.has(Vector2i(cx + dx, cy + dy)): return true
	return false
