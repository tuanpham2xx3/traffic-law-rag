from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
POS = HERE / "positive-reviews-v63.jsonl"
NEG = HERE / "negative-rebindings-v63.jsonl"
SECOND = HERE / "negative-second-pass-v63.jsonl"
DUP = HERE / "duplicate-dispositions-v60.jsonl"
SPLIT = HERE / "source-split-decisions-v7.jsonl"
COMPONENTS = HERE / "component-decisions-v7.json"
OUT = HERE / "candidate-admission-preflight-v64.jsonl"
SUMMARY = HERE / "summary-v64.json"
MANIFEST = HERE / "manifest-v64.json"


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def jl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def run_verifier(name: str) -> None:
    result = subprocess.run(
        [sys.executable, str(HERE / name)], cwd=ROOT, text=True,
        encoding="utf-8", capture_output=True, check=False,
    )
    if result.returncode:
        raise ValueError(f"upstream_verifier_failed:{name}:{result.stdout}\n{result.stderr}")


def main() -> None:
    for verifier in ("verify_v59.py", "verify_v61.py", "verify_v63.py"):
        run_verifier(verifier)

    positives = {r["question_id"]: r for r in jl(POS)}
    negatives = jl(NEG)
    secondary = {r["question_id"]: r for r in jl(SECOND)}
    duplicates = {r["question_id"] for r in jl(DUP)}
    split = {r["chunk_id"]: r for r in jl(SPLIT)}
    components = {r["source_group_id"]: r for r in json.loads(COMPONENTS.read_text(encoding="utf-8"))}
    if len(positives) != 15 or len(duplicates) != 4 or set(positives) & duplicates != duplicates:
        raise ValueError("v63_inventory_or_duplicate_disposition_mismatch")

    neg_by_q: dict[str, list[dict]] = {}
    for row in negatives:
        neg_by_q.setdefault(row["question_id"], []).append(row)
    records = []
    for qid, positive in sorted(positives.items()):
        if qid in duplicates:
            continue
        group = positive["source_group_id"]
        component = components.get(group)
        if component is None:
            raise ValueError(f"source_group_not_in_v59:{qid}")
        if component["new_split"] != "train" or component["train_admitted"] is not False:
            raise ValueError(f"source_group_not_candidate_train_only:{qid}")
        if component["gold_family_overlap"] or component["p1_gold_members"] or component["corrected_origin_overlap"] or component["unresolved_external_reference_witnesses"]:
            raise ValueError(f"protected_or_unresolved_source_group:{qid}")
        if positive["canonical_family"] not in component["families"]:
            raise ValueError(f"positive_family_not_in_component:{qid}")
        source = split.get(positive["positive_chunk_id"])
        if not source or source["canonical_family"] != positive["canonical_family"] or source["source_group_id"] != group:
            raise ValueError(f"positive_split_binding_mismatch:{qid}")
        if source["split"] != "train" or source["train_admitted"] is not False:
            raise ValueError(f"positive_split_is_not_proposal_only:{qid}")
        if positive["positive_semantic_verdict"] != "supported" or positive["reviewer"] != "Codex /root":
            raise ValueError(f"positive_review_provenance_mismatch:{qid}")
        if positive["required_quotes_visible"] is not True or positive["runtime_pair_tokens"] > 384:
            raise ValueError(f"positive_runtime_evidence_gate_failed:{qid}")

        qnegs = neg_by_q.get(qid, [])
        if len(qnegs) != 2:
            raise ValueError(f"negative_count_not_two:{qid}")
        visible = set()
        candidates = set()
        for neg in qnegs:
            if neg["current_fact_revision_sha256"] != positive["new_fact_revision_sha256"] or neg["label"] != "negative" or neg["support"] != "none":
                raise ValueError(f"negative_fact_or_verdict_mismatch:{qid}")
            if neg["uncertain"] is not False or neg["needs_external_context"] is not False or neg["train_admitted"] is not False:
                raise ValueError(f"negative_not_fail_closed:{qid}")
            if neg["candidate_canonical_family"] == positive["canonical_family"] or neg["candidate_source_group_id"] == group:
                raise ValueError(f"negative_source_not_independent:{qid}")
            if neg["pair_tokens"] > 384 or neg["query_complete"] is not True:
                raise ValueError(f"negative_runtime_gate_failed:{qid}")
            visible.add(neg["candidate_visible_sha256"])
            candidates.add(neg["candidate_id"])
        if len(visible) != 2 or len(candidates) != 2:
            raise ValueError(f"negative_candidates_not_distinct:{qid}")
        second = secondary.get(qid)
        if not second or second["verdict"] != "negative_none_confirmed" or second["same_model_family"] is not True or second["independent_model_family_review"] is not False:
            raise ValueError(f"second_pass_provenance_mismatch:{qid}")

        records.append({
            "question_id": qid,
            "question_row_sha256": positive["normalized_question_row_sha256"],
            "selected_raw_row_sha256": positive["selected_raw_row_sha256"],
            "fact_revision_sha256": positive["new_fact_revision_sha256"],
            "canonical_family": positive["canonical_family"],
            "source_group_id": group,
            "positive_chunk_id": positive["positive_chunk_id"],
            "positive_candidate_row_sha256": positive["positive_candidate_row_sha256"],
            "positive_candidate_text_sha256": positive["positive_candidate_text_sha256"],
            "source_document_id": positive["positive_source_document_id"],
            "source_markdown_sha256": positive["positive_source_markdown_sha256"],
            "positive_pair_tokens": positive["runtime_pair_tokens"],
            "negative_candidate_ids": sorted(candidates),
            "negative_count": 2,
            "negative_distinct_visible_passages": 2,
            "split_status": "new_train_group_proposal",
            "group_gold_overlap": [],
            "group_unresolved_reference_count": 0,
            "semantic_review": "Codex; second pass same model family",
            "source_admission_status": "preflight_pass_pending_controller_integration",
            "controller_admission": False,
            "train_admitted": False,
        })

    if len(records) != 11:
        raise ValueError("retained_proposal_count_mismatch")
    summary = {
        "schema": "question-pool-candidate-admission-preflight-v64",
        "as_of": "2026-11-01",
        "reviewer": "Codex /root; no provider calls",
        "selected_v63_rows": 15,
        "duplicate_variants_excluded": 4,
        "retained_preflight_rows": len(records),
        "source_groups": len({r["source_group_id"] for r in records}),
        "negative_pairs_verified": sum(r["negative_count"] for r in records),
        "independent_model_family_review": False,
        "existing_138_row_source_gate_modified": False,
        "controller_admission": False,
        "train_admitted": False,
        "train_ready": False,
        "status": "preflight_only; requires a new hash-pinned controller/source-group admission revision and the remaining global label/split gates",
    }
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records), encoding="utf-8")
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    inputs = [
        HERE / "manifest-v7.json", HERE / "manifest-v61.json", HERE / "manifest-v63.json",
        HERE / "summary-v7.json", HERE / "component-decisions-v7.json", SPLIT,
        HERE / "positive-reviews-v63.jsonl", HERE / "negative-rebindings-v63.jsonl",
        HERE / "negative-second-pass-v63.jsonl", HERE / "duplicate-dispositions-v60.jsonl",
        HERE / "verify_v59.py", HERE / "verify_v61.py", HERE / "verify_v63.py",
        HERE / "build_v64_candidate_admission_preflight.py", HERE / "verify_v64.py",
        ROOT / "tools/data/question_pool_admission_guard.py",
    ]
    MANIFEST.write_text(json.dumps({
        "schema": "question-pool-candidate-admission-preflight-v64-manifest",
        "inputs": {str(p.resolve()): sha(p) for p in inputs},
        "outputs": {p.name: sha(p) for p in (OUT, SUMMARY)},
        "provider_calls": 0,
        "controller_admission": False,
        "train_admitted": False,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
