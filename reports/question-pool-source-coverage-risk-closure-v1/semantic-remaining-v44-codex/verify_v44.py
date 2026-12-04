from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
V43 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v43-codex"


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
assert manifest["provider_calls"] == 0 and manifest["train_admitted"] is False

packet_path = V10 / "packets.jsonl"
packets = [json.loads(x) for x in packet_path.read_text(encoding="utf-8").splitlines() if x.strip()]
selected = [p for p in packets if p["batch"] in {69, 70}]
all_relevant = [p for p in packets if p["batch"] in {67, 68, 69, 70}]
assert [p["batch"] for p in selected] == [69, 70]
expected_units = {u["id"]: (b, u) for p in selected for b in p["bodies"] for u in b["units"]}
expected_bodies = {b["id"]: b for p in selected for b in p["bodies"]}
all_units = {u["id"]: (b, u) for p in all_relevant for b in p["bodies"] for u in b["units"]}
review = json.loads((HERE / "batches-069-070-review.json").read_text(encoding="utf-8"))
assert review["batches"] == [69, 70] and review["input_packet_sha256"] == sha(packet_path)
assert review["packet_hashes"] == {str(p["batch"]): p["packet_sha256"] for p in selected}
assert len(expected_units) == len(review["units"]) == 12
assert len(expected_bodies) == len(review["bodies"]) == 12
assert review["unit_verdicts"] == {"supported": 12}
assert review["body_verdicts"] == {"complete_local": 12, "gap": 0, "excluded_locator": 0, "excluded_dependency": 0}
assert review["train_admitted"] is False and review["dataset_promotion"] is False
assert {r["unit_id"] for r in review["units"]} == set(expected_units)
assert {r["body_id"] for r in review["bodies"]} == set(expected_bodies)

pdf = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/tt-12-2025-bca/15-bca.signed.pdf"
pdf_hash = "307f993f81e3949da59812a0cbabef58f6d1c4b62caecf8362b84c65ae949ed3"
pages = {
    "fdc40deef9aa1d9cb1a45d89": [12], "b601260bb223a47b72e2aafc": [12],
    "d059be1438be46510d3d6905": [12], "78e44392d3b44ba98f6c308f": [12],
    "bb51e0130d24de40d3ef1744": [12], "5fcd1b364e7748bf79a0c94b": [12],
    "6d86040c13bd6cd0cd4679f3": [13], "61736c47259796677d2a0459": [13],
    "3ae100fac5993d1f8650bb48": [13], "7899620bf88dd863c82562ba": [13],
    "f7a9c91f571670d6741e1eb0": [13], "182f2f96dc8dc77cba8cf4dd": [13],
}
expected_deps = {
    "454b5b87ee0c740e22285be88dd21b2f2258f9bc": {
        "TT-12-2025-BCA-PART1::dieu_17::khoan_1::diem_a::0130",
        "TT-12-2025-BCA-PART1::dieu_17::khoan_1::diem_e::0135",
        "TT-12-2025-BCA-PART1::dieu_17::khoan_1::diem_g::0136",
    },
    "78493468371071fcfcbd4ac21b2033fba8155006": {"TT-12-2025-BCA-PART1::dieu_17::khoan_1::diem_a::0130"},
    "b56fa28a9d8dce88546d4f0d232c49f313e7ee30": {"TT-12-2025-BCA-PART1::dieu_17::khoan_3::diem_b::0139"},
}
expected_dep_bodies = {
    "TT-12-2025-BCA-PART1::dieu_17::khoan_1::diem_a::0130": "TT-12-2025-BCA::dieu_17::coverage_batch_1|sourcebody:3c79e242033a40495d05c398",
    "TT-12-2025-BCA-PART1::dieu_17::khoan_1::diem_e::0135": "TT-12-2025-BCA::dieu_17::coverage_batch_1|sourcebody:78e44392d3b44ba98f6c308f",
    "TT-12-2025-BCA-PART1::dieu_17::khoan_1::diem_g::0136": "TT-12-2025-BCA::dieu_17::coverage_batch_1|sourcebody:bb51e0130d24de40d3ef1744",
    "TT-12-2025-BCA-PART1::dieu_17::khoan_3::diem_b::0139": "TT-12-2025-BCA::dieu_17::coverage_batch_1|sourcebody:61736c47259796677d2a0459",
}
for row in review["units"]:
    body, unit = expected_units[row["unit_id"]]
    assert row["body_id"] == body["id"] and row["body_sha256"] == body["body_sha256"]
    assert row["fact"] == unit["fact"] and row["fact_sha256"] == hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest()
    assert row["verdict"] == "supported" and row["train_admitted"] is False and row["dataset_promotion"] is False
    direct = row["direct_evidence"]
    source = Path(direct["source_md"])
    assert source.is_file() and sha(source) == direct["source_file_sha256"]
    text = source.read_text(encoding="utf-8")
    assert direct["quotes"] and all(norm(q) and norm(q) in norm(text) for q in direct["quotes"])
    assert direct["ledger_content_hash_kind"] == "chunk_content_hash_not_file_hash"
    ev = row["official_pdf_evidence"]
    expected_pages = pages[body["id"].split("|sourcebody:", 1)[1]]
    assert ev["source_pdf"] == str(pdf) and ev["pdf_sha256"] == pdf_hash == sha(pdf)
    assert ev["page"] == expected_pages[0] and ev["pages"] == expected_pages
    assert "visual inspection" in ev["review_method"]
    dep_ids = {dep["chunk_id"] for dep in row["dependency_evidence"]}
    assert dep_ids == expected_deps.get(row["unit_id"], set()), (row["unit_id"], dep_ids)
    for dep in row["dependency_evidence"]:
        dep_source = Path(dep["source_md"])
        assert dep_source.is_file() and sha(dep_source) == dep["source_file_sha256"]
        assert dep["quotes"] and all(norm(q) in norm(dep_source.read_text(encoding="utf-8")) for q in dep["quotes"])
        assert dep["source_pdf"] == str(pdf) and dep["pdf_sha256"] == pdf_hash
        assert dep["pdf_page"] in {12, 13}
        assert dep["source_locator"] == expected_dep_bodies[dep["chunk_id"]]

