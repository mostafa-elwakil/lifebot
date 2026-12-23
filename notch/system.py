"""Windows system helpers for the notch shell.

Everything is best-effort and degrades gracefully on non-Windows platforms or
when an optional API is unavailable, so the app stays testable offscreen.
"""
from __future__ import annotations

import asyncio
import ctypes
import os
import shutil
import subprocess
import sys
import threading
import time
import winreg
from ctypes import wintypes
from pathlib import Path

IS_WINDOWS = os.name == "nt"

try:
    import psutil
except Exception:  # pragma: no cover - optional
    psutil = None

# Prime CPU counters so the first reading is meaningful.
try:
    if psutil is not None:
        psutil.cpu_percent(interval=None)
except Exception:
    pass


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _run(args, timeout=3.0):
    try:
        flags = 0x08000000 if IS_WINDOWS else 0
        return subprocess.run(
            args, capture_output=True, text=True, timeout=timeout,
            creationflags=flags, check=False)
    except Exception:
        return None


def _powershell(script: str, timeout: float = 6.0) -> str:
    if not IS_WINDOWS:
        return ""
    res = _run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=timeout)
    return (res.stdout or "").strip() if res else ""


# ---------------------------------------------------------------------------
# CPU / RAM / GPU / battery
# ---------------------------------------------------------------------------
_gpu_name_cache: str | None = None
_gpu_last_query = 0.0
_gpu_last_value: float | None = None
_cpu_fallback_last = None


def _fallback_cpu_percent() -> float:
    global _cpu_fallback_last
    if not IS_WINDOWS:
        return 0.0
    try:
        class FILETIME(ctypes.Structure):
            _fields_ = [("lo", wintypes.DWORD), ("hi", wintypes.DWORD)]

        idle, kernel, user = FILETIME(), FILETIME(), FILETIME()
        ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user))

        def val(ft):
            return (ft.hi << 32) | ft.lo

        now = (val(idle), val(kernel), val(user))
        if _cpu_fallback_last is None:
            _cpu_fallback_last = now
            return 0.0
        idle_d = now[0] - _cpu_fallback_last[0]
        total_d = (now[1] - _cpu_fallback_last[1]) + (now[2] - _cpu_fallback_last[2])
        _cpu_fallback_last = now
        return max(0.0, min(100.0, (1.0 - idle_d / total_d) * 100.0)) if total_d else 0.0
    except Exception:
        return 0.0


def _gpu_usage() -> tuple[float | None, str]:
    global _gpu_name_cache, _gpu_last_query, _gpu_last_value
    now = time.time()
    if now - _gpu_last_query < 1.5:
        return _gpu_last_value, _gpu_name_cache or "GPU"
    _gpu_last_query = now
    if IS_WINDOWS and shutil.which("nvidia-smi"):
        res = _run([
            "nvidia-smi",
            "--query-gpu=utilization.gpu,name",
            "--format=csv,noheader,nounits",
        ], timeout=1.5)
        if res and res.returncode == 0 and res.stdout.strip():
            line = res.stdout.strip().splitlines()[0]
            parts = [p.strip() for p in line.split(",")]
            try:
                _gpu_last_value = float(parts[0])
            except Exception:
                _gpu_last_value = None
            if len(parts) > 1:
                _gpu_name_cache = parts[1]
            return _gpu_last_value, _gpu_name_cache or "GPU"
    if _gpu_name_cache is None and IS_WINDOWS:
        # Querying the adapter name is cheap and cached forever.
        out = _powershell("(Get-CimInstance Win32_VideoController | Select-Object -First 1).Name", timeout=4)
        _gpu_name_cache = out.strip() or "GPU"
    return _gpu_last_value, _gpu_name_cache or "GPU"


