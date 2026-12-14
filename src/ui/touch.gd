class_name TouchControls
extends Control
## Сенсорное управление: плавающий джойстик слева, кнопки справа (атака 1 и 2, прыжок,
## перекат, навыки 1 и 2, лечение, действие), пауза и карта. Размер, прозрачность и
## положение кнопок настраиваются (режим перетаскивания).

const DEFAULTS := {
	"atk1": [-58.0, -60.0, 26.0], "jump": [-120.0, -40.0, 22.0], "roll": [-36.0, -122.0, 20.0],
	"atk2": [-112.0, -102.0, 21.0], "sk1": [-174.0, -42.0, 17.0], "sk2": [-166.0, -94.0, 17.0],
	"heal": [-86.0, -158.0, 16.0], "interact": [-150.0, -142.0, 17.0],
}
const LABELS := {"jump": "▲", "roll": "»", "interact": "✋", "heal": "", "atk1": "", "atk2": "", "sk1": "", "sk2": ""}

var level: Level
var enabled := false
var modal := false
var edit_mode := false
var btns := {}            # name -> {c: Vector2, r: float, touch: int}
var joy_id := -1
var joy_o := Vector2.ZERO
var joy_p := Vector2.ZERO
var joy_r := 38.0
var drag_btn := ""
var drag_id := -1
var _t := 0.0

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	process_mode = Node.PROCESS_MODE_ALWAYS
	enabled = DisplayServer.is_touchscreen_available() or OS.has_feature("mobile") or G.settings.get("force_touch", false)
	_layout()
	get_viewport().size_changed.connect(_layout)

func visible_controls() -> bool:
	return enabled and not modal

func set_modal(m: bool) -> void:
	modal = m
	if m: _release_all()
	queue_redraw()

func _safe_right() -> float:
	var vs := get_viewport_rect().size
	var sa := DisplayServer.get_display_safe_area()
	var ss := DisplayServer.screen_get_size()
	if ss.x <= 0 or sa.size.x <= 0: return 0.0
	return (ss.x - sa.end.x) * vs.x / float(ss.x)

func _layout() -> void:
	var vs := get_viewport_rect().size
	var sc := float(G.settings.get("touch_scale", 1.0))
	var lay: Dictionary = G.settings.get("touch_layout", {})
	var sr := _safe_right()
	for n in DEFAULTS:
		var d: Array = DEFAULTS[n]
		var c := Vector2(vs.x - sr + d[0] * sc, vs.y + d[1] * sc)
		if lay.has(n):
			var o: Array = lay[n]
			c = Vector2(vs.x - sr + float(o[0]), vs.y + float(o[1]))
		btns[n] = {"c": c, "r": float(d[2]) * sc, "touch": -1}
	btns["pause"] = {"c": Vector2(vs.x * 0.5 + 150.0, 16.0), "r": 13.0, "touch": -1}
	btns["map"] = {"c": Vector2(vs.x * 0.5 + 120.0, 16.0), "r": 13.0, "touch": -1}
	joy_r = 38.0 * sc
	queue_redraw()

func _process(dt: float) -> void:
	_t += dt
	if enabled: queue_redraw()

# ------------------------------------------------------------------ ввод
func _input(ev: InputEvent) -> void:
	if not enabled: return
	if edit_mode:
		_edit_input(ev)
		return
	if modal or get_tree().paused: return
	if ev is InputEventScreenTouch:
		var t := ev as InputEventScreenTouch
		if t.pressed:
			var b := _btn_at(t.position)
			if b != "":
				btns[b]["touch"] = t.index
				_press(b, true)
			elif t.position.x < get_viewport_rect().size.x * 0.45 and joy_id < 0:
				joy_id = t.index
				joy_o = t.position
				joy_p = t.position
				_update_joy()
		else:
			if t.index == joy_id:
				joy_id = -1
				_update_joy()
			for n in btns:
				if btns[n]["touch"] == t.index:
					btns[n]["touch"] = -1
					_press(n, false)
	elif ev is InputEventScreenDrag:
		var d := ev as InputEventScreenDrag
		if d.index == joy_id:
			joy_p = d.position
			# джойстик «тянется» за пальцем
			var off := joy_p - joy_o
			if off.length() > joy_r * 1.6:
				joy_o = joy_p - off.normalized() * joy_r * 1.6
			_update_joy()

