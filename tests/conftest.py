"""Shared test setup: every test starts in English.

The GUI translation layer is global state, so a test that switches to Arabic
must never leak into the next one.
"""
import os

import pytest

from core import i18n

# Set before test modules import PyQt6 (conftest loads first).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_qt_app = None


@pytest.fixture(scope="session", autouse=True)
def _shared_qt_app():
    """Keep one QApplication alive for the whole session.

    Several GUI test modules hold a module-level reference to the application.
    Creating a second QApplication (or letting an ephemeral one die mid-suite)
    makes Qt tear down wrappers in an unpredictable order at interpreter exit,
    which shows up as an access violation after pytest has already printed
    "N passed".
    """
    global _qt_app
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        from PyQt6.QtWidgets import QApplication
    except Exception:
        yield
        return
    _qt_app = QApplication.instance() or QApplication([])
    yield
    try:
        from PyQt6.QtCore import QEvent
        for widget in list(_qt_app.topLevelWidgets()):
            # release native hooks / background resources before Qt destroys
            # the widgets at interpreter exit
            for attr, method in (
                ("_hotkeys", "unregister_all"),
                ("_clipboard_watcher", "stop"),
                ("_ticker_timer", "stop"),
                ("_stop_share_server", None),
                ("_clipboard_store", "close"),
            ):
                target = getattr(widget, attr, None)
                try:
                    if method is None:
                        if callable(target):
                            target()
                    elif target is not None:
                        getattr(target, method)()
                except Exception:
                    pass
            try:
                widget.close()
                widget.deleteLater()
            except Exception:
                pass
        _qt_app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        _qt_app.processEvents()
    except Exception:
        pass
    _qt_app = None


@pytest.fixture(autouse=True)
def _force_english():
    i18n.set_language("en")
    yield
    i18n.set_language("en")


@pytest.fixture(autouse=True)
def _isolate_from_local_env():
    """Never use real tokens from a developer's .env during tests.

    ``run_lifebot`` loads the project ``.env`` at import time; leaving those
    tokens in the environment makes GUI tests start real background sync
    workers (and can crash the interpreter while daemon threads are alive).
    """
    keys = ("JOPLIN_TOKEN", "JOPLIN_BASE_URL", "GEMINI_API_KEY",
            "GOOGLE_API_KEY", "API_TOKEN")
    saved = {key: os.environ.get(key) for key in keys}
    for key in keys:
        os.environ.pop(key, None)
    yield
    for key, value in saved.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value