def battery_status() -> dict:
    pct = None
    plugged = None
    if psutil is not None:
        try:
            bat = psutil.sensors_battery()
            if bat is not None:
                pct = float(bat.percent)
                plugged = bool(bat.power_plugged)
        except Exception:
            pass
    if pct is None and IS_WINDOWS:
        try:
            class SYSTEM_POWER_STATUS(ctypes.Structure):
                _fields_ = [
                    ("ACLineStatus", wintypes.BYTE),
                    ("BatteryFlag", wintypes.BYTE),
                    ("BatteryLifePercent", wintypes.BYTE),
                    ("SystemStatusFlag", wintypes.BYTE),
                    ("BatteryLifeTime", wintypes.DWORD),
                    ("BatteryFullLifeTime", wintypes.DWORD),
                ]

            st = SYSTEM_POWER_STATUS()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)):
                if st.BatteryLifePercent != 255:
                    pct = float(st.BatteryLifePercent)
                plugged = st.ACLineStatus == 1
        except Exception:
            pass
    return {"percent": pct, "plugged": plugged}


def system_stats() -> dict:
    cpu = None
    ram_pct = None
    ram_used = ram_total = None
    if psutil is not None:
        try:
            cpu = float(psutil.cpu_percent(interval=None))
            vm = psutil.virtual_memory()
            ram_pct = float(vm.percent)
            ram_used = vm.used / (1024 ** 3)
            ram_total = vm.total / (1024 ** 3)
        except Exception:
            pass
    if cpu is None:
        cpu = _fallback_cpu_percent()
    if ram_pct is None and IS_WINDOWS:
        try:
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", wintypes.DWORD),
                    ("dwMemoryLoad", wintypes.DWORD),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            ms = MEMORYSTATUSEX()
            ms.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
            ram_pct = float(ms.dwMemoryLoad)
            ram_total = ms.ullTotalPhys / (1024 ** 3)
            ram_used = (ms.ullTotalPhys - ms.ullAvailPhys) / (1024 ** 3)
        except Exception:
            pass
    gpu, gpu_name = _gpu_usage()
    bat = battery_status()
    return {
        "cpu": cpu or 0.0,
        "ram": ram_pct or 0.0,
        "ram_used_gb": ram_used or 0.0,
        "ram_total_gb": ram_total or 0.0,
        "gpu": gpu,
        "gpu_name": gpu_name,
        "battery": bat.get("percent"),
        "plugged": bat.get("plugged"),
        "fps": None,  # filled by the frame monitor when available
    }


# ---------------------------------------------------------------------------
# Foreground window / fullscreen detection
# ---------------------------------------------------------------------------
def foreground_info() -> dict:
    info = {"hwnd": 0, "title": "", "exe": "", "fullscreen": False,
            "maximized": False, "rect": (0, 0, 0, 0)}
    if not IS_WINDOWS:
        return info
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        info["hwnd"] = int(hwnd or 0)
        if not hwnd:
            return info
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        info["title"] = buf.value
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value:
            kernel32 = ctypes.windll.kernel32
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            hproc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
            if hproc:
                try:
                    size = wintypes.DWORD(1024)
                    path_buf = ctypes.create_unicode_buffer(1024)
                    if kernel32.QueryFullProcessImageNameW(hproc, 0, path_buf, ctypes.byref(size)):
                        info["exe"] = Path(path_buf.value).name.lower()
                finally:
                    kernel32.CloseHandle(hproc)

        class RECT(ctypes.Structure):
            _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                        ("right", wintypes.LONG), ("bottom", wintypes.LONG)]

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", RECT),
                        ("rcWork", RECT), ("dwFlags", wintypes.DWORD)]

        rect = RECT()
        if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            info["rect"] = (rect.left, rect.top, rect.right, rect.bottom)
            hmon = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if hmon and user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                mon = mi.rcMonitor
                covers = (rect.left <= mon.left and rect.top <= mon.top and
                          rect.right >= mon.right and rect.bottom >= mon.bottom)
                shell = info["exe"] in ("explorer.exe", "searchhost.exe", "shellexperiencehost.exe")
                if covers and not shell:
                    info["fullscreen"] = True
                try:
                    if not info["fullscreen"] and user32.IsZoomed(hwnd):
                        info["maximized"] = True
                except Exception:
                    pass
    except Exception:
        pass
    return info


