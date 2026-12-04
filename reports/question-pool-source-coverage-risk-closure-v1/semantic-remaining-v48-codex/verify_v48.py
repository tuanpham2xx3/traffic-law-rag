from __future__ import annotations
import hashlib, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
BASE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v47-codex"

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
selected = [p for p in packets if p["batch"] in {77, 78}]
assert [p["batch"] for p in selected] == [77, 78]
expected_units = {u["id"]: (b, u) for p in selected for b in p["bodies"] for u in b["units"]}
expected_bodies = {b["id"]: b for p in selected for b in p["bodies"]}
review = json.loads((HERE / "batches-077-078-review.json").read_text(encoding="utf-8"))
assert review["batches"] == [77, 78] and review["input_packet_sha256"] == sha(V10 / "packets.jsonl")
assert review["packet_hashes"] == {str(p["batch"]): p["packet_sha256"] for p in selected}
assert len(expected_units) == len(review["units"]) == 14 and len(expected_bodies) == len(review["bodies"]) == 12
assert review["unit_verdicts"] == {"supported": 14}
assert review["body_verdicts"] == {"complete_local": 10, "gap": 2, "excluded_locator": 0, "excluded_dependency": 0}
assert not review["train_admitted"] and not review["dataset_promotion"]
assert {x["unit_id"] for x in review["units"]} == set(expected_units)
assert {x["body_id"] for x in review["bodies"]} == set(expected_bodies)

pages = {"afeb180045531ad02f341b38": [9], "802ec3ecb15d451b96fdda41": [9], "91ee8f45b929aa96725dc304": [9],
"79d302d74f853657a655f9dd": [9,10], "8708b5549b8218b1b7eb9ba7": [10], "88221b8f2574688b86184820": [10],
"2e797f8ff96b0bdd8acdf3d1": [10], "1b66f53f1fba8a37cf310032": [10], "9aa6de83c21a70a40136ab36": [10],
"c1f689a42d4b0a23a59a83b6": [10], "adf8b1756b5f8aa23fa81695": [10], "b7facf52000302cffef87385": [19]}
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
assert dep_count == 15

body_rows = {x["body_id"]: x for x in review["bodies"]}
for bid, body in expected_bodies.items():
    row = body_rows[bid]
    assert row["body_sha256"] == body["body_sha256"] and not row["train_admitted"]
    suffix = bid.split("|sourcebody:",1)[1]
    if suffix in {"c1f689a42d4b0a23a59a83b6", "adf8b1756b5f8aa23fa81695"}:
        assert row["verdict"] == "gap" and not body["units"] and "cross-reference" in row["reason"]
    else:
        assert row["verdict"] == "complete_local" and body["units"]

progress = json.loads((HERE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
base = json.loads((BASE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
cov, old = progress["coverage"], base["coverage"]
for key, delta in {"supported_units":14,"reviewed_units":14,"unreviewed_units":-14,"complete_local_bodies":10,"gap_bodies":2,"unreviewed_bodies":-12}.items():
    assert cov[key] == old[key] + delta, (key,cov[key],old[key]+delta)
assert (cov["supported_units"],cov["unsupported"],cov["reviewed_units"],cov["unreviewed_units"]) == (535,11,548,65)
assert (cov["complete_local_bodies"],cov["gap_bodies"],cov["reviewed_percent_of_bounded_units"]) == (471,18,89.4)
assert cov["whole_corpus_denominator_verified"] is False and cov["train_admitted"] is False and cov["promotion"] is False
assert progress["provider_route"]["requests_in_this_review"] == 0
print(json.dumps({"gate":"PASS_HASH_IDS_SOURCE_QUOTES_PDF_PAGE_DEPENDENCIES_PROGRESS","batches":[77,78],"units":14,"supported":14,"bodies":12,"complete":10,"gaps":2,"dependency_links":dep_count,"cumulative_reviewed":548,"pending":65,"reviewed_percent":89.4,"provider_calls":0,"train_admitted":False},ensure_ascii=False))
