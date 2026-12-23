"""Qt styling helpers derived from the notch theme palettes (NotchPixel look).

The module keeps a single *active* runtime palette: :func:`set_active` derives
every surface/text/accent token from one of the six palettes in
``notch.settings.THEMES`` and updates the module-level ``NP_*`` constants in
place, so widget code referencing ``theme.NP_TEXT`` / ``theme.NP_CARD`` and
painted widgets always follow the theme selected in Settings or by an app rule.
"""
from __future__ import annotations

from ..settings import THEMES

FONT_FAMILY = '"Segoe UI Variable", "Segoe UI", "Tahoma", sans-serif'
MONO_FAMILY = '"Cascadia Mono", "Consolas", monospace'

# Active runtime palette (filled by set_active() at import time).
NP_BG = "#07080c"
NP_CARD = "#11131a"
NP_CARD_TOP = "#151821"
NP_ROW = "#1b1f2b"
NP_ROW_HOVER = "#242939"
NP_TILE = "#1f2433"
NP_BORDER = "#252a38"
NP_HAIRLINE = "#1a1e2a"
NP_TEXT = "#eef2ff"
NP_SUB = "#8b93a7"
NP_DIM = "#5f6678"
NP_ACCENT = "#7aa2f7"
NP_ON_ACCENT = "#0b0b0c"
NP_ACCENT_TEXT = "#9dbbfb"
NP_PILL_BG = "#10131c"
NP_PILL_BORDER = "#2e3548"
NP_INPUT = "#1c2030"
NP_INPUT_BORDER = "#2c3244"
NP_BLUE = "#0a84ff"
NP_PURPLE = "#7c5cff"
NP_IS_LIGHT = False

_ACTIVE: dict = {"name": "black", "tokens": {}}

_ROLE_NAMES = {
    "bg", "card", "card_top", "row", "row_hover", "tile", "border", "hairline",
    "text", "text_soft", "sub", "dim", "accent", "on_accent", "accent_text",
    "pill_bg", "pill_border", "input", "input_border", "line",
}

# Common neutral literals used across the older widget code, mapped to semantic
# roles so a theme switch recolours them too.
_NEUTRAL_ROLES = {
    "#ffffff": "text", "#f4f4f5": "text", "#f3f3f4": "text",
    "#f2f2f3": "text", "#e8e8ea": "text", "#e6e6ea": "text",
    "#dcdce0": "text_soft", "#d8d8dd": "text_soft", "#d6d6da": "text_soft",
    "#d0d0d6": "text_soft", "#d0d0d5": "text_soft", "#d0d0dc": "text_soft",
    "#c8c8ce": "text_soft", "#c8c8d2": "text_soft", "#c4c4ca": "text_soft",
    "#b8b8be": "sub", "#b8b8c4": "sub", "#b0b0b6": "sub", "#a8a8ae": "sub",
    "#a1a1aa": "sub", "#9b9ba1": "sub", "#8f8f96": "sub", "#8d8d93": "sub",
    "#8b8b90": "sub", "#8f8f95": "sub",
    "#7c7c84": "dim", "#77777d": "dim", "#6e6e75": "dim", "#55555e": "dim",
    "#4a4a52": "dim", "#3a3a3f": "border", "#34343a": "border",
    "#33333a": "border", "#2c2c30": "border", "#2b2b2f": "row_hover",
    "#2a2a2e": "border", "#2a2a2f": "border", "#26262a": "border",
    "#222225": "row_hover", "#202024": "row", "#1e1e20": "tile",
    "#1b1b1e": "row", "#1b1b1e": "row", "#1a1a1c": "row",
    "#19191c": "input", "#151517": "card", "#141416": "card",
    "#111113": "bg", "#0b0b0c": "bg",
    "rgba(255,255,255,0.12)": "tile", "rgba(255,255,255,0.10)": "tile",
    "rgba(255,255,255,0.085)": "tile", "rgba(255,255,255,0.075)": "tile",
    "rgba(255,255,255,0.06)": "row", "rgba(255,255,255,0.025)": "row",
    "rgba(255,255,255,0.22)": "border",
}

