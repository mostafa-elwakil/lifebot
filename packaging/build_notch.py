"""Build the Rakez Notch Windows app (NotchPixel-style shell + Rakez).

Usage:
    python packaging/build_notch.py            # folder build (recommended)
    python packaging/build_notch.py --onefile  # single-file portable build
Output:
    dist/RakezNotch/RakezNotch.exe             (windowed, icon + metadata embedded)
    dist/RakezNotchPortable.exe                (with --onefile)

The folder build starts instantly and avoids antivirus friction with large
self-extracting archives; the single-file build extracts itself to a temp
folder on every launch, which some security suites scan slowly.
"""
import sys
from pathlib import Path

from PyInstaller.__main__ import run

ROOT = Path(__file__).resolve().parent.parent
ONEFILE = "--onefile" in sys.argv[1:]
NAME = "RakezNotchPortable" if ONEFILE else "RakezNotch"

args = [
    str(ROOT / "run_rakez_notch.py"),
    "--name", NAME,
    "--onefile" if ONEFILE else "--onedir",
    "--windowed",
    "--icon", str(ROOT / "assets" / "icon.ico"),
    "--version-file", str(ROOT / "packaging" / "version_info_notch.txt"),
    "--add-data", f"{ROOT / 'config'}{';'}config",
    "--add-data", f"{ROOT / 'assets' / 'icon.ico'}{';'}assets",
    "--add-data", f"{ROOT / 'assets' / 'icon-256.png'}{';'}assets",
    "--add-data", f"{ROOT / 'assets' / 'logo.svg'}{';'}assets",
    # -- Rakez Notch modules (some are imported lazily from GUI callbacks) --
    "--collect-submodules", "notch",
    "--hidden-import", "core.coach",
    "--hidden-import", "core.hotkeys",
    "--hidden-import", "core.clipboard",
    "--hidden-import", "core.ticker",
    "--hidden-import", "gui.tools",
    "--hidden-import", "run_lifebot",
    # -- optional Windows integrations (SMTC media, radios, stats, chat, QR) --
    "--hidden-import", "psutil",
    "--hidden-import", "websocket",
    "--hidden-import", "segno",
    "--collect-submodules", "winrt",
    "--hidden-import", "winrt.windows.media.control",
    "--hidden-import", "winrt.windows.foundation",
    "--hidden-import", "winrt.windows.foundation.collections",
    "--hidden-import", "winrt.windows.storage.streams",
    "--hidden-import", "winrt.windows.devices.radios",
    # -- Rakez core integrations used by the full dashboard --
    "--hidden-import", "google.generativeai",
    "--collect-submodules", "google.generativeai",
    "--hidden-import", "googleapiclient.discovery",
    "--hidden-import", "googleapiclient.discovery_cache",
    "--collect-submodules", "googleapiclient",
    "--hidden-import", "google_auth_oauthlib.flow",
    "--collect-submodules", "google_auth_oauthlib",
    "--collect-data", "google_auth_oauthlib",
    "--hidden-import", "google.auth.transport.requests",
    "--hidden-import", "google.oauth2.credentials",
    "--noconfirm",
    "--clean",
]

print("Building Rakez Notch for Windows ...")
run(args)
if ONEFILE:
    print(f"Done: dist/{NAME}.exe")
else:
    print(f"Done: dist/{NAME}/{NAME}.exe")

if __name__ == "__main__":
    sys.exit(0)
