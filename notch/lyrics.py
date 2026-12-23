"""LRCLIB lyrics lookup and LRC parsing."""
from __future__ import annotations

import re
from dataclasses import dataclass

LRCLIB_URL = "https://lrclib.net/api/get"
LRCLIB_SEARCH_URL = "https://lrclib.net/api/search"
_TIME_RE = re.compile(r"\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]")


@dataclass
class LyricLine:
    time: float
    text: str


def parse_lrc(text: str) -> list[LyricLine]:
    lines: list[LyricLine] = []
    for raw in (text or "").splitlines():
        matches = list(_TIME_RE.finditer(raw))
        if not matches:
            continue
        lyric = _TIME_RE.sub("", raw).strip()
        if not lyric:
            continue
        for match in matches:
            minutes = int(match.group(1))
            seconds = int(match.group(2))
            frac = match.group(3) or "0"
            frac_val = int(frac) / (10 ** len(frac))
            lines.append(LyricLine(minutes * 60 + seconds + frac_val, lyric))
    lines.sort(key=lambda line: line.time)
    return lines


def current_line_index(lines: list[LyricLine], position: float) -> int:
    if not lines:
        return -1
    pos = max(0.0, float(position))
    idx = -1
    for i, line in enumerate(lines):
        if line.time <= pos + 0.15:
            idx = i
        else:
            break
    return idx


def _clean(value) -> str:
    return value.strip() if isinstance(value, str) else ""


def fetch_lyrics(title: str, artist: str = "", album: str = "",
                 duration: float | None = None, timeout: float = 6.0) -> dict:
    """Return ``{"ok": bool, "synced": str, "plain": str, "lines": [...]}``."""
    title = _clean(title)
    if not title:
        return {"ok": False, "synced": "", "plain": "", "lines": [], "error": "no title"}
    try:
        import requests
    except Exception:
        return {"ok": False, "synced": "", "plain": "", "lines": [], "error": "requests missing"}

    params = {"track_name": title, "artist_name": _clean(artist)}
    if _clean(album):
        params["album_name"] = _clean(album)
    if duration and duration > 0:
        params["duration"] = int(round(duration))
    try:
        res = requests.get(LRCLIB_URL, params=params, timeout=timeout,
                           headers={"User-Agent": "RakezNotch/0.1"})
        if res.status_code != 200:
            # Try the broader search endpoint and pick the closest match.
            res2 = requests.get(LRCLIB_SEARCH_URL, params={"q": f"{title} {artist}".strip()},
                                timeout=timeout, headers={"User-Agent": "RakezNotch/0.1"})
            if res2.status_code != 200:
                return {"ok": False, "synced": "", "plain": "", "lines": [], "error": f"http {res.status_code}"}
            results = res2.json()
            if not isinstance(results, list) or not results:
                return {"ok": False, "synced": "", "plain": "", "lines": [], "error": "not found"}
            data = results[0]
        else:
            data = res.json()
    except Exception as exc:
        return {"ok": False, "synced": "", "plain": "", "lines": [], "error": str(exc)}

    synced = _clean(data.get("syncedLyrics"))
    plain = _clean(data.get("plainLyrics"))
    lines = parse_lrc(synced)
    return {
        "ok": bool(synced or plain),
        "synced": synced,
        "plain": plain,
        "lines": [{"time": line.time, "text": line.text} for line in lines],
        "title": _clean(data.get("trackName")) or title,
        "artist": _clean(data.get("artistName")) or _clean(artist),
    }
