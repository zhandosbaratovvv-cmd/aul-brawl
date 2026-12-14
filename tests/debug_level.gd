extends SceneTree
## Отладка: ASCII-карта уровня с недостижимыми клетками и границами комнат.
## godot --headless --path . -s tests/debug_level.gd -- <biome 1..7> <seed> [alt_rune]
const BIOMES := ["bulaq", "tuz", "diirmen", "dala", "shatqal", "zhailau", "saray"]
const ALT_RUNES := {"bulaq": "barys", "tuz": "samuryq", "diirmen": "tulpar", "dala": "shanyraq", "shatqal": "baishesh"}
func _init() -> void:
	var a := OS.get_cmdline_user_args()
	var bi := int(a[0]) - 1
	var sd := int(a[1])
	var b: String = BIOMES[bi]
	var opts := {"biome_id": b, "n": bi + 1, "seed": sd}
	if ALT_RUNES.has(b): opts["alt_rune"] = ALT_RUNES[b]
	var L := LevelGen.generate(opts)
	if L.is_empty():
		print("EMPTY"); quit(); return
	var seen := LevelGen.reachable(L, L["spawn"], {})
	var W: int = L["w"]
	var H: int = L["h"]
	print("rooms:")
	for i in L["rooms"].size():
		var r = L["rooms"][i]
		print("  %d %s %s %s main=%s" % [i, r["type"], r["tpl"], str(r["rect"]), str(r["main"])])
	var lines := []
	for y in H:
		var s := ""
		for x in W:
			var t: int = L["cells"][y * W + x]
			var c := "?"
			match t:
				LevelGen.T_SOLID: c = "#"
				LevelGen.T_EMPTY: c = "." if seen.has(Vector2i(x, y)) else "x"
				LevelGen.T_PLAT: c = "-"
				LevelGen.T_LADDER: c = "H"
				LevelGen.T_SPIKE: c = "^"
				LevelGen.T_SECRET: c = "b"
				_: c = str(t)
			s += c
		lines.append(s)
	var sp: Vector2 = L["spawn"]
	print("spawn ", sp, " exit ", L["exit"])
	for l in lines: print(l)
	quit()
