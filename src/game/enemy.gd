class_name Enemy
extends Actor
## Враги — порождения зимы. 14 типов поведения (ai), телеграф перед каждой атакой
## (поза замаха + вспышка + «!» + звук), элиты с аурами, статусы, рассыпание снегом.

enum {E_IDLE, E_CHASE, E_WIND, E_ACT, E_REC, E_HURT, E_UNDER}

const SIZES := {"xs": [5.0, 10.0, 14.0], "s": [7.0, 16.0, 22.0], "m": [9.0, 24.0, 32.0], "l": [14.0, 38.0, 46.0]}
const AI := {
	"walker": {"aggro": 170.0, "range": 28.0, "wind": 0.5, "act": 0.14, "rec": 0.7, "box": [0, -24, 30, 22], "kb": 150.0},
	"shielder": {"aggro": 160.0, "range": 28.0, "wind": 0.6, "act": 0.16, "rec": 0.8, "box": [0, -22, 30, 20], "kb": 180.0},
	"spear": {"aggro": 190.0, "range": 48.0, "wind": 0.6, "act": 0.14, "rec": 0.8, "box": [0, -22, 54, 10], "kb": 160.0},
	"swarm": {"aggro": 200.0, "range": 16.0, "wind": 0.25, "act": 0.1, "rec": 0.45, "box": [0, -10, 16, 10], "kb": 60.0},
	"jumper": {"aggro": 190.0, "range": 110.0, "wind": 0.45, "act": 0.0, "rec": 0.6},
	"flyer": {"aggro": 210.0, "range": 120.0, "wind": 0.55, "act": 0.0, "rec": 0.8},
	"shooter": {"aggro": 240.0, "range": 210.0, "keep": 110.0, "wind": 0.65, "act": 0.0, "rec": 1.3},
	"charger": {"aggro": 210.0, "range": 190.0, "wind": 0.6, "act": 0.0, "rec": 0.9},
	"caster": {"aggro": 230.0, "range": 210.0, "keep": 90.0, "wind": 0.7, "act": 0.0, "rec": 1.6},
	"burrower": {"aggro": 200.0, "range": 160.0, "wind": 0.55, "act": 0.0, "rec": 1.2},
	"turret": {"aggro": 230.0, "range": 230.0, "wind": 0.6, "act": 0.0, "rec": 1.6},
	"lobber": {"aggro": 230.0, "range": 210.0, "keep": 100.0, "wind": 0.6, "act": 0.0, "rec": 1.5},
	"exploder": {"aggro": 210.0, "range": 26.0, "wind": 0.6, "act": 0.0, "rec": 0.0},
	"summoner": {"aggro": 230.0, "range": 220.0, "keep": 120.0, "wind": 0.8, "act": 0.0, "rec": 4.0},
}
const AURAS := ["ayaz", "qorgan", "ashu", "zhylu"]
const AURA_COL := {"ayaz": Color("a8e6f0"), "qorgan": Color("eebd47"), "ashu": Color("e8614a"), "zhylu": Color("74c96a")}

var id := ""
var data := {}
var ai := "walker"
var aid := {}
var bi := 0
var elite := false
var aura := ""
var is_boss := false
var flying := false
var dmg := 10.0
var speed := 50.0
var size := "m"
var room := -1
var active := false
var aggro := false
var aggro_forced := false
var summoned := false   # призван другим врагом: сам не призывает, монет и нұра не даёт
var lost_t := 0.0
var removed := false
var estate := E_IDLE
var et := 0.0
var patrol_t := 0.0
var hit_done := false
var attack_dir := 1
var target_pos := Vector2.ZERO
var armor := false
var body: Node2D
var top: Sprite2D
var bot: Sprite2D
var tex: Texture2D
## Запасные картинки по типу поведения (враги биома 1) и подкраска по биомам.
const FALLBACK_SPRITE := {"walker": "qarpyq", "jumper": "muzbalyq", "flyer": "sumelek", "swarm": "sumelek",
	"shooter": "ayazshy", "lobber": "ayazshy", "turret": "ayazshy", "spear": "ayazshy",
	"charger": "domalaq", "burrower": "domalaq", "exploder": "domalaq",
	"caster": "bulaq_ruhy", "summoner": "bulaq_ruhy", "shielder": "muz_tasbaqa"}
const FALLBACK_TINT := [Color.WHITE, Color(1.0, 0.86, 0.9), Color(0.92, 0.8, 0.62), Color(1.0, 0.92, 0.66),
	Color(0.72, 0.78, 0.9), Color(0.96, 0.9, 1.0), Color(0.75, 0.85, 1.0)]