# ---------------------------------------------------------------------------
# Click-through overlay
# ---------------------------------------------------------------------------
GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080


def set_click_through(hwnd: int, enabled: bool) -> None:
    if not IS_WINDOWS or not hwnd:
        return
    try:
        user32 = ctypes.windll.user32
        get_long = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
        set_long = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
        style = get_long(int(hwnd), GWL_EXSTYLE)
        if enabled:
            style |= WS_EX_TRANSPARENT | WS_EX_NOACTIVATE
        else:
            style &= ~WS_EX_TRANSPARENT
        set_long(int(hwnd), GWL_EXSTYLE, style)
        # SWP_NOMOVE|SWP_NOSIZE|SWP_NOZORDER|SWP_FRAMECHANGED|SWP_NOACTIVATE
        user32.SetWindowPos(int(hwnd), 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0020 | 0x0010)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Colour picker under the cursor
# ---------------------------------------------------------------------------
def color_at_cursor() -> str | None:
    if not IS_WINDOWS:
        return None
    try:
        class POINT(ctypes.Structure):
            _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

        pt = POINT()
        if not ctypes.windll.user32.GetCursorPos(ctypes.byref(pt)):
            return None
        hdc = ctypes.windll.user32.GetDC(0)
        if not hdc:
            return None
        try:
            color = ctypes.windll.gdi32.GetPixel(hdc, pt.x, pt.y)
            if color == 0xFFFFFFFF:
                return None
            r = color & 0xFF
            g = (color >> 8) & 0xFF
            b = (color >> 16) & 0xFF
            return f"#{r:02x}{g:02x}{b:02x}"
        finally:
            ctypes.windll.user32.ReleaseDC(0, hdc)
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Audio endpoints (WASAPI COM via ctypes, no third-party dependency)
# ---------------------------------------------------------------------------
class _GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]


def _guid(text: str) -> _GUID:
    import uuid
    return _GUID.from_buffer_copy(uuid.UUID(text).bytes_le)


_CLSID_MMDEVICE_ENUMERATOR = "{BCDE0395-E52F-467C-8E3D-C4579291692E}"
_IID_IMMDEVICE_ENUMERATOR = "{A95664D2-9614-4F35-A746-DE8DB63617E6}"
_IID_IAUDIO_ENDPOINT_VOLUME = "{5CDF2C82-841E-4546-9722-0CF74078229A}"
_CLSCTX_ALL = 0x17
_E_RENDER = 0
_E_CAPTURE = 1
_E_CONSOLE = 0


class _COM:
    def __init__(self, ptr):
        self.ptr = ptr

    def call(self, index: int, restype, *argtypes):
        vtbl = ctypes.cast(
            self.ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        fn = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(vtbl[index])
        return fn

    def release(self):
        if self.ptr:
            try:
                self.call(2, wintypes.ULONG)(self.ptr)
            except Exception:
                pass
            self.ptr = None


def _with_endpoint_volume(data_flow: int, callback):
    if not IS_WINDOWS:
        return None
    ole32 = ctypes.windll.ole32
    initialized = False
    enumerator = device = endpoint = None
    try:
        hr = ole32.CoInitializeEx(None, 0x2)  # COINIT_APARTMENTTHREADED
        initialized = hr in (0, 1)
        clsid = _guid(_CLSID_MMDEVICE_ENUMERATOR)
        iid_enum = _guid(_IID_IMMDEVICE_ENUMERATOR)
        raw_enum = ctypes.c_void_p()
        hr = ole32.CoCreateInstance(
            ctypes.byref(clsid), None, _CLSCTX_ALL,
            ctypes.byref(iid_enum), ctypes.byref(raw_enum))
        if hr != 0 or not raw_enum.value:
            return None
        enumerator = _COM(raw_enum)
        raw_dev = ctypes.c_void_p()
        get_default = enumerator.call(
            4, ctypes.c_long, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))
        hr = get_default(enumerator.ptr, data_flow, _E_CONSOLE, ctypes.byref(raw_dev))
        if hr != 0 or not raw_dev.value:
            return None
        device = _COM(raw_dev)
        iid_vol = _guid(_IID_IAUDIO_ENDPOINT_VOLUME)
        raw_ep = ctypes.c_void_p()
        activate = device.call(
            3, ctypes.c_long, ctypes.POINTER(_GUID), wintypes.DWORD,
            ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))
        hr = activate(device.ptr, ctypes.byref(iid_vol), _CLSCTX_ALL, None, ctypes.byref(raw_ep))
        if hr != 0 or not raw_ep.value:
            return None
        endpoint = _COM(raw_ep)
        return callback(endpoint)
    except Exception:
        return None
    finally:
        for obj in (endpoint, device, enumerator):
            if obj is not None:
                obj.release()
        if initialized:
            try:
                ole32.CoUninitialize()
            except Exception:
                pass


