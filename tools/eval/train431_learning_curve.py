"""Controlled TRAIN431 reranker experiment. Test data is intentionally absent."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import shutil
import statistics
import time
from pathlib import Path
from typing import Any


SUBSETS = ("S150", "S300", "S431")
TOP_K = (10, 20)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def verify_bundle(bundle: Path) -> dict[str, Any]:
    bundle = bundle.resolve()
    manifest_path = bundle / "manifest.json"
    if not manifest_path.is_file():
        raise ValueError("bundle_manifest_missing")
    manifest = read_json(manifest_path)
    schema = manifest.get("schema")
    if schema not in {"train431-learning-curve-bundle-v1", "train431-learning-curve-bundle-v2"}:
        raise ValueError("bundle_schema_invalid")
    names = manifest.get("sha256")
    if not isinstance(names, dict):
        raise ValueError("bundle_hash_map_missing")
    for name, expected in names.items():
        relative = Path(name)
        path = (bundle / relative).resolve()
        if relative.is_absolute() or not path.is_relative_to(bundle) or not path.is_file():
            raise ValueError(f"bundle_unsafe_or_missing_file:{name}")
        if sha256_file(path) != expected:
            raise ValueError(f"bundle_hash_mismatch:{name}")
    actual = {
        path.relative_to(bundle).as_posix()
        for path in bundle.rglob("*")
        if path.is_file() and path != manifest_path
    }
    if actual != set(names):
        raise ValueError("bundle_unmanifested_or_missing_files")
    if any("test" in name.casefold() or "gold" in name.casefold() for name in names):
        raise ValueError("locked_evaluation_artifact_in_training_bundle")
    required = {
        "contract.json", "config.json", "validation.jsonl",
        "base-model/config.json", "base-model/model.safetensors",
        "tokenizer/tokenizer.json", "tokenizer/tokenizer_config.json",
        *(f"{subset}/train-pairs.jsonl" for subset in SUBSETS),
    }
    if not required.issubset(names):
        raise ValueError("bundle_required_files_missing")
    if schema == "train431-learning-curve-bundle-v2":
        if "validation-roles.jsonl" not in names:
            raise ValueError("role_aware_bundle_roles_missing")
        contract = read_json(bundle / "contract.json")
        if contract.get("schema") != "train431-experiment-contract-v2" or contract.get("selection_policy", {}).get("minimum_group_n") != 5:
            raise ValueError("role_aware_contract_invalid")
        role_rows = read_jsonl(bundle / "validation-roles.jsonl")
        _validate_role_rows(read_jsonl(bundle / "validation.jsonl"), role_rows)
        if contract.get("role_sidecar", {}).get("sha256") != sha256_file(bundle / "validation-roles.jsonl"):
            raise ValueError("role_aware_sidecar_hash_mismatch")
    return manifest


def read_subset(bundle: Path, subset: str) -> list[dict[str, Any]]:
    if subset not in SUBSETS:
        raise ValueError(f"unsupported_subset:{subset}")
    rows = read_jsonl(bundle / subset / "train-pairs.jsonl")
    if not rows:
        raise ValueError(f"empty_train_subset:{subset}")
    ids = [str(row.get("query_id", "")) for row in rows]
    if any(not value for value in ids):
        raise ValueError("train_query_id_missing")
    if any(row.get("split") != "train" for row in rows):
        raise ValueError("non_train_row_in_subset")
    return rows


def _dcg(gains: list[int]) -> float:
    return sum((2**gain - 1) / math.log2(index + 2) for index, gain in enumerate(gains))


def _metrics_for_query_rows(values: list[dict[str, float]]) -> dict[str, float]:
    names = ["ndcg10", "mrr10", "all_fact_coverage10", "fact_recall10", "fact_recall20", "document_mismatch10"]
    return {name: statistics.mean(item[name] for item in values) for name in names}


def _validate_role_rows(rows: list[dict[str, Any]], role_rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    query_by_id = {str(row["query_id"]): row for row in rows}
    role_by_id: dict[str, dict[str, Any]] = {}
    for role in role_rows:
        qid = str(role.get("query_id", ""))
        if not qid or qid in role_by_id:
            raise ValueError(f"duplicate_or_missing_validation_role_id:{qid}")
        row = query_by_id.get(qid)
        expected_hash = hashlib.sha256(str(row["query"]).encode("utf-8")).hexdigest() if row else None
        if row is None or role.get("split") != "validation" or role.get("process_role") != "validation_selection":
            raise ValueError(f"validation_role_split_or_id_mismatch:{qid}")
        if role.get("query_sha256") != expected_hash:
            raise ValueError(f"validation_role_query_hash_mismatch:{qid}")
        if role.get("review_status") != "INDEPENDENT_LABEL_REVIEW_PASS":
            raise ValueError(f"validation_role_not_reviewed:{qid}")
        if not isinstance(role.get("diagnostic_roles"), list) or not role["diagnostic_roles"]:
            raise ValueError(f"validation_role_diagnostic_tags_invalid:{qid}")
        role_by_id[qid] = role
    if set(role_by_id) != set(query_by_id) or len(role_rows) != len(rows):
        raise ValueError(f"validation_role_denominator_mismatch:{len(role_by_id)}:{len(query_by_id)}")
    return role_by_id


def score_validation(rows: list[dict[str, Any]], scores: dict[tuple[str, str], float],
                     role_rows: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Score a frozen 50-candidate pool per query; use query/chunk identity."""
    if not rows:
        raise ValueError("validation_empty")
    per_query: list[dict[str, Any]] = []
    group_rows: dict[str, dict[str, list[dict[str, float]]]] = {}
    role_by_id = _validate_role_rows(rows, role_rows) if role_rows is not None else None
    for row in rows:
        candidates = row.get("candidates")
        facts = row.get("required_facts")
        if not isinstance(candidates, list) or len(candidates) != 50 or not facts:
            raise ValueError(f"validation_pool_shape_invalid:{row.get('query_id')}")
        ids = [candidate.get("chunk_id") for candidate in candidates]
        if any(not item for item in ids) or len(set(ids)) != len(ids):
            raise ValueError(f"candidate_identity_invalid:{row.get('query_id')}")
        query_id = str(row["query_id"])
        if any((query_id, item) not in scores or not math.isfinite(float(scores[(query_id, item)])) for item in ids):
            raise ValueError(f"candidate_score_missing_or_invalid:{row.get('query_id')}")
        ranked = sorted(candidates, key=lambda c: (-float(scores[(query_id, c["chunk_id"])]), int(c.get("rank", 10**9)), c["chunk_id"]))
        verdict = [str(c.get("relevance_verdict", "")) for c in ranked]
        if any(value not in {"SUPPORTS_ALL", "SUPPORTS_PARTIAL", "ZERO_FACT"} for value in verdict):
            raise ValueError(f"candidate_verdict_invalid:{row.get('query_id')}")
        gains = [2 if v == "SUPPORTS_ALL" else 1 if v == "SUPPORTS_PARTIAL" else 0 for v in verdict]
        ideal = sorted((2 if c.get("relevance_verdict") == "SUPPORTS_ALL" else 1 if c.get("relevance_verdict") == "SUPPORTS_PARTIAL" else 0 for c in candidates), reverse=True)
        dcg10, idcg10 = _dcg(gains[:10]), _dcg(ideal[:10])
        all_facts = set(range(len(facts)))
        retrieved_full10: set[int] = set()
        for candidate in ranked[:10]:
            retrieved_full10.update(int(x) for x in candidate.get("fully_supported_fact_indices", []))
        all_fact_coverage = int(all_facts.issubset(retrieved_full10))
        first_all = next((i + 1 for i, value in enumerate(verdict[:10]) if value == "SUPPORTS_ALL"), None)
        has_valid_evidence = any(c.get("relevance_verdict") == "SUPPORTS_ALL" for c in candidates)
        mismatch = int(has_valid_evidence and not any(c.get("relevance_verdict") == "SUPPORTS_ALL" for c in ranked[:10]))
        full20 = set(retrieved_full10)
        for candidate in ranked[10:20]:
            full20.update(int(x) for x in candidate.get("fully_supported_fact_indices", []))
        query_metrics = {
            "query_id": row["query_id"],
            "ndcg10": dcg10 / idcg10 if idcg10 else 0.0,
            "mrr10": 1.0 / first_all if first_all else 0.0,
            "all_fact_coverage10": all_fact_coverage,
            "fact_recall10": len(all_facts.intersection(retrieved_full10)) / len(all_facts),
            "fact_recall20": len(all_facts.intersection(full20)) / len(all_facts),
            "document_mismatch10": mismatch,
            "support_all_in_top10": sum(v == "SUPPORTS_ALL" for v in verdict[:10]),
            "support_partial_in_top10": sum(v == "SUPPORTS_PARTIAL" for v in verdict[:10]),
            "zero_fact_in_top10": sum(v == "ZERO_FACT" for v in verdict[:10]),
        }
        per_query.append(query_metrics)
        topic, risk = row.get("topic"), row.get("risk_tier")
        if topic is not None or risk is not None:
            if not isinstance(topic, str) or not topic.strip() or not isinstance(risk, str) or not risk.strip():
                raise ValueError(f"incomplete_explicit_group_labels:{row.get('query_id')}")
            group_rows.setdefault("topic_risk", {}).setdefault(f"topic={topic}|risk={risk}", []).append(query_metrics)
        if role_by_id is not None:
            role = role_by_id[query_id]
            dimensions = {
                "topic": [str(role["topic"])],
                "risk": [str(role["legal_risk"])],
                "difficulty": [str(role["difficulty"])],
                "style": [str(role["style"])],
                "diagnostic_role": [str(tag) for tag in role["diagnostic_roles"]],
            }
            for dimension, tags in dimensions.items():
                for tag in tags:
                    group_rows.setdefault(dimension, {}).setdefault(tag, []).append(query_metrics)
    metric_names = ["ndcg10", "mrr10", "all_fact_coverage10", "fact_recall10", "fact_recall20", "document_mismatch10"]
    macro = {name: statistics.mean(item[name] for item in per_query) for name in metric_names}
    groups = ({dimension: {key: {"query_count": len(values), **_metrics_for_query_rows(values)}
                            for key, values in sorted(dimension_rows.items())}
               for dimension, dimension_rows in sorted(group_rows.items())} if group_rows else None)
    topic_risk_groups = groups.get("topic_risk") if groups else None
    return {"query_count": len(per_query), "pool_size": 50, "macro": macro, "per_query": per_query,
            "topic_risk_groups": topic_risk_groups,
            "role_groups": groups if role_by_id is not None else None,
            "role_group_counts": ({dimension: {key: value["query_count"] for key, value in dimension_rows.items()}
                                   for dimension, dimension_rows in groups.items()} if role_by_id is not None else None),
            "topic_risk_note": "Explicit frozen labels only; absent labels are never inferred from query text."}


