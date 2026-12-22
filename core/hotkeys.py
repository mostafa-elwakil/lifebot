"""Global keyboard shortcuts (system-wide), NotchPixel-style.

Only Windows needs a native API (``RegisterHotKey``); on other platforms
``GlobalHotkeys.register`` simply returns False and the GUI falls back to
ordinary in-app shortcuts. The spec parser is platform independent so it can
be unit-tested everywhere.

Supported specs: ``Ctrl+Alt+N``, ``Ctrl+Shift+F5``, ``Win+Alt+Space`` ...
Modifiers: Ctrl/Control, Alt, Shift, Win/Meta/Super.
Keys: A-Z, 0-9, F1-F24, Space, Enter/Return, Esc, Tab, Backspace, Delete,
Insert, Home, End, PageUp, PageDown, arrows.
"""
from __future__ import annotations
import os

# RegisterHotKey modifier flags (winuser.h)
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312

_MODIFIER_ALIASES = {
    "ctrl": MOD_CONTROL, "control": MOD_CONTROL,
    "alt": MOD_ALT,
    "shift": MOD_SHIFT,
    "win": MOD_WIN, "meta": MOD_WIN, "super": MOD_WIN, "cmd": MOD_WIN,
}

_VK_NAMES = {
    "space": 0x20, "enter": 0x0D, "return": 0x0D, "esc": 0x1B, "escape": 0x1B,
    "tab": 0x09, "backspace": 0x08, "delete": 0x2E, "del": 0x2E,
    "insert": 0x2D, "ins": 0x2D, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pgup": 0x21, "pagedown": 0x22, "pgdn": 0x22,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
}

DEFAULT_QUICK_ADD = "Ctrl+Alt+N"
DEFAULT_CLIPBOARD = "Ctrl+Alt+V"


def parse_hotkey(spec: str) -> tuple[int, int] | None:
    """Parse ``"Ctrl+Alt+N"`` into ``(modifier_mask, virtual_key)`` or None."""
    if not isinstance(spec, str):
        return None
    parts = [p.strip() for p in spec.split("+") if p.strip()]
    if not parts:
        return None
    mods = 0
    key = None
    for part in parts:
        low = part.lower()
        if low in _MODIFIER_ALIASES:
            mods |= _MODIFIER_ALIASES[low]
            continue
        if key is not None:
            return None  # two non-modifier keys
        if len(part) == 1 and part.isalnum() and part.isascii():
            key = ord(part.upper())
        elif low in _VK_NAMES:
            key = _VK_NAMES[low]
        elif low.startswith("f") and low[1:].isdigit() and 1 <= int(low[1:]) <= 24:
            key = 0x70 + int(low[1:]) - 1
        else:
            return None
    if key is None or mods == 0:
        return None
    return mods, key


def format_hotkey(spec: str) -> str:
    """Normalize a spec for display (``ctrl+alt+n`` → ``Ctrl+Alt+N``)."""
    parsed = parse_hotkey(spec)
    if parsed is None:
        return (spec or "").strip()
    mods, vk = parsed
    names = []
    for bit, name in ((MOD_CONTROL, "Ctrl"), (MOD_ALT, "Alt"),
                      (MOD_SHIFT, "Shift"), (MOD_WIN, "Win")):
        if mods & bit:
            names.append(name)
    if 0x41 <= vk <= 0x5A or 0x30 <= vk <= 0x39:
        key = chr(vk)
    elif 0x70 <= vk <= 0x87:
        key = f"F{vk - 0x70 + 1}"
    else:
        key = next((k.title() for k, v in _VK_NAMES.items() if v == vk), str(vk))
    return "+".join(names + [key])


def make_global_hotkeys(parent=None):
    """Create the Qt hotkey manager (imports PyQt6 lazily)."""
    from PyQt6.QtCore import QAbstractNativeEventFilter, QObject, pyqtSignal
    from PyQt6.QtWidgets import QApplication

    class _HotkeyFilter(QAbstractNativeEventFilter):
        """Thin native filter; kept separate from the QObject wrapper.

        Mixing QObject and QAbstractNativeEventFilter in one Python class makes
        PyQt6 destroy the two C++ bases in an unpredictable order at shutdown,
        which can crash the interpreter after the app has already exited.
        """

        def __init__(self, owner):
            super().__init__()
            self._owner = owner

        def nativeEventFilter(self, event_type, message):
            return self._owner._handle_native_event(event_type, message)

    class GlobalHotkeys(QObject):
        activated = pyqtSignal(str)

        def __init__(self):
            super().__init__(parent)
            self._bindings: dict[int, str] = {}
            self._specs: dict[str, str] = {}
            self._next_id = 0xB700
            self._filter = None
            self._filter_installed = False

        # -- registration --
        def register(self, name: str, spec: str) -> bool:
            self.unregister(name)
            parsed = parse_hotkey(spec)
            if parsed is None:
                return False
            if os.name != "nt":
                return False  # in-app shortcuts still work
            mods, vk = parsed
            hotkey_id = self._next_id
            self._next_id += 1
            try:
                user32 = __import__("ctypes").windll.user32
                ok = user32.RegisterHotKey(None, hotkey_id, mods | MOD_NOREPEAT, vk)
            except Exception:
                ok = 0
            if not ok:
                return False
            self._ensure_filter()
            self._bindings[hotkey_id] = name
            self._specs[name] = format_hotkey(spec)
            return True

        def unregister(self, name: str):
            if os.name == "nt":
                try:
                    user32 = __import__("ctypes").windll.user32
                except Exception:
                    user32 = None
                for hotkey_id, bound in list(self._bindings.items()):
                    if bound == name and user32 is not None:
                        try:
                            user32.UnregisterHotKey(None, hotkey_id)
                        except Exception:
                            pass
                    if bound == name:
                        self._bindings.pop(hotkey_id, None)
            self._specs.pop(name, None)

        def unregister_all(self):
            for name in list(self._specs):
                self.unregister(name)
            if self._filter is not None or self._filter_installed:
                # Qt keeps a raw pointer to the filter; remove it before the
                # filter or owner can be destroyed.
                app = QApplication.instance()
                if app is not None and self._filter is not None:
                    try:
                        app.removeNativeEventFilter(self._filter)
                    except Exception:
                        pass
                self._filter = None
                self._filter_installed = False

        def registered(self) -> dict[str, str]:
            return dict(self._specs)

        # -- native event filter --
        def _ensure_filter(self):
            if self._filter is not None:
                return
            app = QApplication.instance()
            if app is not None:
                self._filter = _HotkeyFilter(self)
                app.installNativeEventFilter(self._filter)
                self._filter_installed = True

        def _handle_native_event(self, event_type, message):
            try:
                if bytes(event_type) not in (b"windows_generic_MSG",
                                             b"windows_dispatcher_MSG"):
                    return False, 0
                import ctypes
                from ctypes import wintypes
                msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
                if msg.message == WM_HOTKEY:
                    hotkey_id = int(msg.wParam)
                    name = self._bindings.get(hotkey_id)
                    if name:
                        self.activated.emit(name)
                        return True, 0
            except Exception:
                pass
            return False, 0

    return GlobalHotkeys()