# Background literals that should become the accent fill (white circular buttons
# such as Play in the focus tile) and foreground literals that become the ink on
# top of an accent fill.
_ACCENT_BG_LITERALS = {"#ffffff", "#f4f4f5", "#f2f2f3", "#f3f3f4"}
_ON_ACCENT_LITERALS = {"#0b0b0c", "#111113"}


def _lum(hex_color: str) -> float:
    h = (hex_color or "#000000").lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    try:
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return 0.0
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0


def _derive(theme_name: str) -> dict:
    name = theme_name if theme_name in THEMES else "black"
    c = dict(THEMES[name])
    bg, panel, border = c["bg"], c["panel"], c["border"]
    text, sub, accent = c["text"], c["sub"], c["accent"]
    light = _lum(bg) > 0.62
    if light:
        card = panel
        card_top = _mix(panel, "#ffffff", 0.25)
        row = _mix(panel, text, 0.055)
        row_hover = _mix(panel, text, 0.10)
        tile = _mix(panel, text, 0.075)
        hairline = _mix(border, panel, 0.35)
        dim = _mix(sub, bg, 0.30)
        input_bg = _mix(panel, bg, 0.25)
        input_border = _mix(border, text, 0.08)
        pill_bg = panel
        pill_border = _mix(border, text, 0.12)
    else:
        card = panel
        card_top = _mix(panel, text, 0.035)
        row = _mix(panel, text, 0.085)
        row_hover = _mix(panel, text, 0.145)
        tile = _mix(panel, text, 0.11)
        hairline = _mix(panel, border, 0.55)
        dim = _mix(sub, bg, 0.38)
        input_bg = _mix(panel, text, 0.055)
        input_border = _mix(border, text, 0.07)
        pill_bg = _mix(bg, panel, 0.45)
        pill_border = _mix(border, text, 0.12)
    on_accent = contrast_color(accent)
    accent_text = accent if light else _mix(accent, text, 0.22)
    text_soft = _mix(text, sub, 0.18)
    tokens = {
        "bg": bg, "card": card, "card_top": card_top, "row": row,
        "row_hover": row_hover, "tile": tile, "border": border,
        "hairline": hairline, "text": text, "text_soft": text_soft,
        "sub": sub, "dim": dim, "accent": accent, "on_accent": on_accent,
        "accent_text": accent_text, "pill_bg": pill_bg,
        "pill_border": pill_border, "input": input_bg,
        "input_border": input_border, "line": border, "light": light,
        "panel": panel,
        "blue": "#0a84ff" if not light else accent,
        "purple": accent,
    }
    return tokens


def set_active(theme_name: str) -> str:
    """Switch the runtime palette used by ``NP_*`` and all painted widgets."""
    name = theme_name if theme_name in THEMES else "black"
    t = _derive(name)
    _ACTIVE["name"] = name
    _ACTIVE["tokens"] = t
    g = globals()
    mapping = {
        "NP_BG": t["bg"], "NP_CARD": t["card"], "NP_CARD_TOP": t["card_top"],
        "NP_ROW": t["row"], "NP_ROW_HOVER": t["row_hover"], "NP_TILE": t["tile"],
        "NP_BORDER": t["border"], "NP_HAIRLINE": t["hairline"],
        "NP_TEXT": t["text"], "NP_SUB": t["sub"], "NP_DIM": t["dim"],
        "NP_ACCENT": t["accent"], "NP_ON_ACCENT": t["on_accent"],
        "NP_ACCENT_TEXT": t["accent_text"], "NP_PILL_BG": t["pill_bg"],
        "NP_PILL_BORDER": t["pill_border"], "NP_INPUT": t["input"],
        "NP_INPUT_BORDER": t["input_border"], "NP_BLUE": t["blue"],
        "NP_PURPLE": t["purple"], "NP_IS_LIGHT": bool(t["light"]),
    }
    g.update(mapping)
    return name


