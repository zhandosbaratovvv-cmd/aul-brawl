extends Node
## Глобальное состояние игры «Наурыз: Жеті дәм»: данные, мета-прогрессия, настройки,
## состояние забега, сохранения, управление вводом, смена сцен.

const TILE := 16
const VERSION := "1.0"
const SAVE_META := "user://meta.json"
const SAVE_RUN := "user://run.json"
const SAVE_SETTINGS := "user://settings.json"

const COLOR_K := Color("c93a3e")   # Күш — красный
const COLOR_A := Color("9550a8")   # Айла — фиолетовый
const COLOR_T := Color("3fa86b")   # Төзім — зелёный
const COLOR_GOLD := Color("eebd47")
const COLOR_NUR := Color("a8e6f0")
const COLOR_TEXT := Color("f4f6fb")
const COLOR_DIM := Color("7a7f9e")
const COLOR_BAD := Color("e8614a")
const COLOR_GOOD := Color("74c96a")

const STAT_NAMES := {"k": "Күш", "a": "Айла", "t": "Төзім"}
const QUALITY_NAMES := ["", "+", "++", "Аңыз"]
const RUNE_IDS := ["baishesh", "tulpar", "barys", "samuryq", "shanyraq", "temirqazyq"]
const RUNE_NAMES := {"baishesh": "Бәйшешек", "tulpar": "Тұлпар тұяғы", "barys": "Барыс тырнағы",
	"samuryq": "Самұрық қауырсыны", "shanyraq": "Шаңырақ", "temirqazyq": "Темірқазық"}
const RUNE_DESC := {"baishesh": "Выращивает лозу на ростках весны: ↑ у ростка.",
	"tulpar": "Удар сверху пробивает треснувший пол.",
	"barys": "Лазание по стенам: прижмись к стене в прыжке.",
	"samuryq": "Двойной прыжок.",
	"shanyraq": "Телепорты-шаңырақ: действие у круга.",
	"temirqazyq": "Вся карта биома открыта сразу."}
const ING_IDS := ["su", "tuz", "un", "dan", "et", "sut", "mai"]
const ING_NAMES := ["Су", "Тұз", "Ұн", "Дән", "Ет", "Сүт", "Май"]

const BIOME_HP := [1.0, 1.55, 2.3, 3.2, 4.3, 5.6, 7.2]
const BIOME_DMG := [1.0, 1.3, 1.65, 2.0, 2.4, 2.85, 3.3]
const ZHULDYZ := [
	{"hp": 1.0, "dmg": 1.0, "count": 1.0, "elite": 0.08, "flask": 0},
	{"hp": 1.25, "dmg": 1.25, "count": 1.1, "elite": 0.12, "flask": 0},
	{"hp": 1.5, "dmg": 1.5, "count": 1.2, "elite": 0.15, "flask": -1},
	{"hp": 1.8, "dmg": 1.75, "count": 1.3, "elite": 0.18, "flask": -1},
	{"hp": 2.2, "dmg": 2.0, "count": 1.4, "elite": 0.22, "flask": -2},
	{"hp": 2.6, "dmg": 2.3, "count": 1.5, "elite": 0.26, "flask": -2},
]

var weapons := {}
var skills := {}
var batas := {}
var enemies := {}
var bosses := {}
var biomes := []

var meta := {}
var settings := {}
var run := {}          # пустой словарь = забега нет

var rng := RandomNumberGenerator.new()
var _tex_cache := {}
var font: Font = preload("res://assets/fonts/unifont.otf")
var current_scene: Node = null
var paused_by_system := false

signal run_changed

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_load_data()
	_setup_input()
	load_settings()
	load_meta()
	get_tree().auto_accept_quit = false
	get_tree().quit_on_go_back = false

# ---------------------------------------------------------------- данные
func _read_json(path: String):
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		push_error("нет файла " + path)
		return null
	return JSON.parse_string(f.get_as_text())

func _load_data() -> void:
	weapons = _read_json("res://data/weapons.json")
	skills = _read_json("res://data/skills.json")
	batas = _read_json("res://data/batas.json")
	enemies = _read_json("res://data/enemies.json")
	bosses = _read_json("res://data/bosses.json")
	biomes = _read_json("res://data/biomes.json")

## Загрузка текстуры по пути res:// с кэшем. Возвращает null, если файла нет.
func tex(path: String) -> Texture2D:
	if _tex_cache.has(path):
		return _tex_cache[path]
	var t: Texture2D = null
	if ResourceLoader.exists(path):
		t = load(path)
	_tex_cache[path] = t
	return t

