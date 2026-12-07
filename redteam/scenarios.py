"""Oracle-based scenario runner (authorized testing of our own backends only)."""
import argparse
import json
import sys
import threading
import time

from .client import Response, RestJsonClient

JSON_H = {"Content-Type": "application/json"}


def _sub(v, vars_):
    if isinstance(v, str):
        for k, val in vars_.items():
            v = v.replace("{" + k + "}", str(val))
        return v
    if isinstance(v, list):
        return [_sub(x, vars_) for x in v]
    if isinstance(v, dict):
        return {k: _sub(x, vars_) for k, x in v.items()}
    return v


class Runner:
    def __init__(self, cfg, live):
        self.cfg, self.live = cfg, live
        self.client = RestJsonClient(
            cfg["base_url"], rate_limit_seconds=cfg.get("rate_limit_seconds", 0.0),
            dry_run=not live, max_requests=10000)
        self.tokens = {}

    def login(self):
        lg = self.cfg.get("login")
        if not lg:
            return
        for u in lg["users"]:
            r = self.client.send("POST", lg["path"], JSON_H, {"user": u})
            j = r.json() or {}
            self.tokens[u] = j.get(lg.get("token_field", "token"), "")

    def headers(self, who):
        h = dict(JSON_H)
        if who == "bad":
            h["Authorization"] = "Bearer invalid-token"
        elif who != "none":
            h["Authorization"] = "Bearer " + self.tokens.get(who, "")
        return h

    def balance(self, who):
        r = self.client.send("GET", "/profile/" + who, self.headers(who), None)
        return (r.json() or {}).get("balance")

    def req(self, who, step, vars_):
        path = _sub(step["path"], vars_)
        if "raw_body" in step:
            body = _sub(step["raw_body"], vars_)
        else:
            body = _sub(step.get("body"), vars_)
        # shortcut: retries only refused/reset connections (listen-backlog overflow
        # under concurrency); never timeouts, which may mean the server already acted.
        for i in range(8):
            try:
                return self.client.send(step.get("method", "GET"), path,
                                        self.headers(who), body)
            except (ConnectionRefusedError, ConnectionResetError):
                time.sleep(0.05 * (i + 1))
        return Response(-1, "")

    def run_case(self, c):
        out = {"name": c["name"], "category": c["category"], "statuses": []}
        if not self.live:
            return dict(out, verdict="skipped", reason="dry-run")
        who, vars_ = c.get("as", "none"), {}
        for st in c.get("setup", []):
            r = self.req(st.get("as", who), st, vars_)
            j = r.json() or {}
            for var, field in st.get("save", {}).items():
                vars_[var] = j.get(field)
        inv = c.get("invariant")
        before = self.balance(who) if inv else None
        n = c.get("repeat", 1)
        if c.get("concurrent") and n > 1:
            res, bar = [None] * n, threading.Barrier(n)

            def work(i):
                bar.wait()
                res[i] = self.req(who, c, vars_)
            ts = [threading.Thread(target=work, args=(i,)) for i in range(n)]
            [t.start() for t in ts]
            [t.join() for t in ts]
        else:
            res = [self.req(who, c, vars_) for _ in range(n)]
        st = out["statuses"] = [r.status for r in res]
        fails = []
        e = c.get("expect", {})
        if "status_in" in e and any(s not in e["status_in"] for s in st):
            fails.append(f"status {st} not all in {e['status_in']}")
        if "status_not_in" in e and any(s in e["status_not_in"] for s in st):
            fails.append(f"status {st} contains forbidden {e['status_not_in']}")
        if "max_success" in e:
            ok = sum(1 for s in st if 200 <= s < 300)
            if ok > e["max_success"]:
                fails.append(f"{ok} successes > max_success {e['max_success']}")
        if inv:
            after = self.balance(who)
            if before is None or after is None:
                fails.append("balance unreadable")
            else:
                d = after - before
                if inv["balance"] == "unchanged" and d != 0:
                    fails.append(f"balance changed by {d}")
                elif inv["balance"] == "not_increase" and d > 0:
                    fails.append(f"balance increased by {d}")
                elif inv["balance"] == "max_increase" and d > inv["N"]:
                    fails.append(f"balance increased by {d} > {inv['N']}")
        return dict(out, verdict="fail" if fails else "pass",
                    reason="; ".join(fails) or "ok")


def run(cfg, live=False):
    r = Runner(cfg, live)
    if live:
        r.login()
    return [r.run_case(c) for c in cfg["cases"]], r.client


def summarize(results):
    cats = {}
    for r in results:
        d = cats.setdefault(r["category"], {"pass": 0, "fail": 0, "skipped": 0})
        d[r["verdict"]] += 1
    return cats


def main(argv=None):
    p = argparse.ArgumentParser(description="Oracle-based scenario runner.")
    p.add_argument("file")
    p.add_argument("--live", action="store_true")
    p.add_argument("-o", "--out", default="findings.json")
    a = p.parse_args(argv)
    with open(a.file) as f:
        cfg = json.load(f)
    results, client = run(cfg, a.live)
    with open(a.out, "w") as f:
        json.dump({"dry_run": not a.live, "requests_sent": client.sent,
                   "results": results}, f, indent=2)
    for r in results:
        if r["verdict"] == "fail":
            print(f"FAIL [{r['category']}] {r['name']}: {r['reason']}")
    for cat, d in sorted(summarize(results).items()):
        print(f"{cat}: pass={d['pass']} fail={d['fail']} skipped={d['skipped']}")
    print(f"[{'LIVE' if a.live else 'DRY-RUN'}] sent={client.sent} -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
