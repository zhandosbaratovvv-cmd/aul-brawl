class_name Ally
extends Node2D
## Ловушки, зоны, турели и союзники героини: қақпан, шипы, огонь, мёд, беркут, казан,
## төбет, призрачный Көкжал.

const T := 16.0
var level: Level
var kind := ""
var owner_p: Player
var it: Dictionary = {}
var dmg := 10.0
var life := 10.0
var age := 0.0
var removed := false
var team := 0
var spr: Sprite2D
var cd := 0.0
var vel := Vector2.ZERO
var target: Node = null
var state := 0
var hit := {}
var facing := 1

static func make(k: String, p: Player, item: Dictionary, base: float, pos: Vector2) -> Ally:
	var a := Ally.new()
	a.kind = k
	a.owner_p = p
	a.it = item
	a.dmg = base
	a.position = pos
	match k:
		"trap": a.life = 20.0
		"uly_tiken", "oshaq", "bal": a.life = 6.0
		"berkut": a.life = 15.0
		"qazan": a.life = 12.0
		"tobet": a.life = 20.0
		"kokzhal": a.life = 99999.0
	return a

func _ready() -> void:
	z_index = 8
	var path := ""
	match kind:
		"trap": path = "res://assets/icons/skills/qaqpan.png"
		"uly_tiken": path = "res://assets/icons/skills/uly_tiken.png"
		"oshaq": path = "res://assets/icons/skills/oshaq.png"
		"bal": path = "res://assets/icons/skills/bal.png"
		"berkut": path = "res://assets/icons/skills/berkut.png"
		"qazan": path = "res://assets/props/kazan.png"
		"tobet": path = "res://assets/icons/skills/tobet.png"
		"kokzhal": path = "res://assets/sprites/bosses/kokzhal.png"
	var tx: Texture2D = G.tex(path)
	if tx:
		spr = Sprite2D.new()
		spr.texture = tx
		var target_h := 14.0
		match kind:
			"berkut": target_h = 18.0
			"qazan": target_h = 18.0
			"tobet": target_h = 18.0
			"kokzhal": target_h = 30.0
			"trap": target_h = 10.0
		var s := target_h / tx.get_height()
		spr.scale = Vector2(s, s)
		spr.offset = Vector2(0, -tx.get_height() * 0.5)
		if kind == "berkut": spr.offset = Vector2.ZERO
		if kind in ["uly_tiken", "oshaq", "bal"]: spr.modulate.a = 0.85
		add_child(spr)
	if kind == "kokzhal": modulate = Color(0.8, 0.9, 1.2, 0.85)

func step(dt: float) -> void:
	age += dt
	life -= dt
	cd -= dt
	if life <= 0.0:
		level.fx.snow_puff(position + Vector2(0, -6), 8)
		removed = true
		return
	match kind:
		"trap":
			for e in level.enemies:
				if e.dead or not e.active or e.flying: continue
				if Rect2(position.x - 8, position.y - 8, 16, 8).intersects(e.rect()):
					Snd.play("trap_snap")
					Combat.hit_enemy(e, it, owner_p, dmg, {"kb": Vector2.ZERO, "status": [["root", 3.0]]})
					level.fx.sparks(position + Vector2(0, -4), Vector2.UP, 8, Color("dfe6f5"))
					removed = true
					return
		"uly_tiken", "oshaq", "bal":
			if cd <= 0.0:
				cd = 0.5
				for e in level.enemies:
					if e.dead or not e.active: continue
					if Rect2(position.x - 26, position.y - 12, 52, 12).intersects(e.rect()):
						var st := []
						match kind:
							"uly_tiken": st = [["poison", 6.0, 1.0 + 0.3 * level.bi]]
							"oshaq": st = [["burn", 3.0, 1.0 + 0.3 * level.bi]]
							"bal": st = [["honey", 1.0]]
						if dmg > 0.0: Combat.hit_enemy(e, it, owner_p, dmg, {"kb": Vector2.ZERO, "status": st, "no_crit": true})
						else:
							for s in st: e.add_status(s[0], s[1])
			if randf() < 0.3:
				var c := Color("3fa86b") if kind == "uly_tiken" else (Color("ff8a3a") if kind == "oshaq" else Color("eebd47"))
				level.fx.particle(position + Vector2(randf_range(-24, 24), -2), Vector2(0, -30), c, 0.4, 1.0, -20)
		"berkut":
			_berkut(dt)
		"qazan":
			if cd <= 0.0:
				var e := level.nearest_enemy(position + Vector2(0, -10), 180.0, true)
				if e:
					cd = 1.0
					var pr := Projectile.make("fireball", owner_p, it, dmg)
					pr.position = position + Vector2(0, -16)
					var d := e.center() - pr.position
					pr.vel = Vector2(d.x * 1.4, -180.0)
					pr.grav = 500.0
					pr.ctx["status"] = [["burn", 3.0, 1.0]]
					level.add_proj(pr)
					Snd.play("asyk_throw", -10.0, 0.7)
		"tobet", "kokzhal":
			_dog(dt)

