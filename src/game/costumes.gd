class_name Costumes
extends RefCounted
## Костюмы Балаусы: перекраска одежды героини шейдером (смена оттенка красных тканей).

## id, название, условие открытия, оттенок (0..1, -1 = без изменений), насыщенность, яркость
const LIST := [
	["nauryz", "Наурыз", "с самого начала", -1.0, 1.0, 1.0],
	["koktem", "Көктем (весна)", "победи Аққала", 0.33, 1.0, 1.0],
	["tungi", "Түнгі (ночь)", "дойди до Қарлы дала", 0.64, 0.9, 0.75],
	["batyr", "Батыр", "победи 500 врагов", 0.08, 0.55, 0.85],
	["aq_kiim", "Ақ киім (белый)", "одна победа", 0.0, 0.05, 1.35],
	["altyn", "Алтын (золото)", "победа на Жұлдыз 3", 0.13, 1.0, 1.15],
	["burkitshi", "Бүркітші", "победи всех 7 стражей", 0.06, 0.7, 0.7],
	["zhuldyzdy", "Жұлдызды (звёздный)", "победа на Жұлдыз 5", 0.76, 0.9, 0.9],
]

const SHADER := """
shader_type canvas_item;
uniform float hue = -1.0;
uniform float sat_k = 1.0;
uniform float val_k = 1.0;
vec3 rgb2hsv(vec3 c) {
	vec4 K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
	vec4 p = mix(vec4(c.bg, K.wz), vec4(c.gb, K.xy), step(c.b, c.g));
	vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r));
	float d = q.x - min(q.w, q.y);
	float e = 1.0e-10;
	return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + e)), d / (q.x + e), q.x);
}
vec3 hsv2rgb(vec3 c) {
	vec4 K = vec4(1.0, 2.0 / 3.0, 1.0 / 3.0, 3.0);
	vec3 p = abs(fract(c.xxx + K.xyz) * 6.0 - K.www);
	return c.z * mix(K.xxx, clamp(p - K.xxx, 0.0, 1.0), c.y);
}
void fragment() {
	vec4 c = texture(TEXTURE, UV) * COLOR;
	if (hue >= 0.0) {
		vec3 h = rgb2hsv(c.rgb);
		bool red = (h.x > 0.93 || h.x < 0.045) && h.y > 0.38 && h.z > 0.2;
		if (red) {
			h.x = hue;
			h.y = clamp(h.y * sat_k, 0.0, 1.0);
			h.z = clamp(h.z * val_k, 0.0, 1.0);
			c.rgb = hsv2rgb(h);
		}
	}
	COLOR = c;
}
"""

static var _mat_cache := {}

static func material(id: String) -> ShaderMaterial:
	if _mat_cache.has(id): return _mat_cache[id]
	var row: Array = LIST[0]
	for r in LIST:
		if r[0] == id: row = r
	if float(row[3]) < 0.0:
		_mat_cache[id] = null
		return null
	var sh := Shader.new()
	sh.code = SHADER
	var m := ShaderMaterial.new()
	m.shader = sh
	m.set_shader_parameter("hue", float(row[3]))
	m.set_shader_parameter("sat_k", float(row[4]))
	m.set_shader_parameter("val_k", float(row[5]))
	_mat_cache[id] = m
	return m

## Проверка условий открытия; возвращает список новых костюмов
static func check_unlocks() -> Array:
	var own: Array = G.meta.get("costumes", ["nauryz"])
	var new_ones := []
	var killed: Array = G.meta.get("bosses_killed", [])
	var conds := {
		"koktem": "aqqala" in killed,
		"tungi": int(G.meta.get("best_biome", 0)) >= 4,
		"batyr": int(G.meta.get("kills", 0)) >= 500,
		"aq_kiim": int(G.meta.get("wins", 0)) >= 1,
		"altyn": int(G.meta.get("zhuldyz_max", 0)) >= 4,
		"burkitshi": killed.size() >= 7,
		"zhuldyzdy": int(G.meta.get("wins_z5", 0)) >= 1,
	}
	for id in conds:
		if conds[id] and not (id in own):
			own.append(id)
			new_ones.append(id)
	G.meta["costumes"] = own
	return new_ones

static func name_of(id: String) -> String:
	for r in LIST:
		if r[0] == id: return r[1]
	return id
