"""Play on Midi: NeonMax streamed to this laptop with Moonlight (free, open source), set up the careful way.

1. Wakes NeonMax through NeonMo's caretaker if it's asleep, and waits until it's ready.
2. If Sunshine (the streaming host on NeonMax) isn't answering, has the caretaker restart it, and waits.
3. Opens Moonlight here: `Moonlight.exe stream <NeonMax> <app> --resolution WxH --fps N --display-mode ...`.
   If Moonlight stops at once (an older Moonlight that doesn't know a setting), it's tried once more plain.

Moonlight has to be installed and paired with NeonMax once (Moonlight shows a PIN; you type it into
Sunshine's page on NeonMax). Nothing here stores that PIN."""
import glob
import os
import subprocess
import sys
import time

from PySide6.QtCore import QObject, QTimer, Signal

from .mo import settings

WIN = sys.platform == "win32"


def find_moonlight():
    p = settings().value("moonlight_path", "") or ""
    if p and os.path.isfile(p):
        return p
    if not WIN:
        return ""
    roots = [os.environ.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432")]
    roots.append(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs"))
    for r in roots:
        if r:
            for c in glob.glob(os.path.join(r, "Moonlight*", "Moonlight.exe")):
                return c
    return ""


class MaxStream(QObject):
    step = Signal(list, str)        # ([(text, done)], what's happening now)
    finished = Signal(bool, str)    # (ok, why)

    def __init__(self, mo):
        super().__init__()
        self.mo = mo
        self.busy = False
        self.timer = QTimer(self, interval=1500, timeout=self.tick)
        self.proc = None

    # ---- the steps
    def start(self, app, size, fps, mode):
        if self.busy:
            return
        exe = find_moonlight()
        if not exe:
            self.finished.emit(False, "no-moonlight")
            return
        self.exe, self.app, self.size, self.fps, self.mode = exe, app, size, fps, mode
        self.busy, self.done = True, []
        self.phase, self.since = "check", time.monotonic()
        self.asked_wake = self.asked_sun = False
        self.timer.start()
        self.tick()

    def cancel(self):
        if self.busy:
            self.busy = False
            self.timer.stop()
            self.finished.emit(False, "Stopped")

    def emit(self, now):
        self.step.emit(list(self.done), now)

    def tick(self):
        if not self.busy:
            return
        x = (self.mo.last or {}).get("max") or {}
        st = x.get("state")
        waited = time.monotonic() - self.since
        if self.phase == "check":
            if not x.get("setup"):                     # no caretaker on NeonMo: just try
                return self.launch()
            if st == "ready":
                self.done = [("NeonMax awake", True), ("Sunshine answering", True)]
                return self.launch()
            if st == "sunshine_down":
                self.done = [("NeonMax awake", True)]
                if not self.asked_sun:
                    self.asked_sun = True
                    self.mo.post("/api/max", {"action": "sunshine"})
                    self.since = time.monotonic()
                if waited > 75:
                    return self.fail("Sunshine on NeonMax isn't answering. Try Restart Sunshine, then again.")
                return self.emit("Restarting Sunshine…")
            if st in ("off", None, "unknown", "sleeping") and not self.asked_wake:
                self.asked_wake = True
                self.mo.post("/api/max", {"action": "wake"})
                self.since = time.monotonic()
            if time.monotonic() - self.since > 150:
                return self.fail("NeonMax didn't wake up. Is it plugged in? Try Wake on this page.")
            return self.emit({"waking": "Waking NeonMax…", "starting": "Starting Windows…"}.get(st, "Waking NeonMax…"))
        if self.phase == "launched":
            p = self.proc
            if p and p.poll() is not None and waited < 6:            # Moonlight stopped at once
                if not self.plain:
                    return self.launch(plain=True)
                return self.fail("Moonlight closed right away. Open Moonlight once to check it's paired with NeonMax.")
            if waited >= 6:
                self.busy = False
                self.timer.stop()
                self.done.append(("Moonlight open", True))
                self.emit("")
                self.finished.emit(True, "")

    def launch(self, plain=False):
        host = settings().value("max_host", "NeonMax") or "NeonMax"
        args = [self.exe, "stream", host, self.app]
        if not plain:
            if self.size:
                args += ["--resolution", self.size]
            args += ["--fps", str(self.fps), "--display-mode", self.mode]
        self.plain = plain
        flags = 0x00000008 | 0x00000200 if WIN else 0          # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        try:
            self.proc = subprocess.Popen(args, creationflags=flags, close_fds=True,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as err:
            return self.fail(f"Couldn't open Moonlight ({err.strerror or err})")
        self.phase, self.since = "launched", time.monotonic()
        self.emit("Opening Moonlight…")

    def fail(self, why):
        self.busy = False
        self.timer.stop()
        self.emit("")
        self.finished.emit(False, why)
