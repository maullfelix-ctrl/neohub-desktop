"""Start NeoHub: one copy at a time, the window (or just the tray with --tray), the media keys."""
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from . import theme, winplat
from .files import Files
from .mo import Mo
from .tray import Tray
from .updates import Updates
from .window import Window

KEY = "neohub-neonmidi"


def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("NeoHub")
    app.setQuitOnLastWindowClosed(False)

    # one copy: a second start just brings the first one forward
    sock = QLocalSocket()
    sock.connectToServer(KEY)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.waitForBytesWritten(300)
        return 0
    QLocalServer.removeServer(KEY)
    server = QLocalServer()
    server.listen(KEY)

    theme.load_fonts()
    app.setStyleSheet(theme.QSS)
    app.setFont(theme.font("ui", 15))
    mo = Mo()
    files = Files()
    win = Window(mo, files)
    win.updates = Updates(mo.pool)
    win.updates.said.connect(win.say)

    def offer(n, _url):
        win.upd.set_text(f"Update to 1.{n}")
        win.upd.show()
    win.updates.found.connect(offer)
    win.upd.clicked.connect(win.updates.install)

    tray_ok = QSystemTrayIcon.isSystemTrayAvailable()
    app.setProperty("tray_ok", tray_ok)
    tray = Tray(mo, win) if tray_ok else None
    if tray:
        tray.show()
    app.tray_obj = tray

    keys = winplat.MediaKeys()
    app.installNativeEventFilter(keys)
    keys.enable(win.prefs["media_keys"])
    app.mediakeys_obj = keys

    def media_key(name):
        s = mo.last
        m = s.get("media")
        if name == "playpause":
            if m:
                mo.media("playpause")
            else:
                mo.post("/api/music", {"cmd": "playpause"})
        elif name in ("next", "prev"):
            if m:
                mo.media("seek", 10 if name == "next" else -10)
            else:
                mo.post("/api/music", {"cmd": name})
        elif name == "stop" and m:
            mo.media("stop")
        QTimer.singleShot(600, mo.poll)
    keys.pressed.connect(media_key)

    def show_win():
        win.showNormal()
        win.raise_()
        win.activateWindow()

    def incoming():
        c = server.nextPendingConnection()
        if c:
            c.readyRead.connect(show_win)
    server.newConnection.connect(incoming)

    if win.prefs["startup"]:
        winplat.set_startup(True)
    if mo.paired():
        mo.start(1000)
    else:
        win.show_setup()
    if "--tray" not in sys.argv or not tray_ok or not mo.paired():
        win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
