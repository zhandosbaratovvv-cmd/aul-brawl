#!/usr/bin/env bash
# Восстанавливает инструменты сборки в новом окружении (Linux x86_64).
set -e
GV=4.8-stable
mkdir -p /opt/tools && cd /opt/tools
if [ ! -x /opt/tools/godot ]; then
  curl -sL -o godot.zip "https://github.com/godotengine/godot/releases/download/$GV/Godot_v${GV}_linux.x86_64.zip"
  unzip -oq godot.zip && mv Godot_v${GV}_linux.x86_64 godot && rm godot.zip
fi
D=~/.local/share/godot/export_templates/4.8.stable
if [ ! -f $D/android_release.apk ]; then
  curl -sL -o tpl.tpz "https://github.com/godotengine/godot/releases/download/$GV/Godot_v${GV}_export_templates.tpz"
  unzip -oq tpl.tpz templates/android_debug.apk templates/android_release.apk templates/version.txt
  mkdir -p $D && mv templates/* $D/ && rm -rf tpl.tpz templates
fi
[ -d /usr/lib/jvm/java-17-openjdk-amd64 ] || (apt-get update && apt-get install -y openjdk-17-jdk-headless)
SDK=/opt/android-sdk
if [ ! -d $SDK/build-tools/36.1.0 ]; then
  mkdir -p $SDK/cmdline-tools
  curl -sL -o clt.zip https://dl.google.com/android/repository/commandlinetools-linux-17093898_latest.zip
  unzip -q clt.zip -d $SDK/cmdline-tools && mv $SDK/cmdline-tools/cmdline-tools $SDK/cmdline-tools/latest && rm clt.zip
  export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
  yes | $SDK/cmdline-tools/latest/bin/sdkmanager --sdk_root=$SDK --licenses >/dev/null || true
  $SDK/cmdline-tools/latest/bin/sdkmanager --sdk_root=$SDK "platform-tools" "build-tools;36.1.0" "platforms;android-36"
fi
pip install -q numpy pillow soundfile scipy fonttools || true
echo "toolchain ok"
