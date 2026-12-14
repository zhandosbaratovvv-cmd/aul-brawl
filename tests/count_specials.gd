extends SceneTree
## Сколько раз особые комнаты попадают в уровень (по сидам). Запуск:
## godot --headless --path . -s tests/count_specials.gd -- <seeds>
func _init() -> void:
	var n := 30
	var args := OS.get_cmdline_user_args()
	if args.size() > 0: n = int(args[0])
	var biomes := ["bulaq", "tuz", "diirmen", "dala", "shatqal", "zhailau", "saray"]
	for bi in biomes.size():
		var cnt := {}
		for sd in n:
			var L := LevelGen.generate({"biome_id": biomes[bi], "n": bi + 1, "seed": sd * 7919 + 13})
			if L.is_empty():
				cnt["FAIL"] = cnt.get("FAIL", 0) + 1
				continue
			var seen := {}
			for r in L["rooms"]: seen[r["type"]] = true
			for t in seen: cnt[t] = cnt.get(t, 0) + 1
		print(biomes[bi], " ", cnt)
	quit()
