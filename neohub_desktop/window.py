"""The main window: title strip, sidebar, pages, the key strip, and everything that floats over them."""
import os
import time

from PySide6.QtCore import QEvent, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QApplication, QFrame, QLabel, QLineEdit, QMainWindow, QScrollArea,
                               QSizePolicy, QStackedWidget, QTextEdit, QWidget)

from . import theme as T
from .mo import settings
from .musicpage import MusicPage
from .pages import AppsPage, Elided, MaxPage, OnTvPage, SettingsPage, thumb
from .widgets import (Art, Button, Card, Chip, KeyCap, Toast, Track, body, clock, glow, hbox, hud, label, qc,
                      vbox)

PREFS = {"samsung_secs": 8, "media_keys": True, "startup": True, "tray": True, "tray_told": False}


# ---------------------------------------------------------------- sidebar
class SideItem(QAbstractButton):
    def __init__(self, icon, text, key):
        super().__init__()
        self.icon_name, self.key = icon, key
        self.setText(text)
        self.setCheckable(True)
        self.setFixedHeight(44)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.hover = False

    def enterEvent(self, e):
        self.hover = True
        self.update()

    def leaveEvent(self, e):
        self.hover = False
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        on = self.isChecked()
        if on:
            p.setBrush(T.TINT)
            p.setPen(QPen(T.TINT_LINE, 1))
            p.drawRoundedRect(r, 12, 12)
        elif self.hover:
            p.setBrush(qc(T.SURFACE))
            p.setPen(QPen(qc(T.LINE1), 1))
            p.drawRoundedRect(r, 12, 12)
        T.draw_icon(p, self.icon_name, QRectF(14, r.center().y() - 10, 20, 20), T.LIME if on else T.GREY)
        p.setPen(qc(T.MINT if on or self.hover else T.GREY))
        p.setFont(T.font("ui", 16))
        p.drawText(QRectF(46, 0, r.width() - 90, r.height()), Qt.AlignVCenter, self.text())
        if self.key:
            KeyCap.paint_cap(p, QRectF(r.right() - 34, r.center().y() - 10, 22, 20), self.key,
                             "sent" if on else "normal", small=True)


# ---------------------------------------------------------------- the key strip
class KeyStrip(QWidget):
    """Button hints, centered, like the TV's. Flashes each key that went to the TV.
    Modes: normal | samsung (white) | cursor (touchpad) | type."""

    HINTS = [("↑↓←→", "MOVE"), ("ENTER", "A"), ("BKSP", "BACK"), ("H", "HOME"), ("/", "TYPE"), ("CTRL K", "SEARCH"),
             ("M", "TOUCHPAD"), ("TAB", "SAMSUNG")]
    SAM = [("↑↓←→", "MOVE"), ("ENTER", "OK"), ("BKSP", "RETURN"), ("TAB", "BACK TO NEONMO")]

    def __init__(self):
        super().__init__()
        self.setFixedHeight(52)
        self.mode, self.sent, self.sent_at, self.left = "normal", "", 0.0, 0
        self.t = QTimer(self, interval=200, timeout=self.update)
        self.t.start()

    def flash(self, key):
        self.sent, self.sent_at = key, time.monotonic()
        self.update()

    def set_mode(self, m, left=0):
        self.mode, self.left = m, left
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        sam = self.mode == "samsung"
        cur = self.mode == "cursor"
        p.fillRect(self.rect(), qc(T.MINT) if sam else qc(T.GROUND))
        if not sam:
            p.setPen(QPen(qc(T.LINE1), 1))
            p.drawLine(0, 0, self.width(), 0)
        items = []
        if sam:
            items.append(("tag", "SAMSUNG KEYS"))
        if cur:
            items.append(("tag", "YOUR TOUCHPAD IS THE TV'S CURSOR"))
        if self.sent and time.monotonic() - self.sent_at < 1.6:
            items.append(("sent", self.sent))
        hints = self.SAM if sam else ([("CLICK", "CLICK"), ("SCROLL", "SCROLL"), ("ESC", "STOP")] if cur else self.HINTS)
        items += [("hint", h) for h in hints]
        if sam and self.left:
            items.append(("text", f"BACK TO NEONMO IN {self.left} S"))
        f = T.font("mono", 12, spacing=1.5)
        kf = T.font("mono", 11, spacing=1)
        fm, km = QFontMetrics(f), QFontMetrics(kf)

        def width(it):
            kind, v = it
            if kind == "tag":
                return fm.horizontalAdvance(v) + 24
            if kind == "sent":
                return km.horizontalAdvance(v) + 16 + 8 + fm.horizontalAdvance("SENT")
            if kind == "text":
                return fm.horizontalAdvance(v)
            k, word = v
            return km.horizontalAdvance(k) + 16 + 8 + fm.horizontalAdvance(word)
        gap = 22
        total = sum(width(i) for i in items) + gap * (len(items) - 1)
        x = max(12, (self.width() - total) / 2)
        cy = self.height() / 2
        fg = "#000000" if sam else T.GREY
        for it in items:
            kind, v = it
            w = width(it)
            if kind == "tag":
                r = QRectF(x, cy - 13, w, 26)
                p.setPen(Qt.NoPen)
                p.setBrush(qc("#000000") if sam else T.TINT)
                p.drawRoundedRect(r, 13, 13)
                p.setFont(f)
                p.setPen(qc(T.MINT if sam else T.LIME))
                p.drawText(r, Qt.AlignCenter, v)
            elif kind == "text":
                p.setFont(f)
                p.setPen(qc(fg))
                p.drawText(QRectF(x, 0, w, self.height()), Qt.AlignVCenter, v)
            else:
                k, word = (v, "SENT") if kind == "sent" else v
                kw = km.horizontalAdvance(k) + 16
                mode = "dark" if sam else ("sent" if kind == "sent" else ("lime" if k == "ENTER" and not cur else "normal"))
                KeyCap.paint_cap(p, QRectF(x, cy - 12, kw, 24), k, mode)
                p.setFont(f)
                p.setPen(qc("#000000" if sam else (T.LIME if kind == "sent" else T.GREY)))
                p.drawText(QRectF(x + kw + 8, 0, w, self.height()), Qt.AlignVCenter, word)
            x += w + gap