def active_name() -> str:
    return str(_ACTIVE.get("name") or "black")


def active() -> dict:
    """Copy of the active derived palette tokens."""
    return dict(_ACTIVE.get("tokens") or _derive("black"))


def is_light() -> bool:
    return bool((_ACTIVE.get("tokens") or {}).get("light"))


def palette(theme_name: str) -> dict:
    return dict(THEMES.get(theme_name, THEMES["black"]))


def tone_spec(color: str | None) -> str:
    """Turn a colour argument into a semantic tone role when possible."""
    if not color:
        return "text"
    raw = str(color).strip()
    low = raw.lower()
    if low in _ROLE_NAMES:
        return low
    if low in _ON_ACCENT_LITERALS:
        return "on_accent"
    tokens = _ACTIVE.get("tokens") or {}
    for role in ("text", "sub", "dim", "accent", "accent_text", "on_accent",
                 "bg", "card", "row", "row_hover", "tile", "border",
                 "hairline", "pill_bg", "pill_border"):
        val = tokens.get(role)
        if val and str(val).lower() == low:
            return role
    if low in _NEUTRAL_ROLES:
        return _NEUTRAL_ROLES[low]
    return "lit:" + raw


def bg_tone_spec(color: str | None) -> str:
    """Tone role for a *background* colour (white means accent, not ink)."""
    if not color:
        return "tile"
    low = str(color).strip().lower()
    if low in _ACCENT_BG_LITERALS:
        return "accent"
    if low in _ON_ACCENT_LITERALS:
        return "on_accent"
    spec = tone_spec(color)
    if spec.startswith("lit:") and low == "rgba(255,255,255,0.75)":
        return "sub"
    return spec


def resolve(spec: str | None) -> str:
    """Resolve a tone role / literal into a concrete colour for the active theme."""
    if spec is None:
        return NP_TEXT
    s = str(spec).strip()
    if not s:
        return NP_TEXT
    low = s.lower()
    if low.startswith("lit:"):
        return s[4:]
    tokens = _ACTIVE.get("tokens") or {}
    if low in _ROLE_NAMES:
        if low == "line":
            low = "border"
        val = tokens.get(low)
        if val:
            return str(val)
        return NP_TEXT
    if low in _ON_ACCENT_LITERALS:
        return str(tokens.get("on_accent") or NP_ON_ACCENT)
    if low in _NEUTRAL_ROLES:
        return resolve(_NEUTRAL_ROLES[low])
    if low in _ACCENT_BG_LITERALS:
        return str(tokens.get("accent") or NP_ACCENT)
    return s


def color(spec: str | None) -> str:
    return resolve(spec)


def hover_bg(bg_spec: str) -> str:
    """Slightly brighter version of a button background tone."""
    base = resolve(bg_spec)
    if base.startswith("rgba"):
        return base
    return _mix(base, "#ffffff" if not _lum(base) > 0.6 else "#000000", 0.14)


