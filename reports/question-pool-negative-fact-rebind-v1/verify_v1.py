from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from tools.data.amendment_train_labels import fact_revision
from tools.data.question_pool_admission_guard import load_source_gate
_spec = importlib.util.spec_from_file_location("v66_builder", HERE / "build_v1.py")
assert _spec and _spec.loader
_builder = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_builder)
DECISIONS = _builder.DECISIONS
ELIGIBLE = _builder.ELIGIBLE
LABELS = _builder.LABELS
MANUAL_REASONS = _builder.MANUAL_REASONS
REBIND = _builder.REBIND
V58 = _builder.V58
read_jsonl = _builder.read_jsonl
sha_bytes = _builder.sha_bytes
sha_text = _builder.sha_text
verified_historical_negative = _builder.verified_historical_negative

OUT = HERE / "negative-ledger-v66-codex.jsonl"
PROOFS = HERE / "audit-v66.jsonl"
SUMMARY = HERE / "summary-v66.json"
MANIFEST = HERE / "manifest-v66.json"


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    for rel, expected in manifest["inputs"].items():
        path = ROOT / rel
        assert path.is_file() and sha_bytes(path.read_bytes()) == expected, f"input_hash:{rel}"
    for path in (OUT, PROOFS, SUMMARY):
        assert manifest["outputs"][path.name] == sha_bytes(path.read_bytes()), f"output_hash:{path.name}"
    assert manifest["provider_calls"] == 0
    assert manifest["controller_admission"] is False and manifest["train_admitted"] is False

    labels = {r["id"]: r for r in read_jsonl(LABELS)}
    eligible = {r["id"]: r for r in read_jsonl(ELIGIBLE)}
    rebound = {r.get("question_id") or r.get("id"): r for r in read_jsonl(REBIND)}
    prior = {r["question_id"]: r for r in read_jsonl(V58)}
    decisions = read_jsonl(DECISIONS)
    rows = read_jsonl(OUT)
    proofs = read_jsonl(PROOFS)
    assert len(rows) == len(proofs) == len(labels) == len(eligible) == 138
    assert set(labels) == set(eligible) == set(prior) == {r["question_id"] for r in rows}
    assert len(decisions) == 96
    request_index = {p.name[: -len(".request.json")]: p for p in (ROOT / "reports").rglob("*.request.json")}
    gate = load_source_gate(ROOT)
    decision_ids = {d["candidate_id"] for d in decisions}
    counts = Counter()
    manual_ids = set()
    proof_by_q = {r["question_id"]: r for r in proofs}

    for row in rows:
        qid = row["question_id"]
        label, source = labels[qid], eligible[qid]
        canonical = fact_revision(label["required_facts"])
        assert row["fact_revision_sha256"] == row["required_facts_sha256"] == canonical
        assert row["legacy_fact_revision_sha256"] == label["fact_revision_sha256"]
        assert row["query_sha256"] == sha_text(label["query"])
        structured_facts = [x.get("fact") if isinstance(x, dict) else x for x in rebound[qid].get("required_facts", [])]
        assert structured_facts == label["required_facts"]

        old_ids = prior[qid]["historical_negative_ids"]
        old_negatives = {x["id"]: x for x in label.get("negatives", []) if x.get("label") == "negative"}
        replayed = []
        for cid in old_ids:
            negative = old_negatives[cid]
            gate.require(source, "negative", [{"id": cid, "canonical_family": negative["candidate_family"], "chunk_id": chunk} for chunk in negative.get("chunk_ids", [])])
            evidence = verified_historical_negative(root=ROOT, label=label, negative=negative, request_index=request_index)
            if evidence is None:
                assert cid in MANUAL_REASONS
                manual_ids.add(cid)
                counts["manual_codex"] += 1
            else:
                replayed.append(evidence)
                counts["packet_verified"] += 1
        assert len(replayed) == len(row["verified_historical_negative_reviews"])
        assert {x["candidate_id"] for x in replayed} == {x["candidate_id"] for x in row["verified_historical_negative_reviews"]}

        codex_rows = row["codex_rejudgments_and_replacements"]
        assert row["negative_count_after_rebind"] == len(replayed) + len(codex_rows)
        assert row["candidate_count_at_least_two"] is (row["negative_count_after_rebind"] >= 2)
        assert row["controller_admission"] is False and row["train_admitted"] is False
        for item in codex_rows:
            if item.get("manual_rejudgment"):
                assert item["candidate_id"] in MANUAL_REASONS
                assert item["reviewer"] == "Codex /root"
                assert item["reviewer_note"] == MANUAL_REASONS[item["candidate_id"]]
                assert item["required_facts_sha256"] == canonical
                assert item["candidate_passage_sha256"] == sha_text(old_negatives[item["candidate_id"]]["passage"])
                assert item["support"] == "none" and item["uncertain"] is False
            else:
                assert item["candidate_id"] in decision_ids
                assert item["fact_revision_sha256"] == canonical
                assert item["legacy_fact_revision_sha256"] == row["legacy_fact_revision_sha256"]
        counts[str(row["negative_count_after_rebind"])] += 1

    assert manual_ids == set(MANUAL_REASONS)
    assert counts["packet_verified"] == 173
    assert counts["manual_codex"] == 10
    assert counts["2"] == 135 and counts["3"] == 3
    assert sum(1 for row in rows if row["candidate_count_at_least_two"]) == 138
    assert summary["historical_raw_packet_reviews_verified"] == 173
    assert summary["legacy_missing_raw_packet_reviews_rejudged_by_codex"] == 10
    assert summary["existing_codex_reviewed_replacements_rebound"] == 96
    assert summary["questions_below_two_negative_candidate_count"] == 0
    assert summary["negative_source_group_and_family_independence_audited"] is False
    assert summary["controller_admission"] is False and summary["train_admitted"] is False
    print("PASS V66: canonical fact binding, 173 retained raw reviews, 10 explicit Codex rejudgments, 96 prior Codex decisions, two-candidate count 138/138. Independent source-group/family diversity remains pending; no controller/TRAIN admission.")


if __name__ == "__main__":
    main()