func icon_for(kind: String, id: String) -> Texture2D:
	match kind:
		"w": return tex("res://assets/icons/weapons/%s.png" % id)
		"s": return tex("res://assets/icons/skills/%s.png" % id)
		"b": return tex("res://assets/icons/bata/%s.png" % id)
		"r": return tex("res://assets/icons/runes/%s.png" % id)
		"i": return tex("res://assets/icons/ingredients/%s.png" % id)
		"f": return tex("res://assets/icons/food/%s.png" % id)
		"m": return tex("res://assets/icons/misc/%s.png" % id)
	return null

func stat_color(s: String) -> Color:
	match s:
		"k": return COLOR_K
		"a": return COLOR_A
		"t": return COLOR_T
	return COLOR_TEXT

# ---------------------------------------------------------------- ввод
const ACTIONS := {
	"left": [KEY_A, KEY_LEFT], "right": [KEY_D, KEY_RIGHT], "up": [KEY_W, KEY_UP], "down": [KEY_S, KEY_DOWN],
	"jump": [KEY_SPACE, KEY_Z], "roll": [KEY_SHIFT, KEY_L], "atk1": [KEY_J, KEY_X], "atk2": [KEY_K, KEY_C],
	"sk1": [KEY_U, KEY_1], "sk2": [KEY_I, KEY_2], "heal": [KEY_H, KEY_Q], "interact": [KEY_E, KEY_F],
	"map": [KEY_M, KEY_TAB], "pause": [KEY_ESCAPE, KEY_P],
	"ui_accept_g": [KEY_ENTER], }
const PAD_BUTTONS := {
	"jump": [JOY_BUTTON_A], "roll": [JOY_BUTTON_B], "atk1": [JOY_BUTTON_X], "atk2": [JOY_BUTTON_Y],
	"sk1": [JOY_BUTTON_LEFT_SHOULDER], "sk2": [JOY_BUTTON_RIGHT_SHOULDER], "interact": [JOY_BUTTON_RIGHT_STICK],
	"pause": [JOY_BUTTON_START], "map": [JOY_BUTTON_BACK], "heal": [JOY_BUTTON_LEFT_STICK],
	"left": [JOY_BUTTON_DPAD_LEFT], "right": [JOY_BUTTON_DPAD_RIGHT], "up": [JOY_BUTTON_DPAD_UP], "down": [JOY_BUTTON_DPAD_DOWN], }

func _setup_input() -> void:
	for a in ACTIONS:
		if not InputMap.has_action(a):
			InputMap.add_action(a, 0.35)
		for k in ACTIONS[a]:
			var e := InputEventKey.new(); e.physical_keycode = k
			InputMap.action_add_event(a, e)
	for a in PAD_BUTTONS:
		if not InputMap.has_action(a):
			InputMap.add_action(a, 0.35)
		for b in PAD_BUTTONS[a]:
			var e := InputEventJoypadButton.new(); e.button_index = b
			InputMap.action_add_event(a, e)
	var axes := {"left": [JOY_AXIS_LEFT_X, -1.0], "right": [JOY_AXIS_LEFT_X, 1.0], "up": [JOY_AXIS_LEFT_Y, -1.0], "down": [JOY_AXIS_LEFT_Y, 1.0],
		"heal": [JOY_AXIS_TRIGGER_LEFT, 1.0], "interact": [JOY_AXIS_TRIGGER_RIGHT, 1.0]}
	for a in axes:
		var e := InputEventJoypadMotion.new(); e.axis = axes[a][0]; e.axis_value = axes[a][1]
		InputMap.action_add_event(a, e)

func vibrate(ms: int) -> void:
	if settings.get("vibration", true) and OS.has_feature("mobile"):
		Input.vibrate_handheld(ms)

# ---------------------------------------------------------------- настройки
func default_settings() -> Dictionary:
	return {"music": 0.7, "sfx": 0.85, "vibration": true, "shake": 1.0, "assist": false,
		"touch_scale": 1.0, "touch_alpha": 0.55, "touch_layout": {}, "show_timer": true,
		"auto_aim": true, "dmg_numbers": true, "hints": true}

func load_settings() -> void:
	settings = default_settings()
	var d = _read_user(SAVE_SETTINGS)
	if d is Dictionary:
		for k in d: settings[k] = d[k]

func save_settings() -> void:
	_write_user(SAVE_SETTINGS, settings)

