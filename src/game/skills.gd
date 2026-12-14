class_name Skills
extends RefCounted
## Навыки (гранаты, ловушки, турели, силы). Урон берётся из data/skills.json.

static func use(it: Dictionary, p: Player, L: Level) -> void:
	var id: String = it["id"]
	var d := G.item_data(it)
	var base := float(d["dmg"])
	var f := float(p.facing)
	var hand := p.position + Vector2(f * 8.0, -20.0)
	match id:
		"asyq":
			Snd.play("asyk_throw")
			# автоприцел: асыки падают на ближайшего врага впереди (средний — точно в него)
			var tgt := _front_target(p, L, 240.0)
			for i in 3:
				var pr := Projectile.make("asyq", p, it, base)
				pr.position = hand
				pr.vel = Vector2(f * (170.0 + i * 55.0), -230.0 - i * 25.0)
				_lob_at(pr, hand, tgt, 0.8 + 0.2 * i)
				L.add_proj(pr)
		"otty_tas":
			Snd.play("asyk_throw")
			var pr2 := Projectile.make("fire_stone", p, it, base)
			pr2.position = hand
			pr2.vel = Vector2(f * 230.0, -220.0)
			_lob_at(pr2, hand, _front_target(p, L, 240.0), 1.0)
			L.add_proj(pr2)
		"qyzyl_burysh":
			Snd.play("asyk_throw")
			var pr3 := Projectile.make("pepper", p, it, base)
			pr3.position = hand
			pr3.vel = Vector2(f * 220.0, -200.0)
			_lob_at(pr3, hand, _front_target(p, L, 200.0), 1.0)
			L.add_proj(pr3)
		"kun_tasy":
			Snd.play("stun")
			var pr4 := Projectile.make("flash", p, it, base)
			pr4.position = p.center()
			L.add_proj(pr4)
		"shashu":
			Snd.play("pickup_coin")
			var tgt5 := _front_target(p, L, 240.0)
			for i in 5:
				var pr5 := Projectile.make("candy", p, it, base)
				pr5.position = hand
				pr5.vel = Vector2(f * randf_range(90.0, 260.0), randf_range(-320.0, -180.0))
				_lob_at(pr5, hand, tgt5, randf_range(0.65, 1.3))
				pr5.ctx["status"] = [["shashu", 5.0]]
				L.add_proj(pr5)
		"qaqpan":
			Snd.play("trap_snap", -6.0)
			L.add_ally(Ally.make("trap", p, it, base, p.position + Vector2(f * 12.0, 0)))
		"uly_tiken", "oshaq", "bal", "baiterek":
			Snd.play("trap_snap", -6.0)
			if id == "baiterek":
				L.fx.ring(p.position + Vector2(0, -6), 6, 80, Color("3fa86b"), 0.4, 3.0)
				for e in L.enemies:
					if not e.dead and e.active and e.center().distance_to(p.center()) < 86.0:
						Combat.hit_enemy(e, it, p, base, {"kb": Vector2.ZERO, "status": [["root", 3.0]]})
			else:
				L.add_ally(Ally.make(id, p, it, base, p.position + Vector2(f * 20.0, 0)))
		"berkut":
			Snd.play("eagle_screech")
			L.add_ally(Ally.make("berkut", p, it, base, p.position + Vector2(0, -40)))
		"qazan":
			Snd.play("trap_snap", -6.0)
			L.add_ally(Ally.make("qazan", p, it, base, p.position + Vector2(f * 14.0, 0)))
		"tobet":
			Snd.play("eagle_screech", -6.0, 0.6)
			L.add_ally(Ally.make("tobet", p, it, base, p.position + Vector2(f * 10.0, 0)))
		"boytumar":
			Snd.play("level_up")
			p.buffs["boytumar"] = [1.5, 1]
			L.fx.ring(p.center(), 6, 22, G.COLOR_GOLD, 1.5, 2.0)
		"arqan":
			var best: Enemy = null
			var bd := 190.0
			for e in L.enemies:
				if e.dead or not e.active: continue
				var dx: float = (e.position.x - p.position.x) * f
				if dx > 0 and dx < bd and abs(e.center().y - p.center().y) < 50:
					bd = dx
					best = e
			Snd.play("whip_crack")
			if best:
				L.fx.trail(PackedVector2Array([p.center(), best.center()]), Color("c8a070"), 0.2, 2.0)
				p.position.x = best.position.x - f * (best.hw + p.hw + 2.0)
				Combat.hit_enemy(best, it, p, base, {"kb": Vector2(f * 80.0, -40.0), "status": [["stun", 0.6]]})
				L.do_hitstop(0.06)
		"qoshqar":
			Snd.play("drum_boom", -4.0, 1.3)
			var pr6 := Projectile.make("ram", p, it, base)
			pr6.position = p.position + Vector2(f * 6.0, 0)
			pr6.vel = Vector2(f * 300.0, 0)
			L.add_proj(pr6)
		"qobyz_saryny":
			Snd.play("kobyz_spirit")
			L.fx.ring(p.center(), 10, 150, Color("9550a8"), 0.6, 3.0)
			for e in L.enemies:
				if not e.dead and e.active and e.center().distance_to(p.center()) < 150.0:
					e.add_status("slow", 5.0)
		"dauyl":
			Snd.play("whip_crack", -2.0, 0.6)
			var pr7 := Projectile.make("gust", p, it, base)
			pr7.position = p.center()
			L.add_proj(pr7)
		"aspan_zhebesi":
			Snd.play("bow_release")
			for i in 10:
				var pr8 := Projectile.make("rain_arrow", p, it, base)
				var ax := p.position.x + f * (30.0 + i * 14.0) + randf_range(-6, 6)
				# стрелы появляются под потолком, а не внутри него (низкие комнаты)
				var ay := p.position.y - 150.0 - randf_range(0, 60)
				var yy := p.position.y - 24.0
				while yy > ay and not L.point_solid(Vector2(ax, yy - 8.0)):
					yy -= 8.0
				pr8.position = Vector2(ax, maxf(ay, yy))
				pr8.vel = Vector2(f * 20.0, 380.0)
				pr8.life = 1.2
				L.add_proj(pr8)
		"kun_shuagy":
			Snd.play("explosion_fire", -2.0, 1.4)
			var pr9 := Projectile.make("sunbeam", p, it, base)
			pr9.position = p.center() + Vector2(f * 6.0, -2.0)
			pr9.vel = Vector2(f * 0.001, 0)
			pr9.ctx["status"] = [["burn", 4.0, 1.0 + 0.3 * L.bi]]
			L.add_proj(pr9)
			L.shake(3)
		"qyran":
			Snd.play("eagle_screech", -4.0, 1.3)
			var from := p.position
			var dist := 0.0
			while dist < 140.0:
				var nx := p.position.x + f * 8.0
				if L.rect_solid(Rect2(nx - p.hw, p.position.y - p.hh, p.hw * 2, p.hh - 1)): break
				p.position.x = nx
				dist += 8.0
			p.invuln = max(p.invuln, 0.25)
			var r := Rect2(min(from.x, p.position.x) - 8, p.position.y - 26, abs(p.position.x - from.x) + 16, 26)
			L.fx.trail(PackedVector2Array([from + Vector2(0, -14), p.position + Vector2(0, -14)]), Color(1, 1, 1, 0.7), 0.2, 6.0)
			for e in L.enemies_in(r):
				Combat.hit_enemy(e, it, p, base, {"kb": Vector2(f * 100.0, -60.0)})
			L.do_hitstop(0.05)
		_:
			push_warning("неизвестный навык " + id)

