class_name UI
extends RefCounted
## Общий стиль интерфейса: панели, кнопки, подписи (шрифт Unifont 16 px).

const BG := Color(0.07, 0.06, 0.13, 0.92)
const BORDER := Color("eebd47")
const TEXT := Color("f4f6fb")
const DIM := Color("9aa0c0")

static var _theme: Theme

static func theme() -> Theme:
	if _theme: return _theme
	var t := Theme.new()
	t.default_font = G.font
	t.default_font_size = 16
	var panel := StyleBoxFlat.new()
	panel.bg_color = BG
	panel.border_color = BORDER
	panel.set_border_width_all(1)
	panel.set_content_margin_all(8)
	panel.set_corner_radius_all(2)
	t.set_stylebox("panel", "PanelContainer", panel)
	t.set_stylebox("panel", "Panel", panel)
	var bn := StyleBoxFlat.new()
	bn.bg_color = Color(0.16, 0.14, 0.27, 0.95)
	bn.border_color = Color(0.45, 0.4, 0.6)
	bn.set_border_width_all(1)
	bn.set_content_margin_all(4)
	bn.content_margin_left = 10
	bn.content_margin_right = 10
	var bh := bn.duplicate()
	bh.bg_color = Color(0.3, 0.24, 0.42, 0.98)
	bh.border_color = BORDER
	var bp := bn.duplicate()
	bp.bg_color = Color(0.45, 0.33, 0.15, 1.0)
	bp.border_color = BORDER
	var bd := bn.duplicate()
	bd.bg_color = Color(0.1, 0.1, 0.14, 0.8)
	bd.border_color = Color(0.25, 0.25, 0.3)
	t.set_stylebox("normal", "Button", bn)
	t.set_stylebox("hover", "Button", bh)
	t.set_stylebox("focus", "Button", bh)
	t.set_stylebox("pressed", "Button", bp)
	t.set_stylebox("disabled", "Button", bd)
	t.set_color("font_color", "Button", TEXT)
	t.set_color("font_hover_color", "Button", Color("fff0a0"))
	t.set_color("font_focus_color", "Button", Color("fff0a0"))
	t.set_color("font_disabled_color", "Button", Color(0.5, 0.5, 0.55))
	t.set_color("font_color", "Label", TEXT)
	t.set_color("font_outline_color", "Label", Color("1b1a2e"))
	t.set_constant("outline_size", "Label", 3)
	var sl := StyleBoxFlat.new()
	sl.bg_color = Color(0.2, 0.2, 0.3)
	sl.content_margin_top = 3
	sl.content_margin_bottom = 3
	t.set_stylebox("slider", "HSlider", sl)
	var gr := StyleBoxFlat.new()
	gr.bg_color = BORDER
	gr.content_margin_top = 3
	gr.content_margin_bottom = 3
	t.set_stylebox("grabber_area", "HSlider", gr)
	t.set_stylebox("grabber_area_highlight", "HSlider", gr)
	_theme = t
	return t

static func label(txt: String, col := TEXT, align := HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var l := Label.new()
	l.text = txt
	l.add_theme_color_override("font_color", col)
	l.horizontal_alignment = align
	return l

static func wrap_label(txt: String, width: float, col := TEXT) -> Label:
	var l := label(txt, col)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.custom_minimum_size = Vector2(width, 0)
	return l

static func button(txt: String, cb: Callable, min_w := 160.0) -> Button:
	var b := Button.new()
	b.text = txt
	b.custom_minimum_size = Vector2(min_w, 26)
	b.pressed.connect(func():
		Snd.play("menu_select", -6.0)
		cb.call())
	b.focus_entered.connect(func(): Snd.play("menu_move", -14.0))
	return b

static func panel() -> PanelContainer:
	var p := PanelContainer.new()
	p.theme = theme()
	return p

## Модальное окно по центру: возвращает [корень(CenterContainer), VBox]
static func modal(parent: Control, title := "", width := 360.0) -> Array:
	var root := Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_STOP
	root.theme = theme()
	root.process_mode = Node.PROCESS_MODE_ALWAYS
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.55)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(dim)
	var cc := CenterContainer.new()
	cc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(cc)
	var p := PanelContainer.new()
	p.custom_minimum_size = Vector2(width, 0)
	cc.add_child(p)
	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 6)
	p.add_child(vb)
	if title != "":
		var t := label(title, BORDER, HORIZONTAL_ALIGNMENT_CENTER)
		vb.add_child(t)
	parent.add_child(root)
	return [root, vb]

static func focus_first(vb: Node) -> void:
	for c in vb.get_children():
		if c is Button and not c.disabled:
			c.call_deferred("grab_focus")
			return
		if c is Container:
			for cc in c.get_children():
				if cc is Button and not cc.disabled:
					cc.call_deferred("grab_focus")
					return
