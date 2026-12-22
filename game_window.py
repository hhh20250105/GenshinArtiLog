"""Windows Graphics Capture, scoped to an actual Genshin client window."""
import ctypes as ct
from ctypes import wintypes as wt
from threading import Event, Lock
from time import monotonic

import psutil
from windows_capture import WindowsCapture

USER = ct.WinDLL("user32", use_last_error=True)
ENUM = ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
USER.EnumWindows.argtypes = [ENUM, wt.LPARAM]
USER.GetWindowThreadProcessId.argtypes = [wt.HWND, ct.POINTER(wt.DWORD)]
USER.IsWindowVisible.argtypes = [wt.HWND]
USER.IsIconic.argtypes = [wt.HWND]
USER.GetClientRect.argtypes = [wt.HWND, ct.POINTER(wt.RECT)]


def find_game():
    games = {p.pid for p in psutil.process_iter(["name"])
             if (p.info["name"] or "").lower() in ("yuanshen.exe", "genshinimpact.exe")}
    candidates = []

    @ENUM
    def collect(hwnd, _):
        pid = wt.DWORD()
        USER.GetWindowThreadProcessId(hwnd, ct.byref(pid))
        if pid.value in games and USER.IsWindowVisible(hwnd):
            rect = wt.RECT()
            if USER.IsIconic(hwnd):
                candidates.append((0, hwnd))
            elif USER.GetClientRect(hwnd, ct.byref(rect)) and rect.right >= 400 and rect.bottom >= 240:
                candidates.append((rect.right * rect.bottom, hwnd))
        return True

    if games:
        USER.EnumWindows(collect, 0)
    return max(candidates)[1] if candidates else None


class GameWindow:
    def __init__(self, hwnd):
        self.hwnd = hwnd
        self.closed = Event()
        self.lock = Lock()
        self.latest = None
        self.last = 0
        self.capture = WindowsCapture(window_hwnd=hwnd, cursor_capture=False,
                                      minimum_update_interval=250)

        @self.capture.event
        def on_frame_arrived(frame, capture_control):
            now = monotonic()
            if self.closed.is_set() or now - self.last < .19:
                return
            with self.lock:
                # The graphics driver owns this buffer only until the callback returns.
                self.latest = frame.frame_buffer.copy()
                self.last = now

        @self.capture.event
        def on_closed():
            self.closed.set()

        self.control = self.capture.start_free_threaded()

    @property
    def minimized(self):
        return bool(USER.IsIconic(self.hwnd))

    def take(self):
        with self.lock:
            frame, self.latest = self.latest, None
            return frame

    def close(self):
        self.closed.set()
        if not self.control.is_finished():
            self.control.stop()
        self.capture.frame_handler = self.capture.closed_handler = None
        self.latest = None
