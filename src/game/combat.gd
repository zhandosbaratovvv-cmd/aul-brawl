class_name Combat
extends RefCounted
## Архетипы оружия (тайминги, хитбоксы, позы), расчёт урона, критов и статусов.
## Хитбокс: [вперёд от центра, вверх от ног (отрицательно), ширина, высота].

const ARCH := {
	"blade": {"chain": 0.45, "hits": [
		{"p": ["slash_w1", "slash_s1"], "w": 0.11, "a": 0.08, "r": 0.20, "box": [0, -32, 34, 30], "kb": 70, "hs": 0.045, "lunge": 60, "sfx": "slash1", "arc": [-110, 40]},
		{"p": ["slash_w2", "slash_s2"], "w": 0.10, "a": 0.08, "r": 0.20, "box": [0, -30, 34, 26], "kb": 70, "hs": 0.045, "lunge": 60, "sfx": "slash2", "arc": [60, -100]},
		{"p": ["slash_w3", "slash_s3"], "w": 0.17, "a": 0.10, "r": 0.32, "box": [-2, -38, 40, 36], "kb": 200, "hs": 0.10, "lunge": 100, "sfx": "slash3_heavy", "fin": true, "arc": [-130, 50], "shake": 3}]},
	"spear": {"chain": 0.5, "hits": [
		{"p": ["thrust_w", "thrust_s"], "w": 0.15, "a": 0.08, "r": 0.24, "box": [4, -22, 48, 10], "kb": 90, "hs": 0.05, "lunge": 70, "sfx": "thrust", "line": true},
		{"p": ["thrust_w", "thrust_s"], "w": 0.18, "a": 0.10, "r": 0.34, "box": [4, -22, 54, 12], "kb": 170, "hs": 0.09, "lunge": 120, "sfx": "thrust", "line": true, "fin": true, "shake": 2}]},
	"heavy": {"chain": 0.6, "hits": [
		{"p": ["heavy_w", "heavy_s"], "w": 0.30, "a": 0.12, "r": 0.38, "box": [-6, -44, 48, 44], "kb": 220, "hs": 0.10, "lunge": 50, "sfx": "heavy_swing", "arc": [-160, 60], "shake": 4},
		{"p": ["heavy_w", "heavy_s"], "w": 0.34, "a": 0.12, "r": 0.46, "box": [-6, -46, 52, 46], "kb": 280, "hs": 0.13, "lunge": 70, "sfx": "slash3_heavy", "fin": true, "arc": [-170, 70], "shake": 6}]},
	"staff": {"chain": 0.45, "hits": [
		{"p": ["thrust_w", "thrust_s"], "w": 0.12, "a": 0.08, "r": 0.20, "box": [4, -26, 40, 16], "kb": 160, "hs": 0.05, "lunge": 50, "sfx": "thrust", "line": true},
		{"p": ["slash_w2", "slash_s2"], "w": 0.12, "a": 0.08, "r": 0.20, "box": [0, -34, 40, 30], "kb": 160, "hs": 0.05, "lunge": 50, "sfx": "slash2", "arc": [60, -100]},
		{"p": ["heavy_w", "heavy_s"], "w": 0.18, "a": 0.10, "r": 0.32, "box": [-4, -40, 44, 38], "kb": 300, "hs": 0.10, "lunge": 80, "sfx": "slash3_heavy", "fin": true, "arc": [-150, 60], "shake": 3}]},
	"whip": {"chain": 0.5, "hits": [
		{"p": ["whip_w", "whip_s"], "w": 0.14, "a": 0.10, "r": 0.22, "box": [6, -26, 66, 12], "kb": 50, "hs": 0.05, "lunge": 20, "sfx": "whip_crack", "line": true, "tip": 22},
		{"p": ["whip_w", "whip_s"], "w": 0.16, "a": 0.10, "r": 0.28, "box": [6, -26, 72, 14], "kb": 120, "hs": 0.07, "lunge": 30, "sfx": "whip_crack", "line": true, "tip": 24, "fin": true}]},
	"dagger": {"chain": 0.35, "hits": [
		{"p": ["stab_w", "stab_s"], "w": 0.05, "a": 0.06, "r": 0.10, "box": [2, -26, 24, 18], "kb": 25, "hs": 0.03, "lunge": 50, "sfx": "slash1", "line": true},
		{"p": ["slash_w2", "slash_s2"], "w": 0.05, "a": 0.06, "r": 0.10, "box": [0, -28, 24, 22], "kb": 25, "hs": 0.03, "lunge": 50, "sfx": "slash2", "arc": [50, -80]},
		{"p": ["stab_w", "stab_s"], "w": 0.05, "a": 0.06, "r": 0.10, "box": [2, -26, 24, 18], "kb": 25, "hs": 0.03, "lunge": 50, "sfx": "slash1", "line": true},
		{"p": ["slash_w3", "slash_s3"], "w": 0.08, "a": 0.07, "r": 0.20, "box": [0, -30, 28, 26], "kb": 110, "hs": 0.07, "lunge": 80, "sfx": "slash3_heavy", "fin": true, "arc": [-110, 40]}]},
	"club": {"chain": 0.45, "hits": [
		{"p": ["ladle_w", "ladle_s"], "w": 0.12, "a": 0.08, "r": 0.22, "box": [0, -30, 30, 26], "kb": 90, "hs": 0.06, "lunge": 40, "sfx": "slash1", "arc": [-100, 50]},
		{"p": ["ladle_w", "ladle_s"], "w": 0.12, "a": 0.08, "r": 0.22, "box": [0, -30, 30, 26], "kb": 90, "hs": 0.06, "lunge": 40, "sfx": "slash2", "arc": [-100, 50]},
		{"p": ["heavy_w", "heavy_s"], "w": 0.20, "a": 0.10, "r": 0.32, "box": [-4, -36, 38, 36], "kb": 200, "hs": 0.10, "lunge": 70, "sfx": "slash3_heavy", "fin": true, "arc": [-150, 60], "shake": 3}]},
	"fist": {"chain": 0.3, "hits": [
		{"p": ["punch_w", "punch_s"], "w": 0.04, "a": 0.05, "r": 0.08, "box": [2, -26, 22, 14], "kb": 20, "hs": 0.025, "lunge": 40, "sfx": "slash1", "line": true},
		{"p": ["punch_w", "punch_s"], "w": 0.04, "a": 0.05, "r": 0.08, "box": [2, -24, 22, 14], "kb": 20, "hs": 0.025, "lunge": 40, "sfx": "slash2", "line": true},
		{"p": ["punch_w", "punch_s"], "w": 0.04, "a": 0.05, "r": 0.08, "box": [2, -26, 22, 14], "kb": 20, "hs": 0.025, "lunge": 40, "sfx": "slash1", "line": true},
		{"p": ["slash_w3", "slash_s3"], "w": 0.08, "a": 0.07, "r": 0.18, "box": [0, -32, 28, 28], "kb": 140, "hs": 0.07, "lunge": 70, "sfx": "slash3_heavy", "fin": true, "arc": [-120, 40]}]},
}

