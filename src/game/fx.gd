class_name Fx
extends Node2D
## Эффекты боя: частицы (снег, лёд, искры), рассыпание врагов из пикселей их спрайта,
## следы ударов (смазы), ударные кольца, цифры урона. Всё рисуется одним _draw за кадр.

const MAX_P := 900
const SNOW := Color("f4f6fb")
const ICE := Color("a8e6f0")

var px := PackedVector2Array()    # позиции
var pv := PackedVector2Array()    # скорости
var pc := PackedColorArray()      # цвета
var pl := PackedFloat32Array()    # жизнь
var pm := PackedFloat32Array()    # макс. жизнь
var ps := PackedFloat32Array()    # размер
var pg := PackedFloat32Array()    # гравитация
var pk := PackedByteArray()       # вид: 0 обычная, 1 тающая в снег, 2 искра-линия, 3 светящаяся (add)

var nums: Array = []     # [pos, text, color, life, big]
var trails: Array = []   # [points(PackedVector2Array), color, life, maxlife, width]
var rings: Array = []    # [pos, r0, r1, color, life, maxlife, width]
var _img_cache := {}
var font: Font

func _ready() -> void:
	font = G.font
	z_index = 50

func clear_all() -> void:
	px.clear(); pv.clear(); pc.clear(); pl.clear(); pm.clear(); ps.clear(); pg.clear(); pk.clear()
	nums.clear(); trails.clear(); rings.clear()

func particle(pos: Vector2, vel: Vector2, col: Color, life: float, size := 1.0, grav := 300.0, kind := 0) -> void:
	if px.size() >= MAX_P:
		# заменяем самую старую
		var i := randi() % px.size()
		px[i] = pos; pv[i] = vel; pc[i] = col; pl[i] = life; pm[i] = life; ps[i] = size; pg[i] = grav; pk[i] = kind
		return
	px.append(pos); pv.append(vel); pc.append(col); pl.append(life); pm.append(life); ps.append(size); pg.append(grav); pk.append(kind)

func burst(pos: Vector2, n: int, col: Color, speed := 120.0, life := 0.5, grav := 300.0, size := 1.0, up_bias := 0.3, kind := 0) -> void:
	for i in n:
		var a := randf() * TAU
		var v := Vector2(cos(a), sin(a)) * speed * randf_range(0.35, 1.0)
		v.y -= speed * up_bias
		particle(pos, v, col, life * randf_range(0.6, 1.2), size, grav, kind)

func snow_puff(pos: Vector2, n := 8) -> void:
	burst(pos, n, SNOW, 60.0, 0.45, 60.0, 1.0, 0.2)

func sparks(pos: Vector2, dir: Vector2, n: int, col: Color) -> void:
	for i in n:
		var a := dir.angle() + randf_range(-0.9, 0.9)
		var v := Vector2(cos(a), sin(a)) * randf_range(90.0, 260.0)
		particle(pos, v, col, randf_range(0.12, 0.3), 1.0, 200.0, 2)

func ice_shards(pos: Vector2, n: int) -> void:
	for i in n:
		var a := randf() * TAU
		var v := Vector2(cos(a), sin(a) - 0.6) * randf_range(60.0, 200.0)
		particle(pos, v, ICE if randf() < 0.6 else SNOW, randf_range(0.4, 0.8), 2.0, 600.0)

## Рассыпание врага снегом и льдом из пикселей его спрайта.
func crumble(tex: Texture2D, center: Vector2, flip: bool, scl := 1.0, step := 2) -> void:
	if tex == null:
		burst(center, 30, SNOW, 120.0, 0.8, 400.0, 2.0)
		return
	var img: Image = _img_cache.get(tex)
	if img == null:
		img = tex.get_image()
		if img.is_compressed(): img.decompress()
		_img_cache[tex] = img
	var w := img.get_width()
	var h := img.get_height()
	var count := 0
	var st: int = max(step, int(sqrt(float(w * h) / 220.0)))
	for y in range(0, h, st):
		for x in range(0, w, st):
			var c := img.get_pixel(x, y)
			if c.a < 0.5: continue
			var lx := (x - w * 0.5) * scl
			if flip: lx = -lx
			var p := center + Vector2(lx, (y - h * 0.5) * scl)
			var dir := (p - center).normalized()
			var v := dir * randf_range(30.0, 140.0) + Vector2(randf_range(-30, 30), randf_range(-140, -40))
			particle(p, v, c, randf_range(0.5, 1.1), float(st) * scl, 520.0, 1)
			count += 1
	burst(center, 14, SNOW, 90.0, 0.9, 80.0, 1.0, 0.1)

