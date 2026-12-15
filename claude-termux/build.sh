#!/usr/bin/env bash
# Gera ClaudeTermux.apk (assinado com chave debug). Precisa de JDK e do Android SDK (platform 34 + build-tools 34.0.0).
set -e
cd "$(dirname "$0")"
SDK=${ANDROID_HOME:-$HOME/sdk}; BT=$SDK/build-tools/34.0.0; JAR=$SDK/platforms/android-34/android.jar
rm -rf out && mkdir -p out/cls
$BT/aapt2 link -o out/base.apk -I $JAR --manifest AndroidManifest.xml --min-sdk-version 24 --target-sdk-version 34
javac -nowarn -source 8 -target 8 -cp $JAR -d out/cls src/app/claudetermux/*.java 2>&1 | grep -v '^warning\|^Note\|^Picked' || true
$BT/d8 --lib $JAR --min-api 24 --output out out/cls/app/claudetermux/*.class
cp -r assets out/assets; (cd out && zip -qr base.apk classes.dex assets)
$BT/zipalign -f 4 out/base.apk out/al.apk
[ -f debug.keystore ] || keytool -genkeypair -keystore debug.keystore -storepass android -keypass android -alias k -dname CN=debug -keyalg RSA -validity 10000 >/dev/null 2>&1
$BT/apksigner sign --ks debug.keystore --ks-pass pass:android --out ClaudeTermux.apk out/al.apk
rm -rf out; echo OK ClaudeTermux.apk