## Дальнее и особое оружие: тип выстрела
const RANGED := {
	"bow": {"draw": 0.22, "rec": 0.16, "speed": 430.0, "pose": ["bow_draw", "bow_rel"], "sfx": "bow_release", "proj": "arrow"},
	"charge_bow": {"draw": 0.9, "rec": 0.2, "speed": 520.0, "pose": ["bow_draw", "bow_rel"], "sfx": "bow_release", "proj": "arrow", "charge": true},
	"rapid_bow": {"draw": 0.11, "rec": 0.02, "speed": 470.0, "pose": ["bow_draw", "bow_rel"], "sfx": "bow_release", "proj": "arrow", "hold": true},
	"crossbow": {"draw": 0.34, "rec": 0.40, "speed": 560.0, "pose": ["bow_draw", "bow_rel"], "sfx": "bow_release", "proj": "bolt"},
	"sling": {"draw": 0.20, "rec": 0.22, "speed": 360.0, "pose": ["throw_w", "throw_s"], "sfx": "asyk_throw", "proj": "stone"},
	"javelin": {"draw": 0.24, "rec": 0.30, "speed": 420.0, "pose": ["throw_w", "throw_s"], "sfx": "thrust", "proj": "javelin"},
	"dombra": {"draw": 0.18, "rec": 0.24, "speed": 260.0, "pose": ["play", "play2"], "sfx": "dombra_wave", "proj": "wave"},
	"kobyz": {"draw": 0.30, "rec": 0.35, "speed": 170.0, "pose": ["play", "play2"], "sfx": "kobyz_spirit", "proj": "spirit"},
	"flute": {"draw": 0.13, "rec": 0.02, "speed": 300.0, "pose": ["play", "play2"], "sfx": "flute_notes", "proj": "note", "hold": true},
	"ring": {"draw": 0.24, "rec": 0.45, "speed": 0.0, "pose": ["cast", "play2"], "sfx": "dombra_wave", "proj": "ring"},
	"drum": {"draw": 0.30, "rec": 0.45, "speed": 0.0, "pose": ["cast", "heavy_s"], "sfx": "drum_boom", "proj": "pulse"},
	"fireball": {"draw": 0.22, "rec": 0.28, "speed": 300.0, "pose": ["cast", "throw_s"], "sfx": "explosion_fire", "proj": "fireball"},
	"staff_bolt": {"draw": 0.20, "rec": 0.26, "speed": 400.0, "pose": ["cast", "thrust_s"], "sfx": "teleport", "proj": "bolt_chain"},
	"boomerang": {"draw": 0.18, "rec": 0.20, "speed": 360.0, "pose": ["throw_w", "throw_s"], "sfx": "asyk_throw", "proj": "boomerang"},
}

