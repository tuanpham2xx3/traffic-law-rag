"""Fail-closed same-protocol baseline for an amendment reranker package."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
from pathlib import Path
from typing import Any, Callable


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def validate_contract(contract: dict[str, Any], root: Path) -> dict[str, Any]:
    issues: list[str] = []
    if contract.get("schema") != "amendment-unfinetuned-baseline-contract-v1":
        issues.append("unsupported_schema")
    if contract.get("model_role") != "unfinetuned_base":
        issues.append("model_role_not_unfinetuned_base")
    if contract.get("training_lineage") is not None:
        issues.append("unfinetuned_model_has_training_lineage")
    runtime = contract.get("runtime") or {}
    if runtime.get("pair_mode") != "query_passage" or runtime.get("max_length") != 384:
        issues.append("runtime_contract_mismatch")
    loaded: dict[str, Path] = {}
    for name in ("validation", "test", "model", "tokenizer"):
        binding = (contract.get("inputs") or {}).get(name)
        if not isinstance(binding, dict):
            issues.append(f"binding_missing:{name}")
            continue
        path = Path(binding.get("path", ""))
        path = path if path.is_absolute() else root / path
        if not path.is_file():
            issues.append(f"file_missing:{name}")
            continue
        expected = binding.get("sha256")
        if not isinstance(expected, str) or digest(path) != expected:
            issues.append(f"hash_mismatch:{name}")
            continue
        loaded[name] = path
    return {"passed": not issues, "issues": issues, "paths": loaded}


def _metrics(relevant: set[str], ranked: list[str], k: int = 10) -> dict[str, float]:
    head = ranked[:k]
    hits = [1.0 if chunk_id in relevant else 0.0 for chunk_id in head]
    found = relevant.intersection(head)
    first = next((index for index, hit in enumerate(hits, 1) if hit), None)
    dcg = sum(hit / math.log2(index + 1) for index, hit in enumerate(hits, 1))
    idcg = sum(1.0 / math.log2(index + 1) for index in range(1, min(len(relevant), k) + 1))
    return {
        "recall_at_10": len(found) / len(relevant),
        "mrr_at_10": 1.0 / first if first else 0.0,
        "ndcg_at_10": dcg / idcg if idcg else 0.0,
        "all_hit_at_10": 1.0 if found == relevant else 0.0,
    }


def evaluate_rows(
    rows: list[dict[str, Any]], score: Callable[[str, list[str]], list[float]]
) -> dict[str, Any]:
    if not rows:
        raise ValueError("empty_evaluation_split")
    results = []
    controls = []
    for row in rows:
        query = row.get("query")
        relevant = set(row.get("relevant_chunk_ids") or [])
        case_mode = row.get("case_mode", "evidence_rerank")
        candidates = row.get("candidates") or []
        ids = [candidate.get("chunk_id") for candidate in candidates]
        passages = [candidate.get("passage") for candidate in candidates]
        if not isinstance(query, str) or not query.strip():
            raise ValueError(f"invalid_query_contract:{row.get('query_id')}")
        if case_mode == "evidence_rerank" and not relevant:
            raise ValueError(f"evidence_case_missing_positive:{row.get('query_id')}")
        if case_mode == "no_evidence_control" and relevant:
            raise ValueError(f"control_has_positive:{row.get('query_id')}")
        if case_mode not in {"evidence_rerank", "no_evidence_control"}:
            raise ValueError(f"invalid_case_mode:{row.get('query_id')}")
        if len(candidates) < 10 or len(ids) != len(set(ids)) or any(not isinstance(text, str) or not text for text in passages):
            raise ValueError(f"invalid_candidate_pool:{row.get('query_id')}")
        if relevant and not relevant.issubset(set(ids)):
            raise ValueError(f"positive_missing_from_candidate_pool:{row.get('query_id')}")
        scores = score(query, passages)
        if len(scores) != len(candidates) or any(not math.isfinite(float(value)) for value in scores):
            raise ValueError(f"invalid_model_scores:{row.get('query_id')}")
        ranked_items = sorted(zip(scores, ids, candidates), key=lambda item: -float(item[0]))
        ranked = [item[1] for item in ranked_items]
        if case_mode == "no_evidence_control":
            verified_negative_scores = [
                float(score_value) for score_value, _chunk_id, candidate in ranked_items
                if candidate.get("label") == "negative" and candidate.get("verified") is True
            ]
            controls.append({
                "query_id": row.get("query_id"),
                "candidate_count": len(candidates),
                "verified_negative_count": len(verified_negative_scores),
                "max_candidate_score": max(map(float, scores)),
                "max_verified_negative_score": max(verified_negative_scores) if verified_negative_scores else None,
                "ranked_chunk_ids": ranked,
                "ranking_metrics_excluded_reason": "no_verified_positive_in_source_bound_candidate_pool",
            })
        else:
            results.append({"query_id": row.get("query_id"), "ranked_chunk_ids": ranked, **_metrics(relevant, ranked)})
    names = ("recall_at_10", "mrr_at_10", "ndcg_at_10", "all_hit_at_10")
    return {
        "rows": len(rows),
        "evidence_rows": len(results),
        "control_rows": len(controls),
        **{name: statistics.fmean(result[name] for result in results) for name in names},
        "results": results,
        "controls": controls,
        "control_ranking_metrics_excluded": len(controls),
    }


def run(contract_path: Path, output: Path, root: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(str(output))
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    checked = validate_contract(contract, root)
    if not checked["passed"]:
        raise ValueError("contract_not_ready:" + ",".join(checked["issues"]))
    from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker

    engine = OnnxCrossEncoderReranker(
        checked["paths"]["model"],
        tokenizer_dir=checked["paths"]["tokenizer"].parent,
        max_length=384,
        intra_op_threads=int((contract.get("runtime") or {}).get("threads", 2)),
    )
    validation = evaluate_rows(read_jsonl(checked["paths"]["validation"]), engine.score)
    test = evaluate_rows(read_jsonl(checked["paths"]["test"]), engine.score)
    report = {
        "schema": "amendment-unfinetuned-baseline-result-v1",
        "gate": "PASS_UNFINETUNED_BASELINE",
        "passed": True,
        "model_role": "unfinetuned_base",
        "training_lineage": None,
        "runtime": contract["runtime"],
        "validation": validation,
        "test": test,
        "inputs": contract["inputs"],
        "train_admitted": False,
    }
    output.mkdir(parents=True, exist_ok=False)
    (output / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest = {
        "contract": {str(contract_path): digest(contract_path)},
        "outputs": {"result.json": digest(output / "result.json")},
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    print(json.dumps(run(args.contract, args.output, args.root), ensure_ascii=False))


if __name__ == "__main__":
    main()
