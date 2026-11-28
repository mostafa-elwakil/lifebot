#!/usr/bin/env bash
# Package dist/Rakez into a portable tar.gz and a Debian .deb.
# Usage: bash packaging/package_linux.sh [version]
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f dist/Rakez ]; then
  echo "dist/Rakez not found - run packaging/build_linux.sh first" >&2
  exit 1
fi

VERSION="${1:-}"
if [ -z "$VERSION" ]; then
  VERSION="$(python3 - <<'PY'
import re
from pathlib import Path
text = Path("core/updater.py").read_text(encoding="utf-8")
print(re.search(r'APP_VERSION\s*=\s*"([^"]+)"', text).group(1))
PY
)"
fi
ARCH="${ARCH:-amd64}"
NAME="Rakez-${VERSION}-linux-x86_64"
STAGE="build/${NAME}"

# --- portable tarball -------------------------------------------------------
rm -rf "$STAGE"
mkdir -p "$STAGE"
cp dist/Rakez "$STAGE/Rakez"
cp packaging/rakeze.desktop "$STAGE/rakez.desktop"
cp assets/icon-512.png "$STAGE/rakez.png"
cp README.md "$STAGE/README.md"
cat > "$STAGE/install.sh" <<'EOF'
#!/usr/bin/env bash
# Install Rakez for the current user's system (needs sudo for /opt).
set -euo pipefail
cd "$(dirname "$0")"
PREFIX="${PREFIX:-/opt/rakez}"
sudo install -d "$PREFIX"
sudo install -m 755 Rakez "$PREFIX/Rakez"
sudo install -d /usr/share/icons/hicolor/512x512/apps
sudo install -m 644 rakez.png /usr/share/icons/hicolor/512x512/apps/rakez.png
sed "s|^Exec=.*|Exec=$PREFIX/Rakez|" rakez.desktop \
  | sudo tee /usr/share/applications/rakez.desktop >/dev/null
sudo ln -sf "$PREFIX/Rakez" /usr/local/bin/rakez
echo "Installed. Run 'rakez' or open Rakez from your applications menu."
EOF
chmod +x "$STAGE/Rakez" "$STAGE/install.sh"
tar -C build -czf "dist/${NAME}.tar.gz" "$NAME"
echo "Wrote dist/${NAME}.tar.gz"

# --- Debian package ---------------------------------------------------------
if command -v dpkg-deb >/dev/null 2>&1; then
  DEB="build/deb"
  rm -rf "$DEB"
  mkdir -p "$DEB/DEBIAN" \
           "$DEB/opt/rakez" \
           "$DEB/usr/share/applications" \
           "$DEB/usr/share/icons/hicolor/512x512/apps"
  cp dist/Rakez "$DEB/opt/rakez/Rakez"
  cp assets/icon-512.png "$DEB/usr/share/icons/hicolor/512x512/apps/rakez.png"
  sed 's|^Exec=.*|Exec=/opt/rakez/Rakez|' packaging/rakeze.desktop \
    > "$DEB/usr/share/applications/rakez.desktop"
  cat > "$DEB/DEBIAN/control" <<EOF
Package: rakez
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: ${ARCH}
Depends: libc6, libgl1, libegl1, libxkbcommon-x11-0, libxcb-cursor0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-randr0, libxcb-render-util0, libxcb-shape0, libxcb-xinerama0, libfontconfig1, libdbus-1-3
Maintainer: Mostafa Elwakil <mostafa.elwakil@users.noreply.github.com>
Homepage: https://mostafa-elwakil.github.io/lifebot/
Description: Rakez - floating Pomodoro, tasks, projects and AI coach
 Rakez is a personal productivity app with a floating Pomodoro timer,
 projects and tasks, an AI coach, and two-way sync with Joplin,
 Google Tasks and Notion.
EOF
  dpkg-deb --build --root-owner-group "$DEB" "dist/rakez_${VERSION}_${ARCH}.deb" >/dev/null
  echo "Wrote dist/rakez_${VERSION}_${ARCH}.deb"
else
  echo "dpkg-deb not found - skipped the .deb package"
fi
