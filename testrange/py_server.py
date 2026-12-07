"""Deliberately vulnerable local game server: a test range for our own scanner.
Binds 127.0.0.1 only. mode: "vulnerable" or "fixed"."""
import argparse
import json
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CATALOG = {1: 100, 2: 500}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            d = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return None
        return d if isinstance(d, dict) else None

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def _handle(self, method):
        srv = self.server
        path = self.path.split("?")[0]
        data = self._body() if method == "POST" else {}
        if data is None:
            return self._send(400, {"error": "bad json"})
        with srv.lock:
            code, obj = self._route(srv, method, path, data)
        self._send(code, obj)

    def _route(self, srv, method, path, d):
        fixed = srv.mode == "fixed"
        if (method, path) == ("POST", "/login"):
            if d.get("user") not in srv.players:
                return 401, {"error": "unknown user"}
            tok = secrets.token_hex(16)
            srv.tokens[tok] = d["user"]
            return 200, {"token": tok}
        auth = self.headers.get("Authorization", "")
        user = srv.tokens.get(auth[7:]) if auth.startswith("Bearer ") else None
        if not user:
            return 401, {"error": "unauthorized"}
        me = srv.players[user]
        if method == "GET" and path.startswith("/profile/"):
            target = path[len("/profile/"):]
            if fixed and target != user:
                return 403, {"error": "forbidden"}
            p = srv.players.get(target)
            if not p:
                return 404, {"error": "no such user"}
            return 200, {"user": target, "balance": p["balance"], "inventory": p["inventory"]}
        if method != "POST":
            return 404, {"error": "not found"}
        if path == "/shop/buy":
            item, price, qty = d.get("item_id"), d.get("price"), d.get("qty")
            if fixed:
                if not isinstance(qty, int) or isinstance(qty, bool) or not 1 <= qty <= 99 \
                        or not isinstance(item, int) or item not in CATALOG:
                    return 400, {"error": "invalid item or qty"}
                price = CATALOG[item]
                if me["balance"] < price * qty:
                    return 402, {"error": "insufficient balance"}
            elif not isinstance(price, (int, float)) or not isinstance(qty, (int, float)):
                return 400, {"error": "invalid price or qty"}
            me["balance"] -= price * qty
            me["inventory"][str(item)] = me["inventory"].get(str(item), 0) + qty
            return 200, {"balance": me["balance"]}
        if path == "/reward/daily":
            if fixed and user in srv.claimed:
                return 409, {"error": "already claimed"}
            srv.claimed.add(user)
            me["balance"] += 100
            return 200, {"balance": me["balance"]}
        if path == "/match/start":
            mid = secrets.token_hex(8)
            srv.matches[mid] = {"user": user, "done": False}
            return 200, {"match_id": mid}
        if path == "/match/result":
            if fixed:
                m = srv.matches.get(d.get("match_id"))
                if not m or m["user"] != user:
                    return 400, {"error": "invalid match"}
                if m["done"]:
                    return 409, {"error": "already submitted"}
                s = d.get("score")
                if not isinstance(s, int) or isinstance(s, bool) or not 0 <= s <= 10000:
                    return 400, {"error": "invalid score"}
                m["done"] = True
                reward = s // 10
            else:
                reward = d.get("reward")
                if not isinstance(reward, (int, float)):
                    return 400, {"error": "invalid reward"}
            me["balance"] += reward
            return 200, {"balance": me["balance"]}
        if path == "/actions/batch":
            acts = d.get("actions")
            if not isinstance(acts, list) or not all(isinstance(a, dict) for a in acts):
                return 400, {"error": "invalid actions"}
            if fixed and (len(acts) > 20 or any(
                    a.get("type") != "collect" or not isinstance(a.get("amount"), int)
                    or isinstance(a.get("amount"), bool) or not 1 <= a["amount"] <= 10
                    for a in acts)):
                return 400, {"error": "invalid actions"}
            total = 0
            for a in acts:
                if not isinstance(a.get("amount"), (int, float)):
                    return 400, {"error": "invalid amount"}
                total += a["amount"]
            me["balance"] += total
            return 200, {"balance": me["balance"]}
        return 404, {"error": "not found"}


def start(mode="vulnerable", port=0):
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    srv.mode = mode
    srv.lock = threading.Lock()
    srv.players = {u: {"balance": 1000, "inventory": {}} for u in ("alice", "bob")}
    srv.tokens, srv.matches, srv.claimed = {}, {}, set()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["vulnerable", "fixed"], default="vulnerable")
    ap.add_argument("--port", type=int, default=8099)
    a = ap.parse_args()
    s = start(a.mode, a.port)
    print(f"range {a.mode} on 127.0.0.1:{s.server_address[1]}")
    threading.Event().wait()
