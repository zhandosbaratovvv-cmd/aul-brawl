extends Node
## Автопроигрыватель для тестов и скриншотов.
## godot --path . -- --scene=level --kind=biome --biome=0 --seed=5 --frames=600 --shot=/tmp/x --every=120 --bot=explore
## Бот: бежит к выходу (BFS по клеткам), прыгает, атакует ближайших врагов, лечится.

var args := {}
var frame := 0
var frames := 600
var shot := ""
var every := 0
var bot := ""
var level: Level = null
var path: Array = []
var path_i := 0
var stuck_t := 0.0
var last_pos := Vector2.ZERO
var repath_t := 0.0
var stats := {"kills0": 0, "deaths": 0}
var goal := Vector2.ZERO
var best_i := 0
var idle_prog := 0.0
var teleports := 0
var camp_t := 0.0
var camp_boss_tp := false
var camp_exit_t := 0.0

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--") and "=" in a:
			var kv := a.substr(2).split("=", true, 1)
			args[kv[0]] = kv[1]
	frames = int(args.get("frames", "600"))
	shot = args.get("shot", "")
	every = int(args.get("every", "0"))
	bot = args.get("bot", "")
	var scene: String = args.get("scene", "level")
	if args.has("settings_touch"): G.settings["force_touch"] = true
	G.settings["vibration"] = false
	match scene:
		"level":
			G.new_run(false, int(args.get("zhuldyz", "0")))
			G.run["seed"] = int(args.get("seed", "7"))
			G.run["biome"] = int(args.get("biome", "0"))
			# снаряжение «как к этому биому»: тир предметов и тұмары по прогрессии
			var bn := int(G.run["biome"])
			if args.get("gear", "auto") == "auto" and bn > 0:
				G.run["stats"] = {"k": 2 * bn, "a": bn, "t": bn}
				G.run["weapons"][0] = G.make_item("ata_qylyshy", bn + 1, 2)
				G.run["weapons"][1] = G.make_item("sadaq", bn + 1, 1)
				G.run["skills"][0] = G.make_item("asyq", bn + 1, 1)
				G.run["skills"][1] = G.make_item("berkut", bn + 1, 1)
			if args.get("runes", "") == "all":
				G.meta["runes"] = G.RUNE_IDS.duplicate()
			if args.has("weapons"):
				var w: PackedStringArray = (args["weapons"] as String).split(",")
				G.run["weapons"][0] = G.make_item(w[0], 1, 0)
				if w.size() > 1: G.run["weapons"][1] = G.make_item(w[1], 1, 0)
			if args.has("skills"):
				var s: PackedStringArray = (args["skills"] as String).split(",")
				G.run["skills"][0] = G.make_item(s[0], 1, 0)
				if s.size() > 1: G.run["skills"][1] = G.make_item(s[1], 1, 0)
			G.goto("level", {"kind": args.get("kind", "biome")})
		"cutscene":
			G.goto("cutscene", {"scene": args.get("cs", "intro"), "then": "title"})
		"summary":
			G.new_run()
			G.goto("summary", {"won": false})
		"font":
			var fc: Control = load("res://tests/font_check.gd").new()
			get_tree().root.call_deferred("add_child", fc)
		"content":
			var ct: Node = load("res://tests/content_test.gd").new()
			add_child(ct)
			frames = 10000000
		"systems":
			var st: Node = load("res://tests/systems_test.gd").new()
			add_child(st)
			frames = 1000000
		"rig":
			G.new_run()
			var gal: Node = load("res://tests/rig_gallery.gd").new()
			get_tree().root.call_deferred("add_child", gal)
		_:
			G.goto(scene)

var last_scene: Node = null

