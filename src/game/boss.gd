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
	"zhalmauyz": [["spikes", "cauldron", "broom"], ["heads", "spikes", "heads", "cauldron"], ["spikes", "broom", "blizzard3", "cauldron"]],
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
var alpha_k := 1.0          # прозрачность (телепорт/взлёт)
var spin := false           # вращение (вихрь, хвост)
var beam_y := 0.0
var mark_x := -1.0          # тень пикирования на полу
var heads: Array = []       # Жалмауыз ф.2: семь голов
var collapsed: Array = []   # Жалмауыз ф.3: клетки-провалы с шипами
var melted := false
var forced_move := ""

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
		Enemy.use_tint_shader(body)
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
			# между атаками летающий страж снижается и подлетает ближе — окно для ближнего боя
			if id == "zhalmauyz": _hover(dt, 60.0)
			else: _hover(dt, 20.0, 46.0, 220.0)
		else:
			_phys(dt, tv)
		if idle_t <= 0.0: _pick_move()
	else:
		mt += dt
		call("_m_" + move, dt, p)
	if head_on: _head_step(dt, p)
	if id == "zhalmauyz":
		if phase == 1: _heads_step(dt, p)
		if phase == 2 and not melted and level.hud.spring_timer > 0.0:
			level.hud.spring_timer -= dt
			if level.hud.spring_timer <= 0.0: _melt_arena()
	_anim_boss(dt)

func _pick_move() -> void:
	if forced_move != "":
		move = forced_move
		forced_move = ""
		last_move = move
		mt = 0.0
		ms = 0
		counter = 0
		return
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
	if flying and id != "zhalmauyz": idle_t += 0.6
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
	_clear_clones()
	spin = false
	alpha_k = 1.0
	collide_world = true
	if id == "zhalmauyz" and phase == 1:
		# семиглавая: новая картинка, семь голов дугой над телом
		var t2: Texture2D = G.tex("res://assets/sprites/bosses/zhalmauyz_p2.png")
		if t2 and spr:
			spr.texture = t2
			var k := 140.0 / t2.get_height()
			spr.scale = Vector2(k, k)
			spr.offset = Vector2(-t2.get_width() * 0.5, -t2.get_height())
		hh = 90.0
		hw = 30.0
		heads = []
		for i in 7:
			var a := lerpf(-PI * 0.92, -PI * 0.08, i / 6.0)
			heads.append({"off": Vector2(cos(a) * 48.0, -hh * 0.62 + sin(a) * 40.0), "hp": max_hp * 0.05, "alive": true, "glow": 0.0})
		level.fx.burst(center(), 60, Color("9550a8"), 220, 1.0, 0, 2.0, 0.3)
	if id == "zhalmauyz" and phase == 2:
		# вихрь зимы: снова старуха, но в воздухе, в кольце бурана
		if tex and spr:
			spr.texture = tex
			var k3 := vis_h / float(tex.get_height())
			spr.scale = Vector2(k3, k3)
			spr.offset = Vector2(-tex.get_width() * 0.5, -tex.get_height())
		heads = []
		hh = 70.0
		hw = 16.0
		flying = true
		forced_move = "collapse"
		idle_t = 0.5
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

# ------------------------------------------------------------------ помощники приёмов
func _face(p: Player) -> void:
	if abs(p.position.x - position.x) > 4.0:
		facing = int(sign(p.position.x - position.x))

func _hurt_rect(r: Rect2, p: Player, mult := 1.0, st := []) -> bool:
	if r.intersects(p.rect()):
		if p.take_damage(dmg * mult, self):
			for s in st: p.add_status(s[0], s[1], s[2] if s.size() > 2 else 1.0)
			return true
	return false

func _front_rect(w: float, h: float) -> Rect2:
	return Rect2(position.x + (0.0 if facing > 0 else -w), position.y - h, w, h)

## Сосулька/копьё с потолка с тенью-меткой на полу.
func _sky_icicle(x: float, delay: float, d := -1.0) -> Projectile:
	x = clampf(x, arena.position.x + 6.0, arena.end.x - 6.0)
	var ic := _proj("icicle", Vector2(x, arena.position.y + 6.0), Vector2.ZERO, dmg * 0.8 if d < 0.0 else d)
	ic.set_delay(delay)
	ic.marker_y = _floor_y()
	return ic

func _shockwaves(dirs: Array, spd := 250.0, life := 1.8) -> void:
	for d in dirs:
		var w := _proj("shockwave", position + Vector2(d * (hw + 6.0), -2.0), Vector2(d * spd, 0))
		w.life = life

func _slam_fx(x: float, power := 9.0) -> void:
	level.shake(power)
	Snd.play("dive_impact", 2.0, 0.55)
	G.vibrate(35)
	level.fx.burst(Vector2(x, _floor_y() - 2.0), 22, Color("f4f6fb"), 160, 0.5, 400, 2.0, 0.4)
	level.fx.ring(Vector2(x, _floor_y() - 2.0), 8, 70, Color("f4f6fb"), 0.35, 3.0)

## Парение летающих боссов над героиней.
func _hover(dt: float, lift := 46.0, off := 90.0, spd := 130.0) -> void:
	## lift — высота «ног» босса над полом: в прыжке героиня достаёт до него; off — дистанция до неё
	var p: Player = level.player
	var tgt := Vector2(clampf(p.position.x - facing * off, arena.position.x + hw, arena.end.x - hw),
		_floor_y() - lift + sin(anim_t * 1.5) * 12.0)
	vel = vel.lerp((tgt - position).limit_length(spd), clampf((2.5 if spd <= 130.0 else 5.0) * dt, 0.0, 1.0))
	move_body(dt)

## Летающий страж после выпущенной атаки снижается к героине — окно для ответа ближним боем
func _hover_punish(dt: float) -> void:
	_hover(dt, 24.0, 52.0, 220.0)

