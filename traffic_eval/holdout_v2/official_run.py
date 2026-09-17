"""Fail-closed one-shot gate for a sealed holdout; benchmark adapters are explicit."""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping

import yaml

from traffic_eval.holdout_v2.freeze import DEFAULT_PROTOCOL, verify_frozen_bundle


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _file_digest(path: Path) -> str:
    """Stable digest of a file or a vector-cache tree, including relative names."""
    if path.is_file():
        return _sha(path)
    if not path.is_dir():
        raise ValueError("fingerprint path missing")
    files = sorted(p for p in path.rglob("*") if p.is_file())
    if not files:
        raise ValueError("empty fingerprint directory")
    digest = hashlib.sha256()
    for file in files:
        digest.update(file.relative_to(path).as_posix().encode("utf-8"))
        digest.update(bytes.fromhex(_sha(file)))
    return digest.hexdigest()


def _atomic_json(path: Path, value: Mapping) -> None:
    fd, staged = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            json.dump(value, output, ensure_ascii=False, sort_keys=True)
            output.flush()
            os.fsync(output.fileno())
        os.replace(staged, path)
    finally:
        if os.path.exists(staged):
            os.unlink(staged)


def preflight_official_run(bundle_dir, current_config: Mapping,
                           *, expected_manifest_sha256: str | None = None,
                           expected_vector_cache_sha256: str | None = None) -> dict:
    root = Path(bundle_dir)
    errors = []
    if not expected_manifest_sha256 or len(expected_manifest_sha256) != 64:
        errors.append("external_manifest_anchor_required")
    if (root / "official-run").exists():
        errors.append("official_run_already_exists")
    if not errors:
        verified = verify_frozen_bundle(root, expected_manifest_sha256=expected_manifest_sha256)
        if not verified["passed"]:
            errors.extend(verified.get("errors", ["bundle_verification_failed"]))
    try:
        manifest = json.loads((root / "frozen" / "manifest.json").read_text(encoding="utf-8"))
        protocol = json.loads((root / "frozen" / "protocol.json").read_text(encoding="utf-8"))
        if _sha(root / "frozen" / "manifest.json") != expected_manifest_sha256:
            errors.append("external_manifest_anchor_mismatch")
        if manifest.get("official_run_count") != 0:
            errors.append("run_count_nonzero")
        if protocol != DEFAULT_PROTOCOL:
            errors.append("protocol_mismatch")
        for key in ("candidate_variant", "retrieval_top_k", "context_chunks", "context_chars",
                    "answer_model", "temperature", "individual_retry_allowed"):
            if current_config.get(key) != protocol.get(key):
                errors.append(f"config_mismatch:{key}")
        if current_config.get("individual_retry_allowed") is not False:
            errors.append("targeted_retry_forbidden")
        vector_path = Path(current_config["vector_cache_path"])
        vector = _file_digest(vector_path)
        if not expected_vector_cache_sha256 or vector != expected_vector_cache_sha256 or \
                manifest.get("vector_cache_sha256") != vector:
            errors.append("vector_cache_fingerprint_mismatch")
        corpus_path = Path(current_config["corpus_path"])
        if _file_digest(corpus_path) != manifest.get("corpus_sha256") or \
                str(corpus_path.resolve()) != manifest.get("source_paths", {}).get("corpus"):
            errors.append("corpus_fingerprint_mismatch")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        errors.append(f"invalid_bundle:{type(exc).__name__}")
    return {"allowed": not errors, "decision": "READY" if not errors else "INVALID_PROTOCOL",
            "errors": errors}


