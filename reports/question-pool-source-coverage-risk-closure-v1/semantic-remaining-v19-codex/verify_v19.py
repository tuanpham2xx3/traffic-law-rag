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
selected = [p for p in packets if p["batch"] in range(21)]
expected_units = {u["id"]: (b, u) for p in selected for b in p["bodies"] for u in b["units"]}
expected_bodies = {b["id"]: b for p in selected for b in p["bodies"]}
review = json.loads((HERE / "batches-000-020-review.json").read_text(encoding="utf-8"))
progress = json.loads((HERE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
assert review["batches"] == list(range(21))
assert len(selected) == 21
assert len(review["units"]) == len(expected_units) == 130
assert len(review["bodies"]) == len(expected_bodies) == 126
assert {x["unit_id"] for x in review["units"]} == set(expected_units)
assert {x["body_id"] for x in review["bodies"]} == set(expected_bodies)

for row in review["units"]:
    body, unit = expected_units[row["unit_id"]]
    assert row["body_id"] == body["id"] and row["body_sha256"] == body["body_sha256"]
    assert row["fact"] == unit["fact"]
    assert row["fact_sha256"] == hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest()
    assert row["verdict"] in {"supported", "unsupported"} and row["train_admitted"] is False and row["dataset_promotion"] is False
    if row["unit_id"] in {"d9a271385a81d893ab285c605ac9951cc5026f44", "d6b759833ce131085769861f282624486ae2cda3", "5e83adc94567f33a4214001daa1e259765923fbf"}:
        assert row["verdict"] == "unsupported"
    else:
        assert row["verdict"] == "supported"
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
    if row["body_id"] == "ND-151-2024::dieu_11::coverage_batch_1|sourcebody:7323357c87fe9548401461de":
        assert row["verdict"] == "excluded_dependency"
        dep = row["dependency_evidence"][0]
        dep_path = Path(dep["source_md"])
        assert dep_path.is_file() and norm(dep["quote"]) in norm(dep_path.read_text(encoding="utf-8"))
    if row["body_id"] == "LAW-TTATGTDB-2024::dieu_83::coverage_batch_2|sourcebody:039cd98659a7535b396666c0":
        assert row["verdict"] == "gap"
    if row["body_id"] == "ND-151-2024::dieu_11::coverage_batch_2|sourcebody:ed9fad9c38e73cbb2ab1003d":
        assert row["verdict"] == "gap"
    if row["body_id"] == "ND-151-2024::dieu_11::coverage_batch_2|sourcebody:e1b0f477c2063f13270eeb4e":
        assert row["verdict"] == "gap"

cov = progress["coverage"]
assert cov["supported_units"] == 156
assert cov["unsupported"] == 4
assert cov["reviewed_units"] == 162
assert cov["unreviewed_units"] == 451
assert cov["complete_local_bodies"] == 144
assert cov["gap_bodies"] == 4
assert cov["excluded_bodies"] == 3
assert cov["excluded_dependency_bodies"] == 2
assert cov["unresolved_bodies"] == 1
assert cov["excluded_dependency_bodies"] == 2
assert cov["unreviewed_bodies"] == 401
assert cov["train_admitted"] is False and cov["promotion"] is False
assert manifest["provider_calls"] == 0 and manifest["train_admitted"] is False
unsupported_units = {row["unit_id"] for row in review["units"] if row["verdict"] == "unsupported"}
assert unsupported_units == {"d9a271385a81d893ab285c605ac9951cc5026f44", "d6b759833ce131085769861f282624486ae2cda3", "5e83adc94567f33a4214001daa1e259765923fbf"}
print(json.dumps({"gate": "PASS_HASH_IDS_SOURCE_QUOTES_PROGRESS", "batches": 21, "units": len(review["units"]), "bodies": len(review["bodies"]), "supported_total": cov["supported_units"], "unsupported_total": cov["unsupported"], "unreviewed_total": cov["unreviewed_units"], "gap_bodies": cov["gap_bodies"], "dependency_bodies": cov["excluded_dependency_bodies"], "train_admitted": cov["train_admitted"], "promotion": cov["promotion"]}, ensure_ascii=False))
