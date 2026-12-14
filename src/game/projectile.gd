class_name Projectile
extends Node2D
## Снаряды и области урона героини, союзников и врагов.

const T := 16.0
const SPRITES := {
	"arrow": "res://assets/sprites/proj/arrow.png", "bolt": "res://assets/sprites/proj/bolt.png",
	"stone": "res://assets/sprites/proj/stone.png", "javelin": "res://assets/icons/weapons/laqtyru_nayza.png",
	"boomerang": "res://assets/icons/weapons/bumerang.png", "asyq": "res://assets/icons/skills/asyq.png",
	"ice_arrow": "res://assets/sprites/proj/ice_arrow.png", "snowball": "res://assets/sprites/proj/snowball.png",
	"icicle": "res://assets/sprites/proj/icicle.png", "fire_stone": "res://assets/icons/skills/otty_tas.png",
	"candy": "res://assets/icons/skills/shashu.png", "note": "res://assets/sprites/proj/note.png",
}

var level: Level
var kind := ""
var owner_node: Node = null
var team := 0
var it: Dictionary = {}
var dmg := 10.0
var vel := Vector2.ZERO
var grav := 0.0
var life := 2.0
var age := 0.0
var pierce := 0
var radius := 4.0
var hit := {}
var ctx := {}
var removed := false
var origin := Vector2.ZERO
var spr: Sprite2D
var col := Color.WHITE
var bounces := 0
var phase := 0
var spin := 0.0
var aoe_done := false

static func make(k: String, owner_n: Node, item: Dictionary, base_dmg: float) -> Projectile:
	var p := Projectile.new()
	p.kind = k
	p.owner_node = owner_n
	p.it = item
	p.dmg = base_dmg
	p.team = 0 if owner_n == null or owner_n.get("team") == 0 else 1
	p._setup()
	return p

func _setup() -> void:
	match kind:
		"arrow": life = 1.2; radius = 3.0; col = Color("dfe6f5")
		"bolt": life = 1.2; radius = 3.0; pierce = 99; col = Color("dfe6f5")
		"stone": life = 1.4; radius = 3.0; grav = 300.0; col = Color("9a8a7a"); ctx["status"] = [["stun", 0.6]]
		"javelin": life = 1.6; radius = 4.0; pierce = 99; spin = 0.0
		"boomerang": life = 2.2; radius = 6.0; pierce = 99; spin = 18.0
		"wave": life = 0.7; radius = 12.0; pierce = 99; col = Color("eebd47")
		"spirit": life = 3.0; radius = 5.0; col = Color("a8e6f0")
		"note": life = 0.9; radius = 4.0; col = Color("f4f6fb")
		"ring": life = 0.3; radius = 64.0; pierce = 99; col = Color("eebd47"); ctx["status"] = [["stun", 1.0]]
		"pulse": life = 0.3; radius = 72.0; pierce = 99; col = Color("e8614a")
		"fireball": life = 1.6; radius = 5.0; col = Color("ff8a3a")
		"bolt_chain": life = 1.0; radius = 4.0; col = Color("a8e6f0")
		"shockwave": life = 0.6; radius = 8.0; pierce = 99; col = Color("dfe6f5")
		"splash": life = 0.25; radius = 34.0; pierce = 99; col = Color("ff8a3a"); ctx["status"] = [["burn", 4.0, 1.0]]
		"burst": life = 0.3; radius = 42.0; pierce = 99; col = Color("fff0a0"); ctx["status"] = [["freeze", 1.5]]
		"asyq": life = 2.5; radius = 4.0; grav = 700.0; pierce = 2; spin = 14.0
		"fire_stone": life = 2.0; radius = 5.0; grav = 650.0
		"pepper": life = 0.4; radius = 6.0; grav = 650.0; col = Color("c93a3e")
		"flash": life = 0.25; radius = 70.0; pierce = 99; col = Color("fff0a0"); ctx["status"] = [["stun", 2.0]]
		"candy": life = 2.0; radius = 4.0; grav = 700.0; spin = 10.0
		"gust": life = 0.35; radius = 50.0; pierce = 99; col = Color("dfe6f5")
		"ram": life = 0.6; radius = 14.0; pierce = 99; col = Color("dfe6f5")
		"sunbeam": life = 0.35; radius = 10.0; pierce = 99; col = Color("fff0a0")
		"rain_arrow": life = 1.0; radius = 3.0; col = Color("dfe6f5")
		# вражеские
		"ice_arrow": life = 2.0; radius = 3.0; col = Color("a8e6f0")
		"snowball": life = 3.0; radius = 6.0; grav = 500.0; col = Color("f4f6fb")
		"icicle": life = 3.0; radius = 4.0; grav = 900.0; col = Color("a8e6f0")
		"orb": life = 4.0; radius = 6.0; col = Color("9a80ff")
		"ground_spike": life = 1.1; radius = 8.0; col = Color("a8e6f0")
		"boulder": life = 4.0; radius = 14.0; col = Color("f4f6fb")

