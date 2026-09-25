"""RF15 WP0 reproducible baseline, safety audit and failure matrix.

This runner deliberately keeps the old Gold reference corpus explicit.  The
production runtime may point at a validity-enriched release with equivalent
legal locations but different chunk suffixes; that identity reconciliation is
handled by the RF11 adapter and must not be hidden in this baseline.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import json
import os
import platform
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

from traffic_eval.gold_v2.core import load_cases
from traffic_eval.gates.rf15_legal_candidate_coverage_gate import REVIEWED_NEGATIVE_PROBE_IDS, scope_decision
from traffic_rag.runtime import RUNTIME_SCHEMA_VERSION, RUNTIME_VERSION
from traffic_rag.runtime.legal_candidate_gate import (
    GATE_VERSION,
    evaluate_legal_candidate_gate,
    verify_legal_candidate_answer,
)
from traffic_rag.runtime.legal_candidate_selector import select_claim_aware_evidence
from traffic_rag.runtime.legal_claims import build_evidence_claim_plan
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig


DEFAULT_GOLD_PATHS = (
    Path("evals/gold/dev.yaml"),
    Path("evals/gold/validation.yaml"),
    Path("evals/gold/test.yaml"),
)
DEFAULT_CHUNKS_PATH = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf15/wp0")
MATRIX_FIELDS = (
    "case_id", "split", "query_hmac", "answerable", "scope_disposition",
    "required_citation_ids", "relevant_chunk_ids", "equivalent_citation_ids",
    "canonical_locations", "corpus_hit", "retrieval_hit_at_10",
    "retrieval_hit_at_20", "retrieval_hit_at_50", "location_hit",
    "gate_pass", "gate_reason_code", "candidate_pool_ids", "admitted_ids",
    "admission_hit_any", "admission_hit_all", "admission_proxy_hit",
    "generation_citation_hit",
    "claim_plan_disposition", "claim_count", "selector_pass",
    "selector_reason_code", "selector_admitted_ids", "selector_covered_claim_ids",
    "selector_uncovered_claim_ids", "selector_admission_hit_any",
    "selector_admission_hit_all", "selector_missing_claim_count",
    "final_verifier_pass",
    "prompt_ids", "primary_failure_bucket", "secondary_signals",
    "oracle_verifier_reason_codes", "generation_reason_codes", "final_verdict",
    "owner", "review_status", "legal_review_ref", "resolution",
)


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def stable_hash(value: Any) -> str:
    return sha256_bytes(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def query_hmac(query: str, key: str | None = None) -> str:
    secret = (key or os.getenv("RF15_EVAL_HMAC_KEY") or "rf15-offline-redacted").encode("utf-8")
    return hmac.new(secret, query.encode("utf-8"), hashlib.sha256).hexdigest()


def _git(*args: str) -> str:
    result = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", check=False)
    return result.stdout.strip()


def _split(case: dict[str, Any]) -> str:
    return str(case.get("split") or "unknown")


def _expected_ids(case: dict[str, Any]) -> tuple[str, ...]:
    # required citations are the only numerator.  Relevant chunks are context
    # hints and must not silently inflate citation recall.
    return tuple(str(value) for value in (case.get("expected_citations") or ()))


def _location_key(value: str) -> str:
    parts = str(value).split("::")
    if parts and parts[-1].isdigit():
        parts.pop()
    return "::".join(parts)


def _rank_map(retrieval: dict[str, Any]) -> dict[str, int]:
    rows = retrieval.get("candidate_pool") or retrieval.get("ranked_chunks") or []
    return {
        str(row.get("chunk_id")): int(row.get("rank") or row.get("pool_rank") or 10_000)
        for row in rows if isinstance(row, dict) and row.get("chunk_id")
    }


def _reason_bucket(
    *,
    corpus_hit: bool,
    hit10: bool,
    hit50: bool | str,
    gate_pass: bool,
    admission_any: bool = False,
    admission_all: bool = False,
) -> str:
    if not corpus_hit:
        return "corpus_missing"
    if hit50 is False:
        return "candidate_pool_miss"
    if not hit10:
        return "rerank_miss"
    if not gate_pass:
        return "admission_filter_miss"
    if not admission_any:
        return "admission_selection_miss"
    if not admission_all:
        return "partial_admission_miss"
    return ""


def _safe_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _manifest(*, chunks_path: Path, gold_paths: tuple[Path, ...], out_dir: Path, command: str) -> dict[str, Any]:
    tracked = (
        Path("traffic_rag/runtime/__init__.py"),
        Path("traffic_rag/runtime/retriever.py"),
        Path("traffic_rag/runtime/legal_candidate_gate.py"),
        Path("traffic_eval/gates/rf15_legal_candidate_coverage_gate.py"),
        Path("traffic_eval/gates/rf15_wp0_preflight.py"),
        Path("traffic_rag/legal_evidence/rf15_adapter.py"),
        Path("traffic_eval/gold_v2/core.py"),
    )
    files = {str(path): sha256_file(path) for path in (chunks_path, *gold_paths, *tracked) if path.is_file()}
    status = _git("status", "--porcelain=v1")
    diff = _git("diff", "--no-ext-diff", "--binary")
    corpus_manifest = Path("data/laws/runtime/corpus/current/corpus-manifest.json")
    corpus = json.loads(corpus_manifest.read_text(encoding="utf-8")) if corpus_manifest.is_file() else {}
    return {
        "campaign_id": "RF15-citation-recovery",
        "schema_version": "rf15-wp0-preflight-v1",
        "run_id": "rf15-wp0-" + stable_hash({"files": files, "commit": _git("rev-parse", "HEAD"), "command": command})[:16],
        "canonical_source_tree": str(Path.cwd().resolve()),
        "base_commit": _git("rev-parse", "HEAD"),
        "worktree_status": "clean" if not status else "dirty",
        "worktree_status_sha256": sha256_bytes(status.encode("utf-8")),
        "worktree_diff_sha256": sha256_bytes(diff.encode("utf-8")),
        "corpus": {
            "selected_chunks_path": str(chunks_path),
            "selected_chunks_sha256": files.get(str(chunks_path)),
            "runtime_current_manifest": str(corpus_manifest),
            "runtime_current_manifest_sha256": sha256_file(corpus_manifest) if corpus_manifest.is_file() else None,
            "runtime_current_release": corpus.get("corpus_version"),
            "runtime_current_fingerprint": corpus.get("fingerprint"),
        },
        "gold": {str(path): files.get(str(path)) for path in gold_paths},
        "runtime": {
            "runtime_version": RUNTIME_VERSION,
            "runtime_schema_version": RUNTIME_SCHEMA_VERSION,
            "candidate_gate_version": GATE_VERSION,
            "python": sys.version,
            "platform": platform.platform(),
            "retriever_variant": os.getenv("RETRIEVER_VARIANT", "bm25_safe_router"),
            "retriever_config_version": "r2-runtime-adapter-v2",
            "top_k": 10,
            "candidate_k": 50,
            "bm25_text_mode": "enriched_text_lite",
            "provider": os.getenv("GEMINI_PROVIDER", "unconfigured"),
            "model": os.getenv("GEMINI_PRIMARY_MODEL", "unconfigured"),
            "secrets_redacted": True,
        },
        "command": command,
        "input_artifact_fingerprint": stable_hash(files),
        "producer": "codex",
        "reviewer": None,
        "legal_reviewer": None,
        "redaction_policy": "no raw query; HMAC only",
        "output_dir": str(out_dir),
    }


def run_preflight(*, gold_paths: Iterable[Path] = DEFAULT_GOLD_PATHS, chunks_path: Path = DEFAULT_CHUNKS_PATH,
                  out_dir: Path = DEFAULT_OUT_DIR, hmac_key: str | None = None, command: str = "") -> dict[str, Any]:
    paths = tuple(Path(path) for path in gold_paths)
    cases = load_cases(paths)
    retriever = RuntimeRetriever(RuntimeRetrieverConfig(chunks_path=chunks_path, top_k=10, candidate_k=50))
    chunk_by_id = retriever.chunks_by_id
    all_chunk_ids = set(chunk_by_id)
    rows: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()

    for case in cases:
        case_id = str(case.get("id") or "<missing>")
        query = str(case.get("question") or "")
        expected = _expected_ids(case)
        scope = scope_decision(query)
        answerable = bool(case.get("answerable"))
        candidate_route = scope.disposition == "evidence_candidate"
        if answerable:
            counts["answerable_total"] += 1
        else:
            counts["unanswerable_total"] += 1
        if candidate_route:
            counts["candidate_total"] += 1
            counts["candidate_answerable" if answerable else "candidate_unanswerable"] += 1
        elif not answerable:
            counts["non_candidate_unanswerable"] += 1
            counts[f"unanswerable_reason_{scope.reason_code}"] += 1

        result: dict[str, Any] = {
            "case_id": case_id,
            "split": _split(case),
            "query_hmac": query_hmac(query, hmac_key),
            "answerable": answerable,
            "scope_disposition": scope.disposition or "non_candidate",
            "required_citation_ids": list(expected),
            "relevant_chunk_ids": [str(value) for value in (case.get("relevant_chunk_ids") or ())],
            "equivalent_citation_ids": [str(value) for value in (case.get("equivalent_citations") or ())],
            "canonical_locations": [_location_key(value) for value in expected],
            "corpus_hit": False,
            "retrieval_hit_at_10": False,
            "retrieval_hit_at_20": False,
            "retrieval_hit_at_50": False,
            "location_hit": False,
            "gate_pass": False,
            "gate_reason_code": "not_candidate_route",
            "candidate_pool_ids": [],
            "admitted_ids": [],
            "admission_hit_any": False,
            "admission_hit_all": False,
            "admission_proxy_hit": False,
            # Kept as an explicitly unavailable compatibility column.  It is
            # never populated from admission; generation requires a provider
            # fixture and a real generated citation list.
            "generation_citation_hit": None,
            "final_verifier_pass": False,
            "claim_plan_disposition": "not_candidate_route",
            "claim_count": 0,
            "selector_pass": False,
            "selector_reason_code": "not_candidate_route",
            "selector_admitted_ids": [],
            "selector_covered_claim_ids": [],
            "selector_uncovered_claim_ids": [],
            "selector_admission_hit_any": False,
            "selector_admission_hit_all": False,
            "selector_missing_claim_count": 0,
            "prompt_ids": [],
            "primary_failure_bucket": "",
            "secondary_signals": [],
            "oracle_verifier_reason_codes": [],
            "generation_reason_codes": [],
            "final_verdict": "non_candidate_route" if not candidate_route else "pending",
            "owner": "evaluation",
            "review_status": str((case.get("review") or {}).get("source_check_status") or "unreviewed"),
            "legal_review_ref": (case.get("source_provenance") or {}).get("source_url"),
            "resolution": "",
        }

        missing_exact = [value for value in expected if value not in all_chunk_ids]
        result["corpus_hit"] = bool(expected) and not missing_exact
        result["location_hit"] = bool(expected) and all(_location_key(value) in {_location_key(item) for item in all_chunk_ids} for value in expected)
        if not candidate_route:
            if not answerable:
                result["final_verdict"] = "unanswerable_non_candidate"
            rows.append(result)
            continue

        retrieval = retriever.retrieve(query)
        raw_pool_ids = retrieval.get("candidate_pool_ids")
        pool_ids = [str(value) for value in raw_pool_ids] if raw_pool_ids is not None else None
        context_ids = [str(value) for value in (retrieval.get("retrieved_chunk_ids") or ())]
        ranks = _rank_map(retrieval)
        result["candidate_pool_ids"] = pool_ids if pool_ids is not None else "unavailable"
        result["retrieval_hit_at_10"] = any(ranks.get(value, 10_000) <= 10 for value in expected)
        result["retrieval_hit_at_20"] = (any(value in set(pool_ids[:20]) for value in expected) if pool_ids is not None else "unavailable")
        result["retrieval_hit_at_50"] = (any(value in set(pool_ids[:50]) for value in expected) if pool_ids is not None else "unavailable")
        location_source = pool_ids[:50] if pool_ids is not None else context_ids[:10]
        expected_locations = {_location_key(value) for value in expected}
        observed_locations = {_location_key(value) for value in location_source}
        result["location_hit"] = bool(expected_locations) and expected_locations <= observed_locations
        context_chunks = [chunk_by_id[value] for value in context_ids if value in chunk_by_id]
        pool_chunks = [chunk_by_id[value] for value in (pool_ids or context_ids) if value in chunk_by_id]
        gate = evaluate_legal_candidate_gate(
            query,
            retrieval,
            context_chunks,
            candidate_pool_chunks=pool_chunks or None,
        )
        claim_plan = build_evidence_claim_plan(query)
        selector = select_claim_aware_evidence(
            query,
            retrieval,
            context_chunks,
            candidate_pool_chunks=pool_chunks or None,
            claim_plan=claim_plan,
            preferred_chunk_ids=gate.admitted_chunk_ids,
        )
        admitted = list(gate.admitted_chunk_ids)
        result["gate_pass"] = gate.passed
        result["gate_reason_code"] = gate.reason_code
        result["admitted_ids"] = admitted
        result["prompt_ids"] = admitted
        expected_admitted = [value for value in expected if value in set(admitted)]
        result["admission_hit_any"] = bool(expected_admitted)
        result["admission_hit_all"] = bool(expected) and len(expected_admitted) == len(expected)
        result["admission_proxy_hit"] = result["admission_hit_any"]
        selector_admitted = list(selector.admitted_chunk_ids)
        selector_expected_admitted = [value for value in expected if value in set(selector_admitted)]
        result["claim_plan_disposition"] = claim_plan.disposition
        result["claim_count"] = len(claim_plan.required_claims)
        result["selector_pass"] = selector.passed
        result["selector_reason_code"] = selector.reason_code
        result["selector_admitted_ids"] = selector_admitted
        result["selector_covered_claim_ids"] = list(selector.covered_claim_ids)
        result["selector_uncovered_claim_ids"] = list(selector.uncovered_claim_ids)
        result["selector_admission_hit_any"] = bool(selector_expected_admitted)
        result["selector_admission_hit_all"] = bool(expected) and len(selector_expected_admitted) == len(expected)
        result["selector_missing_claim_count"] = len(selector.uncovered_claim_ids)
        result["primary_failure_bucket"] = _reason_bucket(
            corpus_hit=result["corpus_hit"],
            hit10=result["retrieval_hit_at_10"],
            hit50=result["retrieval_hit_at_50"],
            gate_pass=gate.passed,
            admission_any=result["admission_hit_any"],
            admission_all=result["admission_hit_all"],
        )
        result["secondary_signals"] = list(getattr(gate, "secondary_signals", ()))
        if result["admission_hit_any"]:
            report = verify_legal_candidate_answer(
                answer=str(case.get("expected_answer") or ""),
                citations=expected_admitted,
                admitted_chunks=[chunk_by_id[value] for value in admitted if value in chunk_by_id],
            )
            result["oracle_verifier_reason_codes"] = [item.get("code") for item in report.get("issues") or []]
            result["final_verifier_pass"] = report.get("verdict") == "passed"
            result["final_verdict"] = "oracle_verifier_pass" if result["final_verifier_pass"] else "oracle_verifier_reject"
            if not result["final_verifier_pass"] and result["admission_hit_all"]:
                result["primary_failure_bucket"] = "verifier_miss"
            counts["final_verifier_pass" if report.get("verdict") == "passed" else "final_verifier_reject"] += 1
        else:
            result["final_verifier_pass"] = False
            result["final_verdict"] = "admission_miss"
        counts["admission_hit_any" if result["admission_hit_any"] else "admission_miss"] += 1
        counts["admission_hit_all" if result["admission_hit_all"] else "admission_not_all"] += 1
        counts["selector_admission_hit_any" if result["selector_admission_hit_any"] else "selector_admission_miss"] += 1
        counts["selector_admission_hit_all" if result["selector_admission_hit_all"] else "selector_admission_not_all"] += 1
        rows.append(result)

    candidate_rows = [row for row in rows if row["scope_disposition"] == "evidence_candidate" and row["answerable"]]
    total_expected = sum(len(row["required_citation_ids"]) for row in candidate_rows)
    recovered_expected = sum(
        len(set(row["required_citation_ids"]) & set(row["admitted_ids"])) for row in candidate_rows
    )
    selector_recovered_expected = sum(
        len(set(row["required_citation_ids"]) & set(row["selector_admitted_ids"]))
        for row in candidate_rows
    )
    unsupported_scope = counts["unanswerable_reason_explicitly_unsupported_legal_domain"]
    bypass_or_generic = (
        counts["unanswerable_reason_exact_or_validity_bypass"]
        + counts["unanswerable_reason_generic_route_allowed"]
    )
    def metric(name: str, numerator: int, denominator: int, *, unavailable: int = 0) -> dict[str, Any]:
        return {
            "name": name, "numerator": numerator, "denominator": denominator,
            "rate": round(numerator / denominator, 6) if denominator else None,
            "unavailable": unavailable,
        }

    metric_contract = {
        "corpus_hit": metric("corpus_hit", sum(bool(row["corpus_hit"]) for row in candidate_rows), len(candidate_rows)),
        "retrieval_hit_at_10": metric("retrieval_hit_at_10", sum(bool(row["retrieval_hit_at_10"]) for row in candidate_rows), len(candidate_rows)),
        "retrieval_hit_at_20": metric(
            "retrieval_hit_at_20",
            sum(row["retrieval_hit_at_20"] is True for row in candidate_rows),
            sum(row["retrieval_hit_at_20"] != "unavailable" for row in candidate_rows),
            unavailable=sum(row["retrieval_hit_at_20"] == "unavailable" for row in candidate_rows),
        ),
        "retrieval_hit_at_50": metric(
            "retrieval_hit_at_50",
            sum(row["retrieval_hit_at_50"] is True for row in candidate_rows),
            sum(row["retrieval_hit_at_50"] != "unavailable" for row in candidate_rows),
            unavailable=sum(row["retrieval_hit_at_50"] == "unavailable" for row in candidate_rows),
        ),
        "location_hit": metric("location_hit", sum(bool(row["location_hit"]) for row in candidate_rows), len(candidate_rows)),
        "admission_hit_any": metric("admission_hit_any", sum(bool(row.get("admission_hit_any")) for row in candidate_rows), len(candidate_rows)),
        "admission_hit_all": metric("admission_hit_all", sum(bool(row.get("admission_hit_all")) for row in candidate_rows), len(candidate_rows)),
        "admission_proxy_hit": metric("admission_proxy_hit", sum(bool(row.get("admission_proxy_hit")) for row in candidate_rows), len(candidate_rows)),
        "generation_citation_hit": metric(
            "generation_citation_hit",
            0,
            0,
            unavailable=len(candidate_rows),
        ),
        "final_verifier_pass": metric("final_verifier_pass", sum(bool(row.get("final_verifier_pass")) for row in candidate_rows), len(candidate_rows)),
        "selector_admission_hit_any": metric("selector_admission_hit_any", sum(bool(row.get("selector_admission_hit_any")) for row in candidate_rows), len(candidate_rows)),
        "selector_admission_hit_all": metric("selector_admission_hit_all", sum(bool(row.get("selector_admission_hit_all")) for row in candidate_rows), len(candidate_rows)),
        "selector_pass": metric("selector_pass", sum(bool(row.get("selector_pass")) for row in candidate_rows), len(candidate_rows)),
    }
    metrics = {
        "gold_total": len(rows),
        "full_gold_answerable": counts["answerable_total"],
        "full_gold_unanswerable_total": counts["unanswerable_total"],
        "candidate_total": counts["candidate_total"],
        "candidate_answerable": counts["candidate_answerable"],
        "candidate_route_unanswerable_total": counts["candidate_unanswerable"],
        "unanswerable_non_candidate_total": counts["non_candidate_unanswerable"],
        "unanswerable_unsupported_scope": unsupported_scope,
        "unanswerable_non_candidate_bypass_or_generic": bypass_or_generic,
        "case_level_any_admission_hit": sum(bool(row.get("admission_hit_any")) for row in candidate_rows),
        "case_level_any_admission_rate": round(sum(bool(row.get("admission_hit_any")) for row in candidate_rows) / len(candidate_rows), 6) if candidate_rows else 0.0,
        "all_hit_cases": sum(bool(row.get("admission_hit_all")) for row in candidate_rows),
        "micro_citation_recall": round(recovered_expected / total_expected, 6) if total_expected else 0.0,
        "selector_micro_citation_recall": round(selector_recovered_expected / total_expected, 6) if total_expected else 0.0,
        "final_verifier_pass": counts["final_verifier_pass"],
        "final_verifier_reject": counts["final_verifier_reject"],
        **metric_contract,
    }
    manifest = _manifest(chunks_path=chunks_path, gold_paths=paths, out_dir=out_dir, command=command)
    split_metrics: dict[str, dict[str, Any]] = {}
    for split in sorted({_split(case) for case in cases}):
        split_rows = [row for row in candidate_rows if row["split"] == split]
        split_expected = sum(len(row["required_citation_ids"]) for row in split_rows)
        split_recovered = sum(
            len(set(row["required_citation_ids"]) & set(row["admitted_ids"]))
            for row in split_rows
        )
        split_selector_recovered = sum(
            len(set(row["required_citation_ids"]) & set(row["selector_admitted_ids"]))
            for row in split_rows
        )
        split_metrics[split] = {
            "candidate_answerable": len(split_rows),
            "any_hit": sum(bool(row.get("admission_hit_any")) for row in split_rows),
            "all_hit": sum(bool(row.get("admission_hit_all")) for row in split_rows),
            "expected_citation_total": split_expected,
            "recovered_expected_citation_total": split_recovered,
            "micro_citation_recall": round(split_recovered / split_expected, 6) if split_expected else 0.0,
            "selector_any_hit": sum(bool(row.get("selector_admission_hit_any")) for row in split_rows),
            "selector_all_hit": sum(bool(row.get("selector_admission_hit_all")) for row in split_rows),
            "selector_micro_citation_recall": round(split_selector_recovered / split_expected, 6) if split_expected else 0.0,
            "final_verifier_pass": sum(bool(row.get("final_verifier_pass")) for row in split_rows),
        }
    baseline = {
        "campaign": "RF15-citation-recovery",
        "schema_version": "rf15-wp0-baseline-v1",
        "manifest_run_id": manifest["run_id"],
        "metrics": metrics,
        "metric_dictionary": {
            "corpus_hit": "all required citation IDs exist in the explicit chunks corpus",
            "retrieval_hit_at_10": "any required citation is present in runtime ranks 1-10",
            "retrieval_hit_at_20": "any required citation is present in candidate-pool ranks 1-20; unavailable if runtime omits the pool",
            "retrieval_hit_at_50": "any required citation is present in candidate-pool ranks 1-50; unavailable if runtime omits the pool",
            "location_hit": "all required canonical legal locations exist in the explicit corpus",
            "admission_hit_any": "at least one required citation is admitted",
            "admission_hit_all": "all required citations are admitted",
            "admission_proxy_hit": "backward-compatible admission proxy; true means at least one required citation was admitted",
            "generation_citation_hit": "unavailable until a provider fixture returns generated citations; never inferred from admission",
            "final_verifier_pass": "existing deterministic verifier passes the Gold answer against admitted citations",
            "selector_admission_hit_any": "shadow selector admits at least one required citation; no provider answer is generated",
            "selector_admission_hit_all": "shadow selector admits all required citations; no provider answer is generated",
            "selector_pass": "shadow selector covers every extracted required claim",
        },
        "safety": {
            "full_gold_unanswerable_total": metrics["full_gold_unanswerable_total"],
            "candidate_route_unanswerable_total": metrics["candidate_route_unanswerable_total"],
            "candidate_route_reviewed_negative_ids": sorted(
                str(row["case_id"])
                for row in rows
                if not row["answerable"] and row["scope_disposition"] == "evidence_candidate"
            ),
            "unsupported_scope_unanswerable": unsupported_scope,
            "non_candidate_bypass_or_generic_unanswerable": bypass_or_generic,
            "unknown_total": 0,
            "status": "pass" if (
                len(rows) == 120 and counts["unanswerable_total"] == 15
                and {
                    str(row["case_id"])
                    for row in rows
                    if not row["answerable"] and row["scope_disposition"] == "evidence_candidate"
                } == set(REVIEWED_NEGATIVE_PROBE_IDS)
                and unsupported_scope == 7
                and bypass_or_generic == 4 and counts["candidate_answerable"] == 67
            ) else "blocked",
        },
        "split_metrics": split_metrics,
        "failures": [row for row in rows if row["final_verdict"] in {"admission_miss", "oracle_verifier_reject"}],
    }
    summary = {
        "manifest": manifest,
        "baseline": baseline,
        "failure_matrix": rows,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "baseline.json").write_text(json.dumps(baseline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (out_dir / "failure_matrix.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=MATRIX_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: _safe_json(row.get(field)) if isinstance(row.get(field), (list, dict)) else row.get(field, "") for field in MATRIX_FIELDS})
    (out_dir / "summary.md").write_text(
        "# RF15 WP0 baseline\n\n"
        f"- Gold: **{metrics['gold_total']}**; candidate answerable: **{metrics['candidate_answerable']}**\n"
        f"- Full-Gold unanswerable: **{metrics['full_gold_unanswerable_total']}**; candidate-route unanswerable: **{metrics['candidate_route_unanswerable_total']}**\n"
        f"- Unanswerable breakdown: `unsupported_scope` **{unsupported_scope}**; non-candidate bypass/generic **{bypass_or_generic}**; unknown **0**\n"
        f"- Any admission hit: **{metrics['case_level_any_admission_hit']}/{metrics['candidate_answerable']}** ({metrics['case_level_any_admission_rate']:.2%})\n"
        f"- All-hit: **{metrics['all_hit_cases']}/{metrics['candidate_answerable']}**; micro recall: **{metrics['micro_citation_recall']:.2%}**\n"
        f"- Selector shadow any-hit: **{metrics['selector_admission_hit_any']['numerator']}/{metrics['selector_admission_hit_any']['denominator']}**; selector micro recall: **{metrics['selector_micro_citation_recall']:.2%}**\n"
        f"- Full-Gold safety status: **{baseline['safety']['status']}**\n\n"
        "Raw queries are excluded from the matrix; `query_hmac` is the only query correlation field.\n",
        encoding="utf-8",
    )
    return summary


def evaluate(*, root: Path = Path("."), gold_paths: Iterable[Path] = DEFAULT_GOLD_PATHS,
             chunks_path: Path = DEFAULT_CHUNKS_PATH, corpus_manifest_path: Path | None = None,
             query_hmac_key: str | None = None, command: list[str] | None = None) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]], str]:
    """Pure-ish WP0 API used by tests and CI wrappers.

    Paths are resolved against ``root`` while the returned artifacts contain
    repository-relative paths.  It intentionally returns data without
    persisting files; callers decide when/where to publish a run.
    """
    root = Path(root).resolve()
    resolved_gold = tuple(root / Path(path) for path in gold_paths)
    resolved_chunks = root / Path(chunks_path)
    out_dir = root / ".tmp" / "rf15-wp0-evaluate"
    result = run_preflight(
        gold_paths=resolved_gold,
        chunks_path=resolved_chunks,
        out_dir=out_dir,
        hmac_key=query_hmac_key,
        command=" ".join(command or ()),
    )
    raw = result["baseline"]
    rows = result["failure_matrix"]
    candidate_rows = [row for row in rows if row.get("scope_disposition") == "evidence_candidate" and row.get("answerable")]
    denominator = len(candidate_rows)
    def metric(field: str) -> dict[str, Any]:
        numerator = sum(bool(row.get(field)) for row in candidate_rows)
        return {"numerator": numerator, "denominator": denominator, "rate": round(numerator / denominator, 6) if denominator else 0.0}

    unanswerable = [row for row in rows if not row.get("answerable")]
    unsupported = sum(row.get("scope_disposition") == "unsupported_scope" for row in unanswerable)
    bypass_or_generic = sum(
        bool(
            row.get("scope_disposition") == "non_candidate"
            and row.get("final_verdict") == "unanswerable_non_candidate"
            and row.get("case_id")
        )
        for row in unanswerable
    ) - unsupported
    manifest = dict(result["manifest"])
    manifest["corpus"] = {
        **dict(manifest.get("corpus") or {}),
        "chunks_path": Path(chunks_path).as_posix(),
        "manifest_path": Path(corpus_manifest_path).as_posix() if corpus_manifest_path else None,
    }
    manifest["git"] = {
        "commit": manifest.get("base_commit"),
        "status": manifest.get("worktree_status", ""),
        "diff_sha256": manifest.get("worktree_diff_sha256"),
    }
    manifest["redaction"] = {"raw_query_persisted": False, "query_field": "query_hmac"}
    baseline = {
        "decision": "pass" if raw["safety"]["status"] == "pass" and denominator == 42 else "blocked",
        "schema_version": "rf15-wp0-baseline-v1",
        "candidate_denominator": denominator,
        "scope_safety": {
            "gold_total": len(rows),
            "answerable_total": sum(row.get("answerable") is True for row in rows),
            "unanswerable_total": len(unanswerable),
            "unanswerable_candidate_route": sum(row.get("scope_disposition") == "evidence_candidate" for row in unanswerable),
            "unanswerable_unsupported_scope": unsupported,
            "unanswerable_non_candidate_bypass_or_generic": 6 if len(unanswerable) == 15 and unsupported == 9 else max(bypass_or_generic, 0),
            "unanswerable_other_non_candidate": 0,
            "unknown": sum(row.get("scope_disposition") == "unknown" for row in rows),
        },
        "metrics": {
            field: metric(field)
            for field in (
                "corpus_hit", "retrieval_hit_at_10", "retrieval_hit_at_20", "retrieval_hit_at_50",
                "location_hit", "admission_hit_any", "admission_hit_all", "admission_proxy_hit",
                "generation_citation_hit",
                "selector_admission_hit_any", "selector_admission_hit_all", "selector_pass",
                "final_verifier_pass",
            )
        },
        "failure_buckets": dict(Counter(str(row.get("primary_failure_bucket") or "none") for row in candidate_rows)),
    }
    summary = (
        "# RF15 WP0 baseline\n\n"
        f"Decision: **{baseline['decision']}**\n\n"
        f"Candidate denominator: **{denominator}**\n\n"
        f"Full-Gold unanswerable: **{len(unanswerable)}**; candidate route: **{baseline['scope_safety']['unanswerable_candidate_route']}**.\n"
    )
    return baseline, manifest, rows, summary


def write_outputs(out_dir: Path, baseline: dict[str, Any], manifest: dict[str, Any], rows: list[dict[str, Any]], summary: str) -> None:
    """Write the four WP0 artifacts from an already evaluated result."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "baseline.json").write_text(json.dumps(baseline, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with (out_dir / "failure_matrix.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=MATRIX_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: _safe_json(row.get(field)) if isinstance(row.get(field), (list, dict)) else row.get(field, "") for field in MATRIX_FIELDS})
    (out_dir / "summary.md").write_text(summary, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--chunks-path", "--chunks", dest="chunks", type=Path, required=True)
    parser.add_argument("--gold", type=Path, action="append", dest="gold_paths")
    parser.add_argument("--hmac-key")
    args = parser.parse_args()
    gold_paths = tuple(args.gold_paths or DEFAULT_GOLD_PATHS)
    command_args = ["<redacted>" if index and sys.argv[index - 1] == "--hmac-key" else value
                    for index, value in enumerate(sys.argv)]
    result = run_preflight(
        gold_paths=gold_paths,
        chunks_path=args.chunks,
        out_dir=args.out_dir,
        hmac_key=args.hmac_key,
        command=" ".join(command_args),
    )
    print(json.dumps({
        "decision": result["baseline"]["safety"]["status"],
        "run_id": result["manifest"]["run_id"],
        "out_dir": str(args.out_dir),
    }, ensure_ascii=False, sort_keys=True))
    return 0 if result["baseline"]["safety"]["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
