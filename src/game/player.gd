class_name Player
extends Actor
## Балауса: движение (бег, прыжок с coyote/буфером, перекат с неуязвимостью, уступы,
## лестницы и лозы, спрыгивание, удар сверху, двойной прыжок, лазание по стенам),
## бой (комбо, лук, щит с парированием, навыки), фляга, рэлли, смерть.

enum {S_NORMAL, S_ROLL, S_ATTACK, S_HANG, S_CLIMBUP, S_LADDER, S_WALL, S_DIVE, S_HURT, S_DEAD, S_CAST, S_STUN, S_SHIELD, S_AIM}

const RUN := 165.0
const ACC := 2750.0
const DEC := 3300.0
const AIR_ACC := 2100.0
const JUMP_V := 440.0
const JUMP_CUT := 0.45
const COYOTE := 0.10
const BUFFER := 0.13
const ROLL_T := 0.32
const ROLL_V := 280.0
const LADDER_V := 105.0
const ACTIONS := ["jump", "roll", "atk1", "atk2", "sk1", "sk2", "heal", "interact"]

var rig: Rig
var state := S_NORMAL
var st_t := 0.0
var buf := {}
var coyote := 0.0
var jump_cut_ok := false
var double_used := false
var roll_dir := 1
var roll_cd := 0.0
var since_roll := 99.0
var roll_hit := {}
var fall_from := 0.0
var ledge_cd := 0.0
var hang := Vector2i.ZERO
var hang_from := Vector2.ZERO
var wall_dir := 0
var walljump_lock := 0.0

var grey := 0.0
var grey_t := 0.0
var drinking := false
var drink_t := 0.0
var drink_rate := 0.0
var shield_hp := 0.0
var shield_hp_t := 0.0
var buffs := {}               # name -> [t, stacks]
var room_hit := {}

var atk := {}
var combo := [0, 0]
var combo_t := [0.0, 0.0]
var cds := [0.0, 0.0]
var cd_max := [1.0, 1.0]
var aim := {}
var shield := {}
var cast_t := 0.0
var interact_target: Node2D = null
var step_t := 0.0
var _was_floor := true
var revive_used := false
var dive_t := 0.0

func _ready() -> void:
	team = 0
	hw = 5.0
	hh = 26.0
	max_hp = G.max_hp()
	var saved := float(G.run.get("hp", -1.0))
	hp = max_hp if saved <= 0.0 else min(saved, max_hp)
	rig = Rig.new()
	add_child(rig)
	rig.set_costume(str(G.meta.get("costume", "nauryz")))
	for a in ACTIONS: buf[a] = 0.0
	fall_from = position.y
	_refresh_weapon_sprite()

# ------------------------------------------------------------------ ввод
func read_input() -> void:
	for a in ACTIONS:
		if Input.is_action_just_pressed(a):
			buf[a] = BUFFER

func pressed(a: String) -> bool:
	return buf.get(a, 0.0) > 0.0

func consume(a: String) -> void:
	buf[a] = 0.0

func _mx() -> int:
	if walljump_lock > 0.0: return 0
	var x := Input.get_axis("left", "right")
	if x < -0.35: return -1
	if x > 0.35: return 1
	return 0

func _ay() -> float:
	return Input.get_axis("up", "down")

func held(a: String) -> bool:
	return Input.is_action_pressed(a)

# ------------------------------------------------------------------ шаг
func step(dt: float) -> void:
	for a in ACTIONS: buf[a] = buf[a] - dt
	if dead:
		apply_gravity(dt)
		vel.x = move_toward(vel.x, 0.0, 600 * dt)
		move_body(dt)
		_animate(dt)
		return
	_timers(dt)
	update_status(dt)
	match state:
		S_NORMAL: _st_normal(dt)
		S_ROLL: _st_roll(dt)
		S_ATTACK: _st_attack(dt)
		S_HANG: _st_hang(dt)
		S_CLIMBUP: _st_climbup(dt)
		S_LADDER: _st_ladder(dt)
		S_WALL: _st_wall(dt)
		S_DIVE: _st_dive(dt)
		S_HURT: _st_hurt(dt)
		S_STUN, S_CAST: _st_lock(dt)
		S_SHIELD: _st_shield(dt)
		S_AIM: _st_aim(dt)
	_hazards()
	_find_interact()
	_animate(dt)

func _timers(dt: float) -> void:
	since_roll += dt
	roll_cd -= dt
	ledge_cd -= dt
	walljump_lock -= dt
	drop_timer -= dt
	invuln -= dt
	flash -= dt
	for i in 2:
		cds[i] = max(0.0, cds[i] - dt)
		combo_t[i] -= dt
		if combo_t[i] <= 0.0: combo[i] = 0
	var rk: Array = buffs.keys()
	for k in rk:
		buffs[k][0] -= dt
		if buffs[k][0] <= 0.0: buffs.erase(k)
	if grey > 0.0:
		grey_t -= dt
		if grey_t <= 0.0:
			grey = move_toward(grey, 0.0, max_hp * 0.4 * dt)
	grey = min(grey, max_hp - hp)
	if drinking:
		drink_t -= dt
		heal(drink_rate * dt, false)
		if drink_t <= 0.0:
			drinking = false
	if shield_hp > 0.0:
		shield_hp_t -= dt
		if shield_hp_t <= 0.0: shield_hp = 0.0
	if int(G.run.get("zhuldyz", 0)) >= 4 and level.enemies_in(Rect2(position - Vector2(200, 120), Vector2(400, 240))).is_empty():
		if hp > max_hp * 0.5: hp -= max_hp * 0.004 * dt

