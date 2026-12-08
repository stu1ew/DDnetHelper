from __future__ import annotations

import ctypes
import ctypes.wintypes
import os
import threading

WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
HOTKEY_ID = 0xD0D0

_SPECIAL = {
    "space": 0x20, "tab": 0x09, "esc": 0x1B, "escape": 0x1B,
    "enter": 0x0D, "return": 0x0D, "backspace": 0x08,
    "insert": 0x2D, "delete": 0x2E, "del": 0x2E,
    "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
}


def parse_hotkey(spec: str) -> tuple[int, int | None]:
    mods = 0
    vk = None
    for part in spec.replace("+", " ").split():
        key = part.strip().lower()
        if key in ("ctrl", "control"):
            mods |= MOD_CONTROL
        elif key == "shift":
            mods |= MOD_SHIFT
        elif key == "alt":
            mods |= MOD_ALT
        elif key in ("win", "meta", "super"):
            mods |= MOD_WIN
        elif key in _SPECIAL:
            vk = _SPECIAL[key]
        elif len(key) == 1 and (key.isalpha() or key.isdigit()):
            vk = ord(key.upper())
        elif key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
            vk = 0x70 + int(key[1:]) - 1
    return mods, vk


class HotkeyListener(threading.Thread):
    """Глобальный хоткей через RegisterHotKey (Windows)."""

    def __init__(self, spec: str, callback):
        super().__init__(daemon=True, name="ddnethelper-hotkey")
        self.spec = spec
        self.callback = callback
        self._tid: int | None = None
        self.available = False

    def run(self) -> None:
        if os.name != "nt":
            return
        mods, vk = parse_hotkey(self.spec)
        if vk is None:
            return
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._tid = kernel32.GetCurrentThreadId()

        msg = ctypes.wintypes.MSG()
        # Создаём очередь сообщений до регистрации.
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
        if not user32.RegisterHotKey(None, HOTKEY_ID, mods, vk):
            return
        self.available = True
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                    try:
                        self.callback()
                    except Exception:
                        pass
        finally:
            user32.UnregisterHotKey(None, HOTKEY_ID)
            self.available = False

    def stop(self) -> None:
        if self._tid is None or os.name != "nt":
            return
        try:
            ctypes.WinDLL("user32").PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
        except Exception:
            pass
