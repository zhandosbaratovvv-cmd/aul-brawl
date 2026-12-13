extends Node
func _ready():
	var l := Label.new(); l.text = "Наурыз: Жеті дәм — әғқңөұүһі ӘҒҚҢӨҰҮҺІ «Ұлыс оң болсын!»"; l.position = Vector2(10, 10); add_child(l)
	await get_tree().create_timer(0.5).timeout
	var img := get_viewport().get_texture().get_image()
	img.save_png("/tmp/claude-0/s/256869879774/scratchpad/shot_test.png")
	get_tree().quit()
