extends Node
## Проверка всего контента в бою (версия 2): каждое оружие, навык, бата и каждый враг (обычный и
## элитный) на ровной арене юрты; героиня неуязвима. Перед каждым случаем печатается
## CONTENT_ITEM <вид>:<id> — tools/content_check.py относит ошибки скриптов к предметам.
## Запуск: godot --headless --path . --fixed-fps 60 -- --scene=content [--only=w|s|b|e|dps|gallery]
## Галерея спрайтов для проверки глазами: --only=gallery --gb=<биом 1..7> --shot=<префикс> --every=60
## (с окном: xvfb-run … --rendering-driver opengl3): враги биома в ряд — стоят, потом атакуют,
## затем элитные.
## Печатает CONTENT_OK/CONTENT_FAIL на каждую проверку и CONTENT_DONE ok=N fail=M в конце.

var oks := 0
var fails := 0
var only := ""
var floor_y := 0.0
var god := true

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--only="): only = a.substr(7)
	_run.call_deferred()

func ok(name: String, cond: bool, info := "") -> void:
	if cond:
		oks += 1
		print("CONTENT_OK ", name)
	else:
		fails += 1
		print("CONTENT_FAIL ", name, " ", info)

func physics(n: int) -> void:
	for i in n:
		await get_tree().physics_frame
		var l := lv()
		if god and l and is_instance_valid(l) and l.player and not l.player.dead:
			l.player.hp = l.player.max_hp

func lv() -> Level:
	return G.current_scene as Level

func tap(action: String, hold := 2) -> void:
	Input.action_press(action)
	await physics(hold)
	Input.action_release(action)

func _clear_enemies() -> void:
	var l := lv()
	for e in l.enemies:
		e.removed = true
	for pr in l.projs:
		pr.set("removed", true)
	for a in l.allies:
		if a.get("kind") != "kokzhal": a.set("removed", true)
	await physics(2)

func _reset_player() -> void:
	var l := lv()
	var p := l.player
	p.state = Player.S_NORMAL
	p.vel = Vector2.ZERO
	p.position = Vector2(float(l.W * 16) * 0.5 - 120.0, floor_y)
	p.facing = 1
	p.status.clear()
	p.cds = [0.0, 0.0]
	p.hp = p.max_hp
	for a in Player.ACTIONS: p.buf[a] = 0.0
	G.run["flask"] = G.flask_max()

func _dummy(id: String, dx: float, hp := 1000000.0, stun := true) -> Enemy:
	var l := lv()
	var e := l.add_enemy(id, l.player.position + Vector2(dx, -2.0))
	e.max_hp = hp
	e.hp = hp
	if stun: e.add_status("stun", 999.0)
	return e

func _run() -> void:
	var meta_backup: Dictionary = G.meta.duplicate(true)
	G.clear_run_save()
	G.new_run()
	G.run["biome"] = 0
	G.run["seed"] = 31
	G.settings["auto_aim"] = true
	G.goto("level", {"kind": "hub"})
	await physics(30)
	floor_y = lv().player.position.y
	if only == "" or only == "w": await _weapons()
	if only == "" or only == "s": await _skills()
	if only == "" or only == "b": await _batas()
	if only == "" or only == "e": await _enemies()
	if only == "" or only == "e" or only == "summon": await _summoners()
	if only == "dps": await _dps()
	if only == "dpsdbg": await _dps_dbg()
	if only == "gallery": await _gallery()
	G.meta = meta_backup
	G.save_meta()
	G.clear_run_save()
	print("CONTENT_DONE ok=%d fail=%d" % [oks, fails])
	get_tree().quit()