func _physics_process(dt: float) -> void:
	frame += 1
	if G.current_scene != last_scene:
		last_scene = G.current_scene
		if last_scene:
			var info := ""
			if last_scene is Level: info = "kind=%s biome=%d" % [(last_scene as Level).kind, int(G.run.get("biome", -1))]
			print("SCENE F%d %s %s" % [frame, last_scene.get_script().resource_path.get_file(), info])
	# --ui=pause|settings|map|<вид объекта>: открыть окно в уровне для скриншота
	if frame == 30 and args.has("ui") and level and is_instance_valid(level):
		match str(args["ui"]):
			"pause": level.hud.open_pause()
			"settings": level.hud.open_settings()
			"map": level.hud.toggle_map()
			"legend":
				# окно легендарного предмета (три аффикса) — проверка вёрстки
				var o := level.add_obj(Obj.make("item_drop", {"item": G.make_item("batyr_qylyshy", 4, 3)}), level.player.position + Vector2(20, 0))
				level.hud.item_popup(o)
			_:
				for o in level.objs:
					if o.kind == str(args["ui"]):
						level.player.position = o.position + Vector2(-20, 0)
						o.interact(level.player)
						break
	# --open=settings|bestiary|costumes|daily: открыть окно титульного экрана для скриншота
	if frame == 20 and args.has("open") and G.current_scene and G.current_scene.has_method("_" + str(args["open"])):
		G.current_scene.call("_" + str(args["open"]))
	if not (G.current_scene is Level) and frame % 90 == 0 and bot != "":
		# пролистываем сцены/меню
		var ev := InputEventAction.new()
		ev.action = "ui_accept"
		ev.pressed = true
		Input.parse_input_event(ev)
	if G.current_scene is Level and G.current_scene != level:
		# новый уровень (в том числе после перехода между биомами в режиме --bot=campaign)
		var first := level == null
		level = G.current_scene
		path = []
		path_i = 0
		best_i = 0
		idle_prog = 0.0
		repath_t = 0.0
		camp_t = 0.0
		camp_boss_tp = false
		camp_exit_t = 0.0
		tour.clear()
		if args.has("killlog"):
			level.enemy_killed.connect(func(e): print("KILL f=%d id=%s elite=%s pos=%s" % [frame, e.id, str(e.elite), str(e.position)]))
		if args.has("boss") and first:
			_teleport_boss()
	if level and is_instance_valid(level) and bot != "":
		_bot(dt)
	# --god=1: героиня не умирает (проверка всех фаз боссов без «смерти бота»)
	if args.has("god") and level and is_instance_valid(level) and level.player and not level.player.dead:
		level.player.hp = level.player.max_hp
	if args.has("perf") and frame % 300 == 0 and level and is_instance_valid(level):
		print("PERF F%d fps=%.0f proc_ms=%.2f phys_ms=%.2f nodes=%d objs=%d draw=%d enemies=%d projs=%d" % [frame,
			Performance.get_monitor(Performance.TIME_FPS), Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0,
			Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0, Performance.get_monitor(Performance.OBJECT_NODE_COUNT),
			Performance.get_monitor(Performance.OBJECT_COUNT), Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
			level.enemies.size(), level.projs.size() if "projs" in level else -1])

	if frame == 5 and args.has("noenemies") and level and is_instance_valid(level):
		for e in level.enemies: e.removed = true
	if frame == 5 and args.has("nohud") and level and is_instance_valid(level):
		level.hud.visible = false
		level.touch.visible = false
	if frame == 5 and args.has("noobjs") and level and is_instance_valid(level):
		for o in level.objs:
			if o.kind != "exit": o.removed = true
	if args.has("perf") and frame % 300 == 0:
		print("PERF2 res=%d orphans=%d objs=%d nodes=%d" % [Performance.get_monitor(Performance.OBJECT_RESOURCE_COUNT),
			Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT), Performance.get_monitor(Performance.OBJECT_COUNT),
			Performance.get_monitor(Performance.OBJECT_NODE_COUNT)])
	# --cs_step=N: листать сцену — текст целиком перед снимком, следующий кадр сразу после
	if args.has("cs_step") and G.current_scene != null and is_instance_valid(G.current_scene) \
			and G.current_scene.has_method("_next"):
		var n := int(args["cs_step"])
		if frame % n == n - 5: G.current_scene.set("shown", 99999.0)
		if frame % n == 1 and frame > 1: G.current_scene.call("_next")
	if shot != "" and every > 0 and frame % every == 0:
		_shot("%s_%05d.png" % [shot, frame])
	if frame >= frames:
		if shot != "" and every == 0:
			_shot(shot + ".png")
		if level and is_instance_valid(level):
			print("AUTOPLAY_END kills=%d hp=%.0f room=%d time=%.1f enemies=%d" % [int(G.run.get("kills", 0)), level.player.hp, level.cur_room, level.level_time, level.enemies.size()])
		get_tree().quit()

