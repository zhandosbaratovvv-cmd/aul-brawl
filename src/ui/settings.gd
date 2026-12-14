class_name Settings
extends RefCounted
## Окно настроек (используется в паузе и в главном меню).

static func build(vb: VBoxContainer, back: Callable) -> void:
	_slider(vb, "Музыка", "music", 0.0, 1.0)
	_slider(vb, "Звуки", "sfx", 0.0, 1.0)
	_slider(vb, "Тряска экрана", "shake", 0.0, 1.5)
	_slider(vb, "Прозрачность кнопок", "touch_alpha", 0.15, 1.0)
	_slider(vb, "Размер кнопок", "touch_scale", 0.7, 1.5)
	_toggle(vb, "Вибрация", "vibration")
	_toggle(vb, "Цифры урона", "dmg_numbers")
	_toggle(vb, "Автоприцел", "auto_aim")
	_toggle(vb, "Таймер забега", "show_timer")
	_toggle(vb, "Подсказки обучения", "hints")
	_toggle(vb, "Режим помощи «Ақ жол» (−50% урона, +1 заряд)", "assist")
	var hb := HBoxContainer.new()
	hb.alignment = BoxContainer.ALIGNMENT_CENTER
	hb.add_child(UI.button("Кнопки: расположение", func():
		var tree := G.get_tree()
		var lv = G.current_scene
		if lv is Level:
			lv.hud.close_modal()
			lv.touch.start_edit()
		else:
			G.settings["force_touch"] = true
			G.save_settings(), 200))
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

static func _toggle(vb: VBoxContainer, title: String, key: String) -> void:
	var cb := CheckButton.new()
	cb.text = title
	cb.button_pressed = bool(G.settings.get(key, false))
	cb.toggled.connect(func(v: bool):
		G.settings[key] = v
		Snd.play("menu_select", -8.0))
	vb.add_child(cb)
