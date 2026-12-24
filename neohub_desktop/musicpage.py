"""Music: your Navidrome library on NeonMo, played on the TV or here on Midi, and moved between them."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPainter, QPen
from PySide6.QtCore import QRectF
from PySide6.QtWidgets import (QAbstractButton, QFrame, QGridLayout, QLineEdit, QScrollArea,
                               QStackedWidget, QVBoxLayout, QWidget)

from . import theme as T
from .widgets import Art, Button, Card, Track, body, clock, glow, hbox, hud, label, ptitle, qc, vbox

KINDS = (("newest", "Albums"), ("artists", "Artists"), ("playlists", "Playlists"), ("frequent", "Most played"))


def elided(text, kind="ui", size=15, color=T.MINT, weight=500):
    from .pages import Elided
    return Elided(text, kind, size, color, weight)


class AlbumCard(QAbstractButton):
    """A cover with its name and artist under it; lime outline on hover."""

    def __init__(self, music, item, size=150):
        super().__init__()
        self.item, self.hover = item, False
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFixedSize(size + 12, size + 58)
        self.art = Art(size, size, 14, self)
        self.art.move(6, 6)
        if item.get("cover"):
            self.art.show_url(music.raw(item["cover"]), fallback_mark=item.get("name", "")[:12])
        else:
            self.art.show_mark(item.get("name", "")[:12] or "Music")
        self.art.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.t = elided(item.get("name", ""), "ui", 14, T.MINT, 600)
        self.s = elided(item.get("artist", ""), "ui", 12, T.GREY)
        for i, w in enumerate((self.t, self.s)):
            w.setParent(self)
            w.setFixedWidth(size)
            w.move(6, size + 12 + i * 20)
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setToolTip(f"{item.get('name', '')} · {item.get('artist', '')}")

    def enterEvent(self, e):
        self.hover = True
        self.update()

    def leaveEvent(self, e):
        self.hover = False
        self.update()

    def paintEvent(self, _e):
        if not self.hover:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.art.geometry()).adjusted(-3, -3, 3, 3)
        glow(p, r, 16, T.LIME, 0.5, 4, 1.4)
        p.setPen(QPen(qc(T.LIME), 2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, 16, 16)


class SongRow(QAbstractButton):
    """One song: number (▶ when it's the one playing), title, artist · album, length."""

    def __init__(self, n, song, on=False, show_album=False):
        super().__init__()
        self.on, self.hover = on, False
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFixedHeight(46)
        num = label("▶" if on else str(n), "mono", 13, T.LIME if on else T.GREY)
        num.setFixedWidth(28)
        t = elided(song.get("title", ""), "ui", 14, T.LIME if on else T.MINT, 600)
        bits = [song.get("artist", "")] + ([song.get("album", "")] if show_album else [])
        s = elided(" · ".join(b for b in bits if b), "ui", 12, T.GREY)
        d = label(clock(song.get("duration") or 0), "mono", 12, T.GREY)
        for w in (num, t, s, d):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setLayout(hbox(num, vbox(t, s, spacing=0), d, spacing=12, margins=(10, 2, 14, 2)))

    def enterEvent(self, e):
        self.hover = True
        self.update()

    def leaveEvent(self, e):
        self.hover = False
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self.on:
            p.setBrush(qc(T.LIME, 26))
            p.setPen(QPen(qc(T.LIME, 110), 1))
        elif self.hover:
            p.setBrush(qc(T.SURFACE))
            p.setPen(QPen(qc(T.LINE2), 1))
        else:
            return
        p.drawRoundedRect(r, 12, 12)


def scroll_of(widget):
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    sa.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
    sa.setWidget(widget)
    return sa


def clear(layout):
    while layout.count():
        it = layout.takeAt(0)
        if it.widget():
            it.widget().deleteLater()


class WhereSwitch(QWidget):
    """On the TV | On Midi: where music plays. Switching while a song plays moves it, same spot."""

    def __init__(self, music):
        super().__init__()
        self.music = music
        self.tv = Button("On the TV", "tv", kind="tab")
        self.here = Button("On Midi", "laptop", kind="tab")
        self.tv.clicked.connect(lambda: music.move_to("tv"))
        self.here.clicked.connect(lambda: music.move_to("midi"))
        self.setLayout(hbox(self.tv, self.here, spacing=6))
        music.changed.connect(self.draw)
        self.draw()

    def draw(self):
        self.tv.set_selected(self.music.where == "tv")
        self.here.set_selected(self.music.where == "midi")


class NowCard(Card):
    """What's playing (on the TV or on Midi): cover, song, time bar you can click, ⏮ ⏯ ⏭, stop, Midi volume."""

    def __init__(self, music, big=True):
        super().__init__("glass", 18 if big else 14)
        self.music, self.big = music, big
        a = 112 if big else 56
        self.art = Art(a, a, 14 if big else 10)
        self.tag = hud("", lime=True)
        self.title = elided("", "ui", 24 if big else 15, T.MINT, 600)
        self.sub = elided("", "ui", 14 if big else 12, T.GREY)
        self.track = Track(fat=big, knob=True)
        self.track.seek.connect(self.seek)
        self.t_now, self.t_left = label("", "mono", 12, T.GREY), label("", "mono", 12, T.GREY)
        self.prev = Button(icon="prev", kind="mini" if not big else "ghost", tip="Previous")
        self.play = Button(icon="pause", kind="round", tip="Play or pause")
        self.next = Button(icon="next", kind="mini" if not big else "ghost", tip="Next")
        self.stop = Button("", "stop", kind="mini", tip="Stop")
        self.prev.clicked.connect(lambda: music.skip(-1))
        self.next.clicked.connect(lambda: music.skip(1))
        self.play.clicked.connect(music.toggle)
        self.stop.clicked.connect(music.stop)
        self.vd = Button("", "minus", kind="mini", tip="Quieter on Midi")
        self.vu = Button("", "plus", kind="mini", tip="Louder on Midi")
        self.vol = label("", "mono", 12, T.GREY)
        self.vd.clicked.connect(lambda: music.set_volume(music.volume() - 0.1))
        self.vu.clicked.connect(lambda: music.set_volume(music.volume() + 0.1))
        self.volrow = QWidget()
        self.volrow.setLayout(hbox(self.vd, self.vol, self.vu, spacing=4))
        ctl = hbox(self.prev, self.play, self.next, None, self.volrow, self.stop, spacing=8)
        if big:
            info = vbox(self.tag, self.title, self.sub, 6, self.track, hbox(self.t_now, None, self.t_left), 4, ctl,
                        None, spacing=2)
            self.setLayout(hbox(self.art, info, spacing=22, margins=(16, 14, 20, 14)))
            self.setFixedHeight(188)
        else:
            self.setLayout(vbox(hbox(self.art, vbox(self.tag, self.title, self.sub, spacing=1), spacing=12),
                                self.track, hbox(self.t_now, None, self.t_left), ctl, spacing=6,
                                margins=(12, 12, 12, 10)))
        self.dur, self.cur_id = 0, None
        music.changed.connect(self.draw)
        QTimer(self, interval=500, timeout=self.tick).start()
        self.draw()

    def seek(self, frac):
        if self.dur:
            self.music.seek(frac * self.dur)

    def draw(self):
        c = self.music.current()
        s = c.get("song") or {}
        on = c["playing"]
        self.play.setEnabled(on)
        for b in (self.prev, self.next, self.stop):
            b.setEnabled(on)
        self.volrow.setVisible(c["where"] == "midi" and on)
        self.vol.setText(f"{round(self.music.volume() * 100)}")
        if not on:
            self.tag.setText("NAVIDROME · " + ("PLAYS ON MIDI" if self.music.where == "midi" else "PLAYS ON THE TV"))
            self.title.set("Nothing playing")
            self.sub.set("Pick an album, a playlist or a song")
            self.art.show_mark("Music")
            self.play.set_icon("play")
            self.dur, self.cur_id = 0, None
            self.tick()
            return
        where = "ON MIDI" if c["where"] == "midi" else "ON THE TV"
        self.tag.setText(f"{where} · {c.get('index', 0) + 1} OF {c.get('count') or 1}")
        self.title.set(s.get("title", ""))
        self.sub.set(" · ".join(x for x in (s.get("artist"), s.get("album")) if x))
        if s.get("id") != self.cur_id:
            self.cur_id = s.get("id")
            if s.get("cover"):
                self.art.show_url(self.music.raw(s["cover"]), fallback_mark="Music")
            else:
                self.art.show_mark("Music")
        self.play.set_icon("play" if c["paused"] else "pause")
        self.dur = s.get("duration") or 0
        self.tick()

    def tick(self):
        c = self.music.current()
        if not c["playing"]:
            self.track.set_value(0)
            self.t_now.setText("")
            self.t_left.setText("")
            return
        t = c["time"]
        d = self.dur
        self.track.set_value(t / d if d else 0)
        self.t_now.setText(clock(t))
        self.t_left.setText("−" + clock(max(0, d - t)) if d else "")


class MusicPage(QWidget):
    def __init__(self, mo, win):
        super().__init__()
        self.mo, self.win = mo, win
        self.music = win.music
        self.kind = "newest"
        self.album_item, self.album_songs = None, []
        self.loaded = False
        # top: title, where it plays, search
        self.q = QLineEdit()
        self.q.setPlaceholderText("Search songs, albums, artists")
        self.q.setFixedWidth(300)
        self.q.setFixedHeight(38)
        self.q.textChanged.connect(self.typed)
        self.qtimer = QTimer(self, singleShot=True, interval=300, timeout=self.search)
        head = hbox(ptitle("Music"), None, WhereSwitch(self.music), 10, self.q, spacing=8)
        self.now = NowCard(self.music, big=True)
        # the library: kinds, then a grid of covers
        self.kbtn = {}
        kinds = []
        for k, name in KINDS:
            b = Button(name, kind="tab")
            b.clicked.connect(lambda _=False, k=k: self.show_kind(k))
            self.kbtn[k] = b
            kinds.append(b)
        shuf = Button("Shuffle all", "refresh", kind="mini")
        shuf.clicked.connect(self.music.shuffle)
        self.libhead = hbox(*kinds, None, shuf, spacing=6)
        self.grid_w = QWidget()
        self.grid = QGridLayout(self.grid_w)
        self.grid.setContentsMargins(0, 4, 0, 4)
        self.grid.setSpacing(10)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.lib = scroll_of(self.grid_w)
        # an album / playlist / artist
        self.album_w = QWidget()
        self.a_art = Art(132, 132, 14)
        self.a_name = elided("", "ui", 24, T.MINT, 600)
        self.a_sub = elided("", "ui", 14, T.GREY)
        b_back = Button("Back", "back", kind="mini")
        b_back.clicked.connect(self.back)
        self.b_tv = Button("Play on the TV", "tv", kind="primary")
        self.b_here = Button("Play on Midi", "laptop")
        self.b_tv.clicked.connect(lambda: self.play_album(0, "tv"))
        self.b_here.clicked.connect(lambda: self.play_album(0, "midi"))
        self.a_tag = hud("Album", lime=True)
        ahead = hbox(self.a_art, vbox(b_back, None, self.a_tag, self.a_name, self.a_sub, 8,
                                      hbox(self.b_tv, self.b_here, None, spacing=8), spacing=2), spacing=20)
        self.songs_w = QWidget()
        self.songs = QVBoxLayout(self.songs_w)
        self.songs.setContentsMargins(0, 0, 6, 0)
        self.songs.setSpacing(2)
        self.album_w.setLayout(vbox(ahead, 6, scroll_of(self.songs_w), spacing=6))
        # search results
        self.res_w = QWidget()
        self.res = QVBoxLayout(self.res_w)
        self.res.setContentsMargins(0, 0, 6, 0)
        self.res.setSpacing(4)
        self.res.setAlignment(Qt.AlignTop)
        libpage = QWidget()
        libpage.setLayout(vbox(self.libhead, self.lib, spacing=8))
        self.stack = QStackedWidget()
        self.stack.addWidget(libpage)
        self.stack.addWidget(self.album_w)
        self.stack.addWidget(scroll_of(self.res_w))
        self.setLayout(vbox(head, self.now, self.stack, spacing=14, margins=(32, 24, 32, 18)))
        self.music.changed.connect(self.mark_playing)
        self.show_kind("newest", fetch=False)

    # ---- the library
    def showEvent(self, e):
        super().showEvent(e)
        if not self.loaded and self.mo.paired():
            self.loaded = True
            self.show_kind(self.kind)

    def render(self, s):
        pass                                        # (Music keeps itself up to date)

    def show_kind(self, k, fetch=True):
        self.kind = k
        for kk, b in self.kbtn.items():
            b.set_selected(kk == k)
        self.stack.setCurrentIndex(0)
        if not fetch:
            return
        clear(self.grid)
        self.grid.addWidget(body("Loading…", 14), 0, 0)
        self.music.lib(k, self.got_lib)

    def got_lib(self, d):
        clear(self.grid)
        items = (d or {}).get("albums") if isinstance(d, dict) else None
        if not items:
            msg = (d or {}).get("error") if isinstance(d, dict) else ""
            self.grid.addWidget(body(msg or "Nothing here yet. Is Navidrome set up on NeonMo? (neo media music setup)",
                                     14), 0, 0)
            return
        cols = max(1, (self.lib.viewport().width() - 10) // 172) if self.lib.viewport().width() > 200 else 5
        for i, it in enumerate(items):
            c = AlbumCard(self.music, it)
            c.clicked.connect(lambda _=False, it=it: self.open(it))
            self.grid.addWidget(c, i // cols, i % cols)

    # ---- an album, a playlist, an artist
    def open(self, it, all_songs=False):
        self.album_item = it
        self.album_songs = []
        self.a_name.set(it.get("name", ""))
        self.a_sub.set(it.get("artist", ""))
        if it.get("cover"):
            self.a_art.show_url(self.music.raw(it["cover"]), fallback_mark="Music")
        else:
            self.a_art.show_mark(it.get("name", "")[:12] or "Music")
        clear(self.songs)
        self.songs.addWidget(body("Loading…", 14))
        self.stack.setCurrentIndex(1)
        aid = str(it.get("id", ""))
        if aid.startswith("ar:") and not all_songs:
            self.a_tag.setText("ARTIST")
            self.b_tv.hide()
            self.b_here.hide()
            self.music.artist(aid, self.got_artist)
        else:
            self.a_tag.setText("PLAYLIST" if aid.startswith("pl:") else "ALL SONGS" if aid.startswith("ar:") else "ALBUM")
            self.b_tv.show()
            self.b_here.show()
            self.music.album(aid, self.got_album)

    def got_artist(self, d):
        clear(self.songs)
        albums = (d or {}).get("albums") or []
        it = self.album_item
        allb = SongRow("▶", {"title": "All songs", "artist": f"{(d or {}).get('songs') or ''} songs"})
        allb.clicked.connect(lambda: self.open({**it, "name": it.get("name", ""), "artist": "All songs"}, True))
        self.songs.addWidget(allb)
        for al in albums:
            r = SongRow("›", {"title": al.get("name", ""), "artist": " · ".join(
                str(x) for x in (al.get("year"), f"{al.get('songs')} songs" if al.get("songs") else "") if x),
                "duration": 0})
            r.clicked.connect(lambda _=False, al=al: self.open(al))
            self.songs.addWidget(r)
        self.songs.addStretch(1)

    def got_album(self, d):
        clear(self.songs)
        self.album_songs = (d or {}).get("songs") or []
        if not self.album_songs:
            self.songs.addWidget(body("Couldn't open it", 14))
            return
        total = sum(s.get("duration") or 0 for s in self.album_songs)
        self.a_sub.set(" · ".join(x for x in (self.album_item.get("artist", ""),
                                               f"{len(self.album_songs)} songs", clock(total)) if x))
        self.draw_songs()

    def draw_songs(self):
        clear(self.songs)
        playing = self.music.current()
        pid = (playing.get("song") or {}).get("id") if playing["playing"] else None
        for i, s in enumerate(self.album_songs):
            r = SongRow(i + 1, s, on=s.get("id") == pid)
            r.clicked.connect(lambda _=False, i=i: self.play_album(i))
            self.songs.addWidget(r)
        self.songs.addStretch(1)

    def play_album(self, i, where=None):
        if where:
            self.music.set_where(where)
        it = self.album_item or {}
        self.music.play(self.album_songs, i, str(it.get("id", "")), it.get("name", ""))
        QTimer.singleShot(900, self.draw_songs)

    def mark_playing(self):
        if self.stack.currentIndex() == 1 and self.album_songs:
            self.draw_songs()

    def back(self):
        if self.q.text().strip():
            self.stack.setCurrentIndex(2)
        else:
            self.stack.setCurrentIndex(0)
            if not self.grid.count() or not self.loaded:
                self.show_kind(self.kind)

    # ---- search
    def typed(self, _t):
        if len(self.q.text().strip()) >= 2:
            self.qtimer.start()
        else:
            self.stack.setCurrentIndex(0)

    def search(self):
        q = self.q.text().strip()
        if len(q) < 2:
            return
        clear(self.res)
        self.res.addWidget(body("Searching…", 14))
        self.stack.setCurrentIndex(2)
        self.music.search(q, lambda d, q=q: self.got_search(q, d))

    def got_search(self, q, d):
        if q != self.q.text().strip():
            return
        clear(self.res)
        d = d if isinstance(d, dict) else {}
        songs, albums, artists = d.get("songs") or [], d.get("albums") or [], d.get("artists") or []
        if songs:
            self.res.addWidget(hud("Songs"))
            for i, s in enumerate(songs[:10]):
                r = SongRow(i + 1, s, show_album=True)
                r.clicked.connect(lambda _=False, i=i: self.music.play(songs, i, "", ""))
                self.res.addWidget(r)
        if albums or artists:
            self.res.addWidget(hud("Albums and artists"))
            row = QWidget()
            g = QGridLayout(row)
            g.setContentsMargins(0, 0, 0, 0)
            g.setSpacing(10)
            g.setAlignment(Qt.AlignLeft)
            for i, it in enumerate(albums[:6] + [{**a, "artist": "Artist"} for a in artists[:4]]):
                c = AlbumCard(self.music, it, 120)
                c.clicked.connect(lambda _=False, it=it: self.open(it))
                g.addWidget(c, i // 6, i % 6)
            self.res.addWidget(row)
        if not (songs or albums or artists):
            self.res.addWidget(body("Nothing found", 14))
