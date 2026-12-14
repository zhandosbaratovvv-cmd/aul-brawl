class_name Hud
extends Control
## HUD: здоровье (с серой полосой рэлли), фляга, теңге/нұр, слоты оружия и навыков,
## мини-карта, таймер, полоса босса, всплывающие сообщения и модальные окна.

var level: Level
var toasts: Array = []        # [text, t]
var prompt_text := ""
var card := ["", "", 0.0]
var boss: Node = null
var boss_shake := 0.0
var hurt_flash := 0.0
var modal_root: Control = null
var map_open := false
var shown_hp := 100.0
var _t := 0.0
var whiteout := 0.0           # буран Ақ Борана: секунды плохой видимости
var _wo_k := 0.0
var spring_timer := -1.0      # финальный бой: обратный отсчёт до весны
static var _fog_tex: GradientTexture2D = null

# ------------------------------------------------------------------ подсказки (обучение)
## Каждая подсказка показывается один раз за всю игру; текст — под устройство:
## [сенсор, клавиатура, геймпад].
const HINTS := {
	"move": ["Джойстик слева — бег, ▲ — прыжок.", "A/D или ←/→ — бег, Пробел — прыжок.", "Стик — бег, A — прыжок."],
	"interact": ["✋ — действие: двери, сундуки, предметы, разговор.", "E — действие: двери, сундуки, предметы, разговор.", "Нажатие правого стика или RT — действие."],
	"map": ["☰ — пауза и карта уровня. Карта открывается по ходу пути.", "M или Tab — карта уровня. Она открывается по ходу пути.", "Back — карта уровня. Она открывается по ходу пути."],
	"attack": ["Кнопки с оружием — удар. Третий удар серии — мощный финал!", "J — оружие 1, K — оружие 2. Третий удар серии — мощный финал!", "X — оружие 1, Y — оружие 2. Третий удар серии — мощный финал!"],
	"roll": ["» — перекат: неуязвимость. Катись сквозь врагов, отменяй замах.", "Shift — перекат: неуязвимость. Катись сквозь врагов, отменяй замах.", "B — перекат: неуязвимость. Катись сквозь врагов, отменяй замах."],
	"rally": ["Тёмная часть полоски здоровья вернётся, если сразу ударить в ответ!", "Тёмная часть полоски здоровья вернётся, если сразу ударить в ответ!", "Тёмная часть полоски здоровья вернётся, если сразу ударить в ответ!"],
	"heal": ["Чашка — «Әженің шайы»: лечит. Заряды пополняются между биомами.", "H — «Әженің шайы»: лечит. Заряды пополняются между биомами.", "LT — «Әженің шайы»: лечит. Заряды пополняются между биомами."],
	"drop": ["Вниз + ▲ — спрыгнуть с доски.", "S (↓) + Пробел — спрыгнуть с доски.", "Вниз + A — спрыгнуть с доски."],
	"ledge": ["Балауса держится за уступ: ▲ — забраться, вниз — отпустить.", "Пробел — забраться на уступ, S — отпустить.", "A — забраться на уступ, вниз — отпустить."],
	"dive": ["В прыжке: вниз + удар — удар сверху, оглушает врагов.", "В прыжке: S + J — удар сверху, оглушает врагов.", "В прыжке: вниз + X — удар сверху, оглушает врагов."],
	"nur": ["Нұр — свет весны. Трать его у Қыдыр ата между биомами: при падении он пропадёт.", "Нұр — свет весны. Трать его у Қыдыр ата между биомами: при падении он пропадёт.", "Нұр — свет весны. Трать его у Қыдыр ата между биомами: при падении он пропадёт."],
	"tenge": ["Теңге — для лавки Алдар Көсе и кузнеца-ұсты.", "Теңге — для лавки Алдар Көсе и кузнеца-ұсты.", "Теңге — для лавки Алдар Көсе и кузнеца-ұсты."],
	"skill": ["Кнопки навыков — над кнопками оружия. После применения нужна перезарядка.", "U и I — навыки. После применения нужна перезарядка.", "LB и RB — навыки. После применения нужна перезарядка."],
	"boss": ["Страж! Вспышка и замах — предупреждение об атаке: успей откатиться.", "Страж! Вспышка и замах — предупреждение об атаке: успей откатиться.", "Страж! Вспышка и замах — предупреждение об атаке: успей откатиться."],
	"food": ["Трещины в стене скрывают еду: разбей их ударом.", "Трещины в стене скрывают еду: разбей их ударом.", "Трещины в стене скрывают еду: разбей их ударом."],
}
var hint_q: Array = []
var hint_txt := ""
var hint_t := 0.0
var _hint_poll := 0.0
var _air_t := 0.0

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	process_mode = Node.PROCESS_MODE_ALWAYS
	theme = UI.theme()
	shown_hp = level.player.hp if level.player else 100.0