func _ready() -> void:
	origin = position
	z_index = 20
	var path: String = SPRITES.get(kind, "")
	if path != "":
		var tx: Texture2D = G.tex(path)
		if tx:
			spr = Sprite2D.new()
			spr.texture = tx
			var s: float = clampf((radius * 2.0 + 6.0) / max(tx.get_width(), tx.get_height()), 0.25, 1.0)
			if kind in ["arrow", "bolt", "ice_arrow", "javelin"]: s = clampf(18.0 / tx.get_width(), 0.3, 1.0)
			if kind == "snowball" or kind == "boulder": s = radius * 2.2 / tx.get_width()
			spr.scale = Vector2(s, s)
			add_child(spr)
	if kind in ["ring", "pulse", "splash", "burst", "flash", "gust"]:
		_aoe()
	if kind == "ground_spike":
		Snd.play("boss_telegraph", -10.0, 1.5)

func reflect(by: Node) -> void:
	team = 0
	owner_node = by
	vel = -vel * 1.3
	dmg *= 2.0
	hit = {}
	life = 1.5
	Snd.play("parry", -4.0)

# ------------------------------------------------------------------ шаг
func step(dt: float) -> void:
	age += dt
	life -= dt
	if life <= 0.0:
		_expire()
		return
	match kind:
		"spirit":
			var e := level.nearest_enemy(position, 260.0)
			if e:
				var want := (e.center() - position).normalized() * 220.0
				vel = vel.lerp(want, clampf(4.0 * dt, 0.0, 1.0))
			else:
				vel = vel.lerp(Vector2(0, -20), dt)
			if randf() < 0.5: level.fx.particle(position, Vector2.ZERO, Color(0.66, 0.9, 0.94, 0.7), 0.3, 1.0, -20)
		"boomerang", "javelin":
			var ret_t := 0.45 if kind == "boomerang" else 0.55
			if phase == 0 and age > ret_t:
				phase = 1
				hit = {}
				ctx["returning"] = true
			if phase == 1 and owner_node and is_instance_valid(owner_node):
				var to := (owner_node as Node2D).global_position + Vector2(0, -14) - position
				vel = vel.lerp(to.normalized() * 420.0, clampf(6.0 * dt, 0.0, 1.0))
				if to.length() < 14.0:
					removed = true
					return
		"orb":
			var p := level.player
			var want2 := (p.center() - position).normalized() * 70.0
			vel = vel.lerp(want2, clampf(1.5 * dt, 0.0, 1.0))
		"shockwave":
			# ползёт по полу
			var ahead := position + Vector2(sign(vel.x) * 6.0, 0)
			if level.point_solid(ahead + Vector2(0, -4)) or not level.point_solid(ahead + Vector2(0, 4)):
				_expire()
				return
			if randf() < 0.7: level.fx.particle(position + Vector2(randf_range(-4, 4), 0), Vector2(0, -60), Color("dfe6f5"), 0.3, 2.0, 200)
		"ground_spike":
			if age < 0.6:
				if randf() < 0.5: level.fx.particle(position + Vector2(randf_range(-8, 8), 0), Vector2(0, -30), Color("a8e6f0"), 0.3, 1.0, 0)
				return
			if not aoe_done:
				aoe_done = true
				Snd.play("hit_ice_shatter", -6.0)
				level.fx.ice_shards(position + Vector2(0, -10), 8)
		"fireball":
			if randf() < 0.8: level.fx.particle(position, Vector2(randf_range(-20, 20), -30), Color("ff8a3a"), 0.3, 2.0, -50)
		"note":
			vel.y = sin(age * 18.0) * 60.0
	vel.y += grav * dt
	var np := position + vel * dt
	if kind not in ["ring", "pulse", "splash", "burst", "flash", "gust", "spirit", "wave", "ground_spike", "sunbeam", "ram"] and level.point_solid(np):
		if kind == "asyq" or kind == "candy":
			if bounces < 3:
				bounces += 1
				if level.point_solid(Vector2(np.x, position.y)): vel.x = -vel.x * 0.7
				else: vel.y = -abs(vel.y) * 0.6
				Snd.play("asyk_throw", -12.0, 1.4)
				np = position + vel * dt
			else:
				_expire()
				return
		elif phase == 0 and (kind == "boomerang" or kind == "javelin"):
			phase = 1
			ctx["returning"] = true
			hit = {}
			np = position
		else:
			_on_wall()
			return
	position = np
	if spr:
		if spin != 0.0: spr.rotation += spin * dt
		else: spr.rotation = vel.angle()
	if kind == "wave": radius = 10.0 + age * 18.0
	if kind == "ground_spike" and age < 0.6: return
	_collide()
	queue_redraw()