def get_volume(data_flow: int = _E_RENDER) -> float | None:
    def read(ep):
        level = ctypes.c_float(0.0)
        fn = ep.call(9, ctypes.c_long, ctypes.POINTER(ctypes.c_float))
        if fn(ep.ptr, ctypes.byref(level)) == 0:
            return max(0.0, min(1.0, float(level.value)))
        return None
    return _with_endpoint_volume(data_flow, read)


def set_volume(level: float, data_flow: int = _E_RENDER) -> bool:
    level = max(0.0, min(1.0, float(level)))
    def write(ep):
        fn = ep.call(7, ctypes.c_long, ctypes.c_float, ctypes.c_void_p)
        return fn(ep.ptr, ctypes.c_float(level), None) == 0
    return bool(_with_endpoint_volume(data_flow, write))


def get_mute(data_flow: int = _E_RENDER) -> bool | None:
    def read(ep):
        muted = wintypes.BOOL(0)
        fn = ep.call(15, ctypes.c_long, ctypes.POINTER(wintypes.BOOL))
        if fn(ep.ptr, ctypes.byref(muted)) == 0:
            return bool(muted.value)
        return None
    return _with_endpoint_volume(data_flow, read)


def set_mute(muted: bool, data_flow: int = _E_RENDER) -> bool:
    def write(ep):
        fn = ep.call(14, ctypes.c_long, wintypes.BOOL, ctypes.c_void_p)
        return fn(ep.ptr, wintypes.BOOL(bool(muted)), None) == 0
    return bool(_with_endpoint_volume(data_flow, write))


def toggle_mic_mute() -> bool | None:
    current = get_mute(_E_CAPTURE)
    if current is None:
        return None
    if set_mute(not current, _E_CAPTURE):
        return not current
    return None


def get_mic_mute() -> bool | None:
    return get_mute(_E_CAPTURE)


def set_mic_mute(muted: bool) -> bool:
    return set_mute(muted, _E_CAPTURE)


# ---------------------------------------------------------------------------
# Brightness / night light
# ---------------------------------------------------------------------------
def get_brightness() -> int | None:
    if not IS_WINDOWS:
        return None
    try:
        user32 = ctypes.windll.user32
        hmon = user32.MonitorFromWindow(user32.GetDesktopWindow(), 1)
        dxva2 = ctypes.windll.dxva2
        mn, cur, mx = wintypes.DWORD(), wintypes.DWORD(), wintypes.DWORD()
        if dxva2.GetMonitorBrightness(hmon, ctypes.byref(mn), ctypes.byref(cur), ctypes.byref(mx)):
            if mx.value > mn.value:
                return int(round((cur.value - mn.value) * 100 / (mx.value - mn.value)))
    except Exception:
        pass
    return None