# ------------------------------------------------------------------ состояния
func _st_normal(dt: float) -> void:
	var mx := _mx()
	var spd := RUN * speed_mult() * _speed_buff()
	if drinking: spd *= 0.45
	if is_rooted(): spd = 0.0
	var target := mx * spd
	var acc := ACC if on_floor else AIR_ACC
	if mx == 0: acc = DEC if on_floor else AIR_ACC * 0.55
	vel.x = move_toward(vel.x, target, acc * dt)
	if mx != 0 and not is_controlled(): facing = mx
	if on_floor:
		coyote = COYOTE
		double_used = false
	else:
		coyote -= dt
	if _try_ladder(): return
	if pressed("jump") and not is_controlled():
		if on_floor and _ay() > 0.5 and _on_platform():
			consume("jump")
			drop_timer = 0.22
			position.y += 2.0
			on_floor = false
			coyote = 0.0
		elif not on_floor and _ay() > 0.5 and coyote <= 0.0:
			consume("jump")
			_start_dive()
			return
		elif coyote > 0.0 and not is_rooted():
			consume("jump")
			_jump(1.0)
		elif G.has_rune("samuryq") and not double_used and not on_floor:
			consume("jump")
			double_used = true
			_jump(0.92)
			Snd.play("double_jump")
			level.fx.burst(position, 10, Color("f4f6fb"), 70, 0.4, 0, 1.0, -0.6)
	if vel.y < 0.0 and jump_cut_ok and not held("jump"):
		vel.y *= JUMP_CUT
		jump_cut_ok = false
	if vel.y >= 0.0: jump_cut_ok = false
	apply_gravity(dt, 1.0 if vel.y < 0.0 else 1.12)
	_move_track(dt)
	if not on_floor and vel.y > -80.0 and ledge_cd <= 0.0 and _try_ledge(): return
	if not on_floor and G.has_rune("barys") and mx != 0 and on_wall == mx and vel.y > -200:
		_enter_wall(mx)
		return
	_actions()

func _actions() -> void:
	if is_controlled(): return
	if pressed("roll") and on_floor and roll_cd <= 0.0 and not is_rooted():
		_start_roll()
		return
	for slot in 2:
		var a := "atk%d" % (slot + 1)
		if pressed(a):
			if not on_floor and _ay() > 0.5:
				consume(a)
				_start_dive()
				return
			if _start_attack(slot): return
	for slot in 2:
		if pressed("sk%d" % (slot + 1)): _use_skill(slot)
	if pressed("heal"): _drink()
	if pressed("interact"):
		consume("interact")
		if interact_target and is_instance_valid(interact_target):
			interact_target.call("interact", self)

func _jump(k: float) -> void:
	vel.y = -JUMP_V * k
	on_floor = false
	coyote = 0.0
	jump_cut_ok = true
	Snd.play("jump", -6.0, 1.0, 0.08)
	rig.punch_squash(Vector2(0.8, 1.25))
	level.fx.burst(position, 5, Color("dfe6f5"), 50, 0.3, 100, 1.0, 0.1)

func _move_track(dt: float) -> void:
	var prev_floor := on_floor
	move_body(dt)
	if not on_floor and prev_floor and vel.y >= 0.0:
		fall_from = position.y
	if vel.y < 0.0: fall_from = position.y
	if on_floor and not _was_floor:
		_on_land()
	_was_floor = on_floor

func _on_land() -> void:
	var h := position.y - fall_from
	rig.punch_squash(Vector2(1.3, 0.72))
	Snd.play("land", -8.0, 1.0, 0.1)
	level.fx.burst(position, 6, Color("dfe6f5"), 60, 0.3, 50, 1.0, 0.0)
	if h > 12 * T and state == S_NORMAL:
		_lock(S_STUN, 0.3)
		rig.play("land", 0.6, true)
		level.shake(2)

func _on_platform() -> bool:
	var ty := int(floor((position.y + 1.0) / T))
	var lx := int(floor((position.x - hw + 0.5) / T))
	var rx := int(floor((position.x + hw - 0.5) / T))
	var any := false
	for tx in range(lx, rx + 1):
		var t: int = level.tile(tx, ty)
		if level.solid_t(t): return false
		if t == LevelGen.T_PLAT or t == LevelGen.T_LADDER: any = true
	return any

func _lock(s: int, t: float) -> void:
	state = s
	st_t = 0.0
	cast_t = t

func _st_lock(dt: float) -> void:
	st_t += dt
	vel.x = move_toward(vel.x, 0.0, DEC * dt)
	apply_gravity(dt)
	_move_track(dt)
	if st_t >= cast_t:
		state = S_NORMAL

# ---- перекат
func _start_roll() -> void:
	consume("roll")
	_cancel_actions()
	state = S_ROLL
	st_t = 0.0
	var mx := _mx()
	roll_dir = mx if mx != 0 else facing
	facing = roll_dir
	vel.x = roll_dir * ROLL_V
	since_roll = 0.0
	roll_hit = {}
	Snd.play("roll", -4.0, 1.0, 0.05)
	rig.play("roll", 1.0, true)
	level.fx.burst(position, 6, Color("dfe6f5"), 60, 0.3, 50, 1.0, 0.0)
	if G.has_bata("shapshan"): buffs["shapshan"] = [2.0, 1]

func _st_roll(dt: float) -> void:
	st_t += dt
	var k := 1.0 if st_t < 0.25 else 0.55
	vel.x = roll_dir * ROLL_V * k * speed_mult()
	apply_gravity(dt)
	_move_track(dt)
	if G.has_bata("tuyaq"):
		for e in level.enemies_in(rect()):
			if not roll_hit.has(e):
				roll_hit[e] = true
				e.take_hit(15.0 * (1.0 + 0.3 * level.bi), false, Vector2(roll_dir * 160, -60), {})
	if st_t >= ROLL_T:
		state = S_NORMAL
		roll_cd = 0.05

func rolling_invuln() -> bool:
	return state == S_ROLL and st_t >= 0.02 and st_t <= 0.28

func is_invuln() -> bool:
	return invuln > 0.0 or rolling_invuln() or buffs.has("boytumar") or state == S_CLIMBUP