# ------------------------------------------------------------------ Дәу — великан соляных копей
func _m_club(dt: float, p: Player) -> void:
	## замах дубиной → удар перед собой + ударная волна (ф.2+: в обе стороны)
	_phys(dt, 0.0)
	if ms == 0:
		_face(p)
		_telegraph(0.75)
		lean = -0.25
		ms = 1
	elif ms == 1 and mt > 0.75:
		ms = 2
		mt = 0.0
		lean = 0.3
		_hurt_rect(_front_rect(96.0, 74.0), p, 1.2)
		_slam_fx(position.x + facing * 60.0)
		_shockwaves([facing] if phase == 0 else [-1, 1])
	elif ms == 2 and mt > 1.0:
		lean = 0.0
		_end_move(0.7)

func _m_rocks(dt: float, p: Player) -> void:
	## бросок глыб соли по дуге: при ударе о землю разлетаются осколками
	_phys(dt, 0.0)
	if ms == 0:
		_face(p)
		_telegraph(0.65)
		lean = -0.2
		ms = 1
	elif ms == 1 and mt > 0.65:
		ms = 2
		lean = 0.2
		Snd.play("heavy_swing", 0.0, 0.6)
		var n: int = 2 + min(phase, 1)
		for i in n:
			var tgt := Vector2(p.position.x + (i - (n - 1) * 0.5) * 70.0, _floor_y())
			var from := center() + Vector2(facing * 20.0, -hh * 0.4)
			var b := _proj("boulder", from, _arc_to(from, tgt, 600.0, 0.9 + i * 0.12))
			b.grav = 600.0
			b.radius = 10.0
			b.ctx["shards"] = true
	elif ms == 2 and mt > 1.1:
		lean = 0.0
		_end_move(0.9)

func _m_stomp(dt: float, p: Player) -> void:
	## топот: с потолка копей падают сталактиты (тени на полу — куда упадут)
	_phys(dt, 0.0)
	if ms == 0:
		_telegraph(0.7)
		ms = 1
		sq = Vector2(1.05, 0.92)
	elif ms == 1 and mt > 0.7:
		ms = 2
		_slam_fx(position.x, 10.0)
		var n := 6 + phase * 2
		for i in n:
			var x := arena.position.x + 20.0 + randf() * (arena.size.x - 40.0)
			if i == 0: x = p.position.x
			_sky_icicle(x, 0.55 + randf() * 0.6)
	elif ms == 2 and mt > 1.8:
		_end_move(0.7)

func _m_dash(dt: float, p: Player) -> void:
	## ф.2+: рывок плечом через арену; удар о стену — оглушён, с потолка сыплется соль
	if ms == 0:
		_face(p)
		attack_dir = facing
		_telegraph(0.8)
		ms = 1
		_phys(dt, 0.0)
	elif ms == 1:
		_phys(dt, 0.0)
		if randf() < 0.5: level.fx.particle(position + Vector2(-attack_dir * hw, -2), Vector2(-attack_dir * 80, -40), Color("e6d8d0"), 0.4, 2.0, 300)
		if mt > 0.8:
			ms = 2
			mt = 0.0
			hit_done = false
			lean = 0.3
			Snd.play("roll", 0.0, 0.45)
	elif ms == 2:
		vel.x = attack_dir * 340.0
		apply_gravity(dt)
		move_body(dt)
		_contact(p, 1.3)
		if randf() < 0.6: level.fx.particle(position + Vector2(-attack_dir * hw, -2), Vector2(-attack_dir * 60, -50), Color("f2e6ee"), 0.4, 2.0, 300)
		if on_wall != 0 or mt > 3.0:
			_slam_fx(position.x + attack_dir * hw, 10.0)
			for i in 3: _sky_icicle(arena.position.x + randf() * arena.size.x, 0.4 + randf() * 0.5)
			add_status("stun", 1.3)
			vel.x = 0.0
			lean = 0.0
			_end_move(0.6)

func _m_rage(dt: float, p: Player) -> void:
	## ф.3: ярость — три удара дубиной подряд с шагом к героине; последний — волны в обе стороны
	if counter >= 3:
		lean = 0.0
		_end_move(1.2)
		return
	if ms == 0:
		_face(p)
		_telegraph(0.45)
		lean = -0.25
		ms = 1
		mt = 0.0
		_phys(dt, 0.0)
	elif ms == 1:
		_phys(dt, facing * 70.0)
		if mt > 0.45:
			ms = 2
			mt = 0.0
			lean = 0.3
			_hurt_rect(_front_rect(100.0, 74.0), p, 1.1)
			_slam_fx(position.x + facing * 60.0, 8.0)
			_shockwaves([-1, 1] if counter == 2 else [facing], 260.0, 1.5)
	elif ms == 2:
		_phys(dt, 0.0)
		if mt > 0.35:
			counter += 1
			ms = 0
			mt = 0.0

# ------------------------------------------------------------------ Жезтырнақ — медные когти
func _m_claw_dash(dt: float, p: Player) -> void:
	## рывок с когтями: ф.1 — один, ф.2 — два, ф.3 — три подряд
	var n := 1 + phase
	if counter >= n:
		lean = 0.0
		_end_move(0.9)
		return
	var wind := 0.5 if counter == 0 else 0.32
	if ms == 0:
		_face(p)
		attack_dir = facing
		_telegraph(wind)
		ms = 1
		mt = 0.0
		level.fx.sparks(center() + Vector2(facing * 12, -6), Vector2(facing, -0.3), 6, Color("e0a060"))
		Snd.play("whip_crack", -6.0, 1.6)
	if ms == 1:
		_phys(dt, 0.0)
		if mt > wind:
			ms = 2
			mt = 0.0
			hit_done = false
			lean = 0.35
			Snd.play("slash2", 0.0, 0.8)
	elif ms == 2:
		vel.x = attack_dir * 430.0
		apply_gravity(dt)
		move_body(dt)
		_contact(p, 1.0)
		if randf() < 0.7: level.fx.particle(center() + Vector2(randf_range(-hw, hw), randf_range(-10, 10)), Vector2(-attack_dir * 40, 0), Color(0.88, 0.56, 0.29, 0.7), 0.25, 2.0, 0)
		if on_wall != 0 or mt > 0.38:
			vel.x = 0.0
			lean = 0.0
			counter += 1
			ms = 0
			mt = 0.0

