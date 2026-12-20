"""Versioned catalogue, independent matrix expansion, and portable evidence primitives."""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
CATALOGUE = Path(__file__).parent / "catalogue/scenarios.v2.json"
RUNS = Path(__file__).parent / "runs"
EXECUTORS = {"legacy", "document", "guards", "overlap", "edit", "guided", "fault", "deployed", "performance", "package", "interaction", "product"}


def utc():
    return datetime.now(timezone.utc).isoformat()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    return digest(path.read_bytes())


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def confined(root, relative):
    path = (root / relative).resolve()
    if Path(relative).is_absolute() or not path.is_relative_to(root.resolve()):
        raise ValueError(f"Evidence outside bundle: {relative}")
    return path


def catalogue(path=CATALOGUE, validate_fixtures=True):
    spec = read(path)
    if spec["version"] != 2:
        raise ValueError("Unsupported catalogue")
    found = {}
    for v in spec["variants"]:
        key = v["key"]
        if not re.fullmatch("[a-z][a-z0-9-]*", key) or key in found:
            raise ValueError(f"Invalid or duplicate variant {key}")
        if v["executor"] not in EXECUTORS or not set(v["profiles"]) <= set(spec["profiles"]):
            raise ValueError(f"Unknown executor or profile: {key}")
        for field in ("setup","action","outcome","roles","assertions","fixtures","priority","input"):
            if not v.get(field):
                raise ValueError(f"Missing {field}: {key}")
        if validate_fixtures:
            for fixture in v["fixtures"]:
                if file_hash(confined(ROOT, fixture)) != spec["fixture_sha256"].get(fixture):
                    raise ValueError(f"Changed or unpinned fixture {fixture}")
        if v["executor"]=="guided" and validate_fixtures:
            from cards import steps
            if not steps(key):
                raise ValueError(f"Missing guided worksheet for {key}")
        found[key] = v
    return found


def expand(variants, profile, subset=(), browser=None, width=None, matrix=False):
    if profile == "legacy":
        active = [v for v in variants.values() if v["executor"] == "legacy" or v["key"] in subset]
    else:
        active = [v for v in variants.values() if profile in v["profiles"]]
    if subset:
        absent = set(subset) - {v["key"] for v in active}
        if absent:
            raise ValueError(f"Unknown or out-of-profile variants: {sorted(absent)}")
        active = [v for v in active if v["key"] in subset]
    if not active:
        raise ValueError(f"Empty profile {profile}")
    cells = []
    for v in active:
        products = v.get("products") or (["chromium","firefox"] if matrix or profile in ("candidate","commissioning") else ["chromium"])
        widths = [1440,768] if matrix or profile == "candidate" else [1440]
        if browser:
            products = [x for x in products if x == browser] if profile != "legacy" else [browser]
        if width:
            widths = [width] if width in widths or profile == "legacy" else []
        repeats = 10 if profile == "commissioning" and v["params"].get("timing") != "settled" else 3 if profile == "performance" else 1
        target = profile if profile in ("installed","deployed","guided") else "viewer"
        for product in products:
            for w in widths:
                for rep in range(1,repeats+1):
                    key = f"{profile}/{v['key']}/{target}/{product}-{w}x900/{v['input']}/{rep}"
                    cells.append(dict(id=key, profile=profile, variant=v["key"], target=target,
                                      browser=product,width=w,height=900,input=v["input"],repetition=rep))
    if not cells:
        raise ValueError("Filters select no cells")
    return cells