func number(pos: Vector2, val: float, crit := false, col := Color.WHITE) -> void:
	if not G.settings.get("dmg_numbers", true): return
	var txt := str(int(round(val)))
	if crit:
		txt += "!"
		col = Color("ffd84a")
	nums.append([pos + Vector2(randf_range(-6, 6), 0), txt, col, 0.7, crit])

func text(pos: Vector2, txt: String, col := Color.WHITE, life := 1.0) -> void:
	nums.append([pos, txt, col, life, false])

func trail(points: PackedVector2Array, col: Color, life := 0.12, width := 6.0) -> void:
	trails.append([points, col, life, life, width])

func ring(pos: Vector2, r0: float, r1: float, col: Color, life := 0.3, width := 2.0) -> void:
	rings.append([pos, r0, r1, col, life, life, width])

func step(dt: float) -> void:
	var n := px.size()
	var i := 0
	while i < n:
		pl[i] -= dt
		if pl[i] <= 0.0:
			var last := n - 1
			px[i] = px[last]; pv[i] = pv[last]; pc[i] = pc[last]; pl[i] = pl[last]; pm[i] = pm[last]; ps[i] = ps[last]; pg[i] = pg[last]; pk[i] = pk[last]
			px.resize(last); pv.resize(last); pc.resize(last); pl.resize(last); pm.resize(last); ps.resize(last); pg.resize(last); pk.resize(last)
			n -= 1
			continue
		var v := pv[i]
		v.y += pg[i] * dt
		v *= 1.0 - 1.5 * dt
		pv[i] = v
		px[i] += v * dt
		i += 1
	for k in range(nums.size() - 1, -1, -1):
		var e: Array = nums[k]
		e[3] -= dt
		e[0].y -= 28.0 * dt
		if e[3] <= 0.0: nums.remove_at(k)
	for k in range(trails.size() - 1, -1, -1):
		trails[k][2] -= dt
		if trails[k][2] <= 0.0: trails.remove_at(k)
	for k in range(rings.size() - 1, -1, -1):
		rings[k][4] -= dt
		if rings[k][4] <= 0.0: rings.remove_at(k)
	queue_redraw()

func _draw() -> void:
	for t in trails:
		var pts: PackedVector2Array = t[0]
		var a: float = t[2] / t[3]
		var col: Color = t[1]
		col.a *= a
		if pts.size() >= 3:
			draw_colored_polygon(pts, col)
		elif pts.size() == 2:
			draw_line(pts[0], pts[1], col, t[4] * a)
	for r in rings:
		var k: float = 1.0 - r[4] / r[5]
		var rad: float = lerp(float(r[1]), float(r[2]), sqrt(k))
		var col2: Color = r[3]
		col2.a *= 1.0 - k
		draw_arc(r[0], rad, 0, TAU, 24, col2, r[6])
	var n := px.size()
	for i in n:
		var c := pc[i]
		var lf := pl[i] / pm[i]
		var s := ps[i]
		match pk[i]:
			1:
				if lf < 0.5: c = c.lerp(SNOW, (0.5 - lf) * 2.0)
				c.a = clampf(lf * 2.5, 0.0, 1.0)
			2:
				c.a = lf
				draw_line(px[i], px[i] - pv[i] * 0.03, c, 1.0)
				continue
			_:
				c.a = clampf(lf * 2.0, 0.0, 1.0)
		draw_rect(Rect2(px[i].round(), Vector2(s, s)), c)
	for e in nums:
		var big: bool = e[4]
		var fs := 16
		var col3: Color = e[2]
		col3.a = clampf(e[3] * 3.0, 0.0, 1.0)
		var p: Vector2 = e[0]
		var txt: String = e[1]
		var w := font.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
		var o := Vector2(-w * 0.5, 0).round()
		draw_string_outline(font, p + o, txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, 3, Color(0.07, 0.06, 0.12, col3.a))
		draw_string(font, p + o, txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, col3)