# ---- уступ
func _try_ledge() -> bool:
	var mx := _mx()
	var dir := facing
	if mx == -dir: return false
	var wx := position.x + dir * (hw + 2.0)
	var tx := int(floor(wx / T))
	var top := position.y - hh
	var ptx := int(floor(position.x / T))
	for cand in [int(floor((top + 12.0) / T)), int(floor((top + 12.0) / T)) - 1]:
		var ly: float = cand * T
		if ly < top - 6.0 or ly > top + 12.0: continue
		if level.is_solid(tx, cand) and not level.is_solid(tx, cand - 1) and not level.is_solid(tx, cand - 2) and not level.is_solid(ptx, cand - 1) and not level.is_solid(ptx, cand - 2):
			state = S_HANG
			st_t = 0.0
			hang = Vector2i(tx, cand)
			position.x = (tx * T - hw - 0.5) if dir > 0 else ((tx + 1) * T + hw + 0.5)
			position.y = ly + hh - 4.0
			vel = Vector2.ZERO
			double_used = false
			Snd.play("ledge_grab", -6.0)
			rig.play("hang", 1.0, true)
			return true
	return false

func _st_hang(dt: float) -> void:
	st_t += dt
	vel = Vector2.ZERO
	var mx := _mx()
	if (pressed("jump") or _ay() < -0.5 or mx == facing) and st_t > 0.08:
		consume("jump")
		state = S_CLIMBUP
		st_t = 0.0
		hang_from = position
		rig.play("climbup", 1.0, true)
		Snd.play("climb", -6.0)
	elif _ay() > 0.5 or mx == -facing:
		state = S_NORMAL
		ledge_cd = 0.3
		position.x -= facing * 1.0
	elif pressed("roll"):
		consume("roll")
		state = S_NORMAL
		ledge_cd = 0.3

func _st_climbup(dt: float) -> void:
	st_t += dt
	var target := Vector2((hang.x * T + hw + 1.0) if facing > 0 else ((hang.x + 1) * T - hw - 1.0), hang.y * T)
	var k := clampf(st_t / 0.17, 0.0, 1.0)
	var mid := Vector2(hang_from.x, target.y)
	if k < 0.6:
		position = hang_from.lerp(mid, k / 0.6)
	else:
		position = mid.lerp(target, (k - 0.6) / 0.4)
	if k >= 1.0:
		position = target
		state = S_NORMAL
		vel = Vector2.ZERO
		on_floor = true
		_was_floor = true
		fall_from = position.y

# ---- лестницы и лозы
func _climbable(t: int) -> bool:
	return t == LevelGen.T_LADDER or t == LevelGen.T_VINE

func _try_ladder() -> bool:
	var ay := _ay()
	if abs(ay) < 0.5: return false
	var tx := int(floor(position.x / T))
	var tc: int = level.tile(tx, int(floor((position.y - hh * 0.5) / T)))
	var tf: int = level.tile(tx, int(floor((position.y - 2.0) / T)))
	var tb: int = level.tile(tx, int(floor((position.y + 2.0) / T)))
	if ay < -0.5 and (_climbable(tc) or _climbable(tf)):
		_enter_ladder(tx)
		return true
	if ay > 0.5 and on_floor and _climbable(tb):
		_enter_ladder(tx)
		position.y += 3.0
		return true
	return false

func _enter_ladder(tx: int) -> void:
	state = S_LADDER
	position.x = tx * T + 8.0
	vel = Vector2.ZERO
	_cancel_actions()
	double_used = false

func _st_ladder(dt: float) -> void:
	var ay := _ay()
	vel.x = 0.0
	vel.y = 0.0
	if ay < -0.4: vel.y = -LADDER_V
	elif ay > 0.4: vel.y = LADDER_V
	ignore_platforms = true
	move_body(dt)
	ignore_platforms = false
	var tx := int(floor(position.x / T))
	var tc: int = level.tile(tx, int(floor((position.y - hh * 0.5) / T)))
	var tf: int = level.tile(tx, int(floor((position.y - 2.0) / T)))
	if not _climbable(tc) and not _climbable(tf):
		# вылезли наверх или спустились
		if vel.y < 0.0:
			var ty := int(floor((position.y + 2.0) / T))
			if _climbable(level.tile(tx, ty)) or level.is_solid(tx, ty):
				position.y = ty * T
		state = S_NORMAL
		fall_from = position.y
		return
	if vel.y > 0.0 and on_floor:
		state = S_NORMAL
		return
	if pressed("jump"):
		consume("jump")
		state = S_NORMAL
		var mx := _mx()
		if mx != 0: facing = mx
		vel.y = -JUMP_V * (0.75 if ay > -0.4 else 0.9)
		vel.x = mx * RUN
		jump_cut_ok = true
		Snd.play("jump", -6.0)
		return
	if vel.y != 0.0:
		step_t -= dt
		if step_t <= 0.0:
			step_t = 0.3
			Snd.play("climb", -12.0, 1.0, 0.15)

# ---- стены (Барыс тырнағы)
func _enter_wall(dir: int) -> void:
	state = S_WALL
	wall_dir = dir
	facing = dir
	vel = Vector2.ZERO
	double_used = false
	Snd.play("ledge_grab", -8.0)

func _st_wall(dt: float) -> void:
	var mx := _mx()
	var ay := _ay()
	if ay < -0.4 or mx == wall_dir: vel.y = -95.0
	elif ay > 0.4: vel.y = 160.0
	else: vel.y = min(vel.y + 400.0 * dt, 50.0)
	vel.x = wall_dir * 30.0
	move_body(dt)
	if pressed("jump"):
		consume("jump")
		state = S_NORMAL
		vel = Vector2(-wall_dir * 210.0, -JUMP_V * 0.9)
		facing = -wall_dir
		walljump_lock = 0.14
		jump_cut_ok = true
		Snd.play("jump", -6.0)
		return
	if on_floor or mx == -wall_dir:
		state = S_NORMAL
		return
	if not wall_ahead(wall_dir, 2.0):
		# вершина стены — пробуем уступ
		state = S_NORMAL
		if not _try_ledge():
			vel.y = -220.0
		return
	step_t -= dt
	if step_t <= 0.0 and vel.y < 0.0:
		step_t = 0.28
		Snd.play("climb", -12.0, 1.0, 0.15)

