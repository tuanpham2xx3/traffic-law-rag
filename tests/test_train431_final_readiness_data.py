import json
from collections import Counter
from pathlib import Path

from tools.data.close_train431_scope_aliases import build as build_alias_closure
from tools.data.freeze_train431_nested_subsets_v2 import build as build_nested

ROOT = Path(__file__).resolve().parents[1]
V3 = ROOT / "reports/train432-pretrain-v3"


def test_final_train_derivative_hashes_counts_and_holds():
    stage = V3 / "06-safe-training-data-v3"
    manifest = json.loads((stage / "manifest.json").read_text(encoding="utf-8"))
    summary = json.loads((stage / "summary.json").read_text(encoding="utf-8"))
    questions = [json.loads(s) for s in (stage / "questions.jsonl").read_text(encoding="utf-8").splitlines() if s]
    pairs = [json.loads(s) for s in (stage / "train-pairs.jsonl").read_text(encoding="utf-8").splitlines() if s]
    assert manifest["passed"] is True
    assert manifest["train_admitted"] is False
    assert summary["questions"] == 431
    assert len(questions) == 431 and len(pairs) == 1349
    assert Counter(p["label"] for p in pairs) == Counter({1.0: 431, 0.0: 918})
    assert summary["quarantined_question_ids"] == ["next50-026"]
    assert "next50-026" not in {q["id"] for q in questions}
    assert summary["scope_repaired_negative_receipts"] == 8
    assert summary["runtime_mined_zero_fact_negatives"] == 11
    assert summary["explicit_train_split_rows"] == 431
    assert all(q["split"] == "train" for q in questions)


def test_scope_alias_closure_keeps_repaired_permits_distinct():
    payload = build_alias_closure()
    edges = payload["pair-adjudications.jsonl"]
    assert all(e["disposition"] != "unscoped_query_equivalence" for e in edges)
    repaired = [e for e in edges if e.get("correction_status") == "PASS_INDEPENDENT_SCOPE_REVIEW"]
    assert len(repaired) == 6
    edge = next(e for e in repaired if set(e["query_ids"]) == {"wave6-train-040", "wave6-train-049"})
    assert edge["disposition"] == "distinct_scoped_permit_applications_after_repair"
    assert edge["same_split_protection_required"] is True
    assert edge["keep_distinct_edition_or_actor_or_procedure"] is True


def test_final_nested_subsets_are_strict_and_preserve_all_training_pairs():
    stages = build_nested()
    counts = {name: len(stage["questions.jsonl"]) for name, stage in stages.items()}
    assert counts == {"S150": 150, "S300": 300, "S431": 431}
    ids = {name: {r["id"] for r in stage["questions.jsonl"]} for name, stage in stages.items()}
    assert ids["S150"] < ids["S300"] < ids["S431"]
    assert "next50-026" not in ids["S431"]
    assert len(stages["S431"]["train-pairs.jsonl"]) == 1349
    assert stages["S431"]["summary.json"]["model_training_authorized"] is False

