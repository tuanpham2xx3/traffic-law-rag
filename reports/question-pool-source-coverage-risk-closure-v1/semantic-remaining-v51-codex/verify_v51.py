from __future__ import annotations
import hashlib, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
BASE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v50-codex"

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
selected = [p for p in packets if p["batch"] in {83, 84}]
assert [p["batch"] for p in selected] == [83, 84]
expected_units = {u["id"]: (b, u) for p in selected for b in p["bodies"] for u in b["units"]}
expected_bodies = {b["id"]: b for p in selected for b in p["bodies"]}
review = json.loads((HERE / "batches-083-084-review.json").read_text(encoding="utf-8"))
assert review["batches"] == [83, 84] and review["input_packet_sha256"] == sha(V10 / "packets.jsonl")
assert review["packet_hashes"] == {str(p["batch"]): p["packet_sha256"] for p in selected}
assert len(expected_units) == len(review["units"]) == 16 and len(expected_bodies) == len(review["bodies"]) == 12
assert review["unit_verdicts"] == {"supported": 16}
assert review["body_verdicts"] == {"complete_local": 10, "gap": 0, "excluded_locator": 1, "excluded_dependency": 1}
assert not review["train_admitted"] and not review["dataset_promotion"]
assert {x["unit_id"] for x in review["units"]} == set(expected_units)
assert {x["body_id"] for x in review["bodies"]} == set(expected_bodies)

pages = {"f92ed568ad422830c6412968": [6], "b6a410403edab2401d224361": [6],
"dabfa850a8e3cca9ce657ad7": [2], "3ba030c29f3c2ec36f34051d": [2], "6b8f747274a64ebfa1e2a9a9": [2],
"29de113f01cdd53702ac04a2": [2], "d92e3ffad1268d16fd6e4f95": [3], "58aceb5d793cdd888a42e22a": [3],
"90428b2be0c2ce4760f8ae0e": [3], "1fc9c07af3fd5fa9af949072": [3], "c1ce56d6f843ce5cb44a321c": [3], "af6ba2b159655b39a92dbdc3": [3]}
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
    if bid.startswith("TT-14-2025-BXD") or bid.startswith("TT-17-2026-BXD") or bid.startswith("TT-19-2026-BXD"):
        assert status == {"status": "unapproved_overlay_draft", "image_confirmed": "false", "train_eligible": "false"}
    elif bid.startswith("TT-155-2025-BTC"):
        assert status == {"status": "unapproved_normalized_pilot", "image_confirmed": "false", "train_eligible": "false"}
    suffix = bid.split("|sourcebody:",1)[1]
    if suffix == "6b8f747274a64ebfa1e2a9a9":
        assert row["verdict"] == "excluded_locator" and not body["units"]
    elif suffix == "1fc9c07af3fd5fa9af949072":
        assert row["verdict"] == "excluded_dependency" and not body["units"]
        assert len(row["dependency_evidence"]) == 3
        assert {d["chunk_id"] for d in row["dependency_evidence"]} == {
            "TT-19-2026-BXD-PART1::dieu_6::khoan_1::diem_a::0008",
            "TT-19-2026-BXD-PART1::dieu_6::khoan_1::diem_c::0010",
            "TT-19-2026-BXD-PART1::dieu_6::khoan_1::diem_d::0011",
        }
    else:
        assert row["verdict"] == "complete_local" and body["units"]
    for dep in row.get("dependency_evidence", []):
        md, pdf = Path(dep["source_md"]), Path(dep["source_pdf"])
        assert md.is_file() and sha(md) == dep["source_file_sha256"]
        assert pdf.is_file() and sha(pdf) == dep["pdf_sha256"]

progress = json.loads((HERE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
base = json.loads((BASE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
cov, old = progress["coverage"], base["coverage"]
for key, delta in {"supported_units":16,"reviewed_units":16,"unreviewed_units":-16,"complete_local_bodies":10,"gap_bodies":0,"unreviewed_bodies":-12,"excluded_bodies":2,"excluded_dependency_bodies":1}.items():
    assert cov[key] == old[key] + delta, (key,cov[key],old[key]+delta)
assert (cov["supported_units"],cov["unsupported"],cov["reviewed_units"],cov["unreviewed_units"]) == (579,11,592,21)
assert (cov["complete_local_bodies"],cov["gap_bodies"],cov["reviewed_percent_of_bounded_units"]) == (504,19,96.57)
assert cov["whole_corpus_denominator_verified"] is False and cov["train_admitted"] is False and cov["promotion"] is False
assert progress["provider_route"]["requests_in_this_review"] == 0
print(json.dumps({"gate":"PASS_HASH_IDS_SOURCE_QUOTES_PDF_PAGE_DEPENDENCIES_PROGRESS","batches":[83,84],"units":16,"supported":16,"bodies":12,"complete":10,"gaps":0,"dependency_links":3,"cumulative_reviewed":592,"pending":21,"reviewed_percent":96.57,"provider_calls":0,"train_admitted":False},ensure_ascii=False))
