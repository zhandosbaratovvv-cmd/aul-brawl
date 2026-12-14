class_name Actor
extends Node2D
## Базовый класс для героини, врагов, снарядов-тел: тайловая физика AABB, статусы, урон.
## position — середина низа хитбокса (ноги).

const T := 16.0

var level: Node = null          # Level
var vel := Vector2.ZERO
var hw := 5.0                   # половина ширины хитбокса
var hh := 26.0                  # высота хитбокса
var gravity := 1500.0
var max_fall := 420.0
var on_floor := false
var on_wall := 0                # -1 стена слева, 1 справа
var hit_ceiling := false
var drop_timer := 0.0           # > 0 — проваливаемся сквозь платформы
var facing := 1
var ignore_platforms := false
var push := Vector2.ZERO        # внешний снос (ветер босса), сбрасывается каждый шаг
var collide_world := true

# бой
var hp := 100.0
var max_hp := 100.0
var dead := false
var invuln := 0.0
var flash := 0.0
var team := 0                   # 0 — героиня и союзники, 1 — враги
var knock_res := 0.0            # 0..1 сопротивление отбрасыванию
var hitstun := 0.0

# статусы: name -> {t: время, v: сила, src}
var status := {}

func _init() -> void:
	pass

func rect() -> Rect2:
	return Rect2(position.x - hw, position.y - hh, hw * 2.0, hh)

func center() -> Vector2:
	return Vector2(position.x, position.y - hh * 0.5)

# ------------------------------------------------------------------ движение
func move_body(dt: float) -> void:
	hit_ceiling = false
	on_wall = 0
	var pv := push
	push = Vector2.ZERO
	if not collide_world:
		position += (vel + pv) * dt
		return
	var dx := (vel.x + pv.x) * dt
	var dy := (vel.y + pv.y) * dt
	# дробим большие шаги, чтобы не проскакивать тайлы
	var steps := int(ceil(max(abs(dx), abs(dy)) / 7.0))
	steps = clampi(steps, 1, 8)
	var was_floor := on_floor
	on_floor = false
	for i in steps:
		_move_x(dx / steps)
		_move_y(dy / steps)
	if not on_floor and was_floor and vel.y >= 0.0:
		# проверка «пол прямо под ногами» (чтобы не дрожать на ступеньках)
		if _solid_below(1.0):
			on_floor = true

func _move_x(dx: float) -> void:
	if dx == 0.0: return
	var g: Node = level
	var nx := position.x + dx
	var top := position.y - hh + 0.5
	var bot := position.y - 0.5
	var ty0 := int(floor(top / T))
	var ty1 := int(floor(bot / T))
	if dx > 0.0:
		var tx := int(floor((nx + hw) / T))
		for ty in range(ty0, ty1 + 1):
			if g.is_solid(tx, ty):
				position.x = tx * T - hw - 0.01
				on_wall = 1
				vel.x = 0.0 if vel.x > 0.0 else vel.x
				return
	else:
		var tx := int(floor((nx - hw) / T))
		for ty in range(ty0, ty1 + 1):
			if g.is_solid(tx, ty):
				position.x = (tx + 1) * T + hw + 0.01
				on_wall = -1
				vel.x = 0.0 if vel.x < 0.0 else vel.x
				return
	position.x = nx

func _move_y(dy: float) -> void:
	if dy == 0.0: return
	var g: Node = level
	var ny := position.y + dy
	var lx := int(floor((position.x - hw + 0.5) / T))
	var rx := int(floor((position.x + hw - 0.5) / T))
	if dy > 0.0:
		var ty := int(floor(ny / T))
		for tx in range(lx, rx + 1):
			var t: int = g.tile(tx, ty)
			if g.solid_t(t):
				position.y = ty * T
				on_floor = true
				vel.y = 0.0
				return
			if not ignore_platforms and drop_timer <= 0.0 and position.y <= ty * T + 0.01:
				if t == LevelGen.T_PLAT or (t == LevelGen.T_LADDER and g.tile(tx, ty - 1) != LevelGen.T_LADDER):
					position.y = ty * T
					on_floor = true
					vel.y = 0.0
					return
		position.y = ny
	else:
		var ty2 := int(floor((ny - hh) / T))
		for tx in range(lx, rx + 1):
			if g.is_solid(tx, ty2):
				position.y = (ty2 + 1) * T + hh + 0.01
				hit_ceiling = true
				vel.y = 0.0
				return
		position.y = ny

