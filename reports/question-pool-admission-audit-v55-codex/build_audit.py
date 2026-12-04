from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from tools.data.question_pool_admission_guard import load_source_gate

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / "reports/question-pool-current-label-ledger-v2/per-question-ledger.jsonl"
ELIGIBLE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/dataset-source-eligible138.jsonl"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build():
    gate = load_source_gate(ROOT)
    ledger = read_jsonl(LEDGER)
    eligible = {row["id"]: row for row in read_jsonl(ELIGIBLE)}
    question_counts = Counter()
    rejected = []
    total = 0
    valid_total = 0
    for row in ledger:
        usable = 0
        for negative in row.get("negatives", []):
            total += 1
            all_admitted = True
            failures = []
            for chunk_id in negative.get("chunk_ids", []):
                candidate = {"id": negative["id"], "canonical_family": negative["candidate_family"], "chunk_id": chunk_id}
                try:
                    gate.require(eligible[row["id"]], "negative", [candidate])
                except ValueError as exc:
                    all_admitted = False
                    failures.append(str(exc))
                    rejected.append({"question_id": row["id"], "negative_id": negative["id"],
                                     "candidate_family": negative["candidate_family"], "chunk_id": chunk_id,
                                     "reason": str(exc)})
            if all_admitted and negative.get("label") == "negative":
                usable += 1
                valid_total += 1
        question_counts[usable] += 1
    detail = {
        "schema": "question-pool-admission-audit-v55-codex",
        "as_of": "2026-11-01",
        "reviewer": "Codex /root (deterministic source-admission audit; no provider calls)",
        "provider_calls": 0,
        "inputs": {
            "label_ledger": {"path": str(LEDGER.relative_to(ROOT)), "sha256": sha(LEDGER), "rows": len(ledger)},
            "eligible_source_inventory": {"path": str(ELIGIBLE.relative_to(ROOT)), "sha256": sha(ELIGIBLE), "rows": len(eligible)},
            "guard_module": {"path": "tools/data/question_pool_admission_guard.py", "sha256": sha(ROOT / "tools/data/question_pool_admission_guard.py")},
        },
        "findings": {
            "ledger_questions": len(ledger),
            "historical_negative_units": total,
            "negative_units_backed_by_actually_admitted_train_chunk": valid_total,
            "negative_units_rejected_by_current_train_admission_gate": total - valid_total,
            "questions_by_admitted_negative_count": {str(k): question_counts[k] for k in sorted(question_counts)},
            "questions_meeting_two_negative_floor_by_current_source_gate": sum(v for k, v in question_counts.items() if k >= 2),
            "questions_below_two_negative_floor": sum(v for k, v in question_counts.items() if k < 2),
            "distinct_questions_affected": len({item["question_id"] for item in rejected}),
            "distinct_rejected_chunk_ids": len({item["chunk_id"] for item in rejected}),
            "explanation": "Historical labels counted a negative when its candidate had split=train, even if train_admitted=false. The stricter gate requires an exact candidate chunk with train_admitted=true. This audit measures source eligibility only; it does not rejudge semantic negative labels or admit any question to TRAIN.",
        },
        "controller_snapshot": {
            "gate": "CONTINUE_LABEL_TOKEN_SPLIT",
            "questions": 661,
            "verified_final_dispositions": 483,
            "pending_dispositions": 178,
            "retained_current_train": 132,
            "train_ready": False,
        },
        "rejected_candidates": rejected,
        "next_action": "Create a new immutable label/split revision. Re-mine replacement negatives only from chunks whose exact current admission decision has train_admitted=true, rejudge each replacement with Codex, then rerun pair384/token visibility and protected-family gates. Keep the 40 quarantined rows blocked until component/Gold closure is verified.",
    }
    (HERE / "admission-audit.json").write_text(json.dumps(detail, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "schema": "question-pool-admission-audit-v55-manifest",
        "inputs": detail["inputs"],
        "outputs": {"admission-audit.json": sha(HERE / "admission-audit.json")},
        "provider_calls": 0,
    }
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return detail


if __name__ == "__main__":
    result = build()
    print(json.dumps(result["findings"], ensure_ascii=False, indent=2))
