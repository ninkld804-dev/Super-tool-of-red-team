"""Static scan of your own APK for secrets and endpoints baked into the client.

Read-only: opens the APK as a zip and runs regexes over the bytes. Never
executes anything. Anything it finds is extractable by anyone who downloads
your app, so it should not be a real secret.
"""
import re
import zipfile

PATTERNS = {
    "aws_access_key": (re.compile(rb"AKIA[0-9A-Z]{16}"), "review"),
    "google_api_key": (re.compile(rb"AIza[0-9A-Za-z_\-]{35}"), "review"),
    "private_key": (re.compile(rb"-----BEGIN (?:RSA |EC |)PRIVATE KEY-----"), "review"),
    "url": (re.compile(rb"https?://[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]{4,200}"), "info"),
}

MAX_ENTRY_BYTES = 5 * 1024 * 1024
MAX_HITS_PER_TYPE = 20


def scan_apk(path):
    findings = []
    counts = {k: 0 for k in PATTERNS}
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            try:
                data = z.read(name)[:MAX_ENTRY_BYTES]
            except Exception:
                continue
            for kind, (rx, sev) in PATTERNS.items():
                if counts[kind] >= MAX_HITS_PER_TYPE:
                    continue
                for m in rx.finditer(data):
                    counts[kind] += 1
                    findings.append({
                        "check": "static_scan",
                        "category": "static-apk",
                        "kind": kind,
                        "severity": sev,
                        "file": name,
                        "match": m.group(0).decode(errors="replace")[:200],
                        "detail": (f"{kind} baked into the client ({name}); "
                                   "anyone who downloads the APK can read it"),
                    })
                    if counts[kind] >= MAX_HITS_PER_TYPE:
                        break
    return findings
