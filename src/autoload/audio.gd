extends Node
## Звук: пул эффектов + музыка с кроссфейдом. Отсутствующие файлы тихо пропускаются.

const POOL := 14
var _players: Array[AudioStreamPlayer] = []
var _next := 0
var _cache := {}
var _music_a: AudioStreamPlayer
var _music_b: AudioStreamPlayer
var _cur_music := ""
var _last_play := {}   # name -> время, чтобы не «пулемётить» одинаковыми звуками

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for i in POOL:
		var p := AudioStreamPlayer.new()
		p.bus = "Master"
		add_child(p)
		_players.append(p)
	_music_a = AudioStreamPlayer.new(); add_child(_music_a)
	_music_b = AudioStreamPlayer.new(); add_child(_music_b)

func _stream(path: String) -> AudioStream:
	if _cache.has(path): return _cache[path]
	var s: AudioStream = null
	if ResourceLoader.exists(path):
		s = load(path)
	_cache[path] = s
	return s

## Выравнивание громкости эффектов: замер самой громкой 100-мс RMS, половина отклонения от
## −12 дБ, усиление не выше пика −1 дБFS (без клиппинга).
const GAIN := {
	"arrow_hit": 1.8, "asyk_throw": 2.4, "block": 1.4, "boss_telegraph": -1.3,
	"bow_draw": 2.8, "bow_release": 2.1, "burn": 2.2, "chest_open": 3.7,
	"climb": 2.4, "curse": 1.2, "dombra_wave": 1.3, "door_locked": 1.8,
	"door_open": 1.9, "double_jump": 1.3, "drum_boom": -3.3, "enemy_death_snow": 1.5,
	"explosion_fire": -1.2, "food_eat": 1.5, "heal_tea": 2.1, "hit_ice_shatter": 2.1,
	"jump": 1.4, "ledge_grab": 2.5, "menu_back": -1.4, "menu_move": 1.6,
	"menu_select": -1.5, "parry": 2.0, "pickup_coin": -1.9, "pickup_item": 1.5,
	"player_hurt": 1.3, "poison": 2.2, "roll": 2.2, "shop_buy": -1.7,
	"slash1": 3.6, "slash2": 3.2, "step1": 3.4, "step2": 1.7,
	"stun": 2.4, "teleport": 1.2, "thrust": 1.9, "trap_snap": 1.7,
	"ui_error": -3.7, "wall_break": -1.0, "whip_crack": 2.1,
}

func play(name: String, vol_db := 0.0, pitch := 1.0, pitch_rand := 0.06) -> void:
	var now := Time.get_ticks_msec()
	if _last_play.get(name, -1000) > now - 35:
		return
	_last_play[name] = now
	var s := _stream("res://assets/audio/sfx/%s.ogg" % name)
	if s == null: return
	var p := _players[_next]
	_next = (_next + 1) % POOL
	p.stream = s
	var v: float = G.settings.get("sfx", 0.85)
	if v <= 0.001: return
	p.volume_db = vol_db + float(GAIN.get(name, 0.0)) + linear_to_db(v)
	p.pitch_scale = pitch * (1.0 + randf_range(-pitch_rand, pitch_rand))
	p.play()

func music(name: String, fade := 1.2) -> void:
	if name == _cur_music: return
	_cur_music = name
	var s := _stream("res://assets/audio/music/%s.ogg" % name) if name != "" else null
	var old := _music_a
	_music_a = _music_b
	_music_b = old
	if s:
		if s is AudioStreamOggVorbis: s.loop = name != "victory"
		_music_a.stream = s
		_music_a.volume_db = -40.0
		_music_a.play()
		var tw := create_tween()
		tw.tween_property(_music_a, "volume_db", _music_vol_db(), fade)
	if old.playing:
		var tw2 := create_tween()
		tw2.tween_property(old, "volume_db", -50.0, fade)
		tw2.tween_callback(old.stop)

func _music_vol_db() -> float:
	var v: float = G.settings.get("music", 0.7)
	return linear_to_db(max(v, 0.0001)) - 4.0

func update_volume() -> void:
	if _music_a.playing:
		_music_a.volume_db = _music_vol_db()

func current_music() -> String:
	return _cur_music