func _collide() -> void:
	if team == 0:
		for e in level.enemies:
			if e.dead or not e.active or hit.has(e): continue
			if _overlaps(e.rect()):
				hit[e] = true
				_hit_enemy(e)
				if removed: return
				if pierce <= 0:
					_impact()
					return
				pierce -= 1
	else:
		var p := level.player
		if not p.dead and not hit.has(p) and _overlaps(p.rect().grow(-1)):
			var applied := p.take_damage(dmg, self)
			if team == 0: return   # отражено щитом
			# попал или заблокирован щитом — снаряд гаснет; сквозь перекат (неуязвимость) пролетает
			if applied or not p.is_invuln():
				hit[p] = true
				if kind in ["ground_spike", "boulder"]: return
				_impact()
		# союзник Көкжал / турели врагов не трогают

func _overlaps(r: Rect2) -> bool:
	if kind in ["ring", "pulse", "splash", "burst", "flash", "gust"]:
		return false   # области бьют один раз в _aoe
	var c := Vector2(clampf(position.x, r.position.x, r.end.x), clampf(position.y, r.position.y, r.end.y))
	if kind == "ground_spike":
		return Rect2(position.x - 8, position.y - 28, 16, 28).intersects(r)
	if kind == "ram":
		return Rect2(position.x - 14, position.y - 26, 28, 26).intersects(r)
	if kind == "sunbeam":
		return Rect2(position.x - (0 if vel.x > 0 else 160), position.y - 6, 160, 12).intersects(r)
	return c.distance_to(position) <= radius

func _aoe() -> void:
	# мгновенная область: ring, pulse, splash, burst, flash, gust
	match kind:
		"ring": level.fx.ring(position, 8, radius, col, 0.3, 3.0)
		"pulse": level.fx.ring(position, 10, radius, col, 0.3, 4.0)
		"splash":
			level.fx.burst(position, 24, Color("ff8a3a"), 120, 0.5, 300, 2.0, 0.4)
			Snd.play("explosion_fire", -4.0)
		"burst":
			level.fx.ring(position, 6, radius, col, 0.35, 3.0)
			level.fx.burst(position, 30, Color("fff0a0"), 160, 0.6, 50, 2.0, 0.2)
		"flash":
			level.fx.ring(position, 6, radius, col, 0.3, 5.0)
			level.fx.burst(position, 30, Color("fff0a0"), 200, 0.4, 0, 1.0, 0.0)
		"gust": level.fx.ring(position, 6, radius, col, 0.3, 2.0)
	if team != 0:
		var p := level.player
		if p.center().distance_to(position) < radius + 8.0:
			p.take_damage(dmg, self)
		return
	for e in level.enemies:
		if e.dead or not e.active: continue
		if e.center().distance_to(position) < radius + max(e.hw, 8.0):
			var dir: float = sign(e.center().x - position.x)
			if dir == 0.0: dir = 1.0
			var kb := Vector2(dir * 120.0, -60.0)
			if kind == "pulse" or kind == "gust": kb = Vector2(dir * 300.0, -120.0)
			_apply(e, kb)