# ---------------------------------------------------------------- overlays
class Dimmer(QWidget):
    """The screen behind a sheet: dims to 40 %."""
    clicked = Signal()

    def paintEvent(self, _e):
        QPainter(self).fillRect(self.rect(), QColor(0, 0, 0, 160))

    def mousePressEvent(self, e):
        self.clicked.emit()


class Sheet(QFrame):
    def __init__(self, parent, white=False, radius=16):
        super().__init__(parent)
        self.white, self.radius = white, radius

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(8, 8, -8, -8)
        if self.white:
            glow(p, r, self.radius, "#FFFFFF", 0.35, 4, 1.6)
        else:
            glow(p, r, self.radius, "#000000", 2.5, 6, 3)
        p.setBrush(qc(T.SURFACE, 245))
        p.setPen(QPen(qc("#FFFFFF", 140) if self.white else qc(T.LINE1), 1))
        p.drawRoundedRect(r, self.radius, self.radius)


class SamsungSheet(Sheet):
    def __init__(self, win):
        super().__init__(win.body, white=True)
        self.win = win
        self.setFixedSize(436, 300)
        tag = QLabel("SAMSUNG KEYS")
        tag.setFont(T.font("mono", 12, spacing=1.5))
        tag.setStyleSheet(f"background: {T.MINT}; color: #000; border-radius: 13px; padding: 4px 12px;")
        tag.setFixedSize(tag.sizeHint())
        ok = Button("OK on the TV's popup", "ok", kind="white", key="ENTER")
        ok.setFixedHeight(48)
        ok.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        ok.clicked.connect(lambda: win.samsung_key("ok"))
        grid = []
        for name, icon, key in (("Input", "input", "input"), ("TV menu", "gear", "menu"), ("Samsung home", "home", "home"),
                                ("Return", "back", "return"), ("Info", "chap", "info"), ("TV power", "power", "power")):
            b = Button(name, icon)
            b.setFixedHeight(40)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.clicked.connect(lambda _=False, k=key: win.samsung_key(k))
            grid.append(b)
        self.bar = Track(color=T.MINT)
        self.left = label("", "ui", 13, T.GREY)
        back = Button("NeonMo", "back", key="TAB", tip="Back to NeonMo now")
        back.clicked.connect(lambda: win.samsung_mode(False))
        self.setLayout(vbox(hbox(tag, body("For the TV's own menus and popups", 13), spacing=10), ok,
                            hbox(grid[0], grid[1], grid[2], spacing=8), hbox(grid[3], grid[4], grid[5], spacing=8),
                            hbox(self.left, self.bar, back, spacing=10), spacing=10, margins=(26, 24, 26, 22)))

    def set_left(self, secs, total):
        self.left.setText(f"Back to NeonMo in {secs} s")
        self.bar.set_value(secs / total if total else 0)


class SearchResult(QFrame):
    def __init__(self, sheet, item, kind="video"):
        super().__init__()
        self.sheet, self.item, self.kind = sheet, item, kind
        self.selected = False
        art = Art(112, 63, 10)
        if kind == "video":
            art.show_url(thumb(item["url"]), clock(item.get("dur")) if item.get("dur") else ("LIVE" if item.get("live") else ""))
            sub = " · ".join(x for x in (item.get("channel"), f"{item['views']:,} views" if item.get("views") else "") if x)
        else:
            art.show_mark(item["name"])
            sub = ("Samsung TV app" if item.get("kind") in ("tv", "tvkey") else "Opens on NeonMo") + \
                  (f" · {item['row']}" if item.get("row") else "")
        t = Elided(item.get("title") or item.get("name"), "ui", 16, T.MINT, 600)
        s = Elided(sub, "ui", 13, T.GREY)
        self.play = Button("Play now" if kind == "video" else "Open", "play", kind="secondary")
        self.play.clicked.connect(self.go)
        btns = [self.play]
        if kind == "video":
            q = Button("Queue", "queue", tip="Add to the queue (Shift+Enter)")
            q.clicked.connect(lambda: sheet.queue(item))
            here = Button("", "laptop", tip="Open it here on Midi")
            here.clicked.connect(lambda: sheet.here(item))
            btns += [q, here]
        self.setLayout(hbox(art, vbox(t, s, spacing=2), *btns, spacing=14, margins=(10, 8, 10, 8)))
        self.setCursor(Qt.PointingHandCursor)

    def go(self):
        self.sheet.play(self.item) if self.kind == "video" else self.sheet.open_app(self.item)

    def set_selected(self, on):
        self.selected = on
        self.play.kind = "primary" if on else "secondary"
        self.play.update()
        self.update()

    def mouseDoubleClickEvent(self, e):
        self.go()

    def mousePressEvent(self, e):
        self.sheet.select(self)

    def paintEvent(self, _e):
        if not self.selected:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        from .widgets import glass_brush
        p.setBrush(glass_brush(r))
        p.setPen(QPen(qc(T.LIME), 2))
        p.drawRoundedRect(r, 14, 14)