func _shot(p: String) -> void:
	var img := get_viewport().get_texture().get_image()
	img.save_png(p)

func _teleport_boss() -> void:
	for o in level.objs:
		if o.kind == "boss_spawn":
			level.player.position = o.position + Vector2(-160, 0)
			return

# ------------------------------------------------------------------ бот
func _release() -> void:
	for a in ["left", "right", "up", "down", "jump", "atk1", "atk2", "roll", "sk1", "sk2", "heal", "interact"]:
		Input.action_release(a)

var tour: Array = []
var tour_i := 0
var tour_t := 0.0

func _bot(dt: float) -> void:
	var p := level.player
	if p.dead:
		_release()
		return
	_release()
	if level.hud.modal_open():
		if frame % 30 == 0:
			var btns: Array = []
			_find_buttons(level.hud.modal_root, btns)
			var names: Array = []
			for b in btns: names.append((b as Button).text)
			print("MODAL ", level.hud.modal_title(), " ", names)
			if btns.size() > 0 and frame % 60 == 0:
				var b: Button = btns[(frame / 60) % btns.size()]
				print("  press ", b.text)
				b.pressed.emit()
			else:
				level.hud.close_modal()
		return
	if frame == 1200 and args.has("dbg_tiles"):
		var cx := int(p.position.x / 16)
		var cy := int((p.position.y - 1) / 16)
		print("DBG player tile ", cx, ",", cy, " path0..5=", path.slice(0, 6))
		for yy in range(cy - 8, cy + 2):
			var row := ""
			for xx in range(cx - 6, cx + 7):
				var t2: int = level.tile(xx, yy)
				var ch := "?"
				match t2:
					LevelGen.T_EMPTY: ch = "."
					LevelGen.T_SOLID: ch = "#"
					LevelGen.T_LADDER: ch = "H"
					LevelGen.T_PLAT: ch = "-"
					LevelGen.T_VINE: ch = "V"
					_: ch = str(t2)
				if xx == cx and yy == cy: ch = "@"
				row += ch
			print("DBG ", yy, " ", row)
	if frame % 600 == 0 and args.has("dbg_enemy"):
		var ne := level.nearest_enemy(p.center(), 90.0, true)
		if ne: print("DBG_NE id=%s hp=%.0f/%.0f est=%d pos=%s inv=%s elite=%s" % [ne.id, ne.hp, ne.max_hp, ne.estate, str(ne.position), str(ne.get("invuln")), str(ne.elite)])
	if frame % 120 == 0:
		print("F%d pos=(%d,%d) st=%d hp=%.0f room=%d kills=%d path=%d/%d" % [frame, p.position.x, p.position.y, p.state, p.hp, level.cur_room, int(G.run.get("kills", 0)), path_i, path.size()])
	if bot == "tour":
		_tour(dt)
		return
	if bot == "fight":
		_fight(dt)
		return
	if bot == "campaign":
		# сквозной прогон: исследуем уровень, у стража — бой; навигация бота несовершенна, поэтому
		# через 60 с в биоме переносим героиню к стражу, после победы (или в «связке») — к выходу
		camp_t += dt
		if level.boss and is_instance_valid(level.boss) and not level.boss.dead:
			_fight(dt)
			return
		var lim := 60.0 if level.kind == "biome" else 20.0
		if camp_t > lim:
			if level.kind == "biome" and level.boss_room >= 0 and not level.boss_done:
				if not camp_boss_tp:
					camp_boss_tp = true
					_teleport_boss()
					print("CAMPAIGN -> boss, biome=%d" % int(G.run.get("biome", -1)))
			elif camp_exit_t <= 0.0:
				camp_exit_t = 4.0
				for o in level.objs:
					if is_instance_valid(o) and o.kind == "exit":
						p.position = o.position + Vector2(-6, 0)
						p.vel = Vector2.ZERO
						p.state = Player.S_NORMAL
						print("CAMPAIGN -> exit, kind=%s biome=%d" % [level.kind, int(G.run.get("biome", -1))])
						o.interact(p)
						break
			camp_exit_t -= dt
	repath_t -= dt
	if repath_t <= 0.0 or path.is_empty():
		repath_t = 2.0
		_make_path()
	var e := level.nearest_enemy(p.center(), 70.0, true)
	if e and abs(e.center().y - p.center().y) < 30:
		var dir: float = sign(e.position.x - p.position.x)
		if frame % 10 < 6:
			Input.action_press("right" if dir > 0 else "left")
		if frame % 8 == 0: Input.action_press("atk1")
		if frame % 97 == 0: Input.action_press("sk1")
		if frame % 53 == 0 and e.estate == Enemy.E_WIND: Input.action_press("roll")
		if p.hp < p.max_hp * 0.4 and frame % 30 == 0: Input.action_press("heal")
		return
	if path.is_empty(): return
	# следуем по пути из клеток
	while path_i < path.size() - 1 and Vector2(path[path_i]).distance_to(p.position / 16.0) < 0.8:
		path_i += 1
	var tgt: Vector2 = Vector2(path[min(path_i, path.size() - 1)]) * 16.0 + Vector2(8, 16)
	var d := tgt - p.position
	if abs(d.x) > 3.0:
		Input.action_press("right" if d.x > 0 else "left")
	if d.y < -10.0:
		var ptx := int(p.position.x / 16)
		var lad_col := -999
		for dx in [0, -1, 1]:
			for yy in [p.position.y - 2.0, p.position.y - 8.0, p.position.y - p.hh * 0.5, p.position.y - p.hh]:
				var tt: int = level.tile(ptx + dx, int(yy / 16))
				if (tt == LevelGen.T_LADDER or tt == LevelGen.T_VINE) and lad_col == -999: lad_col = ptx + dx
		if p.state == Player.S_LADDER or lad_col == ptx:
			Input.action_press("up")
		elif lad_col != -999 and p.on_floor:
			# лестница в соседней колонке — встаём на неё
			Input.action_release("left")
			Input.action_release("right")
			Input.action_press("right" if lad_col * 16 + 8 > p.position.x else "left")
		elif p.on_floor or p.state == Player.S_HANG:
			Input.action_press("jump")
		elif p.vel.y < 0:
			Input.action_press("jump")
	elif d.y > 20.0:
		Input.action_press("down")
		if p.on_floor and frame % 20 == 0: Input.action_press("jump")
	if bot == "campaign":
		# сторож прогресса: если за 6 с бот не продвинулся по пути — переносим его вперёд по пути
		var rem := path.size() - path_i
		if rem < best_i or best_i <= 0:
			best_i = rem
			idle_prog = 0.0
		else:
			idle_prog += dt
		if idle_prog > 6.0 and path.size() > 0:
			idle_prog = 0.0
			# дальняя клетка пути, где можно стоять (под ней пол или платформа)
			var j: int = min(path_i + 6, path.size() - 1)
			for jj in range(min(path_i + 16, path.size() - 1), path_i, -1):
				var c: Vector2i = path[jj]
				var below: int = level.tile(c.x, c.y + 1)
				if level.is_solid(c.x, c.y + 1) or below == LevelGen.T_PLAT or below == LevelGen.T_LADDER:
					j = jj
					break
			p.position = Vector2(path[j]) * 16.0 + Vector2(8, 15)
			p.vel = Vector2.ZERO
			p.state = Player.S_NORMAL
			path_i = j
			best_i = path.size() - j
			teleports += 1
			print("CAMPAIGN teleport #%d room=%d" % [teleports, level.cur_room])
	if p.position.distance_to(last_pos) < 1.0:
		stuck_t += dt
		if stuck_t > 0.6:
			Input.action_press("jump")
			if stuck_t > 2.5:
				stuck_t = 0.0
				path_i = min(path_i + 1, path.size() - 1)
	else:
		stuck_t = 0.0
	last_pos = p.position
	if frame % 120 == 0:
		Input.action_press("interact")