for row in review["bodies"]:
    body = expected_bodies[row["body_id"]]
    assert row["body_sha256"] == body["body_sha256"] and row["verdict"] == "complete_local"
    assert row["train_admitted"] is False

progress = json.loads((HERE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
base = json.loads((V43 / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
cov, old = progress["coverage"], base["coverage"]
for key, delta in {"supported_units": 12, "reviewed_units": 12, "unreviewed_units": -12, "complete_local_bodies": 12, "unreviewed_bodies": -12}.items():
    assert cov[key] == old[key] + delta, (key, cov[key], old[key] + delta)
assert cov["reviewed_units"] == 489 and cov["unreviewed_units"] == 124
assert cov["supported_units"] == 476 and cov["unsupported"] == 11
assert cov["complete_local_bodies"] == 425 and cov["gap_bodies"] == 16
assert cov["reviewed_percent_of_bounded_units"] == 79.77
assert cov["whole_corpus_denominator_verified"] is False
assert cov["train_admitted"] is False and cov["promotion"] is False
assert progress["provider_route"]["requests_in_this_review"] == 0

print(json.dumps({
    "gate": "PASS_HASH_IDS_SOURCE_QUOTES_PDF_HASH_PAGE_DEPENDENCIES_PROGRESS",
    "batches": [69, 70], "local_units": 12, "local_supported": 12,
    "local_bodies": 12, "complete_bodies": 12, "dependency_links": 5,
    "cumulative_supported": cov["supported_units"], "cumulative_unsupported": cov["unsupported"],
    "cumulative_reviewed": cov["reviewed_units"], "cumulative_unreviewed": cov["unreviewed_units"],
    "reviewed_percent": cov["reviewed_percent_of_bounded_units"],
    "train_admitted": False, "provider_calls": 0,
}, ensure_ascii=False))