# ---- удар сверху
func _start_dive() -> void:
	_cancel_actions()
	state = S_DIVE
	st_t = 0.0
	dive_t = 0.0
	vel = Vector2(0, -90)
	rig.play("dive", 1.0, true)
	Snd.play("heavy_swing", -4.0)

func _st_dive(dt: float) -> void:
	st_t += dt
	if st_t < 0.09:
		vel.y = move_toward(vel.y, 0.0, 1200 * dt)
		position.y += vel.y * dt
		return
	vel.x = 0.0
	vel.y = 600.0
	var was := position.y
	move_body(dt)
	if on_floor:
		var cracked := false
		if G.has_rune("tulpar"):
			var ty := int(floor((position.y + 2.0) / T))
			var lx := int(floor((position.x - hw) / T))
			var rx := int(floor((position.x + hw) / T))
			for tx in range(lx, rx + 1):
				if level.tile(tx, ty) == LevelGen.T_CRACK:
					level.break_tiles(Rect2(tx * T, ty * T, T, T), true)
					cracked = true
		if cracked:
			on_floor = false
			level.shake(4)
			return
		_dive_impact()

func _dive_impact() -> void:
	var tier = level.bi + 1
	var r := Rect2(position.x - 40, position.y - 24, 80, 28)
	var hit := false
	for e in level.enemies_in(r):
		var dmg = 30.0 * tier * dmg_buff_mult()
		if G.has_bata("qyran_qanat"): dmg *= 1.3
		e.take_hit(dmg, false, Vector2(sign(e.position.x - position.x) * 140, -120), {"dive": true})
		e.add_status("stun", 1.0)
		on_dealt_damage(dmg, e)
		hit = true
	level.break_tiles(Rect2(position.x - 12, position.y - 28, 24, 30))
	level.fx.ring(position + Vector2(0, -2), 6, 44, Color("f4f6fb"), 0.3, 2.0)
	level.fx.burst(position, 18, Color("dfe6f5"), 160, 0.4, 300, 1.0, 0.3)
	level.shake(5)
	level.do_hitstop(0.08 if hit else 0.04)
	Snd.play("dive_impact")
	G.vibrate(30)
	rig.play("dive_land", 1.0, true)
	rig.punch_squash(Vector2(1.4, 0.65))
	_lock(S_CAST, 0.26)

# ---- урон по героине
func _st_hurt(dt: float) -> void:
	st_t += dt
	apply_gravity(dt)
	vel.x = move_toward(vel.x, 0.0, 500 * dt)
	_move_track(dt)
	if st_t >= 0.2:
		state = S_NORMAL

func take_damage(dmg: float, src: Node = null, kind := "hit") -> bool:
	if dead: return false
	if is_invuln(): return false
	var from_dir := 0
	if src != null and is_instance_valid(src):
		from_dir = int(sign((src as Node2D).global_position.x - position.x))
	# щит
	if state == S_SHIELD and src != null and (from_dir == facing or from_dir == 0):
		var win := 0.18 * (2.0 if G.has_bata("sabyr") else 1.0)
		if float(shield["t"]) <= win:
			_parry(src)
			return false
		var block := 0.1 if G.item_data(shield["it"]).get("effect") == "block90" else 0.25
		dmg *= block
		Snd.play("block")
		level.fx.sparks(center() + Vector2(facing * 8, 0), Vector2(-facing, 0), 6, Color("dfe6f5"))
		vel.x = -facing * 90
	if G.settings.get("assist", false): dmg *= 0.5
	if G.has_bata("saqtyq") and not room_hit.has(level.cur_room):
		room_hit[level.cur_room] = true
		dmg *= 0.3
	if int(G.run.get("curse", 0)) > 0 and kind != "dot":
		dmg = hp + shield_hp + 1.0
		level.hud.toast("Қарғыс...")
	if shield_hp > 0.0:
		var a: float = min(shield_hp, dmg)
		shield_hp -= a
		dmg -= a
	if dmg <= 0.0: return true
	hp -= dmg
	grey = min(grey + dmg * 0.7, max_hp - max(hp, 0.0))
	grey_t = 4.0 if G.has_bata("zhuirik_relli") else 2.0
	if G.has_bata("kek"): buffs["kek"] = [4.0, 1]
	level.hud.on_player_hurt(dmg)
	if kind != "dot":
		Snd.play("player_hurt")
		flash = 0.15
		rig.flash = 0.15
		invuln = 0.45
		level.do_hitstop(0.06)
		level.shake(4)
		G.vibrate(45)
		level.fx.number(center() + Vector2(0, -16), dmg, false, Color("e8614a"))
		if state != S_SHIELD and state != S_DIVE:
			_cancel_actions()
			state = S_HURT
			st_t = 0.0
			vel = Vector2(-from_dir * 140.0 if from_dir != 0 else -facing * 140.0, -150.0)
			rig.play("hurt", 1.0, true)
	if hp <= 0.0:
		if G.has_bata("qaita_turu"):
			G.run["batas"].erase("qaita_turu")
			hp = max_hp * 0.35
			grey = 0.0
			invuln = 2.0
			level.hud.message("Қайта тұру", "Бата спасла тебя от смерти!")
			level.fx.burst(center(), 40, G.COLOR_GOLD, 200, 1.0, 50, 2.0, 0.4)
			Snd.play("level_up")
		else:
			_die()
	return true

func dot_damage(dmg: float, kind: String) -> void:
	take_damage(dmg, null, "dot")

