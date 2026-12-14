class_name Rig
extends Node2D
## Cut-out риг: части спрайта (из картинки нейросети, нарезанной tools/art/cut_hero.py)
## вращаются вокруг суставов по позам скелета. Позы интерполируются; поверх — сквош-стретч,
## вторичная пружинная анимация (коса, перья үкі), вспышка урона.
##
## Описание рига: assets/sprites/hero/rig.json
## { "parts": { "<name>": {"img": "file.png", "pivot": [px,py], "parent": "<name>|root",
##                         "pos": [x,y], "z": int, "dark": bool} }, "hand": "fore_f", "hand_tip": [x,y] }

signal anim_event(name: String)

const JOINTS := ["torso", "head", "arm_f", "fore_f", "arm_b", "fore_b", "leg_f", "shin_f", "leg_b", "shin_b", "braid1", "braid2", "feather"]

var parts := {}          # name -> Node2D (сустав)
var sprites := {}        # name -> Sprite2D/Polygon2D
var rest_pos := {}       # name -> Vector2
var body: Node2D         # корень, который сквошится
var hand_node: Node2D    # точка хвата оружия
var weapon_sprite: Sprite2D
var weapon_angle := 0.0
var weapon_visible := false

var _anim: Array = []    # [[pose, dur], ...]
var _anim_loop := false
var _anim_t := 0.0
var _anim_i := 0
var _anim_name := ""
var _speed := 1.0
var cur_pose := {}
var squash := Vector2.ONE
var _sq_vel := Vector2.ZERO

# вторичная анимация (пружины): name -> [angle, vel]
var _springs := {"braid1": [0.0, 0.0], "braid2": [0.0, 0.0], "feather": [0.0, 0.0]}
var _prev_global := Vector2.ZERO
var move_vel := Vector2.ZERO   # передаётся из контроллера
var tint := Color(1, 1, 1, 1)
var flash := 0.0
var costume_mat: ShaderMaterial = null

