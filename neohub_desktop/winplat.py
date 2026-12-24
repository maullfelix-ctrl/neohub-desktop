"""Windows-only extras (each does nothing elsewhere): a black title bar, start with Windows,
the laptop's media keys, one copy of the app at a time."""
import ctypes
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Signal

WIN = sys.platform == "win32"


def dark_title(window):
    """Windows 11: a black title bar so the window is all one piece."""
    if not WIN:
        return
    try:
        hwnd = int(window.winId())
        dwm = ctypes.windll.dwmapi
        on = ctypes.c_int(1)
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(on), 4)          # DWMWA_USE_IMMERSIVE_DARK_MODE
        black = ctypes.c_int(0x00000000)                                    # COLORREF 0x00BBGGRR
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(black), 4)       # DWMWA_CAPTION_COLOR
        border = ctypes.c_int(0x00123D1D)                                   # a hairline green (#1D3D12)
        dwm.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border), 4)      # DWMWA_BORDER_COLOR
    except Exception:
        pass


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def set_startup(on):
    if not WIN or not getattr(sys, "frozen", False):
        return
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, "NeoHub", 0, winreg.REG_SZ, f'"{sys.executable}" --tray')
            else:
                try:
                    winreg.DeleteValue(k, "NeoHub")
                except FileNotFoundError:
                    pass
    except OSError:
        pass


VK = {"playpause": 0xB3, "next": 0xB0, "prev": 0xB1, "stop": 0xB2}
WM_HOTKEY = 0x0312


class MediaKeys(QObject, QAbstractNativeEventFilter):
    """The laptop's play/pause, next, previous and stop keys, wherever you are in Windows."""
    pressed = Signal(str)

    def __init__(self):
        QObject.__init__(self)
        QAbstractNativeEventFilter.__init__(self)
        self.on = False
        self.ids = {i + 1: name for i, name in enumerate(VK)}

    def enable(self, on):
        if not WIN or on == self.on:
            return
        u = ctypes.windll.user32
        for i, name in self.ids.items():
            if on:
                u.RegisterHotKey(None, i, 0x4000, VK[name])                 # MOD_NOREPEAT
            else:
                u.UnregisterHotKey(None, i)
        self.on = on

    def nativeEventFilter(self, etype, message):
        if WIN and etype == b"windows_generic_MSG":
            from ctypes import wintypes
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam in self.ids:
                self.pressed.emit(self.ids[msg.wParam])
                return True, 0
        return False, 0


class QuickAdd(QObject, QAbstractNativeEventFilter):
    """Ctrl+Alt+Q anywhere in Windows: add the link you just copied to the TV's Up next."""
    pressed = Signal()
    ID = 50

    def __init__(self):
        QObject.__init__(self)
        QAbstractNativeEventFilter.__init__(self)
        self.on = False

    def enable(self):
        """True if Windows gave us the keys (another app may own Ctrl+Alt+Q)."""
        if not WIN or self.on:
            return self.on
        self.on = bool(ctypes.windll.user32.RegisterHotKey(None, self.ID, 0x0001 | 0x0002 | 0x4000, 0x51))
        return self.on                                   # MOD_ALT | MOD_CONTROL | MOD_NOREPEAT, 'Q'

    def nativeEventFilter(self, etype, message):
        if WIN and etype == b"windows_generic_MSG":
            from ctypes import wintypes
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam == self.ID:
                self.pressed.emit()
                return True, 0
        return False, 0
