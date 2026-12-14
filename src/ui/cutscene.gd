extends Control
## Иллюстрированные сцены: вступление, переходы между биомами, финал.

const SCENES := {
	"intro": [
		["intro1", "В ночь перед Наурызом злая Жалмауыз кемпір похитила жеті дәм — семь вкусов наурыз көже."],
		["intro2", "Степь сковала вечная зима. Весь аул уснул ледяным сном."],
		["intro3", "Не уснула только маленькая Балауса: её уберегло үкі — совиное перо-оберег на тақия."],
		["intro4", "Чтобы пришла весна, нужно вернуть семь вкусов, сварить көже и встретить Наурыз.\nЖолың болсын, Балауса!"],
	],
	"trans1": [["trans1", "Су вернулась. Родник зажурчал — впервые за долгую зиму.\nВпереди — соляные копи у солёного озера."]],
	"trans2": [["trans2", "Тұз найден. За солёным озером скрипит старая мельница заброшенного аула..."]],
	"trans3": [["trans3", "Ұн спасён, жернова снова дышат.\nДальше — бескрайняя заснеженная степь, Қарлы дала."]],
	"trans4": [["trans4", "Дән собран, буран стихает. В горах воют волки..."]],
	"trans5": [["trans5", "Ет у Балаусы. Көкжал вспомнил себя — теперь он идёт рядом.\nВыше, над облаками, ждёт Бұлтты жайлау."]],
	"trans6": [["trans6", "Сүт в бурдюке. Над облаками сверкает ледяной дворец Жалмауыз..."]],
	"final": [
		["final1", "Жалмауыз кемпір повержена. Лёд трескается — и аул просыпается."],
		["final2", "Балауса ставит казан на огонь: су, тұз, ұн, дән, ет, сүт, май — семь вкусов в одном көже."],
		["final3", "Девушки и джигиты раскачивают алтыбақан, смех летит над степью."],
		["final4", "Звенит домбыра, старики благословляют весну."],
		["final5", "Ұлыс оң болсын! Наурыз келді!"],
	],
}

## Пока у кадра нет своей иллюстрации — компоновка из готовых картинок нейросети: фон (первый
## существующий из списка), портрет, реквизит, иконки ингредиентов. Только раскладка и
## анимация готовых изображений; как только появится assets/scenes/<кадр>.png — берётся он.
const ING := ["su", "tuz", "un", "dan", "et", "sut", "mai"]
const COLLAGE := {
	"intro1": {"bg": ["aul"], "tint": Color(0.55, 0.6, 0.95), "icons": 7, "mode": "fly"},
	"intro2": {"bg": ["yurt_in", "aul"], "tint": Color(0.7, 0.82, 1.0), "props": ["frozen_villager"]},
	"intro3": {"bg": ["yurt_in", "aul"], "portrait": "balausa"},
	"intro4": {"bg": ["bulaq_far", "aul"], "portrait": "balausa", "icons": 7, "mode": "dim"},
	"trans1": {"bg": ["tuz_far", "passage"], "icons": 1},
	"trans2": {"bg": ["diirmen_far", "passage"], "icons": 2},
	"trans3": {"bg": ["dala_far", "passage"], "icons": 3},
	"trans4": {"bg": ["shatqal_far", "passage"], "icons": 4},
	"trans5": {"bg": ["zhailau_far", "passage"], "icons": 5, "props": ["kokzhal_ally"]},
	"trans6": {"bg": ["saray_far", "passage"], "icons": 6},
	"final1": {"bg": ["aul"], "tint": Color(1.0, 0.92, 0.85), "portrait": "balausa"},
	"final2": {"bg": ["yurt_in", "aul"], "props": ["kazan"], "icons": 7, "mode": "ring"},
	"final3": {"bg": ["aul"], "props": ["altybaqan"], "portrait": "balausa"},
	"final4": {"bg": ["aul"], "portrait": "kydyr", "weapon": "dombyra"},
	"final5": {"bg": ["aul"], "portrait": "balausa", "icons": 7},
}

var frames: Array = []
var collage: Control
var cdef: Dictionary = {}
var idx := 0
var shown := 0.0
var t := 0.0
var img: TextureRect
var cap: Control
var then := "title"
var params := {}

