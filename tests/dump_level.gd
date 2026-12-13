extends SceneTree
## Отладка: генерирует уровень и сохраняет карту в PNG. -- <biome_id> <seed> <out.png>
func _init() -> void:
	var a := OS.get_cmdline_user_args()
	var b: String = a[0] if a.size() > 0 else "bulaq"
	var sd: int = int(a[1]) if a.size() > 1 else 1000
	var out: String = a[2] if a.size() > 2 else "/tmp/level.png"
	var opts := {"biome_id": b, "n": 1, "seed": sd, "alt_rune": "barys"}
	var L: Dictionary = LevelGen.generate(opts)
	var types := {}
	for r in L["rooms"]:
		types[r["type"]] = types.get(r["type"], 0) + 1
	print("комнат: ", L["rooms"].size(), " ", types, " размер ", L["w"], "x", L["h"], " попыток ", L["attempts"])
	var seen: Dictionary = LevelGen.reachable(L, L["spawn"], {})
	var W: int = L["w"]
	var H: int = L["h"]
	var img := Image.create(W * 3, H * 3, false, Image.FORMAT_RGB8)
	var cols := {0: Color(0.1, 0.1, 0.15), 1: Color(0.45, 0.45, 0.5), 2: Color(0.7, 0.5, 0.2), 3: Color(0.9, 0.8, 0.2), 4: Color(0.2, 0.8, 0.2), 5: Color(0.9, 0.1, 0.1), 6: Color(0.6, 0.4, 0.3), 7: Color(0.8, 0.3, 0.8), 8: Color(0.3, 0.3, 0.9), 9: Color(0.5, 0.35, 0.3)}
	for y in H:
		for x in W:
			var t: int = L["cells"][y * W + x]
			var c: Color = cols.get(t, Color.WHITE)
			if seen.has(Vector2i(x, y)): c = c.lerp(Color(0.2, 0.9, 1.0), 0.6)
			img.fill_rect(Rect2i(x * 3, y * 3, 3, 3), c)
	for e in L["entities"]:
		var c2 := Color.WHITE
		match e["t"]:
			"enemy": c2 = Color.RED
			"exit": c2 = Color.GREEN
			"boss": c2 = Color.MAGENTA
			"shop": c2 = Color.YELLOW
			"tumar": c2 = Color.ORANGE
			"chest": c2 = Color.GOLD
			"altexit": c2 = Color.CYAN
		if e.has("x"):
			img.fill_rect(Rect2i(int(e["x"] / 16.0) * 3 - 1, int((e["y"] - 1) / 16.0) * 3 - 1, 5, 5), c2)
	var sp: Vector2 = L["spawn"]
	img.fill_rect(Rect2i(int(sp.x / 16) * 3 - 2, int((sp.y - 1) / 16) * 3 - 2, 7, 7), Color.WHITE)
	img.save_png(out)
	for r in L["rooms"]:
		print("  ", r["type"], " ", r["tpl"], " ", r["rect"])
	print("exit ", L["exit"], " near=", LevelGen.near_reachable(seen, L["exit"], 2), " seen=", seen.size())
	for e in L["entities"]:
		if e["t"] in ["boss", "exit", "shop", "tumar"]:
			print(e["t"], " cell ", int(e["x"]/16), ",", int((e["y"]-1)/16), " near ", LevelGen.near_reachable(seen, Vector2(e["x"], e["y"]), 2))
	quit()
