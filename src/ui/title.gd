extends Control
## Главное меню.

var vb: VBoxContainer
var bg: TextureRect
var modal_root: Control = null
var deco: Control
var _t := 0.0

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	theme = UI.theme()
	Snd.music("menu")
	bg = TextureRect.new()
	bg.texture = G.tex("res://assets/ui/title.png")
	if bg.texture == null: bg.texture = G.tex("res://assets/bg/aul.png")
	if bg.texture == null: bg.texture = G.tex("res://assets/bg/bulaq_far.png")
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	bg.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	add_child(bg)
	var shade := ColorRect.new()
	shade.color = Color(0.04, 0.03, 0.1, 0.35)
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(shade)
	deco = Control.new()
	deco.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	deco.mouse_filter = Control.MOUSE_FILTER_IGNORE
	deco.draw.connect(_draw_deco)
	add_child(deco)
	var box := VBoxContainer.new()
	box.position = Vector2(40, 112)
	box.add_theme_constant_override("separation", 4)
	add_child(box)
	vb = box
	_build()

func _build() -> void:
	for c in vb.get_children(): c.queue_free()
	var has_save := FileAccess.file_exists(G.SAVE_RUN)
	if has_save:
		vb.add_child(UI.button("Продолжить путь", _continue, 220))
	vb.add_child(UI.button("Новый путь", _new_run, 220))
	if int(G.meta.get("wins", 0)) > 0:
		var z := int(G.settings.get("zhuldyz_sel", 0))
		vb.add_child(UI.button("Жұлдыз: %s" % ("★".repeat(z) if z > 0 else "—"), _cycle_zhuldyz, 220))
	vb.add_child(UI.button("Ежедневный путь", _daily, 220))
	vb.add_child(UI.button("Бестиарий", _bestiary, 220))
	vb.add_child(UI.button("Костюмы", _costumes, 220))
	vb.add_child(UI.button("Настройки", _settings, 220))
	if not OS.has_feature("mobile") and not OS.has_feature("web"):
		vb.add_child(UI.button("Выход", func(): get_tree().quit(), 220))
	UI.focus_first(vb)

func _process(dt: float) -> void:
	_t += dt
	deco.queue_redraw()

## Заголовок, ингредиенты и версия — поверх фона (дочерние узлы рисуются после _draw родителя).
func _draw_deco() -> void:
	var vs := get_viewport_rect().size
	var title := "Наурыз: Жеті дәм"
	var pos := Vector2(40, 70)
	deco.draw_string_outline(G.font, pos, title, HORIZONTAL_ALIGNMENT_LEFT, -1, 32, 6, Color("1b1a2e"))
	deco.draw_string(G.font, pos, title, HORIZONTAL_ALIGNMENT_LEFT, -1, 32, Color("fff0a0"))
	var sub := "Семь вкусов весны"
	deco.draw_string_outline(G.font, pos + Vector2(2, 22), sub, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, 3, Color("1b1a2e"))
	deco.draw_string(G.font, pos + Vector2(2, 22), sub, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color("c8d0e8"))
	var ings: Array = G.meta.get("ingredients_ever", [])
	var x := vs.x - 30.0 - 7 * 26.0
	for i in 7:
		var tx: Texture2D = G.icon_for("i", G.ING_IDS[i])
		var got: bool = G.ING_IDS[i] in ings
		if tx: deco.draw_texture_rect(tx, Rect2(x + i * 26, vs.y - 40, 24, 24), false, Color(1, 1, 1, 1) if got else Color(0.2, 0.2, 0.3, 0.6))
	var v := "v" + str(ProjectSettings.get_setting("application/config/version", G.VERSION))
	deco.draw_string(G.font, Vector2(vs.x - 60, 20), v, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color(1, 1, 1, 0.4))

func _continue() -> void:
	if G.load_run():
		var ph: String = G.run.get("phase", "biome")
		if ph == "hub": G.goto("level", {"kind": "hub"})
		elif ph == "passage": G.goto("level", {"kind": "passage"})
		elif ph == "alt": G.goto("level", {"kind": "alt"})
		else: G.goto("level", {"kind": "biome"})
	else:
		_new_run()

func _new_run() -> void:
	G.clear_run_save()
	G.new_run(false, int(G.settings.get("zhuldyz_sel", 0)))
	if not G.meta.get("intro_seen", false):
		G.meta["intro_seen"] = true
		G.save_meta()
		G.goto("cutscene", {"scene": "intro", "then": "hub"})
	else:
		G.goto("level", {"kind": "hub"})