# ------------------------------------------------------------------ оружие
func _weapons() -> void:
	for wid in G.weapons.keys():
		print("CONTENT_ITEM w:", wid)
		await _clear_enemies()
		_reset_player()
		var p := lv().player
		var it := G.make_item(wid, 2, 1)
		G.run["weapons"][0] = it
		G.run["weapons"][1] = null
		p._refresh_weapon_sprite()
		var arch: String = G.item_data(it)["arch"]
		var melee := Combat.is_melee(arch)
		var near := melee or arch in ["shield", "ring", "drum"]
		var e := _dummy("qarpyq", 34.0 if near else 110.0)
		var hp0 := e.hp
		for k in 4:
			await tap("atk1")
			await physics(16)
		# долгое удержание: заряженный выстрел / щит
		await tap("atk1", 70)
		await physics(45)
		var dealt := hp0 - e.hp
		ok("weapon_" + wid, dealt > 0.0 or arch == "shield", "arch=%s dealt=%.1f state=%d" % [arch, dealt, p.state])
		if arch == "shield":
			# парирование: удар врага в момент поднятия щита
			var atk_e := _dummy("qarpyq", 20.0, 100.0, false)
			Input.action_press("atk1")
			await physics(3)
			p.take_damage(10.0, atk_e)
			await physics(3)
			Input.action_release("atk1")
			ok("shield_blocks_" + wid, p.hp >= p.max_hp * 0.5, "hp=%.0f" % p.hp)
	await _clear_enemies()

# ------------------------------------------------------------------ навыки
func _skills() -> void:
	for sid in G.skills.keys():
		print("CONTENT_ITEM s:", sid)
		await _clear_enemies()
		_reset_player()
		var p := lv().player
		G.run["weapons"][0] = G.make_item("ata_qylyshy", 2, 1)
		G.run["skills"][0] = G.make_item(sid, 2, 1)
		G.run["skills"][1] = null
		# ловушки и ближние навыки проверяем на враге вплотную, остальное — на 70 px
		var close: bool = sid in ["qaqpan", "uly_tiken", "oshaq", "bal", "dauyl", "baiterek", "qazan"]
		var e := _dummy("qarpyq", 22.0 if close else 70.0, 100000.0, false)
		e.add_status("root", 999.0)
		var hp0 := e.hp
		var st0: Array = e.status.keys()
		await tap("sk1")
		await physics(4)
		var used: bool = p.cds[0] > 0.0
		var buffed: bool = p.buffs.has(sid)
		var seen := {}
		for k in 30:
			await physics(5)
			for sname in e.status.keys():
				if not sname in st0: seen[sname] = true
		var dealt := hp0 - e.hp
		var effect := dealt > 0.0 or not seen.is_empty() or buffed
		ok("skill_" + sid, used and effect, "cd=%.2f dealt=%.1f status=%s" % [p.cds[0], dealt, str(seen.keys())])
		print("CONTENT_INFO skill ", sid, " dealt=%.1f status=%s" % [dealt, str(seen.keys())])
	await _clear_enemies()

# ------------------------------------------------------------------ баты
func _batas() -> void:
	for bid in G.batas.keys():
		print("CONTENT_ITEM b:", bid)
		await _clear_enemies()
		_reset_player()
		var p := lv().player
		G.run["batas"] = [bid]
		G.run["weapons"][0] = G.make_item("ata_qylyshy", 2, 1)
		G.run["weapons"][1] = G.make_item("sadaq", 2, 1)
		G.run["skills"][0] = G.make_item("asyq", 2, 1)
		p._refresh_weapon_sprite()
		# убийство (баты «за убийство»), получение урона, перекат, фляга, навык, лук
		var weak := _dummy("qarpyq", 34.0, 30.0)
		for k in 4:
			await tap("atk1")
			await physics(14)
		var attacker := _dummy("qarpyq", 24.0, 500.0, false)
		god = false
		p.hp = p.max_hp * 0.4
		p.take_damage(12.0, attacker)
		await physics(30)
		god = true
		await tap("atk1")
		await physics(14)
		await tap("roll")
		await physics(25)
		await tap("heal")
		await physics(70)
		await tap("sk1")
		await physics(30)
		await tap("atk2", 40)
		await physics(30)
		var gone := not is_instance_valid(weak) or weak.dead or weak.removed
		ok("bata_" + bid, gone, "weak hp=%.0f" % (weak.hp if is_instance_valid(weak) else -1.0))
	G.run["batas"] = []
	await _clear_enemies()