# ------------------------------------------------------------------ позы
## Углы в градусах: положительный = «вперёд» (по направлению взгляда) для рук/ног,
## наклон корпуса вперёд — положительный. root — смещение корня (пиксели).
const POSES := {
	"stand": {},
	"idle2": {"torso": 2, "head": -2, "arm_f": 4, "arm_b": -4, "root": Vector2(0, 1)},
	"run1": {"torso": 10, "leg_f": 38, "shin_f": -20, "leg_b": -32, "shin_b": -45, "arm_f": -35, "fore_f": 40, "arm_b": 35, "fore_b": 30, "root": Vector2(0, 0), "head": -6},
	"run2": {"torso": 12, "leg_f": 12, "shin_f": -60, "leg_b": -12, "shin_b": -10, "arm_f": -10, "fore_f": 50, "arm_b": 10, "fore_b": 40, "root": Vector2(0, -2), "head": -8},
	"run3": {"torso": 10, "leg_f": -32, "shin_f": -45, "leg_b": 38, "shin_b": -20, "arm_f": 35, "fore_f": 30, "arm_b": -35, "fore_b": 40, "root": Vector2(0, 0), "head": -6},
	"run4": {"torso": 12, "leg_f": -12, "shin_f": -10, "leg_b": 12, "shin_b": -60, "arm_f": 10, "fore_f": 40, "arm_b": -10, "fore_b": 50, "root": Vector2(0, -2), "head": -8},
	"jump": {"torso": 6, "leg_f": 50, "shin_f": -70, "leg_b": -10, "shin_b": -40, "arm_f": 60, "fore_f": 30, "arm_b": -50, "fore_b": 20, "head": -4},
	"fall": {"torso": 0, "leg_f": 25, "shin_f": -30, "leg_b": -15, "shin_b": -25, "arm_f": 120, "fore_f": 20, "arm_b": 100, "fore_b": 20, "head": 4},
	"land": {"torso": 20, "leg_f": 50, "shin_f": -80, "leg_b": 30, "shin_b": -80, "root": Vector2(0, 5), "arm_f": 20, "arm_b": -20, "head": 6},
	"roll1": {"torso": 60, "leg_f": 80, "shin_f": -110, "leg_b": 70, "shin_b": -110, "arm_f": 60, "arm_b": 40, "root": Vector2(0, 8), "head": 20},
	"roll2": {"torso": 180, "leg_f": 90, "shin_f": -120, "leg_b": 80, "shin_b": -120, "arm_f": 90, "arm_b": 70, "root": Vector2(0, 12), "head": 20},
	"roll3": {"torso": 300, "leg_f": 80, "shin_f": -110, "leg_b": 70, "shin_b": -110, "arm_f": 60, "arm_b": 40, "root": Vector2(0, 8), "head": 20},
	"hang": {"torso": -4, "arm_f": 170, "fore_f": 0, "arm_b": 165, "fore_b": 0, "leg_f": 10, "shin_f": -10, "leg_b": -8, "shin_b": -5, "root": Vector2(0, 0)},
	"climbup": {"torso": 30, "arm_f": 120, "fore_f": 40, "arm_b": 100, "fore_b": 50, "leg_f": 70, "shin_f": -90, "leg_b": 10, "shin_b": -40, "root": Vector2(0, -4)},
	"ladder1": {"torso": -2, "arm_f": 160, "fore_f": 20, "arm_b": 110, "fore_b": 40, "leg_f": 40, "shin_f": -60, "leg_b": 0, "shin_b": -10},
	"ladder2": {"torso": -2, "arm_f": 110, "fore_f": 40, "arm_b": 160, "fore_b": 20, "leg_f": 0, "shin_f": -10, "leg_b": 40, "shin_b": -60},
	"wall1": {"torso": -10, "arm_f": 150, "fore_f": 30, "arm_b": 120, "fore_b": 40, "leg_f": 60, "shin_f": -70, "leg_b": 20, "shin_b": -40},
	"wall2": {"torso": -10, "arm_f": 120, "fore_f": 40, "arm_b": 150, "fore_b": 30, "leg_f": 20, "shin_f": -40, "leg_b": 60, "shin_b": -70},
	"dive": {"torso": 20, "arm_f": 160, "fore_f": 10, "arm_b": 140, "fore_b": 10, "leg_f": 30, "shin_f": -60, "leg_b": 20, "shin_b": -50, "head": 10},
	"dive_hit": {"torso": 35, "arm_f": 40, "fore_f": 0, "arm_b": 20, "leg_f": 60, "shin_f": -90, "leg_b": 40, "shin_b": -90, "root": Vector2(0, 6), "head": 15},
	"hurt": {"torso": -18, "head": -15, "arm_f": -40, "fore_f": 30, "arm_b": -60, "fore_b": 30, "leg_f": 10, "leg_b": -20, "root": Vector2(-2, 0)},
	"dead1": {"torso": -40, "head": -20, "arm_f": -80, "arm_b": -100, "leg_f": 20, "shin_f": -20, "leg_b": -10, "root": Vector2(-3, 4)},
	"dead2": {"torso": -88, "head": -10, "arm_f": -150, "arm_b": -160, "leg_f": 0, "shin_f": 0, "leg_b": -5, "root": Vector2(-6, 13)},
	"drink": {"torso": -6, "head": -25, "arm_f": 120, "fore_f": 100, "arm_b": 5, "fore_b": 20},
	"drink2": {"torso": -8, "head": -30, "arm_f": 130, "fore_f": 110, "arm_b": 5, "fore_b": 20, "root": Vector2(0, 1)},
	"throw_w": {"torso": -12, "arm_f": -150, "fore_f": 40, "arm_b": 40, "leg_f": 20, "leg_b": -20, "head": -4},
	"throw_s": {"torso": 18, "arm_f": 70, "fore_f": 0, "arm_b": -30, "leg_f": 30, "shin_f": -10, "leg_b": -25, "head": 6},
	"cast": {"torso": 4, "arm_f": 95, "fore_f": 0, "arm_b": 70, "fore_b": 10, "head": -4},
	"place": {"torso": 40, "arm_f": 50, "fore_f": 10, "leg_f": 60, "shin_f": -80, "leg_b": 20, "shin_b": -60, "root": Vector2(0, 5), "head": 10},
	"interact": {"torso": 8, "arm_f": 70, "fore_f": 20, "head": 4},
	# ---- оружие ближнего боя
	"slash_w1": {"torso": -14, "arm_f": -160, "fore_f": 30, "arm_b": 30, "leg_f": 15, "leg_b": -15, "head": -6, "wpn": -40},
	"slash_s1": {"torso": 20, "arm_f": 70, "fore_f": 0, "arm_b": -30, "leg_f": 35, "shin_f": -10, "leg_b": -25, "head": 8, "wpn": 0, "root": Vector2(3, 1)},
	"slash_w2": {"torso": 10, "arm_f": 40, "fore_f": 60, "arm_b": -20, "leg_f": 25, "leg_b": -20, "wpn": 60},
	"slash_s2": {"torso": -8, "arm_f": 150, "fore_f": 10, "arm_b": 20, "leg_f": 30, "leg_b": -25, "wpn": -10, "root": Vector2(3, 0)},
	"slash_w3": {"torso": -20, "arm_f": -170, "fore_f": 20, "arm_b": 60, "leg_f": 10, "shin_f": -30, "leg_b": -10, "head": -10, "wpn": -60, "root": Vector2(-2, -1)},
	"slash_s3": {"torso": 30, "arm_f": 40, "fore_f": -10, "arm_b": -50, "leg_f": 50, "shin_f": -30, "leg_b": -35, "head": 12, "wpn": 10, "root": Vector2(5, 3)},
	"thrust_w": {"torso": -6, "arm_f": 40, "fore_f": 100, "arm_b": 30, "fore_b": 60, "leg_f": 20, "leg_b": -20, "wpn": -100, "root": Vector2(-3, 0)},
	"thrust_s": {"torso": 16, "arm_f": 88, "fore_f": 0, "arm_b": 70, "fore_b": 20, "leg_f": 40, "shin_f": -10, "leg_b": -30, "wpn": -90, "root": Vector2(6, 1)},
	"heavy_w": {"torso": -24, "arm_f": -190, "fore_f": 10, "arm_b": -170, "fore_b": 20, "leg_f": 20, "shin_f": -20, "leg_b": -20, "head": -10, "wpn": -30, "root": Vector2(-3, -1)},
	"heavy_s": {"torso": 38, "arm_f": 30, "fore_f": -10, "arm_b": 20, "fore_b": -5, "leg_f": 55, "shin_f": -40, "leg_b": -30, "head": 16, "wpn": 20, "root": Vector2(6, 5)},
	"whip_w": {"torso": -16, "arm_f": -130, "fore_f": 50, "arm_b": 30, "head": -6, "wpn": -20},
	"whip_s": {"torso": 14, "arm_f": 95, "fore_f": -5, "arm_b": -30, "leg_f": 25, "leg_b": -20, "head": 4, "wpn": -90, "root": Vector2(2, 0)},
	"stab_w": {"torso": -4, "arm_f": 20, "fore_f": 110, "arm_b": 40, "wpn": -100},
	"stab_s": {"torso": 10, "arm_f": 85, "fore_f": 5, "arm_b": -20, "leg_f": 25, "leg_b": -15, "wpn": -90, "root": Vector2(3, 0)},
	"punch_w": {"torso": -4, "arm_f": 10, "fore_f": 120, "arm_b": 60, "fore_b": 90, "wpn": -100},
	"punch_s": {"torso": 12, "arm_f": 90, "fore_f": 0, "arm_b": -20, "fore_b": 90, "leg_f": 25, "leg_b": -20, "wpn": -90, "root": Vector2(4, 0)},
	"bow_draw": {"torso": -4, "arm_f": 90, "fore_f": 0, "arm_b": 70, "fore_b": 110, "head": 0, "wpn": -90, "leg_f": 15, "leg_b": -15},
	"bow_rel": {"torso": -8, "arm_f": 92, "fore_f": 0, "arm_b": 40, "fore_b": 60, "head": -2, "wpn": -90, "root": Vector2(-1, 0), "leg_f": 15, "leg_b": -15},
	"shield_up": {"torso": 6, "arm_f": 70, "fore_f": 60, "arm_b": 10, "fore_b": 40, "leg_f": 25, "shin_f": -15, "leg_b": -20, "wpn": -150, "root": Vector2(0, 1)},
	"shield_bash": {"torso": 16, "arm_f": 90, "fore_f": 10, "leg_f": 40, "shin_f": -15, "leg_b": -30, "wpn": -180, "root": Vector2(4, 1)},
	"play": {"torso": 0, "arm_f": 60, "fore_f": 70, "arm_b": 30, "fore_b": 100, "head": 8, "wpn": -60},
	"play2": {"torso": 3, "arm_f": 70, "fore_f": 60, "arm_b": 35, "fore_b": 90, "head": 12, "wpn": -60, "root": Vector2(0, 1)},
	"ladle_w": {"torso": -12, "arm_f": -100, "fore_f": 60, "arm_b": 20, "wpn": -20},
	"ladle_s": {"torso": 24, "arm_f": 60, "fore_f": 30, "arm_b": -30, "leg_f": 30, "leg_b": -20, "wpn": 60, "root": Vector2(3, 2)},
	"air_s": {"torso": 30, "arm_f": 30, "fore_f": 20, "arm_b": -40, "leg_f": 60, "shin_f": -60, "leg_b": 10, "shin_b": -50, "wpn": 40},
}

