"""Observe Right Shift without requiring browser focus or consuming the key."""
import ctypes
import threading
from PySide6.QtCore import QThread, Signal


class AnalysisHotkey(QThread):
    pressed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stopping = threading.Event()
        self._read_key = ctypes.WinDLL('user32', use_last_error=True).GetAsyncKeyState
        self._read_key.argtypes = [ctypes.c_int]
        self._read_key.restype = ctypes.c_short

    def run(self):
        # Ignore a key already held during startup. Emit once per new press,
        # regardless of how long the key is held or Windows keyboard repeat.
        was_down = bool(self._read_key(0xA1) & 0x8000)  # VK_RSHIFT
        while not self._stopping.wait(.02):
            down = bool(self._read_key(0xA1) & 0x8000)
            if down and not was_down:
                self.pressed.emit()
            was_down = down

    def stop(self):
        self._stopping.set()