func _m_blink(dt: float, p: Player) -> void:
	## телепорт за спину: исчезает в дыму, появляется позади и бьёт когтями
	_phys(dt, 0.0)
	if ms == 0:
		_telegraph(0.5)
		ms = 1
	elif ms == 1 and mt > 0.5:
		ms = 2
		mt = 0.0
		level.fx.burst(center(), 20, Color("9550a8"), 120, 0.4, 0, 1.0, 0.0)
		alpha_k = 0.0
		Snd.play("teleport")
	elif ms == 2 and mt > 0.3:
		ms = 3
		mt = 0.0
		position.x = clampf(p.position.x - p.facing * 44.0, arena.position.x + hw, arena.end.x - hw)
		position.y = _floor_y()
		_face(p)
		alpha_k = 1.0
		level.fx.burst(center(), 20, Color("9550a8"), 120, 0.4, 0, 1.0, 0.0)
		_telegraph(0.35)
	elif ms == 3:
		if mt > 0.35 and not hit_done:
			hit_done = true
			lean = 0.3
			level.fx.trail(PackedVector2Array([Vector2(position.x, position.y - 44), Vector2(position.x + facing * 52, position.y - 22), Vector2(position.x, position.y - 4)]), Color(1, 0.75, 0.45, 0.85), 0.15, 3.0)
			Snd.play("slash3_heavy", -2.0, 1.2)
			_hurt_rect(_front_rect(54.0, 46.0), p, 1.0)
		if mt > 0.9:
			hit_done = false
			lean = 0.0
			_end_move(0.8)

func _fan_claws(p: Player, n: int, off := 0.0) -> void:
	var base := (p.center() - center()).angle() + off
	for i in n:
		var a := base + (i - (n - 1) * 0.5) * 0.22
		_proj("claw", center() + Vector2(facing * 10, -10), Vector2(cos(a), sin(a)) * 250.0, dmg * 0.7)
	Snd.play("whip_crack", -2.0, 1.3)

func _m_fan(dt: float, p: Player) -> void:
	## веер медных когтей: ф.1 — 3, далее 5; в ф.3 — второй веер со сдвигом
	_phys(dt, 0.0)
	if ms == 0:
		_face(p)
		_telegraph(0.6)
		lean = -0.15
		ms = 1
	elif ms == 1 and mt > 0.6:
		_fan_claws(p, 3 if phase == 0 else 5)
		ms = 2
		mt = 0.0
		lean = 0.15
	elif ms == 2:
		if phase == 2 and counter == 0 and mt > 0.45:
			counter = 1
			_fan_claws(p, 5, 0.11)
		if mt > 0.95:
			lean = 0.0
			_end_move(0.9)

func _spawn_clones(p: Player) -> void:
	_clear_clones()
	for side in [-1, 1]:
		var c := {"pos": Vector2(clampf(p.position.x + side * 130.0, arena.position.x + hw, arena.end.x - hw), _floor_y()), "alive": true, "hit": false, "dir": 0.0}
		if spr:
			var s := Sprite2D.new()
			s.texture = spr.texture
			s.centered = false
			s.offset = spr.offset
			s.scale = spr.scale
			s.modulate = Color(0.75, 0.6, 1.0, 0.6)
			s.top_level = true
			s.z_index = 9
			s.global_position = c["pos"]
			add_child(s)
			c["spr"] = s
		level.fx.burst(c["pos"] + Vector2(0, -hh * 0.5), 16, Color("9550a8"), 100, 0.4, 0, 1.0, 0.0)
		clones.append(c)

func _clones_step(dt: float, p: Player, dashing: bool) -> void:
	var hb := Rect2()
	var attacking: bool = p.state == Player.S_ATTACK and int(p.atk.get("phase", 0)) == 1
	if attacking: hb = p._hitbox(p.atk["def"])
	for c in clones:
		if not c["alive"]: continue
		if dashing:
			c["pos"].x += float(c["dir"]) * 380.0 * dt
		var cr := Rect2(c["pos"].x - hw, c["pos"].y - hh, hw * 2.0, hh)
		if c.has("spr"):
			(c["spr"] as Sprite2D).global_position = c["pos"]
			(c["spr"] as Sprite2D).scale.x = abs((c["spr"] as Sprite2D).scale.x) * (1.0 if float(c["dir"]) >= 0.0 else -1.0)
		if dashing and not c["hit"] and cr.intersects(p.rect()):
			c["hit"] = true
			p.take_damage(dmg * 0.6, self)
		if attacking and cr.intersects(hb):
			c["alive"] = false
			Snd.play("hit_ice_shatter", -2.0, 1.3)
			level.fx.burst(cr.get_center(), 24, Color("9550a8"), 140, 0.5, 100, 2.0, 0.2)
			if c.has("spr"): (c["spr"] as Sprite2D).queue_free()

func _clear_clones() -> void:
	for c in clones:
		if c.has("spr") and is_instance_valid(c["spr"]): (c["spr"] as Sprite2D).queue_free()
	clones.clear()

func _m_mirage(dt: float, p: Player) -> void:
	## ф.2+: клоны-миражи — два двойника; все трое бросаются на героиню. Клон гибнет от удара.
	if ms == 0:
		_telegraph(0.8)
		ms = 1
		_phys(dt, 0.0)
		Snd.play("teleport", -2.0, 0.8)
		_spawn_clones(p)
	elif ms == 1:
		_phys(dt, 0.0)
		_clones_step(dt, p, false)
		if mt > 0.9:
			ms = 2
			mt = 0.0
			hit_done = false
			_face(p)
			attack_dir = facing
			lean = 0.35
			for c in clones: c["dir"] = sign(p.position.x - c["pos"].x)
			Snd.play("slash2", 0.0, 0.7)
	elif ms == 2:
		vel.x = attack_dir * 380.0
		apply_gravity(dt)
		move_body(dt)
		_contact(p)
		_clones_step(dt, p, true)
		if mt > 0.6 or on_wall != 0:
			vel.x = 0.0
			lean = 0.0
			for c in clones:
				if c["alive"]: level.fx.burst(c["pos"] + Vector2(0, -hh * 0.5), 12, Color("9550a8"), 90, 0.4, 0, 1.0, 0.0)
			_clear_clones()
			_end_move(1.0)

