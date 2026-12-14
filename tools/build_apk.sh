#!/usr/bin/env bash
# Сборка подписанного release APK. Использование: tools/build_apk.sh <имя-файла.apk> [versionCode] [versionName]
set -e
cd "$(dirname "$0")/.."
OUT=${1:-builds/nauryz.apk}
VC=${2:-1}; VN=${3:-1.0}
export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
SDK=/opt/android-sdk
PW=$(grep "store password" keys/KEYSTORE_PASSWORD.txt | awk '{print $3}')
export GODOT_ANDROID_KEYSTORE_RELEASE_PATH="$PWD/keys/nauryz-release.keystore"
export GODOT_ANDROID_KEYSTORE_RELEASE_USER=nauryz
export GODOT_ANDROID_KEYSTORE_RELEASE_PASSWORD="$PW"
# editor settings: пути к SDK/JDK
for f in ~/.config/godot/editor_settings-4.8.tres ~/.config/godot/editor_settings-4.tres; do
  mkdir -p ~/.config/godot
  if [ ! -f "$f" ]; then printf '[gd_resource type="EditorSettings" format=3]\n\n[resource]\n' > "$f"; fi
  python3 - "$f" "$SDK" "$JAVA_HOME" <<'PY'
import sys,re
f,sdk,jdk=sys.argv[1:4]; s=open(f).read()
for k,v in (("export/android/android_sdk_path",sdk),("export/android/java_sdk_path",jdk)):
    if k in s: s=re.sub(re.escape(k)+r' = ".*"', f'{k} = "{v}"', s)
    else: s=s.rstrip("\n")+f'\n{k} = "{v}"\n'
open(f,"w").write(s)
PY
done
sed -i "s/^version\/code=.*/version\/code=$VC/; s/^version\/name=.*/version\/name=\"$VN\"/" export_presets.cfg
sed -i "s/^config\/version=.*/config\/version=\"$VN\"/" project.godot
mkdir -p "$(dirname "$OUT")"
/opt/tools/godot --headless --import >/dev/null 2>&1 || true
/opt/tools/godot --headless --export-release "Android" "$OUT" 2>&1 | grep -v "^$" | tail -25
ls -la "$OUT"
$SDK/build-tools/36.1.0/apksigner verify --print-certs "$OUT" | head -5
