#!/usr/bin/env bash
# Gera DuasTelas.apk (Java puro, sem Gradle). Precisa de ANDROID_SDK (platforms;android-33 + build-tools;33.0.2) e JDK.
set -euo pipefail
cd "$(dirname "$0")"
SDK="${ANDROID_SDK:?defina ANDROID_SDK}"
BT=$(ls -d "$SDK"/build-tools/* | tail -1); JAR="$SDK/platforms/android-33/android.jar"
rm -rf out && mkdir -p out/cls
"$BT/aapt2" compile --dir res -o out/res.zip
"$BT/aapt2" link -I "$JAR" --manifest AndroidManifest.xml -o out/base.apk out/res.zip
javac --release 11 -cp "$JAR" -d out/cls src/app/duastelas/*.java 2>&1 | grep -v warning || true
"$BT/d8" --lib "$JAR" --output out out/cls/app/duastelas/*.class
(cd out && zip -q base.apk classes.dex)
"$BT/zipalign" -f 4 out/base.apk out/al.apk
[ -f debug.keystore ] || keytool -genkey -keystore debug.keystore -storepass android -alias d -keypass android -dname CN=d -keyalg RSA -validity 10000 >/dev/null 2>&1
"$BT/apksigner" sign --ks debug.keystore --ks-pass pass:android --out DuasTelas.apk out/al.apk
echo "OK: $(pwd)/DuasTelas.apk"
