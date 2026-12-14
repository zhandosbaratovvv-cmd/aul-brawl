class_name Usta
extends RefCounted
## Ұста — кузнец на Тоқтау: перековка аффиксов и улучшение уровня предметов за теңге.

static func open(hud: Hud, level: Level) -> void:
	var vb := hud._open("Ұста — кузнец", 500)
	vb.add_child(UI.wrap_label("«Темір қызғанда соқ — куй железо, пока горячо!»", 480, UI.DIM))
	vb.add_child(UI.label("Теңге: %d" % int(G.run["tenge"]), G.COLOR_GOLD))
	var tier := level.bi + 1
	for key in ["weapons", "skills"]:
		for i in 2:
			var it = G.run[key][i]
			if it == null: continue
			var hb := HBoxContainer.new()
			var l := UI.label(G.item_name(it) + " (ур. %d)" % int(it["tier"]))
			l.custom_minimum_size = Vector2(170, 0)
			hb.add_child(l)
			var rc := 60 * int(it["tier"])
			var b := UI.button("Перековать %d ₸" % rc, func():
				if int(G.run["tenge"]) < rc:
					Snd.play("ui_error")
					return
				G.run["tenge"] = int(G.run["tenge"]) - rc
				var r := RandomNumberGenerator.new()
				r.randomize()
				var n := G.make_item(it["id"], int(it["tier"]), int(it["q"]), r)
				G.run[key][i] = n
				Snd.play("shop_buy")
				open(hud, level), 140)
			b.disabled = int(G.run["tenge"]) < rc
			hb.add_child(b)
			if int(it["tier"]) < tier:
				var uc := 110 * tier
				var b2 := UI.button("До ур. %d: %d ₸" % [tier, uc], func():
					if int(G.run["tenge"]) < uc:
						Snd.play("ui_error")
						return
					G.run["tenge"] = int(G.run["tenge"]) - uc
					it["tier"] = tier
					Snd.play("level_up")
					open(hud, level), 150)
				b2.disabled = int(G.run["tenge"]) < uc
				hb.add_child(b2)
			vb.add_child(hb)
	vb.add_child(UI.button("Закрыть", hud.close_modal, 480))
	UI.focus_first(vb)