func _ready() -> void:
	params = get_meta("params", {})
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	theme = UI.theme()
	frames = SCENES.get(params.get("scene", "intro"), SCENES["intro"])
	then = params.get("then", "title")
	Snd.music("victory" if params.get("scene", "") == "final" else "cutscene")
	var black := ColorRect.new()
	black.color = Color("08070f")
	black.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	black.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(black)
	img = TextureRect.new()
	img.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	img.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	img.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	img.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(img)
	collage = Control.new()
	collage.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	collage.mouse_filter = Control.MOUSE_FILTER_IGNORE
	collage.draw.connect(_draw_collage)
	add_child(collage)
	# подпись рисуется поверх картинки: дочерние узлы идут после _draw() родителя
	cap = Control.new()
	cap.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	cap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	cap.draw.connect(_draw_caption)
	add_child(cap)
	var skip := UI.button("Пропустить »", _finish, 120)
	skip.position = Vector2(get_viewport_rect().size.x - 136, 8)
	add_child(skip)
	_show(0)

func _show(i: int) -> void:
	idx = i
	shown = 0.0
	t = 0.0
	var id: String = frames[i][0]
	img.texture = G.tex("res://assets/scenes/%s.png" % id)
	img.modulate = Color(1, 1, 1, 0)
	cdef = {}
	if img.texture == null and COLLAGE.has(id):
		cdef = COLLAGE[id]
		for b in cdef.get("bg", []):
			img.texture = G.tex("res://assets/bg/%s.png" % b)
			if img.texture != null: break
		var tint: Color = cdef.get("tint", Color.WHITE)
		img.modulate = Color(tint.r, tint.g, tint.b, 0.0)
	img.pivot_offset = get_viewport_rect().size * 0.5

func _process(dt: float) -> void:
	t += dt
	img.modulate.a = clampf(t * 2.0, 0.0, 1.0)
	img.scale = Vector2.ONE * (1.0 + t * 0.006)
	shown += dt * 40.0
	cap.queue_redraw()
	if not cdef.is_empty(): collage.queue_redraw()

func _next() -> void:
	var txt: String = frames[idx][1]
	if shown < txt.length():
		shown = txt.length()
		return
	Snd.play("menu_move", -8.0)
	if idx + 1 < frames.size(): _show(idx + 1)
	else: _finish()

func _gui_input(ev: InputEvent) -> void:
	# касание экрана (мышь из касаний не эмулируется) или клик мышью
	if (ev is InputEventScreenTouch or ev is InputEventMouseButton) and ev.pressed:
		accept_event()
		_next()

func _unhandled_input(ev: InputEvent) -> void:
	if ev.is_action_pressed("ui_accept") or ev.is_action_pressed("jump") or ev.is_action_pressed("atk1") or ev.is_action_pressed("interact"):
		_next()
	elif ev.is_action_pressed("pause"):
		_finish()

func _finish() -> void:
	set_process(false)
	match then:
		"hub": G.goto("level", {"kind": "hub"})
		"passage": G.goto("level", {"kind": "passage"})
		"summary": G.goto("summary", {"won": true})
		_: G.goto("title")

func on_back() -> void:
	_finish()

func _draw_caption() -> void:
	var vs := get_viewport_rect().size
	var txt: String = frames[idx][1]
	var s := txt.substr(0, int(shown))
	var h := 64.0
	cap.draw_rect(Rect2(0, vs.y - h - 8, vs.x, h + 8), Color(0.03, 0.02, 0.08, 0.78))
	cap.draw_rect(Rect2(0, vs.y - h - 8, vs.x, 1), Color("eebd47"))
	var y := vs.y - h + 8
	for line in _wrap(s, vs.x - 48):
		cap.draw_string_outline(G.font, Vector2(24, y), line, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, 3, Color("1b1a2e"))
		cap.draw_string(G.font, Vector2(24, y), line, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color("f4f6fb"))
		y += 18
	if shown >= txt.length() and int(t * 2.0) % 2 == 0:
		cap.draw_string(G.font, Vector2(vs.x - 28, vs.y - 10), "▼", HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color("eebd47"))

