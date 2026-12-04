from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
V39 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v39-codex"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(value: str) -> str:
    value = re.sub(r"<!--.*?-->", " ", value, flags=re.S)
    return re.sub(r"\s+", " ", value).strip()


manifest_path = HERE / "manifest.json"
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
for name, digest in manifest["inputs"].items():
    path = Path(name) if Path(name).is_absolute() else ROOT / name
    assert path.is_file() and sha(path) == digest, f"input hash mismatch: {path}"
for name, digest in manifest["outputs"].items():
    path = HERE / name
    assert path.is_file() and sha(path) == digest, f"output hash mismatch: {path}"
assert manifest["provider_calls"] == 0 and manifest["train_admitted"] is False

packet_path = V10 / "packets.jsonl"
packets = [json.loads(line) for line in packet_path.read_text(encoding="utf-8").splitlines() if line.strip()]
selected = [p for p in packets if p["batch"] in {61, 62}]
assert [p["batch"] for p in selected] == [61, 62]
expected_units = {u["id"]: (b, u) for p in selected for b in p["bodies"] for u in b["units"]}
expected_bodies = {b["id"]: b for p in selected for b in p["bodies"]}
review = json.loads((HERE / "batches-061-062-review.json").read_text(encoding="utf-8"))
assert review["batches"] == [61, 62]
assert review["input_packet_sha256"] == sha(packet_path)
assert review["packet_hashes"] == {str(p["batch"]): p["packet_sha256"] for p in selected}
assert len(expected_units) == len(review["units"]) == 17
assert len(expected_bodies) == len(review["bodies"]) == 12
assert review["unit_verdicts"] == {"supported": 15, "unsupported": 2}
assert review["body_verdicts"] == {"complete_local": 10, "gap": 2, "excluded_locator": 0, "excluded_dependency": 0}
assert {x["unit_id"] for x in review["units"]} == set(expected_units)
assert {x["body_id"] for x in review["bodies"]} == set(expected_bodies)
assert review["train_admitted"] is False if "train_admitted" in review else True

unsupported = {"17b4a50e857e530d2c2bfa37bce72d4ebe784358", "db8d42ebc6d536ca9ae479e0097d2c9dd621558a"}
page_map = {
    "ae2cbbd1130e221cc7452d59f7644aafbdc42796": (25, None),
    "17b4a50e857e530d2c2bfa37bce72d4ebe784358": (25, None),
    "58611b8a567521bd22ea5d0a457320016223f6f5": (25, None),
    "de17eadfdd8acdfa7e30010a1c3b83802b65f0e8": (25, None),
    "0c0537eb511e826575811c4c236b21e303279fff": (28, None),
    "9fd2353f081e3d901700cc22d6d3b862024a4628": (28, None),
    "bdbf4699338240224602967b7a624444edfe6b78": (28, None),
    "a34606f8710330fe40ef68a27a0ff0c8c43c8598": (28, None),
    "21071ef49ffa5f51c50267af204efbeadd16f0f1": (28, None),
    "bb9433e36055b673ed91336586425dbff77aefe8": (28, None),
    "07eae1826f3b907188d7821922c31cf7b9078985": (28, None),
    "a20d5f556055939e9dfe21a8506ff04628ed813f": (28, [28, 29]),
    "e969ca643243e6452e2c42f39984389aac933599": (29, None),
    "a3e2c9f20f2214f4f4b948cd0a0920b44221184a": (29, None),
    "545300aff480f098b7fa81e056cac47d8ac95afc": (29, None),
    "953341ea0f9b0a19df43c1ad5fddabd25a76da18": (33, None),
    "db8d42ebc6d536ca9ae479e0097d2c9dd621558a": (33, None),
}
assert set(page_map) == set(expected_units)
for row in review["units"]:
    body, unit = expected_units[row["unit_id"]]
    assert row["body_id"] == body["id"] and row["body_sha256"] == body["body_sha256"]
    assert row["fact"] == unit["fact"]
    assert row["fact_sha256"] == hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest()
    assert row["verdict"] == ("unsupported" if row["unit_id"] in unsupported else "supported")
    assert row["train_admitted"] is False and row["dataset_promotion"] is False
    direct = row["direct_evidence"]
    source = Path(direct["source_md"])
    assert source.is_file()
    source_text = source.read_text(encoding="utf-8")
    assert direct["quotes"] and all(norm(q) and norm(q) in norm(source_text) for q in direct["quotes"])
    span = direct.get("source_span")
    if span:
        span_path = Path(span["source_md"])
        assert sha(span_path) == span["source_file_sha256"]
        excerpt = span_path.read_text(encoding="utf-8")[span["span_start"]:span["span_end"]]
        assert hashlib.sha256(excerpt.encode("utf-8")).hexdigest() == span["exact_source_span_sha256"]
    ev = row["official_pdf_evidence"]
    page, span_pages = page_map[row["unit_id"]]
    assert ev and ev["page"] == page and len(ev["quote"]) >= 20
    if span_pages:
        assert ev["pages"] == span_pages
    pdf = Path(ev["source_pdf"])
    assert pdf.is_file() and sha(pdf) == ev["pdf_sha256"] == "5dc73f63af285c3f7ec9c707922d31d7070c50d83153121e26ab10fb85d4d8d3"
    assert "visual check" in ev["review_method"]
    for dep in row["dependency_evidence"]:
        dep_source = Path(dep["source_md"])
        assert dep_source.is_file()
        dep_text = norm(dep_source.read_text(encoding="utf-8"))
        assert norm(dep["quote"]) in dep_text
        if dep.get("context_quote"):
            assert norm(dep["context_quote"]) in dep_text
    if row["unit_id"] in {"58611b8a567521bd22ea5d0a457320016223f6f5", "de17eadfdd8acdfa7e30010a1c3b83802b65f0e8"}:
        assert [d["chunk_id"] for d in row["dependency_evidence"]] == ["ND-218-2026-PART1::dieu_23::khoan_1::0165"]

