"""A deliberately vulnerable local server, used ONLY by the self-test.

It has no validation and is not idempotent, so the checks have something to
catch. This is the safe sandbox: the tool is proven to work here instead of
against any real game.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer


class _VulnHandler(BaseHTTPRequestHandler):
    balance = 1000

    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            body = {}
        price = body.get("price", 0)
        # Intentionally unvalidated and non-idempotent.
        type(self).balance -= price if isinstance(price, (int, float)) else 0
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"ok": True, "balance": type(self).balance}).encode())


def start(port=0):
    srv = HTTPServer(("127.0.0.1", port), _VulnHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