const ANIMS := {
	"idle": {"loop": true, "f": [["stand", 0.6], ["idle2", 0.6]]},
	"run": {"loop": true, "f": [["run1", 0.09], ["run2", 0.09], ["run3", 0.09], ["run4", 0.09]]},
	"jump": {"loop": false, "f": [["jump", 0.12]]},
	"fall": {"loop": false, "f": [["fall", 0.2]]},
	"land": {"loop": false, "f": [["land", 0.05], ["stand", 0.1]]},
	"roll": {"loop": false, "f": [["roll1", 0.05], ["roll2", 0.11], ["roll3", 0.11], ["land", 0.05]]},
	"hang": {"loop": false, "f": [["hang", 0.1]]},
	"climbup": {"loop": false, "f": [["climbup", 0.1], ["land", 0.08]]},
	"ladder": {"loop": true, "f": [["ladder1", 0.16], ["ladder2", 0.16]]},
	"ladder_idle": {"loop": false, "f": [["ladder1", 0.1]]},
	"wall": {"loop": true, "f": [["wall1", 0.14], ["wall2", 0.14]]},
	"dive": {"loop": false, "f": [["jump", 0.06], ["dive", 0.1]]},
	"dive_land": {"loop": false, "f": [["dive_hit", 0.08], ["land", 0.12], ["stand", 0.1]]},
	"hurt": {"loop": false, "f": [["hurt", 0.06], ["hurt", 0.12], ["stand", 0.1]]},
	"death": {"loop": false, "f": [["hurt", 0.1], ["dead1", 0.25], ["dead2", 0.35]]},
	"drink": {"loop": true, "f": [["drink", 0.2], ["drink2", 0.2]]},
	"interact": {"loop": false, "f": [["interact", 0.15], ["stand", 0.1]]},
}

