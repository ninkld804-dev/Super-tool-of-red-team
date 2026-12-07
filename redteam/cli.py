import argparse
import json
import sys

from .checks import replay_check, tamper_check
from .client import RestJsonClient
from .config import load
from .static_scan import scan_apk

CHECKS = {"tamper": tamper_check, "replay": replay_check}


def run(cfg, dry_run=True):
    client = RestJsonClient(
        cfg["base_url"],
        rate_limit_seconds=cfg.get("rate_limit_seconds", 0.2),
        dry_run=dry_run,
    )
    findings = []
    for req in cfg["requests"]:
        for fn in CHECKS.values():
            findings.extend(fn(client, req))
    # Static scan reads a local file only (no network), so it runs in dry-run too.
    if cfg.get("apk_path"):
        findings.extend(scan_apk(cfg["apk_path"]))
    return findings, client


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Server-side API validation tester for your own game "
                    "backends (authorized testing only).")
    p.add_argument("config", help="path to target config JSON")
    p.add_argument("--live", action="store_true",
                   help="actually send requests (default: dry-run, sends nothing)")
    p.add_argument("-o", "--out", default="findings.json")
    args = p.parse_args(argv)

    cfg = load(args.config)
    findings, client = run(cfg, dry_run=not args.live)
    with open(args.out, "w") as f:
        json.dump({
            "dry_run": not args.live,
            "requests_sent": client.sent,
            "findings": findings,
        }, f, indent=2)

    by_cat = {}
    for f in findings:
        by_cat[f.get("category", "?")] = by_cat.get(f.get("category", "?"), 0) + 1
    mode = "LIVE" if args.live else "DRY-RUN (nothing sent)"
    cats = " ".join(f"{k}={v}" for k, v in sorted(by_cat.items())) or "none"
    print(f"[{mode}] sent={client.sent} findings={len(findings)} [{cats}] -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