# ------------------------------------------------------------------ враги
func _enemies() -> void:
	for eid in G.enemies.keys():
		for elite in [false, true]:
			print("CONTENT_ITEM e:", eid, " elite=", elite)
			await _clear_enemies()
			_reset_player()
			var l := lv()
			var e := l.add_enemy(eid, l.player.position + Vector2(130.0, -4.0), elite)
			var why := ""
			for k in (240 if not elite else 150) / 10:
				await physics(10)
				if not is_instance_valid(e) or e.dead:
					why = "died at frame %d" % (k * 10)
					break
				if OS.get_cmdline_user_args().has("--trace"):
					print("TRACE %s pos=%s hp=%.0f state=%s" % [eid, str(e.position), e.hp, str(e.get("state"))])
			# камикадзе (exploder) взрываются сами возле героини — это норма
			var boom: bool = str(G.enemies[eid].get("ai", "")) == "exploder"
			ok("enemy_lives_%s%s" % [eid, "_elite" if elite else ""], boom or (is_instance_valid(e) and not e.dead), why)
			if not is_instance_valid(e): continue
			# добиваем: несколько ударов (закопавшиеся/щитовые могут гасить часть)
			for k in 6:
				if not is_instance_valid(e) or e.dead: break
				e.take_hit(e.max_hp * 2.0 + 99999.0, false, Vector2.ZERO, {})
				await physics(20)
			ok("enemy_dies_%s%s" % [eid, "_elite" if elite else ""], not is_instance_valid(e) or e.dead, "hp=%.0f" % (e.hp if is_instance_valid(e) else -1.0))
	await _clear_enemies()

# ------------------------------------------------------------------ замер DPS (анализ баланса)
## Каждое оружие уровня 1 без качества и аффиксов, характеристики 0: 10 с частых нажатий атаки
## по оглушённому манекену. Печатает CONTENT_DPS <id> <архетип> <урон/с>.
func _dps() -> void:
	G.run["stats"] = {"k": 0, "a": 0, "t": 0}
	G.run["batas"] = []
	for wid in G.weapons.keys():
		await _clear_enemies()
		_reset_player()
		var p := lv().player
		var it := G.make_item(wid, 1, 0)
		G.run["weapons"][0] = it
		G.run["weapons"][1] = null
		p._refresh_weapon_sprite()
		var arch: String = G.item_data(it)["arch"]
		var near := Combat.is_melee(arch) or arch in ["shield", "ring", "drum"]
		# манекен без статусов (оглушение/корни дают криты части оружия), не двигается
		var e := _dummy("qarpyq", 30.0 if near else 110.0, 1000000.0, false)
		e.knock_res = 1.0
		e.speed = 0.0
		var hp0 := e.hp
		var hold: bool = arch in ["charge_bow"]     # натянуть до полного заряда (0,9 с) и отпустить
		var cont: bool = arch in ["rapid_bow"]      # скорострельный лук стреляет, пока кнопка зажата
		if cont: Input.action_press("atk1")
		for k in 120:
			if hold:
				if k % 14 == 0: Input.action_press("atk1")
				if k % 14 == 12: Input.action_release("atk1")
				await physics(5)
			elif cont:
				await physics(5)
			else:
				await tap("atk1", 2)
				await physics(3)
			# манекен не уезжает: возвращаем на место
			if is_instance_valid(e): e.position.x = p.position.x + (30.0 if near else 110.0) * p.facing
		Input.action_release("atk1")
		await physics(40)
		print("CONTENT_DPS %s %s %.1f" % [wid, arch, (hp0 - e.hp) / 10.0])
	await _clear_enemies()