func _tour(dt: float) -> void:
	var p := level.player
	if tour.is_empty():
		for o in level.objs:
			if is_instance_valid(o): tour.append(o)
		for e in level.enemies:
			if is_instance_valid(e): tour.append(e)
		print("TOUR targets=", tour.size())
	tour_t -= dt
	if tour_t <= 0.0:
		tour_t = 2.5
		while tour_i < tour.size() and not is_instance_valid(tour[tour_i]):
			tour_i += 1
		if tour_i >= tour.size():
			tour_i = 0
			tour.clear()
			return
		var t: Node2D = tour[tour_i]
		tour_i += 1
		var k: String = str(t.get("kind")) if t.get("kind") != null else str(t.get("eid"))
		print("TOUR -> ", k, " at ", t.position)
		p.position = t.position + Vector2(-20, 0)
		p.vel = Vector2.ZERO
	# действия
	var e := level.nearest_enemy(p.center(), 90.0, false)
	if e:
		Input.action_press("right" if e.position.x > p.position.x else "left")
		match (frame / 20) % 6:
			0, 1, 2: Input.action_press("atk1")
			3: Input.action_press("atk2")
			4: Input.action_press("sk1")
			5: Input.action_press("sk2")
	else:
		if frame % 40 == 0: Input.action_press("interact")
		if frame % 90 == 45: Input.action_press("heal")
		if frame % 70 == 10: Input.action_press("roll")

