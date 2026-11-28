#!/usr/bin/env bash
# Build the Rakez Linux release (GUI, no terminal window).
# Run on a Linux machine:  bash packaging/build_linux.sh
# Output: dist/Rakez  (+ run packaging/package_linux.sh for tar.gz/.deb)
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-python3}"

if [ "${SKIP_DEPS:-0}" != "1" ]; then
  "$PYTHON" -m pip install --quiet -r requirements.txt pyinstaller pillow
fi
"$PYTHON" assets/make_icon.py

"$PYTHON" -m PyInstaller \
  run_lifebot.py \
  --name Rakez \
  --onefile \
  --windowed \
  --icon assets/icon-512.png \
  --add-data "config:config" \
  --add-data "assets/icon-512.png:assets" \
  --add-data "assets/icon-256.png:assets" \
  --add-data "assets/logo.svg:assets" \
  --hidden-import google.generativeai \
  --collect-submodules google.generativeai \
  --hidden-import googleapiclient.discovery \
  --collect-submodules googleapiclient \
  --hidden-import google_auth_oauthlib.flow \
  --collect-submodules google_auth_oauthlib \
  --noconfirm --clean

echo "Done: dist/Rakez"
echo "Package it: bash packaging/package_linux.sh"
echo "Install manually: sudo cp packaging/rakeze.desktop /usr/share/applications/ && sudo cp assets/icon-512.png /usr/share/icons/hicolor/512x512/apps/rakez.png"
