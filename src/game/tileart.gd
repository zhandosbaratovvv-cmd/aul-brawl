class_name TileArt
extends RefCounted
## Строит атласы тайлов из текстур нейросети (assets/tiles/*.png, 64×64, бесшовные):
## нарезка на 16×16 варианты, обработка краёв (тень/блик/обводка) по маске соседей.
## Никакой ручной отрисовки: только обработка готовых картинок.

const T := 16
const OUTLINE := Color("1b1a2e")
static var _cache := {}

## Возвращает TileSet: источник 0 — стены (16 вариантов × 16 масок), 1 — задник,
## 2 — платформы, 3 — лестницы, 4 — лозы, 5 — шипы, 6 — разрушаемые, 7 — треснувший пол.
static func tileset_for(wall_path: String, back_path: String, dark_back := 0.5) -> TileSet:
	var key := wall_path + "|" + back_path
	if _cache.has(key): return _cache[key]
	var ts := TileSet.new()
	ts.tile_size = Vector2i(T, T)
	var wall := _load(wall_path, Color("4d6d9a"))
	var back := _load(back_path, Color("27324f"))
	# выравнивание контраста: блёклые текстуры нейросети (соль) становятся читаемыми,
	# слишком пёстрые — спокойнее; средний цвет сохраняется
	_normalize(wall, 0.13)
	_normalize(back, 0.10)
	_add_source(ts, 0, _wall_atlas(wall), Vector2i(16, 18))
	_add_source(ts, 1, _back_atlas(back, dark_back), Vector2i(16, 16))
	_add_source(ts, 2, _platform_atlas(_load("res://assets/tiles/wood.png", Color("8a5a3c"))), Vector2i(4, 1))
	_add_source(ts, 3, _strip_atlas(_load("res://assets/props/ladder.png", Color("8a5a3c")), 4), Vector2i(4, 1))
	_add_source(ts, 4, _strip_atlas(_load("res://assets/props/vine.png", Color("3fa86b")), 4), Vector2i(4, 1))
	_add_source(ts, 5, _spike_atlas(_load("res://assets/props/spikes.png", Color("c8e4f4"))), Vector2i(4, 1))
	_add_source(ts, 6, _break_atlas(_load("res://assets/props/breakable.png", Color("9a7a5a")), wall), Vector2i(4, 1))
	_add_source(ts, 7, _crack_atlas(wall), Vector2i(4, 1))
	_cache[key] = ts
	return ts

static func _add_source(ts: TileSet, id: int, img: Image, grid: Vector2i) -> void:
	var src := TileSetAtlasSource.new()
	src.texture = ImageTexture.create_from_image(img)
	src.texture_region_size = Vector2i(T, T)
	for y in grid.y:
		for x in grid.x:
			src.create_tile(Vector2i(x, y))
	ts.add_source(src, id)

static func _load(path: String, fallback: Color) -> Image:
	if ResourceLoader.exists(path):
		var t: Texture2D = load(path)
		if t:
			var img := t.get_image()
			if img.is_compressed(): img.decompress()
			img.convert(Image.FORMAT_RGBA8)
			return img
	# заглушка для разработки (нет картинки от нейросети): ровная заливка
	var im := Image.create(64, 64, false, Image.FORMAT_RGBA8)
	im.fill(fallback)
	return im

static func _normalize(img: Image, target: float) -> void:
	var w := img.get_width()
	var h := img.get_height()
	var n := float(w * h)
	var mean := Vector3.ZERO
	var lsum := 0.0
	var lsq := 0.0
	for y in h:
		for x in w:
			var c := img.get_pixel(x, y)
			mean += Vector3(c.r, c.g, c.b)
			var l := c.get_luminance()
			lsum += l
			lsq += l * l
	mean /= n
	var lm := lsum / n
	var sd := sqrt(maxf(0.0, lsq / n - lm * lm))
	if sd < 0.002: return
	var k := clampf(target / sd, 0.75, 2.0)
	if absf(k - 1.0) < 0.08: return
	for y in h:
		for x in w:
			var c := img.get_pixel(x, y)
			var v := mean + (Vector3(c.r, c.g, c.b) - mean) * k
			img.set_pixel(x, y, Color(clampf(v.x, 0.0, 1.0), clampf(v.y, 0.0, 1.0), clampf(v.z, 0.0, 1.0), c.a))

static func _sub(img: Image, vx: int, vy: int) -> Image:
	var w := img.get_width()
	var h := img.get_height()
	var sub := Image.create(T, T, false, Image.FORMAT_RGBA8)
	for y in T:
		for x in T:
			sub.set_pixel(x, y, img.get_pixel((vx * T + x) % w, (vy * T + y) % h))
	return sub

static func _wall_atlas(wall: Image) -> Image:
	# столбец — вариант (4×4 кусков текстуры), строка — маска открытых сторон (1 верх, 2 право, 4 низ, 8 лево);
	# строки 16, 17 — глубина (затемнение толщи скалы)
	var at := Image.create(16 * T, 18 * T, false, Image.FORMAT_RGBA8)
	for v in 16:
		var base := _sub(wall, v % 4, v / 4)
		for m in 18:
			var tile := base.duplicate()
			if m < 16: _edges(tile, m, false)
			else: _darken(tile, 0.45 if m == 16 else 0.72)
			at.blit_rect(tile, Rect2i(0, 0, T, T), Vector2i(v * T, m * T))
	return at

static func _darken(t: Image, k: float) -> void:
	for y in T:
		for x in T:
			t.set_pixel(x, y, t.get_pixel(x, y).darkened(k))

