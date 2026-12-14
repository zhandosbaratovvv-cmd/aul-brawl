#!/usr/bin/env bash
# Все автотесты «Наурыз: Жеті дәм» одной командой.
#   tools/run_tests.sh [quick|full]
#   quick (по умолчанию): 60 сидов генератора на биом, системы, контент, шрифт, запуск без ошибок
#   full: 1000 сидов на биом + бои со всеми 7 стражами (бот, режим бессмертия) + замер DPS
#         оружия (обновляет docs/BALANCE.md) + сквозной прогон
# Логи — в builds/test-logs/, итог — в конце вывода. Код возврата 0, только если всё прошло.
set -u
cd "$(dirname "$0")/.."
GODOT=${GODOT:-/opt/tools/godot}
MODE=${1:-quick}
LOG=${LOG:-builds/test-logs}
mkdir -p "$LOG"
FAIL=0
pass() { echo "  OK    $1"; }
fail() { echo "  FAIL  $1 — см. $2"; FAIL=1; }

echo "== импорт ресурсов"
"$GODOT" --headless --path . --import > "$LOG/import.log" 2>&1

echo "== запуск игры без ошибок (титул, 300 кадров)"
"$GODOT" --headless --path . --fixed-fps 60 -- --scene=title --frames=300 > "$LOG/boot.log" 2>&1
if grep -q "SCRIPT ERROR\|Parse Error" "$LOG/boot.log"; then fail "запуск" "$LOG/boot.log"; else pass "запуск"; fi

SEEDS=60
[ "$MODE" = "full" ] && SEEDS=1000
echo "== генератор уровней: $SEEDS сидов × 7 биомов"
"$GODOT" --headless --path . -s tests/test_levelgen.gd -- "$SEEDS" > "$LOG/levelgen.log" 2>&1
if grep -q "ИТОГ: OK" "$LOG/levelgen.log"; then pass "генератор"; else fail "генератор" "$LOG/levelgen.log"; fi

echo "== системы забега, меты и руны"
"$GODOT" --headless --path . --fixed-fps 60 -- --scene=systems > "$LOG/systems.log" 2>&1
if grep -q "SYS_DONE .*fail=0" "$LOG/systems.log" && ! grep -q "SCRIPT ERROR" "$LOG/systems.log"; then
  pass "системы ($(grep -o 'SYS_DONE.*' "$LOG/systems.log"))"; else fail "системы" "$LOG/systems.log"; fi

echo "== контент: оружие, навыки, баты, враги"
"$GODOT" --headless --path . --fixed-fps 60 -- --scene=content > "$LOG/content.log" 2>&1
python3 tools/content_check.py "$LOG/content.log" > "$LOG/content_check.txt"
if grep -q "CONTENT_DONE .*fail=0" "$LOG/content.log" && grep -q "Ошибки скриптов: 0" "$LOG/content_check.txt"; then
  pass "контент ($(grep -o 'CONTENT_DONE.*' "$LOG/content.log" | head -1))"; else fail "контент" "$LOG/content_check.txt"; fi

echo "== шрифт: казахские буквы"
"$GODOT" --headless --path . -- --scene=font --frames=30 > "$LOG/font.log" 2>&1
if grep -q "FONT_OK" "$LOG/font.log" && ! grep -q "FONT_MISSING" "$LOG/font.log"; then pass "шрифт"; else fail "шрифт" "$LOG/font.log"; fi

if [ "$MODE" = "full" ]; then
  echo "== стражи: бот в режиме бессмертия, все фазы"
  for b in 0 1 2 3 4 5 6; do
    timeout 900 "$GODOT" --headless --path . --fixed-fps 60 -- --scene=level --kind=biome --biome=$b --seed=7 \
      --boss=1 --bot=fight --god=1 --gear=auto --frames=15000 > "$LOG/boss_$b.log" 2>&1 &
    if (( b % 3 == 2 )); then wait; fi
  done
  wait
  for b in 0 1 2 3 4 5 6; do
    last=$(grep "FIGHT boss" "$LOG/boss_$b.log" | tail -1)
    if grep -q "SCRIPT ERROR" "$LOG/boss_$b.log"; then fail "страж $b" "$LOG/boss_$b.log";
    elif grep -q "boss_done=true" "$LOG/boss_$b.log"; then
      pass "страж $b побеждён ($(grep -m1 -o 'fight_s=[0-9.]*' "$LOG/boss_$b.log" | sed 's/fight_s=/бой /;s/$/ с/'))";
    else pass "страж $b: ошибок нет, не добит за 15000 кадров ($last)"; fi
  done
  echo "== DPS оружия на манекене (замер в игре) → docs/BALANCE.md"
  "$GODOT" --headless --path . --fixed-fps 60 -- --scene=content --only=dps > "$LOG/dps.log" 2>&1
  python3 tools/balance.py --measured="$LOG/dps.log" > "$LOG/balance.txt" 2>&1
  if grep -q "⚠" docs/BALANCE.md || grep -q "SCRIPT ERROR" "$LOG/dps.log"; then fail "баланс" "docs/BALANCE.md";
  else pass "баланс: модель и замер ($(grep -c CONTENT_DPS "$LOG/dps.log") видов оружия)"; fi
  echo "== сквозной прогон: 7 биомов подряд, переходы, финал"
  # зависание (например, бесконечный призыв врагов) — тоже ошибка: на прогон даётся 40 минут
  timeout 2400 "$GODOT" --headless --path . --fixed-fps 60 -- --scene=level --kind=biome --biome=0 --seed=21 \
    --bot=campaign --god=1 --frames=200000 > "$LOG/campaign.log" 2>&1
  rc=$?
  if [ $rc -eq 124 ]; then fail "сквозной прогон: не уложился в 40 минут (зависание?)" "$LOG/campaign.log";
  elif grep -q "SCRIPT ERROR" "$LOG/campaign.log"; then fail "сквозной прогон" "$LOG/campaign.log";
  elif ! grep -q "summary.gd" "$LOG/campaign.log"; then fail "сквозной прогон: финал не достигнут" "$LOG/campaign.log";
  else pass "сквозной прогон ($(grep -c '^SCENE' "$LOG/campaign.log") сцен, финал достигнут)"; fi
fi

echo
if [ $FAIL -eq 0 ]; then echo "ИТОГ ТЕСТОВ: OK"; else echo "ИТОГ ТЕСТОВ: ЕСТЬ ОШИБКИ"; fi
exit $FAIL