var vis_h := 32.0
var anim_t := 0.0
var lean := 0.0
var sq := Vector2.ONE
var excl := 0.0
var hpbar_t := 0.0
var base_col := Color.WHITE   # оттенок биома у запасного спрайта (умножается на цвет статуса)       # полоска здоровья обычного врага видна несколько секунд после удара
var hp_trail := -1.0     # «белый хвост» недавнего урона на полоске
var aura_node: Sprite2D
var home := Vector2.ZERO
var summons := 0
var burrowed := false
var shield_front := false
var stagger_t := 0.0

func setup(eid: String, biome_i: int, is_elite: bool) -> void:
	id = eid
	data = G.enemies[eid]
	ai = data["ai"]
	aid = AI.get(ai, AI["walker"])
	bi = biome_i
	elite = is_elite
	size = data.get("size", "m")
	var sz: Array = SIZES[size]
	hw = sz[0]
	hh = sz[1]
	vis_h = sz[2]
	team = 1
	flying = ai == "flyer"
	shield_front = ai == "shielder"
	var z: Dictionary = G.ZHULDYZ[int(G.run.get("zhuldyz", 0))]
	max_hp = float(data["hp"]) * G.BIOME_HP[bi] * float(z["hp"])
	dmg = float(data["dmg"]) * G.BIOME_DMG[bi] * float(z["dmg"])
	speed = float(data["speed"])
	if G.settings.get("assist", false):
		speed *= 0.85
	if elite:
		max_hp *= 3.5
		dmg *= 1.3
		aura = AURAS[randi() % AURAS.size()]
		knock_res = 0.7
		armor = true
	if size == "l":
		knock_res = max(knock_res, 0.6)
		armor = true
	hp = max_hp
	facing = 1 if randf() < 0.5 else -1
	patrol_t = randf_range(0.5, 2.5)

func _ready() -> void:
	home = position
	body = Node2D.new()
	add_child(body)
	tex = G.tex("res://assets/sprites/enemies/%s.png" % id)
	var fallback_tint := Color.WHITE
	if tex == null:
		# картинки нет (нейросеть ещё не дорисовала) — берём врага того же поведения из биома 1
		# и подкрашиваем в цвет биома
		tex = G.tex("res://assets/sprites/enemies/%s.png" % FALLBACK_SPRITE.get(ai, "qarpyq"))
		fallback_tint = FALLBACK_TINT[clampi(bi, 0, FALLBACK_TINT.size() - 1)]
	var vscale := 1.25 if elite else 1.0
	if tex:
		var w := tex.get_width()
		var h := tex.get_height()
		var k := vis_h * vscale / float(h)
		var split := int(h * 0.62)
		if size == "xs" or size == "s" or flying: split = h
		top = Sprite2D.new()
		top.texture = tex
		top.region_enabled = true
		top.region_rect = Rect2(0, 0, w, split)
		top.centered = false
		top.offset = Vector2(-w * 0.5, -split)
		top.scale = Vector2(k, k)
		top.position = Vector2(0, -(h - split) * k)
		body.add_child(top)
		if split < h:
			bot = Sprite2D.new()
			bot.texture = tex
			bot.region_enabled = true
			bot.region_rect = Rect2(0, split, w, h - split)
			bot.centered = false
			bot.offset = Vector2(-w * 0.5, -(h - split))
			bot.scale = Vector2(k, k)
			body.add_child(bot)
		base_col = fallback_tint
		Enemy.use_tint_shader(body)
	else:
		# заглушка для разработки до прихода картинок нейросети
		var pg := Polygon2D.new()
		var c := Color.from_hsv(float(hash(id) % 360) / 360.0, 0.4, 0.9)
		pg.polygon = PackedVector2Array([Vector2(-hw, 0), Vector2(hw, 0), Vector2(hw, -hh), Vector2(-hw, -hh)])
		pg.color = c
		body.add_child(pg)
	if elite:
		aura_node = Sprite2D.new()
		aura_node.texture = Obj.glow_tex()
		aura_node.modulate = AURA_COL[aura]
		var m := CanvasItemMaterial.new()
		m.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
		aura_node.material = m
		aura_node.position = Vector2(0, -hh * 0.5)
		aura_node.scale = Vector2(1.4, 1.4) * (hh / 24.0 + 0.4)
		aura_node.z_index = -1
		add_child(aura_node)
	if flying:
		position.y -= 4.0
	G.bestiary_add(id, false)

