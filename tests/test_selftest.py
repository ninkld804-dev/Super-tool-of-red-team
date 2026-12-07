import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from redteam.cli import run  # noqa: E402
from tests.mock_server import start  # noqa: E402


def main():
    srv = start()
    port = srv.server_address[1]
    cfg = {
        "base_url": f"http://127.0.0.1:{port}",
        "rate_limit_seconds": 0,
        "requests": [{
            "name": "buy_item",
            "method": "POST",
            "path": "/api/buy",
            "headers": {"Content-Type": "application/json"},
            "body": {"item_id": 10, "price": 100, "qty": 1},
            "tamper_fields": ["price", "qty"],
            "expect_idempotent": True,
        }],
    }

    # 1) dry-run must send nothing and report nothing.
    findings, client = run(cfg, dry_run=True)
    assert client.sent == 0, "dry-run must not send"
    assert findings == [], "dry-run must not report findings"

    # 2) live run against the vulnerable mock must catch both issue types.
    findings, client = run(cfg, dry_run=False)
    assert client.sent > 0, "live run should send"
    kinds = {f["check"] for f in findings}
    assert "tamper" in kinds, "should flag accepted impossible values"
    assert "replay" in kinds, "should flag non-idempotent action"

    srv.shutdown()
    print(f"SELF-TEST PASS: dry-run safe, {len(findings)} findings on mock, "
          f"sent={client.sent}")


if __name__ == "__main__":
    main()
