extends SceneTree
## Автотест генератора: шаблоны и N сидов на каждый биом.
## Запуск: godot --headless --path . -s tests/test_levelgen.gd -- [seeds]

const BIOMES := ["bulaq", "tuz", "diirmen", "dala", "shatqal", "zhailau", "saray"]
const ALT_RUNES := {"bulaq": "barys", "tuz": "samuryq", "diirmen": "tulpar", "dala": "shanyraq", "shatqal": "baishesh"}
const RUNE_AB := {"barys": "climb", "samuryq": "double", "tulpar": "tulpar", "shanyraq": "shanyraq", "baishesh": "baishesh"}

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var seeds := 1000
	if args.size() > 0: seeds = int(args[0])
	# второй аргумент (необязательно): номера биомов через запятую, например 2,3
	var only: Array = []
	if args.size() > 1:
		for x in args[1].split(","): only.append(int(x))
	var fails := 0
	fails += test_templates()
	fails += test_biomes(seeds, only)
	print("ИТОГ: ", "OK" if fails == 0 else "ОШИБОК %d" % fails)
	quit(1 if fails > 0 else 0)

func room_level(t: Dictionary, only: Array = []) -> Dictionary:
	var used := {}
	for i in t["exits"].size():
		if only.is_empty() or i in only: used[i] = true
	var placed := [{"tpl": t, "rect": Rect2i(0, 0, t["w"], t["h"]), "used": used, "type": "t", "idx": 0, "links": {}}]
	var rng := RandomNumberGenerator.new()
	return LevelGen._compose(placed, {}, rng)

func exit_cells(t: Dictionary, e: Dictionary) -> Array:
	var res := []
	var pad := 3
	if e["dir"] == "L" or e["dir"] == "R":
		for y in range(e["y"], e["y"] + e["len"]): res.append(Vector2i(e["x"] + pad, y + pad))
	else:
		for x in range(e["x"], e["x"] + e["len"]): res.append(Vector2i(x + pad, e["y"] + pad))
	return res

func start_of(t: Dictionary, e: Dictionary) -> Vector2:
	var pad := 3
	if e["dir"] == "L" or e["dir"] == "R":
		return Vector2((e["x"] + pad) * 16 + 8, (e["y"] + e["len"] - 1 + pad) * 16 + 15)
	if e["dir"] == "U":
		return Vector2((e["x"] + 1 + pad) * 16 + 8, (e["y"] + 2 + pad) * 16 + 15)
	return Vector2((e["x"] + 1 + pad) * 16 + 8, (e["y"] - 1 + pad) * 16 + 15)

func test_templates() -> int:
	var fails := 0
	var all := LevelGen.templates()
	print("шаблонов (с зеркальными): ", all.size())
	for b in BIOMES:
		print("  биом %s: %d шаблонов" % [b, LevelGen.count_for_biome(b)])
	for t in all:
		var types: Array = t["types"]
		var L := room_level(t)
		var is_gate := false
		var ab := {}
		for ty in types:
			if (ty as String).begins_with("gate_"):
				is_gate = true
				ab[RUNE_AB[(ty as String).substr(5)]] = true
		for i in t["exits"].size():
			var e: Dictionary = t["exits"][i]
			for j in t["exits"].size():
				if i == j: continue
				# как в настоящем уровне: открыты только эти два выхода (лестницы под
				# неиспользованными верхними выходами исчезают)
				var Lij := room_level(t, [i, j])
				var seen := LevelGen.reachable(Lij, start_of(t, e), ab)
				var ok := false
				for c in exit_cells(t, t["exits"][j]):
					if seen.has(c) or seen.has(c + Vector2i(0, 0)): ok = true
					# выход сверху: достаточно стоять под ним
					if seen.has(c + Vector2i(0, 1)) or seen.has(c + Vector2i(1, 0)) or seen.has(c + Vector2i(-1, 0)): ok = true
				if not ok:
					if is_gate or "alt" in types: continue
					print("  ШАБЛОН %s: из выхода %s(%d) не достичь выхода %s(%d)" % [t["id"], e["dir"], i, t["exits"][j]["dir"], j])
					fails += 1
		if is_gate:
			# без руны дальний выход недостижим
			var e0: Dictionary = t["exits"][0]
			for ee in t["exits"]:
				if ee["dir"] == t.get("entry", "L"):
					e0 = ee
					break
			var seen0 := LevelGen.reachable(L, start_of(t, e0), {})
			for e2 in t["exits"]:
				if e2 == e0: continue
				for c in exit_cells(t, e2):
					if seen0.has(c):
						print("  ВОРОТА %s проходимы без руны!" % t["id"])
						fails += 1
						break
	return fails

func test_biomes(seeds: int, only: Array = []) -> int:
	var fails := 0
	for bi in BIOMES.size():
		if not only.is_empty() and not ((bi + 1) in only): continue
		var b: String = BIOMES[bi]
		var t0 := Time.get_ticks_msec()
		var bad := 0
		var rooms_total := 0
		var attempts := 0
		for s in seeds:
			var opts := {"biome_id": b, "n": bi + 1, "seed": 1000 + s * 7919}
			if ALT_RUNES.has(b): opts["alt_rune"] = ALT_RUNES[b]
			var L := LevelGen.generate(opts)
			if L.is_empty():
				bad += 1
				if bad < 4: print("  %s seed %d: генерация не удалась" % [b, opts["seed"]])
				continue
			attempts += int(L["attempts"])
			rooms_total += L["rooms"].size()
			var seen := LevelGen.reachable(L, L["spawn"], {})
			var errs := []
			if not LevelGen.near_reachable(seen, L["exit"], 2): errs.append("выход X")
			for e in L["entities"]:
				var need := false
				match e["t"]:
					"shop", "tumar", "boss", "tandoor", "challenge", "cursed", "lore": need = true
					"chest": need = e.get("chance", 0) >= 1.0 and L["rooms"][e["room"]]["type"] != "alt" and L["rooms"][e["room"]]["type"] != "secret"
				if need and not LevelGen.near_reachable(seen, Vector2(e["x"], e["y"]), 2):
					errs.append("%s(%s)" % [e["t"], L["rooms"][e["room"]]["tpl"]])
			# второй выход: без руны — нет, с руной — да
			if ALT_RUNES.has(b):
				for e in L["entities"]:
					if e["t"] == "altexit":
						if LevelGen.near_reachable(seen, Vector2(e["x"], e["y"]), 1):
							errs.append("второй выход доступен без руны")
						var ab := {RUNE_AB[ALT_RUNES[b]]: true}
						var seen2 := LevelGen.reachable(L, L["spawn"], ab)
						if not LevelGen.near_reachable(seen2, Vector2(e["x"], e["y"]), 2):
							errs.append("второй выход недоступен с руной")
			if not errs.is_empty():
				bad += 1
				if bad < 6: print("  %s seed %d: недостижимо: %s" % [b, opts["seed"], ", ".join(errs)])
		var dt := Time.get_ticks_msec() - t0
		print("биом %d %s: %d сидов, ошибок %d, комнат в среднем %.1f, попыток %.2f, %.1f мс/сид" % [bi + 1, b, seeds, bad, float(rooms_total) / max(1, seeds - bad), float(attempts) / max(1, seeds - bad), float(dt) / seeds])
		fails += bad
	return fails
