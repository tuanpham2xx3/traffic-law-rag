from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
V42 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v42-codex"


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
selected = [p for p in packets if p["batch"] in {67, 68}]
assert [p["batch"] for p in selected] == [67, 68]
expected_units = {u["id"]: (b, u) for p in selected for b in p["bodies"] for u in b["units"]}
expected_bodies = {b["id"]: b for p in selected for b in p["bodies"]}
review = json.loads((HERE / "batches-067-068-review.json").read_text(encoding="utf-8"))
assert review["batches"] == [67, 68] and review["input_packet_sha256"] == sha(packet_path)
assert review["packet_hashes"] == {str(p["batch"]): p["packet_sha256"] for p in selected}
assert len(expected_units) == len(review["units"]) == 12
assert len(expected_bodies) == len(review["bodies"]) == 12
assert review["unit_verdicts"] == {"supported": 11, "unsupported": 1}
assert review["body_verdicts"] == {"complete_local": 10, "gap": 2, "excluded_locator": 0, "excluded_dependency": 0}
assert review["train_admitted"] is False and review["dataset_promotion"] is False
assert {r["unit_id"] for r in review["units"]} == set(expected_units)
assert {r["body_id"] for r in review["bodies"]} == set(expected_bodies)

pdfs = {
    "ND-67-2023": (ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v6/raw/nd-67-2023/67-cp.signed.pdf", "85daf36b0811c11299a0e05b28c4ba2afdd8f9216da1e8652136cf74d00b6933"),
    "TT-12-2025-BCA": (ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/tt-12-2025-bca/15-bca.signed.pdf", "307f993f81e3949da59812a0cbabef58f6d1c4b62caecf8362b84c65ae949ed3"),
}
pages = {
    "a263ff162ba5098fbdab3e4a": [5], "98c6d74a88ef1244e70919d2": [5],
    "93e6522db031c2c86b112364": [5], "6b0e09cab8fb323a02864a4b": [6],
    "1aad4f5e4bc18bd1cee2243f": [6], "dfc056c2c4eb6c3a18484755": [6],
    "2d0cf56fc2538bba15ba55b7": [6], "6a64135099c171c33a7d8c4b": [7],
    "48f1554e1f7727fdde40d08f": [7], "6a79df2b3874b4d28680208e": [7],
    "3c79e242033a40495d05c398": [12], "e0de27ca6608bcb4e830e144": [12],
}
unsupported = "3a3e397b0f3d7aaac76d240b55d3f74bf49e3e13"
gap = "ND-67-2023::dieu_8::coverage_batch_1|sourcebody:6b0e09cab8fb323a02864a4b"
for row in review["units"]:
    body, unit = expected_units[row["unit_id"]]
    expected_verdict = "unsupported" if unit["id"] == unsupported else "supported"
    assert row["body_id"] == body["id"] and row["body_sha256"] == body["body_sha256"]
    assert row["fact"] == unit["fact"] and row["verdict"] == expected_verdict
    assert row["fact_sha256"] == hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest()
    assert row["train_admitted"] is False and row["dataset_promotion"] is False
    source = Path(row["direct_evidence"]["source_md"])
    assert source.is_file() and sha(source) == row["direct_evidence"]["source_file_sha256"]
    source_text = source.read_text(encoding="utf-8")
    assert row["direct_evidence"]["quotes"]
    assert all(norm(q) and norm(q) in norm(source_text) for q in row["direct_evidence"]["quotes"])
    assert row["direct_evidence"]["ledger_content_hash_kind"] == "chunk_content_hash_not_file_hash"
    family = body["id"].split("::", 1)[0]
    pdf, expected_sha = pdfs[family]
    ev = row["official_pdf_evidence"]
    body_pages = pages[body["id"].split("|sourcebody:", 1)[1]]
    assert ev["source_pdf"] == str(pdf) and ev["pdf_sha256"] == expected_sha == sha(pdf)
    assert ev["page"] == body_pages[0] and ev["pages"] == body_pages
    assert len(ev["quote"]) >= 20 and "visual inspection" in ev["review_method"]
assert next(r for r in review["units"] if r["unit_id"] == unsupported)["verdict"] == "unsupported"
assert "closed" in next(r for r in review["units"] if r["unit_id"] == unsupported)["reason"]

for row in review["bodies"]:
    body = expected_bodies[row["body_id"]]
    assert row["body_sha256"] == body["body_sha256"] and row["train_admitted"] is False
    if row["body_id"] == gap:
        assert body["units"] == [] and row["verdict"] == "gap"
        assert "Appendix I" in row["reason"]
    elif any(u["id"] == unsupported for u in body["units"]):
        assert row["verdict"] == "gap"
    else:
        assert row["verdict"] == "complete_local"

progress = json.loads((HERE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
base = json.loads((V42 / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
cov, old = progress["coverage"], base["coverage"]
for key, delta in {
    "supported_units": 11, "unsupported": 1, "reviewed_units": 12,
    "unreviewed_units": -12, "complete_local_bodies": 10,
    "gap_bodies": 2, "unreviewed_bodies": -12,
}.items():
    assert cov[key] == old[key] + delta, (key, cov[key], old[key] + delta)
assert cov["reviewed_units"] == 477 and cov["unreviewed_units"] == 136
assert cov["supported_units"] == 464 and cov["unsupported"] == 11
assert cov["complete_local_bodies"] == 413 and cov["gap_bodies"] == 16
assert cov["reviewed_percent_of_bounded_units"] == 77.81
assert cov["whole_corpus_denominator_verified"] is False
assert cov["train_admitted"] is False and cov["promotion"] is False
assert progress["provider_route"]["requests_in_this_review"] == 0

print(json.dumps({
    "gate": "PASS_HASH_IDS_SOURCE_QUOTES_PDF_HASH_PAGE_SCOPE_UNSUPPORTED_GAP_PROGRESS",
    "batches": [67, 68], "local_units": 12, "supported": 11, "unsupported": 1,
    "local_bodies": 12, "complete_bodies": 10, "gap_bodies": 2,
    "cumulative_supported": cov["supported_units"], "cumulative_unsupported": cov["unsupported"],
    "cumulative_reviewed": cov["reviewed_units"], "cumulative_unreviewed": cov["unreviewed_units"],
    "reviewed_percent": cov["reviewed_percent_of_bounded_units"],
    "train_admitted": False, "provider_calls": 0,
}, ensure_ascii=False))