static func is_melee(arch: String) -> bool:
	return ARCH.has(arch)

static func is_ranged(arch: String) -> bool:
	return RANGED.has(arch)

static func base_dmg(it: Dictionary, idx: int) -> float:
	var d: Array = G.item_data(it)["dmg"]
	return float(d[min(idx, d.size() - 1)])

## Множитель урона от предмета, цвета и бат (без крита)
static func item_mult(it: Dictionary, p: Player) -> float:
	var m := G.item_power(it) * G.stat_mult(it)
	var arch: String = G.item_data(it).get("arch", "")
	if it["kind"] == "w":
		if is_melee(arch) and G.has_bata("qairat"): m *= 1.2
		if (is_ranged(arch)) and G.has_bata("mergendik"): m *= 1.25
	else:
		if G.has_bata("aqyl"): m *= 1.35
		m *= 1.0 + 0.01 * G.item_affix(it, "skill_dmg")
	if p:
		m *= p.dmg_buff_mult()
		if G.has_bata("qyran_qanat") and not p.on_floor: m *= 1.3
		if G.has_bata("tauekel") and p.hp < p.max_hp * 0.5: m *= 1.35
		if G.item_affix(it, "dmg_fullhp") > 0 and p.hp >= p.max_hp - 0.5: m *= 1.0 + 0.01 * G.item_affix(it, "dmg_fullhp")
	return m

## Модификаторы урона от состояния цели
static func target_mult(it: Dictionary, e: Node) -> float:
	var m := 1.0
	if e.has_status("burn"):
		m *= 1.0 + 0.01 * G.item_affix(it, "dmg_burning")
		if G.has_bata("ystyq_qan"): m *= 1.3
	if e.has_status("poison"): m *= 1.0 + 0.01 * G.item_affix(it, "dmg_poisoned")
	if e.has_status("freeze"):
		m *= 1.0 + 0.01 * G.item_affix(it, "dmg_frozen")
		m *= 2.0 if G.has_bata("muz_zhurek") else 1.5
	if e.has_status("stun"): m *= 1.0 + 0.01 * G.item_affix(it, "dmg_stunned")
	if e.has_status("honey"): m *= 1.3
	return m

