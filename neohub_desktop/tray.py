"""The tray: a dot that shows how NeonMo is (lime dot fine, hollow ring asleep or away, orange needs a look),
and a 340 px mini-player when you click it."""
import time

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QAction, QCursor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QGridLayout, QMenu, QSizePolicy, QSystemTrayIcon, QWidget

from . import theme as T
from .pages import Elided, thumb
from .widgets import Art, Button, Card, Chip, Led, Track, glow, hbox, hud, label, qc, vbox


class Popover(QWidget):
    def __init__(self, mo, win):
        super().__init__(None, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.mo, self.win = mo, win
        self.setFixedWidth(356)
        self.chip = Chip("NeonMo", "off")
        self.card = Card("glass", 16)
        self.art = Art(48, 48, 12)
        self.tag = hud("On the TV", lime=True)
        self.title = Elided("", "ui", 15, T.MINT, 600)
        self.sub = Elided("", "ui", 13, T.GREY)
        self.play = Button(icon="pause", kind="round", tip="Play or pause")
        self.play.clicked.connect(self.toggle)
        self.track = Track()
        b10 = Button("", "b10", kind="mini", tip="Back 10 seconds")
        f10 = Button("", "f10", kind="mini", tip="Ahead 10 seconds")
        b10.clicked.connect(lambda: self.skip(-10))
        f10.clicked.connect(lambda: self.skip(10))
        self.card.setLayout(vbox(hbox(self.art, vbox(self.tag, self.title, self.sub, spacing=1), self.play, spacing=12),
                                 hbox(b10, self.track, f10, spacing=8), spacing=10, margins=(12, 12, 12, 12)))
        pad = QGridLayout()
        pad.setSpacing(6)
        keys = [("back", "b"), ("up", "up"), ("home", "home"), ("left", "left"), ("A", "a"), ("right", "right"),
                ("samsung", "samsung"), ("down", "down"), ("power", "power")]
        for i, (icon, btn) in enumerate(keys):
            b = Button("A" if icon == "A" else "", None if icon == "A" else icon, kind="secondary")
            b.setFixedHeight(40)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            if icon == "A":
                b.set_selected(True)
            b.clicked.connect(lambda _=False, btn=btn: self.press(btn))
            pad.addWidget(b, i // 3, i % 3)
        self.led = Led(14)
        self.vol = label("", "mono", 13)
        vrow = Card("surface", 14)
        vd = Button("", "minus", kind="mini")
        vu = Button("", "plus", kind="mini")
        vd.clicked.connect(lambda: self.win.volume(-5))
        vu.clicked.connect(lambda: self.win.volume(5))
        vrow.setLayout(hbox(label("Volume", "ui", 14, T.MINT, 600), None, vd, self.led, vu, self.vol, spacing=8,
                            margins=(14, 8, 12, 8)))
        openb = Button("Open NeoHub", "tv")
        openb.clicked.connect(self.open_main)
        searchb = Button("Search", "search")
        searchb.clicked.connect(lambda: (self.open_main(), self.win.open_search()))
        self.keys = hud("Laptop keys ⏯ ⏭ ⏮ control the TV")
        self.setLayout(vbox(hbox(label("NEON HUB", "pixel", 16, T.LIME), None, self.chip), self.card, pad, vrow,
                            hbox(openb, searchb, spacing=8), hbox(None, self.keys, None), spacing=10,
                            margins=(22, 20, 22, 20)))
        self.m, self.at = None, 0.0
        QTimer(self, interval=500, timeout=self.tick).start()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(8, 8, -8, -8)
        glow(p, r, 16, "#000000", 2.5, 5, 1.6)
        p.setBrush(qc(T.SURFACE, 248))
        p.setPen(QPen(qc(T.LINE1), 1))
        p.drawRoundedRect(r, 16, 16)

    def press(self, btn):
        if btn == "samsung":
            self.open_main()
            self.win.samsung_mode(True)
        elif btn == "power":
            self.mo.post("/api/tvpower")
        else:
            self.mo.press(btn)

    def toggle(self):
        if self.m and self.m.get("kind") == "video":
            self.mo.media("playpause", cb=lambda _r: QTimer.singleShot(500, self.mo.poll))
        else:
            self.mo.post("/api/music", {"cmd": "playpause"}, lambda _r: QTimer.singleShot(500, self.mo.poll))

    def skip(self, n):
        if self.m and self.m.get("kind") == "video":
            self.mo.media("seek", n, cb=lambda _r: QTimer.singleShot(600, self.mo.poll))

    def open_main(self):
        self.hide()
        self.win.showNormal()
        self.win.raise_()
        self.win.activateWindow()

    def render(self, s):
        m, mu, tv = s.get("media"), s.get("music") or {}, s.get("tv") or {}
        self.chip.set("NeonMo", "ok")
        self.update()
        self.at = s.get("_at", time.monotonic())
        if m:
            self.m = {"kind": "video", **m}
            self.title.set(m.get("title") or "")
            self.sub.set(m.get("where") or "")
            self.play.set_icon("pause" if m.get("playing") else "play")
            if thumb(m.get("path", "")):
                self.art.show_url(thumb(m["path"]))
            else:
                self.art.show_mark(m.get("where") or "TV")
        elif mu.get("title") and mu.get("state") not in (None, "off"):
            self.m = {"kind": "music", **mu}
            self.title.set(mu.get("title"))
            self.sub.set(mu.get("artist") or "")
            self.play.set_icon("pause" if mu.get("playing") else "play")
            self.art.show_url(mu.get("art") or "") if mu.get("art") else self.art.show_mark("Music")
        else:
            self.m = None
            self.title.set(tv.get("name") or "Home screen")
            self.sub.set("Nothing is playing")
            self.art.show_mark("Neon Hub")
            self.play.set_icon("play")
        v = s.get("volume") or {}
        if v.get("level") is not None:
            self.led.set_value(v["level"] / 100)
            self.vol.setText(str(v["level"]))
        self.tick()

    def tick(self):
        m = self.m
        if not m or m.get("time") is None:
            self.track.set_value(0)
            return
        t = m["time"] + ((time.monotonic() - self.at) if m.get("playing") else 0)
        self.track.set_value(t / m["dur"] if m.get("dur") else 0)

    def pop(self):
        self.adjustSize()
        geo = QGuiApplication.primaryScreen().availableGeometry()
        cur = QCursor.pos()
        x = min(max(geo.left() + 8, cur.x() - self.width() // 2), geo.right() - self.width() - 8)
        y = geo.bottom() - self.height() - 8 if cur.y() > geo.center().y() else geo.top() + 8
        self.move(x, y)
        self.show()
        self.raise_()
        self.activateWindow()


class Tray(QSystemTrayIcon):
    def __init__(self, mo, win):
        super().__init__(T.app_icon("off"))
        self.mo, self.win = mo, win
        self.pop = Popover(mo, win)
        self.setToolTip("NeoHub · NeonMo")
        menu = QMenu()
        a = QAction("Open NeoHub", menu)
        a.triggered.connect(self.pop.open_main)
        q = QAction("Quit NeoHub", menu)
        q.triggered.connect(lambda: (self.mo.pool.shutdown(wait=False, cancel_futures=True), QGuiApplication.quit()))
        menu.addAction(a)
        menu.addSeparator()
        menu.addAction(q)
        self.setContextMenu(menu)
        self.activated.connect(self.clicked)
        self.state = None
        mo.state.connect(self.render)
        mo.link.connect(lambda ok: ok or self.set_icon("off", "NeonMo isn't answering"))

    def clicked(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.pop.pop()

    def set_icon(self, st, tip):
        if st != self.state:
            self.state = st
            self.setIcon(T.app_icon(st))
        self.setToolTip(f"NeoHub · {tip}")

    def render(self, s):
        self.pop.render(s)
        mx = s.get("max") or {}
        warn = (s.get("autooff") or {}).get("on") and not (s.get("autooff") or {}).get("sees_input")
        m = s.get("media")
        tip = (m.get("title") if m else None) or (s.get("tv") or {}).get("name") or "NeonMo"
        self.set_icon("warn" if mx.get("level") in ("bad", "error") or warn else "ok", tip[:60])

    def notify(self, title, text):
        self.showMessage(title, text, T.app_icon("ok"), 5000)