# ---------------------------------------------------------------- мета
func default_meta() -> Dictionary:
	return {
		"version": VERSION,
		"unlocked": [],          # id предметов, открытых через өрнек
		"blueprints": [],        # найденные, но не открытые өрнек
		"upgrades": {"flask": 0, "usta": 0, "keep": 0, "start_choice": 0, "reroll": 0},
		"runes": [],
		"wins": 0, "zhuldyz_max": 0, "deaths": 0, "runs": 0, "kills": 0, "best_time": 0.0,
		"bosses_killed": [],
		"bestiary": {},          # id -> {seen, kills}
		"costumes": ["nauryz"], "costume": "nauryz",
		"tutorial_done": false, "intro_seen": false,
		"daily": {},             # "2026-12-13" -> {"best_biome": n, "time": t, "done": bool}
		"ingredients_ever": [],
		"kokzhal_ally": false,
	}

func load_meta() -> void:
	meta = default_meta()
	var d = _read_user(SAVE_META)
	if d is Dictionary:
		for k in d: meta[k] = d[k]
		var dm := default_meta()
		for k in dm["upgrades"]:
			if not meta["upgrades"].has(k): meta["upgrades"][k] = 0

func save_meta() -> void:
	_write_user(SAVE_META, meta)

func has_rune(r: String) -> bool:
	return r in meta["runes"]

func is_unlocked(id: String) -> bool:
	if weapons.has(id):
		return int(weapons[id].get("unlock", 0)) == 0 or id in meta["unlocked"]
	if skills.has(id):
		return int(skills[id].get("unlock", 0)) == 0 or id in meta["unlocked"]
	return true

func bestiary_add(id: String, killed: bool) -> void:
	var b: Dictionary = meta["bestiary"]
	if not b.has(id): b[id] = {"seen": 0, "kills": 0}
	if killed: b[id]["kills"] = int(b[id]["kills"]) + 1
	else: b[id]["seen"] = int(b[id]["seen"]) + 1

# ---------------------------------------------------------------- файлы
func _read_user(path: String):
	if not FileAccess.file_exists(path): return null
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null: return null
	return JSON.parse_string(f.get_as_text())

func _write_user(path: String, data) -> void:
	var tmp := path + ".tmp"
	var f := FileAccess.open(tmp, FileAccess.WRITE)
	if f == null: return
	f.store_string(JSON.stringify(data))
	f.close()
	DirAccess.rename_absolute(ProjectSettings.globalize_path(tmp), ProjectSettings.globalize_path(path))

# ---------------------------------------------------------------- забег
func flask_max() -> int:
	var z: int = int(run.get("zhuldyz", 0))
	var m := 1 + int(meta["upgrades"]["flask"]) + int(ZHULDYZ[z]["flask"])
	if settings.get("assist", false): m += 1
	return max(1, m)

func new_run(daily := false, zhuldyz := 0) -> void:
	var seed_v: int
	if daily:
		var d := Time.get_date_dict_from_system()
		seed_v = int(d["year"]) * 10000 + int(d["month"]) * 100 + int(d["day"])
	else:
		seed_v = randi()
	run = {
		"seed": seed_v, "daily": daily, "zhuldyz": zhuldyz, "biome": 0, "alt": false,
		"time": 0.0, "hp": -1.0, "stats": {"k": 0, "a": 0, "t": 0},
		"weapons": [null, null], "skills": [null, null], "batas": [],
		"flask": 0, "tenge": 0, "nur": 0, "kills": 0, "elites": 0,
		"curse": 0, "ingredients": [], "items_found": 0, "deaths_cause": "",
		"revive_used": false, "biome_times": [], "max_hit": 0, "tumars": 0,
		"level_seed": 0, "phase": "hub", "ally": false,
	}
	rng.seed = seed_v
	var start_w := "ata_qylyshy"
	run["weapons"][0] = make_item("ata_qylyshy", 1, 0)
	run["weapons"][1] = make_item("sadaq" if rng.randf() < 0.5 else "qalqan", 1, 0)
	run["skills"][0] = make_item("asyq", 1, 0)
	run["flask"] = flask_max()
	run["ally"] = bool(meta.get("kokzhal_ally", false))
	run["tenge"] = int(meta.get("bank_tenge", 0))
	meta["bank_tenge"] = 0
	meta["runs"] = int(meta["runs"]) + 1
	save_meta()
	emit_signal("run_changed")

func has_run() -> bool:
	return not run.is_empty()

func max_hp() -> float:
	if run.is_empty(): return 100.0
	var s: Dictionary = run["stats"]
	return 100.0 + 8.0 * (int(s["k"]) + int(s["a"])) + 18.0 * int(s["t"])

func has_bata(id: String) -> bool:
	return not run.is_empty() and id in run["batas"]

func save_run() -> void:
	if run.is_empty() or run.get("ended", false): return
	_write_user(SAVE_RUN, run)

