shader_type canvas_item;
// Модуляция спрайтов врагов и стражей. Компоненты ≤ 1 — обычное умножение (оттенок биома,
// статусы); «пересвет» > 1 (вспышка попадания, телеграф замаха, заморозка) подмешивается к
// цвету пикселя, поэтому заметен и на тёмных картинках нейросети, где умножение ничего не даёт.
varying vec4 vc;

void vertex() {
	vc = COLOR;
}

void fragment() {
	vec4 tex = texture(TEXTURE, UV);
	vec3 over = max(vc.rgb - vec3(1.0), vec3(0.0));
	COLOR = vec4(tex.rgb * min(vc.rgb, vec3(1.0)) + over * 0.3, tex.a * vc.a);
}