def paired_bootstrap_delta(
    baseline: list[dict[str, Any]], candidate: list[dict[str, Any]], metric: str = "ndcg10",
    *, iterations: int = 5000, seed: int = 20261105,
) -> dict[str, float]:
    base = {row["query_id"]: float(row[metric]) for row in baseline}
    cand = {row["query_id"]: float(row[metric]) for row in candidate}
    if not base or base.keys() != cand.keys():
        raise ValueError("bootstrap_query_alignment_mismatch")
    ids = sorted(base)
    deltas = [cand[qid] - base[qid] for qid in ids]
    rng = random.Random(seed)
    samples = sorted(statistics.mean(deltas[rng.randrange(len(deltas))] for _ in ids) for _ in range(iterations))
    return {"mean_delta": statistics.mean(deltas), "ci95_low": samples[int(0.025 * iterations)],
            "ci95_high": samples[min(iterations - 1, int(0.975 * iterations))], "iterations": iterations,
            "seed": seed, "query_count": len(ids), "bootstrap_samples": samples}


def choose_validation_winner(baseline: dict[str, Any], candidates: list[dict[str, Any]],
                             *, minimum_group_n: int = 5, group_ndcg_drop_max: float = 0.02) -> dict[str, Any]:
    """Select on full validation and guard only predeclared, adequately sized groups."""
    role_groups = baseline.get("role_groups")
    if role_groups is not None:
        expected_dimensions = {"topic", "risk", "difficulty", "style", "diagnostic_role"}
        if set(role_groups) != expected_dimensions:
            return {"decision": "HOLD_ROLE_GROUP_DIMENSION_MISMATCH", "eligible": [],
                    "reason": "Role-aware baseline does not contain the exact declared dimensions."}
        guarded = [(dimension, label, group) for dimension, labels in role_groups.items()
                   for label, group in labels.items()
                   if group["query_count"] >= minimum_group_n and label not in {"unknown", "R0"}]
        if not guarded:
            return {"decision": "HOLD_NO_ELIGIBLE_ROLE_GROUPS", "eligible": [],
                    "reason": "No reviewed group meets the frozen minimum denominator."}
        eligible = []
        for result in candidates:
            metrics = result["metrics"]
            candidate_groups = metrics.get("role_groups")
            if candidate_groups is None or set(candidate_groups) != expected_dimensions:
                return {"decision": "HOLD_MISSING_ROLE_GROUPS", "eligible": [],
                        "reason": f"Reviewed role groups missing for {result.get('run_id')}."}
            for dimension, label, base_group in guarded:
                cand_group = candidate_groups.get(dimension, {}).get(label)
                if cand_group is None or cand_group.get("query_count") != base_group["query_count"]:
                    return {"decision": "HOLD_ROLE_GROUP_DENOMINATOR_MISMATCH", "eligible": [],
                            "reason": f"Role-group denominator changed: {dimension}={label}."}
            delta = paired_bootstrap_delta(baseline["per_query"], metrics["per_query"])
            drops = [{"dimension": dimension, "label": label,
                      "baseline_ndcg10": base_group["ndcg10"],
                      "candidate_ndcg10": candidate_groups[dimension][label]["ndcg10"]}
                     for dimension, label, base_group in guarded
                     if candidate_groups[dimension][label]["ndcg10"] < base_group["ndcg10"] - group_ndcg_drop_max]
            if (delta["ci95_low"] >= -0.01
                    and metrics["macro"]["ndcg10"] >= baseline["macro"]["ndcg10"]
                    and metrics["macro"]["all_fact_coverage10"] >= baseline["macro"]["all_fact_coverage10"] - 0.01
                    and metrics["macro"]["document_mismatch10"] <= baseline["macro"]["document_mismatch10"]
                    and not drops):
                eligible.append({"run_id": result["run_id"], "ndcg10": metrics["macro"]["ndcg10"],
                                 "delta_ci95": delta, "subset_size": result["train_query_count"], "epoch": result["epoch"]})
        if not eligible:
            return {"decision": "RETAIN_BASELINE", "eligible": [],
                    "reason": "No candidate passed full-validation and adequately sized role-group gates.",
                    "guarded_group_count": len(guarded), "minimum_group_n": minimum_group_n}
        best_score = max(x["ndcg10"] for x in eligible)
        near = [x for x in eligible if best_score - x["ndcg10"] <= 0.005]
        winner = min(near, key=lambda x: (x["subset_size"], x["epoch"]))
        return {"decision": "SELECT_VALIDATION_WINNER", "winner": winner, "eligible": eligible,
                "guarded_group_count": len(guarded), "minimum_group_n": minimum_group_n,
                "descriptive_only_groups": sorted((dimension, label, group["query_count"])
                    for dimension, labels in role_groups.items() for label, group in labels.items()
                    if group["query_count"] < minimum_group_n)}
    if not baseline.get("topic_risk_groups"):
        return {"decision": "HOLD_MISSING_TOPIC_RISK_LABELS", "eligible": [],
                "reason": "The frozen validation artifact has no topic/risk grouping labels required by the predeclared gate."}
    eligible = []
    for result in candidates:
        metrics = result["metrics"]
        if not metrics.get("topic_risk_groups") or set(metrics["topic_risk_groups"]) != set(baseline["topic_risk_groups"]):
            return {"decision": "HOLD_GROUP_LABEL_MISMATCH", "eligible": [],
                    "reason": f"Explicit topic/risk groups missing or changed for {result.get('run_id')}."}
        delta = paired_bootstrap_delta(baseline["per_query"], metrics["per_query"])
        group_drop = any(metrics["topic_risk_groups"][key]["ndcg10"] < baseline["topic_risk_groups"][key]["ndcg10"] - 0.02
                         for key in baseline["topic_risk_groups"])
        if (delta["ci95_low"] >= -0.01
                and metrics["macro"]["ndcg10"] >= baseline["macro"]["ndcg10"]
                and metrics["macro"]["all_fact_coverage10"] >= baseline["macro"]["all_fact_coverage10"] - 0.01
                and metrics["macro"]["document_mismatch10"] <= baseline["macro"]["document_mismatch10"]
                and not group_drop):
            eligible.append({"run_id": result["run_id"], "ndcg10": metrics["macro"]["ndcg10"],
                             "delta_ci95": delta, "subset_size": result["train_query_count"], "epoch": result["epoch"]})
    if not eligible:
        return {"decision": "RETAIN_BASELINE", "eligible": [], "reason": "No candidate passed the frozen validation gates."}
    best_score = max(x["ndcg10"] for x in eligible)
    near = [x for x in eligible if best_score - x["ndcg10"] <= 0.005]
    winner = min(near, key=lambda x: (x["subset_size"], x["epoch"]))
    return {"decision": "SELECT_VALIDATION_WINNER", "winner": winner, "eligible": eligible}


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"immutable_output_exists:{path}")
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def predict_validation(model: Any, tokenizer: Any, validation: list[dict[str, Any]], config: dict[str, Any], device: str) -> dict[tuple[str, str], float]:
    import torch
    model.eval()
    score_map: dict[tuple[str, str], float] = {}
    with torch.inference_mode():
        for row in validation:
            candidates = row["candidates"]
            for start in range(0, len(candidates), 16):
                batch = candidates[start:start + 16]
                encoded = tokenizer([row["query"]] * len(batch), [x["passage"] for x in batch], padding=True,
                                    truncation=True, max_length=int(config["max_length"]), return_tensors="pt").to(device)
                logits = model(**encoded).logits.reshape(-1).float().cpu().tolist()
                score_map.update({(str(row["query_id"]), item["chunk_id"]): float(score) for item, score in zip(batch, logits)})
    return score_map