func _btn_at(p: Vector2) -> String:
	var best := ""
	var bd := 9999.0
	for n in btns:
		var b: Dictionary = btns[n]
		var d: float = p.distance_to(b["c"])
		if d < float(b["r"]) * 1.25 and d < bd:
			bd = d
			best = n
	return best

func _press(n: String, down: bool) -> void:
	match n:
		"pause":
			if down: level.toggle_pause()
			return
		"map":
			if down: level.hud.toggle_map()
			return
	if down:
		Input.action_press(n)
	else:
		Input.action_release(n)

func _update_joy() -> void:
	var dirs := {"left": 0.0, "right": 0.0, "up": 0.0, "down": 0.0}
	if joy_id >= 0:
		var v := (joy_p - joy_o) / joy_r
		if v.length() > 1.0: v = v.normalized()
		if v.x < -0.3: dirs["left"] = min(1.0, -v.x * 1.4)
		if v.x > 0.3: dirs["right"] = min(1.0, v.x * 1.4)
		if v.y < -0.55: dirs["up"] = min(1.0, -v.y * 1.2)
		if v.y > 0.55: dirs["down"] = min(1.0, v.y * 1.2)
	for a in dirs:
		if dirs[a] > 0.0: Input.action_press(a, dirs[a])
		else: Input.action_release(a)

func _release_all() -> void:
	joy_id = -1
	for a in ["left", "right", "up", "down"]: Input.action_release(a)
	for n in btns:
		if btns[n]["touch"] >= 0 and not (n in ["pause", "map"]):
			Input.action_release(n)
		btns[n]["touch"] = -1

# ------------------------------------------------------------------ редактор раскладки
func start_edit() -> void:
	enabled = true
	edit_mode = true
	_release_all()
	queue_redraw()

func _edit_input(ev: InputEvent) -> void:
	var pos := Vector2.ZERO
	var idx := 0
	var pressed := false
	var is_drag := false
	if ev is InputEventScreenTouch:
		pos = ev.position
		idx = ev.index
		pressed = ev.pressed
	elif ev is InputEventScreenDrag:
		pos = ev.position
		idx = ev.index
		is_drag = true
	elif ev is InputEventMouseButton and ev.button_index == MOUSE_BUTTON_LEFT:
		pos = ev.position
		pressed = ev.pressed
	elif ev is InputEventMouseMotion and drag_btn != "":
		pos = ev.position
		is_drag = true
	else:
		return
	get_viewport().set_input_as_handled()
	var vs := get_viewport_rect().size
	if is_drag:
		if drag_btn != "":
			btns[drag_btn]["c"] = pos
	elif pressed:
		if Rect2(vs.x * 0.5 - 50, vs.y * 0.5 - 14, 100, 28).has_point(pos):
			_save_layout()
			return
		if Rect2(vs.x * 0.5 - 50, vs.y * 0.5 + 20, 100, 28).has_point(pos):
			G.settings["touch_layout"] = {}
			G.save_settings()
			_layout()
			return
		var b := _btn_at(pos)
		if b != "" and not (b in ["pause", "map"]):
			drag_btn = b
			drag_id = idx
	else:
		drag_btn = ""
	queue_redraw()

func _save_layout() -> void:
	var vs := get_viewport_rect().size
	var sr := _safe_right()
	var lay := {}
	for n in DEFAULTS:
		var c: Vector2 = btns[n]["c"]
		lay[n] = [c.x - (vs.x - sr), c.y - vs.y]
	G.settings["touch_layout"] = lay
	G.save_settings()
	edit_mode = false
	enabled = DisplayServer.is_touchscreen_available() or OS.has_feature("mobile") or G.settings.get("force_touch", false)
	Snd.play("menu_select")
	queue_redraw()

