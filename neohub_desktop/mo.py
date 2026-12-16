"""Talking to NeonMo's remote service (neo-remote, port 8780): find it, pair, poll, send."""
import concurrent.futures
import ipaddress
import json
import os
import socket
import time
import urllib.error
import urllib.request

from PySide6.QtCore import QObject, QSettings, QTimer, Signal

from . import theme

PORT = 8780
APP_NAME = "Midi"


def settings():
    return QSettings("NeoHub", "NeonMidi")


def http(method, url, body=None, key="", timeout=4.0):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if key:
        req.add_header("X-Neo-Phone", key)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw[:1] in (b"{", b"[") else raw)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}
    except (OSError, ValueError):
        return 0, {}


def hello(addr, timeout=0.6):
    code, d = http("GET", f"http://{addr}/api/hello", timeout=timeout)
    return addr if code == 200 and isinstance(d, dict) and d.get("neohub") else None


def local_ips():
    ips = set()
    for target in ("192.168.1.1", "10.0.0.1", "8.8.8.8"):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect((target, 9))
            ips.add(s.getsockname()[0])
            s.close()
        except OSError:
            pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    return [ip for ip in ips if ipaddress.ip_address(ip).is_private]


def find_mo():
    """neonmo.local first, then every address on this Wi-Fi (/24) with port 8780."""
    for name in ("neonmo.local", "neonmo"):
        try:
            ip = socket.gethostbyname(name)
            if hello(f"{ip}:{PORT}"):
                return f"{ip}:{PORT}"
        except OSError:
            pass
    cands = []
    for ip in local_ips():
        net = ipaddress.ip_network(ip + "/24", strict=False)
        cands += [f"{h}:{PORT}" for h in net.hosts() if str(h) != ip]
    with concurrent.futures.ThreadPoolExecutor(64) as ex:
        for found in ex.map(lambda a: hello(a, 0.5), cands):
            if found:
                return found
    return None


class Mo(QObject):
    """One NeonMo. Calls run on a thread pool; answers come back on the UI thread as signals."""
    state = Signal(dict)
    link = Signal(bool)              # reachable or not
    unpaired = Signal()
    answer = Signal(object, object)  # (callback, result) - internal
    apps = Signal(list)

    def __init__(self):
        super().__init__()
        s = settings()
        self.addr = s.value("addr", "") or ""
        self.key = s.value("key", "") or ""
        self.pool = concurrent.futures.ThreadPoolExecutor(6)
        self.last = {}
        self.ok = None
        self.answer.connect(lambda cb, res: cb(res) if cb else None)
        self.poll_timer = QTimer(self, timeout=self.poll)
        self.poll_ms = 1000
        self._polling = False
        self.app_rows = []
        self.fails, self.searched, self._searching = 0, 0.0, False

    # ---- setup
    def paired(self):
        return bool(self.addr and self.key)

    def save(self):
        s = settings()
        s.setValue("addr", self.addr)
        s.setValue("key", self.key)

    def forget(self):
        self.key = ""
        self.save()

    def find(self, cb):
        self.pool.submit(lambda: self.answer.emit(cb, find_mo()))

    def pair(self, addr, code, cb):
        def job():
            c, d = http("POST", f"http://{addr}/api/pair", {"code": code, "name": APP_NAME, "look": "neon"}, timeout=6)
            if c == 200 and isinstance(d, dict) and d.get("key"):
                self.addr, self.key = addr, d["key"]
                self.save()
                return {"ok": True}
            return {"ok": False, "error": (d or {}).get("error") if isinstance(d, dict) else "",
                    "reachable": c != 0}
        self.pool.submit(lambda: self.answer.emit(cb, job()))

    # ---- calls
    def call(self, method, path, body=None, cb=None, timeout=6.0):
        if not self.addr:
            return

        def job():
            c, d = http(method, f"http://{self.addr}{path}", body, self.key, timeout)
            if c == 401:
                self.answer.emit(lambda _r: self.unpaired.emit(), None)
            return d if c == 200 else {"ok": False, "status": c, **(d if isinstance(d, dict) else {})}
        self.pool.submit(lambda: self.answer.emit(cb, job()))

    def post(self, path, body=None, cb=None, timeout=6.0):
        self.call("POST", path, body or {}, cb, timeout)

    def press(self, button):
        self.post("/api/press", {"button": button})

    def media(self, cmd, n=0, cb=None):
        self.post("/api/media", {"cmd": cmd, "n": n}, cb)

    # ---- the poll
    def start(self, ms=1000):
        self.poll_ms = ms
        self.poll_timer.start(ms)
        self.poll()

    def set_rate(self, ms):
        if ms != self.poll_ms:
            self.poll_ms = ms
            self.poll_timer.setInterval(ms)

    def poll(self):
        if self._polling or not self.paired():
            return
        self._polling = True

        def job():
            c, d = http("GET", f"http://{self.addr}/api/state", key=self.key, timeout=3)
            return c, d

        def done(res):
            self._polling = False
            c, d = res
            if c == 200 and isinstance(d, dict):
                self.fails = 0
                d["_at"] = time.monotonic()
                self.last = d
                if self.ok is not True:
                    self.ok = True
                    self.link.emit(True)
                    self.fetch_apps()
                    self.fetch_pixel()
                self.state.emit(d)
            elif c == 401:
                self.unpaired.emit()
            else:
                if self.ok is not False:
                    self.ok = False
                    self.link.emit(False)
                self.fails += 1
                if self.fails >= 3:
                    self.relocate()
        self.pool.submit(lambda: self.answer.emit(done, job()))

    def relocate(self):
        """Mo stopped answering at its saved address: maybe it moved (a new address from the router, or
        set by hand). Look for it again, at most every 30 s, and carry on there with the same key."""
        if self._searching or time.monotonic() - self.searched < 30:
            return
        self._searching = True

        def found(addr):
            self._searching = False
            self.searched = time.monotonic()
            if addr and addr != self.addr:
                self.addr = addr
                self.save()
                self.fails = 0
                self.poll()
        self.pool.submit(lambda: self.answer.emit(found, find_mo()))

    def fetch_apps(self):
        def got(d):
            if isinstance(d, dict) and d.get("rows"):
                self.app_rows = d["rows"]
                self.apps.emit(self.app_rows)
        self.call("GET", "/api/apps", cb=got)

    def fetch_pixel(self):
        """NeoPixel is a personal-use font, so it isn't in the app: copy it from NeonMo once."""
        if os.path.isfile(theme.PIXEL_FILE):
            return

        def job():
            c, d = http("GET", f"http://{self.addr}/fonts/NeoPixel-Regular.otf", timeout=8)
            if c == 200 and isinstance(d, (bytes, bytearray)) and d[:4] in (b"OTTO", b"\x00\x01\x00\x00"):
                with open(theme.PIXEL_FILE, "wb") as f:
                    f.write(d)
                return True
            return False
        self.pool.submit(lambda: self.answer.emit(lambda ok: ok and self.pixel_ready(), job()))

    def pixel_ready(self):
        theme.load_pixel()
        self.answer.emit(lambda _r: None, None)
        if hasattr(self, "on_pixel"):
            self.on_pixel()
