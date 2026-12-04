from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
BASE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v45-codex"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(value: str) -> str:
    value = re.sub(r"<!--.*?-->", " ", value, flags=re.S)
    return re.sub(r"\s+", " ", value).strip()


manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
for raw, digest in manifest["inputs"].items():
    path = Path(raw) if Path(raw).is_absolute() else ROOT / raw
    assert path.is_file() and sha(path) == digest, f"input hash mismatch: {path}"
for name, digest in manifest["outputs"].items():
    path = HERE / name
    assert path.is_file() and sha(path) == digest, f"output hash mismatch: {path}"
assert manifest["provider_calls"] == 0 and manifest["train_admitted"] is False

packets = [json.loads(line) for line in (V10 / "packets.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
selected = [packet for packet in packets if packet["batch"] in {73, 74}]
assert [packet["batch"] for packet in selected] == [73, 74]
expected_units = {unit["id"]: (body, unit) for packet in selected for body in packet["bodies"] for unit in body["units"]}
expected_bodies = {body["id"]: body for packet in selected for body in packet["bodies"]}
review = json.loads((HERE / "batches-073-074-review.json").read_text(encoding="utf-8"))
assert review["batches"] == [73, 74] and review["input_packet_sha256"] == sha(V10 / "packets.jsonl")
assert review["packet_hashes"] == {str(packet["batch"]): packet["packet_sha256"] for packet in selected}
assert len(expected_units) == len(review["units"]) == 19
assert len(expected_bodies) == len(review["bodies"]) == 12
assert review["unit_verdicts"] == {"supported": 19}
assert review["body_verdicts"] == {"complete_local": 12, "gap": 0, "excluded_locator": 0, "excluded_dependency": 0}
assert not review["train_admitted"] and not review["dataset_promotion"]
assert {row["unit_id"] for row in review["units"]} == set(expected_units)
assert {row["body_id"] for row in review["bodies"]} == set(expected_bodies)

expected_pages = {
    "83cbc56b413d24e10a8282e3": [16], "fa8f93ec83007a8721063cf6": [16],
    "f7bcacfde2faf5d4813a211e": [16, 17], "98612fe0a76de8d0174b4ba9": [17],
    "ae6eabfaaa26f9b20d96aa4b": [32], "c21067a443e4fd7ca861e992": [32],
    "ab048826c0d754f8a97793c0": [32], "b39e4104c673ab0b5973269b": [8],
    "748a00d7a0296a5aa2dc1d4a": [8], "4f6493be6d8b02f24d616755": [8],
    "ef26005e8a75ae60442326a3": [8], "22924fd741c43fdf83cdba42": [8],
}
unit_rows = {row["unit_id"]: row for row in review["units"]}
for uid, (body, unit) in expected_units.items():
    row = unit_rows[uid]
    assert row["body_id"] == body["id"] and row["body_sha256"] == body["body_sha256"]
    assert row["fact"] == unit["fact"] and row["fact_sha256"] == hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest()
    assert row["verdict"] == "supported" and row["train_admitted"] is False and row["dataset_promotion"] is False
    direct = row["direct_evidence"]
    source = Path(direct["source_md"])
    assert source.is_file() and sha(source) == direct["source_file_sha256"]
    text = source.read_text(encoding="utf-8")
    assert direct["quotes"] and all(norm(quote) and norm(quote) in norm(text) for quote in direct["quotes"])
    assert direct["ledger_content_hash_kind"] == "chunk_content_hash_not_file_hash"
    suffix = body["id"].split("|sourcebody:", 1)[1]
    assert suffix in expected_pages
    ev = row["official_pdf_evidence"]
    pdf = Path(ev["source_pdf"])
    assert pdf.is_file() and sha(pdf) == ev["pdf_sha256"]
    assert ev["page"] == expected_pages[suffix][0] and ev["pages"] == expected_pages[suffix]
    assert "visual inspection" in ev["review_method"]
    assert not row["dependency_evidence"]

body_rows = {row["body_id"]: row for row in review["bodies"]}
for body_id, body in expected_bodies.items():
    row = body_rows[body_id]
    assert row["body_sha256"] == body["body_sha256"] and row["verdict"] == "complete_local"
    assert row["train_admitted"] is False

progress = json.loads((HERE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
base = json.loads((BASE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
cov, old = progress["coverage"], base["coverage"]
for key, delta in {"supported_units": 19, "reviewed_units": 19, "unreviewed_units": -19,
                   "complete_local_bodies": 12, "unreviewed_bodies": -12}.items():
    assert cov[key] == old[key] + delta, (key, cov[key], old[key] + delta)
assert cov["supported_units"] == 509 and cov["unsupported"] == 11
assert cov["reviewed_units"] == 522 and cov["unreviewed_units"] == 91
assert cov["complete_local_bodies"] == 449 and cov["gap_bodies"] == 16
assert cov["reviewed_percent_of_bounded_units"] == 85.15
assert cov["whole_corpus_denominator_verified"] is False
assert cov["train_admitted"] is False and cov["promotion"] is False
assert progress["provider_route"]["requests_in_this_review"] == 0

print(json.dumps({
    "gate": "PASS_HASH_IDS_SOURCE_QUOTES_PDF_HASH_PAGE_SCOPE_PROGRESS",
    "batches": [73, 74], "local_units": 19, "local_supported": 19,
    "local_bodies": 12, "complete_bodies": 12,
    "cumulative_supported": cov["supported_units"], "cumulative_unsupported": cov["unsupported"],
    "cumulative_reviewed": cov["reviewed_units"], "cumulative_unreviewed": cov["unreviewed_units"],
    "reviewed_percent": cov["reviewed_percent_of_bounded_units"],
    "train_admitted": False, "provider_calls": 0,
}, ensure_ascii=False))
