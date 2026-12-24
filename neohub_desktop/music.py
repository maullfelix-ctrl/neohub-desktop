"""Your Navidrome music, through NeonMo: browse it, play it on the TV or here on Midi, and move it between them
at the same spot. The laptop never sees Navidrome's sign-in: NeonMo hands out songs and covers under this
laptop's own pairing key (/api/m/... and /api/mraw/...), the same way the phone app does."""
import time
import urllib.parse

from PySide6.QtCore import QObject, QTimer, QUrl, Signal

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
except ImportError:                       # (a build without sound: play on the TV only)
    QAudioOutput = QMediaPlayer = None

from .mo import settings


class Music(QObject):
    changed = Signal()              # something to redraw: the TV's song, this laptop's song, where
    said = Signal(dict)             # {"message": ...} for a notice

    def __init__(self, mo):
        super().__init__()
        self.mo = mo
        self.where = "midi" if settings().value("music_where", "tv") == "midi" else "tv"
        self.tv = {"playing": False}                    # the TV's player (NeonMo's music service)
        self.tv_at = time.monotonic()
        self.q = {"songs": [], "index": 0, "source": "", "name": ""}    # this laptop's own list
        self.player = self.out = None
        if QMediaPlayer:
            self.player = QMediaPlayer(self)
            self.out = QAudioOutput(self)
            self.out.setVolume(float(settings().value("music_volume", 0.8)))
            self.player.setAudioOutput(self.out)
            self.player.mediaStatusChanged.connect(self._status)
            self.player.playbackStateChanged.connect(lambda _s: self.changed.emit())
            self.player.errorOccurred.connect(lambda _e, why: self.said.emit(
                {"message": "Midi couldn't play that song", "sub": why[:80]}))
        self._seek_to = 0.0
        self.timer = QTimer(self, interval=1500, timeout=self.poll_tv)
        self.timer.start()
        mo.link.connect(lambda ok: ok and self.poll_tv())

    # ------------------------------------------------------------ addresses
    def raw(self, url):
        """A cover or song address from NeonMo, with this laptop's key (NeonMo checks it)."""
        if not url or not self.mo.addr:
            return ""
        if url.startswith("http"):
            return url
        return f"http://{self.mo.addr}{url}{'&' if '?' in url else '?'}k={urllib.parse.quote(self.mo.key)}"

    def stream(self, song):
        return self.raw("/api/mraw/stream?id=" + urllib.parse.quote(str(song.get("id", ""))))

    # ------------------------------------------------------------ the library
    def get(self, what, cb):
        """what: 'music/list?type=newest', 'music/album?id=...', 'music/search?q=...', 'recent' ..."""
        self.mo.call("GET", "/api/m/" + what, None, cb, timeout=40)

    def lib(self, kind, cb):
        self.get("music/list?type=" + kind, cb)

    def album(self, aid, cb):
        self.get("music/album?id=" + urllib.parse.quote(str(aid)), cb)

    def artist(self, aid, cb):
        self.get("music/artist?id=" + urllib.parse.quote(str(aid)), cb)

    def search(self, q, cb):
        self.get("music/search?q=" + urllib.parse.quote(q), cb)

    def recent(self, cb):
        self.get("recent", cb)

    # ------------------------------------------------------------ what's playing, wherever it is
    def here_playing(self):
        return bool(self.player and self.q["songs"] and self.player.source().isValid()
                    and self.player.mediaStatus() not in (QMediaPlayer.NoMedia, QMediaPlayer.EndOfMedia))

    def tv_time(self):
        t = self.tv.get("time") or 0
        if self.tv.get("playing") and not self.tv.get("paused"):
            t += time.monotonic() - self.tv_at
        return t

    def current(self):
        """{'where', 'song', 'paused', 'time', 'playing'} for whichever is playing (here first if chosen)."""
        here = self.here_playing()
        if (self.where == "midi" and here) or (here and not self.tv.get("playing")):
            return {"where": "midi", "song": self.q["songs"][self.q["index"]], "playing": True,
                    "paused": self.player.playbackState() != QMediaPlayer.PlayingState,
                    "time": self.player.position() / 1000.0, "index": self.q["index"], "count": len(self.q["songs"])}
        if self.tv.get("playing"):
            return {"where": "tv", "song": self.tv.get("song") or {}, "playing": True,
                    "paused": bool(self.tv.get("paused")), "time": self.tv_time(),
                    "index": self.tv.get("index") or 0, "count": len(self.tv.get("queue") or [])}
        return {"where": self.where, "playing": False, "song": {}, "paused": True, "time": 0}

    def poll_tv(self):
        if not self.mo.paired():
            return

        def got(d):
            if isinstance(d, dict) and "playing" in d:
                old = (self.tv.get("playing"), self.tv.get("paused"), (self.tv.get("song") or {}).get("id"))
                self.tv, self.tv_at = d, time.monotonic()
                if old != (d.get("playing"), d.get("paused"), (d.get("song") or {}).get("id")):
                    self.changed.emit()
        self.get("music/state", got)

    # ------------------------------------------------------------ playing
    def set_where(self, w):
        self.where = "midi" if w == "midi" else "tv"
        settings().setValue("music_where", self.where)
        self.changed.emit()

    def play(self, songs, index=0, source="", name="", start=0.0):
        """Plays a list where it's set to play (the TV or Midi): one place at a time."""
        if not songs:
            return
        if self.where == "midi" and self.player:
            if self.tv.get("playing"):
                self.get("music/cmd?cmd=stop", lambda r: self._tv(r))
            self._here(songs, index, source, name, start)
            return
        if self.here_playing():
            self.player.stop()

        def done(r):
            ok = isinstance(r, dict) and r.get("ok")
            self.said.emit({"message": "Playing on the TV" if ok else "The TV didn't answer"})
            QTimer.singleShot(600, self.poll_tv)
        self.mo.call("POST", "/api/m/music/play", {"songs": songs, "index": index, "source": source, "name": name,
                                                   "start": start or 0}, done, timeout=40)

    def shuffle(self):
        if self.where == "midi" and self.player:
            # a random 50 from NeonMo, played here
            self.get("music/list?type=random", lambda d: self._play_albums_random(d))
            return
        self.get("music/shuffle", lambda r: (self.said.emit({"message": "Shuffling on the TV"}),
                                             QTimer.singleShot(600, self.poll_tv)))

    def _play_albums_random(self, d):
        albums = (d or {}).get("albums") or []
        if albums:
            a = albums[0]
            self.album(a["id"], lambda r: self.play((r or {}).get("songs") or [], 0, a["id"], a.get("name", "")))

    def _here(self, songs, index, source, name, start=0.0):
        self.q = {"songs": list(songs), "index": max(0, min(index, len(songs) - 1)), "source": source, "name": name}
        self._load(start)

    def _load(self, start=0.0):
        s = self.q["songs"][self.q["index"]]
        self._seek_to = float(start or 0)
        self.player.setSource(QUrl(self.stream(s)))
        self.player.play()
        self.changed.emit()

    def _status(self, st):
        if st == QMediaPlayer.LoadedMedia and self._seek_to:
            self.player.setPosition(int(self._seek_to * 1000))
            self._seek_to = 0
        if st == QMediaPlayer.EndOfMedia:
            if self.q["index"] < len(self.q["songs"]) - 1:
                self.q["index"] += 1
                self._load()
            else:
                self.changed.emit()

    def _tv(self, r):
        if isinstance(r, dict) and "playing" in r:
            self.tv, self.tv_at = r, time.monotonic()
        self.changed.emit()

    def toggle(self):
        c = self.current()
        if c["where"] == "midi" and self.player:
            if self.player.playbackState() == QMediaPlayer.PlayingState:
                self.player.pause()
            else:
                self.player.play()
        elif self.tv.get("playing"):
            self.tv["paused"] = not self.tv.get("paused")
            self.changed.emit()
            self.get("music/cmd?cmd=pause", self._tv)

    def skip(self, d):
        c = self.current()
        if c["where"] == "midi" and self.player:
            if d < 0 and self.player.position() > 4000:
                self.player.setPosition(0)
                return
            i = self.q["index"] + d
            if 0 <= i < len(self.q["songs"]):
                self.q["index"] = i
                self._load()
        elif self.tv.get("playing"):
            self.get("music/cmd?cmd=" + ("prev" if d < 0 else "next"), self._tv)

    def seek(self, to):
        c = self.current()
        if c["where"] == "midi" and self.player:
            self.player.setPosition(int(max(0, to) * 1000))
        elif self.tv.get("playing"):
            by = to - self.tv_time()
            self.tv["time"], self.tv_at = to, time.monotonic()
            self.get(f"music/cmd?cmd=seek&by={by:.1f}", self._tv)

    def stop(self):
        if self.here_playing():
            self.player.stop()
            self.player.setSource(QUrl())
        if self.tv.get("playing"):
            self.get("music/cmd?cmd=stop", self._tv)
        self.changed.emit()

    def volume(self):
        return self.out.volume() if self.out else 0.0

    def set_volume(self, v):
        if self.out:
            self.out.setVolume(max(0.0, min(1.0, v)))
            settings().setValue("music_volume", self.out.volume())
            self.changed.emit()

    def move_to(self, w):
        """The song moves to the TV or to Midi, at the same spot."""
        if w == self.where and not (w == "midi" and self.tv.get("playing") and not self.here_playing()):
            return
        if w == "midi":
            t = dict(self.tv)
            self.set_where("midi")
            if t.get("playing") and t.get("queue") and self.player:
                start = self.tv_time()
                self.get("music/cmd?cmd=stop", self._tv)
                self._here(t["queue"], t.get("index") or 0, t.get("source") or "", "", start)
                self.said.emit({"message": "Moved to Midi"})
        else:
            had = self.here_playing()
            self.set_where("tv")
            if had:
                start = self.player.position() / 1000.0
                q = dict(self.q)
                self.player.stop()
                self.player.setSource(QUrl())
                self.play(q["songs"], q["index"], q["source"], q["name"], start)
                self.said.emit({"message": "Moved to the TV"})
        self.changed.emit()
