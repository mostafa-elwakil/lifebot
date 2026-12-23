"""Rakez Notch launcher - a NotchPixel-style shell with Rakez built in.

Usage::

    python run_rakez_notch.py
    python run_rakez_notch.py --expanded --tab rakez
    python run_rakez_notch.py --api --no-tray
"""
from __future__ import annotations

import argparse
import signal
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="rakez-notch",
        description="Rakez Notch - a NotchPixel-style overlay shell with Rakez built in")
    parser.add_argument("--data-dir", default=None,
                        help="Override the data folder (default: %%APPDATA%%\\Rakez\\data)")
    parser.add_argument("--expanded", action="store_true",
                        help="Open the notch expanded at startup")
    parser.add_argument("--tab", default="home",
                        help="Startup tab when expanded (music, web, notifications, shelf, "
                             "clipboard, widgets, rakez, controls, launcher, deck, call, settings)")
    parser.add_argument("--api", action="store_true",
                        help="Start the local HTTP API server")
    parser.add_argument("--no-tray", action="store_true",
                        help="Do not create a system tray icon")
    parser.add_argument("--no-hotkeys", action="store_true",
                        help="Do not register global hotkeys")
    parser.add_argument("--reset-settings", action="store_true",
                        help="Reset notch settings to defaults before starting")
    parser.add_argument("--selftest", action="store_true",
                        help="Check optional Windows integrations and exit")
    parser.add_argument("--version", action="store_true", help="Print the version and exit")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = _parse_args(list(sys.argv[1:] if argv is None else argv))
    # Console output (e.g. --selftest / --version) must never crash on
    # cp1252 terminals when media titles contain emoji or Arabic text.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    from notch import APP_NAME, __version__, paths
    from notch import settings as settings_mod

    if args.version:
        print(f"{APP_NAME} {__version__}")
        return 0

    if args.selftest:
        import time as _time
        from notch import system as system_mod
        from notch.media import MediaService
        started = _time.time()
        snap = MediaService().snapshot()
        print(f"media: {_time.time() - started:.2f}s available={snap.get('available')} "
              f"title={snap.get('title', '')!r}", flush=True)
        started = _time.time()
        print(f"radios: {_time.time() - started:.2f}s {system_mod.radio_states()}", flush=True)
        started = _time.time()
        print(f"stats: {_time.time() - started:.2f}s {system_mod.system_stats()}", flush=True)
        started = _time.time()
        print(f"presence: {_time.time() - started:.2f}s mic={system_mod.mic_in_use()} "
              f"cam={system_mod.camera_in_use()}", flush=True)
        started = _time.time()
        print(f"foreground: {_time.time() - started:.2f}s {system_mod.foreground_info()}", flush=True)
        return 0

    data_dir = paths.ensure_data_dir(args.data_dir)
    if args.reset_settings:
        settings_mod.save_settings(data_dir, dict(settings_mod.DEFAULTS))

    from PyQt6.QtCore import QTimer
    from PyQt6.QtGui import QIcon
    from PyQt6.QtWidgets import QApplication

    from notch.gui.app import NotchApp

    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)

    icon = QIcon(str(paths.resource_path("assets", "icon.ico")))
    if icon.isNull():
        icon = QIcon(str(paths.resource_path("assets", "logo.svg")))
    if not icon.isNull():
        app.setWindowIcon(icon)

    controller = NotchApp(
        data_dir=data_dir,
        enable_hotkeys=not args.no_hotkeys,
        enable_tray=not args.no_tray,
        start_api=args.api,
    )
    app.aboutToQuit.connect(controller.shutdown)

    if args.expanded or args.tab != "home":
        controller.notch.show()
        controller.notch.raise_()
        controller.start()
        controller.expand_to(args.tab)
    else:
        controller.run()

    try:
        signal.signal(signal.SIGINT, lambda *_: controller.quit_app())
    except Exception:
        pass
    # keep the Python interpreter responsive to Ctrl+C while Qt's loop runs
    pulse = QTimer()
    pulse.start(400)
    pulse.timeout.connect(lambda: None)
    controller._pulse_timer = pulse

    try:
        return int(app.exec())
    finally:
        controller.shutdown()


if __name__ == "__main__":
    sys.exit(main())
