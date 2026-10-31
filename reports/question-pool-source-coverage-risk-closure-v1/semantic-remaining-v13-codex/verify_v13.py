from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
SOURCE_ROOT = Path(r"C:\PROJECT\GP-corpus-clean-v2")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(value: str) -> str:
    value = re.sub(r"<!--.*?-->", " ", value, flags=re.S)
    return re.sub(r"\s+", " ", value).strip()


manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
for name, digest in manifest["inputs"].items():
    path = Path(name) if Path(name).is_absolute() else ROOT / name
    assert path.is_file() and sha(path) == digest, f"input hash mismatch: {path}"
for name, digest in manifest["outputs"].items():
    path = HERE / name
    assert path.is_file() and sha(path) == digest, f"output hash mismatch: {path}"

packets = [json.loads(line) for line in (V10 / "packets.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
selected = [p for p in packets if p["batch"] in range(9)]
expected_units = {u["id"]: (b, u) for p in selected for b in p["bodies"] for u in b["units"]}
expected_bodies = {b["id"]: b for p in selected for b in p["bodies"]}
review = json.loads((HERE / "batches-000-008-review.json").read_text(encoding="utf-8"))
progress = json.loads((HERE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
assert review["batches"] == list(range(9))
assert len(selected) == 9
assert len(review["units"]) == len(expected_units) == 53
assert len(review["bodies"]) == len(expected_bodies) == 54
assert {x["unit_id"] for x in review["units"]} == set(expected_units)
assert {x["body_id"] for x in review["bodies"]} == set(expected_bodies)

for row in review["units"]:
    body, unit = expected_units[row["unit_id"]]
    assert row["body_id"] == body["id"] and row["body_sha256"] == body["body_sha256"]
    assert row["fact"] == unit["fact"]
    assert row["fact_sha256"] == hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest()
    assert row["verdict"] == "supported" and row["train_admitted"] is False and row["dataset_promotion"] is False
    direct = Path(row["direct_evidence"]["source_md"])
    assert direct.is_file() and norm(row["direct_evidence"]["quote"]) in norm(direct.read_text(encoding="utf-8"))
    for dep in row["dependency_evidence"]:
        dep_path = Path(dep["source_md"])
        dep_source = norm(dep_path.read_text(encoding="utf-8"))
        assert norm(dep["quote"]) in dep_source
        if dep["context_quote"]:
            assert norm(dep["context_quote"]) in dep_source

for row in review["bodies"]:
    body = expected_bodies[row["body_id"]]
    assert row["body_sha256"] == body["body_sha256"]
    assert row["train_admitted"] is False

cov = progress["coverage"]
assert cov["supported_units"] == 82
assert cov["reviewed_units"] == 85
assert cov["unreviewed_units"] == 528
assert cov["complete_local_bodies"] == 77
assert cov["excluded_bodies"] == 3
assert cov["excluded_dependency_bodies"] == 1
assert cov["unresolved_bodies"] == 1
assert cov["unreviewed_bodies"] == 473
assert cov["train_admitted"] is False and cov["promotion"] is False
assert manifest["provider_calls"] == 0 and manifest["train_admitted"] is False
print(json.dumps({"gate": "PASS_HASH_IDS_SOURCE_QUOTES_PROGRESS", "batches": 9, "units": len(review["units"]), "bodies": len(review["bodies"]), "supported_total": cov["supported_units"], "unreviewed_total": cov["unreviewed_units"], "train_admitted": cov["train_admitted"], "promotion": cov["promotion"]}, ensure_ascii=False))