func _berkut(dt: float) -> void:
	var p := owner_p
	match state:
		0:
			var home := p.position + Vector2(-p.facing * 14.0, -46.0 + sin(age * 3.0) * 4.0)
			position = position.lerp(home, clampf(5.0 * dt, 0.0, 1.0))
			facing = p.facing
			if cd <= 0.0:
				var e := level.nearest_enemy(position, 200.0, true)
				if e:
					target = e
					state = 1
					hit = {}
					Snd.play("eagle_screech", -10.0, 1.2)
		1:
			if target == null or not is_instance_valid(target) or target.dead:
				state = 2
				return
			var to: Vector2 = target.center() - position
			facing = int(sign(to.x)) if to.x != 0 else facing
			position += to.normalized() * 340.0 * dt
			if to.length() < 10.0:
				Combat.hit_enemy(target, it, p, dmg, {"kb": Vector2(facing * 50.0, -30.0)})
				level.fx.sparks(target.center(), Vector2.UP, 5, Color("dfe6f5"))
				state = 2
				cd = 1.1
		2:
			position += Vector2(0, -200.0 * dt)
			if age > 0 and position.y < p.position.y - 40.0: state = 0
			if cd < 0.6: state = 0
	if spr: spr.flip_h = facing < 0

func _dog(dt: float) -> void:
	var p := owner_p
	vel.y = min(vel.y + 1500.0 * dt, 420.0)
	var e := level.nearest_enemy(position + Vector2(0, -8), 220.0)
	var tx := p.position.x - p.facing * 20.0
	if e: tx = e.position.x
	var dx := tx - position.x
	var spd := 190.0 if kind == "kokzhal" else 160.0
	vel.x = clampf(dx * 6.0, -spd, spd)
	if abs(dx) > 4.0: facing = int(sign(dx))
	# прыжок через препятствие
	var ahead := position + Vector2(facing * 10.0, -8.0)
	if level.point_solid(ahead) and level.point_solid(position + Vector2(0, 2)):
		vel.y = -380.0
	var np := position + vel * dt
	if level.point_solid(np + Vector2(0, 0.5)) and vel.y >= 0.0:
		np.y = floor(np.y / T) * T
		vel.y = 0.0
	if level.point_solid(Vector2(np.x + facing * 6.0, np.y - 6.0)):
		np.x = position.x
	# не теряться: телепорт к героине, если далеко
	if position.distance_to(p.position) > 400.0:
		np = p.position + Vector2(-p.facing * 16.0, 0)
	position = np
	if e and cd <= 0.0 and e.center().distance_to(position + Vector2(0, -8)) < 26.0:
		cd = 0.9 if kind == "tobet" else 0.7
		var base := dmg if kind == "tobet" else 8.0 * (1.0 + 0.6 * level.bi)
		if it.is_empty():
			e.take_hit(base, false, Vector2(facing * 90.0, -50.0), {})
		else:
			Combat.hit_enemy(e, it, p, base, {"kb": Vector2(facing * 90.0, -50.0)})
		Snd.play("hit_flesh", -8.0, 1.3)
	if spr:
		spr.flip_h = facing < 0
		spr.position.y = -abs(sin(age * 14.0)) * 2.0 if abs(vel.x) > 10.0 else 0.0