## Сохранение «на входе в уровень»: запоминаем снимок забега и пишем его на диск.
## Выход/сворачивание посреди уровня не переписывает снимок — забег продолжится с начала
## уровня с тем же снаряжением (как в жанре; иначе уровень можно «фармить» перезапуском).
var run_entry := {}

func mark_level_entry() -> void:
	if run.is_empty(): return
	run_entry = run.duplicate(true)
	save_run()

func save_run_entry() -> void:
	if run_entry.is_empty() or run_entry.get("ended", false):
		save_run()
		return
	_write_user(SAVE_RUN, run_entry)

func load_run() -> bool:
	var d = _read_user(SAVE_RUN)
	if d is Dictionary and d.has("seed"):
		run = d
		# JSON превращает int в float — нормализуем важные поля
		for k in ["seed", "biome", "zhuldyz", "flask", "tenge", "nur", "kills", "curse", "level_seed"]:
			if run.has(k): run[k] = int(run[k])
		return true
	return false

func clear_run_save() -> void:
	if FileAccess.file_exists(SAVE_RUN):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(SAVE_RUN))

func end_run(won: bool, cause := "") -> void:
	if run.is_empty(): return
	run["won"] = won
	run["cause"] = cause
	run["ended"] = true
	run_entry = {}
	if won:
		meta["wins"] = int(meta["wins"]) + 1
		var z := int(run["zhuldyz"])
		if not run["daily"] and z >= int(meta["zhuldyz_max"]) and z < 5:
			meta["zhuldyz_max"] = z + 1
		if z >= 5: meta["wins_z5"] = int(meta.get("wins_z5", 0)) + 1
	else:
		meta["deaths"] = int(meta["deaths"]) + 1
	meta["kills"] = int(meta["kills"]) + int(run["kills"])
	meta["best_biome"] = max(int(meta.get("best_biome", 0)), int(run["biome"]) + 1)
	var keep := 0.1 * int(meta["upgrades"].get("keep", 0))
	meta["bank_tenge"] = int(float(run["tenge"]) * keep) if not won else 0
	if run["daily"]:
		var key := today_key()
		var prev: Dictionary = meta["daily"].get(key, {"best_biome": 0, "time": 0.0, "done": false})
		if int(run["biome"]) + 1 > int(prev["best_biome"]) or won:
			meta["daily"][key] = {"best_biome": int(run["biome"]) + 1, "time": run["time"], "done": won}
	save_meta()
	clear_run_save()

func today_key() -> String:
	var d := Time.get_date_dict_from_system()
	return "%04d-%02d-%02d" % [d["year"], d["month"], d["day"]]

# ---------------------------------------------------------------- предметы
const AFFIXES := {
	# id: [описание, мин, макс, допустимо для]
	"dmg_burning": ["+%d%% урона по горящим", 30, 50, "w"],
	"dmg_poisoned": ["+%d%% урона по отравленным", 30, 50, "w"],
	"dmg_frozen": ["+%d%% урона по замороженным", 30, 50, "w"],
	"dmg_stunned": ["+%d%% урона по оглушённым", 30, 50, "w"],
	"dmg_fullhp": ["+%d%% урона при полном здоровье", 20, 35, "w"],
	"on_burn": ["Поджигает при ударе (%d%%)", 15, 30, "w"],
	"on_poison": ["Отравляет при ударе (%d%%)", 20, 35, "w"],
	"on_freeze": ["Замораживает при ударе (%d%%)", 8, 15, "w"],
	"on_stun": ["Оглушает при ударе (%d%%)", 8, 15, "w"],
	"kill_heal": ["Убийство лечит %d%% здоровья", 2, 4, "w"],
	"atk_speed": ["+%d%% скорости атаки", 12, 25, "w"],
	"crit_dmg": ["+%d%% крит-урона", 25, 50, "w"],
	"knock": ["Отбрасывание ×2", 1, 1, "w"],
	"cd": ["−%d%% перезарядки", 15, 30, "s"],
	"skill_dmg": ["+%d%% урона навыка", 20, 40, "s"],
	"skill_burn": ["Навык поджигает", 1, 1, "s"],
	"skill_root": ["Навык сковывает корнями (1 с)", 1, 1, "s"],
	"tenge": ["+%d%% теңге за убийства", 15, 30, "ws"],
}

