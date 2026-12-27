"""The tray: a dot that shows how NeonMo is (lime dot fine, hollow ring asleep or away, orange needs a look),
and the widget when you click it (videos, Up next, music)."""
import time

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QAction, QCursor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QLineEdit, QMenu, QSystemTrayIcon, QVBoxLayout, QWidget

from . import theme as T
from .mo import settings
from .musicpage import NowCard, SongRow, WhereSwitch, scroll_of
from .musicpage import clear as clear_layout
from .pages import Elided
from .upnext import QueueList, find_link, thumb
from .widgets import Art, Button, Card, Chip, Track, body, clock, glow, hbox, hud, label, qc, vbox


class Popover(QWidget):
    """The widget: what's on the TV, Up next (add a link, scroll them all) and Navidrome music (on the TV or
    here on Midi). Click the tray dot; 📌 keeps it on top of other windows, and you can drag it by its top."""

    def __init__(self, mo, win):
        super().__init__(None, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.mo, self.win = mo, win
        self.music = win.music
        self.pinned, self.drag = False, None
        self.setFixedWidth(380)
        self.chip = Chip("NeonMo", "off")
        self.pin = Button("", "pin", kind="mini", tip="Keep it on top of other windows")
        self.pin.setFixedWidth(32)
        self.pin.clicked.connect(self.toggle_pin)
        self.close_b = Button("", "x", kind="mini", tip="Close")
        self.close_b.setFixedWidth(32)
        self.close_b.clicked.connect(self.hide)
        self.t_vid = Button("Videos", "tv", kind="tab")
        self.t_mus = Button("Music", "music", kind="tab")
        self.t_vid.clicked.connect(lambda: self.tab("videos"))
        self.t_mus.clicked.connect(lambda: self.tab("music"))

        # ---- videos: the TV, the add box, Up next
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
        vd = Button("", "minus", kind="mini", tip="TV quieter")
        vu = Button("", "plus", kind="mini", tip="TV louder")
        vd.clicked.connect(lambda: self.win.volume(-5))
        vu.clicked.connect(lambda: self.win.volume(5))
        self.vol = label("", "mono", 12, T.GREY)
        self.card.setLayout(vbox(hbox(self.art, vbox(self.tag, self.title, self.sub, spacing=1), self.play, spacing=12),
                                 hbox(b10, self.track, f10, 8, vd, self.vol, vu, spacing=6), spacing=10,
                                 margins=(12, 12, 12, 12)))
        self.box = QLineEdit()
        self.box.setPlaceholderText("Paste a link, or search YouTube")
        self.box.setFixedHeight(40)
        self.box.returnPressed.connect(self.add)
        addb = Button("Add", kind="primary")
        addb.clicked.connect(self.add)
        self.qhead = hud("Up next")
        self.q_clear = Button("", "x", kind="mini", tip="Clear Up next")
        self.q_clear.setFixedWidth(32)
        self.q_clear.clicked.connect(win.upnext.clear)
        self.q_next = Button("", "next", kind="mini", tip="Play the next one now")
        self.q_next.setFixedWidth(32)
        self.q_next.clicked.connect(lambda: win.upnext.next(self.win.say))
        self.q_pause = Button("Pause", "pause", kind="mini", tip="Up next waits: nothing more starts by itself")
        self.q_pause.clicked.connect(lambda: win.upnext.toggle())
        self.results = QWidget()                    # YouTube results for words typed in the box
        self.rbox = QVBoxLayout(self.results)
        self.rbox.setContentsMargins(0, 0, 0, 0)
        self.rbox.setSpacing(2)
        self.results.hide()
        self.qlist = QueueList(win.upnext, compact=True)
        self.qlist.setFixedHeight(286)
        win.upnext.changed.connect(self.qcount)
        self.videos = QWidget()
        self.videos.setLayout(vbox(self.card, hbox(self.box, addb, spacing=8), self.results,
                                   hbox(self.qhead, None, self.q_clear, self.q_pause, self.q_next, spacing=6), self.qlist,
                                   spacing=10))

        # ---- music: where it plays, what's playing, search, recently played
        self.now = NowCard(self.music, big=False)
        self.mq = QLineEdit()
        self.mq.setPlaceholderText("Search your music")
        self.mq.setFixedHeight(40)
        self.mq.textChanged.connect(lambda _t: self.mtimer.start())
        self.mtimer = QTimer(self, singleShot=True, interval=350, timeout=self.msearch)
        self.mhead = hud("Played lately")
        shuf = Button("Shuffle all", "refresh", kind="mini")
        shuf.clicked.connect(self.music.shuffle)
        self.mlist_w = QWidget()
        self.mlist = QVBoxLayout(self.mlist_w)
        self.mlist.setContentsMargins(0, 0, 6, 0)
        self.mlist.setSpacing(2)
        self.mlist.setAlignment(Qt.AlignTop)
        self.mscroll = scroll_of(self.mlist_w)
        self.mscroll.setFixedHeight(250)
        self.mus = QWidget()
        self.mus.setLayout(vbox(WhereSwitch(self.music), self.now, self.mq, hbox(self.mhead, None, shuf),
                                self.mscroll, spacing=10))

        openb = Button("Open NeoHub", "tv")
        openb.clicked.connect(self.open_main)
        self.keys = hud("Ctrl Alt Q · adds a copied link")
        self.head = QWidget()
        self.head.setLayout(hbox(label("NEON HUB", "pixel", 16, T.LIME), None, self.chip, self.pin, self.close_b,
                                 spacing=6))
        self.setLayout(vbox(self.head, hbox(self.t_vid, self.t_mus, None, spacing=6), self.videos, self.mus,
                            hbox(openb, None, spacing=8), hbox(None, self.keys, None), spacing=10,
                            margins=(22, 20, 22, 20)))
        self.m, self.at = None, 0.0
        self.recent_loaded = 0.0
        self.tab(settings().value("widget_tab", "videos"))
        QTimer(self, interval=500, timeout=self.tick).start()

    # ---- tabs, pinning, dragging
    def tab(self, t):
        t = "music" if t == "music" else "videos"
        settings().setValue("widget_tab", t)
        self.t_vid.set_selected(t == "videos")
        self.t_mus.set_selected(t == "music")
        self.videos.setVisible(t == "videos")
        self.mus.setVisible(t == "music")
        if t == "music" and time.monotonic() - self.recent_loaded > 30 and not self.mq.text().strip():
            self.load_recent()
        QTimer.singleShot(0, self.adjustSize)

    def toggle_pin(self):
        self.pinned = not self.pinned
        pos = self.pos()
        flags = (Qt.Tool | Qt.WindowStaysOnTopHint) if self.pinned else Qt.Popup
        self.setWindowFlags(flags | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.pin.set_selected(self.pinned)
        self.move(pos)
        self.show()

    def mousePressEvent(self, e):
        if self.pinned and e.button() == Qt.LeftButton and e.position().y() < 60:
            self.drag = e.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, e):
        if self.drag is not None:
            self.move(e.globalPosition().toPoint() - self.drag)

    def mouseReleaseEvent(self, e):
        self.drag = None

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(8, 8, -8, -8)
        glow(p, r, 16, "#000000", 2.5, 5, 1.6)
        p.setBrush(qc(T.SURFACE, 248))
        p.setPen(QPen(qc(T.LIME if self.pinned else T.LINE1, 160 if self.pinned else 255), 1))
        p.drawRoundedRect(r, 16, 16)

    # ---- videos
    def qcount(self, items):
        up = self.win.upnext
        self.qhead.setText(f"UP NEXT · {len(items)}" if items else "UP NEXT")
        self.q_clear.setVisible(bool(items))
        self.q_next.setVisible(bool(items))
        self.q_pause.setVisible(bool(items))
        self.q_pause.set_text("Resume" if up.paused else "Pause")
        self.q_pause.set_icon("play" if up.paused else "pause")
        self.q_pause.set_selected(up.paused)

    def add(self):
        text = self.box.text().strip()
        if not text:
            return
        link = find_link(text)
        if link:
            self.box.clear()
            self.win.upnext.add(link, cb=lambda r: self.win.say(
                {"message": "Added to Up next" if r.get("ok") else (r.get("message") or "Couldn't add it"),
                 "sub": r.get("title", "")[:60]}))
            return
        clear_layout(self.rbox)
        self.rbox.addWidget(body("Searching YouTube…", 13))
        self.results.show()
        self.mo.post("/api/search", {"q": text}, lambda d, q=text: self.got_results(q, d), timeout=30)

    def got_results(self, q, d):
        if q != self.box.text().strip():
            return
        clear_layout(self.rbox)
        res = (d or {}).get("results") or [] if isinstance(d, dict) else []
        head = hbox(hud(f"YouTube · {q[:24]}"), None, spacing=6)
        x = Button("", "x", kind="mini", tip="Close the results")
        x.clicked.connect(lambda: (self.results.hide(), self.box.clear(), QTimer.singleShot(0, self.adjustSize)))
        head.addWidget(x)
        hw = QWidget()
        hw.setLayout(head)
        self.rbox.addWidget(hw)
        if not res:
            self.rbox.addWidget(body((d or {}).get("message") or "Nothing found", 13))
        for it in res[:5]:
            row = QWidget()
            art = Art(54, 30, 7)
            art.show_url(thumb(it["url"])) if thumb(it.get("url")) else art.show_stripes()
            t = Elided(it.get("title", ""), "ui", 13, T.MINT, 600)
            sub = Elided(" · ".join(x for x in (it.get("channel") or "", clock(it["dur"]) if it.get("dur") else "") if x),
                         "ui", 12, T.GREY)
            play = Button("", "play", kind="mini", tip="Play it on the TV now")
            play.clicked.connect(lambda _=False, it=it: self.win.cast(it["url"], it.get("title", "")))
            plus = Button("", "plus", kind="mini", tip="Add it to Up next")
            plus.clicked.connect(lambda _=False, it=it: self.win.upnext.add(
                it["url"], it.get("title", ""), it.get("channel", ""),
                cb=lambda r, t=it.get("title", ""): self.win.say({"message": "Added to Up next", "sub": t[:60]})))
            play.setFixedWidth(32)
            plus.setFixedWidth(32)
            row.setLayout(hbox(art, vbox(t, sub, spacing=0), play, plus, spacing=6, margins=(0, 2, 0, 2)))
            self.rbox.addWidget(row)
        QTimer.singleShot(0, self.adjustSize)

    def toggle(self):
        if self.m and self.m.get("kind") == "video":
            self.mo.media("playpause", cb=lambda _r: QTimer.singleShot(500, self.mo.poll))
        else:
            self.mo.post("/api/music", {"cmd": "playpause"}, lambda _r: QTimer.singleShot(500, self.mo.poll))

    def skip(self, n):
        if self.m and self.m.get("kind") == "video":
            self.mo.media("seek", n, cb=lambda _r: QTimer.singleShot(600, self.mo.poll))

    # ---- music
    def load_recent(self):
        self.recent_loaded = time.monotonic()
        self.mhead.setText("PLAYED LATELY")
        self.music.recent(self.got_recent)

    def got_recent(self, d):
        if self.mq.text().strip():
            return
        clear_layout(self.mlist)
        items = [i for i in ((d or {}).get("items") or []) if i.get("kind") in ("album", "playlist", "artist")]
        if not items:
            self.mlist.addWidget(body("Nothing played yet. Search above, or open Music in NeoHub.", 13))
        for it in items[:12]:
            self.mlist.addWidget(self.album_row({"id": it.get("source"), "name": it.get("title", ""),
                                                 "artist": (it.get("sub") or "").split(" · ")[0],
                                                 "cover": it.get("cover", "")}))

    def album_row(self, al):
        row = QWidget()
        art = Art(40, 40, 8)
        art.show_url(self.music.raw(al["cover"]), fallback_mark="Music") if al.get("cover") else art.show_mark("Music")
        t = Elided(al.get("name", ""), "ui", 13, T.MINT, 600)
        sub = Elided(al.get("artist", ""), "ui", 12, T.GREY)
        play = Button("", "play", kind="mini", tip="Play it (on the TV or here, as chosen above)")
        play.clicked.connect(lambda _=False, al=al: self.play_album(al))
        play.setFixedWidth(32)
        row.setLayout(hbox(art, vbox(t, sub, spacing=0), play, spacing=10, margins=(0, 3, 0, 3)))
        return row

    def play_album(self, al):
        aid = str(al.get("id") or "")
        if aid.startswith("ar:"):
            aid_all = aid
            self.music.album(aid_all, lambda r: self.music.play((r or {}).get("songs") or [], 0, aid, al.get("name", "")))
        else:
            self.music.album(aid, lambda r: self.music.play((r or {}).get("songs") or [], 0, aid, al.get("name", "")))

    def msearch(self):
        q = self.mq.text().strip()
        if len(q) < 2:
            self.load_recent()
            return
        self.mhead.setText("FOUND")
        self.music.search(q, lambda d, q=q: self.got_msearch(q, d))

    def got_msearch(self, q, d):
        if q != self.mq.text().strip():
            return
        clear_layout(self.mlist)
        d = d if isinstance(d, dict) else {}
        songs, albums = d.get("songs") or [], d.get("albums") or []
        for i, s in enumerate(songs[:8]):
            row = SongRow(i + 1, s, show_album=True)
            row.clicked.connect(lambda _=False, i=i: self.music.play(songs, i, "", ""))
            self.mlist.addWidget(row)
        for al in albums[:6]:
            self.mlist.addWidget(self.album_row(al))
        if not (songs or albums):
            self.mlist.addWidget(body("Nothing found", 13))

    # ---- showing it
    def open_main(self):
        if not self.pinned:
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
        if self.pinned and self.isVisible():
            self.raise_()
            self.activateWindow()
            return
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
        self.showMessage(title, text, T.app_icon("plain"), 5000)


class QuickNotice(QWidget):
    """A small notice in the corner of the screen (over other apps): what Ctrl+Alt+Q just did, with
    Play now instead / Undo. It goes away by itself after 8 seconds."""

    def __init__(self, win):
        super().__init__(None, Qt.Tool | Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.win = win
        self.setFixedWidth(380)
        self.art = Art(64, 36, 8)
        self.tag = hud("", lime=True)
        self.title = Elided("", "ui", 15, T.MINT, 600)
        self.now = Button("Play now instead", "play", kind="mini")
        self.undo = Button("Undo", "back", kind="mini")
        self.now.clicked.connect(self.play_now)
        self.undo.clicked.connect(self.take_back)
        self.btns = QWidget()
        self.btns.setLayout(hbox(self.now, self.undo, None, spacing=8))
        self.setLayout(vbox(hbox(self.art, vbox(self.tag, self.title, spacing=1), spacing=12), self.btns,
                            spacing=10, margins=(22, 18, 22, 18)))
        self.timer = QTimer(self, singleShot=True, interval=8000, timeout=self.hide)
        self.index, self.url = -1, ""

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(8, 8, -8, -8)
        glow(p, r, 16, T.LIME, 0.35, 5, 1.6)
        p.setBrush(qc(T.SURFACE, 250))
        p.setPen(QPen(qc(T.LIME, 120), 1))
        p.drawRoundedRect(r, 16, 16)

    def say(self, tag, title, url="", index=-1):
        self.tag.setText(tag)
        self.title.set(title)
        self.url, self.index = url, index
        self.btns.setVisible(index >= 0)
        if thumb(url):
            self.art.show_url(thumb(url))
        else:
            self.art.show_mark("NEO")
        self.adjustSize()
        geo = QGuiApplication.primaryScreen().availableGeometry()
        self.move(geo.right() - self.width() - 4, geo.bottom() - self.height() - 4)
        self.show()
        self.raise_()
        self.timer.start()

    def play_now(self):
        if self.index >= 0:
            self.win.upnext.play_now(self.index)
        self.hide()

    def take_back(self):
        if self.index >= 0:
            self.win.upnext.remove(self.index)
        self.hide()


def quick_add(win, notice):
    """Ctrl+Alt+Q: the copied link goes to Up next (its YouTube title looked up first)."""
    text = QGuiApplication.clipboard().text() or ""
    link = find_link(text)
    if not link:
        notice.say("NOTHING TO ADD", "Copy a video link first, then Ctrl+Alt+Q")
        return
    if not win.mo.paired():
        notice.say("NOT CONNECTED", "NeoHub isn't paired with NeonMo yet")
        return
    notice.say("ADDING TO UP NEXT…", link, link)

    def done(r):
        if r.get("ok"):
            notice.say(f"ADDED TO UP NEXT · #{r.get('index', 0) + 1}", r.get("title") or link, link, r.get("index", -1))
        else:
            notice.say("COULDN'T ADD IT", r.get("message") or "NeonMo didn't answer", link)
    win.upnext.add(link, cb=done)
