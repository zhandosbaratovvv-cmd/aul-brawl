class_name Boss
extends Enemy
## Боссы-стражи ингредиентов. Фазы по порогам здоровья, у каждого приёма — телеграф
## (поза + вспышка + звук boss_telegraph), затем окно наказания.

const PHASES := {
	"aqqala": [["volley", "roll", "slam"], ["volley", "roll", "slam", "blizzard", "head"]],
	"dau": [["club", "rocks", "stomp"], ["club", "rocks", "stomp", "dash"], ["club", "rocks", "dash", "rage"]],
	"zheztyrnaq": [["claw_dash", "blink", "fan"], ["claw_dash", "blink", "fan", "mirage"], ["claw_dash", "fan", "mirage", "whirl"]],
	"aq_boran": [["wind", "spears", "tornado"], ["wind", "spears", "tornado", "whiteout"], ["spears", "tornado2", "wind", "whiteout"]],
	"kokzhal": [["bite", "howl", "dash3"], ["bite", "howl", "dash3", "maw"], ["bite", "dash3", "maw", "howl"]],
	"aidahar": [["breath", "tail", "clouds"], ["breath", "tail", "clouds", "dive"], ["breath", "dive", "hail", "clouds"]],
	"zhalmauyz": [["spikes", "cauldron", "broom"], ["heads", "spikes", "heads", "cauldron"], ["collapse", "spikes", "broom", "heads"]],
}
const SIZE := {"aqqala": [26.0, 84.0], "dau": [24.0, 86.0], "zheztyrnaq": [14.0, 60.0], "aq_boran": [22.0, 80.0],
	"kokzhal": [30.0, 52.0], "aidahar": [34.0, 60.0], "zhalmauyz": [16.0, 70.0]}

var phase := 0
var phase_count := 2
var move := ""
var mt := 0.0
var ms := 0
var idle_t := 1.4
var last_move := ""
var arena := Rect2()
var head: Sprite2D
var head_pos := Vector2.ZERO
var head_vel := Vector2.ZERO
var head_on := false
var head_dives := 0
var counter := 0
var spr: Sprite2D
var clones: Array = []
var whiteout := 0.0

static func create(bid: String, lv: Level, pos: Vector2) -> Boss:
	var b := Boss.new()
	b.level = lv
	b.setup_boss(bid)
	b.position = pos
	return b

func setup_boss(bid: String) -> void:
	id = bid
	data = G.bosses[bid]
	is_boss = true
	team = 1
	bi = level.bi
	var z: Dictionary = G.ZHULDYZ[int(G.run.get("zhuldyz", 0))]
	max_hp = float(data["hp"]) * float(z["hp"])
	dmg = float(data["dmg"]) * float(z["dmg"])
	hp = max_hp
	var s: Array = SIZE.get(bid, [24.0, 80.0])
	hw = s[0]
	hh = s[1]
	vis_h = 120.0 if bid != "aidahar" else 110.0
	knock_res = 1.0
	armor = true
	aggro = true
	aggro_forced = true
	ai = "boss"
	aid = {"aggro": 999.0, "range": 999.0, "wind": 0.6, "act": 0.1, "rec": 1.0}
	phase_count = (PHASES[bid] as Array).size()
	flying = bid in ["aq_boran", "aidahar"]
	speed = 70.0

func _ready() -> void:
	body = Node2D.new()
	add_child(body)
	tex = G.tex("res://assets/sprites/bosses/%s.png" % id)
	if tex:
		var k := vis_h / float(tex.get_height())
		spr = Sprite2D.new()
		spr.texture = tex
		spr.centered = false
		spr.offset = Vector2(-tex.get_width() * 0.5, -tex.get_height())
		spr.scale = Vector2(k, k)
		top = spr
		body.add_child(spr)
		if id == "aqqala":
			# голова отделяется во 2-й фазе: верхние 34% картинки
			var hgt := int(tex.get_height() * 0.34)
			spr.region_enabled = true
			spr.region_rect = Rect2(0, hgt, tex.get_width(), tex.get_height() - hgt)
			spr.offset = Vector2(-tex.get_width() * 0.5, -(tex.get_height() - hgt))
			head = Sprite2D.new()
			head.texture = tex
			head.region_enabled = true
			head.region_rect = Rect2(0, 0, tex.get_width(), hgt)
			head.scale = Vector2(k, k)
			head.position = Vector2(0, -(tex.get_height() - hgt) * k - hgt * k * 0.5)
			body.add_child(head)
	else:
		var pg := Polygon2D.new()
		pg.polygon = PackedVector2Array([Vector2(-hw, 0), Vector2(hw, 0), Vector2(hw, -hh), Vector2(-hw, -hh)])
		pg.color = Color("dfe6f5")
		body.add_child(pg)
	# арена — комната босса
	if level.boss_room >= 0:
		var r: Rect2i = level.L["rooms"][level.boss_room]["rect"]
		arena = Rect2(r.position.x * T + 3 * T, r.position.y * T + T, (r.size.x - 6) * T, (r.size.y - 2) * T)
	else:
		arena = Rect2(position.x - 400, position.y - 250, 800, 260)
	if flying: position.y -= 60.0

