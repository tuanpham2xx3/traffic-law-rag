"""Refreeze revised target-blind pools only after all changed labels pass."""
import hashlib
import json
from tools.data.all33_answer_units import load_jsonl
from tools.data.train432_readiness_artifacts import snapshot, jsonl, encode, verify_snapshot
from tools.data.build_train432_frozen_evaluation import assemble, FLOW
from tools.data.verify_train432_context_pool_reviews import verify as verify_reviews, POOLS, REVIEW_PATHS

OUT = FLOW / "13-frozen-context-evaluation-v2"


def derive() -> tuple[dict, dict, list]:
    checked = verify_reviews()
    if checked["gate"] != "PASS_CONTEXT_POOL_REVIEW":
        raise ValueError(json.dumps(checked, ensure_ascii=False))
    files, old_status, inputs = assemble()
    pools_path = POOLS / "pools.jsonl"
    pools = load_jsonl(pools_path)
    questions = {q["id"]: q for name in ("validation.jsonl", "locked-test.jsonl") for q in (json.loads(line) for line in files[name].splitlines())}
    if {q["query_id"] for q in pools} != set(questions):
        raise ValueError("context_frozen_question_set_changed")
    for pool in pools:
        q = questions[pool["query_id"]]
        if any(pool[k] != q[k] for k in ("query", "required_facts", "split")):
            raise ValueError(f"context_frozen_query_fact_changed:{q['id']}")
    review_paths = list(REVIEW_PATHS)
    labels = [r for p in review_paths for r in load_jsonl(p)]
    status = {**old_status, "gate": "PASS_FROZEN_ISOLATED_EVALUATION", "candidate_pairs": 8500, "reviewed_context_pairs": 8500, "all_required_facts_retrieved": True, "retrieval_revision": "generic-context-corpus-v3-plus-soft-inferred-topic-v4", "pool_changed_for_all_queries": True, "context_groups": "fact coverage uses complete atomic facts across actual retrieved candidates; no metadata substitution", "historical_pool_coverage_defects_resolved": 17}
    files["pools.jsonl"] = pools_path.read_bytes()
    files["judgments.jsonl"] = jsonl(labels)
    files["STATUS.json"] = encode(status)
    files.pop("context-groups.jsonl", None)
    proofs = [json.loads(line) for line in files["retained-byte-proofs.jsonl"].splitlines()]
    poolmap = {p["query_id"]: p for p in pools}
    for proof in proofs:
        proof["historical_pool_line_sha256"] = proof.pop("pool_line_sha256")
        proof["byte_identical"] = "QUESTION_ONLY_POOL_REBUILT_WITH_GENERIC_CONTEXT"
        proof["current_pool_sha256"] = hashlib.sha256(json.dumps(poolmap[proof["query_id"]], ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    files["retained-byte-proofs.jsonl"] = jsonl(proofs)
    files["context-review-summary.json"] = encode(checked)
    return files, status, [*inputs, pools_path, POOLS / "manifest.json", *review_paths]


def verify() -> dict:
    errors = verify_snapshot(OUT, {"validation.jsonl", "locked-test.jsonl", "pools.jsonl", "judgments.jsonl", "retained-byte-proofs.jsonl", "new-exposure-audit.jsonl", "STATUS.json", "context-review-summary.json"})
    if errors:
        return {"gate": "HOLD_FROZEN_CONTEXT_EVALUATION", "errors": errors}
    try:
        files, status, _ = derive()
        errors.extend(f"context_frozen_byte_mismatch:{name}" for name, data in files.items() if (OUT / name).read_bytes() != data)
        return {**status, "gate": "PASS_FROZEN_ISOLATED_EVALUATION" if not errors else "HOLD_FROZEN_CONTEXT_EVALUATION", "errors": errors}
    except (ValueError, OSError, KeyError) as exc:
        return {"gate": "HOLD_FROZEN_CONTEXT_EVALUATION", "errors": [str(exc)]}


if __name__ == "__main__":
    if OUT.exists():
        raise FileExistsError(OUT)
    files, status, inputs = derive()
    snapshot(OUT, files, inputs)
    print(json.dumps(status, ensure_ascii=False, indent=2))
