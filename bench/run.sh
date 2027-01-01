#!/bin/bash
set -eu
test "$(adb emu avd name | head -1 | tr -d '\r')" = LocalOnly5758
key=$1
work=$2
mkdir -p "$work"
sdk="$ANDROID_HOME/platforms/android-36/android.jar"
cat > "$work/AndroidManifest.xml" <<'MANIFEST'
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="app.vivy.components.test">
<uses-sdk android:minSdkVersion="28" android:targetSdkVersion="36"/>
<application/>
<instrumentation android:name="trial.ComponentTrial" android:targetPackage="app.vivy.android.dev"/>
</manifest>
MANIFEST
javac --release 11 -cp "$sdk" -d "$work" bench/ComponentTrial.java delivery/*.java
cd "$work"
d8 --min-api 28 --lib "$sdk" --output . trial/ComponentTrial.class app/vivy/components/*.class
aapt2 link -I "$sdk" --manifest AndroidManifest.xml -o raw.apk
zip -q raw.apk classes.dex
zipalign -f 4 raw.apk aligned.apk
apksigner sign --ks "$key" --ks-pass pass:public-dev --out test.apk aligned.apk
adb install --no-incremental -r test.apk
adb shell am instrument -w app.vivy.components.test/trial.ComponentTrial |tee result.log
grep -q '^INSTRUMENTATION_CODE: -1' result.log
grep -q 'dexBytes=' result.log
grep -q 'resourceBytes=' result.log
grep -q 'packedBytes=' result.log
grep -q 'cacheChecks=passed' result.log
grep -q 'initialized=' result.log