func _floor_y() -> float:
	return arena.end.y

# ------------------------------------------------------------------ цикл
func step(dt: float) -> void:
	if dead: return
	anim_t += dt
	flash -= dt
	update_status(dt)
	var p: Player = level.player
	# фазы
	var np := phase
	var frac := hp / max_hp
	if phase_count == 2: np = 0 if frac > 0.5 else 1
	else: np = 0 if frac > 0.6 else (1 if frac > 0.3 else 2)
	if np != phase:
		phase = np
		_phase_change()
	if p.dead:
		_phys(dt, 0.0)
		_anim_boss(dt)
		return
	if has_status("stun") or has_status("freeze"):
		_phys(dt, 0.0)
		_anim_boss(dt)
		return
	if move == "":
		idle_t -= dt
		var dx := p.position.x - position.x
		facing = int(sign(dx)) if abs(dx) > 4.0 else facing
		var tv := 0.0
		if abs(dx) > 90.0 and not flying: tv = facing * speed * (1.3 if phase > 0 else 1.0)
		if flying:
			var tgt := Vector2(p.position.x - facing * 90.0, arena.position.y + 70.0 + sin(anim_t * 1.5) * 20.0)
			vel = vel.lerp((tgt - center()).limit_length(120.0), clampf(2.0 * dt, 0.0, 1.0))
			move_body(dt)
		else:
			_phys(dt, tv)
		if idle_t <= 0.0: _pick_move()
	else:
		mt += dt
		call("_m_" + move, dt, p)
	if head_on: _head_step(dt, p)
	_anim_boss(dt)

func _pick_move() -> void:
	var list: Array = PHASES[id][phase]
	var opts := []
	for m in list:
		if m != last_move: opts.append(m)
	if opts.is_empty(): opts = list
	if id == "aqqala" and head_on: opts.erase("head")
	move = opts[randi() % opts.size()]
	if not has_method("_m_" + move): move = "volley"
	last_move = move
	mt = 0.0
	ms = 0
	counter = 0

func _end_move(rest := 1.0) -> void:
	move = ""
	idle_t = rest * (0.75 if phase == phase_count - 1 else 1.0)
	if int(G.run.get("zhuldyz", 0)) >= 5 and phase == phase_count - 1: idle_t *= 0.8

func _telegraph(t := 0.0) -> void:
	excl = max(excl, t if t > 0.0 else 0.6)
	Snd.play("boss_telegraph", -4.0)

func _phase_change() -> void:
	Snd.play("boss_roar")
	level.shake(8)
	level.do_hitstop(0.15)
	level.fx.ring(center(), 10, 120, Color("f4f6fb"), 0.5, 4.0)
	level.hud.toast("%s — фаза %d" % [data["name"], phase + 1])
	move = ""
	idle_t = 1.0
	if id == "zhalmauyz" and phase == 1:
		var t2: Texture2D = G.tex("res://assets/sprites/bosses/zhalmauyz_p2.png")
		if t2 and spr:
			spr.texture = t2
			var k := 140.0 / t2.get_height()
			spr.scale = Vector2(k, k)
			spr.offset = Vector2(-t2.get_width() * 0.5, -t2.get_height())
		hh = 90.0
		hw = 30.0
	if id == "aidahar" or id == "kokzhal": speed *= 1.3

# ------------------------------------------------------------------ общие помощники
func _proj(kind: String, pos: Vector2, v: Vector2, d := -1.0) -> Projectile:
	var pr := Projectile.make(kind, self, {}, dmg if d < 0.0 else d)
	pr.position = pos
	pr.vel = v
	level.add_proj(pr)
	return pr

