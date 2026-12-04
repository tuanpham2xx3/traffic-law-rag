from __future__ import annotations
import hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
m = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
for raw, digest in m["inputs"].items():
    p = Path(raw)
    assert p.is_file() and sha(p) == digest, f"input hash mismatch: {p}"
for name, digest in m["outputs"].items():
    assert sha(HERE / name) == digest, f"output hash mismatch: {name}"
assert m["provider_calls"] == 0 and not m["train_admitted"]
r = json.loads((HERE / "reconciliation.json").read_text(encoding="utf-8"))
assert r["controller"] == {"gate":"CONTINUE_LABEL_TOKEN_SPLIT", "verified_final_dispositions":483,
    "pending_dispositions":178, "retained_current_train":132,
    "decisions":{"gold_reserved":404,"quarantined_scope":57,"quarantined_source":22}, "train_ready":False}
assert r["semantic_pending"] == {"count":178,"label_ledger_rows":138,"quarantined_for_split_rows":40,
    "exact_partition_verified":True,"missing_from_current_label_ledger_ids":r["semantic_pending"]["missing_from_current_label_ledger_ids"]}
assert len(r["semantic_pending"]["missing_from_current_label_ledger_ids"]) == 40
q40_path = ROOT / "reports/question-pool-supported-split-proof-v1/quarantined40.jsonl"
q40_ids = {json.loads(x)["id"] for x in q40_path.read_text(encoding="utf-8").splitlines() if x.strip()}
assert set(r["semantic_pending"]["missing_from_current_label_ledger_ids"]) == q40_ids
assert r["quarantined_40"]["wave24_exact_chunk_decisions"]["checked"] == 40
assert r["quarantined_40"]["wave24_exact_chunk_decisions"]["all_quarantine"] is True
assert r["current_label_ledger_138"]["controller_admission"] == "0/138 true"
assert r["current_label_ledger_138"]["final_label_token_split_gate"] == "0/138 true"
assert r["source_coverage_613"]["reviewed"] == 613 and r["source_coverage_613"]["pending"] == 0
assert r["source_coverage_613"]["whole_corpus_denominator_verified"] is False
assert r["train_admitted"] is False and r["provider_calls"] == 0
print(json.dumps({"gate":"PASS_CONTROLLER_LABEL_SPLIT_AND_EXACT_CHUNK_RECONCILIATION", "controller":483,
    "pending":178,"label_flagged_ready":138,"split_quarantine":40,"chunk_checks":40,
    "source_units_reviewed":613,"whole_corpus_verified":False,"train_admitted":False,"provider_calls":0},ensure_ascii=False))