func _draw_collage() -> void:
	if cdef.is_empty(): return
	var vs := get_viewport_rect().size
	var a := clampf(t * 2.0, 0.0, 1.0)
	var floor_y := vs.y - 72.0          # над полосой подписи
	# реквизит — слева, на «полу» кадра
	var px := 40.0
	for pid in cdef.get("props", []):
		var pt: Texture2D = G.tex("res://assets/props/%s.png" % pid)
		if pt == null: continue
		var k := floorf(clampf(150.0 / pt.get_height(), 1.0, 4.0))
		var sz := pt.get_size() * k
		collage.draw_texture_rect(pt, Rect2(px, floor_y - sz.y, sz.x, sz.y), false, Color(1, 1, 1, a))
		px += sz.x + 16.0
	# портрет — справа, с лёгким «дыханием»
	var por: String = cdef.get("portrait", "")
	if por != "":
		var ptx: Texture2D = G.tex("res://assets/portraits/%s.png" % por)
		if ptx != null:
			var k2 := floorf(clampf(220.0 / ptx.get_height(), 1.0, 3.0))
			var sz2 := ptx.get_size() * k2
			var bob := sin(t * 1.6) * 2.0
			var r := Rect2(vs.x - sz2.x - 36.0, floor_y - sz2.y + bob, sz2.x, sz2.y)
			collage.draw_rect(r.grow(4.0), Color(0.03, 0.02, 0.08, 0.55 * a))
			collage.draw_texture_rect(ptx, r, false, Color(1, 1, 1, a))
			collage.draw_rect(r.grow(4.0), Color(0.93, 0.74, 0.28, a), false, 2.0)
	# ингредиенты: собранные — в ряд по центру; «fly» — улетают вверх (похищены),
	# «dim» — ещё не собраны, «ring» — по кругу над казаном
	var n: int = int(cdef.get("icons", 0))
	var mode: String = cdef.get("mode", "")
	var wid: String = cdef.get("weapon", "")
	var list := []
	for i in n: list.append(G.tex("res://assets/icons/ingredients/%s.png" % ING[i]))
	if wid != "": list.append(G.icon_for("w", wid))
	# ряд помещается слева от портрета: крупно (×3), если влезает, иначе ×2
	var right := vs.x - 20.0
	if por != "": right = vs.x - 36.0 - 96.0 * 2.0 - 28.0
	var avail := right - 20.0
	var k3 := 3.0 if list.size() * (24.0 * 3.0 + 14.0) <= avail else 2.0
	var step := minf(24.0 * k3 + 14.0, avail / maxf(1.0, list.size()))
	var cx := 20.0 + avail * 0.5 - (list.size() - 1) * step * 0.5
	for i in list.size():
		var it: Texture2D = list[i]
		if it == null: continue
		var c := Vector2(cx + i * step, vs.y * 0.36 + sin(t * 2.0 + i * 0.9) * 3.0)
		var col := Color(1, 1, 1, a)
		match mode:
			"fly":
				var u := clampf((t - 0.8) * 0.17 - i * 0.03, 0.0, 1.0)
				c.y -= u * vs.y * 0.45
				col.a = a * (1.0 - u)
			"dim":
				col = Color(0.45, 0.5, 0.6, a * 0.85)
			"ring":
				var ang := TAU * float(i) / list.size() + t * 0.4
				c = Vector2(vs.x * 0.5, vs.y * 0.34) + Vector2(cos(ang) * 120.0, sin(ang) * 46.0)
		var sz3 := Vector2(24, 24) * k3
		if mode != "dim":
			collage.draw_circle(c, sz3.x * 0.62, Color(1.0, 0.86, 0.45, 0.18 * col.a))
		collage.draw_texture_rect(it, Rect2(c - sz3 * 0.5, sz3), false, col)

func _wrap(s: String, w: float) -> Array:
	var out := []
	for para in s.split("\n"):
		var line := ""
		for word in para.split(" "):
			var test := word if line == "" else line + " " + word
			if G.font.get_string_size(test, HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x > w and line != "":
				out.append(line)
				line = word
			else:
				line = test
		out.append(line)
	return out