func _arc_to(from: Vector2, to: Vector2, g: float, tf: float) -> Vector2:
	var d := to - from
	return Vector2(d.x / tf, d.y / tf - 0.5 * g * tf)

func _contact(p: Player, mult := 1.0) -> void:
	if not hit_done and rect().intersects(p.rect()):
		hit_done = true
		if p.take_damage(dmg * mult, self):
			p.vel = Vector2(sign(p.position.x - position.x) * 240.0, -200.0)

# ------------------------------------------------------------------ Аққала
func _m_volley(dt: float, p: Player) -> void:
	_phys(dt, 0.0)
	if ms == 0:
		_telegraph(0.6)
		ms = 1
	elif ms == 1 and mt > 0.6:
		ms = 2
		Snd.play("asyk_throw", 0.0, 0.6)
		var n := 3 if phase == 0 else 5
		for i in n:
			var tgt := p.position + Vector2((i - n / 2) * 36.0, 0)
			var from := center() + Vector2(facing * 20.0, -hh * 0.3)
			_proj("snowball", from, _arc_to(from, tgt, 500.0, 0.75 + i * 0.07))
	elif ms == 2 and mt > 1.0:
		_end_move(1.0)

func _m_roll(dt: float, p: Player) -> void:
	if ms == 0:
		_telegraph(0.8)
		attack_dir = facing
		ms = 1
		_phys(dt, 0.0)
	elif ms == 1:
		_phys(dt, 0.0)
		body.position.x = randf_range(-2, 2)
		if mt > 0.8:
			ms = 2
			mt = 0.0
			hit_done = false
			Snd.play("roll", 0.0, 0.5)
	elif ms == 2:
		vel.x = attack_dir * 300.0
		apply_gravity(dt)
		move_body(dt)
		_contact(p)
		if randf() < 0.8: level.fx.particle(position + Vector2(-attack_dir * hw, -4), Vector2(-attack_dir * 60, -50), Color("f4f6fb"), 0.4, 2.0, 200)
		if on_wall != 0 or mt > 3.0:
			level.shake(7)
			Snd.play("dive_impact", 0.0, 0.7)
			level.fx.burst(position + Vector2(attack_dir * hw, -hh * 0.5), 30, Color("f4f6fb"), 160, 0.6, 300, 2.0, 0.4)
			for i in 4:
				var x := arena.position.x + randf() * arena.size.x
				_proj("icicle", Vector2(x, arena.position.y + 4), Vector2.ZERO)
			add_status("stun", 1.2)
			vel.x = 0.0
			_end_move(0.8)

func _m_slam(dt: float, p: Player) -> void:
	if ms == 0:
		_telegraph(0.6)
		ms = 1
		_phys(dt, 0.0)
	elif ms == 1:
		_phys(dt, 0.0)
		if mt > 0.6:
			ms = 2
			mt = 0.0
			hit_done = false
			var dx := clampf(p.position.x - position.x, -260.0, 260.0)
			vel = Vector2(dx / 0.9, -520.0)
			on_floor = false
			Snd.play("jump", 0.0, 0.5)
	elif ms == 2:
		apply_gravity(dt, 1.2)
		move_body(dt)
		_contact(p)
		if on_floor and mt > 0.2:
			ms = 3
			mt = 0.0
			level.shake(9)
			Snd.play("dive_impact", 2.0, 0.6)
			G.vibrate(40)
			level.fx.ring(position, 10, 80, Color("f4f6fb"), 0.4, 3.0)
			for d in [-1, 1]:
				var w := _proj("shockwave", position + Vector2(d * (hw + 4.0), -2.0), Vector2(d * 230.0, 0))
				w.life = 1.6
			vel.x = 0.0
	elif ms == 3:
		_phys(dt, 0.0)
		if mt > 0.9: _end_move(0.6)

