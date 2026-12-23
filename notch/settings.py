"""Persistent settings for the notch shell (``data/notch_settings.json``)."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path

FILENAME = "notch_settings.json"

THEMES = {
    "black": {"bg": "#07080c", "panel": "#11131a", "border": "#252a38", "text": "#eef2ff", "sub": "#8b93a7", "accent": "#7aa2f7"},
    "glass": {"bg": "#0d1117", "panel": "#151b27", "border": "#33405c", "text": "#f1f5ff", "sub": "#9aa7c2", "accent": "#7dd3fc"},
    "graphite": {"bg": "#17181c", "panel": "#22242b", "border": "#3a3d47", "text": "#f4f4f5", "sub": "#a1a1aa", "accent": "#a78bfa"},
    "ocean": {"bg": "#071a24", "panel": "#0e2a38", "border": "#1d4d63", "text": "#e6f7ff", "sub": "#8fc7dd", "accent": "#38bdf8"},
    "rose": {"bg": "#210d17", "panel": "#331422", "border": "#5b2540", "text": "#fff1f5", "sub": "#d7a1b5", "accent": "#fb7185"},
    "sand": {"bg": "#f3eadc", "panel": "#fffaf1", "border": "#dccdb8", "text": "#2b241c", "sub": "#7c6a55", "accent": "#c2410c"},
}

DEFAULT_SITES = [
    {"name": "YT Music", "url": "https://music.youtube.com"},
    {"name": "YouTube", "url": "https://www.youtube.com"},
    {"name": "Spotify", "url": "https://open.spotify.com"},
    {"name": "Rakez", "url": "rakez://dashboard"},
]

DEFAULTS = {
    "language": "en",
    "theme": "black",
    "style": "notch",              # notch | island
    "notch_width": 520,
    "collapsed_height": 50,
    "expanded_width": 678,
    "expanded_height": 300,
    "radius": 24,
    "opacity": 0.97,
    "hidden_until_hover": True,
    "open_delay_ms": 120,
    "always_on_top": True,
    "show_in_fullscreen": True,    # slim FPS/CPU strip instead of hiding
    "game_mode": "strip",          # strip | hide
    "ticker_enabled": True,
    "notifications_enabled": True,
    "lyrics_enabled": False,
    "weather_city": "",
    "weather_lat": "",
    "weather_lon": "",
    "hotkeys_enabled": True,
    "hotkey_mic_mute": "Ctrl+Alt+M",
    "hotkey_color_picker": "Ctrl+Alt+C",
    "hotkey_quick_add": "Ctrl+Alt+Q",
    "hotkey_toggle_notch": "Ctrl+Alt+Space",
    "hotkey_clipboard": "Ctrl+Alt+V",
    "hotkey_island": "Ctrl+Alt+N",
    "hotkey_media": "Ctrl+Alt+P",
    "hotkey_timer": "Ctrl+Alt+T",
    "hotkey_hide": "Ctrl+Alt+H",
    "hotkey_obs_record": "Ctrl+Alt+R",
    "hotkey_obs_stream": "",
    "hotkey_audio_output": "Ctrl+Alt+O",
    "hotkey_power_mode": "",
    "favorite_apps": ["", "", "", "", "", ""],
    "shelf_files": [],
    "incoming_dir": "",
    "screenshot_dir": "",
    "recording_dir": "",
    "render_dir": "",
    "obs_host": "127.0.0.1",
    "obs_port": 4455,
    "obs_password": "",
    "chat_platform": "twitch",
    "chat_target": "",
    "deck_port": 8772,
    "deck_mode": "desktop",        # desktop | games | slides | movies
    "shelf_port": 8771,
    "api_port": 8773,
    "taskbar_enabled": False,
    "hide_windows_taskbar": False,
    "taskbar_show_music": True,
    "taskbar_show_timer": True,
    "taskbar_style": "notch",      # notch | island
    "taskbar_position": "bottom",  # bottom | left | right
    "taskbar_every_screen": False,
    "taskbar_apps_mode": "windows",  # own | windows | all
    "app_rules": [],               # [{"exe": "game.exe", "theme": "ocean", "hidden": false}]
    "night_light": False,
    "mic_muted": False,
    "recording_fps": 30,
    "focus_min": 25,
    "short_break_min": 5,
    "long_break_min": 15,
    "long_break_every": 4,
    # --- Rakez embedded tab / resting pill task & timer display -----------
    "resting_show_focus": True,
    "resting_show_task": True,
    "resting_rotate_seconds": 6,
    "x_offset": 0,
    "auto_check_updates": False,
    # --- NotchPixel-style settings pages -----------------------------------
    "last_tab": "music",
    "open_tab": "last",            # last | music
    "run_at_startup": False,
    "slim_under_maximized": True,
    "software_render": False,
    "text_size": "system",         # system | 100 | 110 | 125 | 150
    "higher_contrast": False,
    "reduce_motion": False,
    "top_gap": 6,
    "resting_show": "nothing",     # nothing | media | clock
    "pet": "none",                 # none | cat | dog | bunny
    "position": "center",          # left | center | right
    "edge_margin": 24,
    "side_height": 50,
    "mirror_notifications": True,
    "notification_seconds": 5,
    "notifications_tab_enabled": True,
    "clock_times": False,
    "files_tab_enabled": True,
    "clipboard_tab_enabled": True,
    "snippets": [],
    "show_widgets_timer": True,
    "show_widgets_weather": True,
    "show_widgets_stats": True,
    "desktop_day_clock": False,
    "day_clock_size": 100,
    "day_clock_style": "classic",  # classic | big | stacked | outline | mono
    "day_clock_color": "#ffffff",
    "live_wallpaper": False,
    "wallpaper_video": "",
    "wallpaper_screen2_video": "",
    "wallpaper_color": "#0b0b0c",
    "call_timer": True,
    "mic_hud": True,
    "call_tab_enabled": True,
    "meeting_clock": True,
    "hide_from_capture": False,
    "glass_in_capture": False,
    "obs_connect": False,
    "obs_use_native": True,
    "gaming_hide_fullscreen": False,
    "gamer_overlay": False,
    "overlay_everywhere": False,
    "overlay_every_fullscreen": False,
    "fps_counter": False,
    "overlay_fps": True,
    "overlay_frametime": False,
    "overlay_cpu": True,
    "overlay_gpu": True,
    "overlay_ram": True,
    "overlay_network": True,
    "overlay_upload": False,
    "overlay_clock": False,
    "overlay_bars": True,
    "game_strip_bg": True,
    "ai_agents": False,
    "ai_notify_done": False,
    "ai_connect_claude": False,
    "ai_connect_codex": False,
    "ai_connect_antigravity": False,
    "night_light_warning": True,
    "media_info_on_drop": True,
    "notify_endpoint": True,
    "web_sites": copy.deepcopy(DEFAULT_SITES),
    "focus_assist": False,
    "weather_units": "c",
}

_INT_RANGES = {
    "notch_width": (260, 1400),
    "collapsed_height": (44, 120),
    "expanded_width": (620, 1800),
    "expanded_height": (180, 1100),
    "radius": (0, 60),
    "open_delay_ms": (0, 3000),
    "obs_port": (1, 65535),
    "deck_port": (1024, 65535),
    "shelf_port": (1024, 65535),
    "api_port": (1024, 65535),
    "recording_fps": (5, 60),
    "focus_min": (1, 180),
    "short_break_min": (1, 60),
    "long_break_min": (1, 120),
    "long_break_every": (1, 12),
    "x_offset": (-2000, 2000),
    "top_gap": (0, 24),
    "edge_margin": (0, 80),
    "side_height": (20, 80),
    "notification_seconds": (2, 15),
    "day_clock_size": (50, 150),
    "resting_rotate_seconds": (2, 60),
}

_ENUMS = {
    "open_tab": ("last", "music"),
    "text_size": ("system", "100", "110", "125", "150"),
    "resting_show": ("nothing", "media", "clock"),
    "pet": ("none", "cat", "dog", "bunny"),
    "position": ("left", "center", "right"),
    "taskbar_style": ("notch", "island"),
    "taskbar_position": ("bottom", "left", "right"),
    "taskbar_apps_mode": ("own", "windows", "all"),
    "day_clock_style": ("classic", "big", "stacked", "outline", "mono"),
    "weather_units": ("c", "f"),
}


def settings_path(data_dir: str | Path) -> Path:
    return Path(data_dir) / FILENAME


def _coerce(default, value):
    if isinstance(default, bool):
        if isinstance(value, str):
            return value.strip().lower() in ("1", "true", "yes", "on")
        return bool(value)
    if isinstance(default, int) and not isinstance(default, bool):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default
    if isinstance(default, float):
        try:
            return float(value)
        except (TypeError, ValueError):
            return default
    if isinstance(default, str):
        return value if isinstance(value, str) else default
    if isinstance(default, list):
        return value if isinstance(value, list) else copy.deepcopy(default)
    return value


def normalize_settings(raw: dict | None) -> dict:
    out = copy.deepcopy(DEFAULTS)
    if not isinstance(raw, dict):
        return out
    for key, default in DEFAULTS.items():
        if key not in raw:
            continue
        value = _coerce(default, raw[key])
        if key in _INT_RANGES:
            lo, hi = _INT_RANGES[key]
            value = max(lo, min(hi, value))
        out[key] = value
    if out["theme"] not in THEMES:
        out["theme"] = DEFAULTS["theme"]
    if out["style"] not in ("notch", "island"):
        out["style"] = "notch"
    if out["game_mode"] not in ("strip", "hide"):
        out["game_mode"] = "strip"
    if out["language"] not in ("en", "ar"):
        out["language"] = "en"
    if out["deck_mode"] not in ("desktop", "games", "slides", "movies"):
        out["deck_mode"] = "desktop"
    for key, allowed in _ENUMS.items():
        if out.get(key) not in allowed:
            out[key] = DEFAULTS[key]
    out["opacity"] = max(0.55, min(1.0, float(out["opacity"])))
    # favourites always six slots
    favs = list(out.get("favorite_apps") or [])
    favs = [str(x) if isinstance(x, str) else "" for x in favs][:6]
    while len(favs) < 6:
        favs.append("")
    out["favorite_apps"] = favs
    # shelf files: unique non-empty strings
    shelf = []
    for item in out.get("shelf_files") or []:
        if isinstance(item, str) and item and item not in shelf:
            shelf.append(item)
    out["shelf_files"] = shelf
    # per-app rules: keep only well-formed dictionaries
    rules = []
    for item in out.get("app_rules") or []:
        if isinstance(item, dict) and isinstance(item.get("exe"), str) and item["exe"].strip():
            rule = {"exe": item["exe"].strip().lower()}
            if item.get("theme") in THEMES:
                rule["theme"] = item["theme"]
            if "hidden" in item:
                rule["hidden"] = bool(item["hidden"])
            rules.append(rule)
    out["app_rules"] = rules
    # web sites: list of {name, url}
    sites = []
    for item in out.get("web_sites") or []:
        if isinstance(item, dict) and str(item.get("url") or "").strip():
            sites.append({"name": str(item.get("name") or item.get("url")).strip()[:28],
                          "url": str(item.get("url")).strip()})
    out["web_sites"] = sites[:8]
    snippets = []
    for item in out.get("snippets") or []:
        if isinstance(item, str) and item.strip():
            snippets.append(item)
    out["snippets"] = snippets[:20]
    return out


def load_settings(data_dir: str | Path) -> dict:
    path = settings_path(data_dir)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        raw = None
    return normalize_settings(raw)


def save_settings(data_dir: str | Path, cfg: dict) -> bool:
    path = settings_path(data_dir)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        clean = normalize_settings(cfg)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)
        return True
    except Exception:
        return False


def parse_app_rules(text: str) -> list[dict]:
    """Parse ``exe=theme`` lines (an optional ``!`` prefix hides the notch)."""
    rules = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        exe, value = line.split("=", 1)
        exe = exe.strip().lower()
        value = value.strip()
        if not exe:
            continue
        hidden = value.startswith("!")
        theme = value[1:].strip() if hidden else value
        rule = {"exe": exe, "hidden": hidden}
        if theme in THEMES:
            rule["theme"] = theme
        rules.append(rule)
    return rules


def format_app_rules(rules: list[dict]) -> str:
    lines = []
    for rule in rules or []:
        exe = rule.get("exe", "")
        theme = rule.get("theme", "")
        hidden = rule.get("hidden", False)
        if hidden:
            lines.append(f"{exe}=!{theme}")
        else:
            lines.append(f"{exe}={theme}")
    return "\n".join(lines)
