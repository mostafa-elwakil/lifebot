"""App settings persisted as JSON (GUI-editable alternative to .env)."""
from __future__ import annotations
import json
from pathlib import Path

DEFAULTS = {
    "widget_w": 370,
    "widget_h": 104,
    "accent": "#7aa2f7",
    "gemini_key": "",
    "joplin_token": "",
    "joplin_base": "http://127.0.0.1:41184",
    "joplin_folder": "Projects/Lifebot/Tasks",
    "joplin_tags": "task,lifebot",
    "sound": "Default beep",
    "google_client_id": "",
    "google_client_secret": "",
    # --- Notion (push-sync of tasks) ---
    "notion_token": "",
    "notion_database_id": "",
    # --- task auto-sync fan-out (Google Tasks / Joplin / Notion) ---
    "auto_sync": True,
    "design": "pill",
    "language": "",
    "theme": "dark",
    "background": "#1a1b26",
    "opacity": 95,
    # --- Telegram bot (reports + remote task management) ---
    "telegram_token": "",
    "telegram_chat_id": "",
    "telegram_reports": True,      # send a message whenever a task is completed
    "telegram_daily": False,       # send the daily report automatically
    "telegram_daily_hour": 20,     # 0-23 local time
    # --- local HTTP API (Settings → API) ---
    "api_port": 8765,
    "api_token": "",
    # --- optional Rakez Cloud account (token lives in cloud.json) ---
    "cloud_url": "",
    "cloud_enabled": False,
    "cloud_last_sync": "",
    # --- NotchPixel-inspired tools ---
    "notch_mode": False,              # top-center bar that expands on hover
    "hotkeys_enabled": True,          # system-wide quick add / clipboard
    "hotkey_quick_add": "Ctrl+Alt+N",
    "hotkey_clipboard": "Ctrl+Alt+V",
    "clipboard_enabled": True,        # keep a local, encrypted clipboard history
    "clipboard_limit": 200,           # unpinned lines kept
    "share_port": 8770,               # phone companion page (LAN)
}

ACCENTS = {
    "Tokyo Blue": "#7aa2f7",
    "Focus Green": "#9ece6a",
    "Calm Purple": "#bb9af7",
    "Alert Red": "#f7768e",
    "Warm Orange": "#e0af68",
}

#: Notification sound names (patterns live in run_lifebot.SOUND_PATTERNS).
SOUND_NAMES = ["Default beep", "Chime", "Alert", "Silent"]

#: Widget designs.
DESIGNS = {"Glass Pill": "pill", "Neon Card": "neon", "Split Flip": "split",
           "Typewriter": "retro"}

#: Card background colors.
BACKGROUNDS = {
    "Tokyo Night": "#1a1b26",
    "Pure Black": "#0d0d12",
    "Deep Navy": "#16213e",
    "Slate": "#2a2e45",
    "Paper": "#f6f7fb",
    "Warm Paper": "#fdf7e8",
    "Mist": "#e9edf5",
}

#: Main window themes.
THEMES = {"Dark (Tokyo Night)": "dark", "Light (Paper)": "light"}

THEME_BACKGROUNDS = {"dark": "#1a1b26", "light": "#f6f7fb"}


def is_light_color(value: str) -> bool:
    """True when a #rrggbb color is light enough to need dark text."""
    v = (value or "").strip().lstrip("#")
    if len(v) != 6:
        return False
    try:
        r, g, b = int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)
    except ValueError:
        return False
    return (0.299 * r + 0.587 * g + 0.114 * b) >= 150

#: Extra combo entry that opens a full color picker.
CUSTOM_LABEL = "🎨 Custom…"


def valid_hex(value: str) -> bool:
    v = (value or "").strip()
    if len(v) != 7 or not v.startswith("#"):
        return False
    try:
        int(v[1:], 16)
        return True
    except ValueError:
        return False

FILENAME = "settings.json"


def settings_path(data_dir: str | Path) -> Path:
    return Path(data_dir) / FILENAME