## Ближайший враг впереди героини (по направлению взгляда) в пределах дальности и по высоте.
static func _front_target(p: Player, L: Level, rng: float) -> Enemy:
	if not G.settings.get("auto_aim", true): return null
	var best: Enemy = null
	var bd := rng
	for e in L.enemies:
		if e.dead or not e.active: continue
		var dx: float = (e.center().x - p.position.x) * float(p.facing)
		if dx < 12.0 or dx > bd or absf(e.center().y - p.center().y) > 70.0: continue
		bd = dx
		best = e
	return best

## Время, за которое навесной снаряд (нач. верт. скорость vy, гравитация g) опустится на dy ниже старта.
static func _fall_time(vy: float, dy: float, g: float) -> float:
	var disc := vy * vy + 2.0 * g * dy
	if disc <= 0.0: return maxf(0.2, -vy / g)
	return maxf(0.2, (-vy + sqrt(disc)) / g)

## Навесной бросок в цель: горизонтальная скорость подбирается так, чтобы снаряд упал на
## расстоянии frac × (дистанция до цели). Снаряды с коротким сроком жизни (перец) рвутся над целью.
static func _lob_at(pr: Projectile, from: Vector2, tgt: Enemy, frac: float) -> void:
	if tgt == null or pr.grav <= 0.0: return
	var dx: float = absf(tgt.center().x - from.x) * frac
	var t := minf(_fall_time(pr.vel.y, tgt.center().y - from.y, pr.grav), pr.life)
	pr.vel.x = signf(pr.vel.x) * clampf(dx / t, 40.0, 330.0)
