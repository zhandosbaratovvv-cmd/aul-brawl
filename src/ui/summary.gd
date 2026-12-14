extends Control
## Экран итогов забега.

var params := {}

func _ready() -> void:
	params = get_meta("params", {})
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	theme = UI.theme()
	var won: bool = params.get("won", G.run.get("won", false))
	Snd.music("victory" if won else "yurt")
	var bg := TextureRect.new()
	bg.texture = G.tex("res://assets/bg/yurt_in.png" if not won else "res://assets/scenes/final5.png")
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	bg.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	bg.modulate = Color(0.5, 0.5, 0.6)
	add_child(bg)
	var m := UI.modal(self, "Наурыз келді!" if won else "Үкі вернуло Балаусу домой", 440)
	var vb: VBoxContainer = m[1]
	var r: Dictionary = G.run
	var lines := []
	if not r.is_empty():
		var bi := int(r.get("biome", 0))
		lines.append("Биом: %d — %s" % [bi + 1, G.biomes[bi]["name"]])
		lines.append("Время: %s" % G.fmt_time(float(r.get("time", 0.0))))
		lines.append("Врагов побеждено: %d" % int(r.get("kills", 0)))
		lines.append("Ингредиентов: %d из 7" % (r.get("ingredients", []) as Array).size())
		lines.append("Теңге: %d    Нұр: %d%s" % [int(r.get("tenge", 0)), int(r.get("nur", 0)), "" if won else " (потерян)"])
		lines.append("Тұмары: %d    Предметов взято: %d" % [int(r.get("tumars", 0)), int(r.get("items_found", 0))])
		if int(r.get("zhuldyz", 0)) > 0: lines.append("Жұлдыз: %s" % "★".repeat(int(r["zhuldyz"])))
		if r.get("daily", false): lines.append("Ежедневный путь " + G.today_key())
	for l in lines:
		vb.add_child(UI.label(l))
	for c in Costumes.check_unlocks():
		vb.add_child(UI.label("Новый костюм: " + Costumes.name_of(c), G.COLOR_GOLD))
	G.save_meta()
	if won and int(G.meta.get("wins", 0)) == 1:
		vb.add_child(UI.wrap_label("Открыты уровни сложности «Жұлдыз»! Выбери их в главном меню.", 420, G.COLOR_GOLD))
	var hb := HBoxContainer.new()
	hb.alignment = BoxContainer.ALIGNMENT_CENTER
	hb.add_child(UI.button("Снова в путь", func():
		G.run = {}
		G.new_run(false, int(G.settings.get("zhuldyz_sel", 0)))
		G.goto("level", {"kind": "hub"}), 180))
	hb.add_child(UI.button("В меню", func():
		G.run = {}
		G.goto("title"), 140))
	vb.add_child(hb)
	UI.focus_first(hb)

func on_back() -> void:
	G.run = {}
	G.goto("title")