var boss_reported := false
var boss_t0 := -1

func _fight(dt: float) -> void:
	var p := level.player
	# победа над стражем — одной строкой со временем боя (дальше бот добивает обычных врагов рядом)
	if level.boss and is_instance_valid(level.boss) and boss_t0 < 0: boss_t0 = frame
	if level.boss_done and not boss_reported:
		boss_reported = true
		print("FIGHT boss_done=true frame=%d fight_s=%.1f" % [frame, float(frame - max(boss_t0, 0)) / 60.0])
	var e: Enemy = level.boss if level.boss and is_instance_valid(level.boss) and not level.boss.dead else level.nearest_enemy(p.center(), 2000.0, false)
	if e == null:
		if frame % 60 == 0: print("FIGHT no enemies; boss_done=", level.boss_done)
		return
	if frame % 60 == 0 and e is Boss:
		print("FIGHT boss hp=%.0f/%.0f phase=%d move=%s pstate=%d php=%.0f bpos=(%.0f,%.0f) ppos=(%.0f,%.0f)" % [e.hp, e.max_hp, (e as Boss).phase, str((e as Boss).move), p.state, p.hp, e.position.x, e.position.y, p.position.x, p.position.y])
	var dx := e.position.x - p.position.x
	var dist: float = abs(dx)
	if e.estate == Enemy.E_WIND and dist < 120 and frame % 4 == 0:
		Input.action_press("roll")
		Input.action_press("right" if dx < 0 else "left")
		return
	if dist > 36:
		Input.action_press("right" if dx > 0 else "left")
	elif frame % 3 == 0:
		Input.action_press("right" if dx > 0 else "left")
	if e.position.y < p.position.y - 40 and p.on_floor and frame % 30 == 0:
		Input.action_press("jump")
	if dist < 60:
		if frame % 6 == 0: Input.action_press("atk1")
	elif dist < 200 and frame % 50 == 0:
		Input.action_press("atk2")
	if frame % 211 == 0: Input.action_press("sk1")
	if frame % 307 == 0: Input.action_press("sk2")
	if p.hp < p.max_hp * 0.45 and frame % 40 == 0: Input.action_press("heal")

func _find_buttons(n: Node, out: Array) -> void:
	if n == null: return
	if n is Button and not (n as Button).disabled: out.append(n)
	for c in n.get_children(): _find_buttons(c, out)

func _make_path() -> void:
	var p := level.player
	goal = level.L["exit"]
	if args.has("goal"):
		var g := (args["goal"] as String).split(",")
		goal = Vector2(float(g[0]), float(g[1]))
	var start := Vector2i(int(p.position.x / 16), int((p.position.y - 1) / 16))
	var target := Vector2i(int(goal.x / 16), int((goal.y - 1) / 16))
	var W := level.W
	var H := level.H
	var prev := {}
	var q := [start]
	prev[start] = start
	var found := false
	var qi := 0
	while qi < q.size():
		var c: Vector2i = q[qi]
		qi += 1
		if c == target:
			found = true
			break
		for dd in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, -1), Vector2i(0, 1)]:
			var n: Vector2i = c + dd
			if n.x < 0 or n.y < 0 or n.x >= W or n.y >= H: continue
			if prev.has(n): continue
			if level.is_solid(n.x, n.y) and level.tile(n.x, n.y) != LevelGen.T_BREAK: continue
			prev[n] = c
			q.append(n)
	path = []
	path_i = 0
	if not found: return
	var c2: Vector2i = target
	while c2 != start:
		path.push_front(c2)
		c2 = prev[c2]