def score_rows(rows: list[dict[str, Any]], score_map: dict[tuple[str, str], float]) -> list[dict[str, Any]]:
    return [{"query_id": row["query_id"], "chunk_id": candidate["chunk_id"],
             "score": score_map[(str(row["query_id"]), candidate["chunk_id"])]}
            for row in rows for candidate in row["candidates"]]


def cpu_fixture(bundle: Path, output: Path) -> dict[str, Any]:
    manifest = verify_bundle(bundle)
    rows = read_jsonl(bundle / "validation.jsonl")
    role_rows = read_jsonl(bundle / "validation-roles.jsonl") if manifest.get("schema") == "train431-learning-curve-bundle-v2" else None
    if len(rows) != 70:
        raise ValueError("validation_count_must_be_70")
    # Metric fixture has deterministic scores and executes no model optimizer.
    scores = {(str(row["query_id"]), candidate["chunk_id"]): float(candidate.get("score", 0.0))
              for row in rows for candidate in row["candidates"]}
    metrics = score_validation(rows, scores, role_rows)
    config = read_json(bundle / "config.json")
    result = {"schema": "train431-learning-curve-cpu-fixture-v1", "gate": "PASS_CPU_FIXTURE",
              "bundle_manifest_sha256": sha256_file(bundle / "manifest.json"), "validation_sha256": sha256_file(bundle / "validation.jsonl"),
              "query_count": len(rows), "candidate_count": sum(len(row["candidates"]) for row in rows),
              "fixture_metric_names": sorted(metrics["macro"]), "optimizer_steps": 0, "model_trained": False,
              "topic_risk_groups_available": bool(metrics.get("role_groups")),
              "role_group_counts": metrics.get("role_group_counts"),
              "role_sidecar_sha256": sha256_file(bundle / "validation-roles.jsonl") if role_rows is not None else None,
              "configured_seed": config["seed"],
              "bundle_test_labels_exported": manifest.get("test_labels_exported", True) is True}
    if result["bundle_test_labels_exported"]:
        raise ValueError("test_labels_must_not_be_exported")
    _write_json(output, result)
    return result