func _m_whirl(dt: float, p: Player) -> void:
	## ф.3: вихрь когтей — крутится и преследует, разбрасывая когти; потом головокружение
	if ms == 0:
		_telegraph(0.7)
		ms = 1
		_phys(dt, 0.0)
		Snd.play("boss_roar", -4.0, 1.3)
	elif ms == 1:
		_phys(dt, 0.0)
		if mt > 0.7:
			ms = 2
			mt = 0.0
			counter = 0
	elif ms == 2:
		_face(p)
		_phys(dt, facing * 150.0)
		spin = true
		if fmod(mt, 0.35) < dt: hit_done = false
		_contact(p, 0.6)
		if fmod(mt, 0.8) < dt:
			for i in 8:
				var a := i * TAU / 8.0 + mt
				_proj("claw", center(), Vector2(cos(a), sin(a)) * 170.0, dmg * 0.5)
			Snd.play("whip_crack", -6.0, 1.5)
		if randf() < 0.8: level.fx.particle(center() + Vector2(randf_range(-20, 20), randf_range(-20, 20)), Vector2(randf_range(-80, 80), -20), Color(0.88, 0.56, 0.29, 0.7), 0.3, 2.0, 0)
		if mt > 3.0:
			ms = 3
			mt = 0.0
			spin = false
			add_status("stun", 1.4)
	elif ms == 3:
		_phys(dt, 0.0)
		if mt > 0.2: _end_move(0.6)

# ------------------------------------------------------------------ Ақ Боран — дух бурана
func _m_wind(dt: float, p: Player) -> void:
	## ветер: вдох-телеграф, затем поток сносит героиню; в потоке летят ледышки
	_hover(dt)
	if ms == 0:
		_face(p)
		_telegraph(0.7)
		ms = 1
		Snd.play("boss_roar", -6.0, 1.6)
	elif ms == 1 and mt > 0.7:
		var dir := float(facing)
		if not p.is_invuln() and p.state != Player.S_HANG and p.state != Player.S_LADDER:
			p.push.x += dir * (95.0 if p.on_floor else 70.0)
		if randf() < 0.9:
			level.fx.particle(Vector2(arena.position.x + randf() * arena.size.x, arena.position.y + randf() * arena.size.y), Vector2(dir * 320, randf_range(-20, 20)), Color(1, 1, 1, 0.6), 0.6, 1.0, 0)
		counter += 1
		if counter % 28 == 0:
			var from := Vector2(arena.position.x + 4.0 if dir > 0 else arena.end.x - 4.0, p.center().y + randf_range(-40, 20))
			_proj("shard", from, Vector2(dir * 260.0, randf_range(-20, 20)), dmg * 0.4).grav = 0.0
		if mt > 3.4: _end_move(1.0)

func _m_spears(dt: float, p: Player) -> void:
	## ледяные копья с неба: тени-метки на полу, затем падение (после броска — снижается)
	if ms == 2: _hover_punish(dt)
	else: _hover(dt)
	if ms == 0:
		_telegraph(0.6)
		ms = 1
	elif ms == 1 and mt > 0.6:
		ms = 2
		var n := 5 + phase * 2
		for i in n:
			var x := p.position.x + (i - n / 2) * 46.0 + randf_range(-8, 8)
			var sp := _sky_icicle(x, 0.7 + i * 0.07, dmg * 0.9)
			sp.big = true
			sp.radius = 6.0
	elif ms == 2 and mt > 1.9:
		_end_move(0.9)

func _tornado(x: float, dir: float) -> void:
	var t := _proj("tornado", Vector2(clampf(x, arena.position.x + 16.0, arena.end.x - 16.0), _floor_y() - 1.0), Vector2(dir * 60.0, 0), dmg * 0.7)
	t.life = 4.5 + phase
	Snd.play("whip_crack", -4.0, 0.5)

func _m_tornado(dt: float, p: Player) -> void:
	## смерч ползёт по полу за героиней (выпустив его, страж снижается)
	if ms == 2: _hover_punish(dt)
	else: _hover(dt)
	if ms == 0:
		_telegraph(0.7)
		ms = 1
	elif ms == 1 and mt > 0.7:
		ms = 2
		_tornado(position.x, sign(p.position.x - position.x))
	elif ms == 2 and mt > 1.6:
		_end_move(1.0)

func _m_tornado2(dt: float, p: Player) -> void:
	## ф.3: два смерча с краёв арены навстречу друг другу (выпустив их, страж снижается)
	if ms == 2: _hover_punish(dt)
	else: _hover(dt)
	if ms == 0:
		_telegraph(0.8)
		ms = 1
	elif ms == 1 and mt > 0.8:
		ms = 2
		_tornado(arena.position.x + 20.0, 1.0)
		_tornado(arena.end.x - 20.0, -1.0)
	elif ms == 2 and mt > 2.0:
		_end_move(1.0)

func _m_whiteout(dt: float, p: Player) -> void:
	## ф.2+: буран — видимость падает, из мглы летят снежки (страж высоко, но в прыжке достать можно)
	_hover(dt, 58.0, 70.0)
	if ms == 0:
		_telegraph(0.8)
		ms = 1
		Snd.play("boss_roar", -2.0, 1.1)
	elif ms == 1 and mt > 0.8:
		level.hud.whiteout = max(level.hud.whiteout, 5.0)
		ms = 2
		mt = 0.0
	elif ms == 2:
		if fmod(mt, 0.75) < dt:
			var side := -1.0 if randf() < 0.5 else 1.0
			var from := p.center() + Vector2(side * 200.0, -70.0 - randf() * 30.0)
			_proj("snowball", from, _arc_to(from, p.center(), 500.0, 0.9), dmg * 0.6)
		if mt > 4.5: _end_move(0.8)