func _ready() -> void:
	# части имеют z от -3 до +3 относительно рига; поднимаем весь риг над тайлами и фоном
	z_index = 10
	body = Node2D.new()
	body.name = "Body"
	add_child(body)
	_build()
	_prev_global = global_position

func _build() -> void:
	var path := "res://assets/sprites/hero/rig.json"
	var def = null
	if FileAccess.file_exists(path):
		def = JSON.parse_string(FileAccess.get_file_as_string(path))
	if def is Dictionary and def.has("parts"):
		_build_from_def(def)
	else:
		_build_placeholder()
	weapon_sprite = Sprite2D.new()
	weapon_sprite.visible = false
	weapon_sprite.z_index = 5
	if hand_node: hand_node.add_child(weapon_sprite)

func _make_joint(name: String, parent: Node2D, pos: Vector2, z: int) -> Node2D:
	var j := Node2D.new()
	j.name = name
	j.position = pos
	j.z_index = z
	j.z_as_relative = true
	parent.add_child(j)
	parts[name] = j
	rest_pos[name] = pos
	return j

func _build_from_def(def: Dictionary) -> void:
	var pd: Dictionary = def["parts"]
	var order := ["root"]
	var built := {"root": body}
	# строим в порядке зависимостей
	var guard := 0
	while built.size() <= pd.size() and guard < 50:
		guard += 1
		for name in pd:
			if built.has(name): continue
			var p: Dictionary = pd[name]
			if not built.has(p["parent"]): continue
			var par: Node2D = built[p["parent"]]
			var j := _make_joint(name, par, Vector2(p["pos"][0], p["pos"][1]), int(p.get("z", 0)))
			var tex: Texture2D = G.tex("res://assets/sprites/hero/" + p["img"])
			if tex:
				var s := Sprite2D.new()
				s.texture = tex
				s.centered = false
				s.offset = -Vector2(p["pivot"][0], p["pivot"][1])
				if p.get("dark", false): s.modulate = Color(0.72, 0.72, 0.82)
				j.add_child(s)
				sprites[name] = s
			built[name] = j
	var hn: String = def.get("hand", "fore_f")
	hand_node = Node2D.new()
	var tip = def.get("hand_tip", [0, 8])
	hand_node.position = Vector2(tip[0], tip[1])
	if parts.has(hn): parts[hn].add_child(hand_node)

