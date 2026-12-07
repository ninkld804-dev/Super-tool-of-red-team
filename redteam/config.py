import json

REQUIRED = ("base_url", "requests")


def load(path):
    with open(path) as f:
        cfg = json.load(f)
    for k in REQUIRED:
        if k not in cfg:
            raise ValueError(f"config missing '{k}'")
    for i, r in enumerate(cfg["requests"]):
        for k in ("name", "method", "path"):
            if k not in r:
                raise ValueError(f"request #{i} missing '{k}'")
    return cfg
