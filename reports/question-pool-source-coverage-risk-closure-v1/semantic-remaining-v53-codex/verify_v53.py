from __future__ import annotations
import hashlib, json, re
from pathlib import Path
import fitz

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
PREV = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v52-codex"
PDF = HERE / "source_refs/TT-40-2025-TT-BXD-official.pdf"

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def norm(s):
    s = re.sub(r"(?m)^\s*[1-3]\s*$", " ", s)
    return re.sub(r"\s+", " ", s).strip()

m = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
for raw, digest in m["inputs"].items():
    p = Path(raw) if Path(raw).is_absolute() else ROOT / raw
    assert p.is_file() and sha(p) == digest, f"input hash mismatch: {p}"
for name, digest in m["outputs"].items(): assert sha(HERE / name) == digest, f"output hash mismatch: {name}"
assert m["provider_calls"] == 0 and not m["train_admitted"]
assert len(fitz.open(PDF)) == 3
pdf_hash = sha(PDF)
pdf = fitz.open(PDF)
page_text = {i + 1: norm(pdf[i].get_text()) for i in range(len(pdf))}
packets = [json.loads(x) for x in (V10 / "packets.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
selected = [p for p in packets if p["batch"] in {86, 87}]
expected = {u["id"]: (p["batch"], b, u) for p in selected for b in p["bodies"]
            if b["canonical_family"] == "TT-40-2025-BXD::dieu_3" for u in b["units"]}
assert len(expected) == 10
r = json.loads((HERE / "batches-086-087-review.json").read_text(encoding="utf-8"))
assert r["batches"] == [86, 87] and r["unit_count"] == r["body_count"] == 10
assert r["input_packet_sha256"] == sha(V10 / "packets.jsonl")
assert r["packet_hashes"] == {str(p["batch"]): p["packet_sha256"] for p in selected}
assert r["unit_verdicts"] == {"supported": 10} and r["body_verdicts"] == {"complete_external_primary_source": 10}
assert r["official_source"]["pdf_sha256"] == pdf_hash
rows = {x["unit_id"]: x for x in r["units"]}
assert set(rows) == set(expected)
for uid, (batch, body, unit) in expected.items():
    x = rows[uid]
    assert x["fact"] == unit["fact"] and x["fact_sha256"] == hashlib.sha256(unit["fact"].encode()).hexdigest()
    assert x["verdict"] == "supported" and not x["train_admitted"] and not x["dataset_promotion"]
    assert x["direct_evidence"]["packet_batch"] == batch
    assert x["direct_evidence"]["packet_sha256"] == next(p["packet_sha256"] for p in selected if p["batch"] == batch)
    ev = x["official_pdf_evidence"]
    assert ev["pdf_sha256"] == pdf_hash
    text = norm(" ".join(page_text[p] for p in ev["pages"]))
    assert ev["quotes"] and all(norm(q) in text for q in ev["quotes"]), uid
    assert x["direct_evidence"]["source_markdown_missing"] is True
    assert len(x["dependency_evidence"]) == (1 if uid == "ec54fd42eb863f355bb19ebab6559ae49589b2eb" else 0)
for b in r["bodies"]:
    expected_body = next(b0 for p in selected for b0 in p["bodies"] if b0["id"] == b["body_id"])
    assert b["body_sha256"] == expected_body["body_sha256"] and b["verdict"] == "complete_external_primary_source"

progress = json.loads((HERE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
base = json.loads((PREV / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
cov, old = progress["coverage"], base["coverage"]
for key, delta in {"supported_units": 10, "reviewed_units": 10, "unreviewed_units": -10, "unreviewed_bodies": -10}.items():
    assert cov[key] == old[key] + delta, key
assert (cov["supported_units"], cov["unsupported"], cov["reviewed_units"], cov["unreviewed_units"]) == (600, 11, 613, 0)
assert (cov["complete_local_bodies"], cov["external_primary_source_bodies"], cov["source_reviewed_bodies"], cov["source_reviewed_percent_of_bodies"]) == (511, 10, 521, 93.87)
assert cov["whole_corpus_denominator_verified"] is False and not cov["train_admitted"] and not cov["promotion"]
assert progress["provider_route"]["requests_in_this_review"] == 0
print(json.dumps({"gate":"PASS_HASH_PACKET_FACT_QUOTE_PAGE_PROGRESS", "reviewed_units":10, "supported_total":600, "reviewed_total":613, "pending":0, "unsupported":11, "local_bodies":511, "external_source_bodies":10, "source_reviewed_percent":93.87, "provider_calls":0, "train_admitted":False}, ensure_ascii=False))
