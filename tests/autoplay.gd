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
		_:
			G.goto(scene)

func _physics_process(dt: float) -> void:
	frame += 1
	if level == null and G.current_scene is Level:
		level = G.current_scene
		if args.has("boss"):
			_teleport_boss()
	if level and is_instance_valid(level) and bot != "":
		_bot(dt)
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

func _bot(dt: float) -> void:
	var p := level.player
	if p.dead:
		_release()
		return
	_release()
	if level.hud.modal_open():
		level.hud.close_modal()
		return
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
		if p.state == Player.S_LADDER or level.tile(int(p.position.x / 16), int((p.position.y - 8) / 16)) == LevelGen.T_LADDER:
			Input.action_press("up")
		elif p.on_floor or p.state == Player.S_HANG:
			Input.action_press("jump")
		elif p.vel.y < 0:
			Input.action_press("jump")
	elif d.y > 20.0:
		Input.action_press("down")
		if p.on_floor and frame % 20 == 0: Input.action_press("jump")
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
