"""Video files dropped on the window: Midi serves them on the Wi-Fi so NeonMo's player can stream them.
Only files you dropped are served, each under a random link, and only while NeoHub runs."""
import os
import re
import secrets
import socket
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8781
TYPES = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mkv": "video/x-matroska", ".webm": "video/webm",
         ".mov": "video/quicktime", ".avi": "video/x-msvideo", ".mpg": "video/mpeg", ".mpeg": "video/mpeg",
         ".ts": "video/mp2t", ".wmv": "video/x-ms-wmv", ".flv": "video/x-flv",
         ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".flac": "audio/flac", ".wav": "audio/wav", ".ogg": "audio/ogg"}


class Files:
    def __init__(self):
        self.shared = {}             # token -> path
        self.srv = None
        self.port = PORT

    def start(self):
        if self.srv:
            return True
        shared = self.shared

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_HEAD(self):
                self.serve(head=True)

            def do_GET(self):
                self.serve()

            def serve(self, head=False):
                m = re.match(r"^/f/([A-Za-z0-9_-]{16,})/", self.path)
                path = shared.get(m.group(1)) if m else None
                if not path or not os.path.isfile(path):
                    self.send_error(404)
                    return
                size = os.path.getsize(path)
                start, end = 0, size - 1
                rng = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
                if rng and (rng.group(1) or rng.group(2)):
                    if rng.group(1):
                        start = int(rng.group(1))
                        end = int(rng.group(2)) if rng.group(2) else size - 1
                    else:
                        start = max(0, size - int(rng.group(2)))
                    end = min(end, size - 1)
                    if start > end:
                        self.send_response(416)
                        self.send_header("Content-Range", f"bytes */{size}")
                        self.end_headers()
                        return
                    self.send_response(206)
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                else:
                    self.send_response(200)
                self.send_header("Content-Type", TYPES.get(os.path.splitext(path)[1].lower(), "application/octet-stream"))
                self.send_header("Content-Length", str(end - start + 1))
                self.send_header("Accept-Ranges", "bytes")
                self.end_headers()
                if head:
                    return
                with open(path, "rb") as f:
                    f.seek(start)
                    left = end - start + 1
                    try:
                        while left > 0:
                            chunk = f.read(min(1 << 20, left))
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            left -= len(chunk)
                    except (ConnectionError, OSError):
                        pass
        for port in (PORT, PORT + 1, PORT + 2, 0):
            try:
                self.srv = ThreadingHTTPServer(("0.0.0.0", port), H)
                self.srv.daemon_threads = True
                self.port = self.srv.server_address[1]
                threading.Thread(target=self.srv.serve_forever, daemon=True).start()
                return True
            except OSError:
                continue
        return False

    @staticmethod
    def my_ip(mo_addr):
        """This laptop's address as NeonMo sees it."""
        host = (mo_addr or "192.168.1.209").split(":")[0]
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect((host, 8780))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except OSError:
            return ""

    def share(self, path, mo_addr):
        ext = os.path.splitext(path)[1].lower()
        if ext not in TYPES or not self.start():
            return ""
        ip = self.my_ip(mo_addr)
        if not ip:
            return ""
        token = next((t for t, p in self.shared.items() if p == path), None) or secrets.token_urlsafe(18)
        self.shared[token] = path
        return f"http://{ip}:{self.port}/f/{token}/{urllib.parse.quote(os.path.basename(path))}"