for row in review["bodies"]:
    body = expected_bodies[row["body_id"]]
    assert row["body_sha256"] == body["body_sha256"] and row["train_admitted"] is False
    expected_verdict = "gap" if any(u["id"] in unsupported for u in body["units"]) else "complete_local"
    assert row["verdict"] == expected_verdict

# Validate the V39 correction overlay against the immutable prior revision.
correction_path = HERE / "adjudication-corrections-v39.json"
correction = json.loads(correction_path.read_text(encoding="utf-8"))
old_review = json.loads((V39 / "batches-000-060-review.json").read_text(encoding="utf-8"))
old_manifest = json.loads((V39 / "manifest.json").read_text(encoding="utf-8"))
assert correction["correction_count"] == 2 and correction["body_correction_count"] == 2
assert correction["train_admitted"] is False and correction["dataset_promotion"] is False
old_units = {u["unit_id"]: u for u in old_review["units"]}
old_bodies = {b["body_id"]: b for b in old_review["bodies"]}
for item in correction["corrections"]:
    previous = old_units[item["unit_id"]]
    assert item["prior_review_sha256"] == sha(V39 / "batches-000-060-review.json")
    assert old_manifest["outputs"]["batches-000-060-review.json"] == item["prior_review_sha256"]
    assert previous["verdict"] == item["prior_verdict"] == "supported"
    assert (previous["body_id"], previous["body_sha256"], previous["fact"], previous["fact_sha256"]) == (item["body_id"], item["body_sha256"], item["fact"], item["fact_sha256"])
    assert item["new_verdict"] == "unsupported" and item["train_admitted"] is False
    ev = item["official_pdf_evidence"]
    pdf = Path(ev["source_pdf"])
    assert pdf.is_file() and sha(pdf) == ev["pdf_sha256"]
    assert len(ev["quote"]) >= 20
for item in correction["body_corrections"]:
    previous = old_bodies[item["body_id"]]
    assert previous["verdict"] == item["prior_verdict"] == "complete_local"
    assert previous["body_sha256"] == item["body_sha256"]
    assert item["new_verdict"] == "gap" and item["train_admitted"] is False

progress = json.loads((HERE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
cov = progress["coverage"]
expected_coverage = {
    "bounded_units": 613, "supported_units": 424, "unsupported": 10,
    "reviewed_units": 436, "unreviewed_units": 177,
    "complete_local_bodies": 380, "gap_bodies": 13,
    "excluded_bodies": 8, "excluded_dependency_bodies": 4,
    "unresolved_bodies": 1, "unreviewed_bodies": 149,
}
for key, value in expected_coverage.items():
    assert cov[key] == value, (key, cov[key], value)
assert cov["whole_corpus_denominator_verified"] is False
assert cov["train_admitted"] is False and cov["promotion"] is False
assert cov["reviewed_percent_of_bounded_units"] == 71.13
assert progress["provider_route"]["requests_in_this_review"] == 0

print(json.dumps({
    "gate": "PASS_HASH_IDS_SOURCE_QUOTES_PDF_HASH_PAGE_SPANS_DEPENDENCIES_V39_CORRECTIONS_PROGRESS",
    "batches": [61, 62], "local_units": 17, "local_supported": 15,
    "local_unsupported": 2, "local_bodies": 12,
    "corrected_v39_units": 2, "corrected_v39_bodies": 2,
    "cumulative_supported": cov["supported_units"],
    "cumulative_unsupported": cov["unsupported"],
    "cumulative_reviewed_percent": cov["reviewed_percent_of_bounded_units"],
    "train_admitted": False, "provider_calls": 0,
}, ensure_ascii=False))
