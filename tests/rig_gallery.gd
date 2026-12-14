extends Node2D
## Галерея анимаций рига героини для проверки глазами (скриншот через autoplay --scene=rig).

const LIST := ["idle", "run", "jump", "fall", "land", "roll", "hang", "climbup", "ladder", "wall", "dive", "dive_land", "hurt", "death", "drink", "interact"]
var rigs: Array = []
var t := 0.0

func _ready() -> void:
	var bg := ColorRect.new()
	bg.color = Color("2a3350")
	bg.size = Vector2(2000, 1000)
	bg.position = Vector2(-200, -200)
	add_child(bg)
	var cols := 8
	for i in LIST.size():
		var r := Rig.new()
		r.position = Vector2(40 + (i % cols) * 72, 70 + int(i / cols) * 90)
		add_child(r)
		rigs.append(r)
		var l := Label.new()
		l.text = LIST[i]
		l.add_theme_font_override("font", G.font)
		l.add_theme_font_size_override("font_size", 16)
		l.position = r.position + Vector2(-30, 6)
		add_child(l)
	var cam := Camera2D.new()
	cam.position = Vector2(300, 120)
	cam.zoom = Vector2(1.0, 1.0)
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--zoom="):
			var z := float(a.substr(7))
			cam.zoom = Vector2(z, z)
		if a.begins_with("--cam="):
			var c := a.substr(6).split(",")
			cam.position = Vector2(float(c[0]), float(c[1]))
	add_child(cam)
	cam.make_current()
	for i in LIST.size():
		(rigs[i] as Rig).play(LIST[i], 1.0, true)
	if G.tex("res://assets/icons/weapons/ata_qylyshy.png"):
		(rigs[0] as Rig).set_weapon(G.tex("res://assets/icons/weapons/ata_qylyshy.png"), Vector2(2, 8), 0.0)

func _process(dt: float) -> void:
	t += dt
	var hold := float(get_meta("hold", -1.0))
	for i in rigs.size():
		var r: Rig = rigs[i]
		if hold >= 0.0:
			continue
		if r.anim_done(): r.play(LIST[i], 1.0, true)
