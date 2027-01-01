"""Per-user Windows login option. No changes until the tray item is clicked."""
import sys
import subprocess
import winreg
from pathlib import Path

KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = "LMU Spider Sense"


def command():
    if getattr(sys, "frozen", False):
        args = [sys.executable]
    else:
        args = [str(Path(sys.executable).with_name("pythonw.exe")), str(Path(__file__).with_name("hud.py"))]
    return subprocess.list2cmdline([*args, "--startup"])


def enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as key:
            return winreg.QueryValueEx(key, NAME)[0] == command()
    except OSError:
        return False


def set_enabled(on):
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as key:
        if on:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, command())
        elif enabled():
            winreg.DeleteValue(key, NAME)
    if enabled() != on:
        raise OSError("Login setting was not saved")
