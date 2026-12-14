extends Node
## Тест систем забега и мета-прогрессии (этап 2): сохранение и продолжение, магазин, ұста,
## Қыдыр ата (бата, улучшения, өрнек), сандық, тұмар, проклятие, смерть и банк теңге.
## Запуск: godot --headless --path . -- --scene=systems
## Печатает SYS_OK/SYS_FAIL на каждую проверку и SYS_DONE ok=N fail=M в конце.

var oks := 0
var fails := 0

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_run.call_deferred()

func ok(name: String, cond: bool, info := "") -> void:
	if cond:
		oks += 1
		print("SYS_OK ", name)
	else:
		fails += 1
		print("SYS_FAIL ", name, " ", info)

func frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame

func lv() -> Level:
	return G.current_scene as Level

func _buttons(n: Node, out: Array) -> void:
	if n is Button: out.append(n)
	for c in n.get_children(): _buttons(c, out)

## Нажимает первую видимую кнопку окна, текст которой начинается с prefix (или содержит
## подстроку sub). Кнопки старого окна, ожидающие удаления, пропускаются.
func press(prefix: String, sub := "") -> bool:
	var l := lv()
	if l == null: return false
	var bs: Array = []
	_buttons(l.hud, bs)
	for b in bs:
		var bb: Button = b
		if bb.is_queued_for_deletion() or not bb.is_visible_in_tree() or bb.disabled: continue
		var anc: Node = bb
		var dying := false
		while anc != null:
			if anc.is_queued_for_deletion(): dying = true
			anc = anc.get_parent()
		if dying: continue
		if (sub == "" and bb.text.begins_with(prefix)) or (sub != "" and sub in bb.text):
			bb.pressed.emit()
			return true
	return false

func _goto_level(kind: String) -> void:
	G.goto("level", {"kind": kind})
	await frames(20)