func _build_placeholder() -> void:
	## ВРЕМЕННАЯ заглушка для разработки, пока нет нарезанной героини от нейросети.
	var mk := func(name: String, parent: Node2D, pos: Vector2, size: Vector2, col: Color, z: int) -> Node2D:
		var j := _make_joint(name, parent, pos, z)
		var pg := Polygon2D.new()
		pg.polygon = PackedVector2Array([Vector2(-size.x / 2, 0), Vector2(size.x / 2, 0), Vector2(size.x / 2, size.y), Vector2(-size.x / 2, size.y)])
		pg.color = col
		j.add_child(pg)
		sprites[name] = pg
		return j
	var red := Color("c93a3e")
	var skin := Color("f6c9b0")
	var dark := Color("2b2a45")
	var torso: Node2D = mk.call("torso", body, Vector2(0, -14), Vector2(8, -12), red, 0)
	(sprites["torso"] as Polygon2D).polygon = PackedVector2Array([Vector2(-4, 0), Vector2(4, 0), Vector2(4, -12), Vector2(-4, -12)])
	mk.call("leg_b", body, Vector2(-1, -14), Vector2(3, 7), Color("14415e"), -2)
	mk.call("shin_b", parts["leg_b"], Vector2(0, 7), Vector2(3, 7), Color("4a2e22"), 0)
	mk.call("leg_f", body, Vector2(1, -14), Vector2(3, 7), Color("1e6082"), 2)
	mk.call("shin_f", parts["leg_f"], Vector2(0, 7), Vector2(3, 7), Color("6e4632"), 0)
	mk.call("arm_b", torso, Vector2(0, -11), Vector2(2.5, 6), Color("99243a"), -3)
	mk.call("fore_b", parts["arm_b"], Vector2(0, 6), Vector2(2.5, 5), skin, 0)
	var head: Node2D = _make_joint("head", torso, Vector2(0, -12), 1)
	var hp := Polygon2D.new()
	hp.polygon = PackedVector2Array([Vector2(-4, 0), Vector2(4, 0), Vector2(4, -8), Vector2(-4, -8)])
	hp.color = skin
	head.add_child(hp)
	var cap := Polygon2D.new()
	cap.polygon = PackedVector2Array([Vector2(-4.5, -6), Vector2(4.5, -6), Vector2(3, -10), Vector2(-3, -10)])
	cap.color = red
	head.add_child(cap)
	sprites["head"] = hp
	var f: Node2D = _make_joint("feather", head, Vector2(0, -10), 0)
	var fp := Polygon2D.new()
	fp.polygon = PackedVector2Array([Vector2(-1, 0), Vector2(1, 0), Vector2(2, -6), Vector2(0, -7)])
	fp.color = Color("f4f6fb")
	f.add_child(fp)
	var b1: Node2D = _make_joint("braid1", head, Vector2(-3, -2), -1)
	var bp := Polygon2D.new()
	bp.polygon = PackedVector2Array([Vector2(-1, 0), Vector2(1, 0), Vector2(1, 7), Vector2(-1, 7)])
	bp.color = dark
	b1.add_child(bp)
	var b2: Node2D = _make_joint("braid2", b1, Vector2(0, 7), 0)
	var bp2 := Polygon2D.new()
	bp2.polygon = PackedVector2Array([Vector2(-1, 0), Vector2(1, 0), Vector2(0.5, 7), Vector2(-0.5, 7)])
	bp2.color = dark
	b2.add_child(bp2)
	mk.call("arm_f", torso, Vector2(0, -11), Vector2(2.5, 6), Color("e8614a"), 3)
	mk.call("fore_f", parts["arm_f"], Vector2(0, 6), Vector2(2.5, 5), skin, 0)
	hand_node = Node2D.new()
	hand_node.position = Vector2(0, 5)
	parts["fore_f"].add_child(hand_node)

