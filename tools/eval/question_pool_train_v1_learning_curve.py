"""Train the locked 25/50/75/100% curves on a fixed validation candidate pool.

This stage reads TRAIN and validation only. It never opens a Gold/test artifact.
It intentionally writes metrics, not model weights; the selected candidate is
retrained and packaged in Task 6 after the curve identifies a viable slice.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import statistics
import time
from pathlib import Path
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET = ROOT / "reports/question-pool-train-v1-dataset-v1"
DEFAULT_BASELINE = ROOT / "reports/question-pool-train-v1-baseline-v1"
DEFAULT_CORPUS = Path(r"C:\PROJECT\GP-corpus-clean-v2\data\laws\workspace_v2\build\base\corpus_v1_chunks.jsonl")
DEFAULT_MODEL = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\model-int8.onnx")
DEFAULT_OUTPUT = ROOT / "reports/question-pool-train-v1-learning-curve-v1"
DEFAULT_BASE_MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
FRACTIONS = (0.25, 0.50, 0.75, 1.0)
SEED = 20261101
MAX_LENGTH = 384
EPOCHS = 2
LEARNING_RATE = 1e-5
TRAIN_BATCH_SIZE = 2
GRADIENT_ACCUMULATION = 2
VALIDATION_CANDIDATE_K = 20
TOP_K = 10


class LearningCurveGateError(ValueError):
    """A training or evaluation input violated its pinned contract."""


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")
    tmp.replace(path)


def validate_eval_role(role: str) -> str:
    normalized = role.strip().lower()
    if normalized == "test":
        raise LearningCurveGateError("test_set_must_remain_sealed")
    if normalized != "validation":
        raise LearningCurveGateError(f"unsupported_eval_role:{normalized}")
    return normalized


def build_nested_query_slices(
    train_rows: list[dict[str, Any]],
    *,
    fractions: tuple[float, ...] = FRACTIONS,
    seed: str = str(SEED),
) -> dict[str, dict[str, Any]]:
    """Build deterministic nested query-level subsets, never splitting pairs."""
    if not train_rows:
        raise LearningCurveGateError("train_rows_empty")
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in train_rows:
        qid = str(row.get("question_id") or "").strip()
        label = row.get("label")
        if not qid:
            raise LearningCurveGateError("train_question_id_missing")
        if label not in {"positive", "negative"}:
            raise LearningCurveGateError("train_label_invalid")
        groups.setdefault(qid, []).append(row)
    for qid, rows in groups.items():
        labels = [row["label"] for row in rows]
        if len(rows) != 3 or labels.count("positive") != 1 or labels.count("negative") != 2:
            raise LearningCurveGateError(f"query_group_pair_contract:{qid}")
        if len({row.get("query") for row in rows}) != 1:
            raise LearningCurveGateError(f"query_text_mismatch:{qid}")
        if len({row.get("chunk_id") for row in rows}) != 3:
            raise LearningCurveGateError(f"query_pair_chunk_duplicate:{qid}")
    if tuple(sorted(set(fractions))) != tuple(sorted(fractions)) or any(not 0 < f <= 1 for f in fractions):
        raise LearningCurveGateError("slice_fraction_invalid")
    ordered = sorted(groups, key=lambda qid: hashlib.sha256(f"{seed}:{qid}".encode()).hexdigest())
    output: dict[str, dict[str, Any]] = {}
    previous: set[str] = set()
    for fraction in sorted(fractions):
        count = max(1, math.ceil(len(ordered) * fraction))
        selected = ordered[:count]
        chosen = set(selected)
        if not previous.issubset(chosen):
            raise LearningCurveGateError("slice_not_nested")
        previous = chosen
        rows = [
            row
            for qid in selected
            for row in sorted(groups[qid], key=lambda item: (0 if item["label"] == "positive" else 1, str(item.get("chunk_id") or "")))
        ]
        pct = int(round(fraction * 100))
        output[f"{pct:03d}"] = {"fraction": fraction, "question_ids": selected, "rows": rows}
    return output


def build_fixed_validation_cases(
    validation_rows: list[dict[str, Any]],
    baseline_rows: list[dict[str, Any]],
    chunks_by_id: dict[str, dict[str, Any]],
    *,
    candidate_k: int = VALIDATION_CANDIDATE_K,
) -> list[dict[str, Any]]:
    """Bind exact validation cases to the previously frozen BM25 candidate pool."""
    if candidate_k < 1:
        raise LearningCurveGateError("candidate_k_invalid")
    validation_by_id = {str(row.get("case_id")): row for row in validation_rows}
    baseline_by_id = {str(row.get("case_id")): row for row in baseline_rows}
    if not validation_by_id or len(validation_by_id) != len(validation_rows) or validation_by_id.keys() != baseline_by_id.keys():
        raise LearningCurveGateError("frozen_validation_mismatch")
    cases: list[dict[str, Any]] = []
    for case_id in sorted(validation_by_id):
        val = validation_by_id[case_id]
        base = baseline_by_id[case_id]
        if val.get("query") != base.get("query") or sorted(val.get("relevant_chunk_ids") or []) != sorted(base.get("relevant_chunk_ids") or []):
            raise LearningCurveGateError(f"frozen_validation_mismatch:{case_id}")
        ids = list(base.get("candidate_pool_ids") or [])[:candidate_k]
        if len(ids) < candidate_k or len(ids) != len(set(ids)):
            raise LearningCurveGateError(f"frozen_candidate_pool_invalid:{case_id}")
        candidates = []
        for chunk_id in ids:
            chunk = chunks_by_id.get(chunk_id)
            if chunk is None:
                raise LearningCurveGateError(f"frozen_candidate_missing:{case_id}:{chunk_id}")
            text = str(chunk.get("text") or chunk.get("content") or chunk.get("enriched_text_lite") or "").strip()
            heading = str(chunk.get("heading_text") or "").strip()
            passage = "\n".join(part for part in (heading, text) if part)
            if not passage:
                raise LearningCurveGateError(f"frozen_candidate_text_empty:{case_id}:{chunk_id}")
            candidates.append({"chunk_id": chunk_id, "passage": passage, "source_rank": len(candidates) + 1})
        candidates_by_id = {row["chunk_id"] for row in candidates}
        relevant = sorted(set(val.get("relevant_chunk_ids") or []))
        if not relevant or not set(relevant).issubset(set(base.get("candidate_pool_ids") or [])):
            raise LearningCurveGateError(f"validation_relevance_not_in_pool:{case_id}")
        cases.append({"case_id": case_id, "query": val["query"], "relevant_chunk_ids": relevant, "candidates": candidates,
                      "candidate_recall_at_20": bool(candidates_by_id & set(relevant))})
    return cases


def ranking_metrics(rows: list[dict[str, Any]], *, k: int = TOP_K) -> dict[str, Any]:
    if not rows or k < 1:
        raise LearningCurveGateError("ranking_metric_input_invalid")
    hits = 0
    mrr = 0.0
    ndcg = 0.0
    for row in rows:
        ids = list(row["candidate_ids"])
        scores = list(row["scores"])
        if len(ids) != len(scores) or len(ids) != len(set(ids)):
            raise LearningCurveGateError("ranking_score_identity_mismatch")
        order = sorted(range(len(scores)), key=lambda i: (-float(scores[i]), i))[:k]
        ranked = [ids[i] for i in order]
        relevant = set(row["relevant_chunk_ids"])
        ranks = [index + 1 for index, chunk_id in enumerate(ranked) if chunk_id in relevant]
        if ranks:
            hits += 1
            mrr += 1 / ranks[0]
        dcg = sum(1 / math.log2(rank + 1) for rank in ranks)
        ideal = sum(1 / math.log2(index + 2) for index in range(min(len(relevant), k)))
        ndcg += dcg / ideal if ideal else 0
    denominator = len(rows)
    return {"hits": hits, "denominator": denominator, "recall": hits / denominator, "mrr": mrr / denominator,
            "ndcg": ndcg / denominator, "retrieval_misses": denominator - hits}


def per_query_ranks(rows: list[dict[str, Any]], *, k: int = TOP_K) -> list[dict[str, Any]]:
    output = []
    for row in rows:
        ids, scores = row["candidate_ids"], row["scores"]
        order = sorted(range(len(scores)), key=lambda i: (-float(scores[i]), i))
        ranked = [ids[i] for i in order]
        relevant = set(row["relevant_chunk_ids"])
        rank = next((i + 1 for i, chunk_id in enumerate(ranked[:k]) if chunk_id in relevant), None)
        output.append({"case_id": row["case_id"], "first_relevant_rank": rank, "hit_at_10": rank is not None,
                       "top10_ids": ranked[:k], "candidate_recall_at_20": row.get("candidate_recall_at_20", False)})
    return output


def make_per_query_result_rows(
    slice_key: str,
    epoch: int,
    raw_scores: list[dict[str, Any]],
    candidate_ranks: list[dict[str, Any]],
    baseline_ranks: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    raw_by_id = {row["case_id"]: row for row in raw_scores}
    cand_by_id = {row["case_id"]: row for row in candidate_ranks}
    base_by_id = {row["case_id"]: row for row in baseline_ranks}
    if not raw_by_id or raw_by_id.keys() != cand_by_id.keys() or raw_by_id.keys() != base_by_id.keys():
        raise LearningCurveGateError("per_query_result_case_set_mismatch")
    output = []
    for case_id in sorted(raw_by_id):
        raw, candidate, baseline = raw_by_id[case_id], cand_by_id[case_id], base_by_id[case_id]
        candidate_rank = candidate["first_relevant_rank"]
        baseline_rank = baseline["first_relevant_rank"]
        retrieval_rank = next((index + 1 for index, chunk_id in enumerate(raw["candidate_ids"])
                               if chunk_id in set(raw["relevant_chunk_ids"])), None)
        output.append({
            "slice": slice_key,
            "epoch": epoch,
            "case_id": case_id,
            "candidate_ids": raw["candidate_ids"],
            "scores": raw["scores"],
            "relevant_chunk_ids": raw["relevant_chunk_ids"],
            "candidate_retrieval_first_relevant_rank": retrieval_rank,
            "candidate_first_relevant_rank": candidate_rank,
            "baseline_first_relevant_rank": baseline_rank,
            "rank_delta_candidate_minus_baseline": (candidate_rank - baseline_rank) if candidate_rank is not None and baseline_rank is not None else None,
            "candidate_hit_at_10": candidate["hit_at_10"],
            "baseline_hit_at_10": baseline["hit_at_10"],
            "top10_ids": candidate["top10_ids"],
            "baseline_top10_ids": baseline["top10_ids"],
        })
    return output


def accumulation_divisor(batch_index: int, batch_count: int, accumulation_steps: int) -> int:
    if batch_index < 1 or batch_index > batch_count or accumulation_steps < 1:
        raise LearningCurveGateError("gradient_accumulation_index_invalid")
    remainder = batch_count % accumulation_steps
    final_group_start = batch_count - (remainder or accumulation_steps) + 1
    return remainder if remainder and batch_index >= final_group_start else accumulation_steps


def passes_selection_gates(candidate: dict[str, Any], baseline: dict[str, Any], *, minimum_ndcg: float) -> dict[str, Any]:
    base_by_id = {row["case_id"]: row for row in baseline["per_query"]}
    cand_by_id = {row["case_id"]: row for row in candidate["per_query"]}
    if base_by_id.keys() != cand_by_id.keys():
        raise LearningCurveGateError("selection_case_set_mismatch")
    regressions = [case_id for case_id in base_by_id
                   if base_by_id[case_id]["hit_at_10"] and not cand_by_id[case_id]["hit_at_10"]]
    recall20 = candidate["candidate_recall_at_20"]
    baseline_recall20 = baseline["candidate_recall_at_20"]
    checks = {
        "minimum_validation_ndcg": candidate["metrics"]["ndcg"] >= minimum_ndcg,
        "no_per_case_top10_regression": not regressions,
        "candidate_recall_at_20_preserved": recall20 == baseline_recall20,
        "reranked_recall_at_10_preserved": candidate["metrics"]["recall"] >= baseline["metrics"]["recall"],
        "zero_fallbacks": candidate.get("fallback_count", 0) == 0,
    }
    return {"passes": all(checks.values()), "checks": checks, "regressed_case_ids": regressions,
            "minimum_validation_ndcg": minimum_ndcg}


def _candidate_rows_for_metrics(cases: list[dict[str, Any]], score: Callable[[str, list[str]], list[float]]) -> list[dict[str, Any]]:
    output = []
    for case in cases:
        texts = [candidate["passage"] for candidate in case["candidates"]]
        scores = score(case["query"], texts)
        if len(scores) != len(texts):
            raise LearningCurveGateError("scorer_result_length_mismatch")
        output.append({"case_id": case["case_id"], "candidate_ids": [c["chunk_id"] for c in case["candidates"]],
                       "relevant_chunk_ids": case["relevant_chunk_ids"], "scores": [float(x) for x in scores],
                       "candidate_recall_at_20": case["candidate_recall_at_20"]})
    return output


def _seed_everything(torch: Any, seed: int) -> None:
    random.seed(seed)
    try:
        import numpy as np
        np.random.seed(seed)
    except ImportError:
        pass
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def _base_model_path(model_id: str) -> Path:
    from huggingface_hub import snapshot_download
    try:
        return Path(snapshot_download(repo_id=model_id, local_files_only=True))
    except Exception as exc:
        raise LearningCurveGateError(f"base_model_not_cached_locally:{model_id}:{type(exc).__name__}") from exc


def _directory_manifest(path: Path) -> dict[str, str]:
    return {item.relative_to(path).as_posix(): sha256_file(item) for item in sorted(path.rglob("*")) if item.is_file()}


def _train_one_slice(
    *,
    rows: list[dict[str, Any]],
    validation_cases: list[dict[str, Any]],
    base_model_path: Path,
    seed: int,
    epochs: int,
    batch_size: int,
    gradient_accumulation: int,
    learning_rate: float,
    max_length: int,
    on_epoch: Callable[[dict[str, Any]], None],
) -> list[dict[str, Any]]:
    import torch
    import torch.nn.functional as F
    from torch.utils.data import DataLoader
    from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

    if not torch.cuda.is_available():
        raise LearningCurveGateError("cuda_gpu_required_for_learning_curve")
    device = torch.device("cuda")
    _seed_everything(torch, seed)
    torch.cuda.reset_peak_memory_stats(device)
    tokenizer = AutoTokenizer.from_pretrained(str(base_model_path), local_files_only=True, use_fast=True)
    model = AutoModelForSequenceClassification.from_pretrained(str(base_model_path), local_files_only=True)
    if int(model.config.num_labels) != 1:
        raise LearningCurveGateError(f"base_model_num_labels_not_one:{model.config.num_labels}")
    model.to(device)

    class PairDataset(torch.utils.data.Dataset):
        def __init__(self, source: list[dict[str, Any]]) -> None:
            self.source = source
        def __len__(self) -> int:
            return len(self.source)
        def __getitem__(self, index: int) -> dict[str, Any]:
            row = self.source[index]
            return {"query": row["query"], "passage": row["passage"], "label": 1.0 if row["label"] == "positive" else 0.0}

    def collate(batch: list[dict[str, Any]]) -> dict[str, Any]:
        encoded = tokenizer([x["query"] for x in batch], [x["passage"] for x in batch], truncation="longest_first",
                            max_length=max_length, padding=True, return_tensors="pt")
        encoded["labels"] = torch.tensor([x["label"] for x in batch], dtype=torch.float32)
        return encoded

    generator = torch.Generator().manual_seed(seed)
    loader = DataLoader(PairDataset(rows), batch_size=batch_size, shuffle=True, generator=generator, collate_fn=collate)
    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate)
    steps_per_epoch = math.ceil(len(loader) / gradient_accumulation)
    total_steps = max(1, steps_per_epoch * epochs)
    scheduler = get_linear_schedule_with_warmup(optimizer, num_warmup_steps=max(1, int(total_steps * 0.1)), num_training_steps=total_steps)
    use_fp16 = device.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_fp16)
    history = []
    started = time.perf_counter()
    for epoch in range(1, epochs + 1):
        model.train()
        optimizer.zero_grad(set_to_none=True)
        losses: list[float] = []
        for batch_index, batch in enumerate(loader, start=1):
            labels = batch.pop("labels").to(device)
            batch = {key: value.to(device) for key, value in batch.items()}
            with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=use_fp16):
                logits = model(**batch).logits.reshape(-1).float()
                loss = F.binary_cross_entropy_with_logits(logits, labels)
            losses.append(float(loss.detach().cpu()))
            scaler.scale(loss / accumulation_divisor(batch_index, len(loader), gradient_accumulation)).backward()
            if batch_index % gradient_accumulation == 0 or batch_index == len(loader):
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(optimizer)
                scaler.update()
                optimizer.zero_grad(set_to_none=True)
                scheduler.step()
        model.eval()
        @torch.inference_mode()
        def score(query: str, texts: list[str]) -> list[float]:
            output: list[float] = []
            for start_index in range(0, len(texts), 4):
                pairs = texts[start_index : start_index + 4]
                encoded = tokenizer([query] * len(pairs), pairs, truncation="longest_first", max_length=max_length,
                                    padding=True, return_tensors="pt")
                encoded = {key: value.to(device) for key, value in encoded.items()}
                with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=use_fp16):
                    logits = model(**encoded).logits.reshape(-1).float()
                output.extend(float(x) for x in logits.detach().cpu().tolist())
            return output
        metric_rows = _candidate_rows_for_metrics(validation_cases, score)
        record = {"epoch": epoch, "mean_train_bce": statistics.mean(losses), "metrics": ranking_metrics(metric_rows),
                  "per_query": per_query_ranks(metric_rows), "elapsed_seconds": time.perf_counter() - started,
                  "peak_cuda_memory_mb": torch.cuda.max_memory_allocated(device) / (1024 * 1024),
                  "fallback_count": 0, "candidate_recall_at_20": sum(r["candidate_recall_at_20"] for r in metric_rows) / len(metric_rows),
                  "raw_scores": metric_rows}
        history.append(record)
        on_epoch(record)
    del model, tokenizer, optimizer, scheduler, loader
    torch.cuda.empty_cache()
    return history


def run_learning_curve(
    *, dataset_dir: Path = DEFAULT_DATASET, baseline_dir: Path = DEFAULT_BASELINE, corpus_path: Path = DEFAULT_CORPUS,
    baseline_model_path: Path = DEFAULT_MODEL, output_dir: Path = DEFAULT_OUTPUT, eval_role: str = "validation",
    base_model_id: str = DEFAULT_BASE_MODEL, epochs: int = EPOCHS, batch_size: int = TRAIN_BATCH_SIZE,
    gradient_accumulation: int = GRADIENT_ACCUMULATION, max_length: int = MAX_LENGTH, resume: bool = False,
) -> dict[str, Any]:
    validate_eval_role(eval_role)
    required = [dataset_dir / "train.jsonl", dataset_dir / "validation.jsonl", dataset_dir / "manifest.json",
                baseline_dir / "per-query.jsonl", baseline_dir / "selection-contract.json", corpus_path, baseline_model_path]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise LearningCurveGateError("input_missing:" + ",".join(missing))
    if output_dir.exists() and not resume:
        raise LearningCurveGateError("output_exists_use_new_revision_or_resume")
    output_dir.mkdir(parents=True, exist_ok=True)
    train_path, validation_path = dataset_dir / "train.jsonl", dataset_dir / "validation.jsonl"
    train_rows = read_jsonl(train_path)
    validation_rows = read_jsonl(validation_path)
    baseline_rows = read_jsonl(baseline_dir / "per-query.jsonl")
    baseline_contract = json.loads((baseline_dir / "selection-contract.json").read_text(encoding="utf-8"))
    dataset_manifest = json.loads((dataset_dir / "manifest.json").read_text(encoding="utf-8"))
    expected_train_hash = dataset_manifest.get("outputs", {}).get("train.jsonl")
    if expected_train_hash != sha256_file(train_path):
        raise LearningCurveGateError("dataset_train_hash_mismatch")
    expected_validation_hash = dataset_manifest.get("outputs", {}).get("validation.jsonl")
    # The validation file is separately pinned by its validation manifest.
    validation_manifest_path = dataset_dir / "validation-manifest.json"
    validation_manifest = json.loads(validation_manifest_path.read_text(encoding="utf-8"))
    if expected_validation_hash and expected_validation_hash != sha256_file(validation_path):
        raise LearningCurveGateError("dataset_validation_hash_mismatch")
    validation_sha = sha256_file(validation_path)
    corpus_rows = read_jsonl(corpus_path)
    chunks_by_id = {str(row["chunk_id"]): row for row in corpus_rows}
    if len(chunks_by_id) != len(corpus_rows):
        raise LearningCurveGateError("duplicate_corpus_chunk_id")
    fixed_cases = build_fixed_validation_cases(validation_rows, baseline_rows, chunks_by_id)
    from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker
    baseline_reranker = OnnxCrossEncoderReranker(baseline_model_path, tokenizer_dir=baseline_model_path.parent, batch_size=4, max_length=max_length)
    baseline_metric_rows = _candidate_rows_for_metrics(fixed_cases, baseline_reranker.score)
    baseline_result = {"metrics": ranking_metrics(baseline_metric_rows), "per_query": per_query_ranks(baseline_metric_rows),
                       "fallback_count": 0, "candidate_recall_at_20": sum(r["candidate_recall_at_20"] for r in baseline_metric_rows) / len(baseline_metric_rows),
                       "raw_scores": baseline_metric_rows}
    # Prove that directly rescoring the frozen top-20 pool reproduces baseline per-query top-10.
    saved_by_id = {row["case_id"]: row for row in baseline_rows}
    direct_by_id = {row["case_id"]: row for row in baseline_result["per_query"]}
    baseline_parity = {case_id: direct_by_id[case_id]["top10_ids"] == saved_by_id[case_id]["reranked_top_ids"] for case_id in direct_by_id}
    if not all(baseline_parity.values()):
        raise LearningCurveGateError("baseline_frozen_pool_parity_failed")
    slices = build_nested_query_slices(train_rows)
    base_model_path = _base_model_path(base_model_id)
    base_files = _directory_manifest(base_model_path)
    import importlib.metadata
    import platform
    import torch
    environment = {
        "schema": "question-pool-train-v1-learning-curve-environment-v1",
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": {name: importlib.metadata.version(name) for name in ("torch", "transformers", "tokenizers", "huggingface-hub", "onnxruntime")},
        "cuda_available": torch.cuda.is_available(),
        "torch_cuda_version": torch.version.cuda,
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "gpu_total_memory_bytes": torch.cuda.get_device_properties(0).total_memory if torch.cuda.is_available() else None,
        "execution": "local_cuda_training; environment recorded in same run session",
        "model_weights_saved": False,
    }
    environment_path = output_dir / "environment.json"
    if environment_path.exists():
        prior_environment = json.loads(environment_path.read_text(encoding="utf-8"))
        if prior_environment != environment:
            raise LearningCurveGateError("resume_environment_mismatch")
    else:
        write_json(environment_path, environment)
    config = {"schema": "question-pool-train-v1-learning-curve-config-v1", "eval_role": "validation",
              "fractions": list(FRACTIONS), "slice_queries": [len(v["question_ids"]) for v in slices.values()],
              "slice_pair_rows": [len(v["rows"]) for v in slices.values()], "seed": SEED, "epochs": epochs,
              "learning_rate": LEARNING_RATE, "batch_size": batch_size, "gradient_accumulation": gradient_accumulation,
              "max_length": max_length, "candidate_k": VALIDATION_CANDIDATE_K, "top_k": TOP_K,
              "base_model_id": base_model_id, "base_model_files": base_files, "dataset_manifest_sha256": sha256_file(dataset_dir / "manifest.json"),
              "train_sha256": sha256_file(train_path), "validation_sha256": validation_sha,
              "validation_manifest_sha256": sha256_file(validation_manifest_path), "baseline_per_query_sha256": sha256_file(baseline_dir / "per-query.jsonl"),
              "baseline_selection_contract_sha256": sha256_file(baseline_dir / "selection-contract.json"),
              "corpus_sha256": sha256_file(corpus_path), "baseline_model_sha256": sha256_file(baseline_model_path),
              "baseline_tokenizer_sha256": sha256_file(baseline_model_path.parent / "tokenizer.json"),
              "environment_sha256": sha256_file(environment_path),
              "selection_contract": baseline_contract, "sealed_test_gold_contents_opened": False, "provider_calls": 0}
    config_path = output_dir / "config.json"
    if config_path.exists():
        prior = json.loads(config_path.read_text(encoding="utf-8"))
        if prior != config:
            raise LearningCurveGateError("resume_config_hash_mismatch")
    else:
        write_json(config_path, config)
        write_json(output_dir / "baseline.json", baseline_result)
        write_json(output_dir / "baseline-pool-parity.json", {"cases": baseline_parity, "all_match": all(baseline_parity.values())})
    curve_path = output_dir / "learning-curve.json"
    query_results_path = output_dir / "per-query-results.jsonl"
    curve = json.loads(curve_path.read_text(encoding="utf-8")) if curve_path.exists() else {"slices": {}}
    minimum_ndcg = float(baseline_contract["minimum_candidate_value"])
    for slice_key, value in slices.items():
        if slice_key in curve["slices"] and curve["slices"][slice_key].get("complete") is True:
            continue
        slice_dir = output_dir / "scratch" / f"n{len(value['question_ids'])}"
        if slice_dir.exists():
            import shutil
            shutil.rmtree(slice_dir)
        slice_dir.mkdir(parents=True)
        events: list[dict[str, Any]] = []
        def on_epoch(record: dict[str, Any]) -> None:
            gate = passes_selection_gates(record, baseline_result, minimum_ndcg=minimum_ndcg)
            concise = {k: record[k] for k in ("epoch", "mean_train_bce", "metrics", "elapsed_seconds", "peak_cuda_memory_mb", "fallback_count", "candidate_recall_at_20")}
            concise["selection_gate"] = gate
            events.append(concise)
            current_query_rows = read_jsonl(query_results_path) if query_results_path.exists() else []
            current_query_rows = [row for row in current_query_rows if not (row.get("slice") == slice_key and row.get("epoch") == record["epoch"])]
            current_query_rows.extend(make_per_query_result_rows(slice_key, record["epoch"], record["raw_scores"], record["per_query"], baseline_result["per_query"]))
            write_jsonl(query_results_path, current_query_rows)
            curve["slices"][slice_key] = {"fraction": value["fraction"], "train_query_count": len(value["question_ids"]),
                                          "train_pair_count": len(value["rows"]), "question_ids": value["question_ids"],
                                          "epochs": events, "complete": False}
            write_json(curve_path, curve)
            print(json.dumps({"slice": slice_key, **concise}, ensure_ascii=True), flush=True)
        started = time.perf_counter()
        history = _train_one_slice(rows=value["rows"], validation_cases=fixed_cases, base_model_path=base_model_path,
                                   seed=SEED, epochs=epochs, batch_size=batch_size, gradient_accumulation=gradient_accumulation,
                                   learning_rate=LEARNING_RATE, max_length=max_length, on_epoch=on_epoch)
        curve["slices"][slice_key]["complete"] = True
        curve["slices"][slice_key]["elapsed_seconds"] = time.perf_counter() - started
        write_json(curve_path, curve)
        import shutil
        shutil.rmtree(slice_dir)
    candidates = []
    for key, value in curve["slices"].items():
        for epoch in value.get("epochs", []):
            candidates.append({"slice": key, "train_query_count": value["train_query_count"], "epoch": epoch["epoch"],
                               "metrics": epoch["metrics"], "selection_gate": epoch["selection_gate"],
                               "mean_train_bce": epoch["mean_train_bce"]})
    passing = [item for item in candidates if item["selection_gate"]["passes"]]
    decision = {"schema": "question-pool-train-v1-learning-curve-decision-v1",
                "gate": "PASS_LEARNING_CURVE_HAS_SELECTION_CANDIDATE" if passing else "STOP_NOT_MET_VALIDATION_IMPROVEMENT",
                "candidate_checkpoints": candidates, "passing_candidate_count": len(passing),
                "selected_by_locked_metric": max(passing, key=lambda x: (x["metrics"]["ndcg"], x["metrics"]["mrr"], -x["train_query_count"], -x["epoch"])) if passing else None,
                "baseline": {"metrics": baseline_result["metrics"], "per_query": baseline_result["per_query"]},
                "baseline_pool_parity_all_cases": all(baseline_parity.values()), "validation_case_count": len(fixed_cases),
                "validation_scope": "frozen 17 source-relative validation cases, fixed BM25 candidate top-20; no test data",
                "sealed_test_gold_contents_opened": False, "provider_calls": 0, "production_promoted": False,
                "weights_saved": False, "next_action": "retrain passing slice in Task 6" if passing else "apply plan reject/fix branch; do not open test"}
    write_json(output_dir / "decision.json", decision)
    outputs = {path.name: sha256_file(path) for path in [config_path, output_dir / "baseline.json", output_dir / "baseline-pool-parity.json", environment_path, curve_path, query_results_path, output_dir / "decision.json"]}
    manifest = {"schema": "question-pool-train-v1-learning-curve-manifest-v1", "inputs": {"config_sha256": sha256_file(config_path)},
                "outputs": outputs, "sealed_test_gold_contents_opened": False, "provider_calls": 0}
    write_json(output_dir / "manifest.json", manifest)
    return decision


def verify_learning_curve(
    *, output_dir: Path = DEFAULT_OUTPUT, dataset_dir: Path = DEFAULT_DATASET, baseline_dir: Path = DEFAULT_BASELINE,
    corpus_path: Path = DEFAULT_CORPUS, baseline_model_path: Path = DEFAULT_MODEL,
) -> dict[str, Any]:
    """Read-only verification of report hashes, input pins and the declared gate."""
    manifest_path = output_dir / "manifest.json"
    if not manifest_path.is_file():
        raise LearningCurveGateError("learning_curve_manifest_missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema") != "question-pool-train-v1-learning-curve-manifest-v1":
        raise LearningCurveGateError("learning_curve_manifest_schema_invalid")
    required_outputs = {"config.json", "baseline.json", "baseline-pool-parity.json", "environment.json", "learning-curve.json", "per-query-results.jsonl", "decision.json"}
    if not required_outputs.issubset(set(manifest.get("outputs", {}))):
        raise LearningCurveGateError("learning_curve_manifest_output_set_incomplete")
    for name, digest in manifest.get("outputs", {}).items():
        path = output_dir / name
        if not path.is_file() or sha256_file(path) != digest:
            raise LearningCurveGateError(f"learning_curve_output_hash_mismatch:{name}")
    config = json.loads((output_dir / "config.json").read_text(encoding="utf-8"))
    input_paths = {
        "train_sha256": dataset_dir / "train.jsonl",
        "validation_sha256": dataset_dir / "validation.jsonl",
        "validation_manifest_sha256": dataset_dir / "validation-manifest.json",
        "dataset_manifest_sha256": dataset_dir / "manifest.json",
        "baseline_per_query_sha256": baseline_dir / "per-query.jsonl",
        "baseline_selection_contract_sha256": baseline_dir / "selection-contract.json",
        "corpus_sha256": corpus_path,
        "baseline_model_sha256": baseline_model_path,
        "baseline_tokenizer_sha256": baseline_model_path.parent / "tokenizer.json",
    }
    for key, path in input_paths.items():
        if not path.is_file() or config.get(key) != sha256_file(path):
            raise LearningCurveGateError(f"learning_curve_input_hash_mismatch:{key}")
    curve = json.loads((output_dir / "learning-curve.json").read_text(encoding="utf-8"))
    expected = {"025": 21, "050": 41, "075": 62, "100": 82}
    if set(curve.get("slices", {})) != set(expected):
        raise LearningCurveGateError("learning_curve_slice_set_invalid")
    for key, count in expected.items():
        item = curve["slices"][key]
        if item.get("complete") is not True or item.get("train_query_count") != count or len(item.get("epochs", [])) != EPOCHS:
            raise LearningCurveGateError(f"learning_curve_slice_incomplete:{key}")
    decision = json.loads((output_dir / "decision.json").read_text(encoding="utf-8"))
    if decision.get("sealed_test_gold_contents_opened") is not False or decision.get("provider_calls") != 0:
        raise LearningCurveGateError("learning_curve_scope_violation")
    passing = [row for row in decision.get("candidate_checkpoints", []) if row.get("selection_gate", {}).get("passes") is True]
    expected_gate = "PASS_LEARNING_CURVE_HAS_SELECTION_CANDIDATE" if passing else "STOP_NOT_MET_VALIDATION_IMPROVEMENT"
    if decision.get("gate") != expected_gate:
        raise LearningCurveGateError("learning_curve_decision_gate_mismatch")
    query_result_rows = read_jsonl(output_dir / "per-query-results.jsonl")
    if len(query_result_rows) != 4 * EPOCHS * len(read_jsonl(dataset_dir / "validation.jsonl")):
        raise LearningCurveGateError("learning_curve_per_query_denominator_invalid")
    if any(len(row.get("candidate_ids", [])) != VALIDATION_CANDIDATE_K or len(row.get("scores", [])) != VALIDATION_CANDIDATE_K for row in query_result_rows):
        raise LearningCurveGateError("learning_curve_per_query_scores_incomplete")
    return {"gate": "PASS_LEARNING_CURVE_VERIFY", "decision_gate": expected_gate,
            "slice_count": len(expected), "checkpoint_count": len(decision.get("candidate_checkpoints", [])),
            "passing_candidate_count": len(passing), "validation_case_count": decision.get("validation_case_count"),
            "sealed_test_gold_contents_opened": False, "provider_calls": 0,
            "manifest_sha256": sha256_file(manifest_path)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--baseline-model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--eval-role", default="validation")
    parser.add_argument("--base-model", default=DEFAULT_BASE_MODEL)
    parser.add_argument("--epochs", type=int, default=EPOCHS)
    parser.add_argument("--batch-size", type=int, default=TRAIN_BATCH_SIZE)
    parser.add_argument("--gradient-accumulation", type=int, default=GRADIENT_ACCUMULATION)
    parser.add_argument("--max-length", type=int, default=MAX_LENGTH)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--verify", action="store_true", help="verify a completed report without loading or evaluating test data")
    args = parser.parse_args()
    if args.verify:
        result = verify_learning_curve(output_dir=args.output, dataset_dir=args.dataset, baseline_dir=args.baseline,
                                       corpus_path=args.corpus, baseline_model_path=args.baseline_model)
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return
    result = run_learning_curve(dataset_dir=args.dataset, baseline_dir=args.baseline, corpus_path=args.corpus,
                                baseline_model_path=args.baseline_model, output_dir=args.output, eval_role=args.eval_role,
                                base_model_id=args.base_model, epochs=args.epochs, batch_size=args.batch_size,
                                gradient_accumulation=args.gradient_accumulation, max_length=args.max_length, resume=args.resume)
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