func _parry(src: Node) -> void:
	Snd.play("parry")
	level.do_hitstop(0.12)
	level.shake(3)
	G.vibrate(25)
	level.fx.ring(center() + Vector2(facing * 10, 0), 4, 26, G.COLOR_GOLD, 0.25, 2.0)
	level.fx.sparks(center() + Vector2(facing * 10, 0), Vector2(facing, 0), 12, G.COLOR_GOLD)
	var it: Dictionary = shield["it"]
	var eff: String = str(G.item_data(it).get("effect", ""))
	if G.has_bata("sabyr"): heal(max_hp * 0.03)
	if G.has_bata("amanat"):
		shield_hp = max_hp * 0.15
		shield_hp_t = 5.0
	if src is Projectile:
		(src as Projectile).reflect(self)
		return
	if src is Enemy:
		var e := src as Enemy
		e.add_status("stun", 1.5)
		Combat.hit_enemy(e, it, self, Combat.base_dmg(it, 0) * 1.5, {"kb": Vector2(facing * 160, -60), "no_crit": false, "fin": true})
		match eff:
			"parry_burn": e.add_status("burn", 4.0, 1.0 + 0.3 * level.bi)
			"parry_root": e.add_status("root", 2.5)
			"parry_heal": heal(max_hp * 0.06)

func heal(amount: float, show := true) -> void:
	hp = min(max_hp, hp + amount)
	grey = min(grey, max_hp - hp)
	if show and amount >= 1.0:
		level.fx.number(center() + Vector2(0, -18), amount, false, Color("74c96a"))

func heal_pct(p: float) -> void:
	var k := 1.75 if G.has_bata("zhyly_qol") else 1.0
	heal(max_hp * p * k)
	level.fx.burst(center(), 12, Color("74c96a"), 60, 0.6, -40, 1.0, 0.3)

func _die() -> void:
	dead = true
	hp = 0.0
	state = S_DEAD
	_cancel_actions()
	rig.play("death", 1.0, true)
	Snd.play("player_death")
	level.slowmo(1.2)
	level.shake(6)
	G.vibrate(220)
	level.fx.burst(center(), 30, Color("f4f6fb"), 120, 1.4, -60, 1.0, 0.6)
	level.on_player_dead()

# ---- фляга
func _drink() -> void:
	consume("heal")
	if drinking: return
	if int(G.run.get("flask", 0)) <= 0:
		Snd.play("ui_error", -6.0)
		level.hud.toast("Әженің шайы закончился")
		return
	if hp >= max_hp - 0.5:
		level.hud.toast("Здоровье полное")
		return
	G.run["flask"] = int(G.run["flask"]) - 1
	drinking = true
	drink_t = 0.7
	var amount := max_hp * 0.6 * (1.25 if G.has_bata("azhe_batasy") else 1.0)
	drink_rate = amount / 0.7
	if G.has_bata("azhe_batasy"): buffs["speed"] = [3.0, 1]
	Snd.play("heal_tea")
	level.fx.burst(center() + Vector2(facing * 4, -8), 10, Color("eebd47"), 40, 0.8, -60, 1.0, 0.5)

# ---- бой
func _cancel_actions() -> void:
	if state == S_ATTACK or state == S_AIM or state == S_SHIELD or state == S_CAST:
		state = S_NORMAL
	atk = {}
	aim = {}
	shield = {}
	drinking = false
	rig.weapon_visible = false

func _auto_face() -> void:
	if _mx() != 0:
		facing = _mx()
		return
	if G.settings.get("auto_aim", true):
		var e = level.nearest_enemy(center(), 90.0)
		if e and abs(e.center().y - center().y) < 40: facing = int(sign(e.center().x - position.x)) if e.center().x != position.x else facing

func _start_attack(slot: int) -> bool:
	var it = G.run["weapons"][slot]
	consume("atk%d" % (slot + 1))
	if it == null: return false
	var d := G.item_data(it)
	var arch: String = d["arch"]
	drinking = false
	_auto_face()
	_set_weapon_sprite(it)
	if Combat.is_melee(arch):
		var defs: Array = Combat.ARCH[arch]["hits"]
		var idx: int = combo[slot] % defs.size()
		atk = {"slot": slot, "it": it, "arch": arch, "idx": idx, "phase": 0, "t": 0.0, "hit": {}, "def": defs[idx], "n": defs.size()}
		state = S_ATTACK
		st_t = 0.0
		var h: Dictionary = defs[idx]
		rig.play_seq("atk", [[h["p"][0], h["w"] * 0.8], [h["p"][1], h["a"]], [h["p"][1], h["r"]]])
		rig.weapon_visible = true
		return true
	if Combat.is_ranged(arch):
		aim = {"slot": slot, "it": it, "arch": arch, "t": 0.0, "phase": 0, "def": Combat.RANGED[arch], "shots": 0}
		state = S_AIM
		st_t = 0.0
		var rd: Dictionary = Combat.RANGED[arch]
		rig.play_seq("aim", [[rd["pose"][0], max(0.06, rd["draw"] * 0.7)]])
		rig.weapon_visible = true
		if arch == "bow" or arch == "charge_bow" or arch == "crossbow": Snd.play("bow_draw", -6.0)
		return true
	if arch == "shield":
		shield = {"slot": slot, "it": it, "t": 0.0}
		state = S_SHIELD
		st_t = 0.0
		rig.play_seq("shield", [["shield_up", 0.06]])
		rig.weapon_visible = true
		Snd.play("block", -10.0)
		return true
	return false

func _atk_speed() -> float:
	var m := 1.0
	if atk.has("it"): m += 0.01 * G.item_affix(atk["it"], "atk_speed")
	return m