func _daily() -> void:
	var key := G.today_key()
	var rec: Dictionary = G.meta["daily"].get(key, {})
	var info := "Сегодня у всех один и тот же мир (сид — дата %s)." % key
	if not rec.is_empty():
		info += "\nТвой рекорд сегодня: биом %d, время %s." % [int(rec.get("best_biome", 0)), G.fmt_time(float(rec.get("time", 0.0)))]
	_confirm("Ежедневный путь", info + "\nНачать?", func():
		G.clear_run_save()
		G.new_run(true, 0)
		G.goto("level", {"kind": "hub"}))

func _cycle_zhuldyz() -> void:
	var z := int(G.settings.get("zhuldyz_sel", 0)) + 1
	if z > int(G.meta.get("zhuldyz_max", 0)): z = 0
	G.settings["zhuldyz_sel"] = z
	G.save_settings()
	_build()

func _close_modal() -> void:
	if modal_root: modal_root.queue_free()
	modal_root = null
	UI.focus_first(vb)

func _confirm(title: String, text: String, yes: Callable) -> void:
	_close_modal()
	var m := UI.modal(self, title, 380)
	modal_root = m[0]
	var mv: VBoxContainer = m[1]
	mv.add_child(UI.wrap_label(text, 360))
	var hb := HBoxContainer.new()
	hb.alignment = BoxContainer.ALIGNMENT_CENTER
	hb.add_child(UI.button("Да", func():
		_close_modal()
		yes.call(), 120))
	hb.add_child(UI.button("Нет", _close_modal, 120))
	mv.add_child(hb)
	UI.focus_first(hb)

func _settings() -> void:
	_close_modal()
	var m := UI.modal(self, "Настройки", 420)
	modal_root = m[0]
	Settings.build(m[1], _close_modal)
	UI.focus_first(m[1])

func _bestiary() -> void:
	_close_modal()
	var m := UI.modal(self, "Бестиарий", 520)
	modal_root = m[0]
	var mv: VBoxContainer = m[1]
	var sc := ScrollContainer.new()
	sc.custom_minimum_size = Vector2(500, 250)
	var grid := GridContainer.new()
	grid.columns = 2
	sc.add_child(grid)
	mv.add_child(sc)
	var b: Dictionary = G.meta.get("bestiary", {})
	var known := 0
	for id in G.enemies:
		var d: Dictionary = G.enemies[id]
		var e: Dictionary = b.get(id, {})
		var seen: bool = not e.is_empty()
		if seen: known += 1
		var hb := HBoxContainer.new()
		var ic := TextureRect.new()
		ic.texture = G.tex("res://assets/sprites/enemies/%s.png" % id)
		ic.custom_minimum_size = Vector2(28, 28)
		ic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		ic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		ic.modulate = Color(1, 1, 1) if seen else Color(0, 0, 0, 0.8)
		hb.add_child(ic)
		var txt := "%s — %s (%d)" % [d["name"], d["ru"], int(e.get("kills", 0))] if seen else "???"
		var l := UI.label(txt, UI.TEXT if seen else UI.DIM)
		l.custom_minimum_size = Vector2(210, 0)
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		hb.add_child(l)
		grid.add_child(hb)
	mv.add_child(UI.label("Известно: %d из %d" % [known, G.enemies.size()], UI.DIM))
	mv.add_child(UI.button("Назад", _close_modal, 480))
	UI.focus_first(mv)

func _costumes() -> void:
	_close_modal()
	var m := UI.modal(self, "Костюмы Балаусы", 440)
	modal_root = m[0]
	var mv: VBoxContainer = m[1]
	for c in Costumes.LIST:
		var id: String = c[0]
		var owned: bool = id in G.meta.get("costumes", ["nauryz"])
		var cur: bool = G.meta.get("costume", "nauryz") == id
		var txt: String = ("● " if cur else "") + c[1] + ("" if owned else "  — " + c[2])
		var b := UI.button(txt, func():
			G.meta["costume"] = id
			G.save_meta()
			_costumes(), 420)
		b.disabled = not owned
		mv.add_child(b)
	mv.add_child(UI.button("Назад", _close_modal, 420))
	UI.focus_first(mv)

func on_back() -> void:
	if modal_root:
		_close_modal()
	else:
		get_tree().quit()