func _run() -> void:
	var meta_backup: Dictionary = G.meta.duplicate(true)
	# ---------------------------------------------------------------- мета
	G.meta["kills"] = 4242
	G.save_meta()
	G.meta["kills"] = 0
	G.load_meta()
	ok("meta_roundtrip", int(G.meta["kills"]) == 4242)
	G.meta["upgrades"] = {"flask": 0, "usta": 0, "keep": 0, "start_choice": 0, "reroll": 0}
	# ---------------------------------------------------------------- юрта и сандық
	G.clear_run_save()
	G.new_run()
	await _goto_level("hub")
	ok("hub_loaded", lv() != null and lv().kind == "hub")
	ok("hub_saved", FileAccess.file_exists(G.SAVE_RUN))
	var sandyq: Obj = null
	for o in lv().objs:
		if o.kind == "sandyq": sandyq = o
	ok("sandyq_exists", sandyq != null)
	if sandyq:
		sandyq.interact(lv().player)
		ok("sandyq_locked", lv().hud.modal_title() == "Әженің сандығы" and not press("→"), lv().hud.modal_title())
		lv().hud.close_modal()
		G.meta["upgrades"]["start_choice"] = 1
		var w0: String = G.run["weapons"][0]["id"]
		sandyq.interact(lv().player)
		var pressed := press("", "→ слот 1")
		ok("sandyq_pick", pressed and G.run["weapons"][0]["id"] != w0 and G.run.get("start_pick_w0", false), "w0=%s now=%s" % [w0, G.run["weapons"][0]["id"]])
		lv().hud.close_modal()
		G.meta["upgrades"]["start_choice"] = 0
	# ---------------------------------------------------------------- вход в биом, сворачивание
	G.run["seed"] = 1234
	G.run["biome"] = 0
	await _goto_level("biome")
	ok("biome_loaded", lv() != null and lv().kind == "biome")
	var saved0 = JSON.parse_string(FileAccess.get_file_as_string(G.SAVE_RUN))
	ok("save_at_entrance", saved0 is Dictionary and saved0["phase"] == "biome" and int(saved0["seed"]) == 1234)
	var entr_tenge := int(G.run["tenge"])
	G.run["tenge"] = entr_tenge + 500
	G._system_pause()
	await frames(2)
	ok("pause_on_minimize", get_tree().paused)
	var saved = JSON.parse_string(FileAccess.get_file_as_string(G.SAVE_RUN))
	ok("minimize_keeps_entrance_state", saved is Dictionary and int(saved["tenge"]) == entr_tenge, str(saved["tenge"]) if saved is Dictionary else "?")
	get_tree().paused = false
	lv().hud.close_modal()
	# продолжение с титульного экрана
	G.run = {}
	G.goto("title")
	await frames(5)
	ok("title_has_continue", G.current_scene != null and G.current_scene.has_method("_continue"))
	G.current_scene._continue()
	await frames(20)
	ok("continue_restores_run", lv() != null and lv().kind == "biome" and int(G.run["seed"]) == 1234 and int(G.run["tenge"]) == entr_tenge)
	# ---------------------------------------------------------------- Таң есігі
	var td: Obj = null
	for o in lv().objs:
		if o.kind == "tandoor": td = o
	ok("tan_door_exists", td != null)
	if td:
		ok("tan_door_open_early", td.data["open"])
		var keep_pos: Vector2 = lv().player.position
		var keep_time := float(G.run["time"])
		G.run["time"] = float(td.data["limit"]) + 1.0
		await frames(3)
		ok("tan_door_closes_live", not td.data["open"] and td.barrier_cells.size() > 0)
		G.run["time"] = keep_time
		lv().player.position = keep_pos
	# ---------------------------------------------------------------- магазин
	var l := lv()
	var p := l.player
	var item := G.make_item("nayza", 1, 0)
	var so := Obj.make("shop_item", {"item": item, "price": 100})
	l.add_obj(so, p.position + Vector2(24, 0))
	await frames(2)
	G.run["tenge"] = 50
	so.interact(p)
	ok("shop_not_enough", int(G.run["tenge"]) == 50 and not so.removed)
	G.run["tenge"] = 150
	so.interact(p)
	await frames(2)
	ok("shop_buy", int(G.run["tenge"]) == 50 and so.removed)
	ok("shop_item_popup", l.hud.modal_title().begins_with(G.item_name(item)), l.hud.modal_title())
	ok("equip_slot1", press("→ В слот 1") and G.run["weapons"][0]["id"] == "nayza")
	var old_drop := false
	for o in l.objs:
		if o.kind == "item_drop" and not o.removed: old_drop = true
	ok("old_weapon_dropped", old_drop)
	# ---------------------------------------------------------------- тұмар
	var hp0 := G.max_hp()
	var tm := Obj.make("tumar", {})
	l.add_obj(tm, p.position)
	await frames(1)
	tm._take_tumar(p, "t")
	ok("tumar_t", int(G.run["stats"]["t"]) == 1 and G.max_hp() > hp0 and is_equal_approx(p.max_hp, G.max_hp()))
	# ---------------------------------------------------------------- проклятие
	var cu := Obj.make("cursed", {"tier": 1})
	l.add_obj(cu, p.position + Vector2(40, 0))
	await frames(1)
	cu._open_cursed(p)
	ok("curse_set", int(G.run["curse"]) == 10)
	var kills0 := int(G.run["curse"])
	# убийство врага снимает 1 заряд проклятия
	var e: Node = null
	for en in l.enemies:
		if is_instance_valid(en) and not en.dead:
			e = en
			break
	if e:
		e.take_hit(99999.0, false, Vector2.ZERO, {})
		await frames(3)
		ok("curse_kill_decrements", int(G.run["curse"]) == kills0 - 1, "curse=%d" % int(G.run["curse"]))
	G.run["curse"] = 0
	# ---------------------------------------------------------------- стоянка: ұста и Қыдыр ата
	G.run["biome"] = 2
	G.run["bata_pending"] = true
	await _goto_level("passage")
	l = lv()
	ok("passage_loaded", l != null and l.kind == "passage")
	G.run["weapons"][0] = G.make_item("ata_qylyshy", 1, 1)
	G.run["tenge"] = 5000
	Usta.open(l.hud, l)
	var aff0: Array = G.run["weapons"][0]["affixes"] if G.run["weapons"][0].has("affixes") else []
	ok("usta_reforge", press("Перековать") and int(G.run["tenge"]) == 5000 - 60)
	ok("usta_upgrade", press("До ур. 3") and int(G.run["weapons"][0]["tier"]) == 3 and int(G.run["tenge"]) == 5000 - 60 - 330, "tenge=%d tier=%d" % [int(G.run["tenge"]), int(G.run["weapons"][0]["tier"])])
	l.hud.close_modal()
	Kydyr.open(l.hud, l)
	ok("kydyr_bata_menu", press("Бата"))
	var nb := (G.run["batas"] as Array).size()
	var offers := Kydyr._offers(l)
	ok("kydyr_offers3", offers.size() == 3)
	var first_bata: String = G.batas[offers[0]]["name"]
	ok("kydyr_take_bata", press(first_bata) and (G.run["batas"] as Array).size() == nb + 1 and not G.run.get("bata_pending", true))
	G.run["nur"] = 1000
	ok("kydyr_upgrades_menu", press("Улучшения за нұр"))
	var fl0 := int(G.run["flask"])
	ok("kydyr_buy_flask", press("Әженің шайы") and int(G.meta["upgrades"]["flask"]) == 1 and int(G.run["nur"]) == 920 and int(G.run["flask"]) == fl0 + 1)
	var meta_disk = JSON.parse_string(FileAccess.get_file_as_string(G.SAVE_META))
	ok("upgrade_saved_to_disk", meta_disk is Dictionary and int(meta_disk["upgrades"]["flask"]) == 1)
	l.hud.close_modal()
	# өрнек: чертёж открывает предмет
	var locked_id := ""
	for id in G.weapons:
		if not G.is_unlocked(id):
			locked_id = id
			break
	if locked_id != "":
		G.meta["blueprints"] = [locked_id]
		G.run["nur"] = 5000
		Kydyr.open(l.hud, l)
		ok("blueprint_menu", press("Өрнек"))
		ok("blueprint_unlock", press(G.weapons[locked_id]["name"]) and G.is_unlocked(locked_id))
		l.hud.close_modal()
	# ---------------------------------------------------------------- смерть: банк теңге, нұр сгорает
	G.meta["upgrades"]["keep"] = 2
	G.run["tenge"] = 1000
	G.run["nur"] = 77
	var deaths0 := int(G.meta["deaths"])
	l.on_player_dead()
	await frames(3)
	ok("death_bank_tenge", int(G.meta["bank_tenge"]) == 200, str(G.meta["bank_tenge"]))
	ok("death_counted", int(G.meta["deaths"]) == deaths0 + 1)
	ok("death_clears_save", not FileAccess.file_exists(G.SAVE_RUN))
	G._system_pause()
	ok("ended_run_not_resaved", not FileAccess.file_exists(G.SAVE_RUN))
	G.new_run()
	ok("new_run_gets_bank", int(G.run["tenge"]) == 200 and int(G.run["nur"]) == 0 and int(G.meta["bank_tenge"]) == 0)
	# ---------------------------------------------------------------- этап 4: финал, Жұлдыз, костюмы, ежедневный
	await _stage4()
	# ---------------------------------------------------------------- итог
	G.meta = meta_backup
	G.save_meta()
	G.clear_run_save()
	print("SYS_DONE ok=%d fail=%d" % [oks, fails])
	get_tree().quit()