def gpu_preflight(bundle: Path, output: Path) -> dict[str, Any]:
    import importlib.metadata
    import platform
    import torch
    from tokenizers import Tokenizer
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    manifest = verify_bundle(bundle)
    config = read_json(bundle / "config.json")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA_GPU_REQUIRED_FOR_TRAINING_PREFLIGHT")
    tokenizer = AutoTokenizer.from_pretrained(bundle / "tokenizer", local_files_only=True)
    rust = Tokenizer.from_file(str(bundle / "tokenizer/tokenizer.json"))
    rust.no_truncation()
    rows = read_jsonl(bundle / "S150/train-pairs.jsonl")[:2]
    for row in rows:
        if tokenizer(row["query"], row["passage"], truncation=True, max_length=config["max_length"])["input_ids"] != rust.encode(row["query"], row["passage"]).ids:
            raise ValueError("tokenizer_id_parity_failed")
    device = "cuda"
    model = AutoModelForSequenceClassification.from_pretrained(bundle / "base-model", local_files_only=True).to(device).train()
    encoded = tokenizer([r["query"] for r in rows], [r["passage"] for r in rows], padding=True, truncation=True,
                        max_length=config["max_length"], return_tensors="pt").to(device)
    labels = torch.tensor([float(r["label"]) for r in rows], device=device)
    model.zero_grad(set_to_none=True)
    logits = model(**encoded).logits.reshape(-1).float()
    loss = torch.nn.functional.binary_cross_entropy_with_logits(logits, labels)
    loss.backward()
    finite_grads = all(parameter.grad is None or torch.isfinite(parameter.grad).all().item() for parameter in model.parameters())
    if not torch.isfinite(logits).all() or not torch.isfinite(loss) or not finite_grads:
        raise ValueError("gpu_forward_backward_nonfinite")
    torch.cuda.synchronize()
    result = {"schema": "train431-colab-gpu-preflight-v1", "gate": "PASS_COLAB_GPU_PREFLIGHT",
              "bundle_manifest_sha256": sha256_file(bundle / "manifest.json"),
              "python": platform.python_version(), "torch": importlib.metadata.version("torch"),
              "transformers": importlib.metadata.version("transformers"), "tokenizers": importlib.metadata.version("tokenizers"),
              "safetensors": importlib.metadata.version("safetensors"), "device": torch.cuda.get_device_name(0),
              "cuda_version": torch.version.cuda, "gpu_memory_bytes": torch.cuda.get_device_properties(0).total_memory,
              "tokenizer_id_parity": True, "forward_shape": list(logits.shape), "finite_bce_loss": float(loss.detach().cpu()),
              "finite_gradients": finite_grads, "optimizer_steps": 0, "model_trained": False,
              "test_labels_exported": manifest.get("test_labels_exported") is True}
    if result["test_labels_exported"]:
        raise ValueError("test_labels_must_not_be_exported")
    _write_json(output, result)
    return result