func _hit_enemy(e: Node) -> void:
	var dir: float = sign(vel.x) if vel.x != 0.0 else 1.0
	var kb := Vector2(dir * 60.0, -30.0)
	if kind == "wave": kb = Vector2(dir * 140.0, -40.0)
	if kind == "ram": kb = Vector2(dir * 260.0, -100.0)
	_apply(e, kb)
	match kind:
		"fireball": _explode(30.0, [["burn", 4.0, 1.0 + 0.3 * level.bi]])
		"fire_stone": _explode(40.0, [["burn", 4.0, 1.0 + 0.3 * level.bi]])
		"bolt_chain": _chain(e)
		"arrow", "bolt", "ice_arrow": Snd.play("arrow_hit", -6.0, 1.0, 0.1)

func _apply(e: Node, kb: Vector2) -> void:
	var c := ctx.duplicate()
	c["kb"] = kb
	c["dist"] = origin.distance_to(position)
	if not it.is_empty() and owner_node is Player:
		Combat.hit_enemy(e, it, owner_node, dmg, c)
	elif not it.is_empty():
		Combat.hit_enemy(e, it, null, dmg, c)
	else:
		e.take_hit(dmg, false, kb, c)
		for s in c.get("status", []): e.add_status(s[0], s[1], s[2] if s.size() > 2 else 1.0)
	if kind == "note":
		var st: Dictionary = e.status.get("slow", {})
		e.add_status("slow", 2.0)
		if int(st.get("stacks", 0)) >= 4:
			e.add_status("freeze", 2.0)
			e.status.erase("slow")

func _explode(r: float, st: Array) -> void:
	level.fx.burst(position, 26, Color("ff8a3a"), 150, 0.5, 100, 2.0, 0.3)
	level.fx.ring(position, 4, r, Color("ffb050"), 0.25, 2.0)
	Snd.play("explosion_fire", -4.0)
	level.shake(3)
	for e in level.enemies:
		if e.dead or hit.has(e): continue
		if e.center().distance_to(position) < r + e.hw:
			var c := ctx.duplicate()
			c["status"] = st
			c["kb"] = Vector2(sign(e.center().x - position.x) * 120.0, -80.0)
			if not it.is_empty(): Combat.hit_enemy(e, it, owner_node as Player, dmg * 0.7, c)
	removed = true

func _chain(first: Node) -> void:
	var done := {first: true}
	var cur: Node2D = first
	for i in 2:
		var best: Node = null
		var bd := 100.0
		for e in level.enemies:
			if e.dead or done.has(e): continue
			var d := cur.global_position.distance_to(e.global_position)
			if d < bd:
				bd = d
				best = e
		if best == null: break
		done[best] = true
		level.fx.trail(PackedVector2Array([(cur as Node).call("center"), best.call("center")]), Color("a8e6f0"), 0.15, 2.0)
		_apply(best, Vector2.ZERO)
		cur = best
	Snd.play("stun", -6.0, 1.4)

func _impact() -> void:
	if kind in ["asyq", "candy"] and bounces < 3: return
	level.fx.burst(position, 6, col, 70, 0.25, 200, 1.0, 0.2)
	removed = true

func _on_wall() -> void:
	match kind:
		"fireball", "fire_stone": _explode(36.0, [["burn", 4.0, 1.0 + 0.3 * level.bi]])
		"snowball", "boulder":
			level.fx.burst(position, 16, Color("f4f6fb"), 120, 0.4, 300, 2.0, 0.4)
			Snd.play("hit_ice_shatter", -8.0)
		"icicle":
			level.fx.ice_shards(position, 8)
			Snd.play("hit_ice_shatter", -8.0)
		"pepper": _pepper_cloud()
		_:
			level.fx.burst(position, 4, col, 50, 0.2, 200, 1.0, 0.2)
	removed = true