# ------------------------------------------------------------------ Көкжал — вожак волков
func _m_bite(dt: float, p: Player) -> void:
	## прыжок-укус: присед → прыжок по дуге → укус при приземлении (ф.2+: два прыжка)
	var n := 1 if phase == 0 else 2
	if counter >= n:
		_end_move(0.9)
		return
	var wind := 0.55 if counter == 0 else 0.35
	if ms == 0:
		_face(p)
		_telegraph(wind)
		ms = 1
		mt = 0.0
		sq = Vector2(1.1, 0.85)
	if ms == 1:
		_phys(dt, 0.0)
		if mt > wind:
			ms = 2
			mt = 0.0
			hit_done = false
			var dx := clampf(p.position.x - position.x, -300.0, 300.0)
			vel = Vector2(dx / 0.75, -420.0)
			on_floor = false
			lean = 0.3
			Snd.play("boss_roar", -8.0, 1.8)
	elif ms == 2:
		apply_gravity(dt, 1.1)
		move_body(dt)
		_contact(p, 1.1)
		if on_floor and mt > 0.15:
			if not hit_done: _hurt_rect(_front_rect(62.0, 40.0), p, 1.0)
			level.shake(5)
			level.fx.snow_puff(position, 10)
			Snd.play("land", 0.0, 0.6)
			vel.x = 0.0
			lean = 0.0
			ms = 3
			mt = 0.0
	elif ms == 3:
		_phys(dt, 0.0)
		if mt > 0.35:
			counter += 1
			ms = 0
			mt = 0.0

func _m_howl(dt: float, p: Player) -> void:
	## вой: зовёт двух волков стаи
	_phys(dt, 0.0)
	if ms == 0:
		_telegraph(0.8)
		ms = 1
		lean = -0.2
	elif ms == 1 and mt > 0.8:
		ms = 2
		lean = -0.3
		Snd.play("boss_roar", 0.0, 1.4)
		level.shake(4)
		var alive := 0
		for e in level.enemies:
			if not e.dead and not (e is Boss): alive += 1
		var ids: Array = ["aq_qasqyr"] if G.enemies.has("aq_qasqyr") else level._enemy_pool(false)
		for i in (2 if alive < 3 else 0):
			if ids.is_empty(): break
			var x := arena.position.x + 30.0 if i == 0 else arena.end.x - 30.0
			var e2 = level.add_enemy(ids[randi() % ids.size()], Vector2(x, _floor_y()))
			e2.aggro_forced = true
			e2.aggro = true
			level.fx.snow_puff(e2.center(), 12)
	elif ms == 2 and mt > 1.2:
		lean = 0.0
		_end_move(1.0)

func _m_maw(dt: float, p: Player) -> void:
	## ф.2+: ледяная пасть — конус морозного дыхания, замедляет; долгий контакт морозит
	_phys(dt, 0.0)
	var mouth := Vector2(position.x + facing * hw * 0.9, position.y - hh * 0.55)
	if ms == 0:
		_face(p)
		_telegraph(0.8)
		ms = 1
	elif ms == 1:
		if randf() < 0.6: level.fx.particle(mouth, Vector2(facing * 20, -10), Color(0.66, 0.9, 0.94, 0.8), 0.3, 2.0, 0)
		if mt > 0.8:
			ms = 2
			mt = 0.0
			counter = 0
			Snd.play("freeze", 0.0, 0.7)
	elif ms == 2:
		for i in 3:
			var a := randf_range(-0.45, 0.45)
			var dv := Vector2(facing, 0).rotated(a * facing) * randf_range(140.0, 220.0)
			level.fx.particle(mouth, dv, Color(0.85, 0.96, 1.0, 0.8), 0.55, 2.0, 0)
		var to := p.center() - mouth
		var ang: float = abs(wrapf(to.angle() - Vector2(facing, 0.1).angle(), -PI, PI))
		if to.length() < 150.0 and ang < 0.5 and fmod(mt, 0.3) < dt:
			if p.take_damage(dmg * 0.45, self):
				counter += 1
				p.add_status("slow", 1.5)
				if counter >= 2: p.add_status("freeze", 0.8)
		if mt > 1.3: _end_move(1.0)

func _m_dash3(dt: float, p: Player) -> void:
	## тройной рывок
	if counter >= 3:
		lean = 0.0
		_end_move(1.0)
		return
	if ms == 0:
		_telegraph(0.45)
		_face(p)
		attack_dir = facing
		ms = 1
		mt = 0.0
	if ms == 1:
		_phys(dt, 0.0)
		if mt > 0.45:
			ms = 2
			mt = 0.0
			hit_done = false
			lean = 0.3
	elif ms == 2:
		vel.x = attack_dir * 380.0
		apply_gravity(dt)
		move_body(dt)
		_contact(p)
		if randf() < 0.6: level.fx.particle(position + Vector2(-attack_dir * hw, -2), Vector2(-attack_dir * 60, -40), Color("f4f6fb"), 0.3, 2.0, 300)
		if on_wall != 0 or mt > 0.7:
			vel.x = 0.0
			lean = 0.0
			counter += 1
			ms = 0
			mt = 0.0

# ------------------------------------------------------------------ Айдаһар — облачный дракон
func _m_breath(dt: float, p: Player) -> void:
	## дыхание льда: луч по горизонтали на высоте героини (прыгай или уйди с линии)
	var mouth := center() + Vector2(facing * hw * 0.9, -hh * 0.15)
	if ms == 0:
		_face(p)
		_telegraph(0.9)
		ms = 1
		beam_y = clampf(p.center().y, arena.position.y + 40.0, _floor_y() - 12.0)
		Snd.play("boss_roar", -4.0, 0.8)
	elif ms == 1:
		if mt < 0.6: beam_y = lerp(beam_y, clampf(p.center().y, arena.position.y + 40.0, _floor_y() - 12.0), clampf(4.0 * dt, 0.0, 1.0))
		var tgt := Vector2(position.x, beam_y + hh * 0.65)
		vel = vel.lerp((tgt - position) * 4.0, clampf(6.0 * dt, 0.0, 1.0)).limit_length(200.0)
		move_body(dt)
		if randf() < 0.7: level.fx.particle(mouth, Vector2(randf_range(-20, 20), randf_range(-20, 20)), Color(0.66, 0.9, 0.94, 0.9), 0.3, 2.0, 0)
		level.fx.particle(Vector2(mouth.x + facing * randf() * 300.0, beam_y), Vector2.ZERO, Color(0.66, 0.9, 0.94, 0.25), 0.1, 1.0, 0)
		if mt > 0.9:
			ms = 2
			mt = 0.0
			var b := _proj("beam", Vector2(mouth.x, beam_y), Vector2(facing, 0), dmg * 0.8)
			b.w = arena.size.x + 64.0
			Snd.play("freeze", 2.0, 0.5)
			level.shake(4)
	elif ms == 2:
		vel = vel.lerp(Vector2.ZERO, clampf(5.0 * dt, 0.0, 1.0))
		move_body(dt)
		if mt > 1.0: _end_move(1.0)

