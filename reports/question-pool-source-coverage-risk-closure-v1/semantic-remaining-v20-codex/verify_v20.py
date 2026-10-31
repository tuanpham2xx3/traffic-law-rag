from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"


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
selected = [p for p in packets if p["batch"] in range(23)]
expected_units = {u["id"]: (b, u) for p in selected for b in p["bodies"] for u in b["units"]}
expected_bodies = {b["id"]: b for p in selected for b in p["bodies"]}
review = json.loads((HERE / "batches-000-022-review.json").read_text(encoding="utf-8"))
progress = json.loads((HERE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
assert review["batches"] == list(range(23))
assert len(selected) == 23
assert len(review["units"]) == len(expected_units) == 143
assert len(review["bodies"]) == len(expected_bodies) == 138
assert {x["unit_id"] for x in review["units"]} == set(expected_units)
assert {x["body_id"] for x in review["bodies"]} == set(expected_bodies)

unsupported_ids = {"d9a271385a81d893ab285c605ac9951cc5026f44", "d6b759833ce131085769861f282624486ae2cda3", "5e83adc94567f33a4214001daa1e259765923fbf"}
for row in review["units"]:
    body, unit = expected_units[row["unit_id"]]
    assert row["body_id"] == body["id"] and row["body_sha256"] == body["body_sha256"]
    assert row["fact"] == unit["fact"]
    assert row["fact_sha256"] == hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest()
    assert row["verdict"] in {"supported", "unsupported"} and row["train_admitted"] is False and row["dataset_promotion"] is False
    assert row["verdict"] == ("unsupported" if row["unit_id"] in unsupported_ids else "supported")
    direct = row["direct_evidence"]
    direct_path = Path(direct["source_md"])
    direct_text = direct_path.read_text(encoding="utf-8")
    assert direct.get("quotes") and not direct.get("quote"), row["unit_id"]
    assert all(norm(q) and norm(q) in norm(direct_text) for q in direct["quotes"]), row["unit_id"]
    for dep in row["dependency_evidence"]:
        dep_path = Path(dep["source_md"])
        dep_source = norm(dep_path.read_text(encoding="utf-8"))
        assert norm(dep["quote"]) in dep_source
        if dep.get("context_quote"):
            assert norm(dep["context_quote"]) in dep_source

for row in review["bodies"]:
    body = expected_bodies[row["body_id"]]
    assert row["body_sha256"] == body["body_sha256"]
    assert row["train_admitted"] is False
    if row["body_id"] == "ND-151-2024::dieu_11::coverage_batch_1|sourcebody:7323357c87fe9548401461de":
        assert row["verdict"] == "excluded_dependency"
    if row["body_id"] in {
        "LAW-TTATGTDB-2024::dieu_83::coverage_batch_2|sourcebody:039cd98659a7535b396666c0",
        "ND-151-2024::dieu_11::coverage_batch_2|sourcebody:ed9fad9c38e73cbb2ab1003d",
        "ND-151-2024::dieu_11::coverage_batch_2|sourcebody:e1b0f477c2063f13270eeb4e",
    }:
        assert row["verdict"] == "gap"

cov = progress["coverage"]
expected = {"bounded_units": 613, "supported_units": 169, "unsupported": 4, "reviewed_units": 175, "unreviewed_units": 438, "complete_local_bodies": 156, "gap_bodies": 4, "excluded_bodies": 3, "excluded_dependency_bodies": 2, "unresolved_bodies": 1, "unreviewed_bodies": 389}
for key, value in expected.items():
    assert cov[key] == value, (key, cov[key], value)
assert cov["whole_corpus_denominator_verified"] is False
assert cov["train_admitted"] is False and cov["promotion"] is False
assert manifest["provider_calls"] == 0 and manifest["train_admitted"] is False
assert {row["unit_id"] for row in review["units"] if row["verdict"] == "unsupported"} == unsupported_ids
assert review["body_verdicts"] == {"complete_local": 131, "gap": 4, "excluded_locator": 1, "excluded_dependency": 2}
print(json.dumps({"gate": "PASS_HASH_IDS_FRAGMENT_SOURCE_QUOTES_PROGRESS_DEPENDENCIES", "batches": 23, "units": len(review["units"]), "bodies": len(review["bodies"]), "supported_total": cov["supported_units"], "unsupported_total": cov["unsupported"], "unreviewed_total": cov["unreviewed_units"], "reviewed_percent": cov["reviewed_percent_of_bounded_units"], "train_admitted": False, "provider_calls": 0}, ensure_ascii=False))
