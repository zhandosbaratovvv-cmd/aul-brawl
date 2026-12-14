extends Node
## Точка входа: главное меню. Для автотестов: --scene=<имя> [--shot=путь] [--frames=N].

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var scene := "title"
	for a in args:
		if a.begins_with("--scene="): scene = a.substr(8)
	if scene == "title":
		G.goto("title")
	else:
		get_tree().root.call_deferred("add_child", load("res://tests/autoplay.gd").new())
