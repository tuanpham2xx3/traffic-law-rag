from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from tools.data.question_pool_admission_guard import load_source_gate

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
LEDGER_PATH = ROOT / "reports/question-pool-current-label-ledger-v2/per-question-ledger.jsonl"
ELIGIBLE_PATH = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/dataset-source-eligible138.jsonl"
V55_PATH = ROOT / "reports/question-pool-admission-audit-v55-codex/admission-audit.json"
DECISIONS_PATH = HERE / "codex-decisions-v2.jsonl"
OUT = HERE / "negative-ledger-v58-codex.jsonl"
SUMMARY = HERE / "summary-v58.json"
MANIFEST = HERE / "manifest-v58.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def jaccard(left: str, right: str) -> float:
    words = lambda value: set(re.findall(r"[^\W_]+", value.lower(), re.UNICODE))
    a, b = words(left), words(right)
    return len(a & b) / max(1, len(a | b))


def main() -> None:
    ledger_rows = read_jsonl(LEDGER_PATH)
    ledger = {row["id"]: row for row in ledger_rows}
    eligible_rows = read_jsonl(ELIGIBLE_PATH)
    eligible = {row["id"]: row for row in eligible_rows}
    decisions = read_jsonl(DECISIONS_PATH)
    v55 = json.loads(V55_PATH.read_text(encoding="utf-8"))
    gate = load_source_gate(ROOT)
    by_question: dict[str, list[dict]] = defaultdict(list)
    for decision in decisions:
        by_question[decision["question_id"]].append(decision)

    assert len(eligible) == len(ledger) == 138
    assert set(eligible) == set(ledger)
    assert len(decisions) == 96 and len(by_question) == 48
    out = []
    baseline_count = Counter()
    proposed_count = Counter()
    high_overlap_pairs = []
    for qid in sorted(eligible):
        source_row = eligible[qid]
        prior = ledger[qid]
        assert prior["fact_revision_sha256"] == source_row["fact_revision_sha256"], f"fact_revision_mismatch:{qid}"
        accepted_prior = []
        for negative in prior.get("negatives", []):
            if negative.get("label") != "negative":
                continue
            passed = True
            for chunk_id in negative.get("chunk_ids", []):
                candidate = {"id": negative["id"], "canonical_family": negative["candidate_family"], "chunk_id": chunk_id}
                try:
                    gate.require(source_row, "negative", [candidate])
                except ValueError:
                    passed = False
                    break
            if passed:
                accepted_prior.append(negative)
        fresh = sorted(by_question.get(qid, []), key=lambda d: d["candidate_id"])
        if fresh:
            assert len(fresh) == 2
            assert all(d["fact_revision_sha256"] == source_row["fact_revision_sha256"] for d in fresh)
            assert len({d["chunk_id"] for d in fresh}) == 2
            assert all(d["train_admitted"] is False and d["label"] == "negative" for d in fresh)
            overlap = jaccard(fresh[0]["candidate_passage_visible"], fresh[1]["candidate_passage_visible"])
            if overlap > 0.75:
                high_overlap_pairs.append({"question_id": qid, "jaccard": round(overlap, 4), "candidate_ids": [d["candidate_id"] for d in fresh]})
        base_n = len(accepted_prior)
        total_n = base_n + len(fresh)
        baseline_count[base_n] += 1
        proposed_count[total_n] += 1
        out.append({
            "question_id": qid,
            "row_sha256": source_row["row_sha256"],
            "fact_revision_sha256": source_row["fact_revision_sha256"],
            "canonical_family": source_row["canonical_family"],
            "historical_current_source_admitted_negative_count": base_n,
            "historical_negative_ids": [n["id"] for n in accepted_prior],
            "codex_reviewed_replacements": fresh,
            "proposed_total_source_admitted_negative_count": total_n,
            "proposed_two_negative_floor": total_n >= 2,
            "controller_admission": False,
            "train_admitted": False,
        })

    rejected = v55["rejected_candidates"]
    findings = v55["findings"]
    assert len(rejected) == findings["negative_units_rejected_by_current_train_admission_gate"] == 117
    assert sum(baseline_count.values()) == 138
    assert sum(proposed_count.values()) == 138
    assert sum(n["historical_current_source_admitted_negative_count"] for n in out) == 183
    assert sum(len(n["codex_reviewed_replacements"]) for n in out) == 96

    OUT.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in out), encoding="utf-8")
    inputs = {
        "current_label_ledger": {"path": str(LEDGER_PATH.relative_to(ROOT)), "sha256": sha(LEDGER_PATH)},
        "current_source_eligible": {"path": str(ELIGIBLE_PATH.relative_to(ROOT)), "sha256": sha(ELIGIBLE_PATH)},
        "v55_admission_audit": {"path": str(V55_PATH.relative_to(ROOT)), "sha256": sha(V55_PATH)},
        "v57_codex_decisions": {"path": str(DECISIONS_PATH.relative_to(ROOT)), "sha256": sha(DECISIONS_PATH)},
    }
    summary = {
        "status": "PASS_DERIVED_NEGATIVE_LEDGER_PENDING_CONTROLLER_AND_SPLIT_GATES",
        "question_rows": len(out),
        "historical_current_source_admitted_negative_units": 183,
        "codex_reviewed_replacement_decisions": 96,
        "proposed_source_admitted_negative_units_after_merge": 279,
        "questions_below_two_negative_floor_after_proposed_merge": sum(n for count, n in proposed_count.items() if count < 2),
        "proposed_negative_count_distribution": {str(k): proposed_count[k] for k in sorted(proposed_count)},
        "content_overlap_flags_over_0_75": high_overlap_pairs,
        "controller_admission": False,
        "train_admitted": False,
        "controller_snapshot": v55["controller_snapshot"],
        "warning": "The derived ledger preserves historical labels as historical and adds current Codex negative reviews. It is not a controller admission receipt or TRAIN dataset; split quarantine and remaining label/token gates are still open.",
    }
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "schema": "question-pool-negative-ledger-v58-codex",
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "controller_admission": False,
        "train_admitted": False,
        "inputs": inputs,
        "outputs": {OUT.name: sha(OUT), SUMMARY.name: sha(SUMMARY)},
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"rows": len(out), "new_codex_reviews": 96, "proposed_min_floor_misses": summary["questions_below_two_negative_floor_after_proposed_merge"], "high_overlap_pairs": len(high_overlap_pairs), "controller_admission": False}, ensure_ascii=True))


if __name__ == "__main__":
    main()