# ------------------------------------------------------------------ отрисовка
func _draw() -> void:
	if not enabled or (modal and not edit_mode): return
	# на полной карте кнопки не нужны (касание закрывает карту)
	if not edit_mode and level and is_instance_valid(level) and level.hud and level.hud.map_open: return
	var a := float(G.settings.get("touch_alpha", 0.55))
	var vs := get_viewport_rect().size
	if edit_mode:
		draw_rect(Rect2(Vector2.ZERO, vs), Color(0, 0, 0, 0.4))
		_txt_c(Vector2(vs.x * 0.5, 40), "Перетащи кнопки пальцем", Color("fff0a0"))
		draw_rect(Rect2(vs.x * 0.5 - 50, vs.y * 0.5 - 14, 100, 28), Color(0.3, 0.25, 0.1, 0.9))
		_txt_c(Vector2(vs.x * 0.5, vs.y * 0.5 + 5), "Готово", Color.WHITE)
		draw_rect(Rect2(vs.x * 0.5 - 50, vs.y * 0.5 + 20, 100, 28), Color(0.2, 0.2, 0.3, 0.9))
		_txt_c(Vector2(vs.x * 0.5, vs.y * 0.5 + 39), "Сброс", Color.WHITE)
		a = 0.9
	# джойстик
	if joy_id >= 0:
		draw_circle(joy_o, joy_r, Color(1, 1, 1, 0.12 * a / 0.55))
		draw_arc(joy_o, joy_r, 0, TAU, 32, Color(1, 1, 1, 0.35 * a / 0.55), 1.5)
		var kp := joy_o + (joy_p - joy_o).limit_length(joy_r)
		draw_circle(kp, joy_r * 0.42, Color(1, 1, 1, 0.45 * a / 0.55))
	elif not edit_mode:
		var hint := Vector2(70, vs.y - 70)
		draw_arc(hint, joy_r, 0, TAU, 32, Color(1, 1, 1, 0.12 * a / 0.55), 1.0)
	var p := level.player if level else null
	for n in btns:
		var b: Dictionary = btns[n]
		var c: Vector2 = b["c"]
		var r: float = b["r"]
		var down: bool = b["touch"] >= 0
		var base := Color(0.1, 0.1, 0.18, (0.55 if down else 0.35) * a / 0.55)
		var ring := Color(1, 1, 1, (0.85 if down else 0.45) * a / 0.55)
		if n == "interact" and p and p.interact_target != null:
			ring = Color(1.0, 0.85, 0.3, 0.6 + 0.4 * sin(_t * 8.0))
		draw_circle(c, r, base)
		draw_arc(c, r, 0, TAU, 28, ring, 1.5)
		var icon: Texture2D = null
		var cd := 1.0
		match n:
			"atk1", "atk2":
				var it = G.run["weapons"][0 if n == "atk1" else 1] if G.has_run() else null
				if it != null: icon = G.tex("res://assets/icons/weapons/%s.png" % it["id"])
			"sk1", "sk2":
				var si := 0 if n == "sk1" else 1
				var it2 = G.run["skills"][si] if G.has_run() else null
				if it2 != null:
					icon = G.tex("res://assets/icons/skills/%s.png" % it2["id"])
					if p: cd = p.skill_ready_pct(si)
			"heal":
				icon = G.tex("res://assets/icons/misc/flask.png")
			"pause":
				_txt_c(c + Vector2(0, 6), "II", ring)
			"map":
				_txt_c(c + Vector2(0, 6), "☰", ring)
		if icon:
			var s := r * 1.25
			draw_texture_rect(icon, Rect2(c - Vector2(s, s) * 0.5, Vector2(s, s)), false, Color(1, 1, 1, min(1.0, a / 0.55 * 0.9)))
		elif LABELS.get(n, "") != "":
			_txt_c(c + Vector2(0, 6), LABELS[n], ring)
		if cd < 1.0:
			draw_arc(c, r - 2.0, -PI * 0.5, -PI * 0.5 + TAU * cd, 24, Color("eebd47"), 2.0)
			draw_circle(c, r - 3.0, Color(0, 0, 0, 0.35))
		if n == "heal" and G.has_run():
			_txt_c(c + Vector2(r * 0.6, r * 0.75), str(int(G.run.get("flask", 0))), Color("fff0a0"))

func _txt_c(pos: Vector2, s: String, col: Color) -> void:
	var w := G.font.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x
	draw_string_outline(G.font, Vector2(pos.x - w * 0.5, pos.y).round(), s, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, 3, Color(0.07, 0.06, 0.12, col.a))
	draw_string(G.font, Vector2(pos.x - w * 0.5, pos.y).round(), s, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, col)
