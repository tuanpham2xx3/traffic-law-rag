from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
V41 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v41-codex"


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
selected = [p for p in packets if p["batch"] in {65, 66}]
assert [p["batch"] for p in selected] == [65, 66]
expected_units = {u["id"]: (b, u) for p in selected for b in p["bodies"] for u in b["units"]}
expected_bodies = {b["id"]: b for p in selected for b in p["bodies"]}
review = json.loads((HERE / "batches-065-066-review.json").read_text(encoding="utf-8"))
assert review["batches"] == [65, 66] and review["input_packet_sha256"] == sha(packet_path)
assert review["packet_hashes"] == {str(p["batch"]): p["packet_sha256"] for p in selected}
assert len(expected_units) == len(review["units"]) == 18
assert len(expected_bodies) == len(review["bodies"]) == 12
assert review["unit_verdicts"] == {"supported": 18}
assert review["body_verdicts"] == {"complete_local": 12, "gap": 0, "excluded_locator": 0, "excluded_dependency": 0}
assert review["train_admitted"] is False and review["dataset_promotion"] is False
assert {r["unit_id"] for r in review["units"]} == set(expected_units)
assert {r["body_id"] for r in review["bodies"]} == set(expected_bodies)

source_root = Path(r"C:\PROJECT\GP-corpus-clean-v2")
pdf = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v6/raw/nd-67-2023/67-cp.signed.pdf"
pdf_hash = "85daf36b0811c11299a0e05b28c4ba2afdd8f9216da1e8652136cf74d00b6933"
pages_by_body = {
    "ae1569cb087ae2059391cfbc": [8], "90106c227eb58f393608d3b4": [8, 9],
    "59774c92ac3f742ca9c67fd4": [9], "5f9a8a0e9f2bcd409c02d8ea": [9],
    "e7a4f1b4ccbeee8d5dbc6225": [9], "0d24718cb6ff1cfbb6c3f150": [9, 10],
    "65cfd8c71af40ad8d761c054": [10], "105d66c5a4770ba5654f5912": [10],
    "0c3336fb1de3c89870848e21": [10], "b627febbe498d6deff0b47b6": [10],
    "e66eb27240eb43be42ec9e50": [10], "81b9c8c0e40fad0c69657ac5": [10],
}
for row in review["units"]:
    body, unit = expected_units[row["unit_id"]]
    assert row["body_id"] == body["id"] and row["body_sha256"] == body["body_sha256"]
    assert row["fact"] == unit["fact"]
    assert row["fact_sha256"] == hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest()
    assert row["verdict"] == "supported" and row["train_admitted"] is False and row["dataset_promotion"] is False
    source = Path(row["direct_evidence"]["source_md"])
    if not source.is_absolute():
        source = source_root / source if (source_root / source).is_file() else ROOT / source
    assert source.is_file() and sha(source) == row["direct_evidence"]["source_file_sha256"]
    content = source.read_text(encoding="utf-8")
    assert row["direct_evidence"]["quotes"]
    assert all(norm(q) and norm(q) in norm(content) for q in row["direct_evidence"]["quotes"])
    ev = row["official_pdf_evidence"]
    pages = pages_by_body[body["id"].split("|sourcebody:", 1)[1]]
    assert ev["source_pdf"] == str(pdf) and ev["pdf_sha256"] == pdf_hash == sha(pdf)
    assert ev["page"] == pages[0] and ev["pages"] == pages
    assert len(ev["quote"]) >= 30 and "visual inspection" in ev["review_method"]

for row in review["bodies"]:
    body = expected_bodies[row["body_id"]]
    assert row["body_sha256"] == body["body_sha256"] and row["verdict"] == "complete_local"
    assert row["train_admitted"] is False
    pages = pages_by_body[body["id"].split("|sourcebody:", 1)[1]]
    assert row["official_pdf_evidence"]["pages"] == pages
    assert row["official_pdf_evidence"]["pdf_sha256"] == pdf_hash

progress = json.loads((HERE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
base = json.loads((V41 / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
cov, old = progress["coverage"], base["coverage"]
for key, delta in {"supported_units": 18, "reviewed_units": 18, "unreviewed_units": -18, "complete_local_bodies": 12, "unreviewed_bodies": -12}.items():
    assert cov[key] == old[key] + delta, (key, cov[key], old[key] + delta)
assert cov["reviewed_units"] == 465 and cov["unreviewed_units"] == 148
assert cov["supported_units"] == 453 and cov["unsupported"] == 10
assert cov["reviewed_percent_of_bounded_units"] == 75.86
assert cov["whole_corpus_denominator_verified"] is False
assert cov["train_admitted"] is False and cov["promotion"] is False
assert progress["provider_route"]["requests_in_this_review"] == 0

print(json.dumps({
    "gate": "PASS_HASH_IDS_SOURCE_QUOTES_PDF_HASH_PAGE_SPANS_SCOPE_PROGRESS",
    "batches": [65, 66], "local_units": 18, "local_supported": 18,
    "local_bodies": 12, "complete_bodies": 12,
    "cumulative_supported": cov["supported_units"], "cumulative_unsupported": cov["unsupported"],
    "cumulative_reviewed": cov["reviewed_units"], "cumulative_unreviewed": cov["unreviewed_units"],
    "reviewed_percent": cov["reviewed_percent_of_bounded_units"],
    "train_admitted": False, "provider_calls": 0,
}, ensure_ascii=False))