def set_brightness(percent: int) -> bool:
    percent = max(0, min(100, int(percent)))
    if not IS_WINDOWS:
        return False
    try:
        user32 = ctypes.windll.user32
        hmon = user32.MonitorFromWindow(user32.GetDesktopWindow(), 1)
        dxva2 = ctypes.windll.dxva2
        mn, cur, mx = wintypes.DWORD(), wintypes.DWORD(), wintypes.DWORD()
        if dxva2.GetMonitorBrightness(hmon, ctypes.byref(mn), ctypes.byref(cur), ctypes.byref(mx)):
            val = int(round(mn.value + (mx.value - mn.value) * percent / 100))
            return bool(dxva2.SetMonitorBrightness(hmon, val))
    except Exception:
        pass
    return False


_original_gamma = None


def set_night_light(enabled: bool) -> bool:
    """Warm the display using a gamma ramp (works on desktops and laptops)."""
    global _original_gamma
    if not IS_WINDOWS:
        return False
    try:
        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32
        hdc = user32.GetDC(0)
        if not hdc:
            return False
        try:
            Ramp = wintypes.WORD * 256
            ramp = (Ramp * 3)()
            if _original_gamma is None:
                saved = (Ramp * 3)()
                if gdi32.GetDeviceGammaRamp(hdc, ctypes.byref(saved)):
                    _original_gamma = (Ramp * 3).from_buffer_copy(saved)
            if enabled:
                for i in range(256):
                    r = min(65535, int(i * 257 * 1.0))
                    g = min(65535, int(i * 257 * 0.82))
                    b = min(65535, int(i * 257 * 0.62))
                    ramp[0][i], ramp[1][i], ramp[2][i] = r, g, b
                return bool(gdi32.SetDeviceGammaRamp(hdc, ctypes.byref(ramp)))
            if _original_gamma is not None:
                return bool(gdi32.SetDeviceGammaRamp(hdc, ctypes.byref(_original_gamma)))
            for i in range(256):
                v = i * 257
                ramp[0][i] = ramp[1][i] = ramp[2][i] = v
            return bool(gdi32.SetDeviceGammaRamp(hdc, ctypes.byref(ramp)))
        finally:
            user32.ReleaseDC(0, hdc)
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Radios (Wi-Fi / Bluetooth) via WinRT when available
# ---------------------------------------------------------------------------
def _run_async_timeout(factory, timeout: float = 3.0):
    """Run an async factory on a daemon thread; never block the UI forever.

    WinRT async operations can stall inside frozen builds (or when a service
    is unresponsive), so every optional WinRT call is bounded by a timeout.
    Returns ``(value, error)``; on timeout ``error == "timeout"``.
    """
    box: dict = {}
    done = threading.Event()

    def runner():
        try:
            box["value"] = asyncio.run(factory())
        except Exception as exc:  # pragma: no cover - defensive
            box["error"] = exc
        finally:
            done.set()

    thread = threading.Thread(target=runner, daemon=True, name="winrt-call")
    thread.start()
    if not done.wait(max(0.1, float(timeout))):
        return None, "timeout"
    if "error" in box:
        return None, box["error"]
    return box.get("value"), None


def radio_states() -> dict:
    out = {"wifi": None, "bluetooth": None}
    try:
        from winrt.windows.devices.radios import Radio, RadioKind
    except Exception:
        return out

    async def read():
        radios = await Radio.get_radios_async()
        res = {}
        for r in radios:
            try:
                kind = r.kind
                on = int(r.state) == 1  # RadioState.ON == 1
                if kind == RadioKind.WI_FI:
                    res["wifi"] = on
                elif kind == RadioKind.BLUETOOTH:
                    res["bluetooth"] = on
            except Exception:
                continue
        return res

    value, err = _run_async_timeout(read, 2.5)
    if err is None and isinstance(value, dict):
        out.update(value)
    return out


