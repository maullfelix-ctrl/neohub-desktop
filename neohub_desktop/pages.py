"""The pages: On the TV, Apps, Music, Settings."""
import re
import time
import urllib.parse

from PySide6.QtCore import QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFontMetrics, QGuiApplication
from PySide6.QtWidgets import (QFrame, QGridLayout, QLabel, QLineEdit, QScrollArea, QSizePolicy, QStackedWidget,
                               QWidget)

from . import theme as T
from .mo import settings
from .widgets import (Art, Button, Card, Chip, KeyCap, Led, Picker, Pill, Tile, Toggle, Track, body, clock, hbox,
                      hud, label, ptitle, vbox)


def youtube_id(url):
    u = urllib.parse.urlparse(url or "")
    host = (u.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    if host == "youtu.be":
        v = u.path.strip("/").split("/")[0]
    elif host.endswith("youtube.com"):
        v = (urllib.parse.parse_qs(u.query).get("v") or [""])[0]
        if not v:
            m = re.match(r"/(shorts|live|embed)/([^/?#]+)", u.path)
            v = m.group(2) if m else ""
    else:
        v = ""
    return v if re.fullmatch(r"[A-Za-z0-9_-]{6,20}", v) else ""


def thumb(url):
    v = youtube_id(url)
    return f"https://i.ytimg.com/vi/{v}/mqdefault.jpg" if v else ""


class Elided(QLabel):
    """One line that ends in … when it doesn't fit."""

    def __init__(self, text="", kind="ui", size=15, color=T.MINT, weight=500):
        super().__init__()
        self.full = text
        self.setFont(T.font(kind, size, weight))
        self.setStyleSheet(f"color: {color}; background: transparent;")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumWidth(40)
        self.setText(text)

    def sizeHint(self):
        s = super().sizeHint()
        return QSize(60, s.height())

    def minimumSizeHint(self):
        return QSize(40, super().minimumSizeHint().height())

    def set(self, text):
        if text != self.full:
            self.full = text
            self._fit()

    def resizeEvent(self, e):
        self._fit()

    def _fit(self):
        super().setText(QFontMetrics(self.font()).elidedText(self.full, Qt.ElideRight, max(20, self.width())))

    def setText(self, t):
        self.full = t
        self._fit()


class Row(Card):
    """A setting or list item: icon, title + grey line on the left, the control on the right."""

    def __init__(self, icon, title, sub="", *controls, focus=False):
        super().__init__("focus" if focus else "surface", 14)
        self.setMinimumHeight(64)
        left = []
        if icon:
            ic = QLabel()
            ic.setPixmap(T.pix(icon, T.LIME if focus else T.GREY, 20))
            ic.setFixedWidth(24)
            left.append(ic)
        self.title = label(title, "ui", 16, T.MINT, 600)
        self.sub = body(sub, 13) if sub else None
        col = vbox(self.title, *( [self.sub] if self.sub else []), spacing=2)
        self.setLayout(hbox(*left, col, None, *controls, spacing=14, margins=(18, 10, 16, 10)))


# ================================================================ On the TV
class OnTvPage(QWidget):
    search = Signal()

    def __init__(self, mo, win):
        super().__init__()
        self.mo, self.win = mo, win
        self.mode = None
        self.m, self.mat = None, 0.0
        self.music, self.music_at = {}, 0.0
        self.speeds = [1.0, 1.25, 1.5, 2.0, 0.75]

        self.what = Chip("…", "ok")
        head = hbox(ptitle("On the TV"), None, self.what)

        # hero
        self.hero = Card("glass", 18)
        self.art = Art(172, 172, 16)
        self.tag = hud("", lime=True)
        self.title = Elided("", "ui", 30, T.MINT, 600)
        self.title.setFixedHeight(40)
        self.sub = Elided("", "ui", 15, T.GREY)
        self.track = Track(fat=True, knob=True)
        self.track.seek.connect(self.seek_to)
        self.t_now, self.t_left = label("", "mono", 13, T.GREY), label("", "mono", 13, T.GREY)
        self.note = body("", 14)
        self.times = hbox(self.t_now, None, self.t_left)
        info = vbox(self.tag, self.title, self.sub, 6, self.track, self.times, self.note, None, spacing=4)
        self.hero.setLayout(hbox(self.art, info, spacing=24, margins=(20, 20, 24, 20)))
        self.hero.setFixedHeight(214)

        # controls
        self.g1 = Button(icon="rw", kind="ghost", small="1 min", tip="Back 1 minute")
        self.g2 = Button(icon="b10", kind="ghost", small="J", tip="Back 10 seconds (J)")
        self.play = Button(icon="pause", kind="big", tip="Play or pause (Space)")
        self.g3 = Button(icon="f10", kind="ghost", small="L", tip="Ahead 10 seconds (L)")
        self.g4 = Button(icon="ff", kind="ghost", small="1 min", tip="Ahead 1 minute")
        for b, n in ((self.g1, -60), (self.g2, -10), (self.g3, 10), (self.g4, 60)):
            b.clicked.connect(lambda _=False, n=n, b=b: self.skip(b, n))
        self.play.clicked.connect(self.toggle)
        self.b_subs = Button("Subtitles", "subs", key="C")
        self.b_audio = Button("Audio", "audio")
        self.b_speed = Button("1×", "speed", tip="Playback speed")
        self.b_chap = Button("Chapter", "chap", tip="Next chapter")
        self.b_intro = Button("Skip intro", "skip", tip="Jumps 85 seconds")
        self.b_full = Button("", "full", key="F", tip="Full screen")
        self.b_rw = Button("Rewind", "rw")
        self.b_ff = Button("Fast fwd", "ff")
        self.b_stop = Button("Stop", "stop", tip="Stops and saves your spot")
        self.b_subs.clicked.connect(lambda: self.mo.media("subs", cb=self.win.say))
        self.b_audio.clicked.connect(lambda: self.mo.media("audio", cb=self.win.say))
        self.b_speed.clicked.connect(self.next_speed)
        self.b_chap.clicked.connect(lambda: self.mo.media("chapter", 1, cb=self.win.say))
        self.b_intro.clicked.connect(lambda: self.mo.media("skipintro", cb=self.win.say))
        self.b_full.clicked.connect(lambda: self.mo.media("full"))
        self.b_rw.clicked.connect(lambda: self.mo.media("rewind"))
        self.b_ff.clicked.connect(lambda: self.mo.media("ff"))
        self.b_stop.clicked.connect(self.stop)
        self.extras = [self.b_subs, self.b_audio, self.b_speed, self.b_chap, self.b_intro, self.b_full,
                       self.b_rw, self.b_ff, self.b_stop]
        self.led = Led(16)
        self.vol_n = label("", "mono", 13, T.MINT)
        vdown = Button("", "minus", kind="mini", tip="Volume down (−)")
        vup = Button("", "plus", kind="mini", tip="Volume up (+)")
        vdown.clicked.connect(lambda: self.win.volume(-5))
        vup.clicked.connect(lambda: self.win.volume(5))
        vicon = QLabel()
        vicon.setPixmap(T.pix("vol", T.GREY, 20))
        self.transport = hbox(self.g1, self.g2, self.play, self.g3, self.g4, spacing=10)
        self.vol = hbox(vicon, vdown, self.led, vup, self.vol_n, spacing=8)
        self.ctl_row = QWidget()
        self.ctl_row.setLayout(hbox(self.transport, 18, None, self.vol, spacing=8))
        self.extra_row = QWidget()
        self.extra_row.setLayout(hbox(*self.extras, None, spacing=8))

        # the idle state
        self.idle = Card("dashed", 16)
        self.idle_text = body("Nothing is playing. Open something from Apps, or search with Ctrl+K.", 15)
        b_search = Button("Search", "search", key="Ctrl K")
        b_search.clicked.connect(self.search.emit)
        b_apps = Button("Apps", "apps", key="2")
        b_apps.clicked.connect(lambda: self.win.go("apps"))
        self.idle.setLayout(hbox(self.idle_text, None, b_apps, b_search, spacing=10, margins=(20, 14, 16, 14)))

        # up next + add
        self.qcard = Card("surface", 16)
        self.qhead = hud("Up next")
        self.q_next = Button("Play next", "next", kind="mini")
        self.q_next.clicked.connect(lambda: self.win.upnext.next(self.win.say))
        self.q_clear = Button("Clear", "x", kind="mini")
        self.q_clear.clicked.connect(lambda: self.win.upnext.clear())
        self.q_pause = Button("Pause", "pause", kind="mini", tip="Up next waits: nothing more starts by itself")
        self.q_pause.clicked.connect(lambda: self.win.upnext.toggle(self.queue_said))
        from .upnext import QueueList
        self.qlist = QueueList(self.win.upnext)            # every video lined up, scrollable
        self.qlist.setMinimumHeight(150)
        self.win.upnext.changed.connect(self.render_queue)
        self.qcard.setLayout(vbox(hbox(self.qhead, None, self.q_clear, self.q_pause, self.q_next), 4, self.qlist,
                                  spacing=6, margins=(18, 14, 18, 14)))
        self.add = Card("dashed", 16)
        ic = QLabel()
        ic.setPixmap(T.pix("drop", T.LIME, 28))
        b2 = Button("Search YouTube", "search", key="Ctrl K")
        b2.clicked.connect(self.search.emit)
        self.add.setLayout(vbox(None, hbox(None, ic, None), 6,
                                body("Drop a link, a YouTube video or a video file on this window to play it on the "
                                     "TV. Hold Shift to add it to the queue instead.", 14), 8, hbox(None, b2, None), None,
                                spacing=4, margins=(24, 14, 24, 14)))
        self.qtimer_rows = []
        lower = QWidget()
        lower.setLayout(hbox(self.qcard, self.add, spacing=16))
        self.qcard.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.add.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self.setLayout(vbox(head, self.hero, self.ctl_row, self.extra_row, self.idle, lower, spacing=16,
                            margins=(32, 24, 32, 18)))
        self.tick = QTimer(self, interval=250, timeout=self.update_time)
        self.tick.start()
        self.render({})

    # ---- what's on
    def render(self, s):
        tv = s.get("tv") or {}
        m = s.get("media")
        music = s.get("music") or {}
        name = tv.get("name") or "…"
        self.what.set((m.get("where") if m and m.get("src") != "tv" else
                       ("Samsung TV app · " if tv.get("tvapp") else "") + name), "ok" if s else "off")
        mus_on = bool(music.get("title")) and music.get("state") not in (None, "off")
        mode = "video" if m else ("music" if mus_on else "idle")
        self.m, self.mat = m, s.get("_at", time.monotonic())
        self.music, self.music_at = music, s.get("_at", time.monotonic())
        if mode == "video":
            src = m.get("src")
            tvapp = src == "tv"
            self.tag.setText(("WATCHING · " + {"player": "NEOHUB PLAYER", "web": "WEBSITE", "tv": "SAMSUNG TV APP"}[src]))
            self.title.set(m.get("title") or "")
            self.sub.set(" · ".join(x for x in (m.get("sub") if src != "tv" else "", self.chapter_text(m)) if x))
            if src == "player" and thumb(m.get("path", "")):
                self.art.show_url(thumb(m.get("path")), "YouTube")
            elif src == "player":
                self.art.show_stripes("Video")
            else:
                self.art.show_mark(m.get("where") or "TV", "")
            self.note.setText(f"{m.get('where')} doesn't tell NeonMo the time, so there's no time bar. "
                              f"Skip uses its own steps." if tvapp else "")
            self.note.setVisible(tvapp)
            self.play.set_icon("pause" if m.get("playing") else "play")
            for b in (self.g1, self.g4):
                b.setVisible(not tvapp and bool(m.get("seek")))
            self.g2.small, self.g3.small = ("Back", "Ahead") if tvapp else ("J", "L")
            self.b_subs.setVisible(bool(m.get("subs")))
            self.b_audio.setVisible(src == "player")
            self.b_speed.setVisible(src in ("player", "web"))
            self.b_speed.set_text(f"{m.get('speed') or 1:g}×")
            self.b_chap.setVisible(src == "player" and (m.get("chapters") or 0) > 1)
            self.b_intro.setVisible(src in ("player", "web"))
            self.b_full.setVisible(bool(m.get("full")))
            self.b_rw.setVisible(tvapp)
            self.b_ff.setVisible(tvapp)
            self.b_stop.setVisible(True)
        elif mode == "music":
            self.tag.setText("PLAYING ON THE TV · " + (music.get("site") or "MUSIC").upper())
            self.title.set(music.get("title") or "")
            self.sub.set(" · ".join(x for x in (music.get("artist"), music.get("album")) if x))
            self.art.show_url(music.get("art") or "", "", "Music") if music.get("art") else self.art.show_mark("Music")
            self.note.setVisible(False)
            self.play.set_icon("pause" if music.get("playing") else "play")
            self.g1.set_icon("prev"), self.g4.set_icon("next")
            for b in self.extras:
                b.setVisible(False)
        else:
            self.tag.setText("ON THE TV")
            self.title.set(name if s else "Looking for NeonMo…")
            self.sub.set("Nothing is playing" if s else "")
            self.art.show_mark(name if name not in ("Home screen", "…") else "Neon Hub")
            self.note.setVisible(False)
        if mode != "music":
            self.g1.set_icon("rw"), self.g4.set_icon("ff")
            self.g1.small = self.g4.small = "1 min"
        else:
            self.g1.small = self.g4.small = None
            self.g1.setVisible(True), self.g4.setVisible(True)
        self.g2.setVisible(mode == "video"), self.g3.setVisible(mode == "video")
        self.mode = mode
        self.ctl_row.setVisible(mode != "idle")
        self.extra_row.setVisible(mode == "video")
        self.idle.setVisible(mode == "idle" and bool(s))
        self.track.setVisible(mode != "idle")
        for w in (self.t_now, self.t_left):
            w.setVisible(mode != "idle")
        vol = s.get("volume") or {}
        if vol.get("level") is not None:
            self.led.set_value(vol["level"] / 100)
            self.vol_n.setText("MUTE" if vol.get("muted") else str(vol["level"]))
        self.render_queue(self.win.upnext.items)
        self.update_time()

    @staticmethod
    def chapter_text(m):
        if m.get("chapters") and m.get("chapter") is not None and m["chapters"] > 1:
            return f"chapter {int(m['chapter']) + 1} of {m['chapters']}"
        return ""

    def render_queue(self, q):
        up = self.win.upnext
        self.qhead.setText((f"UP NEXT · {len(q)}" if q else "UP NEXT") + (" · PAUSED" if up.paused and q else ""))
        self.q_next.setVisible(bool(q))
        self.q_clear.setVisible(bool(q))
        self.q_pause.setVisible(bool(q))
        self.q_pause.set_text("Resume" if up.paused else "Pause")
        self.q_pause.set_icon("play" if up.paused else "pause")

    def queue_said(self, r):
        if isinstance(r, dict) and r.get("message") == "unknown":
            self.win.say({"message": "Pausing needs NeoHub 2026.12.23.3 on NeonMo"})
        else:
            self.win.say({"message": "Up next paused" if self.win.upnext.paused else "Up next carries on"})

    def now(self):
        if self.mode == "video" and self.m and self.m.get("time") is not None:
            t = self.m["time"] + ((time.monotonic() - self.mat) * (self.m.get("speed") or 1) if self.m.get("playing") else 0)
            return min(t, self.m["dur"]) if self.m.get("dur") else t, self.m.get("dur")
        if self.mode == "music":
            mu = self.music
            t = mu.get("time")
            if t is None:
                return None, None
            t += (time.monotonic() - self.music_at) if mu.get("playing") else 0
            return min(t, mu.get("dur") or t), mu.get("dur")
        return None, None

    def update_time(self):
        t, dur = self.now()
        tvapp = self.mode == "video" and self.m and self.m.get("src") == "tv"
        self.track.setVisible(self.mode in ("video", "music") and not tvapp and t is not None)
        self.t_now.setVisible(not tvapp and t is not None)
        self.t_left.setVisible(not tvapp and t is not None)
        if t is None:
            return
        self.track.knob = self.mode == "video" and bool(dur) and bool(self.m.get("seek"))
        self.track.set_value(t / dur if dur else 0)
        self.t_now.setText(clock(t) if dur or self.mode == "music" else "LIVE · " + clock(t))
        self.t_left.setText("−" + clock(dur - t) if dur else "")

    # ---- buttons
    def toggle(self):
        if self.mode == "music":
            self.mo.post("/api/music", {"cmd": "playpause"})
            self.music["playing"] = not self.music.get("playing")
            self.play.set_icon("pause" if self.music["playing"] else "play")
        elif self.mode == "video":
            t, _ = self.now()
            self.m["time"], self.mat = t, time.monotonic()
            self.m["playing"] = not self.m.get("playing")
            self.play.set_icon("pause" if self.m["playing"] else "play")
            self.mo.media("playpause", cb=lambda _r: QTimer.singleShot(600, self.mo.poll))

    def skip(self, b, n):
        if self.mode == "music":
            self.mo.post("/api/music", {"cmd": "prev" if n < 0 else "next"}, lambda _r: QTimer.singleShot(800, self.mo.poll))
            return
        if self.mode != "video":
            return
        if self.m.get("src") == "tv":
            n = -10 if n < 0 else 10
        t, _ = self.now()
        if t is not None:
            self.m["time"], self.mat = max(0, t + n), time.monotonic()
        self.mo.media("seek", n, cb=lambda _r: QTimer.singleShot(700, self.mo.poll))
        self.update_time()

    def seek_to(self, frac):
        if self.mode == "video" and self.m and self.m.get("dur"):
            to = frac * self.m["dur"]
            self.m["time"], self.mat = to, time.monotonic()
            self.mo.media("seekto", round(to), cb=lambda _r: QTimer.singleShot(700, self.mo.poll))

    def next_speed(self):
        cur = (self.m or {}).get("speed") or 1.0
        nxt = self.speeds[(min(range(len(self.speeds)), key=lambda i: abs(self.speeds[i] - cur)) + 1) % len(self.speeds)]
        if self.m:
            self.m["speed"] = nxt
        self.b_speed.set_text(f"{nxt:g}×")
        self.mo.media("speed", nxt, cb=lambda _r: QTimer.singleShot(500, self.mo.poll))

    def stop(self):
        if self.mode == "video":
            self.mo.media("stop", cb=lambda _r: QTimer.singleShot(1200, self.mo.poll))
            self.win.say({"message": "Stopping · your spot is saved" if self.m.get("src") != "tv" else "Stopping"})


# ================================================================ Apps
class FlowGrid(QWidget):
    """Tiles in rows that wrap with the window width."""

    def __init__(self, cell=148):
        super().__init__()
        self.cell, self.items = cell, []

    def set_items(self, items):
        for w in self.items:
            w.setParent(None)
            w.deleteLater()
        self.items = items
        for w in items:
            w.setParent(self)
            w.show()
        self.relayout()

    def relayout(self):
        cols = max(1, self.width() // self.cell)
        for i, w in enumerate(self.items):
            w.move((i % cols) * self.cell, (i // cols) * self.cell)
        rows = (len(self.items) + cols - 1) // cols
        self.setMinimumHeight(rows * self.cell)

    def resizeEvent(self, e):
        self.relayout()


class AppsPage(QWidget):
    def __init__(self, mo, win):
        super().__init__()
        self.mo, self.win = mo, win
        self.rows, self.row, self.on_tv = [], None, ""
        self.find = QLineEdit()
        self.find.setPlaceholderText("Find an app or site")
        self.find.setFixedWidth(300)
        self.find.textChanged.connect(self.fill)
        self.pills = QWidget()
        self.pill_lay = hbox(spacing=6)
        self.pills.setLayout(self.pill_lay)
        self.grid = FlowGrid()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.grid)
        scroll.setFrameShape(QFrame.NoFrame)
        self.empty = body("Connecting to NeonMo…", 15)
        self.setLayout(vbox(hbox(ptitle("Apps"), None, self.find), self.pills, self.empty, scroll, spacing=16,
                            margins=(32, 24, 32, 18)))
        mo.apps.connect(self.set_rows)

    def set_rows(self, rows):
        self.rows = [r for r in rows if r.get("apps") and r.get("row") not in ("Settings", "Continue")]
        while self.pill_lay.count():
            w = self.pill_lay.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.pill_btns = []
        for r in self.rows:
            p = Pill(r["row"])
            p.clicked.connect(lambda _=False, n=r["row"]: self.pick(n))
            self.pill_lay.addWidget(p)
            self.pill_btns.append(p)
        self.pill_lay.addStretch(1)
        self.pick(self.row if any(r["row"] == self.row for r in self.rows) else (self.rows[0]["row"] if self.rows else None))

    def pick(self, row):
        self.row = row
        for p in getattr(self, "pill_btns", []):
            p.setChecked(p.text() == (row or "").upper() and not self.find.text())
        self.fill()

    def fill(self):
        q = self.find.text().strip().lower()
        apps = []
        for r in self.rows:
            if q:
                apps += [a for a in r["apps"] if q in a["name"].lower()]
            elif r["row"] == self.row:
                apps = r["apps"]
        for p in getattr(self, "pill_btns", []):
            p.setChecked(p.text() == (self.row or "").upper() and not q)
        tiles = []
        for a in apps:
            t = Tile(a["name"], a.get("kind", ""))
            t.setToolTip(f"{a['name']} · {'Samsung TV app' if a.get('kind') in ('tv', 'tvkey') else 'opens on NeonMo'}")
            t.clicked.connect(lambda _=False, n=a["name"]: self.launch(n))
            t.set_lit(a["name"] == self.on_tv)
            tiles.append(t)
        self.grid.set_items(tiles)
        self.empty.setVisible(not tiles)
        self.empty.setText("Nothing matches. Try another word." if q else "Connecting to NeonMo…")

    def launch(self, name):
        self.win.say({"message": f"Opening {name}"})
        self.mo.post("/api/launch", {"name": name}, lambda _r: QTimer.singleShot(1500, self.mo.poll))

    def render(self, s):
        on = (s.get("tv") or {}).get("name", "")
        if on != self.on_tv:
            self.on_tv = on
            for t in self.grid.items:
                t.set_lit(t.name == on)


# ================================================================ Music
# ================================================================ Settings
class SettingsPage(QWidget):
    def __init__(self, mo, win):
        super().__init__()
        self.mo, self.win = mo, win
        self.secs = ["TV and power", "Keys", "This laptop", "NeonMo", "About"]
        self.nav = []
        navw = QWidget()
        lay = vbox(spacing=4)
        for i, s in enumerate(self.secs):
            b = Button(s, kind="tab")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, i=i: self.pick(i))
            b.setFixedWidth(200)
            self.nav.append(b)
            lay.addWidget(b)
        lay.addStretch(1)
        navw.setLayout(lay)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.tv_page())
        self.stack.addWidget(self.keys_page())
        self.stack.addWidget(self.laptop_page())
        self.stack.addWidget(self.mo_page())
        self.stack.addWidget(self.about_page())
        self.head2 = label("", "ui", 20, T.MINT, 600)
        self.setLayout(vbox(hbox(ptitle("Settings"), label("›", "ui", 22, T.GREY), self.head2, None, spacing=12),
                            hbox(navw, self.stack, spacing=24), spacing=18, margins=(32, 24, 32, 18)))
        self.pick(0)

    def pick(self, i):
        for j, b in enumerate(self.nav):
            b.set_selected(i == j)
        self.stack.setCurrentIndex(i)
        self.head2.setText(self.secs[i])

    @staticmethod
    def page(*rows):
        w = QWidget()
        w.setLayout(vbox(*rows, None, spacing=10))
        return w

    def tv_page(self):
        self.ao_toggle = Toggle(False)
        self.ao_mins = [20, 30, 45, 60, 90, 120]
        self.ao_pick = Picker([f"{m} MIN" for m in self.ao_mins], 2)
        self.ao_toggle.toggled.connect(lambda on: self.mo.post("/api/autooff", {"on": on}, self.ao_saved))
        self.ao_pick.changed.connect(lambda i: self.mo.post("/api/autooff", {"minutes": self.ao_mins[i]}, self.ao_saved))
        self.ao_row = Row("power", "NeonMo turns the TV off when it's idle",
                          "Never while something plays. A notice on the TV a minute before, and any button keeps it on.",
                          self.ao_pick, self.ao_toggle, focus=True)
        self.ao_note = body("", 13, T.ALERT)
        self.ao_note.setVisible(False)
        b_menu = Button("Open the TV's settings", "samsung")
        b_menu.clicked.connect(lambda: self.win.samsung_mode(True, first="menu"))
        sam = Row("samsung", "Samsung's own Auto Power Off",
                  "Turn it off on the TV (General › Power and Energy Saving › Auto Power Off) so it can't "
                  "cut off a movie.", b_menu)
        self.sam_secs = [4, 8, 15, 30]
        self.sam_pick = Picker([f"{s} S" for s in self.sam_secs], self.sam_secs.index(self.win.prefs["samsung_secs"])
                               if self.win.prefs["samsung_secs"] in self.sam_secs else 1)
        self.sam_pick.changed.connect(lambda i: self.win.set_pref("samsung_secs", self.sam_secs[i]))
        back = Row("kb", "Samsung keys go back to NeonMo", "After your last key in Samsung keys mode", self.sam_pick)
        pw = Button("TV power", "power")
        pw.clicked.connect(lambda: self.mo.post("/api/tvpower"))
        power = Row("tv", "Turn the TV on or off", "The same as the remote's power button", pw)
        return self.page(self.ao_row, self.ao_note, sam, back, power)

    def ao_saved(self, r):
        if isinstance(r, dict) and r.get("ok") is False:
            self.win.say({"message": r.get("message") or "Couldn't save that on NeonMo"})
        self.mo.poll()

    def keys_page(self):
        g = QWidget()
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)
        keys = [("↑ ↓ ← →", "Move on the TV"), ("Enter", "A · select"), ("Backspace", "Back"), ("H", "Home"),
                ("G", "Guide"), ("Space", "Play or pause"), ("J  L", "Back or ahead 10 seconds"), ("C", "Subtitles"),
                ("F", "Full screen (websites)"), ("+  −", "Volume"), ("/", "Type on the TV"), ("Ctrl K", "Search"),
                ("M", "Your touchpad is the TV's cursor (Esc to stop)"), ("Tab", "Samsung keys: the TV's own menus"),
("P", "TV power"), ("Ctrl Alt Q", "Copied link to Up next"), ("1 – 5", "Pages")]
        for i, (k, what) in enumerate(keys):
            grid.addWidget(KeyCap(k), i // 2, (i % 2) * 2, Qt.AlignLeft)
            grid.addWidget(body(what, 14, T.MINT), i // 2, (i % 2) * 2 + 1)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        g.setLayout(grid)
        card = Card("surface", 16)
        card.setLayout(vbox(hud("Keys work anywhere in this window, except while you type in a box"), 6, g,
                            margins=(20, 16, 20, 16)))
        self.mk = Toggle(self.win.prefs["media_keys"])
        self.mk.toggled.connect(lambda on: self.win.set_pref("media_keys", on))
        mk = Row("music", "The laptop's media keys control the TV",
                 "Play/pause, next and previous, even with NeoHub in the tray. Volume keys stay with the laptop.", self.mk)
        return self.page(card, mk)

    def laptop_page(self):
        self.st = Toggle(self.win.prefs["startup"])
        self.st.toggled.connect(lambda on: self.win.set_pref("startup", on))
        self.tr = Toggle(self.win.prefs["tray"])
        self.tr.toggled.connect(lambda on: self.win.set_pref("tray", on))
        return self.page(Row("laptop", "Start with Windows", "NeoHub waits in the tray", self.st),
                         Row("x", "Closing the window keeps NeoHub in the tray", "So the media keys and the mini-player "
                             "keep working", self.tr),
                         Row("film", "Videos you drop on the window", "Midi plays them to the TV over your Wi-Fi, so "
                             "keep it on while they play. Windows asks once to allow it on private networks."))

    def mo_page(self):
        self.addr_row = Row("mo", "NeonMo", "address")
        b_find = Button("Find again", "refresh")
        b_find.clicked.connect(self.win.show_setup)
        b_forget = Button("Pair again", "link")
        b_forget.clicked.connect(lambda: (self.mo.forget(), self.win.show_setup()))
        return self.page(self.addr_row, hbox(b_find, b_forget, None))

    def about_page(self):
        from . import __version__
        self.ver = Row("refresh", f"NeoHub for Midi · version {__version__}", "Checks GitHub for a newer version each day")
        b = Button("Check now", "refresh")
        b.clicked.connect(lambda: self.win.updates.check(manual=True))
        self.ver.layout().addWidget(b)
        return self.page(self.ver)

    def render(self, s):
        ao = s.get("autooff") or {}
        if ao:
            self.ao_toggle.blockSignals(True)
            self.ao_toggle.setChecked(bool(ao.get("on")))
            self.ao_toggle.blockSignals(False)
            m = ao.get("minutes") or 45
            self.ao_pick.set_index(min(range(len(self.ao_mins)), key=lambda i: abs(self.ao_mins[i] - m)))
            blind = ao.get("on") and not ao.get("sees_input")
            self.ao_note.setVisible(bool(blind))
            self.ao_note.setText("NeonMo can't see the controller yet, so only phone and laptop presses keep the TV on. "
                                 "Ask Claude to look at it.")
        self.addr_row.sub.setText(f"Connected at {self.mo.addr}" if s else f"Not answering at {self.mo.addr}")


# ================================================================ NeonMax
class MaxPage(QWidget):
    """NeonMax, the gaming PC: is it awake, what's it doing, and the buttons the phone's Max tab has."""

    def __init__(self, mo, win):
        super().__init__()
        self.mo, self.win = mo, win
        self.quit_armed = 0.0
        # the state card: what Max is doing, in words
        self.card = Card("glass", 18)
        self.icon = QLabel()
        self.icon.setPixmap(T.pix("pc", T.LIME, 32))
        self.big = label("Checking", "ui", 22, T.MINT, 600)
        self.sub = body("", 15)
        self.chip = Chip("NeonMax", "off")
        self.card.setLayout(hbox(self.icon, vbox(hud("NeonMax · the gaming PC"), self.big, self.sub, spacing=4), None,
                                 self.chip, spacing=20, margins=(24, 20, 24, 20)))
        # a game is on: its own card, with the two things you'd want
        self.game = Card("surface", 16)
        self.g_name = label("", "ui", 18, T.MINT, 600)
        b_menu = Button("Steam menu", "game")
        b_menu.clicked.connect(lambda: self.act("steammenu", "Steam menu"))
        self.b_quit = Button("Quit game", "x")
        self.b_quit.clicked.connect(self.quit_game)
        gi = QLabel()
        gi.setPixmap(T.pix("game", T.LIME, 24))
        self.game.setLayout(hbox(gi, vbox(hud("Playing on NeonMax", lime=True), self.g_name, spacing=2), None,
                                 b_menu, self.b_quit, spacing=14, margins=(20, 14, 16, 14)))
        # the buttons
        acts = []
        for key, icon, text in (("wake", "sun", "Wake"), ("sleep", "moon", "Sleep"), ("signin", "key", "Sign in"),
                                ("sunshine", "stream", "Restart Sunshine")):
            b = Button(text, icon)
            b.clicked.connect(lambda _=False, k=key, t=text: self.act(k, t))
            acts.append(b)
        # the facts
        self.auto_vals = [10, 20, 30, 60, 0]
        self.auto = Picker(["10 MIN", "20 MIN", "30 MIN", "60 MIN", "NEVER"], 1)
        self.auto.changed.connect(lambda i: self.act("autosleep", "Auto-sleep", self.auto_vals[i]))
        self.r_auto = Row("moon", "Sleeps when nobody's using it", "Never while a game is open", self.auto)
        self.health = label("-", "mono", 13, T.MINT)
        self.r_health = Row("heartbeat", "Health", "", self.health)
        self.kbd = label("-", "mono", 13, T.MINT)
        self.r_kbd = Row("kb", "Max keyboard", "Signs Max in for you (the PIN stays on it)", self.kbd)
        self.care = label("-", "mono", 13, T.MINT)
        self.r_care = Row("mo", "Caretaker on NeonMo", "Wakes Max and watches it", self.care)
        self.build_stream()
        inner = QWidget()
        inner.setLayout(vbox(self.scard, self.warn, self.card, self.game, hbox(*acts, None, spacing=10), 4,
                             self.r_auto, self.r_health, self.r_kbd, self.r_care, None, spacing=12,
                             margins=(0, 0, 10, 0)))
        from .musicpage import scroll_of
        self.setLayout(vbox(ptitle("NeonMax"), scroll_of(inner), spacing=12, margins=(32, 24, 22, 18)))

    # ---- Play on Midi: NeonMax streamed to this laptop (Moonlight)
    def build_stream(self):
        from .stream import MaxStream
        self.st = MaxStream(self.mo)
        self.st.step.connect(self.stepped)
        self.st.finished.connect(self.stream_done)
        s = settings()
        self.scard = Card("focus", 18)
        self.s_go = Button("Stream to Midi", "laptop", kind="primary")
        self.s_go.setFixedHeight(46)
        self.s_go.clicked.connect(self.stream)
        self.s_title = label("Stream NeonMax here", "ui", 22, T.MINT, 600)
        self.s_sub = body("Wakes it, checks Sunshine, then opens Moonlight on this laptop", 14, wrap=False)
        groups = []
        self.s_pick = {}
        for key, title, choices, default in (
                ("app", "Open", [("Desktop", "Desktop"), ("Steam Big Picture", "Steam Big Picture")], "Desktop"),
                ("pic", "Picture", [("screen", "This screen · 60"), ("1080", "1080p · 60"), ("720", "720p · 30")], "screen"),
                ("win", "Window", [("fullscreen", "Full screen"), ("windowed", "Window")], "fullscreen")):
            cur = s.value("stream_" + key, default)
            btns = []
            for val, text in choices:
                b = Button(text, kind="tab")
                b.set_selected(val == cur)
                b.clicked.connect(lambda _=False, key=key, val=val: self.pick(key, val))
                btns.append(b)
                self.s_pick[(key, val)] = b
            groups.append(vbox(hud(title), hbox(*btns, spacing=4), spacing=6))
        self.s_steps = label("", "mono", 12, T.LIME)
        self.s_steps.setWordWrap(True)
        self.s_get = Button("Get Moonlight", "link")
        self.s_get.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://moonlight-stream.org")))
        self.s_find = Button("It's installed: find it", "search")
        self.s_find.clicked.connect(self.find_exe)
        self.s_missing = QWidget()
        self.s_missing.setLayout(hbox(body("Moonlight isn't on this laptop yet (free).", 14, T.ALERT), None,
                                      self.s_get, self.s_find, spacing=8))
        self.s_missing.hide()
        self.scard.setLayout(vbox(
            hbox(vbox(hud("Play on Midi · this laptop", lime=True), self.s_title, self.s_sub, spacing=2), None,
                 self.s_go, spacing=16),
            hbox(groups[0], groups[2], None, spacing=22), hbox(groups[1], None), self.s_steps, self.s_missing,
            spacing=14, margins=(22, 18, 22, 18)))
        self.warn = Card("surface", 14)
        self.warn.alert = True
        self.warn.setLayout(hbox(body("The TV is streaming NeonMax right now. Streaming to Midi takes it over, and the "
                                      "TV goes back home.", 14, T.ALERT), spacing=10, margins=(16, 10, 16, 10)))
        self.warn.hide()

    def pick(self, key, val):
        settings().setValue("stream_" + key, val)
        for (k, v), b in self.s_pick.items():
            if k == key:
                b.set_selected(v == val)

    def stream(self):
        if self.st.busy:
            return self.st.cancel()
        s = settings()
        pic = s.value("stream_pic", "screen")
        if pic == "screen":
            g = QGuiApplication.primaryScreen().size() * QGuiApplication.primaryScreen().devicePixelRatio()
            size, fps = f"{g.width()}x{g.height()}", 60
        else:
            size, fps = ("1920x1080", 60) if pic == "1080" else ("1280x720", 30)
        self.s_missing.hide()
        self.s_go.set_text("Cancel")
        self.st.start(s.value("stream_app", "Desktop"), size, fps, s.value("stream_win", "fullscreen"))

    def stepped(self, done, now):
        bits = [("✓ " if ok else "✕ ") + t for t, ok in done] + ([now] if now else [])
        self.s_steps.setText("  ›  ".join(bits).upper())

    def stream_done(self, ok, why):
        self.s_go.set_text("Stream to Midi")
        if why == "no-moonlight":
            self.s_missing.show()
            self.s_steps.setText("")
            return
        if not ok and why:
            self.s_steps.setText(why.upper())
            self.win.say({"message": "Couldn't stream", "sub": why[:80]})
        elif ok:
            self.win.say({"message": "Moonlight is open", "sub": "NeonMax is streaming to Midi"})

    def find_exe(self):
        from PySide6.QtWidgets import QFileDialog
        f, _ = QFileDialog.getOpenFileName(self, "Find Moonlight.exe", "C:/Program Files", "Moonlight (Moonlight.exe)")
        if f:
            settings().setValue("moonlight_path", f)
            self.s_missing.hide()
            self.s_steps.setText("FOUND MOONLIGHT · PRESS STREAM TO MIDI")

    def act(self, action, said, value=None):
        body_ = {"action": action}
        if value is not None:
            body_["value"] = value
        self.win.toast.show_notice(said, "Asking NeonMax", "MAX")
        self.mo.post("/api/max", body_, lambda r: (self.win.say(r), self.mo.poll()))

    def quit_game(self):
        now = time.monotonic()
        if now - self.quit_armed > 4:
            self.quit_armed = now
            self.b_quit.setText("Again to quit")
            QTimer.singleShot(4000, lambda: self.b_quit.setText("Quit game"))
            return
        self.quit_armed = 0
        self.b_quit.setText("Quit game")
        self.act("quitgame", "Closing the game")

    def render(self, s):
        x = s.get("max") or {}
        if not x.get("setup"):
            self.big.setText("Not set up")
            self.sub.setText("Run neo max setup on NeonMo")
            self.chip.set("NeonMax", "off")
            self.card.set_mode("surface")
            self.game.hide()
            return
        self.big.setText(x.get("short") or "")
        self.card.set_mode("glass" if x.get("level") == "ok" else "surface")
        self.sub.setText(x.get("text") or "")
        lvl = x.get("level") or "off"
        self.chip.set({"ok": "Ready", "busy": "Busy", "bad": "Trouble"}.get(lvl, "Asleep"),
                      {"ok": "ok", "busy": "warn", "bad": "warn"}.get(lvl, "off"))
        tv = s.get("tv") or {}
        game = tv.get("name", "") if (tv.get("stream") or tv.get("kind") == "game") else ""
        self.warn.setVisible(bool(tv.get("stream")))
        self.s_go.set_text("Cancel" if self.st.busy else ("Take it over" if tv.get("stream") else "Stream to Midi"))
        self.game.setVisible(bool(game))
        self.g_name.setText(game)
        a = x.get("autosleep")
        if a is not None:
            self.auto.blockSignals(True)
            self.auto.set_index(self.auto_vals.index(a) if a in self.auto_vals else 1)
            self.auto.blockSignals(False)
        self.health.setText(x.get("health") or "-")
        self.kbd.setText(x.get("keyboard") or "-")
        self.care.setText("Answering" if x.get("pi") else "Not answering")