func center() -> Vector2:
	return Vector2(position.x, position.y - hh * 0.5)

static var _tint_mat: ShaderMaterial = null

## Общий материал тела врага/стража: вспышка и телеграф подмешиваются, а не только умножаются
## (видны и на тёмных спрайтах). Спрайты-части тела берут материал родителя.
static func use_tint_shader(b: Node2D) -> void:
	if _tint_mat == null:
		_tint_mat = ShaderMaterial.new()
		_tint_mat.shader = load("res://src/game/tint.gdshader")
	b.material = _tint_mat
	for ch in b.get_children():
		if ch is CanvasItem: (ch as CanvasItem).use_parent_material = true

# ------------------------------------------------------------------ шаг
func step(dt: float) -> void:
	if dead: return
	anim_t += dt
	update_status(dt)
	_aura_tick(dt)
	excl = max(0.0, excl - dt)
	flash -= dt
	stagger_t -= dt
	if hpbar_t > 0.0:
		hpbar_t -= dt
		hp_trail = move_toward(hp_trail, hp, max_hp * 0.9 * dt) if hpbar_t < 2.6 else hp_trail
	var p: Player = level.player
	var to_p := p.center() - center()
	var dist := to_p.length()
	# агрессия
	if not aggro:
		if aggro_forced or (dist < float(aid["aggro"]) and level.los(center(), p.center())):
			aggro = true
			excl = 0.5
	elif dist > float(aid["aggro"]) * 1.8 and not aggro_forced:
		lost_t += dt
		if lost_t > 4.0:
			aggro = false
			lost_t = 0.0
	if p.dead: aggro = false
	if is_controlled() or stagger_t > 0.0:
		if estate == E_WIND or estate == E_ACT:
			if not armor: estate = E_REC; et = 0.0
		_phys(dt, 0.0)
		_animate(dt)
		return
	var sp := speed * speed_mult() * _ashu()
	if is_rooted(): sp = 0.0
	match ai:
		"flyer": _ai_flyer(dt, p, sp)
		"burrower": _ai_burrower(dt, p, sp)
		"turret": _ai_turret(dt, p)
		_: _ai_ground(dt, p, sp)
	_animate(dt)

func _phys(dt: float, target_vx: float) -> void:
	if flying:
		vel = vel.move_toward(Vector2(target_vx, vel.y), 600 * dt)
		vel *= 1.0 - 3.0 * dt
		move_body(dt)
		return
	vel.x = move_toward(vel.x, target_vx, 900.0 * dt)
	apply_gravity(dt)
	move_body(dt)

# ---- наземные
func _ai_ground(dt: float, p: Player, sp: float) -> void:
	var dx := p.position.x - position.x
	var dist := center().distance_to(p.center())
	var same_level: bool = abs(p.position.y - position.y) < 40.0
	et += dt
	match estate:
		E_IDLE:
			patrol_t -= dt
			var tv := 0.0
			if aggro:
				estate = E_CHASE
			elif patrol_t > 0.0 and ai != "turret":
				tv = facing * sp * 0.5
				if wall_ahead(facing) or (ledge_ahead(facing) and on_floor):
					facing = -facing
			elif patrol_t < -1.2:
				patrol_t = randf_range(1.0, 3.0)
				if randf() < 0.5: facing = -facing
			_phys(dt, tv)
		E_CHASE:
			if not aggro:
				estate = E_IDLE
				_phys(dt, 0.0)
				return
			facing = int(sign(dx)) if abs(dx) > 2.0 else facing
			var tv := facing * sp
			var keep := float(aid.get("keep", 0.0))
			var rng_ok = dist < float(aid["range"]) and level.los(center(), p.center())
			if keep > 0.0:
				if abs(dx) < keep: tv = -facing * sp * 0.8
				elif abs(dx) < float(aid["range"]) * 0.8: tv = 0.0
			if ai in ["walker", "shielder", "spear", "swarm", "exploder"]:
				rng_ok = abs(dx) < float(aid["range"]) + hw and abs(p.position.y - position.y) < 30.0
			elif ai == "charger":
				rng_ok = abs(dx) < float(aid["range"]) and same_level and level.los(center(), p.center())
			elif ai == "jumper":
				rng_ok = dist < float(aid["range"]) and level.los(center(), p.center())
			if (ledge_ahead(int(sign(tv))) and on_floor and tv != 0.0) or wall_ahead(int(sign(tv))):
				tv = 0.0
			_phys(dt, tv)
			if rng_ok and et > 0.2:
				_start_wind()
		E_WIND:
			_phys(dt, 0.0)
			if ai == "shooter" or ai == "caster" or ai == "lobber":
				if et < float(aid["wind"]) - 0.15:
					target_pos = p.center()
					facing = int(sign(dx)) if abs(dx) > 1.0 else facing
			if et >= float(aid["wind"]) / _ashu():
				estate = E_ACT
				et = 0.0
				hit_done = false
				_attack_start(p)
		E_ACT:
			_attack_step(dt, p)
		E_REC:
			_phys(dt, 0.0)
			if et >= float(aid["rec"]):
				estate = E_CHASE if aggro else E_IDLE
				et = 0.0

