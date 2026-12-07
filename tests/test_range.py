import json
import os
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from testrange.py_server import start  # noqa: E402


class Client:
    def __init__(self, port, user):
        self.base = f"http://127.0.0.1:{port}"
        self.token = self.call("POST", "/login", {"user": user})[1]["token"]

    def call(self, method, path, body=None):
        req = urllib.request.Request(
            self.base + path, method=method,
            data=json.dumps(body or {}).encode() if method == "POST" else None,
            headers={"Authorization": f"Bearer {getattr(self, 'token', '')}"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def balance(self, user="alice"):
        return self.call("GET", f"/profile/{user}")[1]["balance"]


def run(mode):
    srv = start(mode)
    try:
        port = srv.server_address[1]
        a, b = Client(port, "alice"), Client(port, "bob")
        vuln = mode == "vulnerable"
        # 1 negative price
        a.call("POST", "/shop/buy", {"item_id": 1, "price": -1000, "qty": 1})
        assert (a.balance() > 1000) == vuln, "buy"
        # 2 daily reward replay
        a.call("POST", "/reward/daily")
        assert a.call("POST", "/reward/daily")[0] == (200 if vuln else 409), "daily"
        # 3 IDOR
        assert b.call("GET", "/profile/alice")[0] == (200 if vuln else 403), "idor"
        # 4 client-supplied reward
        mid = b.call("POST", "/match/start")[1]["match_id"]
        before = b.balance("bob")
        b.call("POST", "/match/result", {"match_id": mid, "score": 50, "reward": 999999})
        gained = b.balance("bob") - before
        assert (gained == 999999) if vuln else (gained == 5), "match"
        # 5 batch abuse
        before = b.balance("bob")
        c1 = b.call("POST", "/actions/batch", {"actions": [{"type": "collect", "amount": 1}] * 1000})[0]
        c2 = b.call("POST", "/actions/batch", {"actions": [{"type": "collect", "amount": 10**9}]})[0]
        assert (c1, c2) == ((200, 200) if vuln else (400, 400)), "batch"
        assert (b.balance("bob") > before + 10**9) == vuln, "batch balance"
    finally:
        srv.shutdown()
        srv.server_close()


if __name__ == "__main__":
    run("vulnerable")
    run("fixed")
    print("RANGE-TEST PASS")
