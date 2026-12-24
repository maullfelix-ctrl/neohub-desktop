"""Up next: the TV's video queue on NeonMo, all of it (NeonMo keeps up to 100), and a list you can scroll.

NeonMo's /api/state only carries the first 20, so when the queue changes the whole list is fetched from
/api/queue. Links added without a title (a copied link) get YouTube's title first, from YouTube's public
oEmbed (no account, no key)."""
import json
import re
import urllib.parse
import urllib.request

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QFrame, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from . import theme as T
from .widgets import Art, Button, body, clock, hbox, label, vbox

URL_RE = re.compile(r"https?://[^\s<>\"']+")


def youtube_id(url):
    u = urllib.parse.urlparse(url or "")
    host = (u.hostname or "").lower().removeprefix("www.").removeprefix("m.").removeprefix("music.")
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


def find_link(text):
    """The first web address in some copied text (or '')."""
    m = URL_RE.search(text or "")
    return m.group(0).rstrip(".,);]") if m else ""


def title_for(url):
    """YouTube's own title and channel for a link (public oEmbed); ('', '') if it isn't YouTube or doesn't answer."""
    if not youtube_id(url):
        return "", ""
    q = urllib.parse.urlencode({"url": f"https://www.youtube.com/watch?v={youtube_id(url)}", "format": "json"})
    try:
        with urllib.request.urlopen(f"https://www.youtube.com/oembed?{q}", timeout=5) as r:
            d = json.loads(r.read())
        return str(d.get("title", ""))[:200], str(d.get("author_name", ""))[:120]
    except Exception:
        return "", ""


class UpNext(QObject):
    changed = Signal(list)

    def __init__(self, mo):
        super().__init__()
        self.mo = mo
        self.items, self.active, self.paused = [], False, False
        self._sig = None
        mo.state.connect(self.seen)

    def seen(self, s):
        q = s.get("queue") or []
        sig = (len(q), s.get("queue_count"), bool(s.get("queue_paused")), bool(s.get("queue_active")),
               tuple((i.get("url"), i.get("title")) for i in q))
        if sig != self._sig:
            self._sig = sig
            self.active, self.paused = bool(s.get("queue_active")), bool(s.get("queue_paused"))
            if len(q) >= 20:                     # (more may be waiting past the first 20)
                self.fetch()
            else:
                self.items = list(q)
                self.changed.emit(self.items)

    def fetch(self):
        def got(d):
            if isinstance(d, dict) and isinstance(d.get("queue"), list):
                self.items, self.active = d["queue"], bool(d.get("active"))
                self.paused = bool(d.get("paused"))
                self.changed.emit(self.items)
        self.mo.call("GET", "/api/queue", None, got)

    def _then(self, cb=None):
        def done(r):
            if isinstance(r, dict) and isinstance(r.get("queue"), list):
                self.items = r["queue"]
                if "paused" in r:
                    self.paused, self.active = bool(r["paused"]), bool(r.get("active"))
                self.changed.emit(self.items)
            if cb:
                cb(r)
            QTimer.singleShot(400, self.mo.poll)
        return done

    def add(self, url, title="", sub="", cb=None, first=False):
        """Adds a link (looking up a YouTube title first when there isn't one). cb gets {'ok', 'title', 'index'}."""
        def job():
            t, ch = (title, sub) if title else title_for(url)
            return t, ch

        def go(res):
            t, ch = res
            self.mo.post("/api/queue", {"op": "add", "url": url, "title": t, "sub": ch or sub, "first": first},
                         self._then(lambda r: cb and cb({**(r if isinstance(r, dict) else {}), "title": t or url,
                                                          "index": 0 if first else len(self.items) - 1})))
        self.mo.pool.submit(lambda: self.mo.answer.emit(go, job()))

    def remove(self, i):
        self.mo.post("/api/queue", {"op": "remove", "index": i}, self._then())

    def move(self, i, to):
        self.mo.post("/api/queue", {"op": "move", "index": i, "to": to}, self._then())

    def play_now(self, i):
        """That one plays now: it moves to the top, then 'next' starts it."""
        def nxt(_r):
            self.mo.post("/api/queue", {"op": "next"}, self._then())
        if i == 0:
            nxt(None)
        else:
            self.mo.post("/api/queue", {"op": "move", "index": i, "to": 0}, nxt)

    def pause(self, cb=None):
        """Up next waits: what's on keeps playing, nothing more starts by itself."""
        self.paused = True
        self.changed.emit(self.items)
        self.mo.post("/api/queue", {"op": "pause"}, self._then(cb))

    def resume(self, cb=None):
        """Up next carries on: after what's playing, or now if nothing is."""
        self.paused = False
        self.changed.emit(self.items)
        self.mo.post("/api/queue", {"op": "resume"}, self._then(cb))

    def toggle(self, cb=None):
        (self.resume if self.paused else self.pause)(cb)

    def clear(self):
        self.mo.post("/api/queue", {"op": "clear"}, self._then())

    def next(self, cb=None):
        self.mo.post("/api/queue", {"op": "next"}, self._then(cb))


class QueueList(QScrollArea):
    """Every video in Up next, scrollable: tap ▶ to play one now, ▲ to move it up, ✕ to take it out."""

    def __init__(self, upnext, compact=False):
        super().__init__()
        self.up, self.compact = upnext, compact
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        self.inner = QWidget()
        self.box = QVBoxLayout(self.inner)
        self.box.setContentsMargins(0, 0, 6, 0)
        self.box.setSpacing(4 if compact else 2)
        self.setWidget(self.inner)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._key = None
        upnext.changed.connect(self.draw)
        self.draw(upnext.items)

    def draw(self, items):
        key = [(i.get("url"), i.get("title")) for i in items]
        if key == self._key:
            return
        self._key = key
        while self.box.count():
            w = self.box.takeAt(0).widget()
            if w:
                w.deleteLater()
        if not items:
            self.box.addWidget(body("Nothing lined up. Paste a link, press Ctrl+Alt+Q after copying one, or add "
                                    "from Search.", 13))
        from .pages import Elided              # (pages imports this module)
        for i, item in enumerate(items):
            row = QWidget()
            n = label(str(i + 1), "mono", 12, T.GREY)
            n.setFixedWidth(18 if self.compact else 22)
            art = Art(54 if self.compact else 64, 30 if self.compact else 36, 7)
            if thumb(item.get("url")):
                art.show_url(thumb(item["url"]))
            else:
                art.show_stripes()
            t = Elided(item.get("title") or item.get("url"), "ui", 13 if self.compact else 14, T.MINT, 600)
            parts = [item.get("sub") or urllib.parse.urlparse(item.get("url", "")).hostname or ""]
            if item.get("dur"):
                parts.append(clock(item["dur"]))
            sub = Elided(" · ".join(p for p in parts if p), "ui", 12, T.GREY)
            play = Button("", "play", kind="mini", tip="Play this one now")
            play.clicked.connect(lambda _=False, i=i: self.up.play_now(i))
            up = Button("", "up", kind="mini", tip="Move it up")
            up.setEnabled(i > 0)
            up.clicked.connect(lambda _=False, i=i: self.up.move(i, i - 1))
            x = Button("", "x", kind="mini", tip="Take it out")
            x.clicked.connect(lambda _=False, i=i: self.up.remove(i))
            for b in (play, up, x):
                b.setFixedWidth(32)
            row.setLayout(hbox(n, art, vbox(t, sub, spacing=0), play, up, x, spacing=6 if self.compact else 10,
                               margins=(0, 4, 0, 4)))
            self.box.addWidget(row)
        self.box.addStretch(1)
