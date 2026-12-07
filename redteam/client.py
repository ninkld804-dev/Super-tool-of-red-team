import json
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse


class Response:
    def __init__(self, status, body):
        self.status = status
        self.body = body

    def json(self):
        try:
            return json.loads(self.body)
        except Exception:
            return None


class RestJsonClient:
    """REST/JSON adapter (one per target base_url).

    Safe by default: dry_run sends nothing, only the configured host is ever
    contacted, requests are rate-limited, and there is a hard send cap.
    Adding another protocol later (WebSocket, binary) = a new class with the
    same send() signature; nothing here needs to change.
    """

    def __init__(self, base_url, rate_limit_seconds=0.2, timeout=10,
                 dry_run=True, max_requests=500):
        self.base = base_url.rstrip("/")
        self.host = urlparse(self.base).netloc
        self.rate = rate_limit_seconds
        self.timeout = timeout
        self.dry_run = dry_run
        self.max_requests = max_requests
        self.sent = 0

    def send(self, method, path, headers, body):
        if path.startswith(("http://", "https://")):
            if urlparse(path).netloc != self.host:
                raise ValueError(f"refusing off-target host: {path}")
            url = path
        else:
            url = self.base + path

        if self.dry_run:
            return Response(0, json.dumps({
                "dry_run": True,
                "would_send": {"method": method, "url": url, "body": body},
            }))

        if self.sent >= self.max_requests:
            raise RuntimeError("max_requests reached (safety cap)")
        time.sleep(self.rate)

        payload = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=payload, method=method,
                                     headers=headers or {})
        self.sent += 1
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return Response(r.status, r.read().decode(errors="replace"))
        except urllib.error.HTTPError as e:
            return Response(e.code, e.read().decode(errors="replace"))