func step(dt: float) -> void:
	_t += dt
	for i in range(toasts.size() - 1, -1, -1):
		toasts[i][1] -= dt
		if toasts[i][1] <= 0.0: toasts.remove_at(i)
	card[2] = max(0.0, float(card[2]) - dt)
	boss_shake = max(0.0, boss_shake - dt)
	hurt_flash = max(0.0, hurt_flash - dt)
	whiteout = max(0.0, whiteout - dt)
	_wo_k = move_toward(_wo_k, 1.0 if whiteout > 0.0 else 0.0, dt * 1.5)
	shown_hp = lerp(shown_hp, level.player.hp, clampf(8.0 * dt, 0.0, 1.0))
	_hint_step(dt)
	queue_redraw()

func hint(id: String) -> void:
	if not G.settings.get("hints", true) or not HINTS.has(id): return
	var seen: Array = G.meta.get("hints_seen", [])
	if id in seen or id in hint_q: return
	hint_q.append(id)

func _hint_step(dt: float) -> void:
	_hint_poll -= dt
	if _hint_poll <= 0.0:
		_hint_poll = 0.25
		_hint_check()
	var p: Player = level.player
	if p and not p.on_floor and p.state == Player.S_NORMAL: _air_t += dt
	else: _air_t = 0.0
	if hint_t > 0.0:
		hint_t -= dt
		return
	if hint_q.is_empty() or modal_root != null or float(card[2]) > 0.5: return
	var id: String = hint_q.pop_front()
	var seen: Array = G.meta.get("hints_seen", [])
	if id in seen: return
	seen.append(id)
	G.meta["hints_seen"] = seen
	if not G.meta.get("tutorial_done", false) and "move" in seen and "attack" in seen and "roll" in seen and "heal" in seen:
		G.meta["tutorial_done"] = true
	var dev := 1
	if level.touch and level.touch.enabled: dev = 0
	elif Input.get_connected_joypads().size() > 0: dev = 2
	hint_txt = HINTS[id][dev]
	hint_t = 6.5
	Snd.play("menu_move")

func _hint_check() -> void:
	var p: Player = level.player
	if p == null or p.dead: return
	if level.kind == "hub":
		hint("move")
		if prompt_text != "": hint("interact")
		return
	if level.kind == "passage":
		if prompt_text != "": hint("interact")
		return
	if level.level_time > 6.0: hint("map")
	for e in level.enemies:
		if is_instance_valid(e) and not e.dead and e.aggro and p.center().distance_to(e.center()) < 170.0:
			hint("attack")
			break
	if p.hp < p.max_hp - 1.0:
		hint("roll")
		hint("rally")
	if p.hp < p.max_hp * 0.55: hint("heal")
	if p.on_floor and p._on_platform(): hint("drop")
	if p.state == Player.S_HANG: hint("ledge")
	if _air_t > 0.7: hint("dive")
	if int(G.run.get("nur", 0)) > 0: hint("nur")
	if int(G.run.get("tenge", 0)) > 0: hint("tenge")
	if level.level_time > 25.0 and G.run["skills"][0] != null: hint("skill")
	if boss != null: hint("boss")
	for c in level.food_cells:
		if p.center().distance_to(Vector2(c.x * 16 + 8, c.y * 16 + 8)) < 90.0:
			hint("food")
			break

func _draw_hint() -> void:
	if hint_t <= 0.0 or hint_txt == "": return
	var a: float = clampf(hint_t * 2.0, 0.0, 1.0) * clampf((6.5 - hint_t) * 4.0, 0.0, 1.0)
	var sr := _safe()
	var w := 300.0
	var lines := _wrap(hint_txt, w - 16.0)
	var h := 10.0 + 16.0 * lines.size()
	var x := (_vs().x - w) * 0.5
	var y := sr.position.y + 38.0
	draw_rect(Rect2(x, y, w, h), Color(0.07, 0.06, 0.14, 0.82 * a))
	draw_rect(Rect2(x, y, w, h), Color(0.93, 0.74, 0.28, 0.9 * a), false, 1.0)
	for i in lines.size():
		_text_c(Vector2(_vs().x * 0.5, y + 16.0 + 16.0 * i), lines[i], Color(1.0, 0.95, 0.75, a))