func _count_enemies(zh: int) -> int:
	G.run = {}
	G.new_run(false, zh)
	G.run["seed"] = 777
	G.run["biome"] = 1
	await _goto_level("biome")
	return lv().enemies.size()

func _stage4() -> void:
	# Жұлдыз: больше врагов, меньше лечения
	var n0: int = await _count_enemies(0)
	var fl0 := G.flask_max()
	var n5: int = await _count_enemies(5)
	var fl5 := G.flask_max()
	ok("zhuldyz_more_enemies", n5 > n0, "z0=%d z5=%d" % [n0, n5])
	ok("zhuldyz_less_flask", fl5 < fl0 or fl5 == 1, "z0=%d z5=%d" % [fl0, fl5])
	var e5: Enemy = null
	for e in lv().enemies:
		if is_instance_valid(e): e5 = e
	ok("zhuldyz_stronger_enemy", e5 != null and e5.max_hp > float(G.enemies[e5.id]["hp"]) * G.BIOME_HP[1] * 1.5, "hp=%.0f" % (e5.max_hp if e5 else -1.0))
	# костюм на героине
	G.meta["costumes"] = ["nauryz", "koktem"]
	G.meta["costume"] = "koktem"
	G.run = {}
	G.new_run()
	await _goto_level("hub")
	var rig: Node = lv().player.rig
	var has_mat := false
	for c in rig.get_children():
		if c is Sprite2D and (c as Sprite2D).material != null: has_mat = true
	if not has_mat:
		var all: Array = []
		_all_sprites(rig, all)
		for sp in all:
			if (sp as Sprite2D).material != null: has_mat = true
	ok("costume_applied", has_mat)
	G.meta["costume"] = "nauryz"
	# финал: победа над Жалмауыз → сцена финала → итоги
	var wins0 := int(G.meta["wins"])
	G.meta["zhuldyz_max"] = 0
	G.run["biome"] = 6
	G.run["seed"] = 99
	await _goto_level("biome")
	ok("saray_loaded", lv() != null and lv().biome_id == "saray")
	lv().boss_done = true
	lv().goto_next()
	await frames(5)
	ok("final_cutscene", G.current_scene != null and G.current_scene.get_script().resource_path.ends_with("cutscene.gd") and G.current_scene.params.get("scene", "") == "final")
	ok("win_counted", int(G.meta["wins"]) == wins0 + 1 and int(G.meta["zhuldyz_max"]) == 1)
	G.goto("summary", {"won": true})
	await frames(5)
	ok("costume_unlock_win", "aq_kiim" in G.meta["costumes"])
	# ежедневный путь: сид — дата, рекорд записывается
	G.run = {}
	G.new_run(true, 0)
	var d := Time.get_date_dict_from_system()
	ok("daily_seed", int(G.run["seed"]) == int(d["year"]) * 10000 + int(d["month"]) * 100 + int(d["day"]))
	G.run["biome"] = 2
	G.end_run(false, "test")
	ok("daily_record", G.meta["daily"].has(G.today_key()) and int(G.meta["daily"][G.today_key()]["best_biome"]) == 3)
	# бестиарий пополняется
	ok("bestiary_filled", (G.meta["bestiary"] as Dictionary).size() > 0)

func _all_sprites(n: Node, out: Array) -> void:
	if n is Sprite2D: out.append(n)
	for c in n.get_children(): _all_sprites(c, out)