class SearchBox(QLineEdit):
    nav = Signal(int)
    go = Signal(bool)
    close = Signal()

    def keyPressEvent(self, e):
        k = e.key()
        if k in (Qt.Key_Down, Qt.Key_Up):
            self.nav.emit(1 if k == Qt.Key_Down else -1)
        elif k in (Qt.Key_Return, Qt.Key_Enter):
            self.go.emit(bool(e.modifiers() & Qt.ShiftModifier))
        elif k == Qt.Key_Escape:
            self.close.emit()
        else:
            super().keyPressEvent(e)


class SearchSheet(Sheet):
    def __init__(self, win):
        super().__init__(win.body)
        self.win = win
        self.box = SearchBox()
        self.box.setPlaceholderText("Search YouTube and your apps")
        self.box.setFixedHeight(52)
        self.box.textChanged.connect(lambda: self.debounce.start())
        self.box.nav.connect(self.move_sel)
        self.box.go.connect(self.enter)
        self.box.close.connect(win.close_search)
        self.debounce = QTimer(self, singleShot=True, interval=550, timeout=self.run)
        self.status = hud("")
        self.list = QWidget()
        self.lay = vbox(spacing=4)
        self.list.setLayout(self.lay)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(self.list)
        sc.setFrameShape(QFrame.NoFrame)
        self.scroll = sc
        self.rows, self.sel, self.seq = [], -1, 0
        hints = hbox(None, KeyCap("↑↓"), hud("PICK"), 10, KeyCap("ENTER", "lime"), hud("PLAY NOW"), 10,
                     KeyCap("SHIFT ENTER"), hud("QUEUE"), 10, KeyCap("ESC"), hud("CLOSE"), None, spacing=6)
        self.setLayout(vbox(self.box, self.status, sc, hints, spacing=10, margins=(26, 24, 26, 20)))

    def open(self):
        self.box.setFocus()
        self.box.selectAll()
        if not self.rows:
            self.status.setText("TYPE TO SEARCH · RESULTS PLAY AD-FREE IN NEOHUB'S PLAYER")

    def run(self):
        q = self.box.text().strip()
        self.seq += 1
        seq = self.seq
        apps = [a for r in self.win.mo.app_rows for a in r.get("apps", []) if q and q.lower() in a["name"].lower()][:3]
        self.fill(apps, [], searching=bool(q))
        if not q:
            return
        self.status.setText("SEARCHING YOUTUBE…")
        self.win.mo.post("/api/search", {"q": q}, lambda r: seq == self.seq and self.got(apps, r), timeout=30)

    def got(self, apps, r):
        res = (r or {}).get("results") or []
        if not (r or {}).get("ok", True) or (r or {}).get("status"):
            self.status.setText("YOUTUBE DIDN'T ANSWER · TRY AGAIN IN A MOMENT")
        self.fill(apps, res)

    def fill(self, apps, vids, searching=False):
        while self.lay.count():
            w = self.lay.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.rows = []
        if apps:
            self.lay.addWidget(hud("Apps and sites"))
            for a in apps:
                row = SearchResult(self, a, "app")
                self.lay.addWidget(row)
                self.rows.append(row)
        if vids:
            self.lay.addWidget(hud("YouTube · plays ad-free in NeoHub's player"))
            for v in vids:
                row = SearchResult(self, v)
                self.lay.addWidget(row)
                self.rows.append(row)
        self.lay.addStretch(1)
        self.sel = -1
        self.move_sel(1)
        if vids:
            self.status.setText(f"{len(vids)} VIDEOS")
        elif not searching and self.box.text().strip():
            self.status.setText("NOTHING FOUND")
        elif searching:
            self.status.setText("SEARCHING YOUTUBE…")

    def select(self, row):
        self.sel = self.rows.index(row)
        for i, r in enumerate(self.rows):
            r.set_selected(i == self.sel)

    def move_sel(self, d):
        if not self.rows:
            return
        self.sel = max(0, min(len(self.rows) - 1, self.sel + d))
        for i, r in enumerate(self.rows):
            r.set_selected(i == self.sel)
        self.scroll.ensureWidgetVisible(self.rows[self.sel])

    def enter(self, shift):
        if 0 <= self.sel < len(self.rows):
            row = self.rows[self.sel]
            if shift and row.kind == "video":
                self.queue(row.item)
            else:
                row.go()

    def play(self, item):
        self.win.cast(item["url"], item.get("title", ""))
        self.win.close_search()

    def queue(self, item):
        sub = item.get("channel") or ""
        self.win.mo.post("/api/queue", {"op": "add", "url": item["url"], "title": item.get("title", ""), "sub": sub,
                                        "dur": item.get("dur")},
                         lambda r: (self.win.say({"message": f"Added to the queue · {item.get('title', '')[:40]}"}),
                                    self.win.mo.poll()))

    def here(self, item):
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        QDesktopServices.openUrl(QUrl(item["url"]))

    def open_app(self, item):
        self.win.pages["apps"].launch(item["name"])
        self.win.close_search()


