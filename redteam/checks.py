import copy

# Values a correct server should reject for a money/quantity/damage field.
IMPOSSIBLE = {
    "negative": -1,
    "zero": 0,
    "huge": 10 ** 18,
    "wrong_type": "NOT_A_NUMBER",
}


def _accepted(resp):
    return resp.status and 200 <= resp.status < 300


def tamper_check(client, req):
    """Send impossible values in sensitive fields; flag when the server accepts.

    Findings are heuristics labelled 'review': a 2xx on an impossible value
    means server-side validation is worth a human/AI look, not a proven bug.
    """
    findings = []
    body = req.get("body") or {}
    # Baseline so a reviewer can compare a normal response against a tampered one.
    client.send(req["method"], req["path"], req.get("headers"), body)

    for field in req.get("tamper_fields", []):
        if field not in body:
            continue
        for label, val in IMPOSSIBLE.items():
            mutated = copy.deepcopy(body)
            mutated[field] = val
            resp = client.send(req["method"], req["path"],
                               req.get("headers"), mutated)
            if client.dry_run:
                continue
            if _accepted(resp):
                findings.append({
                    "check": "tamper",
                    "category": "server-validation",
                    "request": req["name"],
                    "field": field,
                    "mutation": label,
                    "sent_value": val,
                    "severity": "review",
                    "detail": (f"server returned {resp.status} for impossible "
                               f"{field}={val!r}; verify server-side validation"),
                    "response_status": resp.status,
                    "response_sample": resp.body[:500],
                })
    return findings


def replay_check(client, req):
    """Send the same request twice; flag if a one-time action succeeds both times."""
    if not req.get("expect_idempotent"):
        return []
    if client.dry_run:
        client.send(req["method"], req["path"], req.get("headers"), req.get("body"))
        client.send(req["method"], req["path"], req.get("headers"), req.get("body"))
        return []

    r1 = client.send(req["method"], req["path"], req.get("headers"), req.get("body"))
    r2 = client.send(req["method"], req["path"], req.get("headers"), req.get("body"))
    if _accepted(r1) and _accepted(r2):
        return [{
            "check": "replay",
            "category": "replay",
            "request": req["name"],
            "severity": "review",
            "detail": ("identical request accepted twice; confirm the action "
                       "is meant to be idempotent / single-use"),
            "response_status": [r1.status, r2.status],
            "response_sample": r2.body[:500],
        }]
    return []
