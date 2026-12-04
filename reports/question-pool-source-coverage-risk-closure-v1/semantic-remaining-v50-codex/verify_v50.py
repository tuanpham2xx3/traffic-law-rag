from __future__ import annotations
import hashlib, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
BASE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v49-codex"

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
    assert (HERE / name).is_file() and sha(HERE / name) == digest, f"output hash mismatch: {name}"
assert manifest["provider_calls"] == 0 and manifest["train_admitted"] is False

packets = [json.loads(x) for x in (V10 / "packets.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
selected = [p for p in packets if p["batch"] in {81, 82}]
assert [p["batch"] for p in selected] == [81, 82]
expected_units = {u["id"]: (b, u) for p in selected for b in p["bodies"] for u in b["units"]}
expected_bodies = {b["id"]: b for p in selected for b in p["bodies"]}
review = json.loads((HERE / "batches-081-082-review.json").read_text(encoding="utf-8"))
assert review["batches"] == [81, 82] and review["input_packet_sha256"] == sha(V10 / "packets.jsonl")
assert review["packet_hashes"] == {str(p["batch"]): p["packet_sha256"] for p in selected}
assert len(expected_units) == len(review["units"]) == 14 and len(expected_bodies) == len(review["bodies"]) == 12
assert review["unit_verdicts"] == {"supported": 14}
assert review["body_verdicts"] == {"complete_local": 11, "gap": 1, "excluded_locator": 0, "excluded_dependency": 0}
assert not review["train_admitted"] and not review["dataset_promotion"]
assert {x["unit_id"] for x in review["units"]} == set(expected_units)
assert {x["body_id"] for x in review["bodies"]} == set(expected_bodies)

pages = {"7be4cde42a3e621514cca2b3": [28], "aeee3597280617a2812b2d96": [28],
"842adcd3d7366789bb752095": [37], "2e58fcfb7531e6f8dcf2b9b8": [37], "dec0e7be6fe7607bf9ba8882": [4],
"7452730824c7d7d8c21ab514": [4], "0ce98f96aacd181bec4311c2": [10], "4f1f0373f8b0738a34358168": [2,3],
"20e2dedfe69e5e47dcf48c3c": [3], "b593a564939e6b403d99d907": [3], "7a1a1cc0d1aec3a782f241aa": [3], "a7d95894711772ab8bfc8739": [6]}
rows = {x["unit_id"]: x for x in review["units"]}
dep_count = 0
for uid, (body, unit) in expected_units.items():
    row = rows[uid]
    assert row["body_id"] == body["id"] and row["body_sha256"] == body["body_sha256"]
    assert row["fact"] == unit["fact"] and row["fact_sha256"] == hashlib.sha256(unit["fact"].encode()).hexdigest()
    assert row["verdict"] == "supported" and not row["train_admitted"] and not row["dataset_promotion"]
    direct = row["direct_evidence"]
    source = Path(direct["source_md"])
    assert source.is_file() and sha(source) == direct["source_file_sha256"]
    text = source.read_text(encoding="utf-8")
    assert direct["quotes"] and all(norm(q) and norm(q) in norm(text) for q in direct["quotes"])
    assert direct["ledger_content_hash_kind"] == "chunk_content_hash_not_file_hash"
    suffix = body["id"].split("|sourcebody:",1)[1]
    ev = row["official_pdf_evidence"]
    assert ev["pages"] == pages[suffix]
    pdf = Path(ev["source_pdf"])
    assert pdf.is_file() and sha(pdf) == ev["pdf_sha256"]
    dep_count += len(row["dependency_evidence"])
    for dep in row["dependency_evidence"]:
        md, pdf = Path(dep["source_md"]), Path(dep["source_pdf"])
        assert md.is_file() and sha(md) == dep["source_file_sha256"]
        assert pdf.is_file() and sha(pdf) == dep["pdf_sha256"]
        assert dep["role"] == "cross_reference_dependency_not_added_fact"
assert dep_count == 0

body_rows = {x["body_id"]: x for x in review["bodies"]}
for bid, body in expected_bodies.items():
    row = body_rows[bid]
    assert row["body_sha256"] == body["body_sha256"] and not row["train_admitted"]
    status = row["source_pipeline_metadata"]
    if bid.startswith("TT-14-2025-BXD") or bid.startswith("TT-17-2026-BXD"):
        assert status == {"status": "unapproved_overlay_draft", "image_confirmed": "false", "train_eligible": "false"}
    elif bid.startswith("TT-155-2025-BTC"):
        assert status == {"status": "unapproved_normalized_pilot", "image_confirmed": "false", "train_eligible": "false"}
    suffix = bid.split("|sourcebody:",1)[1]
    if suffix == "dec0e7be6fe7607bf9ba8882":
        assert row["verdict"] == "gap" and not body["units"]
    else:
        assert row["verdict"] == "complete_local" and body["units"]

progress = json.loads((HERE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
base = json.loads((BASE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
cov, old = progress["coverage"], base["coverage"]
for key, delta in {"supported_units":14,"reviewed_units":14,"unreviewed_units":-14,"complete_local_bodies":11,"gap_bodies":1,"unreviewed_bodies":-12}.items():
    assert cov[key] == old[key] + delta, (key,cov[key],old[key]+delta)
assert (cov["supported_units"],cov["unsupported"],cov["reviewed_units"],cov["unreviewed_units"]) == (563,11,576,37)
assert (cov["complete_local_bodies"],cov["gap_bodies"],cov["reviewed_percent_of_bounded_units"]) == (494,19,93.96)
assert cov["whole_corpus_denominator_verified"] is False and cov["train_admitted"] is False and cov["promotion"] is False
assert progress["provider_route"]["requests_in_this_review"] == 0
print(json.dumps({"gate":"PASS_HASH_IDS_SOURCE_QUOTES_PDF_PAGE_DEPENDENCIES_PROGRESS","batches":[81,82],"units":14,"supported":14,"bodies":12,"complete":11,"gaps":1,"dependency_links":dep_count,"cumulative_reviewed":576,"pending":37,"reviewed_percent":93.96,"provider_calls":0,"train_admitted":False},ensure_ascii=False))