def build_stylesheet(theme_name: str, opacity: float = 0.97,
                     radius: int | None = None, style: str = "notch") -> str:
    c = palette(theme_name)
    t = _derive(theme_name)
    bg, panel, border = c["bg"], c["panel"], c["border"]
    text, sub, accent = c["text"], c["sub"], c["accent"]
    light = t["light"]
    soft = _mix(panel, text, 0.06)
    softer = _mix(panel, text, 0.11)
    alpha = max(0.55, min(1.0, float(opacity or 0.97)))
    r = 22 if radius is None else max(0, int(radius))
    island_r = r + 8
    win_bg = t["bg"]
    card_bg = t["card"]
    row_bg = t["row"]
    row_hover = t["row_hover"]
    tile_bg = t["tile"]
    line = t["border"]
    hair = t["hairline"]
    np_text = t["text"]
    np_text_soft = t["text_soft"]
    np_sub = t["sub"]
    np_dim = t["dim"]
    on_accent = t["on_accent"]
    accent_text = t["accent_text"]
    overlay_soft = "rgba(255, 255, 255, 0.065)" if not light else "rgba(0, 0, 0, 0.045)"
    overlay_mid = "rgba(255, 255, 255, 0.085)" if not light else "rgba(0, 0, 0, 0.06)"
    overlay_hover = "rgba(255, 255, 255, 0.125)" if not light else "rgba(0, 0, 0, 0.09)"
    overlay_line = "rgba(255, 255, 255, 0.06)" if not light else "rgba(0, 0, 0, 0.07)"
    pbg = t["pill_bg"]
    return f"""
/* theme: {theme_name} | bg: {bg} | panel: {panel} | accent: {accent} */
* {{
    font-family: {FONT_FAMILY};
    font-size: 13px;
    color: {np_text};
    outline: none;
}}
QDialog, QWidget#dialogRoot {{
    background: {win_bg};
}}
QWidget#shell {{
    background: rgba({_rgb(bg)}, {alpha:.3f});
    border: 1px solid {border};
    border-radius: {r}px;
}}
QWidget#shell[island="true"] {{
    border-radius: {island_r}px;
}}
QWidget#popup, QWidget#taskbar {{
    background: rgba({_rgb(panel)}, 0.98);
    border: 1px solid {line};
    border-radius: 16px;
}}
QWidget#taskbar {{
    border-radius: 0px;
    border-left: 0px; border-right: 0px; border-bottom: 0px;
}}
QFrame#card {{
    background: {row_bg};
    border: 1px solid {line};
    border-radius: 14px;
}}
QFrame#cardAccent {{
    background: {softer};
    border: 1px solid {accent};
    border-radius: 14px;
}}
QLabel#section {{
    color: {np_sub};
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 1px;
}}
QLabel#muted {{ color: {np_sub}; }}
QLabel#title {{ font-size: 18px; font-weight: 700; }}
QLabel#big {{ font-size: 30px; font-weight: 700; }}
QLabel#mono {{ font-family: {MONO_FAMILY}; font-weight: 600; }}
/* --- NotchPixel island widgets --- */
QWidget#npBody, QWidget#npTab, QStackedWidget#npStack {{
    background: transparent;
}}
QLabel {{ background: transparent; }}
QFrame#npTile {{
    background: {overlay_soft};
    border: 0px;
    border-radius: 14px;
}}
QFrame#npNotif {{
    background: {overlay_mid};
    border: 0px;
    border-radius: 12px;
}}
QFrame#npNotif:hover {{ background: {overlay_hover}; }}
QPushButton#bare {{
    background: transparent;
    border: 0px;
    padding: 0px;
    color: {np_sub};
}}
QPushButton#bare:hover {{ background: {overlay_hover}; }}
QPushButton#bare:pressed {{ background: {overlay_hover}; }}
QPushButton#whitePill {{
    background: {accent};
    color: {on_accent};
    border: 0px;
    border-radius: 13px;
    padding: 4px 11px;
    font-size: 11px;
    font-weight: 600;
}}
QPushButton#whitePill:hover {{ background: {_mix(accent, "#ffffff", 0.14)}; color: {on_accent}; }}
QPushButton#darkPill {{
    background: {row_bg};
    color: {np_text};
    border: 0px;
    border-radius: 14px;
    padding: 4px 11px;
    font-size: 11px;
    font-weight: 600;
}}
QPushButton#darkPill:hover {{ background: {row_hover}; }}
QLineEdit#npInput {{
    background: {t['input']};
    border: 1px solid {t['input_border']};
    border-radius: 12px;
    padding: 4px 10px;
    color: {np_text};
}}
QLineEdit#npInput:focus {{ border-color: {_mix(t['input_border'], accent, 0.55)}; }}
QLineEdit#npSearch {{
    background: {t['input']};
    border: 1px solid {t['input_border']};
    border-radius: 10px;
    padding: 6px 10px 6px 30px;
    color: {np_text};
}}
QLineEdit#npSearch:focus {{ border-color: {_mix(t['input_border'], accent, 0.55)}; }}
QListWidget#npList {{
    background: transparent;
    border: 0px;
    outline: none;
}}
QListWidget#npList::item {{
    border-radius: 10px;
    padding: 6px 8px;
    color: {np_text_soft};
}}
QListWidget#npList::item:hover {{ background: {overlay_line}; }}
QListWidget#npList::item:selected {{
    background: {softer};
    color: {np_text};
}}
QWidget#settingsSide {{
    background: transparent;
}}
QListWidget#settingsList {{
    background: transparent;
    border: 0px;
    outline: none;
}}
QListWidget#settingsList::item {{
    border: 0px;
    padding: 0px;
    margin: 1px 0px;
    color: {np_sub};
}}
QListWidget#settingsList::item:selected {{
    background: transparent;
    color: {np_text};
}}
QWidget#previewCard {{
    border-radius: 18px;
    border: 1px solid {line};
}}
QFrame#npRow {{
    background: transparent;
    border: 0px;
}}
QFrame#npDivider {{
    background: {overlay_line};
    border: 0px;
    max-height: 1px;
}}
/* --- NotchPixel-style settings window --- */
QWidget#settingsRoot {{
    background: {win_bg};
    border: 1px solid {line};
    border-radius: 12px;
}}
QLabel#titleApp {{ font-size: 12px; font-weight: 600; color: {np_text}; }}
QLabel#titleVer {{ font-size: 10px; color: {np_dim}; }}
QLabel#npKicker {{
    color: {np_dim};
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 1.5px;
}}
QLabel#npPageTitle {{
    color: {np_text};
    font-size: 27px;
    font-weight: 700;
}}
QLabel#npSection {{
    color: {np_dim};
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 1px;
}}
QLabel#npRowTitle {{ font-size: 12.5px; font-weight: 600; color: {np_text}; }}
QLabel#npRowDesc {{ font-size: 10.5px; color: {np_sub}; }}
QLabel#npDim {{ font-size: 10px; color: {np_dim}; }}
QLabel#npMono {{ font-family: {MONO_FAMILY}; font-size: 10px; color: {np_sub}; }}
QPushButton {{
    background: {tile_bg};
    border: 1px solid {line};
    border-radius: 12px;
    padding: 6px 12px;
    font-weight: 600;
    color: {np_text};
}}
QPushButton:hover {{ background: {row_hover}; }}
QPushButton:pressed {{ background: {accent}; color: {on_accent}; }}
QPushButton:disabled {{ color: {np_dim}; background: {row_bg}; }}
QPushButton#primary {{
    background: {accent};
    color: {on_accent};
    border: 1px solid {accent};
    border-radius: 16px;
    padding: 5px 14px;
}}
QPushButton#primary:hover {{ background: {_mix(accent, "#ffffff", 0.12)}; color: {on_accent}; }}
QPushButton#soft {{
    background: {tile_bg};
    color: {np_text};
    border: 1px solid {line};
    border-radius: 16px;
    padding: 5px 14px;
}}
QPushButton#soft:hover {{ background: {row_hover}; }}
QPushButton#flat, QPushButton#barBtn {{
    background: transparent;
    border: 0px;
    padding: 4px 8px;
    color: {np_sub};
}}
QPushButton#flat:hover, QPushButton#barBtn:hover {{
    background: {row_bg};
    color: {np_text};
}}
QPushButton#tab {{
    background: transparent;
    border: 0px;
    border-radius: 9px;
    padding: 6px 10px;
    color: {np_sub};
    font-weight: 600;
}}
QPushButton#tab:hover {{ color: {np_text}; background: {soft}; }}
QPushButton#tab:checked {{
    color: {on_accent};
    background: {accent};
}}
QPushButton#danger {{
    background: transparent;
    border: 1px solid {line};
    color: #f87171;
}}
QPushButton#danger:hover {{ border-color: #f87171; background: rgba(248,113,113,0.12); }}
QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {row_bg};
    border: 1px solid {line};
    border-radius: 14px;
    padding: 6px 11px;
    selection-background-color: {accent};
    selection-color: {on_accent};
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QComboBox:focus {{
    border-color: {_mix(line, accent, 0.6)};
}}
QComboBox {{
    padding-right: 26px;
}}
QComboBox::drop-down {{ border: 0px; width: 24px; }}
QComboBox::down-arrow {{ image: none; width: 0px; height: 0px; }}
QComboBox QAbstractItemView {{
    background: {t['input']};
    border: 1px solid {line};
    border-radius: 8px;
    selection-background-color: {row_hover};
    selection-color: {np_text};
    outline: none;
}}
QListWidget {{
    background: transparent;
    border: 0px;
    outline: none;
}}
QListWidget::item {{
    border-radius: 8px;
    padding: 6px 8px;
}}
QListWidget::item:selected {{
    background: {softer};
    color: {np_text};
}}
QListWidget::item:hover {{ background: {soft}; }}
QScrollArea {{ background: transparent; border: 0px; }}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {_mix(line, np_text, 0.18)};
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{ height: 0px; }}
QSlider::groove:horizontal {{
    height: 4px;
    background: {_mix(line, np_text, 0.16)};
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {accent};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    width: 10px;
    height: 10px;
    margin: -4px 0;
    border-radius: 6px;
    background: {accent};
    border: 0px;
}}
QProgressBar {{
    background: {_mix(line, np_text, 0.16)};
    border: 0px;
    border-radius: 3px;
    height: 4px;
    text-align: center;
    font-size: 1px;
    color: transparent;
}}
QProgressBar::chunk {{
    background: {accent};
    border-radius: 3px;
}}
QCheckBox {{ spacing: 7px; color: {np_sub}; }}
QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 5px;
    border: 1px solid {line};
    background: {row_bg};
}}
QCheckBox::indicator:checked {{
    background: {accent};
    border-color: {accent};
}}
QToolTip {{
    background: {t['input']};
    color: {np_text};
    border: 1px solid {line};
    padding: 4px 7px;
}}
"""


