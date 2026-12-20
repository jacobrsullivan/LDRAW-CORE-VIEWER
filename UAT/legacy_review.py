"""Verify a completed UAT evidence bundle and print each automated verdict."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path


def verify(run):
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    rows = summary["attempts"]
    if not rows:
        raise ValueError("Empty attempt ledger")
    seen = set()
    counts = Counter()
    for row in rows:
        key = (row["browser"], row["width"], row["height"], row["case"])
        status = row["status"]
        if key in seen or status not in {"PASS", "FAIL", "BLOCKED"}:
            raise ValueError(f"Duplicate or unfinished attempt: {key}, {status}")
        seen.add(key)
        counts[status] += 1
        files = row.get("artifacts", {})
        if status == "PASS" and not any(name.endswith(".png") for name in files):
            raise ValueError(f"Missing screenshot evidence for {key}")
        if status == "PASS" and row["case"] == "persistence" and not any(name.endswith(".ldr") for name in files):
            raise ValueError(f"Missing saved scene for {key}")
        for name, digest in files.items():
            file = (run / row["evidence"] / name).resolve()
            if not file.is_relative_to(run) or sha256(file.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Evidence mismatch: {file}")
        print(f"{key[0]:8} {key[1]:4}x{key[2]}  {key[3]:12} {status}")
    print(f"{sum(counts.values())} attempts, {counts['PASS']} passed, "
          f"{counts['FAIL']} failed, {counts['BLOCKED']} blocked. Recorded artifact hashes verified.")