func _st_attack(dt: float) -> void:
	var h: Dictionary = atk["def"]
	atk["t"] = float(atk["t"]) + dt * _atk_speed()
	var t: float = atk["t"]
	# движение: на земле тормозим, в воздухе — лёгкое зависание
	if on_floor:
		vel.x = move_toward(vel.x, 0.0, DEC * 0.6 * dt)
	else:
		vel.x = move_toward(vel.x, _mx() * RUN * 0.6, AIR_ACC * 0.5 * dt)
	apply_gravity(dt, 0.55 if vel.y > 0.0 else 1.0)
	_move_track(dt)
	var slot: int = atk["slot"]
	match int(atk["phase"]):
		0:
			if pressed("roll") and on_floor:
				_start_roll()
				return
			if t >= float(h["w"]):
				atk["phase"] = 1
				atk["t"] = 0.0
				_strike()
		1:
			_apply_hits()
			if t >= float(h["a"]):
				atk["phase"] = 2
				atk["t"] = 0.0
		2:
			if pressed("roll") and on_floor:
				_start_roll()
				return
			var same := "atk%d" % (slot + 1)
			var other := "atk%d" % (2 - slot)
			if t >= float(h["r"]) * 0.35 and pressed(same):
				if not on_floor and _ay() > 0.5:
					consume(same)
					_start_dive()
					return
				combo[slot] = (int(atk["idx"]) + 1) % int(atk["n"])
				_start_attack(slot)
				return
			if t >= float(h["r"]) * 0.3 and pressed(other):
				_start_attack(1 - slot)
				return
			if t >= float(h["r"]):
				combo[slot] = (int(atk["idx"]) + 1) % int(atk["n"])
				combo_t[slot] = float(Combat.ARCH[atk["arch"]]["chain"])
				state = S_NORMAL
				rig.weapon_visible = false
				atk = {}

func _hitbox(h: Dictionary) -> Rect2:
	var b: Array = h["box"]
	var w: float = b[2]
	var x0: float = position.x + (float(b[0]) if facing > 0 else -float(b[0]) - w)
	var r := Rect2(x0, position.y + float(b[1]), w, float(b[3]))
	var eff = G.item_data(atk["it"]).get("effect")
	if eff == "wide":
		r = r.grow_individual(18 if facing < 0 else 0, 4, 18 if facing > 0 else 0, 0)
	return r

func _strike() -> void:
	var h: Dictionary = atk["def"]
	var it: Dictionary = atk["it"]
	Snd.play(h["sfx"], -2.0, 1.0, 0.08)
	if on_floor:
		vel.x = facing * float(h["lunge"])
		var eff = G.item_data(it).get("effect")
		if eff == "lunge": vel.x = facing * 220.0
	rig.punch_squash(Vector2(1.15, 0.9))
	# смаз удара
	var col := Color(1, 1, 1, 0.75)
	if h.get("fin", false): col = Color(1.0, 0.92, 0.6, 0.85)
	var cs: Array = G.item_colors(it)
	if not cs.is_empty(): col = col.lerp(G.stat_color(cs[0]).lightened(0.5), 0.25)
	var r := _hitbox(h)
	if h.has("arc"):
		var a0: float = h["arc"][0]
		var a1: float = h["arc"][1]
		var c := position + Vector2(facing * 2.0, -17.0)
		var rad: float = max(r.size.x, r.size.y * 0.8) * 0.95
		var pts := PackedVector2Array()
		var n := 9
		for i in n + 1:
			var a := deg_to_rad(lerp(a0, a1, float(i) / n))
			pts.append(c + Vector2(cos(a) * facing, sin(a)) * rad)
		for i in range(n, -1, -1):
			var a := deg_to_rad(lerp(a0, a1, float(i) / n))
			var k := 0.55 + 0.25 * sin(float(i) / n * PI)
			pts.append(c + Vector2(cos(a) * facing, sin(a)) * rad * k)
		level.fx.trail(pts, col, 0.11)
	else:
		var y := r.position.y + r.size.y * 0.5
		var x0 := position.x + facing * 4.0
		var x1 = position.x + facing * (abs(r.position.x - position.x) + r.size.x if facing > 0 else abs(r.position.x - position.x))
		if facing > 0: x1 = r.end.x
		else: x1 = r.position.x
		var pts2 := PackedVector2Array([Vector2(x0, y - 2), Vector2(x1, y - 0.5), Vector2(x1, y + 0.5), Vector2(x0, y + 2)])
		level.fx.trail(pts2, col, 0.1)
	level.break_tiles(r)
	if h.get("fin", false):
		var eff2 = G.item_data(it).get("effect")
		if eff2 == "shockwave":
			for dirx in [-1, 1]:
				var p := Projectile.make("shockwave", self, it, Combat.base_dmg(it, 1) * 0.6)
				p.position = position + Vector2(dirx * 10, -2)
				p.vel = Vector2(dirx * 260, 0)
				level.add_proj(p)
		elif eff2 == "hot_finisher":
			var p2 := Projectile.make("splash", self, it, Combat.base_dmg(it, 0))
			p2.position = position + Vector2(facing * 22, -10)
			level.add_proj(p2)
		elif eff2 == "ice_burst":
			var p3 := Projectile.make("burst", self, it, Combat.base_dmg(it, 1) * 0.7)
			p3.position = position + Vector2(facing * 28, -14)
			level.add_proj(p3)

func _apply_hits() -> void:
	var h: Dictionary = atk["def"]
	var it: Dictionary = atk["it"]
	var r := _hitbox(h)
	var targets = level.enemies_in(r)
	if targets.is_empty(): return
	var hitd: Dictionary = atk["hit"]
	var count = hitd.size() + targets.size()
	var any_crit := false
	var any_new := false
	var eff = G.item_data(it).get("effect")
	for e in targets:
		if hitd.has(e): continue
		hitd[e] = true
		any_new = true
		var kbv: float = h["kb"]
		if eff == "knock2": kbv *= 2.0
		var kb := Vector2(facing * kbv, -min(kbv * 0.3, 80.0))
		if eff == "pull": kb = Vector2(-facing * 180.0, -40.0)
		var tip := false
		if h.has("tip"):
			var far = abs(e.center().x - position.x)
			tip = far > float(h["box"][0]) + float(h["box"][2]) - float(h["tip"]) - 8.0
		var ctx := {"idx": atk["idx"], "fin": h.get("fin", false), "kb": kb, "count": count, "tip": tip}
		if eff == "shieldbreak" and h.get("fin", false): ctx["shieldbreak"] = true
		var before_crit: bool = Combat.crit_check(it, e, self, ctx)
		Combat.hit_enemy(e, it, self, Combat.base_dmg(it, int(atk["idx"])), ctx)
		if before_crit: any_crit = true
		if eff == "gold_kill" and e.dead:
			for i in 5: level.add_obj(Obj.make("coin", {"v": 6 + level.bi * 3}), e.center())
	# стоп-кадр, тряска и вибрация — только на новом попадании (раньше повторялись каждый
	# активный кадр, пока враг в зоне удара: серия замедлялась вдвое, телефон вибрировал без остановки)
	if not any_new: return
	var hs: float = h["hs"]
	if any_crit:
		hs *= 1.6
		Snd.play("hit_crit", -2.0)
	level.do_hitstop(hs)
	if h.has("shake"): level.shake(float(h["shake"]))
	elif any_crit: level.shake(2.5)
	G.vibrate(12 if not h.get("fin", false) else 25)

