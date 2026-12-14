extends Control
## Проверка шрифта: все казахские буквы (строчные и прописные) рисуются глифами шрифта.
## Запуск: godot --path . -- --scene=font   (скриншот + FONT_MISSING/FONT_OK в выводе)
const TEXT := "Әә Ғғ Ққ Ңң Өө Ұұ Үү Һһ Іі — Наурыз: Жеті дәм. Ұлыс оң болсын! Қыдыр ата, Алдар Көсе, ұста, үкі, Жалмауыз кемпір, Көкжал, Айдаһар, тұмар, бата, нұр, теңге, өрнек"

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var bg := ColorRect.new()
	bg.color = Color("12101f")
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	var lb := Label.new()
	lb.text = TEXT
	lb.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	lb.position = Vector2(10, 10)
	lb.size = Vector2(620, 340)
	lb.add_theme_font_override("font", G.font)
	lb.add_theme_font_size_override("font_size", 16)
	add_child(lb)
	var missing := []
	for ch in "ӘәҒғҚқҢңӨөҰұҮүҺһІі":
		if not G.font.has_char(ch.unicode_at(0)): missing.append(ch)
	if missing.is_empty(): print("FONT_OK all Kazakh letters present")
	else: print("FONT_MISSING ", "".join(missing))