static func _edges(t: Image, m: int, back: bool) -> void:
	for y in T:
		for x in T:
			var c := t.get_pixel(x, y)
			var d := 99
			var top := false
			if m & 1 and y < d: d = y; top = true
			if m & 2 and T - 1 - x < d: d = T - 1 - x; top = false
			if m & 4 and T - 1 - y < d: d = T - 1 - y; top = false
			if m & 8 and x < d: d = x; top = false
			if back:
				pass
			elif d == 0:
				c = OUTLINE
			elif top and d <= 2:
				c = c.lightened(0.35 if d == 1 else 0.18)
			elif d == 1:
				c = c.darkened(0.35)
			elif d == 2:
				c = c.darkened(0.15)
			t.set_pixel(x, y, c)

static func _back_atlas(back: Image, dark: float) -> Image:
	# 16 вариантов × 16 масок (края «окон» в задней стене).
	# Задник — фон, а не игровое поле: снижаем контраст (к среднему цвету) и затемняем,
	# края окон — мягкий градиент и рваная кромка, чтобы проёмы не читались прямоугольниками.
	var mean := _mean(back)
	var at := Image.create(16 * T, 16 * T, false, Image.FORMAT_RGBA8)
	for v in 16:
		var base := _sub(back, v % 4, v / 4)
		for y in T:
			for x in T:
				base.set_pixel(x, y, base.get_pixel(x, y).lerp(mean, 0.4).darkened(dark))
		for m in 16:
			var tile := base.duplicate()
			_back_edges(tile, m, v)
			at.blit_rect(tile, Rect2i(0, 0, T, T), Vector2i(v * T, m * T))
	return at

static func _mean(img: Image) -> Color:
	var r := 0.0
	var g := 0.0
	var b := 0.0
	var n := 0
	for y in range(0, img.get_height(), 2):
		for x in range(0, img.get_width(), 2):
			var c := img.get_pixel(x, y)
			r += c.r
			g += c.g
			b += c.b
			n += 1
	return Color(r / n, g / n, b / n, 1.0)

static func _back_edges(t: Image, m: int, v: int) -> void:
	if m == 0: return
	for y in T:
		for x in T:
			var d := 99
			if m & 1: d = min(d, y)
			if m & 2: d = min(d, T - 1 - x)
			if m & 4: d = min(d, T - 1 - y)
			if m & 8: d = min(d, x)
			if d > 4: continue
			var h := int(abs((x * 92837111) ^ (y * 689287499) ^ (v * 283923481) ^ (m * 1299709))) % 100
			var c := t.get_pixel(x, y)
			if d == 0 and h < 45: c = Color(0, 0, 0, 0)
			elif d == 1 and h < 12: c = Color(0, 0, 0, 0)
			else: c = c.darkened([0.62, 0.45, 0.3, 0.18, 0.08][d])
			t.set_pixel(x, y, c)

static func _platform_atlas(wood: Image) -> Image:
	# доска: верхние 6 пикселей текстуры дерева, обводка, прозрачный низ
	var at := Image.create(4 * T, T, false, Image.FORMAT_RGBA8)
	for v in 4:
		var s := _sub(wood, v, 1)
		for y in T:
			for x in T:
				var c := Color(0, 0, 0, 0)
				if y < 6:
					c = s.get_pixel(x, y)
					if y == 0: c = c.lightened(0.25)
					if y == 5: c = OUTLINE
				at.set_pixel(v * T + x, y, c)
	return at

static func _strip_atlas(img: Image, n: int) -> Image:
	# вертикальная полоса (лестница/лоза) → ширина 16, нарезка по 16 пикселей
	var w := img.get_width()
	var h := img.get_height()
	var sc := float(T) / float(w)
	var rh := int(round(h * sc))
	var im := img.duplicate()
	im.resize(T, max(T, rh), Image.INTERPOLATE_NEAREST)
	var at := Image.create(n * T, T, false, Image.FORMAT_RGBA8)
	var H = im.get_height()
	for v in n:
		for y in T:
			for x in T:
				at.set_pixel(v * T + x, y, im.get_pixel(x, (v * T + y) % H))
	return at

static func _spike_atlas(img: Image) -> Image:
	var at := Image.create(4 * T, T, false, Image.FORMAT_RGBA8)
	var im := img.duplicate()
	var w = im.get_width()
	var h = im.get_height()
	var sh: int = min(12, h)
	if h != sh:
		im.resize(int(w * float(sh) / h), sh, Image.INTERPOLATE_NEAREST)
	w = im.get_width()
	for v in 4:
		for y in sh:
			for x in T:
				at.set_pixel(v * T + x, T - sh + y, im.get_pixel((v * T + x) % w, y))
	return at

static func _break_atlas(img: Image, wall: Image) -> Image:
	var at := Image.create(4 * T, T, false, Image.FORMAT_RGBA8)
	var im := img.duplicate()
	im.resize(T, T, Image.INTERPOLATE_NEAREST)
	for v in 4:
		var base := _sub(wall, v, 2)
		for y in T:
			for x in T:
				var c = im.get_pixel(x, y)
				if c.a < 0.5: c = base.get_pixel(x, y).darkened(0.2)
				if x == 0 or y == 0 or x == T - 1 or y == T - 1: c = OUTLINE
				at.set_pixel(v * T + x, y, c)
	return at

static func _crack_atlas(wall: Image) -> Image:
	# треснувший пол: текстура стены, затемнённая, с «трещиной» из тёмных пикселей самой текстуры
	var at := Image.create(4 * T, T, false, Image.FORMAT_RGBA8)
	for v in 4:
		var s := _sub(wall, v, 3)
		for y in T:
			for x in T:
				var c := s.get_pixel(x, y).darkened(0.25)
				if (x + y * 3 + v) % 7 == 0 and y > 2 and y < T - 2: c = OUTLINE
				if y == 0: c = c.lightened(0.3)
				at.set_pixel(v * T + x, y, c)
	return at