class DropOverlay(QWidget):
    """Dragging something over the window: two zones, Play now and Add to the queue."""

    def __init__(self, parent):
        super().__init__(parent)
        self.hot, self.what = "play", ""
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hide()

    def zones(self):
        r = QRectF(self.rect())
        w, h = min(760, r.width() - 80), 300
        x, y = (r.width() - w) / 2, (r.height() - h) / 2
        return QRectF(x, y, w * 0.58, h), QRectF(x + w * 0.58 + 16, y, w * 0.42 - 16, h)

    def track(self, pos, shift):
        play, queue = self.zones()
        hot = "queue" if (shift or queue.contains(pos)) else "play"
        if hot != self.hot:
            self.hot = hot
            self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(0, 0, 0, 205))
        for r, name, sub, key in ((self.zones()[0], "PLAY ON THE TV", "Links, YouTube, video pages, video files", "play"),
                                  (self.zones()[1], "ADD TO THE QUEUE", "Or hold Shift", "queue")):
            hot = key == self.hot
            if hot:
                glow(p, r, 22, T.LIME, 0.8, 6, 2)
            pen = QPen(qc(T.LIME if hot else T.LINE2), 2, Qt.DashLine)
            pen.setDashPattern([4, 3])
            p.setPen(pen)
            p.setBrush(qc("#050805", 235))
            p.drawRoundedRect(r, 22, 22)
            T.draw_icon(p, "drop" if key == "play" else "queue", QRectF(r.center().x() - 26, r.top() + 64, 52, 52),
                        T.LIME if hot else T.GREY)
            p.setFont(T.font("pixel", 24 if key == "play" else 18, spacing=3))
            p.setPen(qc(T.LIME if hot else T.GREY))
            p.drawText(QRectF(r.left(), r.top() + 136, r.width(), 40), Qt.AlignCenter, name)
            p.setFont(T.font("ui", 14))
            p.setPen(qc(T.GREY))
            p.drawText(QRectF(r.left() + 20, r.top() + 182, r.width() - 40, 24), Qt.AlignCenter, sub)
            if hot and self.what:
                p.setFont(T.font("mono", 13, spacing=1))
                p.setPen(qc(T.MINT))
                fm = QFontMetrics(p.font())
                p.drawText(QRectF(r.left() + 20, r.top() + 222, r.width() - 40, 24), Qt.AlignCenter,
                           fm.elidedText(self.what, Qt.ElideMiddle, int(r.width() - 40)))


class TypeBar(Card):
    """Type on the TV: letters go straight to the TV's text box as you type."""

    def __init__(self, win):
        super().__init__("focus", 14)
        self.win = win
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("Type here, it appears on the TV as you go")
        self.edit.setStyleSheet("QLineEdit { border: 0; background: transparent; font-size: 17px; }")
        self.prev = ""
        self.edit.textEdited.connect(self.changed)
        self.edit.installEventFilter(self)
        ic = QLabel()
        ic.setPixmap(T.pix("kb", T.LIME, 22))
        self.setLayout(hbox(ic, self.edit, KeyCap("ENTER", "lime"), hud("SEND"), KeyCap("ESC"), hud("DONE"),
                            spacing=10, margins=(18, 6, 14, 6)))
        self.setFixedHeight(60)
        self.hide()

    def open(self):
        self.prev = ""
        self.edit.clear()
        self.show()
        self.raise_()
        self.edit.setFocus()

    def changed(self, text):
        a, b = self.prev, text
        i = 0
        while i < min(len(a), len(b)) and a[i] == b[i]:
            i += 1
        if len(a) - i:
            self.win.mo.post("/api/type", {"key": "backspace", "times": len(a) - i})
        if b[i:]:
            self.win.mo.post("/api/type", {"text": b[i:]})
        self.prev = text

    def eventFilter(self, obj, e):
        if e.type() == QEvent.KeyPress:
            if e.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.win.mo.post("/api/type", {"key": "enter"})
                self.win.strip.flash("ENTER")
                self.close_bar()
                return True
            if e.key() == Qt.Key_Escape:
                self.close_bar()
                return True
        return False

    def close_bar(self):
        self.hide()
        self.win.setFocus()