def set_radio(kind: str, on: bool) -> bool:
    try:
        from winrt.windows.devices.radios import Radio, RadioKind, RadioState
    except Exception:
        return False

    async def write():
        try:
            access = await Radio.request_access_async()
            if int(access) != 1:  # RadioAccessStatus.ALLOWED == 1
                return False
        except Exception:
            pass
        radios = await Radio.get_radios_async()
        for r in radios:
            try:
                if kind == "wifi" and r.kind == RadioKind.WI_FI:
                    await r.set_state_async(RadioState.ON if on else RadioState.OFF)
                    return True
                if kind == "bluetooth" and r.kind == RadioKind.BLUETOOTH:
                    await r.set_state_async(RadioState.ON if on else RadioState.OFF)
                    return True
            except Exception:
                continue
        return False

    value, err = _run_async_timeout(write, 4.0)
    return bool(value) if err is None else False


# ---------------------------------------------------------------------------
# Power mode / settings URIs
# ---------------------------------------------------------------------------
def set_power_mode(mode: str) -> bool:
    """mode: saver | balanced | performance | ultimate."""
    if not IS_WINDOWS:
        return False
    aliases = {
        "saver": "a1841308-3541-4fab-bc81-f71556f20b4a",
        "balanced": "381b4222-f694-41f0-9685-ff5bb260df2e",
        "performance": "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c",
        "ultimate": "e9a42b02-d5df-448d-aa00-03f14749eb61",
    }
    key = (mode or "").lower()
    guid = aliases.get(key)
    if not guid:
        return False
    res = _run(["powercfg", "/setactive", guid], timeout=4)
    if (not res or res.returncode != 0) and key == "ultimate":
        guid = aliases["performance"]
        res = _run(["powercfg", "/setactive", guid], timeout=4)
    return bool(res and res.returncode == 0)


def open_url(url: str) -> bool:
    """Open an http(s) URL or rakez:// target in the default browser."""
    text = (url or "").strip()
    if not text:
        return False
    if text.startswith("rakez://"):
        return False  # handled by the caller (Rakez dashboard)
    if not (text.startswith("http://") or text.startswith("https://")):
        text = "https://" + text
    return launch_path(text)


def set_capture_hidden(hwnd: int, hidden: bool) -> bool:
    """Windows 10 2004+: keep a window out of screenshots / recordings."""
    if not IS_WINDOWS or not hwnd:
        return False
    try:
        user32 = ctypes.windll.user32
        WDA_NONE = 0x0
        WDA_EXCLUDEFROMCAPTURE = 0x00000011
        ok = user32.SetWindowDisplayAffinity(int(hwnd),
                                             WDA_EXCLUDEFROMCAPTURE if hidden else WDA_NONE)
        return bool(ok)
    except Exception:
        return False


_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_NAME = "RakezNotch"