# ---- дальний бой
func _st_aim(dt: float) -> void:
	var rd: Dictionary = aim["def"]
	aim["t"] = float(aim["t"]) + dt * (1.0 + 0.01 * G.item_affix(aim["it"], "atk_speed"))
	var t: float = aim["t"]
	if on_floor: vel.x = move_toward(vel.x, 0.0, DEC * dt)
	else: vel.x = move_toward(vel.x, 0.0, AIR_ACC * 0.3 * dt)
	apply_gravity(dt, 0.5 if vel.y > 0.0 else 1.0)
	_move_track(dt)
	if pressed("roll") and on_floor:
		_start_roll()
		return
	var slot: int = aim["slot"]
	var btn := "atk%d" % (slot + 1)
	if int(aim["phase"]) == 0:
		if _mx() != 0: facing = _mx()
		if rd.get("charge", false):
			if t > 0.85 and not aim.get("full", false):
				aim["full"] = true
				level.fx.ring(center() + Vector2(facing * 10, -2), 2, 14, G.COLOR_GOLD, 0.2, 1.5)
				Snd.play("level_up", -10.0, 1.6)
			if not held(btn) and t >= 0.12:
				_fire(t >= float(rd["draw"]))
				aim["phase"] = 1
				aim["t"] = 0.0
		elif t >= float(rd["draw"]):
			_fire(false)
			aim["phase"] = 1
			aim["t"] = 0.0
	else:
		if t >= float(rd["rec"]):
			if rd.get("hold", false) and held(btn):
				aim["phase"] = 0
				aim["t"] = 0.0
				return
			if pressed(btn) and not rd.get("hold", false):
				consume(btn)
				aim["phase"] = 0
				aim["t"] = 0.0
				rig.play_seq("aim", [[rd["pose"][0], max(0.06, rd["draw"] * 0.7)]])
				return
			state = S_NORMAL
			rig.weapon_visible = false
			aim = {}

func _fire(charged: bool) -> void:
	var rd: Dictionary = aim["def"]
	var it: Dictionary = aim["it"]
	var arch: String = aim["arch"]
	Snd.play(rd["sfx"], -3.0, 1.0, 0.08)
	rig.play_seq("rel", [[rd["pose"][1], 0.05], [rd["pose"][1], max(0.05, rd["rec"])]])
	var origin := position + Vector2(facing * 10.0, -17.0)
	var dir := Vector2(facing, 0)
	var aim_target: Vector2 = Vector2.INF
	# автоприцел по вертикали для луков
	if G.settings.get("auto_aim", true) and arch in ["bow", "charge_bow", "rapid_bow", "crossbow", "fireball", "staff_bolt", "sling"]:
		var e = level.nearest_enemy(origin, 260.0, true)
		if e and sign(e.center().x - origin.x) == facing:
			var dv = (e.center() - origin).normalized()
			if abs(dv.y) < 0.6:
				dir = dv
				aim_target = e.center()
	var eff = G.item_data(it).get("effect")
	var base := Combat.base_dmg(it, 0)
	match arch:
		"ring", "drum":
			var p := Projectile.make(rd["proj"], self, it, base)
			p.position = center()
			level.add_proj(p)
			level.shake(3 if arch == "drum" else 2)
		"kobyz":
			for i in 3:
				var p2 := Projectile.make("spirit", self, it, base)
				p2.position = origin
				p2.vel = Vector2(facing * 80.0, -60.0 + i * 60.0)
				level.add_proj(p2)
		_:
			var dirs := [dir]
			if eff == "spread3": dirs = [dir.rotated(-0.14), dir, dir.rotated(0.14)]
			if arch == "rapid_bow" or arch == "flute": dirs = [dir.rotated(randf_range(-0.05, 0.05))]
			for dv2 in dirs:
				var p3 := Projectile.make(rd["proj"], self, it, Combat.base_dmg(it, 1) if charged else base)
				p3.position = origin
				p3.vel = (dv2 as Vector2) * float(rd["speed"]) * (1.15 if charged else 1.0)
				if p3.grav > 0.0 and aim_target != Vector2.INF and abs(p3.vel.x) > 1.0:
					# навесной снаряд (праща): поднимаем прицел на половину падения за время полёта
					var tf: float = abs(aim_target.x - origin.x) / abs(p3.vel.x)
					p3.vel.y -= 0.5 * p3.grav * tf
				p3.ctx["charged"] = charged
				if charged or eff == "pierce": p3.pierce = 99
				level.add_proj(p3)
	if arch == "crossbow": vel.x -= facing * 60.0

# ---- щит
func _st_shield(dt: float) -> void:
	shield["t"] = float(shield["t"]) + dt
	vel.x = move_toward(vel.x, 0.0, DEC * dt)
	apply_gravity(dt)
	_move_track(dt)
	var btn := "atk%d" % (int(shield["slot"]) + 1)
	if pressed("roll") and on_floor:
		_start_roll()
		return
	if not held(btn) and float(shield["t"]) > 0.14:
		state = S_NORMAL
		rig.weapon_visible = false
		shield = {}