## Проверка условия крита оружия
static func crit_check(it: Dictionary, e: Node, p: Player, ctx: Dictionary) -> bool:
	var c: String = G.item_data(it).get("crit", "none")
	match c:
		"finisher": return ctx.get("fin", false)
		"second": return int(ctx.get("idx", 0)) == 1
		"stunned": return e.has_status("stun")
		"rooted": return e.has_status("root")
		"poisoned": return e.has_status("poison")
		"burning": return e.has_status("burn")
		"frozen": return e.has_status("freeze")
		"multi": return int(ctx.get("count", 1)) >= 2
		"tip": return ctx.get("tip", false)
		"behind": return p != null and e.facing == p.facing
		"after_roll": return p != null and p.since_roll < 2.0
		"airborne": return p != null and not p.on_floor
		"wall": return e.wall_ahead(int(sign(e.center().x - (p.center().x if p else e.center().x))), 6.0)
		"far": return float(ctx.get("dist", 0.0)) > 150.0
		"close": return float(ctx.get("dist", 999.0)) < 70.0
		"charged": return ctx.get("charged", false)
		"returning": return ctx.get("returning", false)
	return false

## Нанести удар врагу от предмета героини. ctx: idx, fin, kb (Vector2), hs, count, tip, dist,
## charged, returning, mult (доп. множитель), status (Array [[name, t, v]]), no_crit
static func hit_enemy(e: Node, it: Dictionary, p: Player, base: float, ctx: Dictionary) -> float:
	if e.dead: return 0.0
	var dmg := base * item_mult(it, p) * target_mult(it, e) * float(ctx.get("mult", 1.0))
	var crit: bool = not ctx.get("no_crit", false) and crit_check(it, e, p, ctx)
	if crit:
		dmg *= 2.0 * (1.0 + 0.01 * G.item_affix(it, "crit_dmg"))
	var kb: Vector2 = ctx.get("kb", Vector2.ZERO)
	if G.item_affix(it, "knock") > 0: kb *= 2.0
	var dealt: float = e.take_hit(dmg, crit, kb, ctx)
	# эффекты оружия
	var eff: String = G.item_data(it).get("effect", "") if G.item_data(it).get("effect") != null else ""
	var r := randf() * 100.0
	if G.item_affix(it, "on_burn") > r: e.add_status("burn", 4.0, 1.0 + 0.3 * (int(it["tier"]) - 1))
	r = randf() * 100.0
	if G.item_affix(it, "on_poison") > r: e.add_status("poison", 6.0, 1.0 + 0.3 * (int(it["tier"]) - 1))
	r = randf() * 100.0
	if G.item_affix(it, "on_freeze") > r: e.add_status("freeze", 2.0)
	r = randf() * 100.0
	if G.item_affix(it, "on_stun") > r: e.add_status("stun", 1.5)
	if it["kind"] == "s":
		if G.item_affix(it, "skill_burn") > 0: e.add_status("burn", 4.0, 1.0 + 0.3 * (int(it["tier"]) - 1))
		if G.item_affix(it, "skill_root") > 0: e.add_status("root", 1.0)
	for s in ctx.get("status", []):
		e.add_status(s[0], s[1], s[2] if s.size() > 2 else 1.0)
	match eff:
		"poison": e.add_status("poison", 6.0, 1.0 + 0.3 * (int(it["tier"]) - 1))
		"burn": e.add_status("burn", 4.0, 1.0 + 0.3 * (int(it["tier"]) - 1))
		"root": if ctx.get("fin", false) or randf() < 0.35: e.add_status("root", 2.5)
		"stun_finisher": if ctx.get("fin", false): e.add_status("stun", 1.5)
		"stun": e.add_status("stun", 1.2)
		"slow_freeze":
			e.add_status("slow", 2.0)
			var st: Dictionary = e.status.get("slow", {})
			if int(st.get("stacks", 0)) >= 5:
				e.add_status("freeze", 2.0)
				e.status.erase("slow")
	if p != null:
		p.on_dealt_damage(dealt, e)
	return dealt