func _m_tail(dt: float, p: Player) -> void:
	## удар хвостом: подлетает и крутится — круговой удар (откатись из круга)
	if ms == 0:
		_face(p)
		ms = 1
		mt = 0.0
	if ms == 1:
		var tgt := p.center() + Vector2(-facing * 46.0, -40.0)
		vel = vel.lerp((tgt - center()).limit_length(240.0), clampf(5.0 * dt, 0.0, 1.0))
		move_body(dt)
		if mt > 0.7 or center().distance_to(tgt) < 20.0:
			ms = 2
			mt = 0.0
			_telegraph(0.55)
	elif ms == 2:
		vel = vel.lerp(Vector2.ZERO, clampf(6.0 * dt, 0.0, 1.0))
		move_body(dt)
		level.fx.ring(center(), 90, 88, Color(1, 0.8, 0.8, 0.25), 0.05, 1.0)
		if mt > 0.55:
			ms = 3
			mt = 0.0
			hit_done = false
			Snd.play("whip_crack", 0.0, 0.6)
	elif ms == 3:
		spin = true
		if not hit_done and p.center().distance_to(center()) < 90.0:
			hit_done = true
			if p.take_damage(dmg * 1.1, self):
				p.vel = Vector2(sign(p.position.x - position.x) * 260.0, -220.0)
		level.fx.ring(center(), 20, 90, Color("dfe6f5"), 0.3, 3.0)
		if mt > 0.45:
			spin = false
			_end_move(0.8)

func _m_clouds(dt: float, p: Player) -> void:
	## облачные шары: медленно летят к героине и лопаются градом
	_hover(dt)
	if ms == 0:
		_telegraph(0.6)
		ms = 1
	elif ms == 1 and mt > 0.6:
		ms = 2
		var n := 3 if phase == 0 else 4
		for i in n:
			var a := -PI * 0.5 + (i - (n - 1) * 0.5) * 0.6
			_proj("cloud", center(), Vector2(cos(a), sin(a)) * 90.0, dmg * 0.6)
		Snd.play("kobyz_spirit", -4.0, 0.6)
	elif ms == 2 and mt > 1.2:
		_end_move(1.2)

func _m_dive(dt: float, p: Player) -> void:
	## ф.2+: взмывает ввысь, тень на полу следит за героиней, затем пикирует (ф.3 — дважды)
	var n := 1 if phase < 2 else 2
	if counter >= n:
		collide_world = true
		_end_move(1.0)
		return
	if ms == 0:
		ms = 1
		mt = 0.0
		Snd.play("boss_roar", -4.0, 1.2)
		collide_world = false
	elif ms == 1:
		vel = Vector2(0, -420.0)
		position += vel * dt
		alpha_k = clampf(1.0 - mt / 0.6, 0.0, 1.0)
		if mt > 0.7:
			ms = 2
			mt = 0.0
	elif ms == 2:
		position.x = lerp(position.x, p.position.x, clampf(5.0 * dt, 0.0, 1.0))
		mark_x = position.x
		if mt > (1.0 if phase < 2 else 0.75):
			ms = 3
			mt = 0.0
			position.y = arena.position.y - 20.0
			alpha_k = 1.0
			_telegraph(0.25)
	elif ms == 3:
		mark_x = position.x
		if mt > 0.25:
			vel = Vector2(0, 640.0)
			position += vel * dt
			if position.y >= _floor_y():
				position.y = _floor_y()
				vel = Vector2.ZERO
				hit_done = false
				_contact(p, 1.3)
				_slam_fx(position.x, 10.0)
				_shockwaves([-1, 1], 240.0, 1.4)
				mark_x = -1.0
				ms = 4
				mt = 0.0
	elif ms == 4:
		if mt > 0.8:
			collide_world = true
			position.y -= 4.0
			counter += 1
			ms = 0 if counter < n else 5
			mt = 0.0
	elif ms == 5:
		_hover(dt)

func _m_hail(dt: float, p: Player) -> void:
	## ф.3: град + молнии (вертикальные удары с тонкой линией-телеграфом)
	_hover(dt)
	if ms == 0:
		_telegraph(0.8)
		ms = 1
		Snd.play("boss_roar", 0.0, 0.9)
	elif ms == 1 and mt > 0.8:
		counter += 1
		if counter % 9 == 0: _sky_icicle(p.position.x + randf_range(-120, 120), 0.35, dmg * 0.6)
		if fmod(mt, 0.9) < dt:
			var l := _proj("lightning", Vector2(clampf(p.position.x + randf_range(-30, 30), arena.position.x, arena.end.x), _floor_y()), Vector2.ZERO, dmg * 0.9)
			l.set_delay(0.7)
		if mt > 4.8: _end_move(1.0)

# ------------------------------------------------------------------ Жалмауыз кемпір
func _m_spikes(dt: float, p: Player) -> void:
	## ледяные шипы из пола под героиней (полоска-телеграф 0.6 с)
	if flying: _hover(dt, 60.0)
	else: _phys(dt, 0.0)
	if ms == 0:
		_telegraph(0.6)
		ms = 1
	elif ms == 1 and mt > 0.6:
		ms = 2
		var n := 3 + phase
		for i in n:
			var gp := _ground_below(p.center() + Vector2((i - (n - 1) * 0.5) * 38.0, 0))
			_proj("ground_spike", gp, Vector2.ZERO)
	elif ms == 2 and mt > 1.6:
		_end_move(0.8)