func make_item(id: String, tier: int, quality: int, r: RandomNumberGenerator = null) -> Dictionary:
	if r == null: r = rng
	var kind := "w" if weapons.has(id) else "s"
	var it := {"id": id, "kind": kind, "tier": tier, "q": quality, "affixes": []}
	var n_aff: int = [0, 1, 2, 3][quality]   # Аңыз — три аффикса
	var pool := []
	for a in AFFIXES:
		if kind in AFFIXES[a][3]: pool.append(a)
	for i in n_aff:
		if pool.is_empty(): break
		var a: String = pool[r.randi() % pool.size()]
		pool.erase(a)
		it["affixes"].append([a, r.randi_range(AFFIXES[a][1], AFFIXES[a][2])])
	return it

func item_name(it: Dictionary) -> String:
	var d: Dictionary = weapons[it["id"]] if it["kind"] == "w" else skills[it["id"]]
	var s: String = d["name"]
	var q := int(it["q"])
	if q == 3: s = "★ " + s
	elif q > 0: s += " " + QUALITY_NAMES[q]
	return s

func item_data(it: Dictionary) -> Dictionary:
	return weapons[it["id"]] if it["kind"] == "w" else skills[it["id"]]

func item_colors(it: Dictionary) -> Array:
	return item_data(it).get("colors", ["k"])

func affix_text(a: Array) -> String:
	var d: Array = AFFIXES[a[0]]
	if "%d" in d[0]: return d[0] % int(a[1])
	return d[0]

func item_affix(it: Dictionary, id: String) -> int:
	if it == null: return 0
	for a in it["affixes"]:
		if a[0] == id: return int(a[1])
	return 0

func item_power(it: Dictionary) -> float:
	## множитель урона предмета от уровня и качества
	var q := int(it["q"])
	return (1.0 + 0.3 * (int(it["tier"]) - 1)) * [1.0, 1.15, 1.3, 1.5][q]

func stat_mult(it: Dictionary) -> float:
	if run.is_empty(): return 1.0
	var best := 0
	for c in item_colors(it):
		best = max(best, int(run["stats"].get(c, 0)))
	return 1.0 + 0.15 * best

func item_price(it: Dictionary) -> int:
	return int(150 * int(it["tier"]) * (1.0 + 0.5 * int(it["q"])))

func random_item_id(kind: String, r: RandomNumberGenerator) -> String:
	var src: Dictionary = weapons if kind == "w" else skills
	var ids := []
	for id in src:
		if is_unlocked(id): ids.append(id)
	if ids.is_empty(): ids = src.keys()
	return ids[r.randi() % ids.size()]

func roll_quality(r: RandomNumberGenerator, bonus := 0) -> int:
	var u := int(meta["upgrades"]["usta"]) + bonus
	var p_leg := 0.02 + 0.01 * u
	var p_pp := 0.08 + 0.03 * u
	var p_p := 0.20 + 0.04 * u
	var x := r.randf()
	if x < p_leg: return 3
	if x < p_leg + p_pp: return 2
	if x < p_leg + p_pp + p_p: return 1
	return 0

func random_item(tier: int, r: RandomNumberGenerator, qbonus := 0, kind := "") -> Dictionary:
	if kind == "": kind = "w" if r.randf() < 0.62 else "s"
	return make_item(random_item_id(kind, r), tier, roll_quality(r, qbonus), r)

# ---------------------------------------------------------------- сцены
func goto(scene: String, params := {}) -> void:
	var path := ""
	match scene:
		"title": path = "res://src/ui/title.gd"
		"level": path = "res://src/game/level.gd"
		"cutscene": path = "res://src/ui/cutscene.gd"
		"summary": path = "res://src/ui/summary.gd"
	call_deferred("_do_goto", path, params)

func _do_goto(path: String, params: Dictionary) -> void:
	get_tree().paused = false
	Engine.time_scale = 1.0
	if current_scene and is_instance_valid(current_scene):
		current_scene.queue_free()
		current_scene = null
	var root := get_tree().root.get_node_or_null("Main")
	var scr: GDScript = load(path)
	var n: Node = scr.new()
	n.set_meta("params", params)
	if root: root.add_child(n)
	else: get_tree().root.add_child(n)
	current_scene = n

func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_PAUSED or what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		_system_pause()
	elif what == NOTIFICATION_WM_CLOSE_REQUEST:
		_system_pause()
		get_tree().quit()
	elif what == NOTIFICATION_WM_GO_BACK_REQUEST:
		if current_scene and current_scene.has_method("on_back"):
			current_scene.on_back()

func _system_pause() -> void:
	save_meta()
	save_settings()
	if current_scene and current_scene.has_method("on_system_pause"):
		current_scene.on_system_pause()
	elif has_run():
		save_run()

func fmt_time(t: float) -> String:
	var s := int(t)
	return "%d:%02d" % [s / 60, s % 60]
