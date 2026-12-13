extends SceneTree
## Печатает шаблон и достижимые клетки из выхода N. -- <room_id> <exit_index> [abilities,...]
func _init() -> void:
	var a := OS.get_cmdline_user_args()
	var id: String = a[0]
	var ei := int(a[1]) if a.size() > 1 else 0
	var ab := {}
	if a.size() > 2:
		for k in a[2].split(","): ab[k] = true
	for t in LevelGen.templates():
		if t["id"] != id: continue
		var used := {}
		for i in t["exits"].size(): used[i] = true
		var placed := [{"tpl": t, "rect": Rect2i(0, 0, t["w"], t["h"]), "used": used, "type": "t", "idx": 0, "links": {}}]
		var L: Dictionary = LevelGen._compose(placed, {}, RandomNumberGenerator.new())
		var e: Dictionary = t["exits"][ei]
		var pad := 3
		var st: Vector2
		if e["dir"] == "L" or e["dir"] == "R": st = Vector2((e["x"] + pad) * 16 + 8, (e["y"] + e["len"] - 1 + pad) * 16 + 15)
		elif e["dir"] == "U": st = Vector2((e["x"] + 1 + pad) * 16 + 8, (e["y"] + 2 + pad) * 16 + 15)
		else: st = Vector2((e["x"] + 1 + pad) * 16 + 8, (e["y"] - 1 + pad) * 16 + 15)
		var seen: Dictionary = LevelGen.reachable(L, st, ab)
		var ch := {0: ".", 1: "#", 2: "-", 3: "H", 4: "v", 5: "^", 6: "B", 7: "W", 8: "|", 9: "b"}
		for y in range(pad - 1, pad + t["h"] + 1):
			var row := ""
			for x in range(pad - 1, pad + t["w"] + 1):
				var c: String = ch.get(L["cells"][y * L["w"] + x], "?")
				if seen.has(Vector2i(x, y)): c = "o" if c == "." else "*"
				if Vector2i(x, y) == Vector2i(int(st.x / 16), int((st.y - 1) / 16)): c = "S"
				row += c
			print(row)
	quit()
