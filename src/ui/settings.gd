class_name Settings
extends RefCounted
## Окно настроек (используется в паузе и в главном меню).

static func build(vb: VBoxContainer, back: Callable) -> void:
	_slider(vb, "Музыка", "music", 0.0, 1.0)
	_slider(vb, "Звуки", "sfx", 0.0, 1.0)
	_slider(vb, "Тряска экрана", "shake", 0.0, 1.5)
	_slider(vb, "Прозрачность кнопок", "touch_alpha", 0.15, 1.0)
	_slider(vb, "Размер кнопок", "touch_scale", 0.7, 1.5)
	# переключатели — в две колонки, чтобы окно помещалось в 360 пикселей высоты
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 6)
	grid.add_theme_constant_override("v_separation", 4)
	vb.add_child(grid)
	_toggle(grid, "Вибрация", "vibration")
	_toggle(grid, "Цифры урона", "dmg_numbers")
	_toggle(grid, "Автоприцел", "auto_aim")
	_toggle(grid, "Таймер забега", "show_timer")
	_toggle(grid, "Подсказки", "hints")
	_toggle(grid, "Режим помощи", "assist")
	vb.add_child(UI.label("Режим помощи «Ақ жол»: −50% урона, +1 заряд фляги.", UI.DIM))
	var hb := HBoxContainer.new()
	hb.alignment = BoxContainer.ALIGNMENT_CENTER
	var lv = G.current_scene
	if lv is Level:
		hb.add_child(UI.button("Кнопки: расположение", func():
			lv.hud.close_modal()
			lv.touch.start_edit(), 200))
	hb.add_child(UI.button("Назад", func():
		G.save_settings()
		back.call(), 120))
	vb.add_child(hb)

static func _slider(vb: VBoxContainer, title: String, key: String, mn: float, mx: float) -> void:
	var hb := HBoxContainer.new()
	var l := UI.label(title)
	l.custom_minimum_size = Vector2(200, 0)
	hb.add_child(l)
	var s := HSlider.new()
	s.min_value = mn
	s.max_value = mx
	s.step = 0.05
	s.value = float(G.settings.get(key, 1.0))
	s.custom_minimum_size = Vector2(170, 20)
	s.value_changed.connect(func(v: float):
		G.settings[key] = v
		if key == "music" or key == "sfx": Snd.update_volume()
		if key == "touch_scale" and G.current_scene is Level: (G.current_scene as Level).touch._layout())
	hb.add_child(s)
	vb.add_child(hb)

static func _toggle(vb: Container, title: String, key: String) -> void:
	var cb := CheckButton.new()
	cb.custom_minimum_size = Vector2(196, 0)
	cb.text = title
	cb.button_pressed = bool(G.settings.get(key, false))
	cb.toggled.connect(func(v: bool):
		G.settings[key] = v
		Snd.play("menu_select", -8.0))
	vb.add_child(cb)