func _m_blizzard(dt: float, p: Player) -> void:
	_phys(dt, 0.0)
	if ms == 0:
		_telegraph(0.8)
		Snd.play("boss_roar", -2.0, 1.2)
		ms = 1
	elif ms == 1 and mt > 0.8:
		counter += 1
		if counter % 8 == 0:
			var x := p.position.x + randf_range(-60, 60) if randf() < 0.5 else arena.position.x + randf() * arena.size.x
			var ic := _proj("icicle", Vector2(x, arena.position.y + 2), Vector2.ZERO, dmg * 0.8)
			ic.grav = 700.0
			level.fx.particle(Vector2(x, _floor_y() - 2), Vector2.ZERO, Color(0.66, 0.9, 0.94, 0.6), 0.5, 3.0, 0)
		if randf() < 0.6:
			level.fx.particle(Vector2(arena.position.x + randf() * arena.size.x, arena.position.y), Vector2(randf_range(-40, -10), 90), Color("f4f6fb"), 2.0, 1.0, 0)
		if mt > 4.5: _end_move(1.0)

func _m_head(dt: float, p: Player) -> void:
	_phys(dt, 0.0)
	if ms == 0:
		_telegraph(0.7)
		ms = 1
	elif ms == 1 and mt > 0.7:
		if head:
			head_on = true
			head_pos = head.global_position
			head_vel = Vector2(0, -120)
			head_dives = 0
			counter = 0
			head.top_level = true
			head.global_position = head_pos
			Snd.play("boss_roar", -4.0, 1.5)
		_end_move(1.2)

func _head_step(dt: float, p: Player) -> void:
	counter += 1
	var target := p.center() + Vector2(0, -70)
	var t_cycle := fmod(anim_t, 2.2)
	if t_cycle < 1.4:
		head_vel = head_vel.lerp((target - head_pos).limit_length(150.0), clampf(3.0 * dt, 0.0, 1.0))
	elif t_cycle < 1.45:
		head_vel = (p.center() - head_pos).normalized() * 330.0
		Snd.play("whip_crack", -6.0, 0.7)
	head_pos += head_vel * dt
	head.global_position = head_pos
	head.rotation += dt * 6.0
	var hr := Rect2(head_pos - Vector2(14, 14), Vector2(28, 28))
	if hr.intersects(p.rect()) and t_cycle >= 1.4:
		p.take_damage(dmg * 0.7, self)
	if randf() < 0.4: level.fx.particle(head_pos, Vector2.ZERO, Color("f4f6fb"), 0.4, 2.0, 50)
	# атаки по голове тоже ранят босса
	if p.state == Player.S_ATTACK and int(p.atk.get("phase", 0)) == 1:
		var r := p._hitbox(p.atk["def"])
		if r.intersects(hr) and not p.atk["hit"].has(head):
			p.atk["hit"][head] = true
			take_hit(Combat.base_dmg(p.atk["it"], int(p.atk["idx"])) * Combat.item_mult(p.atk["it"], p), false, Vector2.ZERO, {})
			level.do_hitstop(0.05)
	if anim_t > 0 and counter > 60 * 7:
		# голова возвращается
		head_on = false
		head.top_level = false
		head.rotation = 0.0
		var k := vis_h / float(tex.get_height())
		var hgt := int(tex.get_height() * 0.34)
		head.position = Vector2(0, -(tex.get_height() - hgt) * k - hgt * k * 0.5)
		level.fx.snow_puff(head.global_position, 14)

# ------------------------------------------------------------------ общие приёмы других боссов
func _m_club(dt: float, p: Player) -> void:
	_m_slam(dt, p)

func _m_rocks(dt: float, p: Player) -> void:
	_m_volley(dt, p)

func _m_stomp(dt: float, p: Player) -> void:
	_phys(dt, 0.0)
	if ms == 0:
		_telegraph(0.7)
		ms = 1
	elif ms == 1 and mt > 0.7:
		ms = 2
		level.shake(8)
		Snd.play("dive_impact", 0.0, 0.5)
		for i in 6 + phase * 2:
			var x := arena.position.x + randf() * arena.size.x
			_proj("icicle", Vector2(x, arena.position.y + 2), Vector2.ZERO, dmg * 0.8)
	elif ms == 2 and mt > 1.6:
		_end_move(0.8)

func _m_dash(dt: float, p: Player) -> void:
	_m_roll(dt, p)

func _m_dash3(dt: float, p: Player) -> void:
	if counter >= 3:
		_end_move(1.0)
		return
	if ms == 0:
		_telegraph(0.45)
		attack_dir = int(sign(p.position.x - position.x)) if p.position.x != position.x else facing
		facing = attack_dir
		ms = 1
	if ms == 1:
		_phys(dt, 0.0)
	if ms == 1 and mt > 0.45:
		ms = 2
		mt = 0.0
		hit_done = false
	elif ms == 2:
		vel.x = attack_dir * 380.0
		apply_gravity(dt)
		move_body(dt)
		_contact(p)
		if on_wall != 0 or mt > 0.7:
			vel.x = 0.0
			counter += 1
			ms = 0
			mt = 0.0

