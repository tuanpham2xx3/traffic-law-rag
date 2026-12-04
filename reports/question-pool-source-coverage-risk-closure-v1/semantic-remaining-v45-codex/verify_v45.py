from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
BASE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v44-codex"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(value: str) -> str:
    value = re.sub(r"<!--.*?-->", " ", value, flags=re.S)
    return re.sub(r"\s+", " ", value).strip()


manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
for raw_path, digest in manifest["inputs"].items():
    path = Path(raw_path) if Path(raw_path).is_absolute() else ROOT / raw_path
    assert path.is_file() and sha(path) == digest, f"input hash mismatch: {path}"
for name, digest in manifest["outputs"].items():
    assert digest != "generated-after-verifier"
    path = HERE / name
    assert path.is_file() and sha(path) == digest, f"output hash mismatch: {path}"
assert manifest["provider_calls"] == 0 and manifest["train_admitted"] is False

packets = [json.loads(line) for line in (V10 / "packets.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
selected = [packet for packet in packets if packet["batch"] in {71, 72}]
assert [packet["batch"] for packet in selected] == [71, 72]
expected_units = {unit["id"]: (body, unit) for packet in selected for body in packet["bodies"] for unit in body["units"]}
expected_bodies = {body["id"]: body for packet in selected for body in packet["bodies"]}
review = json.loads((HERE / "batches-071-072-review.json").read_text(encoding="utf-8"))
assert review["batches"] == [71, 72] and review["input_packet_sha256"] == sha(V10 / "packets.jsonl")
assert review["packet_hashes"] == {str(packet["batch"]): packet["packet_sha256"] for packet in selected}
assert len(expected_units) == len(review["units"]) == 14
assert len(expected_bodies) == len(review["bodies"]) == 12
assert review["unit_verdicts"] == {"supported": 14}
assert review["body_verdicts"] == {"complete_local": 12, "gap": 0, "excluded_locator": 0, "excluded_dependency": 0}
assert not review["train_admitted"] and not review["dataset_promotion"]
assert {row["unit_id"] for row in review["units"]} == set(expected_units)
assert {row["body_id"] for row in review["bodies"]} == set(expected_bodies)

pdf = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/tt-12-2025-bca/15-bca.signed.pdf"
source = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-source-edition-v3/documents/TT-12-2025-BCA-PART1.md"
pdf_hash = "307f993f81e3949da59812a0cbabef58f6d1c4b62caecf8362b84c65ae949ed3"
source_hash = "3a875fc7a050187535878dd861d640d3ddee9f8f641dac886470949b7553837e"
assert sha(pdf) == pdf_hash and sha(source) == source_hash
expected_pages = {
    "f87925ea15acf8c1dc2edd61": [13],
    "ff99e017be5402ca32217490": [15], "0baf7e3e309b37a0818dcc1d": [15],
    "e072e14c05944db6af29a4ee": [15], "5dfc7db11f5496f31813f517": [15],
    "f52462cdc636710ec8048d2a": [15], "83593b1be45ed38ec07106d0": [15],
    "f9ef8c44103869fd2f2fbfdc": [15], "b0b13990e230c47961da1a70": [16],
    "2fdff4a032d55a1506c7f141": [16], "6f6b0110be9c3e82a33b5513": [16],
    "63b821ce1835c835406e5665": [16],
}
source_text = source.read_text(encoding="utf-8")
unit_rows = {row["unit_id"]: row for row in review["units"]}
assert unit_rows["1250b22f6761601683e7f4e41d290d3340afda36"]["context_pdf_evidence"]["pages"] == [1]
assert "và ... hoặc ..." in unit_rows["0bffb6933d527facd94277ba1095b3112d9d6a9d"]["reason"]
assert len(unit_rows["cf3b3f86214747dc91bb0fa4bc5bb9b76acabf5d"]["dependency_evidence"]) == 1

for uid, (body, unit) in expected_units.items():
    row = unit_rows[uid]
    assert row["body_id"] == body["id"] and row["body_sha256"] == body["body_sha256"]
    assert row["fact"] == unit["fact"] and row["fact_sha256"] == hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest()
    assert row["verdict"] == "supported" and row["train_admitted"] is False and row["dataset_promotion"] is False
    direct = row["direct_evidence"]
    assert direct["source_md"] == str(source) and direct["source_file_sha256"] == source_hash
    assert direct["quotes"] and all(norm(quote) and norm(quote) in norm(source_text) for quote in direct["quotes"])
    assert direct["ledger_content_hash_kind"] == "chunk_content_hash_not_file_hash"
    suffix = body["id"].split("|sourcebody:", 1)[1]
    ev = row["official_pdf_evidence"]
    assert suffix in expected_pages and ev["source_pdf"] == str(pdf) and ev["pdf_sha256"] == pdf_hash
    assert ev["page"] == expected_pages[suffix][0] and ev["pages"] == expected_pages[suffix]
    assert "visual inspection" in ev["review_method"]
    assert all(text.split(":", 1)[1].strip() in norm(source_text)
               for text in row["heading_context_evidence"] if text.startswith("Document title:"))
    deps = row["dependency_evidence"]
    if uid == "cf3b3f86214747dc91bb0fa4bc5bb9b76acabf5d":
        assert len(deps) == 1
        dep = deps[0]
        assert dep["chunk_id"] == "TT-12-2025-BCA-PART1::dieu_21::khoan_1::diem_d::0168"
        assert dep["dependency_unit_id"] == "deaf2888c950ded3d33eba84374a0c7bef8fa636"
        assert dep["source_locator"] == "TT-12-2025-BCA::dieu_21::coverage_batch_1|sourcebody:5dfc7db11f5496f31813f517"
        assert dep["source_pdf"] == str(pdf) and dep["pdf_sha256"] == pdf_hash and dep["pdf_page"] == 15
        assert dep["source_file_sha256"] == source_hash and dep["quotes"]
        assert all(norm(quote) in norm(source_text) for quote in dep["quotes"])
    else:
        assert not deps

body_rows = {row["body_id"]: row for row in review["bodies"]}
for body_id, body in expected_bodies.items():
    row = body_rows[body_id]
    assert row["body_sha256"] == body["body_sha256"] and row["verdict"] == "complete_local"
    assert row["train_admitted"] is False

progress = json.loads((HERE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
base = json.loads((BASE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
cov, old = progress["coverage"], base["coverage"]
for key, delta in {"supported_units": 14, "reviewed_units": 14, "unreviewed_units": -14,
                   "complete_local_bodies": 12, "unreviewed_bodies": -12}.items():
    assert cov[key] == old[key] + delta, (key, cov[key], old[key] + delta)
assert cov["supported_units"] == 490 and cov["unsupported"] == 11
assert cov["reviewed_units"] == 503 and cov["unreviewed_units"] == 110
assert cov["complete_local_bodies"] == 437 and cov["gap_bodies"] == 16
assert cov["reviewed_percent_of_bounded_units"] == 82.06
assert cov["whole_corpus_denominator_verified"] is False
assert cov["train_admitted"] is False and cov["promotion"] is False
assert progress["provider_route"]["requests_in_this_review"] == 0

print(json.dumps({
    "gate": "PASS_HASH_IDS_SOURCE_QUOTES_PDF_HASH_PAGE_DEPENDENCIES_PROGRESS",
    "batches": [71, 72], "local_units": 14, "local_supported": 14,
    "local_bodies": 12, "complete_bodies": 12, "dependency_links": 1,
    "cumulative_supported": cov["supported_units"], "cumulative_unsupported": cov["unsupported"],
    "cumulative_reviewed": cov["reviewed_units"], "cumulative_unreviewed": cov["unreviewed_units"],
    "reviewed_percent": cov["reviewed_percent_of_bounded_units"],
    "train_admitted": False, "provider_calls": 0,
}, ensure_ascii=False))