class CursorPad(QWidget):
    """M: the laptop's touchpad moves the TV's cursor. The real cursor hides and stays put."""

    def __init__(self, win):
        super().__init__(win.body)
        self.win = win
        self.dx = self.dy = self.wheel = 0
        self.flush_t = QTimer(self, interval=30, timeout=self.flush)
        self.setMouseTracking(True)
        self.hide()

    def start(self):
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self.setCursor(Qt.BlankCursor)
        self.center = self.mapToGlobal(self.rect().center())
        QCursor.setPos(self.center)
        self.grabMouse()
        self.grabKeyboard()
        self.flush_t.start()
        self.win.strip.set_mode("cursor")

    def stop(self):
        self.releaseMouse()
        self.releaseKeyboard()
        self.flush_t.stop()
        self.hide()
        self.win.strip.set_mode("normal")

    def mouseMoveEvent(self, e):
        g = e.globalPosition().toPoint()
        self.dx += g.x() - self.center.x()
        self.dy += g.y() - self.center.y()
        if g != self.center:
            QCursor.setPos(self.center)

    def mousePressEvent(self, e):
        self.flush()
        self.win.mo.post("/api/pointer", {"click": "right" if e.button() == Qt.RightButton else "left"})
        self.win.strip.flash("CLICK")

    def wheelEvent(self, e):
        self.wheel += 1 if e.angleDelta().y() > 0 else -1

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Escape, Qt.Key_M):
            self.stop()

    def flush(self):
        if self.dx or self.dy or self.wheel:
            d = {"dx": max(-400, min(400, int(self.dx * 1.6))), "dy": max(-400, min(400, int(self.dy * 1.6))),
                 "wheel": max(-10, min(10, self.wheel))}
            self.dx = self.dy = self.wheel = 0
            self.win.mo.post("/api/pointer", d)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 120))
        p.setPen(QPen(qc(T.LIME, 120), 2))
        p.drawRect(QRectF(self.rect()).adjusted(1, 1, -1, -1))


# ---------------------------------------------------------------- setup
class SetupPage(QWidget):
    paired = Signal()

    def __init__(self, win):
        super().__init__()
        self.win, self.mo = win, win.mo
        self.found = ""
        card = Card("glass", 20)
        card.setFixedWidth(620)
        self.status = Chip("Looking for NeonMo on your Wi-Fi…", "off")
        self.addr = QLineEdit()
        self.addr.setPlaceholderText("Or type NeonMo's address, for example 192.168.1.209")
        self.find_b = Button("Find NeonMo", "search")
        self.find_b.clicked.connect(self.find)
        self.code = QLineEdit()
        self.code.setPlaceholderText("6-digit code from the TV")
        self.code.setMaxLength(6)
        self.code.setFixedWidth(220)
        self.code.returnPressed.connect(self.pair)
        self.pair_b = Button("Pair Midi", "link", kind="primary")
        self.pair_b.clicked.connect(self.pair)
        self.msg = body("", 14, T.ALERT)
        card.setLayout(vbox(
            label("NEON HUB", "pixel", 40, T.LIME), body("Control your TV from Midi. First, find NeonMo and pair once.", 16),
            12, hud("1 · Find NeonMo"), hbox(self.status, None), hbox(self.addr, self.find_b, spacing=10), 12,
            hud("2 · Pair"),
            body("On the TV, open Settings › Network & devices › Pair a phone (or run neo phone pair on NeonMo). "
                 "Type the 6-digit code it shows.", 14),
            hbox(self.code, self.pair_b, None, spacing=10), self.msg, spacing=10, margins=(36, 32, 36, 32)))
        self.setLayout(vbox(None, hbox(None, card, None), None))

    def start(self):
        if self.mo.addr:
            self.addr.setText(self.mo.addr)
        self.find()

    def find(self):
        typed = self.addr.text().strip()
        self.status.set("Looking for NeonMo on your Wi-Fi…", "off")
        self.find_b.setEnabled(False)
        if typed:
            a = typed if ":" in typed else typed + ":8780"
            from .mo import hello
            self.mo.pool.submit(lambda: self.mo.answer.emit(self.got, hello(a, 2)))
        else:
            self.mo.find(self.got)

    def got(self, addr):
        self.find_b.setEnabled(True)
        if addr:
            self.found = addr
            self.addr.setText(addr)
            self.status.set(f"Found NeonMo at {addr}", "ok")
            self.code.setFocus()
        else:
            self.status.set("NeonMo isn't answering. Is Midi on the same Wi-Fi?", "warn")

    def pair(self):
        code = "".join(c for c in self.code.text() if c.isdigit())
        addr = self.found or self.addr.text().strip()
        if addr and ":" not in addr:
            addr += ":8780"
        if len(code) != 6 or not addr:
            self.msg.setText("Find NeonMo first, then type the 6 digits the TV shows.")
            return
        self.pair_b.setEnabled(False)
        self.msg.setText("")
        self.mo.pair(addr, code, self.done)

    def done(self, r):
        self.pair_b.setEnabled(True)
        if r.get("ok"):
            self.paired.emit()
        else:
            self.msg.setText(r.get("error") or ("That code didn't work. Check the TV and try again."
                                                if r.get("reachable") else "NeonMo isn't answering."))