func _m_rage(dt: float, p: Player) -> void:
	if counter >= 3:
		_end_move(1.2)
		return
	_m_slam(dt, p)
	if move == "":
		move = "rage"
		counter += 1
		ms = 0
		mt = 0.0

func _m_bite(dt: float, p: Player) -> void:
	_m_slam(dt, p)

func _m_howl(dt: float, p: Player) -> void:
	_phys(dt, 0.0)
	if ms == 0:
		_telegraph(0.8)
		ms = 1
	elif ms == 1 and mt > 0.8:
		ms = 2
		Snd.play("boss_roar", 0.0, 1.4)
		var pool = level._enemy_pool(false)
		for i in 2:
			if pool.is_empty(): break
			var e = level.add_enemy(pool[randi() % pool.size()], Vector2(arena.position.x + 40 + i * (arena.size.x - 80), _floor_y()))
			e.aggro_forced = true
			level.fx.snow_puff(e.center(), 12)
	elif ms == 2 and mt > 1.4:
		_end_move(1.0)

func _m_claw_dash(dt: float, p: Player) -> void:
	_m_dash3(dt, p)

func _m_blink(dt: float, p: Player) -> void:
	_phys(dt, 0.0)
	if ms == 0:
		_telegraph(0.5)
		ms = 1
	elif ms == 1 and mt > 0.5:
		ms = 2
		level.fx.burst(center(), 20, Color("9550a8"), 120, 0.4, 0, 1.0, 0.0)
		position.x = clampf(p.position.x - p.facing * 40.0, arena.position.x + hw, arena.end.x - hw)
		position.y = _floor_y()
		facing = int(sign(p.position.x - position.x)) if p.position.x != position.x else facing
		level.fx.burst(center(), 20, Color("9550a8"), 120, 0.4, 0, 1.0, 0.0)
		Snd.play("teleport")
		mt = 0.0
	elif ms == 2:
		if mt > 0.35 and not hit_done:
			hit_done = true
			var r := Rect2(position.x + (0.0 if facing > 0 else -50.0), position.y - 40, 50, 40)
			level.fx.trail(PackedVector2Array([Vector2(position.x, position.y - 40), Vector2(position.x + facing * 50, position.y - 20), Vector2(position.x, position.y - 4)]), Color(1, 0.8, 0.5, 0.8), 0.15)
			if r.intersects(p.rect()): p.take_damage(dmg, self)
		if mt > 0.9: _end_move(0.8)

func _m_fan(dt: float, p: Player) -> void:
	_phys(dt, 0.0)
	if ms == 0:
		_telegraph(0.6)
		ms = 1
	elif ms == 1 and mt > 0.6:
		ms = 2
		var base := (p.center() - center()).angle()
		for i in 5:
			var a := base + (i - 2) * 0.22
			_proj("ice_arrow", center(), Vector2(cos(a), sin(a)) * 230.0, dmg * 0.7)
		Snd.play("whip_crack")
	elif ms == 2 and mt > 1.0:
		_end_move(1.0)

func _m_mirage(dt: float, p: Player) -> void:
	_m_fan(dt, p)

func _m_whirl(dt: float, p: Player) -> void:
	_m_dash3(dt, p)

func _m_wind(dt: float, p: Player) -> void:
	if ms == 0:
		_telegraph(0.6)
		ms = 1
	elif ms == 1 and mt > 0.6:
		var dir: float = sign(p.position.x - position.x)
		p.vel.x += dir * 900.0 * dt
		if randf() < 0.8: level.fx.particle(Vector2(arena.position.x + randf() * arena.size.x, arena.position.y + randf() * arena.size.y), Vector2(dir * 300, 0), Color(1, 1, 1, 0.6), 0.5, 1.0, 0)
		if mt > 3.0: _end_move(1.0)
	if flying:
		vel = vel.lerp(Vector2.ZERO, clampf(3.0 * dt, 0.0, 1.0))
		move_body(dt)
	else:
		_phys(dt, 0.0)

func _m_spears(dt: float, p: Player) -> void:
	_m_stomp(dt, p)

