"""Freeze the passing C1 research control and create post-C1 C2 triage."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time
from pathlib import Path
from typing import Any

import yaml

from traffic_corpus.chunking.bm25 import build_bm25_index
from traffic_eval.campaigns.c1_safe_router_recovery import search_recovery_variant
from traffic_eval.campaigns.c2_conservative_rerank import stable_sha256
from traffic_eval.retrieval.ablation import load_jsonl


DEFAULT_GOLD = [Path("evals/gold/dev.yaml"), Path("evals/gold/validation.yaml")]
DEFAULT_CHUNKS = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
DEFAULT_C1_GATE = Path(
    "data/laws/eval/research/c1_research_control_recovery/c1_r3/ci_gate.json"
)
DEFAULT_C1_METRICS = Path(
    "data/laws/eval/research/c1_research_control_recovery/c1_r3/metrics.json"
)
DEFAULT_OUT = Path(
    "data/laws/eval/research/c1_research_control_recovery/frozen_control.json"
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_raw_cases(paths: list[Path]) -> list[dict[str, Any]]:
    rows = []
    for path in paths:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for case in raw.get("cases") or []:
            if not case.get("relevant_chunk_ids"):
                continue
            rows.append({**case, "dataset": path.stem})
    return rows


def is_c2_actionable(case: dict[str, Any], top10: set[str], top50: set[str]) -> bool:
    relevant = set(map(str, case.get("relevant_chunk_ids") or []))
    if not relevant or relevant <= top10 or not relevant <= top50:
        return False
    if str(case.get("reasoning_type") or "") in {"multi_hop", "temporal"}:
        return False
    domain = str(case.get("domain") or case.get("category") or "")
    if domain.startswith("validity_"):
        return False
    return True


def prepare_snapshot(args: argparse.Namespace) -> dict[str, Any]:
    gate = json.loads(args.c1_gate.read_text(encoding="utf-8"))
    if not gate.get("passed"):
        raise ValueError("C1 R3 gate has not passed")
    c1_metrics = json.loads(args.c1_metrics.read_text(encoding="utf-8"))
    chunks = load_jsonl(args.chunks)
    chunks_by_id = {str(chunk["chunk_id"]): chunk for chunk in chunks}
    index = build_bm25_index(chunks)
    cases = []
    actionable = []
    for case in load_raw_cases(args.gold):
        query = str(case.get("question") or case.get("query"))
        started = time.perf_counter()
        rows, _decision = search_recovery_variant(
            index, query, "calibrated_doc_guard", top_k=50
        )
        latency_ms = (time.perf_counter() - started) * 1000
        control_rows = []
        for rank, row in enumerate(rows, start=1):
            chunk = chunks_by_id[str(row["chunk_id"])]
            control_rows.append(
                {
                    **row,
                    "control_rank": rank,
                    "text": chunk.get("text"),
                    "enriched_text": chunk.get("enriched_text"),
                    "article_path": chunk.get("article_path") or {},
                }
            )
        top10 = {str(row["chunk_id"]) for row in control_rows[:10]}
        top50 = {str(row["chunk_id"]) for row in control_rows}
        if is_c2_actionable(case, top10, top50):
            actionable.append(str(case["id"]))
        cases.append(
            {
                "id": str(case["id"]),
                "dataset": str(case["dataset"]),
                "query": query,
                "domain": case.get("domain") or case.get("category") or "uncategorized",
                "category": case.get("category") or "uncategorized",
                "reasoning_type": case.get("reasoning_type"),
                "expected_doc_ids": list(map(str, case.get("expected_doc_ids") or [])),
                "relevant_chunk_ids": list(map(str, case.get("relevant_chunk_ids") or [])),
                "control_latency_ms": latency_ms,
                "control_rows": control_rows,
            }
        )
    triage_payload = {
        "source": "c1_research_control_recovery",
        "actionable_case_ids": sorted(actionable),
    }
    snapshot = {
        "dependency": "c1_research_control_recovery",
        "terminal_decision": "promote_recovered_research_control",
        "promotion_scope": "dev_validation_research_only_pending_fresh_holdout",
        "frozen_control": {
            "name": "calibrated_doc_guard",
            "config_hash": stable_sha256(
                {
                    "variant": "calibrated_doc_guard",
                    "explicit_doc_filter": "LAW-DUONGBO-2024",
                    "exclude_title_token": "trat tu",
                }
            ),
            "corpus_hash": sha256_file(args.chunks),
            "hardware_fingerprint": stable_sha256(
                {
                    "platform": platform.platform(),
                    "machine": platform.machine(),
                    "processor": platform.processor(),
                }
            ),
            "metrics": c1_metrics["calibrated_doc_guard"],
            "fresh_holdout_passed": False,
        },
        "triage": {
            **triage_payload,
            "artifact_hash": stable_sha256(triage_payload),
            "backlog_hash": stable_sha256(sorted(actionable)),
        },
        "cases": cases,
        "legacy_test_loaded": False,
    }
    snapshot["cases_sha256"] = stable_sha256(cases)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return snapshot


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Freeze C1 and prepare C2 triage.")
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument("--c1-gate", type=Path, default=DEFAULT_C1_GATE)
    parser.add_argument("--c1-metrics", type=Path, default=DEFAULT_C1_METRICS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    snapshot = prepare_snapshot(args)
    print(
        json.dumps(
            {
                "cases": len(snapshot["cases"]),
                "actionable": len(snapshot["triage"]["actionable_case_ids"]),
                "out": str(args.out),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