func _pepper_cloud() -> void:
	var c := Projectile.make("splash", owner_node, it, dmg)
	c.ctx["status"] = [["burn", 3.0, 1.0 + 0.3 * level.bi], ["slow", 2.0]]
	c.position = position
	level.add_proj(c)

func _expire() -> void:
	if kind == "fire_stone": _explode(40.0, [["burn", 4.0, 1.0 + 0.3 * level.bi]])
	if kind == "pepper": _pepper_cloud()
	removed = true

func _draw() -> void:
	if spr: return
	# эффекты без спрайтов (волна, дух, нота, огонь, луч)
	match kind:
		"wave":
			var a := 1.0 - age / 0.7
			var dir: float = sign(vel.x)
			for i in 3:
				var rr := radius - i * 4.0
				if rr > 2.0:
					draw_arc(Vector2(-dir * rr * 0.6, 0), rr, -0.9 if dir > 0 else PI - 0.9, 0.9 if dir > 0 else PI + 0.9, 10, Color(col, a * (1.0 - i * 0.3)), 2.0)
		"spirit":
			draw_circle(Vector2.ZERO, 4.0, Color(col, 0.8))
			draw_circle(Vector2.ZERO, 2.0, Color(1, 1, 1, 0.9))
		"fireball":
			draw_circle(Vector2.ZERO, 5.0, Color("ff8a3a"))
			draw_circle(Vector2.ZERO, 3.0, Color("fff0a0"))
		"orb":
			draw_circle(Vector2.ZERO, 6.0, Color(col, 0.8))
			draw_circle(Vector2.ZERO, 3.0, Color(1, 1, 1, 0.8))
		"bolt_chain":
			draw_circle(Vector2.ZERO, 3.0, col)
		"ground_spike":
			if age < 0.6:
				draw_rect(Rect2(-9, -2, 18, 2), Color(col, 0.4 + 0.4 * sin(age * 30.0)))
			else:
				var k: float = clampf((age - 0.6) / 0.08, 0.0, 1.0)
				var h := 26.0 * k
				draw_colored_polygon(PackedVector2Array([Vector2(-8, 0), Vector2(0, -h), Vector2(8, 0)]), col)
				draw_colored_polygon(PackedVector2Array([Vector2(-3, 0), Vector2(0, -h * 0.8), Vector2(3, 0)]), Color("f4f6fb"))
		"sunbeam":
			var w := 160.0
			var x0 := 0.0 if vel.x > 0 else -w
			draw_rect(Rect2(x0, -5, w, 10), Color(1.0, 0.95, 0.6, 0.6 * (life / 0.35)))
			draw_rect(Rect2(x0, -2, w, 4), Color(1, 1, 1, 0.9 * (life / 0.35)))
		"ram":
			draw_circle(Vector2(0, -12), 10.0, Color(0.9, 0.95, 1.0, 0.35))
		"shockwave":
			draw_colored_polygon(PackedVector2Array([Vector2(-6, 0), Vector2(0, -10), Vector2(6, 0)]), Color(col, 0.8))
		"note":
			draw_circle(Vector2.ZERO, 2.5, col)
			draw_line(Vector2(2, 0), Vector2(2, -7), col, 1.0)
		"pepper":
			draw_circle(Vector2.ZERO, 3.0, col)
		"arrow", "bolt", "ice_arrow", "rain_arrow":
			var d := vel.normalized()
			draw_line(-d * 8.0, d * 4.0, col, 1.0)
			draw_line(d * 4.0, d * 1.0 + d.orthogonal() * 2.0, col, 1.0)
		"stone":
			draw_circle(Vector2.ZERO, 3.0, col)
		"snowball", "boulder":
			draw_circle(Vector2.ZERO, radius, col)
		"icicle":
			draw_colored_polygon(PackedVector2Array([Vector2(-3, -6), Vector2(3, -6), Vector2(0, 6)]), col)
		_:
			draw_circle(Vector2.ZERO, radius * 0.6, col)