func _start_wind() -> void:
	estate = E_WIND
	et = 0.0
	excl = float(aid["wind"])
	attack_dir = facing
	target_pos = level.player.center()
	Snd.play("boss_telegraph", -16.0, 1.6 if size in ["xs", "s"] else 1.2, 0.1)

func _attack_start(p: Player) -> void:
	match ai:
		"walker", "shielder", "spear", "swarm":
			Snd.play("slash1" if ai != "spear" else "thrust", -6.0, 0.8, 0.1)
			vel.x = attack_dir * (120.0 if ai != "spear" else 160.0)
		"jumper":
			var dx := clampf((p.position.x - position.x) * 1.6, -230.0, 230.0)
			vel = Vector2(dx, -340.0)
			on_floor = false
			Snd.play("jump", -6.0, 0.7)
		"charger":
			Snd.play("roll", -2.0, 0.6)
		"shooter":
			var pr := Projectile.make("ice_arrow", self, {}, dmg)
			pr.position = center() + Vector2(facing * 8.0, -4.0)
			pr.vel = (target_pos - pr.position).normalized() * 240.0
			level.add_proj(pr)
			Snd.play("bow_release", -6.0, 1.2)
		"caster":
			var gp := _ground_below(target_pos)
			var pr2 := Projectile.make("ground_spike", self, {}, dmg)
			pr2.position = gp
			level.add_proj(pr2)
			Snd.play("freeze", -8.0)
		"lobber":
			var pr3 := Projectile.make("snowball", self, {}, dmg)
			pr3.position = center() + Vector2(facing * 6.0, -8.0)
			var d := target_pos - pr3.position
			var tflight := clampf(abs(d.x) / 160.0, 0.5, 1.4)
			pr3.vel = Vector2(d.x / tflight, d.y / tflight - 0.5 * 500.0 * tflight)
			level.add_proj(pr3)
			Snd.play("asyk_throw", -6.0, 0.7)
		"exploder":
			_explode()
		"summoner":
			_summon()

func _attack_step(dt: float, p: Player) -> void:
	match ai:
		"walker", "shielder", "spear", "swarm":
			_phys(dt, 0.0)
			if not hit_done:
				var b: Array = aid["box"]
				var w: float = b[2]
				var x0: float = position.x + (float(b[0]) if attack_dir > 0 else -float(b[0]) - w)
				var r := Rect2(x0, position.y + float(b[1]) * (hh / 24.0), w, float(b[3]) * max(1.0, hh / 24.0))
				if r.intersects(p.rect()):
					hit_done = true
					if p.take_damage(dmg, self):
						p.vel.x += attack_dir * float(aid["kb"]) * 0.5
			if et >= float(aid["act"]):
				estate = E_REC
				et = 0.0
		"jumper":
			apply_gravity(dt)
			move_body(dt)
			if not hit_done and rect().intersects(p.rect()):
				hit_done = true
				p.take_damage(dmg, self)
			if on_floor and et > 0.1:
				vel.x = 0.0
				estate = E_REC
				et = 0.0
				level.fx.snow_puff(position, 6)
		"charger":
			vel.x = attack_dir * 250.0 * speed_mult()
			apply_gravity(dt)
			move_body(dt)
			if randf() < 0.6: level.fx.particle(position + Vector2(-attack_dir * 6, -2), Vector2(-attack_dir * 40, -30), Color("f4f6fb"), 0.3, 1.0, 100)
			if not hit_done and rect().intersects(p.rect()):
				hit_done = true
				if p.take_damage(dmg, self):
					p.vel = Vector2(attack_dir * 220.0, -200.0)
			if on_wall != 0 or et > 1.4 or (on_floor and ledge_ahead(attack_dir)):
				if on_wall != 0:
					level.shake(2)
					Snd.play("dive_impact", -8.0, 1.3)
					add_status("stun", 0.8)
					level.fx.snow_puff(position + Vector2(attack_dir * hw, -hh * 0.5), 10)
				vel.x = 0.0
				estate = E_REC
				et = 0.0
		_:
			_phys(dt, 0.0)
			estate = E_REC
			et = 0.0

