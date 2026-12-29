#!/usr/bin/env bash
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
if [ -d "$ROOT/pack" ]; then PACK="$ROOT/pack"; else PACK="$ROOT"; fi
LIBUSB="${LIBUSB:-$(python3 -c 'import libusb_package, pathlib; print(next(pathlib.Path(libusb_package.__file__).parent.glob("libusb-1.0*.dylib")))' 2>/dev/null || echo /opt/homebrew/opt/libusb/lib/libusb-1.0.dylib)}"

APP="$HERE/A7 III Cinema Mods.app"
if [ -d "$ROOT/downloads" ]; then DMG="$ROOT/downloads/A7III-Cinema-Mods-v0.9.7-macOS.dmg"; else DMG="$ROOT/A7III-Cinema-Mods-v0.9.7-macOS.dmg"; fi
STAGE="$HERE/dmg_stage"

rm -rf "$APP" "$STAGE" "$DMG"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Frameworks" "$APP/Contents/Resources"

echo "[1/5] Compiling a7iii_usb_helper..."
clang -O2 -Wall -Wextra -Werror -target arm64-apple-macos13.0 -framework CoreFoundation \
  "$HERE/A7IIIUsbHelper.c" -o "$APP/Contents/MacOS/a7iii_usb_helper"

echo "[2/5] Compiling A7IIICinemaMods SwiftUI app..."
swiftc -O -parse-as-library -target arm64-apple-macos13.0 \
  -framework SwiftUI -framework AppKit -framework CryptoKit -framework IOKit -framework Security \
  "$HERE/A7IIICinemaModsApp.swift" -o "$APP/Contents/MacOS/A7IIICinemaMods"

echo "[3/5] Bundling libusb & cinema pack..."
cp "$LIBUSB" "$APP/Contents/Frameworks/libusb-1.0.dylib"
cp "$PACK/MLV2.TAR" "$APP/Contents/Resources/MLV2.TAR"
cp "$PACK/libJit.so" "$APP/Contents/Resources/libJit.so"
cp "$PACK/manifest.json" "$APP/Contents/Resources/manifest.json"
cp "$HERE/AppIcon.icns" "$APP/Contents/Resources/AppIcon.icns"

cat > "$APP/Contents/Info.plist" << 'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleDevelopmentRegion</key><string>en</string>
  <key>CFBundleExecutable</key><string>A7IIICinemaMods</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundleIdentifier</key><string>com.lovewave.a7iiicinemamods</string>
  <key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
  <key>CFBundleName</key><string>A7 III Cinema Mods</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>0.9.7</string>
  <key>CFBundleVersion</key><string>0.9.7</string>
  <key>LSMinimumSystemVersion</key><string>13.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSAppleEventsUsageDescription</key><string>A7 III Cinema Mods needs administrator permission to access the Sony A7 III USB interface.</string>
</dict>
</plist>
EOF

echo "[4/5] Ad-hoc signing .app bundle..."
codesign --force --deep --sign - "$APP"

echo "[5/5] Creating DMG..."
mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
hdiutil create -volname "A7 III Cinema Mods v0.9.7" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
rm -rf "$STAGE"

shasum -a 256 "$DMG"
ls -lh "$DMG"