def train_all(bundle: Path, output: Path, *, device_name: str | None = None) -> dict[str, Any]:
    """Train six checkpoints from the same base; explicit command, never called by preflight."""
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    manifest = verify_bundle(bundle)
    config = read_json(bundle / "config.json")
    if output.exists():
        raise FileExistsError(f"immutable_output_exists:{output}")
    device = device_name or ("cuda" if torch.cuda.is_available() else "cpu")
    if device != "cuda":
        raise RuntimeError("TRAINING_REQUIRES_EXPLICIT_CUDA_RUNTIME")
    output.mkdir(parents=True)
    tokenizer = AutoTokenizer.from_pretrained(bundle / "tokenizer", local_files_only=True)
    validation = read_jsonl(bundle / "validation.jsonl")
    role_rows = read_jsonl(bundle / "validation-roles.jsonl") if manifest.get("schema") == "train431-learning-curve-bundle-v2" else None
    base_model_hash = manifest["sha256"]["base-model/model.safetensors"]
    run_summaries: list[dict[str, Any]] = []
    base_model = AutoModelForSequenceClassification.from_pretrained(bundle / "base-model", local_files_only=True).to(device)
    baseline_started = time.perf_counter()
    baseline_scores = predict_validation(base_model, tokenizer, validation, config, device)
    baseline_metrics = score_validation(validation, baseline_scores, role_rows)
    baseline_dir = output / "baseline"
    baseline_dir.mkdir()
    (baseline_dir / "validation-scores.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in score_rows(validation, baseline_scores)), encoding="utf-8")
    _write_json(baseline_dir / "summary.json", {"schema": "train431-learning-curve-baseline-v1", "metrics": baseline_metrics,
        "base_model_sha256": base_model_hash, "validation_sha256": sha256_file(bundle / "validation.jsonl"),
        "device": device, "elapsed_seconds": time.perf_counter() - baseline_started, "locked_test_read": False})
    del base_model
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    for subset in SUBSETS:
        train_rows = read_subset(bundle, subset)
        query_count = len({row["query_id"] for row in train_rows})
        model = AutoModelForSequenceClassification.from_pretrained(bundle / "base-model", local_files_only=True).to(device)
        seed = int(config["seed"])
        random.seed(seed)
        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        optimizer = torch.optim.AdamW(model.parameters(), lr=float(config["learning_rate"]))
        batch_size, grad_accum = 4, 2
        for epoch in range(1, int(config["epochs"]) + 1):
            started = time.perf_counter()
            model.train()
            order = list(range(len(train_rows)))
            random.Random(seed + epoch).shuffle(order)
            losses: list[float] = []
            optimizer.zero_grad(set_to_none=True)
            for start in range(0, len(order), batch_size):
                batch = [train_rows[i] for i in order[start:start + batch_size]]
                encoded = tokenizer([x["query"] for x in batch], [x["passage"] for x in batch], padding=True,
                                    truncation=True, max_length=int(config["max_length"]), return_tensors="pt").to(device)
                labels = torch.tensor([float(x["label"]) for x in batch], dtype=torch.float32, device=device)
                logits = model(**encoded).logits.reshape(-1).float()
                loss = torch.nn.functional.binary_cross_entropy_with_logits(logits, labels)
                (loss / grad_accum).backward()
                losses.append(float(loss.detach().cpu()))
                if (start // batch_size + 1) % grad_accum == 0 or start + batch_size >= len(order):
                    optimizer.step()
                    optimizer.zero_grad(set_to_none=True)
            model.eval()
            score_map = predict_validation(model, tokenizer, validation, config, device)
            metrics = score_validation(validation, score_map, role_rows)
            run_id = f"{subset}-epoch{epoch}"
            run_dir = output / run_id
            if run_dir.exists():
                raise FileExistsError(f"immutable_output_exists:{run_dir}")
            run_dir.mkdir()
            checkpoint_dir = run_dir / "checkpoint"
            model.save_pretrained(checkpoint_dir, safe_serialization=True)
            tokenizer.save_pretrained(checkpoint_dir)
            run_score_rows = score_rows(validation, score_map)
            (run_dir / "validation-scores.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in run_score_rows), encoding="utf-8")
            summary = {"schema": "train431-learning-curve-run-v1", "run_id": run_id, "subset": subset,
                       "train_query_count": query_count, "train_pair_count": len(train_rows), "epoch": epoch,
                       "seed": seed, "base_model_sha256": base_model_hash, "train_sha256": sha256_file(bundle / subset / "train-pairs.jsonl"),
                       "validation_sha256": sha256_file(bundle / "validation.jsonl"), "mean_train_loss": statistics.mean(losses),
                       "epoch_seconds": time.perf_counter() - started, "device": device,
                       "peak_cuda_memory_bytes": torch.cuda.max_memory_allocated() if device == "cuda" else None,
                       "metrics": metrics, "checkpoint_files": {p.relative_to(run_dir).as_posix(): sha256_file(p) for p in checkpoint_dir.rglob("*") if p.is_file()},
                       "optimizer_steps_this_epoch": math.ceil(math.ceil(len(train_rows) / batch_size) / grad_accum),
                       "locked_test_read": False}
            _write_json(run_dir / "summary.json", summary)
            run_summaries.append(summary)
        del model, optimizer
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    contract = read_json(bundle / "contract.json")
    return {"schema": "train431-learning-curve-runs-v1", "gate": "TRAINING_COMPLETE_VALIDATION_ONLY",
            "bundle_manifest_sha256": sha256_file(bundle / "manifest.json"),
            "validation_roles_sha256": sha256_file(bundle / "validation-roles.jsonl") if (bundle / "validation-roles.jsonl").exists() else None,
            "selection_policy": contract.get("selection_policy", {}),
            "baseline": json.loads((output / "baseline/summary.json").read_text(encoding="utf-8")),
            "runs": run_summaries,
            "locked_test_read": False, "model_promoted": False}


def select_validation(runs_dir: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(f"immutable_output_exists:{output}")
    runs = read_json(runs_dir / "runs.json")
    if runs.get("gate") != "TRAINING_COMPLETE_VALIDATION_ONLY" or runs.get("locked_test_read") is not False:
        raise ValueError("validation_run_receipt_invalid")
    baseline = runs.get("baseline", {}).get("metrics")
    candidates = [{"run_id": item["run_id"], "train_query_count": item["train_query_count"],
                   "epoch": item["epoch"], "metrics": item["metrics"]} for item in runs.get("runs", [])]
    if len(candidates) != 6:
        raise ValueError("six_checkpoint_matrix_required_for_selection")
    policy = runs.get("selection_policy", {})
    decision = choose_validation_winner(baseline or {}, candidates,
        minimum_group_n=int(policy.get("minimum_group_n", 5)),
        group_ndcg_drop_max=float(policy.get("group_ndcg_drop_max", 0.02)))
    result = {"schema": "train431-validation-selection-v2" if baseline and baseline.get("role_groups") else "train431-validation-selection-v1", **decision,
              "runs_sha256": sha256_file(runs_dir / "runs.json"),
              "validation_sha256": runs["baseline"].get("validation_sha256"),
              "validation_roles_sha256": runs.get("validation_roles_sha256"),
              "locked_test_read": False, "test_open_authorized": decision.get("decision") == "SELECT_VALIDATION_WINNER",
              "model_promoted": False}
    _write_json(output, result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--action", choices=("cpu-fixture", "gpu-preflight", "train-all", "select-validation"), required=True)
    parser.add_argument("--runs-dir", type=Path)
    args = parser.parse_args()
    if args.action == "cpu-fixture":
        result = cpu_fixture(args.bundle.resolve(), args.output.resolve())
    elif args.action == "gpu-preflight":
        result = gpu_preflight(args.bundle.resolve(), args.output.resolve())
    elif args.action == "train-all":
        result = train_all(args.bundle.resolve(), args.output.resolve())
        _write_json(args.output.resolve() / "runs.json", result)
    else:
        if args.runs_dir is None:
            parser.error("--runs-dir is required for select-validation")
        result = select_validation(args.runs_dir.resolve(), args.output.resolve())
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