func _explode() -> void:
	level.fx.burst(center(), 30, Color("ffb050"), 170, 0.5, 100, 2.0, 0.3)
	level.fx.ring(center(), 6, 44, Color("ffd890"), 0.3, 3.0)
	Snd.play("explosion_fire")
	level.shake(4)
	var p: Player = level.player
	if p.center().distance_to(center()) < 44.0:
		p.take_damage(dmg, self)
	die(false)

func _summon() -> void:
	# призванные не призывают (иначе призыватель без мелких врагов в биоме звал копии себя,
	# и копии звали новые — рост без предела)
	if summons >= 4 or summoned: return
	var small: String = str(G.enemies[id].get("summon", ""))
	if small == "" or not G.enemies.has(small):
		small = ""
		for eid in G.enemies:
			var d: Dictionary = G.enemies[eid]
			if int(d["biome"]) == bi + 1 and d["size"] in ["xs", "s"] and d["ai"] != "flyer" \
					and d["ai"] != "summoner" and eid != id:
				small = eid
				break
	if small == "": return
	for i in 2:
		var e = level.add_enemy(small, position + Vector2((i * 2 - 1) * 16.0, 0))
		e.max_hp *= 0.5
		e.hp = e.max_hp
		e.aggro_forced = true
		e.summoned = true
		level.fx.snow_puff(e.center(), 10)
		summons += 1
	Snd.play("kobyz_spirit", -6.0, 0.7)

func _ground_below(p: Vector2) -> Vector2:
	var tx := int(floor(p.x / T))
	var ty := int(floor(p.y / T))
	for i in 12:
		if level.is_solid(tx, ty + 1): return Vector2(p.x, (ty + 1) * T)
		ty += 1
	return p

# ---- летающие
func _ai_flyer(dt: float, p: Player, sp: float) -> void:
	et += dt
	var bobv := sin(anim_t * 4.0) * 12.0
	match estate:
		E_IDLE, E_CHASE:
			var tgt := home + Vector2(sin(anim_t * 0.7) * 40.0, bobv)
			if aggro:
				tgt = p.center() + Vector2(-sign(p.center().x - position.x) * 60.0, -50.0 + bobv)
				estate = E_CHASE
			var d := tgt - center()
			vel = vel.lerp(d.normalized() * min(d.length() * 3.0, sp * 1.3), clampf(3.0 * dt, 0.0, 1.0))
			if abs(vel.x) > 5.0: facing = int(sign(vel.x))
			if aggro: facing = int(sign(p.position.x - position.x)) if p.position.x != position.x else facing
			move_body(dt)
			if aggro and center().distance_to(p.center()) < float(aid["range"]) and et > 0.6 and level.los(center(), p.center()):
				_start_wind()
				vel = Vector2.ZERO
		E_WIND:
			vel = vel.lerp(Vector2(0, -20), clampf(5.0 * dt, 0.0, 1.0))
			move_body(dt)
			target_pos = p.center()
			if et >= float(aid["wind"]) / _ashu():
				estate = E_ACT
				et = 0.0
				hit_done = false
				vel = (target_pos - center()).normalized() * 290.0
				Snd.play("whip_crack", -10.0, 1.5)
		E_ACT:
			move_body(dt)
			if not hit_done and rect().intersects(p.rect()):
				hit_done = true
				p.take_damage(dmg, self)
			if et > 0.65 or on_wall != 0 or on_floor or hit_ceiling:
				estate = E_REC
				et = 0.0
				vel = Vector2(0, -60)
		E_REC:
			vel = vel.lerp(Vector2(0, -50), clampf(3.0 * dt, 0.0, 1.0))
			move_body(dt)
			if et >= float(aid["rec"]):
				estate = E_CHASE
				et = 0.0

