"""Localhost-only HTTP transport for the bridge.

Safety rules, the same for every app bridge:

* The server binds 127.0.0.1 and nothing else; the address is not configurable.
* A request that carries an ``Origin`` header is refused with 403. Browsers add
  that header to cross-site requests, so a web page cannot drive the bridge.
* The ``Host`` header must name 127.0.0.1 or localhost on the bridge port,
  which blocks DNS-rebinding tricks.
* No CORS header is ever sent, and OPTIONS (preflight) is refused.
* Only ``GET /health`` and ``POST /mcp`` exist. Bodies are capped in size.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BIND_ADDRESS = "127.0.0.1"
MAX_BODY_BYTES = 1024 * 1024


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False
    block_on_close = False
    bridge = None


class _Handler(BaseHTTPRequestHandler):
    server_version = "nomaddevs-anim-bridge"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):  # keep the host application's console quiet
        return

    # -- helpers ---------------------------------------------------------
    def _send(self, status, payload=None):
        body = b""
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        if status >= 400:
            # The request body may be unread; never reuse the connection.
            self.close_connection = True
            self.send_header("Connection", "close")
        if body:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _refused(self):
        """Apply the checks shared by every method. True means: already answered."""
        if self.client_address[0] != BIND_ADDRESS:
            self._send(403, {"error": "Only local connections are accepted"})
            return True
        if self.headers.get("Origin") is not None:
            self._send(403, {"error": "Requests with an Origin header are refused"})
            return True
        port = self.server.server_address[1]
        allowed = ("127.0.0.1:%d" % port, "localhost:%d" % port)
        if (self.headers.get("Host") or "").strip().lower() not in allowed:
            self._send(403, {"error": "Host header must be 127.0.0.1 or localhost on the bridge port"})
            return True
        return False

    def _path(self):
        return self.path.split("?", 1)[0]

    # -- methods ---------------------------------------------------------
    def do_OPTIONS(self):
        self._send(403, {"error": "OPTIONS is not supported"})

    def do_GET(self):
        if self._refused():
            return
        if self._path() == "/health":
            bridge = self.server.bridge
            self._send(200, {"status": "ok", "server": bridge.name, "version": bridge.version, "tools": bridge.tool_count})
        elif self._path() == "/mcp":
            self.send_response(405)
            self.send_header("Allow", "POST")
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self._send(404, {"error": "Not found"})

    def do_POST(self):
        if self._refused():
            return
        if self._path() != "/mcp":
            self._send(404, {"error": "Not found"})
            return
        content_type = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            self._send(415, {"error": "Content-Type must be application/json"})
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self._send(411, {"error": "Content-Length is required"})
            return
        if length < 0 or length > MAX_BODY_BYTES:
            self.close_connection = True
            self._send(413, {"error": "Request body is too large"})
            return
        try:
            body = self.rfile.read(length)
            status, payload = self.server.bridge.handle(body)
            self._send(status, payload)
        except (ConnectionError, OSError):
            return

    do_PUT = do_DELETE = do_PATCH = do_HEAD = lambda self: self._send(405, {"error": "Method not allowed"})


class BridgeServer(object):
    """Owns the listening socket and its thread."""

    def __init__(self, protocol, port):
        port = int(port)
        if not 1024 <= port <= 65535:
            raise ValueError("port must be between 1024 and 65535")
        self.protocol = protocol
        self.port = port
        self.name = protocol.server_name
        self.version = protocol.server_version
        self._httpd = None
        self._thread = None
        self._lock = threading.Lock()

    @property
    def tool_count(self):
        return len(self.protocol.toolset)

    @property
    def url(self):
        return "http://%s:%d/mcp" % (BIND_ADDRESS, self.port)

    @property
    def running(self):
        return self._httpd is not None

    def handle(self, body):
        return self.protocol.handle(body)

    def start(self):
        with self._lock:
            if self._httpd is not None:
                return self.url
            httpd = _Server((BIND_ADDRESS, self.port), _Handler)
            httpd.bridge = self
            thread = threading.Thread(target=httpd.serve_forever, name="nomaddevs-anim-bridge-http", daemon=True)
            thread.start()
            self._httpd, self._thread = httpd, thread
            return self.url

    def stop(self):
        with self._lock:
            httpd, thread = self._httpd, self._thread
            self._httpd = self._thread = None
        if httpd is None:
            return False
        httpd.shutdown()
        httpd.server_close()
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=3)
        return True
