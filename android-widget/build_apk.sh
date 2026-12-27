#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
ANDROID_JAR="/opt/android-sdk/platforms/android-35/android.jar"
BUILD_TOOLS="/opt/android-sdk/build-tools/35.0.0"
KEYSTORE="/home/antigravity/.hava-motoru-release.jks"
KEY_ALIAS="hava_motoru"
KEY_PASS="havaMotoru2026!"

BUILD_DIR="$SCRIPT_DIR/build"
rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR/gen" "$BUILD_DIR/obj" "$BUILD_DIR/compiled_res" "$BUILD_DIR/dex"

# Copy launcher icons
mkdir -p "$SCRIPT_DIR/res/mipmap-xxxhdpi" "$SCRIPT_DIR/res/mipmap-xxhdpi"
cp -f "$REPO_ROOT/static/icon-192.png" "$SCRIPT_DIR/res/mipmap-xxxhdpi/ic_launcher.png"
cp -f "$REPO_ROOT/static/icon-192.png" "$SCRIPT_DIR/res/mipmap-xxhdpi/ic_launcher.png"

echo "[1/6] Compiling resources with aapt2..."
"$BUILD_TOOLS/aapt2" compile --dir "$SCRIPT_DIR/res" -o "$BUILD_DIR/compiled_res/res.zip"

echo "[2/6] Linking resources and generating R.java..."
"$BUILD_TOOLS/aapt2" link \
  -I "$ANDROID_JAR" \
  --manifest "$SCRIPT_DIR/AndroidManifest.xml" \
  -o "$BUILD_DIR/unsigned.apk" \
  --java "$BUILD_DIR/gen" \
  --min-sdk-version 26 \
  --target-sdk-version 35 \
  --auto-add-overlay \
  "$BUILD_DIR/compiled_res/res.zip"

echo "[3/6] Compiling Java sources..."
javac --release 11 \
  -cp "$ANDROID_JAR" \
  -d "$BUILD_DIR/obj" \
  $(find "$BUILD_DIR/gen" "$SCRIPT_DIR/src" -name "*.java")

echo "[4/6] Converting bytecode to DEX with d8..."
"$BUILD_TOOLS/d8" \
  --lib "$ANDROID_JAR" \
  --min-api 26 \
  --output "$BUILD_DIR/dex" \
  $(find "$BUILD_DIR/obj" -name "*.class")

echo "[5/6] Packaging and aligning APK..."
(cd "$BUILD_DIR/dex" && zip -q "$BUILD_DIR/unsigned.apk" classes.dex)
"$BUILD_TOOLS/zipalign" -f -p 4 "$BUILD_DIR/unsigned.apk" "$BUILD_DIR/aligned.apk"

echo "[6/6] Signing APK..."
if [ ! -f "$KEYSTORE" ]; then
  keytool -genkeypair -v \
    -keystore "$KEYSTORE" \
    -alias "$KEY_ALIAS" \
    -keyalg RSA -keysize 2048 -validity 10000 \
    -storepass "$KEY_PASS" -keypass "$KEY_PASS" \
    -dname "CN=Hava Motoru,O=HavaMotoru,C=TR" >/dev/null 2>&1
fi

"$BUILD_TOOLS/apksigner" sign \
  --ks "$KEYSTORE" \
  --ks-key-alias "$KEY_ALIAS" \
  --ks-pass "pass:$KEY_PASS" \
  --key-pass "pass:$KEY_PASS" \
  --v1-signing-enabled true \
  --v2-signing-enabled true \
  --v3-signing-enabled true \
  --out "$BUILD_DIR/hava-motoru-widget.apk" \
  "$BUILD_DIR/aligned.apk"

cp -f "$BUILD_DIR/hava-motoru-widget.apk" "$REPO_ROOT/static/hava-motoru-widget.apk"
ls -lh "$REPO_ROOT/static/hava-motoru-widget.apk"
echo "BUILD COMPLETE: $REPO_ROOT/static/hava-motoru-widget.apk"