# ---- роющие
func _ai_burrower(dt: float, p: Player, sp: float) -> void:
	et += dt
	match estate:
		E_IDLE, E_CHASE:
			if body: body.visible = true
			if estate == E_IDLE and not aggro:
				_ai_ground(dt, p, sp)
			else:
				_burrow_chase(dt, p, sp)
		E_UNDER:
			# под землёй: ползёт к героине, неуязвим
			if body: body.visible = false
			var dx := p.position.x - position.x
			vel.x = sign(dx) * sp * 1.6
			apply_gravity(dt)
			move_body(dt)
			if randf() < 0.5: level.fx.particle(position + Vector2(randf_range(-6, 6), 0), Vector2(randf_range(-20, 20), -50), Color("c8b8a0"), 0.3, 1.0, 200)
			if abs(dx) < 10.0 or et > 3.0:
				estate = E_WIND
				et = 0.0
				vel.x = 0.0
				excl = float(aid["wind"])
				Snd.play("boss_telegraph", -12.0, 1.3)
		E_WIND:
			if body: body.visible = false
			if randf() < 0.8: level.fx.particle(position + Vector2(randf_range(-10, 10), 0), Vector2(randf_range(-30, 30), -90), Color("c8b8a0"), 0.3, 1.0, 300)
			if et >= float(aid["wind"]):
				estate = E_ACT
				et = 0.0
				hit_done = false
				if body: body.visible = true
				vel.y = -260.0
				on_floor = false
				level.fx.burst(position, 14, Color("c8b8a0"), 120, 0.5, 300, 2.0, 0.6)
				Snd.play("wall_break", -6.0)
		E_ACT:
			apply_gravity(dt)
			move_body(dt)
			if not hit_done and rect().intersects(p.rect()):
				hit_done = true
				p.take_damage(dmg, self)
			if on_floor and et > 0.15:
				estate = E_REC
				et = 0.0
		E_REC:
			_phys(dt, 0.0)
			if et >= float(aid["rec"]):
				estate = E_UNDER
				et = 0.0
				level.fx.burst(position, 8, Color("c8b8a0"), 60, 0.4, 300, 1.0, 0.4)

func _burrow_chase(dt: float, p: Player, sp: float) -> void:
	estate = E_UNDER
	et = 0.0

# ---- турели
func _ai_turret(dt: float, p: Player) -> void:
	et += dt
	_phys(dt, 0.0)
	match estate:
		E_IDLE, E_CHASE:
			if aggro and et > float(aid["rec"]) and level.los(center(), p.center()):
				_start_wind()
				facing = int(sign(p.position.x - position.x)) if p.position.x != position.x else facing
		E_WIND:
			target_pos = p.center()
			if et >= float(aid["wind"]):
				var pr := Projectile.make("orb" if bi % 2 == 1 else "ice_arrow", self, {}, dmg)
				pr.position = center()
				pr.vel = (target_pos - center()).normalized() * (120.0 if pr.kind == "orb" else 230.0)
				level.add_proj(pr)
				Snd.play("freeze", -8.0, 1.3)
				estate = E_IDLE
				et = 0.0

# ---- ауры элит
func _aura_tick(dt: float) -> void:
	if not elite: return
	if aura_node: aura_node.modulate.a = 0.5 + 0.2 * sin(anim_t * 5.0)
	if randf() < 0.25:
		level.fx.particle(center() + Vector2(randf_range(-hw - 4, hw + 4), randf_range(-hh * 0.5, hh * 0.5)), Vector2(0, -25), AURA_COL[aura], 0.5, 1.0, -10)
	match aura:
		"ayaz":
			if level.player.center().distance_to(center()) < 80.0:
				level.player.add_status("slow", 0.3)
		"zhylu":
			for e in level.enemies:
				if e != self and not e.dead and e.center().distance_to(center()) < 110.0:
					e.hp = min(e.max_hp, e.hp + e.max_hp * 0.02 * dt)

func _ashu() -> float:
	for e in level.enemies:
		if e.elite and e.aura == "ashu" and e != self and not e.dead and e.center().distance_to(center()) < 110.0:
			return 1.3
	return 1.0

func _qorgan() -> float:
	for e in level.enemies:
		if e.elite and e.aura == "qorgan" and e != self and not e.dead and e.center().distance_to(center()) < 110.0:
			return 0.5
	return 1.0