# ---------------------------------------------------------------- the window
class Window(QMainWindow):
    def __init__(self, mo, files):
        super().__init__()
        self.mo, self.files = mo, files
        s = settings()
        self.prefs = {k: (type(v)(s.value(k, v)) if not isinstance(v, bool) else s.value(k, v) in (True, "true", 1))
                      for k, v in PREFS.items()}
        self.state = {}
        self.sam_on, self.sam_left, self.sam_used_input = False, 0, False
        self.last_key = (0, 0.0)
        self.setWindowTitle("NeoHub")
        self.setWindowIcon(T.app_icon())
        self.resize(1280, 800)
        self.setMinimumSize(960, 640)
        self.setAcceptDrops(True)

        root = QWidget(objectName="root")
        self.setCentralWidget(root)
        # title strip
        self.wm = label("NEON HUB", "pixel", 20, T.LIME)
        self.c_mo = Chip("NeonMo", "off")
        self.c_tv = Chip("TV", "off")
        self.c_max = Chip("NeonMax", "off")
        self.upd = Button("Update", "refresh", kind="primary")
        self.upd.hide()
        strip = QWidget()
        strip.setFixedHeight(52)
        strip.setLayout(hbox(self.wm, hud("on Midi"), None, self.upd, self.c_tv, self.c_max, self.c_mo, spacing=10,
                             margins=(22, 0, 16, 0)))
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {T.LINE1};")
        # sidebar
        self.nav = {}
        side = QWidget()
        side.setFixedWidth(240)
        sl = vbox(spacing=4, margins=(14, 16, 14, 16))
        self.mach = Chip("NeonMo", "off")
        sl.addWidget(self.mach)
        sl.addSpacing(10)
        for key, icon, text, k in (("tv", "tv", "On the TV", "1"), ("apps", "apps", "Apps", "2"),
                                   ("music", "music", "Music", "3"), ("max", "pc", "NeonMax", "4"),
                                   ("settings", "gear", "Settings", "5")):
            b = SideItem(icon, text, k)
            b.clicked.connect(lambda _=False, key=key: self.go(key))
            self.nav[key] = b
            sl.addWidget(b)
        sl.addStretch(1)
        self.pwr = Button("TV power", "power", key="P", tip="Turn the TV on or off (P)")
        self.pwr.clicked.connect(self.tv_power)
        sl.addWidget(self.pwr)
        sl.addSpacing(8)
        tip = Card("surface", 14)
        tip.setLayout(vbox(hud("Drop to play"), body("Drag a link or a video file onto this window.", 13),
                           margins=(14, 12, 14, 12)))
        sl.addWidget(tip)
        side.setLayout(sl)
        sideline = QFrame()
        sideline.setFixedWidth(1)
        sideline.setStyleSheet(f"background: {T.LINE1};")
        # pages
        self.stack = QStackedWidget()
        from .music import Music
        from .upnext import UpNext
        self.upnext = UpNext(mo)                 # the TV's video queue, all of it
        self.music = Music(mo)                   # Navidrome: on the TV or here on Midi
        self.music.said.connect(self.say)
        self.pages = {"tv": OnTvPage(mo, self), "apps": AppsPage(mo, self), "music": MusicPage(mo, self), "max": MaxPage(mo, self),
                      "settings": SettingsPage(mo, self)}
        for p in self.pages.values():
            self.stack.addWidget(p)
        self.setup = SetupPage(self)
        self.setup.paired.connect(self.paired)
        self.stack.addWidget(self.setup)
        self.pages["tv"].search.connect(self.open_search)
        self.strip = KeyStrip()
        self.typebar = TypeBar(self)
        right = QWidget()
        rl = vbox(self.stack, self.typebar, self.strip, spacing=0)
        self.typebar_wrap = rl
        right.setLayout(rl)
        self.body = QWidget()
        self.body.setLayout(hbox(side, sideline, right, spacing=0))
        root.setLayout(vbox(strip, line, self.body, spacing=0))

        # floating things
        self.toast = Toast(self.body)
        self.dim = Dimmer(self.body)
        self.dim.hide()
        self.dim.clicked.connect(self.close_search)
        self.search = SearchSheet(self)
        self.search.hide()
        self.sam = SamsungSheet(self)
        self.sam.hide()
        self.drop = DropOverlay(self.body)
        self.cursorpad = CursorPad(self)
        self.sam_timer = QTimer(self, interval=1000, timeout=self.sam_tick)

        mo.state.connect(self.render)
        mo.link.connect(self.link)
        mo.unpaired.connect(self.show_setup)
        mo.on_pixel = self.pixel_ready
        QApplication.instance().installEventFilter(self)
        self.go("tv")

    # ---- pages
    def go(self, key):
        if key in self.pages:
            for k, b in self.nav.items():
                b.setChecked(k == key)
            self.stack.setCurrentWidget(self.pages[key])
            self.mo.set_rate(1000)

    def show_setup(self):
        self.stack.setCurrentWidget(self.setup)
        for b in self.nav.values():
            b.setChecked(False)
        self.setup.start()

    def paired(self):
        self.say({"message": "Midi is paired with NeonMo"})
        self.mo.ok = None
        self.mo.start(1000)
        self.go("tv")

    def pixel_ready(self):
        """NeoPixel arrived from NeonMo: redraw everything with it."""
        from .widgets import refresh_pixel
        refresh_pixel()
        for w in self.findChildren(QWidget):
            w.update()

    # ---- state
    def render(self, s):
        self.state = s
        tv = s.get("tv") or {}
        self.c_mo.set("NeonMo", "ok")
        self.mach.set("NeonMo · connected", "ok")
        mx = s.get("max") or {}
        if mx.get("setup"):
            short = (mx.get("short") or "").strip() or ("answering" if mx.get("pi") else "not answering")
            self.c_max.set(f"NeonMax {short.lower()}"[:28], "ok" if mx.get("level") in ("ok", "good", None) and mx.get("pi")
                           else ("warn" if mx.get("level") in ("warn", "bad", "error") else "off"))
            self.c_max.show()
        else:
            self.c_max.hide()
        m = s.get("media")
        self.c_tv.set("Samsung TV app" if tv.get("tvapp") else
                      ("TV · playing" if m and m.get("playing") else "TV · " + (tv.get("name") or "")[:22]), "ok")
        for p in self.pages.values():
            p.render(s)

    def link(self, ok):
        if not ok:
            self.c_mo.set("NeonMo not answering", "warn")
            self.mach.set("NeonMo · not answering", "warn")
            self.c_tv.set("TV", "off")

    def say(self, r):
        if isinstance(r, dict) and r.get("message"):
            self.toast.show_notice(r["message"], r.get("sub", ""), r.get("mark", "NEO"))

    def volume(self, step):
        self.mo.post("/api/volume", {"step": step}, lambda r: isinstance(r, dict) and r.get("volume") and
                     self.pages["tv"].render({**self.state, "volume": r["volume"]}))
        self.strip.flash("+" if step > 0 else "−")

    def cast(self, url, title="", queue=False):
        if queue:
            self.mo.post("/api/queue", {"op": "add", "url": url, "title": title, "play_if_idle": True},
                         lambda r: (self.say({"message": "Added to the queue" if r.get("ok") else
                                              (r.get("message") or "Couldn't add it")}), self.mo.poll()))
        else:
            self.say({"message": "Sending it to the TV…", "sub": title or url})
            self.mo.post("/api/cast", {"url": url, "title": title}, lambda r: (self.say(r), QTimer.singleShot(1500, self.mo.poll)),
                         timeout=70)
        self.go("tv")

    # ---- Samsung keys
    def samsung_mode(self, on, first=None):
        if on == self.sam_on:
            if on and first:
                self.samsung_key(first)
            return
        self.sam_on = on
        self.close_search()
        if on:
            self.sam_used_input = False
            self.sam_left = self.prefs["samsung_secs"]
            self.place_floating()
            self.sam.show()
            self.sam.raise_()
            self.sam_timer.start()
            self.strip.set_mode("samsung", self.sam_left)
            self.sam.set_left(self.sam_left, self.prefs["samsung_secs"])
            if first:
                self.samsung_key(first)
        else:
            self.sam.hide()
            self.sam_timer.stop()
            self.strip.set_mode("normal")
            self.mo.post("/api/samsung", {"done": True, "back_to_mo": not self.sam_used_input})
        self.update()

    def tv_power(self):
        """The TV's power button: on if it's off, off if it's on (the same as the phone's)."""
        self.mo.post("/api/tvpower")
        self.strip.flash("P")
        self.toast.show_notice("TV power", "Switching the TV on or off", "TV")
        QTimer.singleShot(2500, self.mo.poll)

    def samsung_key(self, key):
        if key == "power":
            self.mo.post("/api/tvpower")
        else:
            self.mo.post("/api/samsung", {"key": key})
        if key in ("input", "home"):
            self.sam_used_input = True                  # it may stay on a TV app: don't pull it back
        self.strip.flash({"ok": "ENTER", "return": "BKSP"}.get(key, key.upper()))
        self.sam_left = self.prefs["samsung_secs"]
        self.sam.set_left(self.sam_left, self.prefs["samsung_secs"])
        self.strip.set_mode("samsung", self.sam_left)

    def sam_tick(self):
        self.sam_left -= 1
        if self.sam_left <= 0:
            self.samsung_mode(False)
            return
        self.sam.set_left(self.sam_left, self.prefs["samsung_secs"])
        self.strip.set_mode("samsung", self.sam_left)

    # ---- search
    def open_search(self):
        if self.sam_on:
            self.samsung_mode(False)
        self.place_floating()
        self.dim.show()
        self.dim.raise_()
        self.search.show()
        self.search.raise_()
        self.search.open()

    def close_search(self):
        if self.search.isVisible():
            self.search.hide()
            self.dim.hide()
            self.setFocus()

    def place_floating(self):
        b = self.body.rect()
        self.dim.setGeometry(b)
        w = min(820, b.width() - 300)
        self.search.setGeometry(240 + (b.width() - 240 - w) // 2, 28, w, min(640, b.height() - 56))
        self.sam.move(b.width() - self.sam.width() - 16, b.height() - self.sam.height() - 60)
        self.drop.setGeometry(b)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.place_floating()

    def paintEvent(self, e):
        super().paintEvent(e)

    # ---- keys: anywhere in the window, unless you're typing in a box
    def eventFilter(self, obj, e):
        if e.type() != QEvent.KeyPress or not self.isActiveWindow():
            return False
        fw = QApplication.focusWidget()
        if isinstance(fw, (QLineEdit, QTextEdit)) and fw.isVisible():
            return False
        if self.cursorpad.isVisible() or self.stack.currentWidget() is self.setup:
            return False
        return self.key(e)

    def key(self, e):
        k, mods = e.key(), e.modifiers()
        ctrl = bool(mods & Qt.ControlModifier)
        now = time.monotonic()
        if e.isAutoRepeat() and now - self.last_key[1] < 0.09:      # held arrows: smooth, never a pile-up
            return True
        self.last_key = (k, now)
        arrows = {Qt.Key_Up: "up", Qt.Key_Down: "down", Qt.Key_Left: "left", Qt.Key_Right: "right"}
        if ctrl and k == Qt.Key_K:
            self.open_search()
            return True
        if k == Qt.Key_Escape and self.search.isVisible():
            self.close_search()
            return True
        if k == Qt.Key_Tab:
            self.samsung_mode(not self.sam_on)
            return True
        if self.sam_on:
            sam = {**arrows, Qt.Key_Return: "ok", Qt.Key_Enter: "ok", Qt.Key_Backspace: "return",
                   Qt.Key_Escape: "return"}
            if k in sam:
                self.samsung_key(sam[k])
                return True
            return False
        if ctrl or mods & Qt.AltModifier:
            return False
        if k in arrows:
            self.mo.press(arrows[k])
            self.strip.flash({"up": "↑", "down": "↓", "left": "←", "right": "→"}[arrows[k]])
            return True
        simple = {Qt.Key_Return: ("a", "ENTER"), Qt.Key_Enter: ("a", "ENTER"), Qt.Key_Backspace: ("b", "BKSP"),
                  Qt.Key_H: ("home", "H"), Qt.Key_G: ("guide", "G")}
        if k in simple:
            self.mo.press(simple[k][0])
            self.strip.flash(simple[k][1])
            if simple[k][0] in ("home", "guide"):
                QTimer.singleShot(1200, self.mo.poll)
            return True
        tvp = self.pages["tv"]
        if k == Qt.Key_Space:
            if tvp.mode in ("video", "music"):
                tvp.toggle()
            else:
                self.mo.press("start")
            self.strip.flash("SPACE")
            return True
        if k in (Qt.Key_J, Qt.Key_L):
            tvp.skip(None, -10 if k == Qt.Key_J else 10)
            self.strip.flash("J" if k == Qt.Key_J else "L")
            return True
        if k == Qt.Key_C:
            self.mo.media("subs", cb=self.say)
            self.strip.flash("C")
            return True
        if k == Qt.Key_F:
            self.mo.media("full")
            self.strip.flash("F")
            return True
        if k in (Qt.Key_Plus, Qt.Key_Equal, Qt.Key_Minus, Qt.Key_Underscore):
            self.volume(5 if k in (Qt.Key_Plus, Qt.Key_Equal) else -5)
            return True
        if k == Qt.Key_Slash:
            self.typebar.open()
            return True
        if k == Qt.Key_P:
            self.tv_power()
            return True
        if k == Qt.Key_M:
            self.cursorpad.start()
            return True
        pages = {Qt.Key_1: "tv", Qt.Key_2: "apps", Qt.Key_3: "music", Qt.Key_4: "max", Qt.Key_5: "settings"}
        if k in pages:
            self.go(pages[k])
            return True
        return False

    # ---- drag and drop
    def _dropped(self, md):
        files = [u.toLocalFile() for u in md.urls() if u.isLocalFile() and os.path.isfile(u.toLocalFile())]
        links = [u.toString() for u in md.urls() if u.scheme() in ("http", "https")]
        if not links and md.hasText() and md.text().strip().startswith("http"):
            links = [md.text().strip().split()[0]]
        return files, links

    def dragEnterEvent(self, e):
        files, links = self._dropped(e.mimeData())
        if files or links:
            e.acceptProposedAction()
            self.drop.what = os.path.basename(files[0]) if files else links[0]
            self.place_floating()
            self.drop.show()
            self.drop.raise_()
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        self.drop.track(self.body.mapFrom(self, e.position().toPoint()),
                        bool(QApplication.keyboardModifiers() & Qt.ShiftModifier))
        e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self.drop.hide()

    def dropEvent(self, e):
        self.drop.hide()
        files, links = self._dropped(e.mimeData())
        queue = self.drop.hot == "queue"
        e.acceptProposedAction()
        items = [(self.files.share(f, self.mo.addr), os.path.basename(f)) for f in files] + [(l, "") for l in links]
        items = [(u, t) for u, t in items if u]
        if files and not any(u for u, _ in items):
            self.say({"message": "Couldn't share that file", "sub": "Windows may have blocked it: allow NeoHub on private networks"})
        for i, (url, title) in enumerate(items):
            self.cast(url, title, queue=queue or i > 0)

    # ---- the window
    def closeEvent(self, e):
        if self.prefs["tray"] and QApplication.instance().property("tray_ok"):
            e.ignore()
            self.hide()
            if not self.prefs["tray_told"]:
                self.set_pref("tray_told", True)
                tray = getattr(QApplication.instance(), "tray_obj", None)
                tray and tray.notify("NeoHub is still in the tray", "Media keys and the mini-player keep working.")
            self.mo.set_rate(3000)
        else:
            QApplication.instance().quit()

    def showEvent(self, e):
        super().showEvent(e)
        self.mo.set_rate(1000)
        from . import winplat
        winplat.dark_title(self)

    def set_pref(self, k, v):
        self.prefs[k] = v
        settings().setValue(k, v)
        if k == "startup":
            from . import winplat
            winplat.set_startup(v)
        if k == "media_keys":
            app = QApplication.instance()
            mk = getattr(app, "mediakeys_obj", None)
            if mk:
                mk.enable(v)