def classify_decision(metrics: Mapping[str, float], thresholds: Mapping[str, float]) -> str:
    if set(thresholds) - set(metrics) or not thresholds:
        return "INVALID_PROTOCOL"
    try:
        if any(not isinstance(v, (float, int)) or not math.isfinite(v) for v in metrics.values()):
            return "INVALID_PROTOCOL"
        if metrics["api_error_rate"] > thresholds["api_error_rate"]:
            return "INVALID_INFRASTRUCTURE_RUN"
        for key, limit in thresholds.items():
            actual = metrics[key]
            if key in {"api_error_rate", "retrieval_latency_ms_p95", "answer_latency_ms_p95",
                       "unsupported_decisive_claim_count"}:
                if actual > limit:
                    return "FAIL_QUALITY"
            elif actual < limit:
                return "FAIL_QUALITY"
        return "PASS_DEMO_CANDIDATE"
    except (KeyError, TypeError):
        return "INVALID_PROTOCOL"


def score_case_reports(holdout_path: Path, report: Mapping, protocol: Mapping) -> dict:
    """Derive every gate from complete bound per-case rows, never adapter aggregates."""
    cases = yaml.safe_load(holdout_path.read_text(encoding="utf-8"))["cases"]
    if len(cases) != 60 or len({c["id"] for c in cases}) != 60:
        raise ValueError("frozen case coverage invalid")
    expected = {c["id"]: c for c in cases}
    retrieval = report["retrieval_rows"]
    answers = report["answer_rows"]
    for rows in (retrieval, answers):
        if not isinstance(rows, list) or len(rows) != 60 or {r["case_id"] for r in rows} != set(expected):
            raise ValueError("report case coverage mismatch")
    if report.get("candidate_variant") != protocol["candidate_variant"] or \
            report.get("answer_model") != protocol["answer_model"] or \
            report.get("individual_retry_allowed") is not False:
        raise ValueError("report provenance mismatch")
    retrieval_by_id = {r["case_id"]: r for r in retrieval}
    answer_by_id = {r["case_id"]: r for r in answers}
    if len(retrieval_by_id) != 60 or len(answer_by_id) != 60:
        raise ValueError("duplicate report case")
    grouped = defaultdict(list)
    any_hits = []
    relevant_recalls = []
    document_hits = []
    faithful = []
    citation_hits = []
    fact_coverage = []
    acknowledgements = []
    unsupported = 0
    retrieval_latency = []
    answer_latency = []
    api_errors = []
    for case_id, case in expected.items():
        r, a = retrieval_by_id[case_id], answer_by_id[case_id]
        if r.get("variant") != protocol["candidate_variant"] or a.get("model_id") != protocol["answer_model"] \
                or r.get("retrieval_call_count") != 1 or a.get("answer_call_count") != 1:
            raise ValueError("per-case execution provenance mismatch")
        retrieved = r["retrieved_citations"]
        cited = a["citations"]
        if not isinstance(retrieved, list) or not isinstance(cited, list) or len(retrieved) > protocol["retrieval_top_k"]:
            raise ValueError("invalid retrieved/cited list")
        relevant = set(case.get("relevant_chunk_ids") or case["expected_citations"])
        if not relevant:
            raise ValueError("missing relevant chunks")
        hit = bool(relevant.intersection(retrieved))
        any_hits.append(hit)
        grouped[case["question_type"]].append(hit)
        relevant_recalls.append(len(relevant.intersection(retrieved)) / len(relevant))
        documents = {v.split("::")[0] for v in relevant}
        retrieved_documents = {v.split("::")[0] for v in retrieved}
        document_hits.append(bool(documents.intersection(retrieved_documents)))
        faithful.append(set(cited).issubset(set(retrieved)) and bool(a["citation_faithful"]))
        citation_hits.append(bool(set(cited).intersection(case["expected_citations"])))
        coverage = a["required_fact_coverage"]
        if not isinstance(coverage, (int, float)) or not 0 <= coverage <= 1:
            raise ValueError("invalid fact coverage")
        fact_coverage.append(coverage)
        if case["question_type"] == "insufficient_context":
            acknowledgements.append(bool(a["insufficient_context_acknowledged"]))
        unsupported += int(bool(a["unsupported_decisive_claim"]))
        retrieval_latency.append(float(r["latency_ms"]))
        answer_latency.append(float(a["latency_ms"]))
        api_errors.append(bool(a["api_error"]))
    if len(grouped) != 6 or len(acknowledgements) != 6 or any(v < 0 or not math.isfinite(v) for v in retrieval_latency + answer_latency):
        raise ValueError("invalid groups or latency")
    def rate(values):
        return sum(values) / len(values)
    def p95(values):
        ordered = sorted(values)
        return ordered[round((len(ordered) - 1) * .95)]
    metrics = {"any_recall_at_10": rate(any_hits),
               "mean_relevant_chunk_recall_at_10": rate(relevant_recalls),
               "supporting_doc_recall_at_10": rate(document_hits),
               "per_group_any_recall_at_10": min(rate(v) for v in grouped.values()),
               "citation_faithfulness_rate": rate(faithful),
               "expected_citation_hit_rate": rate(citation_hits),
               "mean_required_fact_coverage": rate(fact_coverage),
               "insufficient_context_ack_rate": rate(acknowledgements),
               "unsupported_decisive_claim_count": unsupported,
               "retrieval_latency_ms_p95": p95(retrieval_latency),
               "answer_latency_ms_p95": p95(answer_latency),
               "api_error_rate": rate(api_errors)}
    return {"metrics": metrics, "group_counts": {k: len(v) for k, v in grouped.items()},
            "case_count": 60}