## Костюм: шейдер перекраски красных тканей на всех частях (кроме оружия).
func set_costume(id: String) -> void:
	costume_mat = Costumes.material(id)
	for k in sprites:
		var s = sprites[k]
		if s is CanvasItem: (s as CanvasItem).material = costume_mat

# ------------------------------------------------------------------ анимации
func play(name: String, speed := 1.0, restart := false) -> void:
	if name == _anim_name and not restart:
		_speed = speed
		return
	if not ANIMS.has(name): return
	var a: Dictionary = ANIMS[name]
	var fr := []
	for f in a["f"]: fr.append([POSES[f[0]], f[1]])
	_start(name, fr, a["loop"], speed)

## Своя последовательность поз: [[pose_name_or_dict, длительность], ...]
func play_seq(name: String, seq: Array, loop := false) -> void:
	var fr := []
	for f in seq:
		var p = f[0]
		if p is String: p = POSES.get(p, {})
		fr.append([p, f[1]])
	_start(name, fr, loop, 1.0)

func _start(name: String, fr: Array, loop: bool, speed: float) -> void:
	_anim_name = name
	_anim = fr
	_anim_loop = loop
	_anim_t = 0.0
	_anim_i = 0
	_speed = speed
	_from_pose = cur_pose.duplicate()

var _from_pose := {}

func anim_name() -> String:
	return _anim_name

func anim_done() -> bool:
	return not _anim_loop and _anim_i >= _anim.size()

func _process(dt: float) -> void:
	if _anim.is_empty(): return
	_anim_t += dt * _speed
	while _anim_i < _anim.size() and _anim_t >= float(_anim[_anim_i][1]):
		_anim_t -= float(_anim[_anim_i][1])
		_from_pose = _anim[_anim_i][0]
		_anim_i += 1
		if _anim_i >= _anim.size():
			if _anim_loop:
				_anim_i = 0
			else:
				_anim_t = 0.0
				break
	var target: Dictionary
	var k := 1.0
	if _anim_i < _anim.size():
		target = _anim[_anim_i][0]
		var d: float = max(0.001, float(_anim[_anim_i][1]))
		k = clamp(_anim_t / d, 0.0, 1.0)
		k = k * k * (3.0 - 2.0 * k)   # smoothstep
	else:
		target = _anim[_anim.size() - 1][0]
	cur_pose = _blend(_from_pose, target, k)
	_apply(cur_pose, dt)