def load_settings(data_dir: str | Path) -> dict:
    """Load settings, falling back to defaults for missing keys. Never raises."""
    cfg = dict(DEFAULTS)
    try:
        p = settings_path(data_dir)
        if p.exists():
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for k, v in raw.items():
                    if k in DEFAULTS:
                        cfg[k] = v
    except Exception:
        pass
    # sanitize widget size
    try:
        cfg["widget_w"] = max(260, min(700, int(cfg.get("widget_w", 370))))
    except (TypeError, ValueError):
        cfg["widget_w"] = 370
    try:
        cfg["widget_h"] = max(90, min(320, int(cfg.get("widget_h", 104))))
    except (TypeError, ValueError):
        cfg["widget_h"] = 104
    if not valid_hex(cfg.get("accent", "")):
        cfg["accent"] = DEFAULTS["accent"]
    if cfg.get("sound") not in SOUND_NAMES:
        cfg["sound"] = DEFAULTS["sound"]
    if cfg.get("design") not in ("pill", "neon", "split", "retro"):
        cfg["design"] = DEFAULTS["design"]
    if cfg.get("theme") not in ("dark", "light"):
        cfg["theme"] = DEFAULTS["theme"]
    if cfg.get("language") not in ("en", "ar", ""):
        cfg["language"] = ""
    if not valid_hex(cfg.get("background", "")):
        cfg["background"] = DEFAULTS["background"]
    try:
        cfg["opacity"] = max(30, min(100, int(cfg.get("opacity", 95))))
    except (TypeError, ValueError):
        cfg["opacity"] = 95
    cfg["telegram_token"] = str(cfg.get("telegram_token") or "").strip()
    cfg["telegram_chat_id"] = str(cfg.get("telegram_chat_id") or "").strip()
    for key in ("telegram_reports", "telegram_daily"):
        cfg[key] = bool(cfg.get(key, DEFAULTS[key]))
    try:
        cfg["telegram_daily_hour"] = max(0, min(23, int(cfg.get("telegram_daily_hour", 20))))
    except (TypeError, ValueError):
        cfg["telegram_daily_hour"] = 20
    try:
        cfg["api_port"] = max(1024, min(65535, int(cfg.get("api_port", 8765))))
    except (TypeError, ValueError):
        cfg["api_port"] = 8765
    cfg["api_token"] = str(cfg.get("api_token") or "").strip()
    cfg["cloud_url"] = str(cfg.get("cloud_url") or "").strip().rstrip("/")
    cfg["cloud_enabled"] = bool(cfg.get("cloud_enabled", False))
    cfg["cloud_last_sync"] = str(cfg.get("cloud_last_sync") or "").strip()
    cfg["notion_token"] = str(cfg.get("notion_token") or "").strip()
    cfg["notion_database_id"] = str(cfg.get("notion_database_id") or "").strip()
    cfg["auto_sync"] = bool(cfg.get("auto_sync", True))
    cfg["notch_mode"] = bool(cfg.get("notch_mode", False))
    cfg["hotkeys_enabled"] = bool(cfg.get("hotkeys_enabled", True))
    cfg["clipboard_enabled"] = bool(cfg.get("clipboard_enabled", True))
    for key, default in (("hotkey_quick_add", "Ctrl+Alt+N"),
                         ("hotkey_clipboard", "Ctrl+Alt+V")):
        value = str(cfg.get(key) or "").strip() or default
        cfg[key] = value
    try:
        cfg["clipboard_limit"] = max(10, min(2000, int(cfg.get("clipboard_limit", 200))))
    except (TypeError, ValueError):
        cfg["clipboard_limit"] = 200
    try:
        cfg["share_port"] = max(1024, min(65535, int(cfg.get("share_port", 8770))))
    except (TypeError, ValueError):
        cfg["share_port"] = 8770
    return cfg


def save_settings(data_dir: str | Path, cfg: dict) -> bool:
    """Persist known keys only. Returns True on success."""
    try:
        p = settings_path(data_dir)
        p.parent.mkdir(parents=True, exist_ok=True)
        clean = {k: cfg.get(k, DEFAULTS[k]) for k in DEFAULTS}
        p.write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    except Exception:
        return False