def run_official(bundle_dir, *, current_config: Mapping, expected_manifest_sha256: str,
                 expected_vector_cache_sha256: str | None = None,
                 benchmark: Callable[[Path], Mapping] | None = None) -> dict:
    """Reserve before executing. A crash leaves a consumed reservation, never a retry slot."""
    root = Path(bundle_dir)
    check = preflight_official_run(root, current_config,
                                   expected_manifest_sha256=expected_manifest_sha256,
                                   expected_vector_cache_sha256=expected_vector_cache_sha256)
    if not check["allowed"]:
        return check
    if benchmark is None:
        return {"allowed": False, "decision": "INVALID_PROTOCOL", "errors": ["benchmark_adapter_required"]}
    run_dir = root / "official-run"
    try:
        run_dir.mkdir(exist_ok=False)
    except FileExistsError:
        return {"allowed": False, "decision": "INVALID_PROTOCOL", "errors": ["official_run_already_exists"]}
    started = _now()
    reservation = {"manifest_sha256": expected_manifest_sha256, "started_at": started,
                   "official_run_count": 1, "state": "reserved"}
    _atomic_json(run_dir / "reservation.json", reservation)
    protocol = json.loads((root / "frozen" / "protocol.json").read_text(encoding="utf-8"))
    try:
        result = benchmark(root / "frozen" / "holdout.yaml")
        scored = score_case_reports(root / "frozen" / "holdout.yaml", result, protocol)
        metrics = scored["metrics"]
        decision = classify_decision(metrics, protocol["thresholds"])
        if _file_digest(Path(current_config["vector_cache_path"])) != expected_vector_cache_sha256 or \
                _file_digest(Path(current_config["corpus_path"])) != json.loads(
                    (root / "frozen" / "manifest.json").read_text(encoding="utf-8"))["corpus_sha256"]:
            metrics = {}
            decision = "INVALID_PROTOCOL"
    except Exception:
        metrics = {}
        decision = "INVALID_PROTOCOL"
    payload = {"decision": decision, "metrics": metrics,
               "manifest_sha256": expected_manifest_sha256,
               "holdout_sha256": _sha(root / "frozen" / "holdout.yaml") if (root / "frozen" / "holdout.yaml").exists() else None,
               "model": protocol.get("answer_model"), "started_at": started, "ended_at": _now(),
               "official_run_count": 1, "exit_code": 0 if decision == "PASS_DEMO_CANDIDATE" else 1}
    _atomic_json(run_dir / "decision.json", {"decision": decision, "metrics": metrics})
    _atomic_json(run_dir / "receipt.json", payload)
    return {"allowed": True, **payload}
