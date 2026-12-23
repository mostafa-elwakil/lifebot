"""Rakez Notch CLI: live tiles, notifications, reminders, status and launch.

Standalone usage::

    python -m notch.cli status
    python -m notch.cli tile build "Build" "all green" --seconds 120
    python -m notch.cli notify "Render done" "video.mp4"
    python -m notch.cli remind "Stand up" --minutes 30
    python -m notch.cli run --expanded --tab rakez

The same commands are also mounted under ``python -m cli.app notch ...``.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    import typer
except Exception:  # pragma: no cover - typer is a core dependency
    typer = None

from . import APP_NAME, __version__, i18n, live, paths, reminders
from . import settings as settings_mod

if typer is not None:
    notch_app = typer.Typer(help="Rakez Notch commands (tiles, notifications, reminders, API)")
else:  # pragma: no cover
    notch_app = None


def _data_dir(data_dir: str | None = None) -> Path:
    return paths.ensure_data_dir(data_dir)


def _api_url(data_dir: Path) -> str:
    cfg = settings_mod.load_settings(data_dir)
    return f"http://127.0.0.1:{int(cfg.get('api_port', 8773))}"


def _parse_at(value: str) -> float | None:
    value = (value or "").strip()
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%H:%M", "%Y-%m-%dT%H:%M"):
        try:
            dt = datetime.strptime(value, fmt)
        except ValueError:
            continue
        now = datetime.now()
        if fmt == "%H:%M":
            dt = now.replace(hour=dt.hour, minute=dt.minute, second=0, microsecond=0)
            if dt < now:
                dt = dt.replace(day=dt.day)  # today; if past, user can use --minutes
        return dt.timestamp()
    try:
        return float(value)
    except ValueError:
        return None


if notch_app is not None:

    @notch_app.command("status")
    def status(data_dir: str = typer.Option(None, "--data-dir", help="Override the data folder")):
        """Show a quick summary of notch state."""
        root = _data_dir(data_dir)
        cfg = settings_mod.load_settings(root)
        tiles = live.active_tiles(root)
        notifs = live.read_notifications(root)
        rems = [r for r in reminders.load_reminders(root) if not r.get("done")]
        payload = {
            "app": APP_NAME,
            "version": __version__,
            "data_dir": str(root),
            "theme": cfg.get("theme"),
            "style": cfg.get("style"),
            "language": cfg.get("language"),
            "api": _api_url(root),
            "shelf_port": cfg.get("shelf_port"),
            "deck_port": cfg.get("deck_port"),
            "active_tiles": len(tiles),
            "notifications": len(notifs),
            "pending_reminders": len(rems),
        }
        typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))

    @notch_app.command("tile")
    def tile(
        tile_id: str = typer.Argument(..., help="Tile id (updates the same tile)"),
        title: str = typer.Argument(..., help="Tile title"),
        text: str = typer.Argument("", help="Tile body text"),
        color: str = typer.Option("#7aa2f7", "--color"),
        seconds: int = typer.Option(3600, "--seconds", help="Lifetime in seconds"),
        data_dir: str = typer.Option(None, "--data-dir"),
    ):
        """Publish or update a live tile."""
        root = _data_dir(data_dir)
        entry = live.publish_tile(root, tile_id, title, text, color=color, seconds=seconds)
        typer.echo(f"Tile '{entry['id']}' published for {entry['seconds']}s")

    @notch_app.command("clear-tiles")
    def clear_tiles(
        tile_id: str = typer.Argument("", help="Optional tile id; omit to clear all"),
        data_dir: str = typer.Option(None, "--data-dir"),
    ):
        """Remove one or all live tiles."""
        removed = live.clear_tile(_data_dir(data_dir), tile_id or None)
        typer.echo(f"Removed {removed} tile(s)")

    @notch_app.command("notify")
    def notify(
        title: str = typer.Argument(...),
        body: str = typer.Argument(""),
        kind: str = typer.Option("info", "--kind", help="info, success, warning, error"),
        source: str = typer.Option("cli", "--source"),
        data_dir: str = typer.Option(None, "--data-dir"),
    ):
        """Add a notification to the notch notification centre."""
        entry = live.add_notification(_data_dir(data_dir), title, body, kind=kind, source=source)
        typer.echo(f"Notification {entry['id']} added")

    @notch_app.command("ticker")
    def ticker(
        text: str = typer.Argument(...),
        seconds: int = typer.Option(10, "--seconds"),
        data_dir: str = typer.Option(None, "--data-dir"),
    ):
        """Show a one-line status message in the notch bar."""
        from core.ticker import publish_ticker
        root = _data_dir(data_dir)
        publish_ticker(root, text, seconds=seconds, source="cli")
        typer.echo(f"Ticker set for {seconds}s")

    @notch_app.command("remind")
    def remind(
        text: str = typer.Argument(...),
        minutes: int = typer.Option(10, "--minutes", "-m", help="Minutes from now"),
        at: str = typer.Option("", "--at", help="Absolute time HH:MM or YYYY-MM-DD HH:MM"),
        repeat: str = typer.Option("once", "--repeat", help="once, daily, weekdays, weekly"),
        data_dir: str = typer.Option(None, "--data-dir"),
    ):
        """Create a reminder shown in the notch and notification centre."""
        root = _data_dir(data_dir)
        when = _parse_at(at)
        entry = reminders.add_reminder(
            root, text, when=when, repeat=repeat,
            minutes_from_now=None if when is not None else minutes)
        typer.echo(f"Reminder {entry['id']} at {reminders.format_reminder_time(entry)}")

    @notch_app.command("reminders")
    def list_reminders(data_dir: str = typer.Option(None, "--data-dir")):
        """List pending reminders."""
        items = [r for r in reminders.load_reminders(_data_dir(data_dir)) if not r.get("done")]
        if not items:
            typer.echo("No pending reminders")
            return
        for item in items:
            typer.echo(f"{item['id']}  {reminders.format_reminder_time(item)}  "
                       f"[{item.get('repeat', 'once')}]  {item.get('text', '')}")

    @notch_app.command("run")
    def run(
        expanded: bool = typer.Option(False, "--expanded", help="Open expanded at startup"),
        tab: str = typer.Option("home", "--tab", help="Startup tab"),
        api: bool = typer.Option(False, "--api", help="Start the local API server"),
        data_dir: str = typer.Option(None, "--data-dir"),
    ):
        """Launch the Rakez Notch desktop app."""
        script = paths.resource_path("run_rakez_notch.py")
        if not script.exists():
            script = Path(__file__).resolve().parent.parent / "run_rakez_notch.py"
        args = [sys.executable, str(script)]
        if expanded:
            args.append("--expanded")
        if tab and tab != "home":
            args += ["--tab", tab]
        if api:
            args.append("--api")
        if data_dir:
            args += ["--data-dir", data_dir]
        subprocess.Popen(args)
        typer.echo("Rakez Notch launched")


def main(argv=None) -> int:
    """Standalone entry point (``python -m notch.cli ...``)."""
    if notch_app is None:
        print("typer is required for the notch CLI")
        return 1
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        args = ["--help"]
    try:
        notch_app(args, standalone_mode=True)
    except SystemExit as exc:
        return int(exc.code or 0)
    return 0


__all__ = ["notch_app", "main"]