def _rgb(hex_color: str) -> str:
    h = (hex_color or "#000000").lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    try:
        return f"{int(h[0:2], 16)}, {int(h[2:4], 16)}, {int(h[4:6], 16)}"
    except Exception:
        return "0, 0, 0"


def _mix(a: str, b: str, t: float) -> str:
    try:
        ra, ga, ba = (int(a.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        rb, gb, bb = (int(b.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        t = max(0.0, min(1.0, t))
        return "#{:02x}{:02x}{:02x}".format(
            int(round(ra + (rb - ra) * t)),
            int(round(ga + (gb - ga) * t)),
            int(round(ba + (bb - ba) * t)),
        )
    except Exception:
        return a


def mix(a: str, b: str, t: float) -> str:
    return _mix(a, b, t)


def rgba(hex_color: str, alpha: float) -> str:
    return f"rgba({_rgb(hex_color)}, {max(0.0, min(1.0, alpha)):.3f})"


def contrast_color(hex_color: str) -> str:
    """Return black or white, whichever reads better on ``hex_color``."""
    return "#0b0b0c" if _lum(hex_color) > 0.55 else "#ffffff"


def _apply_tone(widget) -> None:
    """Re-apply a stored label/button tone + font CSS on a widget."""
    spec = widget.property("npTone")
    if spec is None:
        return
    color_val = resolve(str(spec))
    extra = widget.property("npCssExtra") or ""
    px = widget.property("npFontPx")
    w = widget.property("npFontWeight")
    if px:
        css = (f"color: {color_val}; background: transparent;"
               f"font-size: {int(px)}px; font-weight: {int(w or 400)};")
        if extra:
            css += str(extra)
        try:
            widget.setStyleSheet(css)
        except Exception:
            pass
    elif extra:
        try:
            widget.setStyleSheet(str(extra).replace("$COLOR", color_val))
        except Exception:
            pass
    else:
        try:
            widget.setStyleSheet(f"color: {color_val};")
        except Exception:
            pass


def _apply_icon(widget) -> None:
    name = widget.property("npIconName")
    if not name:
        return
    size = int(widget.property("npIconSize") or 16)
    dpr = float(widget.property("npIconDpr") or 2.0)
    tone = widget.property("npIconTone")
    color_val = resolve(str(tone) if tone is not None else "text")
    try:
        from PyQt6.QtGui import QIcon, QPixmap
        from PyQt6.QtWidgets import QLabel, QAbstractButton
        if isinstance(widget, QLabel):
            pm = _icon_pixmap(str(name), size, color_val, dpr)
            widget.setPixmap(pm)
        elif isinstance(widget, QAbstractButton):
            widget.setIcon(QIcon(_icon_pixmap(str(name), size, color_val, dpr)))
    except Exception:
        pass


def _icon_pixmap(name: str, size: int, color: str, dpr: float):
    # Avoid a circular import at module load; np_widgets imports theme.
    from .np_widgets import icon_pixmap
    return icon_pixmap(name, size, color, dpr)


def _apply_button_bg(widget) -> None:
    bg = widget.property("npBgTone")
    if bg is None:
        return
    radius = int(widget.property("npRadius") or 10)
    hover = hover_bg(str(bg))
    try:
        widget.setStyleSheet(
            f"QPushButton#bare {{ background: {resolve(str(bg))}; border-radius: {radius}px; }}"
            f"QPushButton#bare:hover {{ background: {hover}; }}")
    except Exception:
        pass


def apply_to_tree(root) -> None:
    """Refresh tones, icons, inline styles and custom painting under ``root``."""
    if root is None:
        return
    try:
        from PyQt6.QtWidgets import QWidget
        widgets = [root] if isinstance(root, QWidget) else []
        if isinstance(root, QWidget):
            widgets.extend(root.findChildren(QWidget))
    except Exception:
        return
    for w in widgets:
        try:
            _apply_tone(w)
            _apply_icon(w)
            _apply_button_bg(w)
            hook = getattr(w, "refresh_theme", None)
            if callable(hook):
                hook()
            w.update()
        except Exception:
            pass
    try:
        viewport = root.viewport() if hasattr(root, "viewport") else None
        if viewport is not None:
            viewport.update()
    except Exception:
        pass


def label_tone(lbl, color: str | None, extra_css: str = "") -> None:
    """Attach semantic tone metadata to a label so theme switches recolour it."""
    spec = tone_spec(color)
    lbl.setProperty("npTone", spec)
    if extra_css:
        lbl.setProperty("npCssExtra", extra_css)
    _apply_tone(lbl)


set_active("black")


__all__ = ["palette", "build_stylesheet", "mix", "rgba", "contrast_color",
           "set_active", "active", "active_name", "is_light", "tone_spec",
           "bg_tone_spec", "resolve", "color", "apply_to_tree", "label_tone",
           "hover_bg",
           "FONT_FAMILY", "MONO_FAMILY",
           "NP_BG", "NP_CARD", "NP_CARD_TOP", "NP_ROW", "NP_ROW_HOVER",
           "NP_TILE", "NP_BORDER", "NP_HAIRLINE", "NP_TEXT", "NP_SUB",
           "NP_DIM", "NP_ACCENT", "NP_ON_ACCENT", "NP_ACCENT_TEXT",
           "NP_PILL_BG", "NP_PILL_BORDER", "NP_BLUE", "NP_PURPLE", "NP_IS_LIGHT"]
