#! python3.11
"""Double-click from Explorer to open the Advent of Code dashboard (no console window).

The shebang above makes the Windows `py` launcher (pyw.exe) pick Python 3.11's pythonw.exe.
"""
import runpy
import sys
import traceback
from pathlib import Path

DASHBOARD = Path(__file__).resolve().parent / "tools" / "dashboard"

try:
    sys.path.insert(0, str(DASHBOARD))
    runpy.run_path(str(DASHBOARD / "__main__.py"), run_name="__main__")
except SystemExit:
    raise
except BaseException:  # e.g. PySide6 missing: no console to print to, so show a native message box
    import ctypes
    ctypes.windll.user32.MessageBoxW(None, traceback.format_exc(), "AoC Dashboard failed to start", 0x10)
