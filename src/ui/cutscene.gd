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

var frames: Array = []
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
	img.texture = G.tex("res://assets/scenes/%s.png" % frames[i][0])
	img.modulate.a = 0.0
	img.pivot_offset = get_viewport_rect().size * 0.5

func _process(dt: float) -> void:
	t += dt
	img.modulate.a = clampf(t * 2.0, 0.0, 1.0)
	img.scale = Vector2.ONE * (1.0 + t * 0.006)
	shown += dt * 40.0
	cap.queue_redraw()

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
