import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from redteam.scenarios import run, summarize  # noqa: E402
from testrange.py_server import start  # noqa: E402

CATS = ["server-validation", "replay", "client-authority", "batch", "idor"]


def load(srv):
    with open(os.path.join(ROOT, "scenarios", "game_range.json")) as f:
        cfg = json.load(f)
    cfg["base_url"] = f"http://127.0.0.1:{srv.server_address[1]}"
    return cfg


def go(mode, live=True):
    srv = start(mode)
    try:
        return run(load(srv), live)
    finally:
        srv.shutdown()
        srv.server_close()


if __name__ == "__main__":
    res, client = go("vulnerable", live=False)
    assert client.sent == 0 and all(r["verdict"] == "skipped" for r in res), "dry run"
    res, _ = go("vulnerable")
    s = summarize(res)
    print("vulnerable:", s)
    for c in CATS:
        assert s.get(c, {}).get("fail", 0) >= 1, f"no fail in {c}"
    res, _ = go("fixed")
    print("fixed:", summarize(res))
    for r in res:
        if r["verdict"] == "fail":
            print("FIXED FAIL", r["category"], r["name"], r["statuses"], r["reason"])
    print("SCENARIO-TEST PASS")