func _m_cauldron(dt: float, p: Player) -> void:
	## котёл с проклятием: варево по дуге, на полу — ядовитая лужа
	if flying: _hover(dt, 60.0)
	else: _phys(dt, 0.0)
	if ms == 0:
		_face(p)
		_telegraph(0.7)
		lean = -0.2
		ms = 1
	elif ms == 1 and mt > 0.7:
		ms = 2
		lean = 0.2
		Snd.play("poison", 0.0, 0.7)
		var n = 2 + min(phase, 1)
		for i in n:
			var tgt := Vector2(p.position.x + (i - (n - 1) * 0.5) * 60.0, _floor_y())
			var from := center() + Vector2(facing * 14.0, -hh * 0.3)
			_proj("brew", from, _arc_to(from, tgt, 520.0, 0.8 + i * 0.1), dmg * 0.7)
	elif ms == 2 and mt > 1.2:
		lean = 0.0
		_end_move(1.0)

func _m_broom(dt: float, p: Player) -> void:
	## метла-рывок: первый проход высоко (стой на земле!), второй — низко (прыгай/катись)
	if ms == 0:
		_face(p)
		attack_dir = facing
		_telegraph(0.7)
		ms = 1
		mt = 0.0
		counter = 0
		collide_world = false
		Snd.play("boss_telegraph", -2.0, 0.8)
	elif ms == 1:
		var edge := arena.position.x + hw + 4.0 if attack_dir > 0 else arena.end.x - hw - 4.0
		var y_t := _floor_y() - (46.0 if counter == 0 else 0.0)
		position = position.lerp(Vector2(edge, y_t), clampf(5.0 * dt, 0.0, 1.0))
		if mt > 0.7:
			ms = 2
			mt = 0.0
			hit_done = false
			lean = 0.3
			Snd.play("roll", 0.0, 1.3)
	elif ms == 2:
		position.x += attack_dir * 420.0 * dt
		_contact(p, 1.0)
		if randf() < 0.8: level.fx.particle(position + Vector2(-attack_dir * hw, -hh * 0.3), Vector2(-attack_dir * 60, 0), Color(0.6, 0.4, 0.8, 0.7), 0.4, 2.0, 0)
		if (attack_dir > 0 and position.x > arena.end.x - hw) or (attack_dir < 0 and position.x < arena.position.x + hw):
			counter += 1
			attack_dir = -attack_dir
			facing = attack_dir
			lean = 0.0
			if counter >= 2:
				ms = 3
				mt = 0.0
			else:
				ms = 1
				mt = 0.25
	elif ms == 3:
		var fy := _floor_y() if not flying else arena.position.y + 60.0 + hh
		position.y = lerp(position.y, fy, clampf(6.0 * dt, 0.0, 1.0))
		if mt > 0.5:
			collide_world = true
			_end_move(1.0)

func _m_heads(dt: float, p: Player) -> void:
	## ф.2: семь голов плюются сгустками зимы (живые головы); голов можно срубить
	if flying: _hover(dt, 60.0)
	else: _phys(dt, 0.0)
	if ms == 0:
		_telegraph(0.8)
		ms = 1
		for h in heads:
			if h["alive"]: h["glow"] = 0.8
	elif ms == 1 and mt > 0.8:
		var k := int((mt - 0.8) / 0.14)
		var alive := []
		for h in heads:
			if h["alive"]: alive.append(h)
		if k < alive.size() and k >= counter:
			counter = k + 1
			var hp0: Vector2 = position + Vector2(alive[k]["off"].x * facing, alive[k]["off"].y)
			var o := _proj("orb", hp0, (p.center() - hp0).normalized() * 150.0, dmg * 0.5)
			o.life = 3.0
			Snd.play("kobyz_spirit", -8.0, 1.4)
		if k >= alive.size() + 4: _end_move(1.0)

func _m_collapse(dt: float, p: Player) -> void:
	## ф.3: вихрь зимы — арена рушится (провалы с шипами), появляются платформы, отсчёт до весны
	_hover(dt, 60.0)
	if ms == 0:
		_telegraph(1.0)
		ms = 1
		Snd.play("boss_roar", 4.0, 0.6)
		level.shake(6)
	elif ms == 1 and mt > 1.0:
		ms = 2
		_collapse_arena()
		level.hud.spring_timer = 40.0
		level.hud.toast("Держись до весны! Лёд крепок, пока не взошло солнце Наурыза.", 4.0)
	elif ms == 2 and mt > 1.5:
		_end_move(1.0)

func _m_blizzard3(dt: float, p: Player) -> void:
	## ф.3: снежная буря — сосульки по всей арене волнами
	_hover(dt, 60.0)
	if ms == 0:
		_telegraph(0.7)
		ms = 1
	elif ms == 1 and mt > 0.7:
		ms = 2
		for i in 9:
			_sky_icicle(arena.position.x + (i + 0.5) * arena.size.x / 9.0 + randf_range(-10, 10), 0.5 + (i % 3) * 0.35)
	elif ms == 2 and mt > 2.0:
		_end_move(0.8)

func _collapse_arena() -> void:
	var fy := int(round(_floor_y() / T))
	var x0 := int(arena.position.x / T)
	var x1 := int(arena.end.x / T)
	collapsed = []
	var seg := 0
	for x in range(x0, x1):
		seg = int((x - x0) / 5)
		if seg % 2 == 1 and level.tile(x, fy - 1) == LevelGen.T_EMPTY:
			level.set_tile(x, fy - 1, LevelGen.T_SPIKE)
			collapsed.append(Vector2i(x, fy - 1))
			level.fx.burst(Vector2(x * T + 8.0, fy * T - 4.0), 4, Color("a8e6f0"), 80, 0.4, 300, 2.0, 0.3)
	# платформы над провалами
	for x in range(x0, x1):
		seg = int((x - x0) / 5)
		var lx := (x - x0) % 5
		if seg % 2 == 1 and lx >= 1 and lx <= 3:
			var py := fy - 4 - (2 if seg % 4 == 1 else 0)
			if level.tile(x, py) == LevelGen.T_EMPTY:
				level.set_tile(x, py, LevelGen.T_PLAT)
	Snd.play("wall_break", 2.0, 0.6)
	level.shake(10)