# ---- навыки
func _use_skill(slot: int) -> void:
	consume("sk%d" % (slot + 1))
	var it = G.run["skills"][slot]
	if it == null: return
	if cds[slot] > 0.0:
		Snd.play("ui_error", -14.0)
		return
	var d := G.item_data(it)
	var cd := float(d["cd"]) * (1.0 - 0.01 * G.item_affix(it, "cd"))
	if G.has_bata("shydam"): cd *= 0.8
	cds[slot] = cd
	cd_max[slot] = cd
	drinking = false
	Skills.use(it, self, level)
	if state == S_NORMAL and on_floor:
		_lock(S_CAST, 0.12)

func skill_ready_pct(slot: int) -> float:
	if cd_max[slot] <= 0.0: return 1.0
	return 1.0 - cds[slot] / cd_max[slot]

# ---- баты, рэлли
func dmg_buff_mult() -> float:
	var m := 1.0
	if buffs.has("batyr"): m *= 1.0 + 0.1 * int(buffs["batyr"][1])
	if buffs.has("kek"): m *= 1.4
	if buffs.has("shapshan"): m *= 1.1
	return m

func _speed_buff() -> float:
	var m := 1.0
	if G.has_bata("shapshan"): m *= 1.2
	if buffs.has("speed"): m *= 1.3
	return m

func on_dealt_damage(dealt: float, e: Node) -> void:
	if grey > 0.0 and grey_t > 0.0 and dealt > 0.0:
		var k := 0.35 * (1.5 if G.has_bata("zhuirik_relli") else 1.0)
		var rec: float = min(grey, dealt * k)
		hp = min(max_hp, hp + rec)
		grey -= rec

func on_kill(e: Node) -> void:
	if G.has_bata("toqtyq"): heal(max_hp * 0.015, false)
	for it in G.run["weapons"]:
		if it != null and G.item_affix(it, "kill_heal") > 0:
			heal(max_hp * 0.01 * G.item_affix(it, "kill_heal"), false)
	if G.has_bata("batyr_zhurek"):
		var st := 1
		if buffs.has("batyr"): st = min(5, int(buffs["batyr"][1]) + 1)
		buffs["batyr"] = [6.0, st]
	if G.has_bata("tynymsyz"):
		for i in 2: cds[i] = max(0.0, cds[i] - 1.0)
	if G.has_bata("zhenis_tugyry") and (e.elite or e.is_boss):
		heal(max_hp)
	if G.has_bata("mol_dastarqan") and randf() < 0.03:
		level.add_obj(Obj.make_food("bauyrsaq"), e.center())

# ---- окружение
func _hazards() -> void:
	if is_invuln() or dead: return
	var r := rect().grow(-2)
	var x0 := int(floor(r.position.x / T))
	var x1 := int(floor(r.end.x / T))
	var y0 := int(floor(r.position.y / T))
	var y1 := int(floor((r.end.y + 1.0) / T))
	for y in range(y0, y1 + 1):
		for x in range(x0, x1 + 1):
			if level.tile(x, y) == LevelGen.T_SPIKE:
				var spike_top := y * T + 6.0
				if position.y >= spike_top:
					take_damage(12.0 * G.BIOME_DMG[level.bi], null, "spike")
					vel.y = -330.0
					on_floor = false
					return

func _find_interact() -> void:
	interact_target = null
	if state != S_NORMAL:
		level.hud.set_prompt("")
		return
	var best: Node2D = null
	var bd := 9999.0
	var r := rect().grow(4)
	for o in level.objs:
		if o.removed or not o.can_interact(): continue
		if r.intersects(o.rect()):
			var d: float = abs(o.position.x - position.x)
			if d < bd:
				bd = d
				best = o
	interact_target = best
	level.hud.set_prompt(best.prompt() if best else "")

# ------------------------------------------------------------------ оружие на руке
func _refresh_weapon_sprite() -> void:
	var it = G.run["weapons"][0] if G.has_run() else null
	if it != null: _set_weapon_sprite(it)

func _set_weapon_sprite(it: Dictionary) -> void:
	var path := "res://assets/icons/weapons/%s.png" % it["id"]
	var tx: Texture2D = G.tex(path)
	if tx:
		rig.set_weapon(tx, Vector2(tx.get_width() * 0.2, tx.get_height() * 0.8))
		rig.weapon_sprite.scale = Vector2(0.75, 0.75)

# ------------------------------------------------------------------ анимация
func _animate(dt: float) -> void:
	rig.scale.x = facing
	rig.flash = max(rig.flash, flash)
	var a := 1.0
	if invuln > 0.0 and not dead: a = 0.45 if int(invuln * 20.0) % 2 == 0 else 1.0
	rig.tint = Color(1, 1, 1, a)
	if has_status("freeze"): rig.tint = Color(0.6, 0.85, 1.2, a)
	match state:
		S_NORMAL:
			if drinking:
				rig.play("drink")
			elif on_floor:
				if abs(vel.x) > 25.0:
					rig.play("run", clampf(abs(vel.x) / RUN, 0.5, 1.4))
					step_t -= dt
					if step_t <= 0.0:
						step_t = 0.27
						Snd.play("step1" if randf() < 0.5 else "step2", -16.0, 1.0, 0.1)
				else:
					var an := rig.anim_name()
					if an != "land" or rig.anim_done(): rig.play("idle")
			else:
				rig.play("jump" if vel.y < 0.0 else "fall")
		S_LADDER:
			rig.play("ladder", 1.0 if vel.y != 0.0 else 0.0)
		S_WALL:
			rig.play("wall", 1.0 if vel.y < 0.0 else 0.0)
		S_STUN:
			rig.play("land")
	if state == S_DIVE and st_t > 0.09:
		level.fx.particle(position + Vector2(randf_range(-4, 4), -20), Vector2(0, -60), Color(1, 1, 1, 0.6), 0.15, 1.0, 0)
	if state == S_ROLL and int(st_t * 60.0) % 3 == 0:
		level.fx.particle(position + Vector2(0, -2), Vector2(-roll_dir * 30, -10), Color("dfe6f5"), 0.25, 1.0, 0)