def startup_command() -> str:
    """Best command line used to launch Rakez Notch at sign-in."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    launcher = Path(__file__).resolve().parent.parent / "run_rakez_notch.py"
    return f'"{sys.executable}" "{launcher}"'


def set_run_at_startup(enabled: bool, command: str | None = None) -> bool:
    if not IS_WINDOWS:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0,
                            winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, _RUN_NAME, 0, winreg.REG_SZ,
                                  command or startup_command())
            else:
                try:
                    winreg.DeleteValue(key, _RUN_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


def audio_devices() -> dict:
    """Return available playback / recording device names (best effort)."""
    out = {"outputs": [], "inputs": []}
    try:
        from PyQt6.QtMultimedia import QMediaDevices
        out["outputs"] = [d.description() for d in QMediaDevices.audioOutputs()]
        out["inputs"] = [d.description() for d in QMediaDevices.audioInputs()]
    except Exception:
        pass
    return out


def open_settings_uri(uri: str) -> bool:
    try:
        if IS_WINDOWS:
            os.startfile(uri)  # type: ignore[attr-defined]
            return True
    except Exception:
        pass
    return False


# ---------------------------------------------------------------------------
# Microphone / camera in use detection
# ---------------------------------------------------------------------------
def _capability_in_use(name: str) -> bool:
    if not IS_WINDOWS:
        return False
    base = rf"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\{name}"
    try:
        root = winreg.OpenKey(winreg.HKEY_CURRENT_USER, base)
    except OSError:
        return False
    try:
        def key_in_use(subkey: str) -> bool:
            try:
                with winreg.OpenKey(root, subkey) as key:
                    try:
                        stop, _ = winreg.QueryValueEx(key, "LastUsedTimeStop")
                        start, _ = winreg.QueryValueEx(key, "LastUsedTimeStart")
                        return int(stop) == 0 and int(start) > 0
                    except OSError:
                        return False
            except OSError:
                return False

        i = 0
        while True:
            try:
                sub = winreg.EnumKey(root, i)
            except OSError:
                break
            i += 1
            if sub == "NonPackaged":
                try:
                    with winreg.OpenKey(root, sub) as np:
                        j = 0
                        while True:
                            try:
                                child = winreg.EnumKey(np, j)
                            except OSError:
                                break
                            j += 1
                            if key_in_use(rf"NonPackaged\{child}"):
                                return True
                except OSError:
                    pass
            elif key_in_use(sub):
                return True
    finally:
        try:
            winreg.CloseKey(root)
        except Exception:
            pass
    return False


def mic_in_use() -> bool:
    return _capability_in_use("microphone")


def camera_in_use() -> bool:
    return _capability_in_use("webcam")


# ---------------------------------------------------------------------------
# Mouse / keyboard injection for the phone deck
# ---------------------------------------------------------------------------
def send_mouse_move(dx: float, dy: float) -> None:
    if not IS_WINDOWS:
        return
    try:
        ctypes.windll.user32.mouse_event(0x0001, int(dx), int(dy), 0, 0)
    except Exception:
        pass


def mouse_click(button: str = "left", double: bool = False) -> None:
    if not IS_WINDOWS:
        return
    try:
        user32 = ctypes.windll.user32
        down, up = (0x0008, 0x0010) if button == "right" else (0x0002, 0x0004)
        count = 2 if double else 1
        for _ in range(count):
            user32.mouse_event(down, 0, 0, 0, 0)
            user32.mouse_event(up, 0, 0, 0, 0)
    except Exception:
        pass


def mouse_scroll(delta: int) -> None:
    if not IS_WINDOWS:
        return
    try:
        ctypes.windll.user32.mouse_event(0x0800, 0, 0, int(delta), 0)
    except Exception:
        pass


_VK_MAP = {
    "enter": 0x0D, "return": 0x0D, "esc": 0x1B, "escape": 0x1B, "space": 0x20,
    "tab": 0x09, "backspace": 0x08, "delete": 0x2E, "up": 0x26, "down": 0x28,
    "left": 0x25, "right": 0x27, "home": 0x24, "end": 0x23, "pageup": 0x21,
    "pagedown": 0x22, "win": 0x5B, "alt": 0x12, "ctrl": 0x11, "shift": 0x10,
    "f5": 0x74, "f11": 0x7A, "play": 0xB3, "pause": 0xB3, "next": 0xB0,
    "prev": 0xB1, "stop": 0xB2, "mute": 0xAD, "volup": 0xAF, "voldown": 0xAE,
}


def press_key(name: str) -> None:
    if not IS_WINDOWS:
        return
    key = _VK_MAP.get((name or "").lower())
    if key is None and len(name or "") == 1:
        try:
            key = ctypes.windll.user32.VkKeyScanW(ord(name.upper())) & 0xFF
        except Exception:
            key = None
    if not key:
        return
    try:
        user32 = ctypes.windll.user32
        user32.keybd_event(key, 0, 0, 0)
        user32.keybd_event(key, 0, 2, 0)
    except Exception:
        pass


def type_text(text: str) -> None:
    if not IS_WINDOWS:
        return
    for ch in (text or "")[:200]:
        try:
            vk = ctypes.windll.user32.VkKeyScanW(ord(ch))
            if vk == -1:
                continue
            code = vk & 0xFF
            shift = bool(vk & 0x100)
            user32 = ctypes.windll.user32
            if shift:
                user32.keybd_event(0x10, 0, 0, 0)
            user32.keybd_event(code, 0, 0, 0)
            user32.keybd_event(code, 0, 2, 0)
            if shift:
                user32.keybd_event(0x10, 0, 2, 0)
        except Exception:
            continue


# ---------------------------------------------------------------------------
# Windows / Start menu applications
# ---------------------------------------------------------------------------
def launch_path(path: str) -> bool:
    try:
        if IS_WINDOWS:
            os.startfile(path)  # type: ignore[attr-defined]
            return True
        subprocess.Popen(["xdg-open", path])
        return True
    except Exception:
        return False


def list_windows() -> list[dict]:
    if not IS_WINDOWS:
        return []
    out = []
    try:
        user32 = ctypes.windll.user32
        EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def callback(hwnd, lparam):
            try:
                if not user32.IsWindowVisible(hwnd):
                    return True
                length = user32.GetWindowTextLengthW(hwnd)
                if length <= 0:
                    return True
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value.strip()
                if not title:
                    return True
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                exe = ""
                if pid.value and psutil is not None:
                    try:
                        exe = psutil.Process(pid.value).name().lower()
                    except Exception:
                        exe = ""
                if exe in ("progman", "shellexperiencehost.exe", "textinputhost.exe"):
                    return True
                out.append({"hwnd": int(hwnd), "title": title[:80], "exe": exe})
            except Exception:
                pass
            return True

        user32.EnumWindows(EnumWindowsProc(callback), 0)
    except Exception:
        pass
    return out


def focus_window(hwnd: int) -> None:
    if not IS_WINDOWS or not hwnd:
        return
    try:
        ctypes.windll.user32.ShowWindow(int(hwnd), 9)  # SW_RESTORE
        ctypes.windll.user32.SetForegroundWindow(int(hwnd))
    except Exception:
        pass


_start_apps_cache = None


def start_menu_apps(limit: int = 120) -> list[dict]:
    global _start_apps_cache
    if _start_apps_cache is not None:
        return _start_apps_cache[:limit]
    apps = []
    seen = set()
    if IS_WINDOWS:
        roots = [
            Path(os.getenv("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
            Path(os.getenv("ProgramData", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        ]
        for root in roots:
            if not root.exists():
                continue
            try:
                for lnk in root.rglob("*.lnk"):
                    name = lnk.stem.strip()
                    if not name or name.lower() in seen:
                        continue
                    seen.add(name.lower())
                    apps.append({"name": name, "path": str(lnk)})
            except Exception:
                continue
        apps.sort(key=lambda a: a["name"].lower())
    _start_apps_cache = apps
    return apps[:limit]


# ---------------------------------------------------------------------------
# Optional taskbar hide / restore
# ---------------------------------------------------------------------------
def set_windows_taskbar_hidden(hidden: bool) -> bool:
    if not IS_WINDOWS:
        return False
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW("Shell_TrayWnd", None)
        if not hwnd:
            return False
        user32.ShowWindow(hwnd, 0 if hidden else 1)
        return True
    except Exception:
        return False


def copy_to_clipboard(text: str) -> bool:
    """Copy text using Qt when an application exists, else Windows clipboard."""
    try:
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None:
            app.clipboard().setText(text)
            return True
    except Exception:
        pass
    if IS_WINDOWS:
        try:
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            GMEM_MOVEABLE = 0x0002
            CF_UNICODETEXT = 13
            data = (text + "\0").encode("utf-16-le")
            h = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
            ptr = kernel32.GlobalLock(h)
            ctypes.memmove(ptr, data, len(data))
            kernel32.GlobalUnlock(h)
            if user32.OpenClipboard(0):
                user32.EmptyClipboard()
                user32.SetClipboardData(CF_UNICODETEXT, h)
                user32.CloseClipboard()
                return True
        except Exception:
            pass
    return False
