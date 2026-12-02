"""Keeping the laptop reachable: stop Windows from sleeping while LeadDesk works, start LeadDesk when you log in,
and read the battery level so the phone can warn you."""
import ctypes
import os
import sys

from . import db

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IS_WIN = sys.platform.startswith("win")
ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
_awake = None


def settings():
    s = {"keep_awake": "jobs"}  # off | jobs (only while a search runs) | always (while LeadDesk is open)
    s.update(db.get_setting("power", {}) or {})
    return s


def keep_awake(on):
    """Must be called from the same long-running thread each time (Windows tracks it per thread)."""
    global _awake
    if not IS_WIN or on == _awake:
        return
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0))
        _awake = on
    except Exception:
        pass


def is_awake_held():
    return bool(_awake)


class _PowerStatus(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte), ("BatteryLifePercent", ctypes.c_ubyte),
                ("SystemStatusFlag", ctypes.c_ubyte), ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]


def battery():
    """{"percent": 0-100, "plugged": bool} or None when unknown / desktop PC."""
    if IS_WIN:
        try:
            st = _PowerStatus()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)) and st.BatteryFlag != 128 and st.BatteryLifePercent <= 100:
                return {"percent": int(st.BatteryLifePercent), "plugged": st.ACLineStatus == 1}
        except Exception:
            return None
        return None
    for base in ("/sys/class/power_supply/BAT0", "/sys/class/power_supply/BAT1"):
        try:
            with open(base + "/capacity") as f:
                pct = int(f.read().strip())
            with open(base + "/status") as f:
                plugged = f.read().strip() != "Discharging"
            return {"percent": pct, "plugged": plugged}
        except Exception:
            continue
    return None


# ------------------------------------------------------------------ start with Windows
def _startup_file():
    appdata = os.environ.get("APPDATA")
    if not IS_WIN or not appdata:
        return None
    return os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs", "Startup", "LeadDesk.vbs")


def autostart_status():
    f = _startup_file()
    return {"supported": bool(f), "on": bool(f and os.path.exists(f))}


def set_autostart(on):
    f = _startup_file()
    if not f:
        return {"supported": False, "on": False, "error": "Starting automatically is set up for Windows only."}
    if on:
        bat = os.path.join(BASE_DIR, "start.bat").replace('"', "")
        script = ('Set sh = CreateObject("WScript.Shell")\r\n'
                  'sh.Environment("PROCESS")("LEADDESK_NO_BROWSER") = "1"\r\n'
                  f'sh.CurrentDirectory = "{BASE_DIR}"\r\n'
                  f'sh.Run "cmd /c """"{bat}""""", 7, False\r\n')
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w", encoding="utf-16") as fh:  # UTF-16 with BOM: Windows Script Host reads any folder name
            fh.write(script)
    elif os.path.exists(f):
        os.remove(f)
    return autostart_status()
