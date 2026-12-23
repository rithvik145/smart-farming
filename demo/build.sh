#!/usr/bin/env bash
# Builds the demo APK with the Android SDK only (no Gradle, no Flutter).
set -euo pipefail
cd "$(dirname "$0")"; SDK="${ANDROID_HOME:-$HOME/Android/Sdk}"; T="$SDK/build-tools/35.0.0"; J="$SDK/platforms/android-35/android.jar"; O=build
rm -rf $O; mkdir -p $O/c
"$T/aapt2" compile --dir res -o $O/res.zip
"$T/aapt2" link -o $O/u.apk -I "$J" --manifest AndroidManifest.xml -A assets $O/res.zip
javac -nowarn --release 17 -cp "$J" -d $O/c $(find src -name '*.java') 2>&1 | grep -v '^Note' || true
"$T/d8" --lib "$J" --min-api 26 --output $O $(find $O/c -name '*.class')
(cd $O && zip -qj u.apk classes.dex); "$T/zipalign" -f 4 $O/u.apk $O/a.apk
K="$HOME/.android/debug.keystore"; [ -f "$K" ] || keytool -genkeypair -keystore "$K" -storepass android -keypass android -alias androiddebugkey -dname "CN=Android Debug,O=Android,C=US" -keyalg RSA -validity 10000
"$T/apksigner" sign --ks "$K" --ks-pass pass:android --out ../SmartFarming-demo.apk $O/a.apk
"$T/apksigner" verify ../SmartFarming-demo.apk && echo "built SmartFarming-demo.apk"