func _dps_dbg() -> void:
	var wid := "ata_qylyshy"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--w="): wid = a.substr(4)
	G.run["stats"] = {"k": 0, "a": 0, "t": 0}
	await _clear_enemies()
	_reset_player()
	var p := lv().player
	G.run["weapons"][0] = G.make_item(wid, 1, 0)
	G.run["weapons"][1] = null
	p._refresh_weapon_sprite()
	var e := _dummy("qarpyq", 30.0, 1000000.0, false)
	e.knock_res = 1.0
	e.speed = 0.0
	var last := e.hp
	var f := 0
	for k in 60:
		Input.action_press("atk1")
		for j in 2:
			await physics(1)
			f += 1
			if e.hp != last:
				print("HIT f=%d dmg=%.1f state=%d idx=%s dx=%.0f" % [f, last - e.hp, p.state, str(p.atk.get("idx", "-")), e.position.x - p.position.x])
				last = e.hp
			if f < 90: print("TR f=%d st=%d ph=%s t=%.3f buf=%.3f hs=%.3f" % [f, p.state, str(p.atk.get("phase", "-")), float(p.atk.get("t", -1.0)), float(p.buf.get("atk1", 0.0)), lv().hitstop])
		Input.action_release("atk1")
		for j in 3:
			await physics(1)
			f += 1
			if e.hp != last:
				print("HIT f=%d dmg=%.1f state=%d idx=%s dx=%.0f" % [f, last - e.hp, p.state, str(p.atk.get("idx", "-")), e.position.x - p.position.x])
				last = e.hp
		e.position.x = p.position.x + 30.0 * p.facing

# ------------------------------------------------------------------ галерея спрайтов
func _gallery() -> void:
	var gb := 1
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--gb="): gb = int(a.substr(5))
	var ids := []
	for eid in G.enemies.keys():
		if int(G.enemies[eid].get("biome", 0)) == gb: ids.append(eid)
	for elite in [false, true]:
		await _clear_enemies()
		_reset_player()
		var l := lv()
		var p := l.player
		p.position.x = float(l.W * 16) * 0.5
		# только спрайты: без интерфейса, кнопок тача и пёстрого фона юрты
		l.hud.visible = false
		l.touch.visible = false
		l.bg_layer.visible = false
		var gap := 74.0
		var x0 := p.position.x - (ids.size() - 1) * gap * 0.5
		var es := []
		for i in ids.size():
			var e := l.add_enemy(ids[i], Vector2(x0 + i * gap, floor_y - 4.0), elite)
			e.max_hp = 1000000.0
			e.hp = e.max_hp
			es.append(e)
		print("GALLERY biome=%d elite=%s ids=%s" % [gb, str(elite), str(ids)])
		# стоят на месте (покой), потом оживают и атакуют неуязвимую героиню (телеграфы)
		await physics(3)
		for e in es: e.process_mode = Node.PROCESS_MODE_DISABLED
		await physics(120)
		for e in es:
			if is_instance_valid(e): e.process_mode = Node.PROCESS_MODE_INHERIT
		await physics(360)
	await _clear_enemies()

# ------------------------------------------------------------------ призыватели
## Каждый призыватель в контексте своего биома 15 с зовёт прислужников рядом с неуязвимой
## героиней: их не больше 4, они не призыватели и помечены summoned (без наград).
## Регрессия: в биомах без мелких врагов кукла кемпір и заколдованный чабан звали копии себя,
## копии звали новые — сотни врагов, игра «висла».
func _summoners() -> void:
	for eid in G.enemies.keys():
		if str(G.enemies[eid].get("ai", "")) != "summoner": continue
		print("CONTENT_ITEM e:", eid, " summon")
		await _clear_enemies()
		_reset_player()
		var l := lv()
		var e := l.add_enemy(eid, l.player.position + Vector2(140.0, -4.0), false)
		e.bi = int(G.enemies[eid]["biome"]) - 1
		e.max_hp = 1000000.0
		e.hp = e.max_hp
		await physics(900)
		var minions := 0
		var bad := 0
		for x in l.enemies:
			if not is_instance_valid(x) or x == e or x.dead: continue
			minions += 1
			if not x.summoned or str(G.enemies[x.id].get("ai", "")) == "summoner": bad += 1
		ok("summoner_bounded_%s" % eid, minions >= 1 and minions <= 4 and bad == 0,
			"minions=%d bad=%d" % [minions, bad])
	await _clear_enemies()
