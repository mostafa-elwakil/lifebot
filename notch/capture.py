"""Screen recording and render-folder progress monitoring."""
from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

from .shelf import human_size


class RenderWatcher:
    """Watch a render/export folder and report the newest file's progress."""

    def __init__(self, folder: str | Path = ""):
        self.folder = Path(folder) if folder else None
        self._path: Path | None = None
        self._size = 0
        self._last_growth = 0.0
        self._started = 0.0
        self._done_announced = False

    def set_folder(self, folder: str | Path):
        self.folder = Path(folder) if folder else None
        self.reset()

    def reset(self):
        self._path = None
        self._size = 0
        self._last_growth = 0.0
        self._started = 0.0
        self._done_announced = False

    def _newest(self) -> Path | None:
        if not self.folder or not self.folder.exists():
            return None
        best = None
        best_mtime = 0.0
        try:
            for child in self.folder.iterdir():
                if not child.is_file():
                    continue
                if child.suffix.lower() in (".tmp", ".part", ".crdownload"):
                    continue
                mtime = child.stat().st_mtime
                if mtime > best_mtime:
                    best, best_mtime = child, mtime
        except OSError:
            return None
        return best

    def poll(self, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        newest = self._newest()
        if newest is None:
            return {"active": False, "done": False, "name": "", "size": 0,
                    "size_label": "", "speed": 0.0, "elapsed": 0.0}
        try:
            size = newest.stat().st_size
        except OSError:
            size = 0
        if self._path != newest:
            self._path = newest
            self._size = size
            self._last_growth = now
            self._started = now
            self._done_announced = False
            return {"active": size > 0, "done": False, "name": newest.name,
                    "size": size, "size_label": human_size(size), "speed": 0.0,
                    "elapsed": 0.0}
        grew = size != self._size
        if grew:
            self._size = size
            self._last_growth = now
            self._done_announced = False
        active = grew or (now - self._last_growth < 2.5 and size > 0)
        done = False
        if not active and size > 0 and not self._done_announced:
            done = True
            self._done_announced = True
        elapsed = max(0.0, now - self._started)
        speed = size / elapsed if elapsed > 0 else 0.0
        return {
            "active": active,
            "done": done,
            "name": newest.name,
            "size": size,
            "size_label": human_size(size),
            "speed": speed,
            "speed_label": f"{human_size(speed)}/s",
            "elapsed": elapsed,
        }


class ScreenRecorder:
    """Thin ffmpeg wrapper for desktop recording (when ffmpeg is installed)."""

    def __init__(self, fps: int = 30):
        self.fps = max(5, min(60, int(fps or 30)))
        self.proc: subprocess.Popen | None = None
        self.output: Path | None = None
        self.started_at = 0.0

    @staticmethod
    def ffmpeg_path() -> str | None:
        return shutil.which("ffmpeg")

    @property
    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    @property
    def elapsed(self) -> float:
        return max(0.0, time.time() - self.started_at) if self.started_at else 0.0

    def start(self, output_path: str | Path) -> bool:
        if self.running:
            return False
        exe = self.ffmpeg_path()
        if not exe:
            return False
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            source = ["-f", "gdigrab", "-framerate", str(self.fps), "-i", "desktop"]
        else:
            source = ["-f", "x11grab", "-framerate", str(self.fps),
                      "-i", os.getenv("DISPLAY", ":0.0")]
        args = [
            exe, "-y", *source,
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(output),
        ]
        flags = 0x08000000 if os.name == "nt" else 0
        try:
            self.proc = subprocess.Popen(
                args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, creationflags=flags)
        except Exception:
            self.proc = None
            return False
        self.output = output
        self.started_at = time.time()
        return True

    def stop(self, timeout: float = 4.0) -> Path | None:
        proc = self.proc
        output = self.output
        if proc is None:
            return None
        try:
            if proc.poll() is None and proc.stdin is not None:
                try:
                    proc.stdin.write(b"q\n")
                    proc.stdin.flush()
                except Exception:
                    pass
                try:
                    proc.wait(timeout=timeout)
                except Exception:
                    proc.terminate()
                    try:
                        proc.wait(timeout=2)
                    except Exception:
                        proc.kill()
        finally:
            self.proc = None
            self.started_at = 0.0
        if output is not None and output.exists() and output.stat().st_size > 0:
            return output
        return None


__all__ = ["RenderWatcher", "ScreenRecorder"]
