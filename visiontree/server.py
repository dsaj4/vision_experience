"""Loopback-only static allowlist and a streaming or one-shot POST endpoint."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import select
import socket
import sys
import threading
import traceback

from .model import Model
from .pipeline import discover

UI = Path(__file__).with_name("ui")
ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/style.css": ("style.css", "text/css"), "/tree.svg": ("tree.svg", "image/svg+xml")}
STREAM = "application/x-ndjson"


def encode(data):
    return (json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    server_version = "VisionTree"
    sys_version = ""

    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def headers_for(self, status, mime, size=None):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; style-src 'self'; img-src 'self'; script-src 'self'; "
                         "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        if size is not None:
            self.send_header("Content-Length", str(size))
        self.end_headers()

    def reply(self, body, mime="application/json", code=200):
        self.headers_for(code, mime, len(body))
        self.wfile.write(body)

    def reject(self, status, detail):
        self.reply(encode({"error": detail}), code=status)

    def same_origin(self, *, landing=False):
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin", "http://" + host)
        navigation = (landing and self.headers.get("Sec-Fetch-Mode") == "navigate"
                      and self.headers.get("Sec-Fetch-Dest") == "document")
        return (host in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
                and origin == "http://" + host
                and (navigation or self.headers.get("Sec-Fetch-Site") not in {"cross-site", "same-site"}))

    def do_GET(self):
        if not self.same_origin(landing=self.path == "/"):
            return self.reject(403, "仅本机同源访问。")
        if self.path == "/api/status":
            return self.reply(encode({"service": "VisionTree", "offline": self.server.offline,
                                      "library": self.server.library,
                                      "configured": Model(self.server.offline).configured}))
        if self.path not in ASSETS:
            return self.reject(404, "没有此页面。")
        filename, mime = ASSETS[self.path]
        self.reply((UI / filename).read_bytes(), mime)

    def do_POST(self):
        if not self.same_origin():
            return self.reject(403, "仅本机同源访问。")
        if self.path != "/api/discover":
            return self.reject(404, "没有此接口。")
        if self.headers.get_content_type() != "application/json":
            return self.reject(415, "只支持 JSON。")
        size = self.headers.get("Content-Length", "")
        if (not size.isdecimal() or len(size) > 6 or not 0 < int(size) <= 65536
                or "Transfer-Encoding" in self.headers or len(self.headers.get_all("Content-Length")) != 1):
            return self.reject(413, "请求过大或长度不正确。")
        try:
            payload = json.loads(self.rfile.read(int(size)).decode("utf-8"))
        except (ValueError, RecursionError):
            return self.reject(400, "需要 UTF-8 JSON 对象。")
        if not self.server.slots.acquire(blocking=False):
            return self.reject(429, "已有任务在进行，请稍后重试。")
        streaming = STREAM in self.headers.get("Accept", "")
        started = False

        def send(event):
            nonlocal started
            if streaming:
                # Chrome may have cancelled while a provider was in flight.
                # Do not start another phase for a closed connection.
                if (started and select.select([self.connection], [], [], 0)[0]
                        and not self.connection.recv(1, socket.MSG_PEEK)):
                    raise ConnectionAbortedError()
                if not started:
                    self.headers_for(200, STREAM)
                    started = True
                self.wfile.write(encode(event))
                self.wfile.flush()
        try:
            result = discover(payload, library=self.server.library, offline=self.server.offline, emit=send)
            if streaming:
                send({"type": "result", "data": result})
            else:
                self.reply(encode(result))
        except (BrokenPipeError, ConnectionError, TimeoutError):
            return
        except Exception as exc:
            invalid = isinstance(exc, ValueError) and not started
            detail = str(exc) if invalid else "本轮未完成，请重试。"
            if not invalid:
                frame = traceback.extract_tb(exc.__traceback__)[-1]
                print(f"{type(exc).__name__} · {Path(frame.filename).name}:{frame.lineno}", file=sys.stderr)
            if started:
                send({"type": "error", "error": detail})
            else:
                self.reject(400 if invalid else 500, detail)
        finally:
            self.server.slots.release()


def create(port=8765, library=True, offline=False):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.library, server.offline = library, offline
    server.slots = threading.BoundedSemaphore(3)
    return server