# ------------------------------------------------------------------ урон
func take_hit(amount: float, crit: bool, kb: Vector2, ctx: Dictionary) -> float:
	if dead: return 0.0
	if estate == E_UNDER or (ai == "burrower" and estate == E_WIND): return 0.0
	var dmgv := amount * _qorgan()
	var from_dir = -int(sign(kb.x)) if kb.x != 0.0 else -level.player.facing
	if shield_front and from_dir == facing and not ctx.get("shieldbreak", false) and not ctx.get("dive", false) and not is_controlled():
		dmgv *= 0.2
		Snd.play("block", -6.0)
		level.fx.sparks(center() + Vector2(facing * hw, 0), Vector2(facing, -0.3), 5, Color("dfe6f5"))
		kb *= 0.3
	if has_status("freeze"):
		status.erase("freeze")
		level.fx.ice_shards(center(), 10)
		Snd.play("hit_ice_shatter", -4.0)
	if hp_trail < hp or hpbar_t <= 0.0: hp_trail = hp
	hp -= dmgv
	hpbar_t = 3.0
	flash = 0.1
	level.fx.number(center() + Vector2(0, -hh * 0.5 - 4), dmgv, crit)
	level.fx.burst(center(), 4 if not crit else 9, Color("f4f6fb"), 90, 0.35, 300, 1.0, 0.3)
	if crit: level.fx.sparks(center(), Vector2(sign(kb.x) if kb.x != 0 else 1.0, -0.4), 6, Color("ffd84a"))
	Snd.play("hit_ice_shatter" if crit else "hit_flesh", -6.0 if not crit else -2.0, 1.0, 0.12)
	if not is_boss:
		var k := 1.0 - knock_res
		vel.x += kb.x * k
		if not flying: vel.y = min(vel.y, kb.y * k)
		else: vel += kb * k * 0.5
		var heavy: bool = crit or abs(kb.x) >= 150.0 or ctx.get("fin", false)
		if not armor or heavy and not elite:
			if estate == E_WIND or (estate == E_ACT and ai in ["walker", "shielder", "spear", "swarm"]):
				estate = E_REC
				et = float(aid["rec"]) * 0.4
			stagger_t = 0.16 if not heavy else 0.28
	if not aggro:
		aggro = true
		excl = 0.4
	if hp <= 0.0:
		die(true)
	return dmgv

func dot_damage(d: float, kind: String) -> void:
	if dead: return
	hp -= d
	level.fx.number(center() + Vector2(randf_range(-4, 4), -hh * 0.5), d, false, Color("ff8a3a") if kind == "burn" else Color("74c96a"))
	if hp <= 0.0: die(true)

func on_status_added(n: String) -> void:
	match n:
		"freeze": Snd.play("freeze", -6.0)
		"stun": Snd.play("stun", -8.0)
		"burn": Snd.play("burn", -10.0)
		"poison": Snd.play("poison", -10.0)
		"root": Snd.play("trap_snap", -10.0, 0.7)

func die(reward: bool) -> void:
	if dead: return
	dead = true
	hp = 0.0
	Snd.play("enemy_death_snow", -2.0, 1.0, 0.1)
	var vscale := 1.25 if elite else 1.0
	if tex:
		level.fx.crumble(tex, center(), facing < 0, vis_h * vscale / float(tex.get_height()))
	else:
		level.fx.burst(center(), 30, Color("f4f6fb"), 120, 0.8, 400, 2.0, 0.4)
	level.fx.ice_shards(center(), 6 if not elite else 16)
	if elite:
		level.shake(5)
		level.do_hitstop(0.1)
	if reward:
		level.on_enemy_killed(self)
		if has_status("shashu"):
			for i in 4: level.add_obj(Obj.make("coin", {"v": 5 + bi * 3}), center())
	removed = true

