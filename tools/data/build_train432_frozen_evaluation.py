"""Refreeze 70/100 using byte-identical clean rows and 14 reviewed replacements."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl
from tools.data.build_train432_train_exposure_screen import positive_candidates
from tools.data.build_train432_negative_exposure_screen import negative_candidates
from tools.data.train432_readiness_artifacts import snapshot, encode, jsonl, verify_snapshot
from tools.data.verify_train432_eval_pool_reviews import verify as verify_labels
from tools.data.verify_train432_replacement_pools import verify as verify_new_pools, ACCEPTED
from tools.data.verify_train432_replacement_allocation import verify as verify_allocation
from tools.data.finalize_train432_replacement_pools import verify_accepted_pools

FLOW = ROOT / "reports/train432-ready-to-train-v1"
BASE = ROOT / "reports/train432-pretrain-v3"
OUT = FLOW / "05-frozen-evaluation-v1"


def norm(text: str) -> str:
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.split(r"(?m)^(?:Mục|Chương)\s+[IVX0-9]+", text)[0]
    text = re.sub(r"(?m)^\s*\d{1,3}\s*$", " ", text)
    return " ".join(text.casefold().split())


def raw_records(path: Path, key: str) -> dict[str, bytes]:
    return {json.loads(line)[key]: line for line in path.read_bytes().splitlines(keepends=True) if line.strip()}


def original_review_paths() -> list[Path]:
    paths = sorted((BASE / "06-independent-pool-reviews").glob("reviewer-*.jsonl"))
    corrected = {p.stem.split("-corrected", 1)[0]: p for p in paths if "-corrected" in p.stem}
    original = [p for p in paths if "-corrected" not in p.stem]
    return sorted({corrected.get(p.stem, p) for p in original} | {p for stem, p in corrected.items() if not any(q.stem == stem for q in original)})


def assemble() -> tuple[dict[str, bytes], dict, list[Path]]:
    if verify_allocation()["gate"] != "PASS_FROZEN_REPLACEMENT_ALLOCATION" or verify_accepted_pools():
        raise ValueError("replacement_prerequisite_failed")
    qpaths = [BASE / "05-validation-reviewed-v2/questions.jsonl", BASE / "05-test-reviewed-v2/questions.jsonl"]
    old_questions = {k: value for path in qpaths for k, value in raw_records(path, "id").items()}
    old_pool_path = BASE / "05-independent-eval-pools-v2/pools.jsonl"
    old_pools = raw_records(old_pool_path, "query_id")
    new_qpath = FLOW / "03-reviewed-replacements-v1/questions.jsonl"
    new_questions = raw_records(new_qpath, "id")
    new_pools = raw_records(ACCEPTED / "pools.jsonl", "query_id")
    allocation_path = FLOW / "02-allocation-v2/allocation.jsonl"
    allocations = load_jsonl(allocation_path)
    replacement_by_old = {a["displaces_query_id"]: a["allocation_id"] for a in allocations}
    held = set(replacement_by_old)
    if len(held) != 14 or len(old_questions) != 170 or len(old_pools) != 170:
        raise ValueError("original_or_replacement_counts_invalid")
    old_positive = BASE / "07-train-exposure-review-verification-7eab666feb39/query-dispositions.jsonl"
    old_negative = BASE / "07-train-negative-exposure-review-verification-217512688360/query-dispositions.jsonl"
    for path in (old_positive, old_negative):
        dispositions = {r["query_id"]: r for r in load_jsonl(path)}
        for qid in set(old_questions) - held:
            record = dispositions.get(qid, {})
            if not record.get("disposition", "").startswith("CLEAR_AFTER_BOUNDED_"):
                raise ValueError(f"retained_exposure_not_clear:{qid}")
    catalog = positive_candidates() + negative_candidates()
    if len(catalog) != 2390:
        raise ValueError("alltrain_catalog_count_changed")
    scope_path = FLOW / "01-source-effect-closure/replacement-scope-dispositions.jsonl"
    scopes = {r["scope_id"]: r for r in load_jsonl(scope_path)}
    exposures = []
    train_queries = {norm(r["train_query"]) for r in catalog}
    for row_bytes in new_questions.values():
        q = json.loads(row_bytes)
        scope = scopes[q["primary_scope_id"]]
        quote = scope.get("raw_source_quote_corrected_for_eval") or scope["raw_source_quote"]
        matches = [r["candidate_id"] for r in catalog if norm(quote) and norm(quote) in norm(r["passage"])]
        if matches or norm(q["query"]) in train_queries:
            raise ValueError(f"new_evaluation_exact_train_exposure:{q['id']}:{matches}")
        if scope["alias_review"]["decision"] != "PASS_NO_EXACT_OR_REQUIRED_FACT_ALIAS_IN_REVIEWED_FULL_CATALOG_SHORTLIST":
            raise ValueError(f"new_evaluation_semantic_receipt_missing:{q['id']}")
        exposures.append({"query_id": q["id"], "scope_id": q["primary_scope_id"], "scope_digest": scope["scope_digest"], "catalog_pairs_checked": len(catalog), "exact_quote_train_matches": matches, "exact_query_train_match": False, "semantic_receipt": scope["alias_review"], "disposition": "CLEAR_SOURCE_RELATIVE_BOUNDED_REVIEW", "exhaustive_semantic_certification": False})
    question_output = {"validation": [], "test": []}
    frozen_pools = []
    retained_proofs = []
    for old_id, old_line in old_questions.items():
        qid = replacement_by_old.get(old_id, old_id)
        qline = new_questions[qid] if old_id in held else old_line
        pool_line = new_pools[qid] if old_id in held else old_pools[old_id]
        q, pool = json.loads(qline), json.loads(pool_line)
        if pool["query_id"] != q["id"] or pool["query"] != q["query"] or pool["required_facts"] != q["required_facts"]:
            raise ValueError(f"question_pool_binding_failed:{qid}")
        question_output[q["split"]].append(qline)
        frozen_pools.append(pool_line)
        if old_id not in held:
            retained_proofs.append({"query_id": old_id, "question_line_sha256": hashlib.sha256(qline).hexdigest(), "pool_line_sha256": hashlib.sha256(pool_line).hexdigest(), "byte_identical": True})
    if {split: len(lines) for split, lines in question_output.items()} != {"validation": 70, "test": 100} or len(retained_proofs) != 156:
        raise ValueError("frozen_counts_invalid")
    review_paths = original_review_paths()
    old_review_groups = [load_jsonl(p) for p in review_paths]
    if not verify_labels(load_jsonl(old_pool_path), old_review_groups)["passed"]:
        raise ValueError("original8500_reviews_invalid")
    labels = [r for group in old_review_groups for r in group if r["query_id"] not in held] + load_jsonl(ACCEPTED / "judgments.jsonl")
    pools_parsed = [json.loads(line) for line in frozen_pools]
    checked = verify_labels(pools_parsed, [labels])
    if not checked["passed"] or checked["expected_pairs"] != 8500:
        raise ValueError(f"frozen_labels_invalid:{checked['errors']}")
    status = {"gate": "PASS_FROZEN_ISOLATED_EVALUATION", "validation_questions": 70, "test_questions": 100, "candidate_pairs": 8500, "retained_byte_identical_rows": 156, "replaced_exposed_rows": 14, "exposed_rows": 0, "uncertain_rows": 0, "split_frozen": True, "test_metrics_locked": True, "model_training_authorized": False, "current_law_certified": False, "exposure_certification": "full-catalog exact scans plus hash-bound finite semantic shortlist reviews; not exhaustive semantic certainty"}
    files = {"validation.jsonl": b"".join(question_output["validation"]), "locked-test.jsonl": b"".join(question_output["test"]), "pools.jsonl": b"".join(frozen_pools), "judgments.jsonl": jsonl(labels), "context-groups.jsonl": (ACCEPTED / "context-groups.jsonl").read_bytes(), "retained-byte-proofs.jsonl": jsonl(retained_proofs), "new-exposure-audit.jsonl": jsonl(exposures), "STATUS.json": encode(status)}
    inputs = [*qpaths, old_pool_path, new_qpath, allocation_path, old_positive, old_negative, scope_path, ACCEPTED / "manifest.json", ACCEPTED / "pools.jsonl", ACCEPTED / "judgments.jsonl", ACCEPTED / "context-groups.jsonl", *review_paths, BASE / "06-safe-training-data-v3/train-pairs.jsonl", ROOT / "reports/train332-colab-v2/train_pairs.jsonl"]
    return files, status, inputs


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"immutable_output_exists:{OUT}")
    files, status, inputs = assemble()
    snapshot(OUT, files, inputs)
    print(json.dumps(status, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
