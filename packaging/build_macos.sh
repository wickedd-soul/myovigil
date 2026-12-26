#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
  PY_EXE="$ROOT_DIR/.venv/bin/python"
else
  PY_EXE="python3"
fi

APP_VERSION="$("$PY_EXE" -c 'import re; text = open("backend/config.py", encoding="utf-8").read(); print(re.search(r"APP_VERSION\s*=\s*\"([^\"]+)\"", text).group(1))')"
ARCH="$(uname -m)"
DMG_NAME="MyoVigil-${APP_VERSION}-macOS-${ARCH}.dmg"

echo "==> [1/6] Generating macOS .icns icon..."
ICONSET_DIR="$ROOT_DIR/build/MyoVigil.iconset"
rm -rf "$ICONSET_DIR"
"$PY_EXE" "$ROOT_DIR/packaging/make_icon.py" --macos-iconset "$ICONSET_DIR"
iconutil -c icns "$ICONSET_DIR" -o "$ROOT_DIR/build/myovigil.icns"

echo "==> [2/6] Building Svelte production frontend..."
pushd "$ROOT_DIR/frontend" >/dev/null
npm run build
popd >/dev/null

echo "==> [3/6] Running backend automated test suite..."
"$PY_EXE" -m pytest backend/tests -v

echo "==> [4/6] Building PyInstaller MyoVigil.app bundle..."
"$PY_EXE" -m PyInstaller --clean --noconfirm "$ROOT_DIR/packaging/myovigil_macos.spec"

echo "==> [5/6] Applying ad-hoc signature to MyoVigil.app..."
codesign --force --deep --sign - "$ROOT_DIR/dist/MyoVigil.app"
codesign --verify --deep --strict --verbose=2 "$ROOT_DIR/dist/MyoVigil.app"

echo "==> [6/6] Packaging compressed .dmg installer ($DMG_NAME)..."
STAGING_DIR="$ROOT_DIR/dist/dmg_staging"
INSTALLER_DIR="$ROOT_DIR/dist/installer"
rm -rf "$STAGING_DIR"
mkdir -p "$STAGING_DIR" "$INSTALLER_DIR"

cp -R "$ROOT_DIR/dist/MyoVigil.app" "$STAGING_DIR/MyoVigil.app"
ln -s /Applications "$STAGING_DIR/Applications"

OUT_DMG="$INSTALLER_DIR/$DMG_NAME"
rm -f "$OUT_DMG"
hdiutil create \
  -volname "MyoVigil v${APP_VERSION}" \
  -srcfolder "$STAGING_DIR" \
  -ov \
  -format UDZO \
  "$OUT_DMG"

hdiutil verify "$OUT_DMG"
shasum -a 256 "$OUT_DMG"
ls -lh "$OUT_DMG"