# ------------------------------------------------------------------ анимация (cut-out из картинки)
func _animate(dt: float) -> void:
	if body == null: return
	body.scale.x = facing
	var target_lean := 0.0
	var target_sq := Vector2.ONE
	var moving: bool = abs(vel.x) > 8.0
	match estate:
		E_WIND:
			var k: float = clampf(et / max(0.01, float(aid["wind"])), 0.0, 1.0)
			target_lean = -0.28 * k
			target_sq = Vector2(1.0 + 0.12 * k, 1.0 - 0.12 * k)
			body.position.x = randf_range(-1.0, 1.0) * k
		E_ACT:
			target_lean = 0.32
			target_sq = Vector2(0.88, 1.12)
			body.position.x = 0.0
		_:
			body.position.x = 0.0
	if flying:
		target_lean = clampf(vel.x * 0.002, -0.3, 0.3) * facing + (0.6 if estate == E_ACT else 0.0)
		body.position.y = sin(anim_t * 8.0) * 1.5
	lean = lerp(lean, target_lean, clampf(14.0 * dt, 0.0, 1.0))
	sq = sq.lerp(target_sq, clampf(16.0 * dt, 0.0, 1.0))
	var breathe := 1.0 + 0.03 * sin(anim_t * 3.0)
	if top:
		top.rotation = lean
		if bot:
			if moving and on_floor:
				bot.skew = sin(anim_t * 14.0) * 0.18
				top.position.y = -(bot.region_rect.size.y * bot.scale.y) - abs(sin(anim_t * 14.0)) * 1.5
			else:
				bot.skew = lerp(bot.skew, 0.0, 0.2)
				top.position.y = -(bot.region_rect.size.y * bot.scale.y)
		elif moving and on_floor:
			body.position.y = -abs(sin(anim_t * 14.0)) * 2.0
	body.scale = Vector2(sq.x * facing, sq.y * breathe)
	# цвет: вспышка, статусы, телеграф
	var c := Color(1, 1, 1, 1)
	if has_status("freeze"): c = Color(0.55, 0.8, 1.3)
	elif has_status("burn"): c = Color(1.25, 0.8, 0.6) if int(anim_t * 10.0) % 2 == 0 else Color(1, 1, 1)
	elif has_status("poison"): c = Color(0.75, 1.15, 0.7)
	elif has_status("honey"): c = Color(1.2, 1.1, 0.6)
	if estate == E_WIND and int(et * 16.0) % 2 == 0: c = Color(1.6, 0.8, 0.8)
	if flash > 0.0: c = Color(4, 4, 4, 1)
	body.modulate = c * base_col
	if has_status("stun") and randf() < 0.3:
		level.fx.particle(position + Vector2(randf_range(-hw, hw), -hh - 4), Vector2(randf_range(-20, 20), -10), Color("ffd84a"), 0.4, 1.0, 0)
	if has_status("root") and randf() < 0.2:
		level.fx.particle(position + Vector2(randf_range(-hw, hw), -1), Vector2(0, -14), Color("3fa86b"), 0.5, 1.0, 0)
	if has_status("burn") and randf() < 0.4:
		level.fx.particle(center() + Vector2(randf_range(-hw, hw), randf_range(-hh * 0.3, hh * 0.3)), Vector2(0, -50), Color("ff8a3a"), 0.4, 1.0, -30)
	queue_redraw()

func _draw() -> void:
	if excl > 0.0 and not dead and estate != E_UNDER:
		var y := -hh - (vis_h - hh) - 10.0
		var col := Color("e8614a") if int(excl * 14.0) % 2 == 0 else Color("ffd84a")
		draw_string_outline(G.font, Vector2(-3, y), "!", HORIZONTAL_ALIGNMENT_LEFT, -1, 16, 3, Color("1b1a2e"))
		draw_string(G.font, Vector2(-3, y), "!", HORIZONTAL_ALIGNMENT_LEFT, -1, 16, col)
	if elite and not dead:
		# полоска здоровья элиты
		var w := 24.0
		draw_rect(Rect2(-w * 0.5, -hh - (vis_h - hh) - 4.0, w, 2), Color(0, 0, 0, 0.6))
		if hp_trail > hp: draw_rect(Rect2(-w * 0.5, -hh - (vis_h - hh) - 4.0, w * hp_trail / max_hp, 2), Color(1, 1, 1, 0.8))
		draw_rect(Rect2(-w * 0.5, -hh - (vis_h - hh) - 4.0, w * hp / max_hp, 2), AURA_COL[aura])
	elif hpbar_t > 0.0 and not dead and not is_boss and hp > 0.0:
		# полоска обычного врага: появляется после удара, через 3 с гаснет
		var w2 := clampf(hw * 2.0 + 4.0, 14.0, 30.0)
		var a := clampf(hpbar_t / 0.5, 0.0, 1.0)
		var y2 := -hh - (vis_h - hh) - 4.0
		draw_rect(Rect2(-w2 * 0.5 - 1.0, y2 - 1.0, w2 + 2.0, 4.0), Color(0.07, 0.07, 0.12, 0.75 * a))
		if hp_trail > hp: draw_rect(Rect2(-w2 * 0.5, y2, w2 * hp_trail / max_hp, 2), Color(1, 1, 1, 0.85 * a))
		draw_rect(Rect2(-w2 * 0.5, y2, w2 * hp / max_hp, 2), Color(0.91, 0.38, 0.29, a))
	if estate == E_WIND and ai == "shooter":
		var a := center()
		draw_line(Vector2(0, -hh * 0.5), (target_pos - a).normalized() * 60.0 + Vector2(0, -hh * 0.5), Color(1, 0.5, 0.5, 0.35), 1.0)