func _m_tornado(dt: float, p: Player) -> void:
	_m_dash3(dt, p)

func _m_tornado2(dt: float, p: Player) -> void:
	_m_dash3(dt, p)

func _m_whiteout(dt: float, p: Player) -> void:
	_m_blizzard(dt, p)

func _m_maw(dt: float, p: Player) -> void:
	_m_fan(dt, p)

func _m_breath(dt: float, p: Player) -> void:
	_m_fan(dt, p)

func _m_tail(dt: float, p: Player) -> void:
	_m_blink(dt, p)

func _m_clouds(dt: float, p: Player) -> void:
	_m_volley(dt, p)

func _m_dive(dt: float, p: Player) -> void:
	_m_slam(dt, p)

func _m_hail(dt: float, p: Player) -> void:
	_m_blizzard(dt, p)

func _m_spikes(dt: float, p: Player) -> void:
	_phys(dt, 0.0)
	if ms == 0:
		_telegraph(0.6)
		ms = 1
	elif ms == 1 and mt > 0.6:
		ms = 2
		for i in 3 + phase:
			var gp := _ground_below(p.center() + Vector2((i - 1) * 40.0, 0))
			_proj("ground_spike", gp, Vector2.ZERO)
	elif ms == 2 and mt > 1.6:
		_end_move(0.8)

func _m_cauldron(dt: float, p: Player) -> void:
	_m_volley(dt, p)

func _m_broom(dt: float, p: Player) -> void:
	_m_roll(dt, p)

func _m_heads(dt: float, p: Player) -> void:
	_m_fan(dt, p)

func _m_collapse(dt: float, p: Player) -> void:
	_m_stomp(dt, p)

# ------------------------------------------------------------------ урон и смерть
func take_hit(amount: float, crit: bool, kb: Vector2, ctx: Dictionary) -> float:
	if dead: return 0.0
	var d := amount
	hp -= d
	flash = 0.08
	level.fx.number(center() + Vector2(randf_range(-10, 10), -hh * 0.5), d, crit)
	level.fx.burst(center() + Vector2(randf_range(-hw, hw), randf_range(-hh * 0.3, hh * 0.3)), 5, Color("f4f6fb"), 100, 0.35, 300, 1.0, 0.3)
	Snd.play("hit_ice_shatter" if crit else "hit_flesh", -4.0, 0.8, 0.1)
	if has_status("freeze"): status.erase("freeze")
	level.hud.boss_hit()
	if hp <= 0.0: die(true)
	return d

func die(reward: bool) -> void:
	if dead: return
	dead = true
	hp = 0.0
	if head_on and head: head.queue_free()
	Snd.play("boss_roar", 2.0, 0.7)
	Snd.play("enemy_death_snow", 2.0, 0.6)
	if tex:
		level.fx.crumble(tex, center(), facing < 0, vis_h / float(tex.get_height()), 3)
	level.fx.burst(center(), 80, Color("f4f6fb"), 260, 1.5, 300, 2.0, 0.6)
	level.fx.ring(center(), 10, 200, Color("fff0a0"), 0.8, 4.0)
	level.on_enemy_killed(self)
	level.on_boss_dead(self)
	removed = true

func _anim_boss(dt: float) -> void:
	if body == null: return
	body.scale.x = float(facing)
	var k := 1.0 + 0.025 * sin(anim_t * 2.5)
	var lean_t := 0.0
	if excl > 0.0:
		k = 1.0 - 0.06 * clampf(excl, 0.0, 1.0)
		lean_t = -0.08
	if move == "roll" and ms == 2: lean_t = 0.25
	if spr: spr.rotation = lerp(spr.rotation, lean_t, clampf(10.0 * dt, 0.0, 1.0))
	body.scale.y = k
	excl = max(0.0, excl - dt)
	var c := Color(1, 1, 1)
	if excl > 0.0 and int(excl * 14.0) % 2 == 0: c = Color(1.5, 0.85, 0.85)
	if flash > 0.0: c = Color(3, 3, 3)
	if has_status("freeze"): c = Color(0.6, 0.85, 1.3)
	body.modulate = c
	if phase > 0 and randf() < 0.3:
		level.fx.particle(center() + Vector2(randf_range(-hw, hw), randf_range(-hh * 0.5, hh * 0.5)), Vector2(0, -30), Color("a8e6f0"), 0.6, 1.0, -10)
	queue_redraw()