func _wrap(txt: String, w: float) -> Array:
	var res: Array = []
	var cur := ""
	for word in txt.split(" "):
		var t2 := word if cur == "" else cur + " " + word
		if G.font.get_string_size(t2, HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x > w and cur != "":
			res.append(cur)
			cur = word
		else:
			cur = t2
	if cur != "": res.append(cur)
	return res

func _process(_dt: float) -> void:
	if get_tree().paused: queue_redraw()

# ------------------------------------------------------------------ API
func toast(txt: String, dur := 2.0) -> void:
	# одинаковое сообщение не дублируем — продлеваем
	for t in toasts:
		if t[0] == txt:
			t[1] = maxf(float(t[1]), dur)
			return
	toasts.append([txt, dur])
	if toasts.size() > 3: toasts.remove_at(0)

func set_prompt(t: String) -> void:
	prompt_text = t

func title_card(big: String, small: String) -> void:
	card = [big, small, 3.0]

func show_boss(b: Node) -> void:
	boss = b

func hide_boss() -> void:
	boss = null

func boss_hit() -> void:
	boss_shake = 0.12

func on_player_hurt(_d: float) -> void:
	hurt_flash = 0.35

# ------------------------------------------------------------------ отрисовка
func _vs() -> Vector2:
	return get_viewport_rect().size

func _safe() -> Rect2:
	var vs := _vs()
	var sa := DisplayServer.get_display_safe_area()
	var ss := DisplayServer.screen_get_size()
	if ss.x <= 0 or sa.size.x <= 0: return Rect2(Vector2.ZERO, vs)
	var k := vs.x / float(ss.x)
	var l := sa.position.x * k
	var r := (ss.x - sa.end.x) * k
	return Rect2(Vector2(max(l, 6.0), 6.0), Vector2(vs.x - max(l, 6.0) - max(r, 6.0), vs.y - 12.0))

func _fog() -> Texture2D:
	if _fog_tex == null:
		var g := Gradient.new()
		g.offsets = PackedFloat32Array([0.0, 0.42, 1.0])
		g.colors = PackedColorArray([Color(0.93, 0.96, 1.0, 0.0), Color(0.93, 0.96, 1.0, 0.0), Color(0.93, 0.96, 1.0, 1.0)])
		_fog_tex = GradientTexture2D.new()
		_fog_tex.gradient = g
		_fog_tex.fill = GradientTexture2D.FILL_RADIAL
		_fog_tex.fill_from = Vector2(0.5, 0.5)
		_fog_tex.fill_to = Vector2(1.0, 0.5)
		_fog_tex.width = 128
		_fog_tex.height = 128
	return _fog_tex

func _draw_whiteout(p: Player) -> void:
	var a := _wo_k * 0.92
	var vs := _vs()
	var c := p.get_global_transform_with_canvas().origin + Vector2(0, -14)
	var r := 150.0
	var fc := Color(0.93, 0.96, 1.0, a)
	draw_texture_rect(_fog(), Rect2(c - Vector2(r, r), Vector2(r, r) * 2.0), false, Color(1, 1, 1, a))
	draw_rect(Rect2(0, 0, vs.x, max(0.0, c.y - r)), fc)
	draw_rect(Rect2(0, c.y + r, vs.x, max(0.0, vs.y - c.y - r)), fc)
	draw_rect(Rect2(0, c.y - r, max(0.0, c.x - r), r * 2.0), fc)
	draw_rect(Rect2(c.x + r, c.y - r, max(0.0, vs.x - c.x - r), r * 2.0), fc)

func _draw() -> void:
	if level == null or level.player == null: return
	var p: Player = level.player
	if _wo_k > 0.0: _draw_whiteout(p)
	var sr := _safe()
	var x0 := sr.position.x
	var y0 := sr.position.y
	var f: Font = G.font
	# здоровье
	var bw := 150.0
	var mh: float = p.max_hp
	draw_rect(Rect2(x0 - 1, y0 - 1, bw + 2, 12), Color("1b1a2e"))
	draw_rect(Rect2(x0, y0, bw, 10), Color("3a1a24"))
	var hpw := bw * clampf(p.hp / mh, 0.0, 1.0)
	var greyw := bw * clampf((p.hp + p.grey) / mh, 0.0, 1.0)
	draw_rect(Rect2(x0, y0, greyw, 10), Color(0.75, 0.72, 0.8, 0.85 if p.grey_t > 0.0 else 0.5))
	if shown_hp > p.hp: draw_rect(Rect2(x0, y0, bw * clampf(shown_hp / mh, 0.0, 1.0), 10), Color("f4f6fb"))
	draw_rect(Rect2(x0, y0, hpw, 10), Color("e8614a") if int(G.run.get("curse", 0)) <= 0 else Color("9550a8"))
	draw_rect(Rect2(x0, y0, hpw, 3), Color(1, 1, 1, 0.25))
	if p.shield_hp > 0.0: draw_rect(Rect2(x0, y0 + 8, bw * clampf(p.shield_hp / mh, 0.0, 1.0), 2), Color("eebd47"))
	_text(Vector2(x0 + bw + 6, y0 + 11), "%d/%d" % [int(ceil(p.hp)), int(mh)], Color("f4f6fb"))
	# фляга
	var fy := y0 + 16
	var ft: Texture2D = G.tex("res://assets/icons/misc/flask.png")
	var fmax := G.flask_max()
	for i in fmax:
		var full := i < int(G.run.get("flask", 0))
		var r := Rect2(x0 + i * 18, fy, 16, 16)
		if ft: draw_texture_rect(ft, r, false, Color(1, 1, 1, 1) if full else Color(0.3, 0.3, 0.35, 0.7))
		else: draw_rect(r, Color("eebd47") if full else Color(0.3, 0.3, 0.35))
	# теңге, нұр
	var cy := fy + 18
	var tt: Texture2D = G.tex("res://assets/icons/misc/tenge.png")
	var nt: Texture2D = G.tex("res://assets/icons/misc/nur.png")
	if tt: draw_texture_rect(tt, Rect2(x0, cy, 14, 14), false)
	_text(Vector2(x0 + 17, cy + 13), str(int(G.run.get("tenge", 0))), G.COLOR_GOLD)
	if nt: draw_texture_rect(nt, Rect2(x0 + 74, cy, 14, 14), false)
	_text(Vector2(x0 + 91, cy + 13), str(int(G.run.get("nur", 0))), G.COLOR_NUR)
	# статы
	var sy := cy + 18
	var sx := x0
	for c in ["k", "a", "t"]:
		draw_rect(Rect2(sx, sy + 3, 10, 10), G.stat_color(c))
		_text(Vector2(sx + 13, sy + 13), str(int(G.run["stats"][c])), Color("f4f6fb"))
		sx += 34
	if int(G.run.get("curse", 0)) > 0:
		_text(Vector2(x0, sy + 30), "Қарғыс: %d" % int(G.run["curse"]), Color("c080ff"))
	# баты
	var by := sy + (48 if int(G.run.get("curse", 0)) > 0 else 20)
	var bx := x0
	for b in G.run.get("batas", []):
		var bt: Texture2D = G.icon_for("b", b)
		if bt: draw_texture_rect(bt, Rect2(bx, by, 16, 16), false)
		else: draw_rect(Rect2(bx, by, 14, 14), Color("eebd47"))
		bx += 18
	# мини-карта
	_draw_minimap(sr)
	# слоты
	_draw_slots(sr)
	# босс
	if boss and is_instance_valid(boss) and not boss.dead:
		var w = min(_vs().x * 0.6, 380.0)
		var bxx = (_vs().x - w) * 0.5 + (randf_range(-1, 1) if boss_shake > 0.0 else 0.0)
		var byy := sr.end.y - 70.0
		_text_c(Vector2(_vs().x * 0.5, byy - 4), "%s" % boss.data["name"], Color("f4f6fb"))
		draw_rect(Rect2(bxx - 1, byy - 1, w + 2, 8), Color("1b1a2e"))
		draw_rect(Rect2(bxx, byy, w, 6), Color("3a1a24"))
		draw_rect(Rect2(bxx, byy, w * clampf(boss.hp / boss.max_hp, 0.0, 1.0), 6), Color("c93a3e"))
		for k in boss.phase_count - 1:
			var fx := 0.5 if boss.phase_count == 2 else (0.6 if k == 0 else 0.3)
			draw_rect(Rect2(bxx + w * fx, byy - 1, 1, 8), Color("f4f6fb"))
	# подсказка действия
	if prompt_text != "" and modal_root == null:
		var key := "" if level.touch.visible_controls() else "[E] "
		_text_c(Vector2(_vs().x * 0.5, sr.end.y - 46.0), key + prompt_text, Color("fff0a0"))
	_draw_hint()
	# тосты: по центру, ниже мини-карты и таймера; длинные — в две строки, на тёмной подложке
	var ty := y0 + 100.0
	if float(card[2]) > 0.0: ty = maxf(ty, _vs().y * 0.32 + 36.0)   # под заставкой уровня
	for tt2 in toasts:
		var a: float = clampf(float(tt2[1]) * 3.0, 0.0, 1.0)
		var lines := _wrap2(str(tt2[0]), 380.0)
		var tw := 0.0
		for ln in lines: tw = maxf(tw, G.font.get_string_size(ln, HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x)
		draw_rect(Rect2(_vs().x * 0.5 - tw * 0.5 - 6.0, ty - 14.0, tw + 12.0, 18.0 * lines.size() + 2.0), Color(0.05, 0.04, 0.1, 0.5 * a))
		for ln in lines:
			_text_c(Vector2(_vs().x * 0.5, ty), ln, Color(1, 1, 1, a))
			ty += 18.0
		ty += 4.0
	# заставка уровня
	if float(card[2]) > 0.0:
		var a2: float = clampf(float(card[2]) * 1.5, 0.0, 1.0) * clampf((3.0 - float(card[2])) * 3.0, 0.0, 1.0)
		var cy2 := _vs().y * 0.32
		draw_rect(Rect2(0, cy2 - 22, _vs().x, 44), Color(0.05, 0.04, 0.1, 0.55 * a2))
		_text_c(Vector2(_vs().x * 0.5, cy2 - 2), card[0], Color(1.0, 0.94, 0.63, a2))
		_text_c(Vector2(_vs().x * 0.5, cy2 + 16), card[1], Color(0.8, 0.82, 0.95, a2))
	# таймер
	if G.settings.get("show_timer", true) and level.kind in ["biome", "alt"]:
		_text(Vector2(sr.end.x - 124, sr.position.y + 88), G.fmt_time(float(G.run.get("time", 0.0))), Color("c8d0e8"))
	# отсчёт до весны (финальный бой)
	if spring_timer >= 0.0 and boss != null:
		var stc := Color("fff0a0") if spring_timer > 0.0 else Color("9fe870")
		var stt := "До весны: %d" % int(ceil(spring_timer)) if spring_timer > 0.0 else "Весна близко — бей!"
		_text_c(Vector2(_vs().x * 0.5, sr.position.y + 56), stt, stc)
	# вспышка урона
	if hurt_flash > 0.0:
		var a3 := hurt_flash / 0.35 * 0.35
		var vs := _vs()
		draw_rect(Rect2(0, 0, vs.x, 8), Color(0.9, 0.1, 0.1, a3))
		draw_rect(Rect2(0, vs.y - 8, vs.x, 8), Color(0.9, 0.1, 0.1, a3))
		draw_rect(Rect2(0, 0, 8, vs.y), Color(0.9, 0.1, 0.1, a3))
		draw_rect(Rect2(vs.x - 8, 0, 8, vs.y), Color(0.9, 0.1, 0.1, a3))
	if map_open: _draw_bigmap()

func _text(pos: Vector2, s: String, col: Color) -> void:
	draw_string_outline(G.font, pos, s, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, 3, Color(0.07, 0.06, 0.12, col.a))
	draw_string(G.font, pos, s, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, col)

## Делит строку на две по пробелу ближе к середине, если она шире max_w.
func _wrap2(s: String, max_w: float) -> PackedStringArray:
	if G.font.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x <= max_w: return PackedStringArray([s])
	var mid := s.length() / 2
	var best := -1
	for d in mid:
		if mid + d < s.length() and s[mid + d] == " ":
			best = mid + d
			break
		if mid - d > 0 and s[mid - d] == " ":
			best = mid - d
			break
	if best < 0: return PackedStringArray([s])
	return PackedStringArray([s.substr(0, best), s.substr(best + 1)])

func _text_c(pos: Vector2, s: String, col: Color) -> void:
	var w := G.font.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x
	_text(Vector2(pos.x - w * 0.5, pos.y).round(), s, col)

func _draw_minimap(sr: Rect2) -> void:
	var mw := 120.0
	var mh := 74.0
	var r := Rect2(sr.end.x - mw, sr.position.y, mw, mh)
	draw_rect(r.grow(1), Color("eebd47"))
	draw_rect(r, Color(0.04, 0.04, 0.08, 0.85))
	var p: Player = level.player
	var px := p.position.x / 16.0
	var py := (p.position.y - 8.0) / 16.0
	var sc := 2.0
	var src := Rect2(px - mw / sc * 0.5, py - mh / sc * 0.5, mw / sc, mh / sc)
	# обрезка по границам карты
	var dst := r
	var W := float(level.W)
	var H := float(level.H)
	if src.position.x < 0:
		dst.position.x -= src.position.x * sc
		dst.size.x += src.position.x * sc
		src.size.x += src.position.x
		src.position.x = 0
	if src.position.y < 0:
		dst.position.y -= src.position.y * sc
		dst.size.y += src.position.y * sc
		src.size.y += src.position.y
		src.position.y = 0
	if src.end.x > W:
		var cut := src.end.x - W
		src.size.x -= cut
		dst.size.x -= cut * sc
	if src.end.y > H:
		var cut2 := src.end.y - H
		src.size.y -= cut2
		dst.size.y -= cut2 * sc
	if src.size.x > 0 and src.size.y > 0:
		draw_texture_rect_region(level.map_tex, dst, src)
	var pc := r.get_center()
	draw_rect(Rect2(pc - Vector2(1.5, 2), Vector2(3, 4)), Color("fff0a0"))
	# метки объектов
	for o in level.objs:
		if o.removed: continue
		var col := Color(0, 0, 0, 0)
		match o.kind:
			"exit": col = Color("74c96a")
			"shop_item", "aldar": col = Color("eebd47")
			"tumar": col = Color("eebd47")
			"item_drop": col = Color("4aa3df")
			"chest", "cursed":
				if G.has_bata("uki_kozi") or level.room_seen[_room_at(o.position)] == 1: col = Color("c08040")
			"kydyr", "usta": col = Color("a8e6f0")
		if col.a == 0.0: continue
		var ri := _room_at(o.position)
		if ri >= 0 and level.room_seen[ri] == 0 and not (o.kind in ["chest", "cursed"] and G.has_bata("uki_kozi")): continue
		var mp = pc + (o.position / 16.0 - Vector2(px, py)) * sc
		if r.has_point(mp): draw_rect(Rect2(mp - Vector2(1.5, 1.5), Vector2(3, 3)), col)

func _room_at(pos: Vector2) -> int:
	var tx := int(pos.x / 16.0)
	var ty := int((pos.y - 1.0) / 16.0)
	if tx < 0 or ty < 0 or tx >= level.W or ty >= level.H: return -1
	return level.room_of[ty * level.W + tx]

func _draw_bigmap() -> void:
	var vs := _vs()
	draw_rect(Rect2(Vector2.ZERO, vs), Color(0.02, 0.02, 0.05, 0.9))
	var sc: float = min((vs.x - 40.0) / level.W, (vs.y - 60.0) / level.H)
	sc = max(1.0, floor(sc * 2.0) / 2.0)
	var size := Vector2(level.W, level.H) * sc
	var o := (vs - size) * 0.5 + Vector2(0, 10)
	draw_texture_rect(level.map_tex, Rect2(o, size), false)
	var p := level.player
	var pp := o + Vector2(p.position.x / 16.0, (p.position.y - 8.0) / 16.0) * sc
	if int(_t * 4.0) % 2 == 0: draw_rect(Rect2(pp - Vector2(2, 3), Vector2(4, 6)), Color("fff0a0"))
	for ob in level.objs:
		if ob.removed: continue
		var ri := _room_at(ob.position)
		if ri >= 0 and level.room_seen[ri] == 0: continue
		var col := Color(0, 0, 0, 0)
		match ob.kind:
			"exit": col = Color("74c96a")
			"altexit": col = Color("b08ce0")
			"aldar": col = Color("eebd47")
			"tumar": col = Color("eebd47")
			"teleport": col = Color("80c8ff")
		if col.a > 0.0:
			draw_rect(Rect2(o + ob.position / 16.0 * sc - Vector2(2, 2), Vector2(4, 4)), col)
	_text_c(Vector2(vs.x * 0.5, 22), level.bdata["name"] if level.kind in ["biome", "alt"] else "Карта", Color("eebd47"))
	# легенда карты
	var leg := [[Color("6a5428"), "магазин"], [Color("5c5c1c"), "сокровища"], [Color("2c5c44"), "тұмар"],
		[Color("5c2034"), "страж"], [Color("74c96a"), "выход"], [Color("b08ce0"), "тайный выход"], [Color("80c8ff"), "Шаңырақ"]]
	var lx := 14.0
	for it in leg:
		draw_rect(Rect2(lx, vs.y - 21, 8, 8), it[0])
		draw_string(G.font, Vector2(lx + 11, vs.y - 13), it[1], HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color(0.78, 0.8, 0.9))
		lx += 23.0 + G.font.get_string_size(it[1], HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x

func _draw_slots(sr: Rect2) -> void:
	if level.touch.visible_controls(): return
	var vs := _vs()
	var y := sr.end.y - 30.0
	var x := vs.x * 0.5 - 2 * 30.0
	var p := level.player
	for i in 4:
		var it = G.run["weapons"][i] if i < 2 else G.run["skills"][i - 2]
		var r := Rect2(x + i * 30.0 + (8.0 if i >= 2 else 0.0), y, 26, 26)
		draw_rect(r.grow(1), Color("1b1a2e"))
		draw_rect(r, Color(0.12, 0.11, 0.2, 0.85))
		if it != null:
			var path := "res://assets/icons/%s/%s.png" % ["weapons" if i < 2 else "skills", it["id"]]
			var tx: Texture2D = G.tex(path)
			if tx: draw_texture_rect(tx, r.grow(-1), false)
			var qc: Color = [Color(0.5, 0.5, 0.6), Color("74c96a"), Color("4aa3df"), Color("eebd47")][int(it["q"])]
			draw_rect(r, qc, false, 1.0)
			if i >= 2:
				var k := p.skill_ready_pct(i - 2)
				if k < 1.0:
					draw_rect(Rect2(r.position, Vector2(r.size.x, r.size.y * (1.0 - k))), Color(0, 0, 0, 0.6))
		_text(r.position + Vector2(1, 36), ["J", "K", "U", "I"][i], Color(0.7, 0.7, 0.8, 0.6))

# ------------------------------------------------------------------ модальные окна
func modal_open() -> bool:
	return modal_root != null and is_instance_valid(modal_root)

var modal_name := ""

func modal_title() -> String:
	return modal_name

func _open(title: String, width := 360.0) -> VBoxContainer:
	close_modal()
	modal_name = title
	var m := UI.modal(self, title, width)
	modal_root = m[0]
	get_tree().paused = true
	level.touch.set_modal(true)
	return m[1]

func close_modal() -> void:
	if modal_root and is_instance_valid(modal_root):
		modal_root.queue_free()
	modal_root = null
	get_tree().paused = false
	if level and level.touch: level.touch.set_modal(false)
	Input.action_release("left")
	Input.action_release("right")

func toggle_map() -> void:
	if modal_open(): return
	map_open = not map_open
	get_tree().paused = map_open
	queue_redraw()

func _input(ev: InputEvent) -> void:
	if map_open and (ev.is_action_pressed("map") or ev.is_action_pressed("pause") or (ev is InputEventScreenTouch and ev.pressed)):
		map_open = false
		get_tree().paused = false
		get_viewport().set_input_as_handled()

func message(title: String, text: String) -> void:
	var vb := _open(title)
	vb.add_child(UI.wrap_label(text, 340))
	vb.add_child(UI.button("Хорошо", close_modal))
	UI.focus_first(vb)

func confirm(title: String, text: String, yes: Callable) -> void:
	var vb := _open(title)
	vb.add_child(UI.wrap_label(text, 340))
	var hb := HBoxContainer.new()
	hb.alignment = BoxContainer.ALIGNMENT_CENTER
	hb.add_child(UI.button("Да", func():
		close_modal()
		yes.call(), 120))
	hb.add_child(UI.button("Нет", close_modal, 120))
	vb.add_child(hb)
	UI.focus_first(hb)

func choose_tumar(cb: Callable) -> void:
	var vb := _open("Тұмар: выбери цвет")
	vb.add_child(UI.wrap_label("Тұмар усиливает один цвет: оружие этого цвета бьёт сильнее.\nТөзім даёт больше здоровья.", 340, UI.DIM))
	for c in ["k", "a", "t"]:
		var hp_gain := 18 if c == "t" else 8
		var b := UI.button("%s  %d → %d   (+%d ❤)" % [G.STAT_NAMES[c], int(G.run["stats"][c]), int(G.run["stats"][c]) + 1, hp_gain], func():
			close_modal()
			cb.call(c), 300)
		b.add_theme_color_override("font_color", G.stat_color(c).lightened(0.35))
		vb.add_child(b)
	UI.focus_first(vb)

func _item_desc(it: Dictionary) -> String:
	var d := G.item_data(it)
	var s := ""
	var cols := []
	for c in d.get("colors", []): cols.append(G.STAT_NAMES[c])
	if it["kind"] == "w":
		var arr: Array = d["dmg"]
		var m := G.item_power(it) * G.stat_mult(it)
		var nums := []
		for v in arr: nums.append(str(int(round(float(v) * m))))
		s += "Урон: %s   [%s]\n" % [" / ".join(nums), ", ".join(cols)]
	else:
		var m2 := G.item_power(it) * G.stat_mult(it)
		s += "Урон: %d   Перезарядка: %d с   [%s]\n" % [int(round(float(d["dmg"]) * m2)), int(d["cd"]), ", ".join(cols)]
	s += str(d.get("desc", ""))
	for a in it["affixes"]:
		s += "\n• " + G.affix_text(a)
	if int(it["q"]) == 3: s += "\n★ Аңыз: +50% силы, третий аффикс"
	return s

func item_popup(o: Node) -> void:
	var it: Dictionary = o.data["item"]
	var qn = ["", " +", " ++", " (Аңыз)"][int(it["q"])]
	var vb := _open(G.item_name(it) + "  ·  ур. %d" % int(it["tier"]), 420)
	var hb := HBoxContainer.new()
	var ic := TextureRect.new()
	ic.texture = G.tex("res://assets/icons/%s/%s.png" % ["weapons" if it["kind"] == "w" else "skills", it["id"]])
	ic.custom_minimum_size = Vector2(48, 48)
	ic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	ic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	hb.add_child(ic)
	hb.add_child(UI.wrap_label(_item_desc(it), 340))
	vb.add_child(hb)
	var key := "weapons" if it["kind"] == "w" else "skills"
	var slots: Array = G.run[key]
	for i in 2:
		var cur = slots[i]
		var txt := "→ В слот %d (сейчас: %s)" % [i + 1, G.item_name(cur) if cur != null else "пусто"]
		vb.add_child(UI.button(txt, func(): _equip(o, key, i), 380))
	vb.add_child(UI.button("Оставить", close_modal, 380))
	UI.focus_first(vb)

func _equip(o: Node, key: String, i: int) -> void:
	var it: Dictionary = o.data["item"]
	var old = G.run[key][i]
	G.run[key][i] = it
	o.removed = true
	G.run["items_found"] = int(G.run.get("items_found", 0)) + 1
	Snd.play("pickup_item")
	if old != null:
		var drop := Obj.make("item_drop", {"item": old})
		level.add_obj(drop, o.position + Vector2(0, -4))
	if key == "weapons": level.player._set_weapon_sprite(it)
	if key == "skills":
		level.player.cds[i] = 0.0
	close_modal()

func choose_teleport(from: Node) -> void:
	var vb := _open("Шаңырақ")
	var n := 0
	for o in level.objs:
		if o.kind == "teleport" and o != from and not o.removed:
			var ri := _room_at(o.position)
			var nm := "Шаңырақ %d" % (n + 1)
			if ri >= 0: nm += "  (%s)" % level.L["rooms"][ri]["type"]
			vb.add_child(UI.button(nm, func():
				close_modal()
				Snd.play("teleport")
				level.fx.burst(level.player.center(), 20, Color("80c8ff"), 120, 0.5, 0, 1.0, 0.0)
				level.player.position = o.position
				level.fx.burst(level.player.center(), 20, Color("80c8ff"), 120, 0.5, 0, 1.0, 0.0), 300))
			n += 1
	vb.add_child(UI.button("Отмена", close_modal, 300))
	UI.focus_first(vb)

func open_pause() -> void:
	var vb := _open("Пауза")
	vb.add_child(UI.button("Продолжить", close_modal, 260))
	vb.add_child(UI.button("Карта", func():
		close_modal()
		toggle_map(), 260))
	vb.add_child(UI.button("Настройки", func(): open_settings(), 260))
	if level.kind != "hub":
		vb.add_child(UI.button("Сохранить и выйти", func():
			confirm("Сохранить и выйти?", "Забег продолжится с начала этого уровня — с тем снаряжением, с которым ты сюда вошла.", func():
				G.save_run_entry()
				close_modal()
				G.goto("title")), 260))
		vb.add_child(UI.button("Сдаться", func():
			confirm("Сдаться?", "Забег закончится, несохранённый нұр пропадёт.", func():
				close_modal()
				level.player._die()), 260))
	else:
		vb.add_child(UI.button("В меню", func():
			close_modal()
			G.goto("title"), 260))
	UI.focus_first(vb)

func open_settings() -> void:
	var vb := _open("Настройки", 400)
	Settings.build(vb, func(): open_pause())
	UI.focus_first(vb)

func open_kydyr() -> void:
	Kydyr.open(self, level)

func open_usta() -> void:
	Usta.open(self, level)