func _melt_arena() -> void:
	for c in collapsed:
		if c.y >= 0 and level.tile(c.x, c.y) == LevelGen.T_SPIKE:
			level.set_tile(c.x, c.y, LevelGen.T_EMPTY)
			level.fx.burst(Vector2(c.x * T + 8.0, c.y * T + 12.0), 3, Color("9fe870"), 60, 0.5, -40, 2.0, 0.2)
	melted = true
	level.hud.spring_timer = 0.0
	Snd.play("level_up", 0.0, 0.8)
	level.hud.toast("Солнце Наурыза растапливает лёд! Жалмауыз слабеет!", 4.0)
	level.fx.ring(center(), 10, 260, Color("fff0a0"), 1.0, 4.0)

func _heads_step(dt: float, p: Player) -> void:
	## ф.2: головы — отдельные цели. Удар по голове ранит и её, и ведьму.
	for h in heads:
		h["glow"] = max(0.0, float(h["glow"]) - dt)
	if p.state != Player.S_ATTACK or int(p.atk.get("phase", 0)) != 1: return
	var hb := p._hitbox(p.atk["def"])
	for i in heads.size():
		var h: Dictionary = heads[i]
		if not h["alive"]: continue
		var hp0: Vector2 = position + Vector2(h["off"].x * facing, h["off"].y)
		var hr := Rect2(hp0 - Vector2(11, 11), Vector2(22, 22))
		var key := "head%d" % i
		if hr.intersects(hb) and not p.atk["hit"].has(key):
			p.atk["hit"][key] = true
			var d := Combat.base_dmg(p.atk["it"], int(p.atk["idx"])) * Combat.item_mult(p.atk["it"], p)
			h["hp"] = float(h["hp"]) - d
			level.fx.number(hp0 + Vector2(0, -10), d, false)
			level.do_hitstop(0.04)
			take_hit(d * 0.5, false, Vector2.ZERO, {})
			if float(h["hp"]) <= 0.0:
				h["alive"] = false
				Snd.play("hit_ice_shatter", 2.0, 0.7)
				level.fx.ice_shards(hp0, 14)
				level.fx.burst(hp0, 30, Color("9550a8"), 160, 0.6, 100, 2.0, 0.3)
				level.shake(6)
				take_hit(max_hp * 0.04, true, Vector2.ZERO, {})

# ------------------------------------------------------------------ урон и смерть
func take_hit(amount: float, crit: bool, kb: Vector2, ctx: Dictionary) -> float:
	if dead: return 0.0
	var d := amount
	if id == "zhalmauyz" and phase == 2:
		d *= 1.5 if melted else 0.5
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
	_clear_clones()
	if not collapsed.is_empty() and not melted: _melt_arena()
	level.hud.spring_timer = -1.0
	level.hud.whiteout = 0.0
	if id == "kokzhal":
		G.meta["kokzhal_ally"] = true
		G.run["ally"] = true
		level.spawn_kokzhal(true)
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
	if lean != 0.0: lean_t = lean
	if spr: spr.rotation = lerp(spr.rotation, lean_t, clampf(10.0 * dt, 0.0, 1.0))
	if spin: body.scale.x = float(facing) * cos(anim_t * 25.0)
	sq = sq.lerp(Vector2.ONE, clampf(6.0 * dt, 0.0, 1.0))
	body.scale.y = k * sq.y
	body.scale.x *= sq.x
	excl = max(0.0, excl - dt)
	var c := Color(1, 1, 1)
	if excl > 0.0 and int(excl * 14.0) % 2 == 0: c = Color(1.5, 0.85, 0.85)
	if flash > 0.0: c = Color(3, 3, 3)
	if has_status("freeze"): c = Color(0.6, 0.85, 1.3)
	c.a = alpha_k
	body.modulate = c
	if id == "zhalmauyz" and phase == 2 and randf() < 0.9:
		# кольцо бурана вокруг ведьмы
		var a := anim_t * 4.0 + randf() * TAU
		level.fx.particle(center() + Vector2(cos(a) * 40.0, sin(a) * 26.0), Vector2(-sin(a) * 90.0, cos(a) * 50.0), Color(0.9, 0.95, 1.0, 0.7), 0.5, 1.5, 0)
	if phase > 0 and randf() < 0.3:
		level.fx.particle(center() + Vector2(randf_range(-hw, hw), randf_range(-hh * 0.5, hh * 0.5)), Vector2(0, -30), Color("a8e6f0"), 0.6, 1.0, -10)
	queue_redraw()

func _draw() -> void:
	super._draw()
	# тень пикирования
	if mark_x >= 0.0:
		var lp := Vector2(mark_x - position.x, _floor_y() - position.y)
		var k := 0.5 + 0.5 * sin(anim_t * 12.0)
		draw_set_transform(lp, 0.0, Vector2(1.0, 0.25))
		draw_circle(Vector2.ZERO, 30.0, Color(0.05, 0.05, 0.12, 0.35 + 0.2 * k))
		draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	# головы Жалмауыз: подсветка перед залпом и полоски здоровья
	if not heads.is_empty():
		for h in heads:
			if not h["alive"]: continue
			var hp0 := Vector2(h["off"].x * facing, h["off"].y)
			if float(h["glow"]) > 0.0:
				draw_circle(hp0, 7.0, Color(0.6, 0.3, 0.9, 0.5 * float(h["glow"])))
			var fr: float = clampf(float(h["hp"]) / (max_hp * 0.05), 0.0, 1.0)
			draw_rect(Rect2(hp0 + Vector2(-8, -14), Vector2(16, 2)), Color(0, 0, 0, 0.6))
			draw_rect(Rect2(hp0 + Vector2(-8, -14), Vector2(16 * fr, 2)), Color("c070f0"))