func _solid_below(d: float) -> bool:
	var g: Node = level
	var ty := int(floor((position.y + d) / T))
	var lx := int(floor((position.x - hw + 0.5) / T))
	var rx := int(floor((position.x + hw - 0.5) / T))
	for tx in range(lx, rx + 1):
		var t: int = g.tile(tx, ty)
		if g.solid_t(t): return true
		if (t == LevelGen.T_PLAT) and drop_timer <= 0.0 and not ignore_platforms and abs(position.y - ty * T) < 0.6: return true
	return false

func apply_gravity(dt: float, mult := 1.0) -> void:
	vel.y = min(vel.y + gravity * mult * dt, max_fall)

func tile_at_feet() -> int:
	return level.tile(int(floor(position.x / T)), int(floor((position.y - 1.0) / T)))

func tile_at_center() -> int:
	return level.tile(int(floor(position.x / T)), int(floor((position.y - hh * 0.5) / T)))

func wall_ahead(dir: int, dist := 2.0) -> bool:
	var x := position.x + dir * (hw + dist)
	var tx := int(floor(x / T))
	var ty0 := int(floor((position.y - hh + 1.0) / T))
	var ty1 := int(floor((position.y - 1.0) / T))
	for ty in range(ty0, ty1 + 1):
		if level.is_solid(tx, ty): return true
	return false

func ledge_ahead(dir: int) -> bool:
	## нет пола впереди (для врагов, чтобы не падали)
	var x := position.x + dir * (hw + 3.0)
	var tx := int(floor(x / T))
	var ty := int(floor((position.y + 2.0) / T))
	var t: int = level.tile(tx, ty)
	return not (level.solid_t(t) or t == LevelGen.T_PLAT)

# ------------------------------------------------------------------ статусы
func add_status(name: String, time: float, power := 1.0) -> void:
	if dead: return
	if G.has_bata("uzaq_dert") and team == 1: time *= 1.5
	var cur: Dictionary = status.get(name, {"t": 0.0, "v": 0.0, "stacks": 0})
	cur["t"] = max(cur["t"], time)
	cur["v"] = max(cur["v"], power)
	cur["stacks"] = min(int(cur.get("stacks", 0)) + 1, 5)
	cur["tick"] = cur.get("tick", 0.0)
	status[name] = cur
	on_status_added(name)

func on_status_added(_name: String) -> void:
	pass

func has_status(name: String) -> bool:
	return status.has(name) and status[name]["t"] > 0.0

func update_status(dt: float) -> void:
	var rm := []
	for k in status:
		var s: Dictionary = status[k]
		s["t"] -= dt
		if k == "burn" or k == "poison":
			s["tick"] += dt
			if s["tick"] >= 0.5:
				s["tick"] -= 0.5
				var dmg: float = 2.5 * float(s["v"]) if k == "burn" else 1.5 * float(s["v"]) * int(s["stacks"])
				dot_damage(dmg, k)
		if s["t"] <= 0.0: rm.append(k)
	for k in rm:
		status.erase(k)

func dot_damage(dmg: float, kind: String) -> void:
	pass

func is_controlled() -> bool:
	## оглушён / заморожен
	return has_status("stun") or has_status("freeze")

func is_rooted() -> bool:
	return has_status("root") or is_controlled()

func speed_mult() -> float:
	var m := 1.0
	if has_status("slow"): m *= 0.5
	if has_status("honey"): m *= 0.55
	return m
