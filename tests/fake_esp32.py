"""A fake ESP32 HTTP server (real sockets on localhost) for testing without hardware."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

DEFAULT_READINGS = {"light": 55.0, "temperature": 24.5, "wind_speed": 12.3,
                    "altitude": 2558.0, "uptime_ms": 1000}


class FakeESP32:
    """Serves /data. Behavior can be changed while it is running."""

    def __init__(self):
        self.readings = dict(DEFAULT_READINGS)
        self.raw_body = None          # if set, sent instead of the JSON readings
        self.status = 200
        self.delay_s = 0.0
        self.fail_every = 0           # answer HTTP 500 on every N-th request (0 = never)
        self.request_count = 0
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                outer.request_count += 1
                if outer.delay_s:
                    time.sleep(outer.delay_s)
                if self.path != "/data":
                    self.send_response(404)
                    self.end_headers()
                    return
                status = outer.status
                if outer.fail_every and outer.request_count % outer.fail_every == 0:
                    status = 500
                body = outer.raw_body if outer.raw_body is not None else json.dumps(outer.readings)
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body.encode())

        class QuietServer(HTTPServer):
            def handle_error(self, request, client_address):
                pass   # clients that give up (timeout tests) would otherwise print tracebacks

        self._server = QuietServer(("127.0.0.1", 0), Handler)
        self.port = self._server.server_port
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._server.shutdown()
        self._server.server_close()
