class_name Kydyr
extends RefCounted
## Қыдыр ата на Тоқтау: бата (мутации), постоянные улучшения за нұр, открытие өрнек.

const UPGRADES := [
	["flask", "Әженің шайы: +1 заряд фляги", [80, 250, 600]],
	["usta", "Ұста: лучше качество предметов", [100, 300, 600, 1000, 1500]],
	["keep", "Сохранять +10% теңге после смерти", [150, 400, 900]],
	["start_choice", "Стартовое оружие на выбор", [200]],
	["reroll", "Переброс бат дешевле на 50%", [300]],
]
const GREET := [
	"«Балам, путь твой долог. Возьми бату — и иди смело.»",
	"«Нұр не держи при себе: зима отнимет его, если упадёшь.»",
	"«Үкі хранит тебя. Но и сама будь осторожна.»",
	"«Наурыз придёт, если ты не сдашься.»",
]

static func open(hud: Hud, level: Level) -> void:
	var vb := hud._open("Қыдыр ата", 460)
	vb.add_child(UI.wrap_label(GREET[int(level.bi) % GREET.size()], 440, UI.DIM))
	vb.add_child(UI.label("Нұр: %d     Теңге: %d" % [int(G.run["nur"]), int(G.run["tenge"])], G.COLOR_NUR))
	if G.run.get("bata_pending", false):
		vb.add_child(UI.button("Бата — благословение (выбрать)", func(): _bata(hud, level), 420))
	vb.add_child(UI.button("Улучшения за нұр", func(): _upgrades(hud, level), 420))
	var bp: Array = G.meta.get("blueprints", [])
	if not bp.is_empty():
		vb.add_child(UI.button("Өрнек: открыть предметы (%d)" % bp.size(), func(): _blueprints(hud, level), 420))
	vb.add_child(UI.button("Рақмет, ата! (закрыть)", hud.close_modal, 420))
	UI.focus_first(vb)

# ------------------------------------------------------------------ бата
static func _offers(level: Level) -> Array:
	var r := RandomNumberGenerator.new()
	r.seed = hash([int(G.run["seed"]), level.bi, int(G.run.get("bata_rerolls", 0))])
	var pool := []
	for id in G.batas:
		if not (id in G.run["batas"]): pool.append(id)
	var res := []
	for i in 3:
		if pool.is_empty(): break
		var k := r.randi() % pool.size()
		res.append(pool[k])
		pool.remove_at(k)
	return res

static func reroll_cost(level: Level) -> int:
	var c = 100 * max(1, level.bi)
	if int(G.meta["upgrades"].get("reroll", 0)) > 0: c = c / 2
	return c

static func _bata(hud: Hud, level: Level) -> void:
	var vb := hud._open("Бата", 480)
	vb.add_child(UI.wrap_label("Выбери благословение. Слотов: 3.", 460, UI.DIM))
	for id in _offers(level):
		var d: Dictionary = G.batas[id]
		var hb := HBoxContainer.new()
		var ic := TextureRect.new()
		ic.texture = G.icon_for("b", id)
		ic.custom_minimum_size = Vector2(28, 28)
		ic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		ic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		hb.add_child(ic)
		var b := UI.button("%s — %s" % [d["name"], d["desc"]], func(): _take_bata(hud, level, id), 420)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		hb.add_child(b)
		vb.add_child(hb)
	var cost := reroll_cost(level)
	var rb := UI.button("Другие баты — %d ₸" % cost, func():
		if int(G.run["tenge"]) < cost:
			Snd.play("ui_error")
			return
		G.run["tenge"] = int(G.run["tenge"]) - cost
		G.run["bata_rerolls"] = int(G.run.get("bata_rerolls", 0)) + 1
		_bata(hud, level), 460)
	rb.disabled = int(G.run["tenge"]) < cost
	vb.add_child(rb)
	vb.add_child(UI.button("Назад", func(): open(hud, level), 460))
	UI.focus_first(vb)

static func _take_bata(hud: Hud, level: Level, id: String) -> void:
	var cur: Array = G.run["batas"]
	if cur.size() < 3:
		cur.append(id)
		_bata_done(hud, level, id)
		return
	var vb := hud._open("Заменить бату", 420)
	for old in cur:
		vb.add_child(UI.button("Заменить: %s" % G.batas[old]["name"], func():
			cur.erase(old)
			cur.append(id)
			_bata_done(hud, level, id), 400))
	vb.add_child(UI.button("Назад", func(): _bata(hud, level), 400))
	UI.focus_first(vb)

static func _bata_done(hud: Hud, level: Level, id: String) -> void:
	G.run["bata_pending"] = false
	Snd.play("level_up")
	level.fx.burst(level.player.center(), 30, G.COLOR_GOLD, 140, 0.9, -30, 1.0, 0.4)
	G.save_run()
	open(hud, level)

# ------------------------------------------------------------------ улучшения
static func _upgrades(hud: Hud, level: Level) -> void:
	var vb := hud._open("Улучшения (навсегда)", 480)
	vb.add_child(UI.label("Нұр: %d" % int(G.run["nur"]), G.COLOR_NUR))
	for u in UPGRADES:
		var k: String = u[0]
		var lvl := int(G.meta["upgrades"].get(k, 0))
		var prices: Array = u[2]
		var txt: String = u[1]
		if lvl >= prices.size():
			var b0 := UI.button("%s — максимум (%d)" % [txt, lvl], func(): pass, 460)
			b0.disabled = true
			vb.add_child(b0)
			continue
		var price: int = prices[lvl]
		var b := UI.button("%s  [%d/%d] — %d нұр" % [txt, lvl, prices.size(), price], func():
			if int(G.run["nur"]) < price:
				Snd.play("ui_error")
				return
			G.run["nur"] = int(G.run["nur"]) - price
			G.meta["upgrades"][k] = lvl + 1
			if k == "flask": G.run["flask"] = int(G.run["flask"]) + 1
			G.save_meta()
			G.save_run()
			Snd.play("shop_buy")
			_upgrades(hud, level), 460)
		b.disabled = int(G.run["nur"]) < price
		vb.add_child(b)
	vb.add_child(UI.button("Назад", func(): open(hud, level), 460))
	UI.focus_first(vb)

static func _blueprints(hud: Hud, level: Level) -> void:
	var vb := hud._open("Өрнек — чертежи", 480)
	vb.add_child(UI.label("Нұр: %d" % int(G.run["nur"]), G.COLOR_NUR))
	var bp: Array = G.meta.get("blueprints", [])
	for id in bp.duplicate():
		var d: Dictionary = G.weapons[id] if G.weapons.has(id) else G.skills[id]
		var price := int(d.get("unlock", 50))
		var b := UI.button("%s — %d нұр" % [d["name"], price], func():
			if int(G.run["nur"]) < price:
				Snd.play("ui_error")
				return
			G.run["nur"] = int(G.run["nur"]) - price
			bp.erase(id)
			G.meta["unlocked"].append(id)
			G.save_meta()
			G.save_run()
			Snd.play("level_up")
			_blueprints(hud, level), 460)
		b.disabled = int(G.run["nur"]) < price
		vb.add_child(b)
	vb.add_child(UI.button("Назад", func(): open(hud, level), 460))
	UI.focus_first(vb)