func _blend(a: Dictionary, b: Dictionary, k: float) -> Dictionary:
	var r := {}
	for key in JOINTS:
		r[key] = lerp(float(a.get(key, 0.0)), float(b.get(key, 0.0)), k)
	r["root"] = (a.get("root", Vector2.ZERO) as Vector2).lerp(b.get("root", Vector2.ZERO), k)
	r["wpn"] = lerp(float(a.get("wpn", 0.0)), float(b.get("wpn", 0.0)), k)
	return r

func _apply(p: Dictionary, dt: float) -> void:
	body.position = (p.get("root", Vector2.ZERO) as Vector2).round()
	for key in ["arm_f", "fore_f", "arm_b", "fore_b", "leg_f", "shin_f", "leg_b", "shin_b"]:
		if parts.has(key):
			parts[key].rotation = -deg_to_rad(float(p.get(key, 0.0)))
	if parts.has("torso"): parts["torso"].rotation = deg_to_rad(float(p.get("torso", 0.0)))
	if parts.has("head"): parts["head"].rotation = deg_to_rad(float(p.get("head", 0.0)))
	# вторичная анимация: коса и перья — пружины, реагируют на скорость и повороты
	var gv = (global_position - _prev_global) / max(dt, 0.001)
	_prev_global = global_position
	var lean := clampf(-gv.x * scale.x * 0.12 + gv.y * 0.05, -70.0, 70.0)
	var body_rot := float(p.get("torso", 0.0)) + float(p.get("head", 0.0))
	for key in _springs:
		var sp: Array = _springs[key]
		var target := lean - body_rot * (0.9 if key != "feather" else 0.4)
		if key == "feather": target = clampf(lean * 0.6 - body_rot * 0.3, -40.0, 40.0)
		if key == "braid2": target = lean * 1.2 - body_rot
		var stiff := 140.0 if key == "feather" else 90.0
		var damp := 9.0 if key == "feather" else 7.0
		sp[1] += (target - sp[0]) * stiff * dt - sp[1] * damp * dt
		sp[0] += sp[1] * dt
		sp[0] = clampf(sp[0], -120.0, 120.0)
		if parts.has(key):
			parts[key].rotation = deg_to_rad(sp[0]) if key != "braid2" else deg_to_rad(sp[0] - (_springs["braid1"][0]))
	# сквош-стретч
	_sq_vel += (Vector2.ONE - squash) * 220.0 * dt - _sq_vel * 14.0 * dt
	squash += _sq_vel * dt
	body.scale = squash
	weapon_angle = float(p.get("wpn", 0.0))
	if weapon_sprite:
		weapon_sprite.visible = weapon_visible
		weapon_sprite.rotation = -deg_to_rad(weapon_angle)
	# вспышка
	if flash > 0.0:
		flash -= dt
		modulate = Color(3, 3, 3, 1) if int(flash * 30.0) % 2 == 0 else tint
	else:
		modulate = tint

func punch_squash(s: Vector2) -> void:
	squash = s
	_sq_vel = Vector2.ZERO

func set_weapon(tex: Texture2D, grip: Vector2 = Vector2.ZERO, rot_deg := 0.0) -> void:
	if weapon_sprite == null: return
	weapon_sprite.texture = tex
	weapon_sprite.centered = false
	weapon_sprite.offset = -grip
	weapon_sprite.set_meta("base_rot", rot_deg)

func hand_global() -> Vector2:
	if hand_node: return hand_node.global_position
	return global_position + Vector2(0, -14)
