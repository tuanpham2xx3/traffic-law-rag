from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
V39 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v39-codex"
V40 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v40-codex"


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

packets_path = V10 / "packets.jsonl"
packets = [json.loads(line) for line in packets_path.read_text(encoding="utf-8").splitlines() if line.strip()]
selected = [p for p in packets if p["batch"] in {63, 64}]
assert [p["batch"] for p in selected] == [63, 64]
expected_units = {u["id"]: (b, u) for p in selected for b in p["bodies"] for u in b["units"]}
expected_bodies = {b["id"]: b for p in selected for b in p["bodies"]}
review = json.loads((HERE / "batches-063-064-review.json").read_text(encoding="utf-8"))
assert review["batches"] == [63, 64]
assert review["input_packet_sha256"] == sha(packets_path)
assert review["packet_hashes"] == {str(p["batch"]): p["packet_sha256"] for p in selected}
assert len(expected_units) == len(review["units"]) == 11
assert len(expected_bodies) == len(review["bodies"]) == 12
assert review["unit_verdicts"] == {"supported": 11}
assert review["body_verdicts"] == {"complete_local": 11, "gap": 1, "excluded_locator": 0, "excluded_dependency": 0}
assert review["train_admitted"] is False and review["dataset_promotion"] is False
assert {x["unit_id"] for x in review["units"]} == set(expected_units)
assert {x["body_id"] for x in review["bodies"]} == set(expected_bodies)

pdfs = {
    "a96813f24ffa4b915e5c9a204d3a806e1c7a09b7": (33, "5dc73f63af285c3f7ec9c707922d31d7070c50d83153121e26ab10fb85d4d8d3"),
    "486fd5f2b3be21bb6c3fe6ed47483c9e124556b2": (14, "7b89809792cc3656209b272918a2cd85f5997b3f84caf85a45868646661c9d4a"),
    "eb1c8283fbfd76df9746a7f548159f735ae70c9b": (14, "7b89809792cc3656209b272918a2cd85f5997b3f84caf85a45868646661c9d4a"),
    "d72ac273cc8f4b65b9c1c7c045be1338d4fc5a64": (14, "7b89809792cc3656209b272918a2cd85f5997b3f84caf85a45868646661c9d4a"),
    "2e9a4c401785ebb06f33d5559318497e634ab2df": (14, "7b89809792cc3656209b272918a2cd85f5997b3f84caf85a45868646661c9d4a"),
    "58c8a1fd6e25cd0f5b71d1e59196991b8b41d3bc": (14, "7b89809792cc3656209b272918a2cd85f5997b3f84caf85a45868646661c9d4a"),
    "66b186ea8876302a897036f8ff7c37cc832ef3ce": (14, "7b89809792cc3656209b272918a2cd85f5997b3f84caf85a45868646661c9d4a"),
    "5f426e8e83768fb2f10ccff9738e672076502c95": (8, "85daf36b0811c11299a0e05b28c4ba2afdd8f9216da1e8652136cf74d00b6933"),
    "2b8fff2dad3236908f31e5ca41c538d186fe5e1e": (8, "85daf36b0811c11299a0e05b28c4ba2afdd8f9216da1e8652136cf74d00b6933"),
    "b5465e53c36e96a9adee370e669b8b84f3dc7575": (8, "85daf36b0811c11299a0e05b28c4ba2afdd8f9216da1e8652136cf74d00b6933"),
    "ba94c828597d2ea8fb830eff5a225e3c1738e0bf": (8, "85daf36b0811c11299a0e05b28c4ba2afdd8f9216da1e8652136cf74d00b6933"),
}
assert set(pdfs) == set(expected_units)
for row in review["units"]:
    body, unit = expected_units[row["unit_id"]]
    assert row["body_id"] == body["id"] and row["body_sha256"] == body["body_sha256"]
    assert row["fact"] == unit["fact"]
    assert row["fact_sha256"] == hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest()
    assert row["verdict"] == "supported"
    assert row["train_admitted"] is False and row["dataset_promotion"] is False
    direct = row["direct_evidence"]
    src = Path(direct["source_md"])
    assert src.is_file()
    src_text = src.read_text(encoding="utf-8")
    assert direct["quotes"] and all(norm(q) and norm(q) in norm(src_text) for q in direct["quotes"])
    if row["unit_id"].startswith(("5f426e8e", "2b8fff2d", "b5465e53", "ba94c828")):
        # This ND-67 chapter is expressly the compulsory motor-vehicle liability insurance chapter.
        assert "Chương II\nQUY ĐỊNH VỀ BẢO HIỂM BẮT BUỘC TRÁCH NHIỆM DÂN SỰ\nCỦA CHỦ XE CƠ GIỚI" in src_text
        assert "Điều 12. Nguyên tắc bồi thường bảo hiểm" in src_text
    ev = row["official_pdf_evidence"]
    page, expected_sha = pdfs[row["unit_id"]]
    assert ev and ev["page"] == page and ev["pdf_sha256"] == expected_sha
    assert len(ev["quote"]) >= 20 and "visual check" in ev["review_method"]
    assert Path(ev["source_pdf"]).is_file() and sha(Path(ev["source_pdf"])) == expected_sha

