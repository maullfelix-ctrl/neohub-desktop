"""Updates: once a day, ask GitHub for the newest release; offer it; install it quietly and restart."""
import json
import os
import subprocess
import sys
import tempfile
import urllib.request

from PySide6.QtCore import QObject, QTimer, Signal

from . import BUILD

REPO = "maullfelix-ctrl/neohub-desktop"
ASSET = "NeoHub-Setup.exe"


class Updates(QObject):
    found = Signal(int, str)        # build number, download url
    said = Signal(dict)
    _answer = Signal(object, object)

    def __init__(self, pool):
        super().__init__()
        self.pool = pool
        self.newest = None
        self._answer.connect(lambda cb, r: cb(r))
        self.timer = QTimer(self, interval=24 * 3600 * 1000, timeout=self.check)
        self.timer.start()
        QTimer.singleShot(20000, self.check)

    def check(self, manual=False):
        def job():
            try:
                req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                             headers={"Accept": "application/vnd.github+json", "User-Agent": "NeoHub"})
                with urllib.request.urlopen(req, timeout=15) as r:
                    d = json.loads(r.read())
                n = int(str(d.get("tag_name", "v0")).lstrip("v") or 0)
                url = next((a["browser_download_url"] for a in d.get("assets", []) if a.get("name") == ASSET), "")
                return n, url
            except Exception:
                return None, ""

        def done(r):
            n, url = r
            if n and url and n > BUILD:
                self.newest = (n, url)
                self.found.emit(n, url)
            elif manual:
                self.said.emit({"message": "NeoHub is up to date" if n else "Couldn't reach GitHub",
                                "sub": f"Version 1.{BUILD}" if n else "Check the internet and try again"})
        self.pool.submit(lambda: self._answer.emit(done, job()))

    def install(self):
        if not self.newest or sys.platform != "win32":
            return
        n, url = self.newest
        self.said.emit({"message": f"Downloading NeoHub 1.{n}…", "sub": "It restarts by itself when it's done"})

        def job():
            try:
                path = os.path.join(tempfile.gettempdir(), ASSET)
                req = urllib.request.Request(url, headers={"User-Agent": "NeoHub"})
                with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
                    f.write(r.read())
                return path
            except Exception:
                return ""

        def done(path):
            if not path:
                self.said.emit({"message": "The download didn't work", "sub": "Try again later"})
                return
            subprocess.Popen([path, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"],
                             creationflags=0x00000008)                       # DETACHED_PROCESS
            from PySide6.QtWidgets import QApplication
            QApplication.instance().quit()
        self.pool.submit(lambda: self._answer.emit(done, job()))