for row in review["bodies"]:
    body = expected_bodies[row["body_id"]]
    assert row["body_sha256"] == body["body_sha256"] and row["train_admitted"] is False
    if row["body_id"] == "ND-67-2023::dieu_12::coverage_batch_1|sourcebody:13699b2f4eb9e8cdd37b75ab":
        assert body["units"] == [] and row["verdict"] == "gap"
        ev = row["official_pdf_evidence"]
        assert ev and ev["page"] == 8 and "67-cp.signed.pdf" in ev["source_pdf"]
        assert ev["pdf_sha256"] == "85daf36b0811c11299a0e05b28c4ba2afdd8f9216da1e8652136cf74d00b6933"
        assert norm(ev["quote"]) == norm(body["body"])
    else:
        assert row["verdict"] == "complete_local"

# Correct a V39 PDF provenance error without mutating V39 or changing the gap verdict.
evidence_correction_path = HERE / "evidence-corrections-v39.json"
ec = json.loads(evidence_correction_path.read_text(encoding="utf-8"))
assert ec["correction_count"] == 1 and ec["provider_calls"] == 0
item = ec["corrections"][0]
assert item["body_id"] == "ND-158-2024::dieu_44::coverage_batch_1|sourcebody:b61e05c7be144756419ea4aa"
old_review_path = V39 / "batches-000-060-review.json"
old_review = json.loads(old_review_path.read_text(encoding="utf-8"))
old = next(b for b in old_review["bodies"] if b["body_id"] == item["body_id"])
assert item["prior_review_sha256"] == sha(old_review_path)
assert old["verdict"] == item["verdict_unchanged"] == "gap"
assert old["body_sha256"] == item["body_sha256"]
assert old["official_pdf_evidence"] == item["incorrect_evidence"]
assert "nd-156-2024" in item["incorrect_evidence"]["source_pdf"]
correct = item["corrected_evidence"]
correct_pdf = Path(correct["source_pdf"])
assert correct_pdf.is_file() and sha(correct_pdf) == correct["pdf_sha256"] == "2c9a9e4dbaebf415b33980370b3c184b50d1edc4b220b7f473674527a1c47fe5"
assert correct["page"] == 59 and correct["quote"] == item["incorrect_evidence"]["quote"]
assert item["coverage_counts_changed"] is False and item["train_admitted"] is False

progress = json.loads((HERE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
cov = progress["coverage"]
expected = {
    "bounded_units": 613, "supported_units": 435, "unsupported": 10,
    "reviewed_units": 447, "unreviewed_units": 166,
    "complete_local_bodies": 391, "gap_bodies": 14,
    "excluded_bodies": 8, "excluded_dependency_bodies": 4,
    "unresolved_bodies": 1, "unreviewed_bodies": 137,
}
for key, value in expected.items():
    assert cov[key] == value, (key, cov[key], value)
assert cov["whole_corpus_denominator_verified"] is False
assert cov["train_admitted"] is False and cov["promotion"] is False
assert cov["reviewed_percent_of_bounded_units"] == 72.92
assert progress["source_evidence_metadata_corrections_v1"]["coverage_counts_changed"] is False
assert progress["provider_route"]["requests_in_this_review"] == 0

print(json.dumps({
    "gate": "PASS_HASH_IDS_SOURCE_QUOTES_PDF_HASH_PAGE_DOMAIN_EMPTY_GAP_PROVENANCE_CORRECTION_PROGRESS",
    "batches": [63, 64], "local_units": 11, "local_supported": 11,
    "local_bodies": 12, "complete_bodies": 11, "gap_bodies": 1,
    "corrected_v39_evidence_paths": 1,
    "cumulative_supported": cov["supported_units"],
    "cumulative_unsupported": cov["unsupported"],
    "cumulative_reviewed_percent": cov["reviewed_percent_of_bounded_units"],
    "train_admitted": False, "provider_calls": 0,
}, ensure_ascii=False))
