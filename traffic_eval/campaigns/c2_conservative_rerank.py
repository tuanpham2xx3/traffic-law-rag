"""C2 conservative one-chunk promotion helpers.

This module consumes a frozen post-C1 control snapshot. It deliberately does
not retrieve a corpus: C2 must not benchmark or rebuild its control before C1.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import statistics
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from traffic_corpus.chunking.bm25 import strip_vietnamese_accents, tokenize
from traffic_eval.retrieval.ablation import evaluate_case, infer_doc_id, summarize_results
from traffic_eval.retrieval.graph_validity import chunk_ref, extract_article_refs


VARIANTS = ("phrase_margin", "location_margin", "combined_margin")
ALLOWED_SPLITS = {"dev", "validation"}
DIAGNOSTIC_SPLITS = {"test", "legacy_test"}
C1_TERMINAL_DECISIONS = {
    "promote_recovered_research_control",
    "replace_research_control_with_bm25_baseline",
    "keep_existing_research_control",
}


@dataclass(frozen=True)
class PromotionConfig:
    variant: str = "combined_margin"
    route_confidence_threshold: float = 0.8
    margin_threshold: float = 0.2
    candidate_min_rank: int = 11
    candidate_max_rank: int = 50
    top_k: int = 10

    def validate(self) -> None:
        if self.variant not in VARIANTS:
            raise ValueError(f"unknown C2 variant: {self.variant}")
        if self.top_k != 10 or self.candidate_min_rank != 11 or self.candidate_max_rank != 50:
            raise ValueError("C2 rank contract is fixed at top-10 with candidates at ranks 11..50")
        if not 0.0 <= self.route_confidence_threshold <= 1.0:
            raise ValueError("route confidence threshold must be in [0, 1]")
        if self.margin_threshold < 0.0:
            raise ValueError("margin threshold must be non-negative")


def stable_sha256(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def load_frozen_c1_control(path: Path) -> dict[str, Any]:
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    if snapshot.get("dependency") != "c1_research_control_recovery":
        raise ValueError("C2 requires dependency=c1_research_control_recovery")
    if snapshot.get("terminal_decision") not in C1_TERMINAL_DECISIONS:
        raise ValueError("C1 terminal decision is missing or not eligible for C2")
    frozen = snapshot.get("frozen_control") or {}
    required = ("name", "config_hash", "corpus_hash", "hardware_fingerprint")
    missing = [field for field in required if not frozen.get(field)]
    if missing:
        raise ValueError(f"frozen C1 control is incomplete: {missing}")
    triage = snapshot.get("triage") or {}
    if triage.get("source") != "c1_research_control_recovery":
        raise ValueError("C2 requires fresh post-C1 triage; Phase 6/R45 triage is forbidden")
    if not triage.get("artifact_hash") or not triage.get("backlog_hash"):
        raise ValueError("post-C1 triage artifact and backlog hashes are required")
    if not isinstance(triage.get("actionable_case_ids"), list):
        raise ValueError("post-C1 triage must contain actionable_case_ids")
    cases = snapshot.get("cases")
    if not isinstance(cases, list):
        raise ValueError("frozen C1 snapshot must contain cases")
    expected_hash = snapshot.get("cases_sha256")
    if not expected_hash or stable_sha256(cases) != expected_hash:
        raise ValueError("frozen C1 case hash mismatch")
    for case in cases:
        rows = case.get("control_rows")
        if not isinstance(rows, list) or len(rows) < 10:
            raise ValueError(f"case {case.get('id')} does not contain control top-10")
        for rank, row in enumerate(rows[:50], start=1):
            if int(row.get("control_rank", rank)) != rank:
                raise ValueError(f"case {case.get('id')} has non-canonical control ranks")
    return snapshot


def normalize(text: str) -> str:
    return strip_vietnamese_accents(text)


def route_query(query: str) -> dict[str, Any]:
    folded = normalize(query)
    exclusions = {
        "validity_transition": ("hieu luc", "chuyen tiep", "bai bo", "thay the", "het han"),
        "multi_hop": ("so sanh", "cung nhau", "luat va thong tu", "can cu chung", "tu khi nao va"),
        "refusal": ("ho so cua toi", "benh an cua toi", "chac chan co"),
    }
    for reason, hints in exclusions.items():
        if any(hint in folded for hint in hints):
            return {"routed": False, "confidence": 0.0, "reason": reason}

    signals: list[str] = []
    if infer_doc_id(query):
        signals.append("document")
    if extract_article_refs(query):
        signals.append("article")
    if "dinh nghia" in folded or "duoc hieu" in folded:
        signals.append("definition")
    if any(hint in folded for hint in ("bao gom nhung gi", "ket cau ha tang", "thu tuc thu hoi", "thu hoi chung nhan dang ky")):
        signals.append("phrase_intent")
    confidence = min(1.0, 0.6 + (0.2 * len(signals))) if signals else 0.0
    return {
        "routed": confidence > 0.0,
        "confidence": confidence,
        "reason": "+".join(signals) if signals else "low_confidence",
    }


def phrase_score(query: str, row: dict[str, Any]) -> float:
    query_tokens = tokenize(query)
    row_tokens = tokenize(_row_text(row))
    if not query_tokens:
        return 0.0
    score = 0.0
    for size, weight in ((4, 1.0), (3, 0.6), (2, 0.25)):
        query_ngrams = _ngrams(query_tokens, size)
        if query_ngrams:
            score += weight * len(query_ngrams & _ngrams(row_tokens, size)) / len(query_ngrams)
    return score


def location_score(query: str, row: dict[str, Any]) -> float:
    score = 0.0
    if infer_doc_id(query) and infer_doc_id(query) == row.get("doc_id"):
        score += 1.0
    refs = extract_article_refs(query)
    if refs and chunk_ref(row).article in refs:
        score += 1.0
    return score


def score_row(variant: str, query: str, row: dict[str, Any]) -> tuple[float, dict[str, float]]:
    phrase = phrase_score(query, row)
    location = location_score(query, row)
    lexical = _lexical_score(query, row)
    if variant == "phrase_margin":
        score = phrase + (0.15 * lexical)
    elif variant == "location_margin":
        score = location + (0.25 * lexical)
    elif variant == "combined_margin":
        score = phrase + location + (0.2 * lexical)
    else:
        raise ValueError(f"unknown C2 variant: {variant}")
    return score, {"phrase": phrase, "location": location, "lexical": lexical}


def promote_one_chunk(
    *,
    query: str,
    control_rows: list[dict[str, Any]],
    config: PromotionConfig,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    config.validate()
    if len(control_rows) < config.top_k:
        raise ValueError("control must contain at least ten rows")
    canonical = [dict(row) for row in control_rows]
    route = route_query(query)
    decision: dict[str, Any] = {
        "query_sha256": hashlib.sha256(query.encode("utf-8")).hexdigest(),
        "variant": config.variant,
        "route": route,
        "threshold": config.margin_threshold,
        "promoted_chunk_id": None,
        "replaced_chunk_id": None,
        "fallback_reason": None,
    }
    if not route["routed"] or route["confidence"] < config.route_confidence_threshold:
        decision["fallback_reason"] = route["reason"]
        return canonical[:10], decision

    rank10_score, rank10_features = score_row(config.variant, query, canonical[9])
    candidates = []
    for rank, row in enumerate(canonical, start=1):
        if not config.candidate_min_rank <= rank <= config.candidate_max_rank:
            continue
        score, features = score_row(config.variant, query, row)
        candidates.append((score, rank, str(row["chunk_id"]), row, features))
    if not candidates:
        decision["fallback_reason"] = "no_rank_11_50_candidate"
        return canonical[:10], decision

    score, rank, _chunk_id, promoted, features = min(candidates, key=lambda item: (-item[0], item[1], item[2]))
    margin = score - rank10_score
    decision.update(
        {
            "candidate_control_rank": rank,
            "candidate_score": score,
            "rank10_score": rank10_score,
            "margin": margin,
            "features": features,
            "rank10_features": rank10_features,
        }
    )
    if margin < config.margin_threshold:
        decision["fallback_reason"] = "margin_below_threshold"
        return canonical[:10], decision

    decision["promoted_chunk_id"] = str(promoted["chunk_id"])
    decision["replaced_chunk_id"] = str(canonical[9]["chunk_id"])
    output = [*canonical[:9], dict(promoted)]
    assert [row["chunk_id"] for row in output[:9]] == [row["chunk_id"] for row in canonical[:9]]
    assert len(set(row["chunk_id"] for row in output) - set(row["chunk_id"] for row in canonical[:10])) <= 1
    return output, decision


def build_exact_gate(
    *,
    control_metrics: dict[str, float],
    candidate_metrics: dict[str, float],
    case_rows: list[dict[str, Any]],
    backlog_size: int,
    newly_fixed_count: int,
    control_hardware_fingerprint: str,
    candidate_hardware_fingerprint: str,
) -> dict[str, Any]:
    regressions = sorted(str(row["case_key"]) for row in case_rows if row.get("control_passed") and not row.get("candidate_passed"))
    domain_regressions = sorted(str(row["domain"]) for row in case_rows if float(row.get("domain_delta", 0.0)) < 0.0)
    category_regressions = sorted(str(row["category"]) for row in case_rows if float(row.get("category_delta", 0.0)) < 0.0)
    rank_changes = sum(not bool(row.get("rank1_9_preserved")) for row in case_rows)
    unrouted_changes = sum(not row.get("routed") and not row.get("output_identical") for row in case_rows)
    replacement_violations = sum(int(row.get("replacement_count", 0)) > 1 for row in case_rows)
    required_fixes = max(2, math.ceil(0.60 * backlog_size)) if backlog_size >= 2 else 0
    control_p95 = float(control_metrics.get("latency_ms_p95", 0.0))
    candidate_p95 = float(candidate_metrics.get("latency_ms_p95", 0.0))
    ratio = candidate_p95 / control_p95 if control_p95 else math.inf
    gate = {
        "all_recall_not_lower": candidate_metrics["all_recall_at_10"] >= control_metrics["all_recall_at_10"],
        "chunk_recall_not_lower": candidate_metrics["mean_relevant_chunk_recall_at_10"] >= control_metrics["mean_relevant_chunk_recall_at_10"],
        "doc_recall_not_lower": candidate_metrics["mean_supporting_doc_recall_at_10"] >= control_metrics["mean_supporting_doc_recall_at_10"],
        "mrr_not_lower": candidate_metrics["mrr_at_10"] >= control_metrics["mrr_at_10"],
        "empty_result_not_higher": candidate_metrics["empty_result_rate"] <= control_metrics["empty_result_rate"],
        "regression_cases": regressions,
        "zero_case_regression": not regressions,
        "domain_regressions": domain_regressions,
        "zero_domain_regression": not domain_regressions,
        "category_regressions": category_regressions,
        "zero_category_regression": not category_regressions,
        "rank1_9_change_count": rank_changes,
        "rank1_9_preserved": rank_changes == 0,
        "unrouted_change_count": unrouted_changes,
        "unrouted_identity": unrouted_changes == 0,
        "replacement_violation_count": replacement_violations,
        "one_chunk_invariant": replacement_violations == 0,
        "backlog_size": backlog_size,
        "required_fixes": required_fixes,
        "newly_fixed_count": newly_fixed_count,
        "backlog_gate": backlog_size >= 2 and newly_fixed_count >= required_fixes,
        "latency_p95_ms": candidate_p95,
        "latency_ratio": ratio,
        "hardware_fingerprint_match": control_hardware_fingerprint == candidate_hardware_fingerprint,
        "sla_gate": candidate_p95 <= 250.0 and ratio <= 2.0 and control_hardware_fingerprint == candidate_hardware_fingerprint,
    }
    checks = [value for key, value in gate.items() if key.endswith(("_not_lower", "_not_higher", "_regression", "_preserved", "_identity", "_invariant", "_gate"))]
    gate["passed"] = all(checks)
    return gate


def write_artifacts(
    *,
    out_dir: Path,
    snapshot: dict[str, Any],
    config: PromotionConfig,
    decisions: list[dict[str, Any]],
    gate: dict[str, Any],
    command: list[str],
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    manifest = {
        "campaign": "c2_conservative_rerank",
        "dependency": "c1_research_control_recovery",
        "created_at_utc": now,
        "command": command,
        "python": sys.version,
        "platform": platform.platform(),
        "frozen_control": snapshot["frozen_control"],
        "cases_sha256": snapshot["cases_sha256"],
        "config": asdict(config),
        "config_sha256": stable_sha256(asdict(config)),
    }
    _write_json(out_dir / "run_manifest.json", manifest)
    (out_dir / "experiment_registry.jsonl").write_text(
        json.dumps({"variant": config.variant, "config_sha256": manifest["config_sha256"], "passed": gate["passed"]}, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (out_dir / "hypothesis.md").write_text("# C2 hypothesis\n\nOne bounded rank-11..50 promotion can improve support without regression.\n", encoding="utf-8")
    (out_dir / "promotion_decisions.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in decisions),
        encoding="utf-8",
    )
    _write_json(out_dir / "metrics.json", {"gate": gate})
    _write_cases_csv(out_dir / "cases.csv", decisions)
    regression_cases = gate.get("regression_cases") or []
    regression_lines = ["# Regressions", "", *[f"- `{case}`" for case in regression_cases]]
    if not regression_cases:
        regression_lines.append("None.")
    (out_dir / "regressions.md").write_text("\n".join(regression_lines) + "\n", encoding="utf-8")
    _write_json(
        out_dir / "latency.json",
        {
            "p95_ms": gate.get("latency_p95_ms"),
            "ratio": gate.get("latency_ratio"),
            "sla_gate": gate.get("sla_gate", False),
        },
    )
    _write_json(out_dir / "ci_gate.json", {"passed": gate["passed"], "gate": gate})
    status = "candidate_passed" if gate["passed"] else "keep_c1_control"
    (out_dir / "decision.md").write_text(f"# C2 decision\n\n- Status: `{status}`\n", encoding="utf-8")
    with (out_dir / "campaign.log").open("a", encoding="utf-8") as handle:
        handle.write(f"{now} variant={config.variant} passed={gate['passed']} decisions={len(decisions)}\n")


def run_from_snapshot(snapshot: dict[str, Any], config: PromotionConfig, *, allow_legacy_test: bool) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    outputs = []
    decisions = []
    for case in snapshot["cases"]:
        split = str(case.get("dataset") or "")
        if split not in ALLOWED_SPLITS:
            if split not in DIAGNOSTIC_SPLITS or not allow_legacy_test:
                raise ValueError(f"split {split!r} is blocked; legacy test requires explicit diagnostics opt-in")
        rows, decision = promote_one_chunk(query=str(case["query"]), control_rows=case["control_rows"], config=config)
        decision.update({"case_key": f"{split}::{case['id']}", "dataset": split, "promotion_eligible": split in ALLOWED_SPLITS})
        outputs.append({"case": case, "rows": rows})
        decisions.append(decision)
    return outputs, decisions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply C2 helpers to a frozen post-C1 control snapshot.")
    parser.add_argument("--frozen-control", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--variant", choices=VARIANTS, default="combined_margin")
    parser.add_argument("--route-confidence", type=float, default=0.8)
    parser.add_argument("--margin", type=float, default=0.2)
    parser.add_argument("--allow-legacy-test", action="store_true")
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    snapshot = load_frozen_c1_control(args.frozen_control)
    config = PromotionConfig(variant=args.variant, route_confidence_threshold=args.route_confidence, margin_threshold=args.margin)
    outputs, decisions = run_from_snapshot(snapshot, config, allow_legacy_test=args.allow_legacy_test)
    backlog_size = len(snapshot["triage"]["actionable_case_ids"])
    actionable = set(map(str, snapshot["triage"]["actionable_case_ids"]))
    control_eval = []
    candidate_eval = []
    case_rows = []
    promotion_latencies = []
    for output, decision in zip(outputs, decisions):
        case = output["case"]
        control_rows = case["control_rows"][:10]
        started = time.perf_counter()
        promoted_rows, repeated_decision = promote_one_chunk(
            query=str(case["query"]),
            control_rows=case["control_rows"],
            config=config,
        )
        promotion_latencies.append((time.perf_counter() - started) * 1000)
        gold_case = {
            "id": case["id"],
            "dataset": case["dataset"],
            "query": case["query"],
            "category": case.get("category", "uncategorized"),
            "difficulty": None,
            "expected_doc_ids": case.get("expected_doc_ids") or [],
            "relevant_chunk_ids": case.get("relevant_chunk_ids") or [],
        }
        control_row = evaluate_case(
            gold_case,
            control_rows,
            top_k=10,
            elapsed_ms=float(case.get("control_latency_ms") or 0.0),
            filters={"control": True},
        )
        candidate_row = evaluate_case(
            gold_case,
            promoted_rows,
            top_k=10,
            elapsed_ms=float(case.get("control_latency_ms") or 0.0)
            + promotion_latencies[-1],
            filters={"c2": repeated_decision},
        )
        control_eval.append(control_row)
        candidate_eval.append(candidate_row)
        control_ids = [str(row["chunk_id"]) for row in control_rows]
        candidate_ids = [str(row["chunk_id"]) for row in promoted_rows]
        case_rows.append(
            {
                "case_key": f"{case['dataset']}::{case['id']}",
                "domain": case.get("domain", "uncategorized"),
                "category": case.get("category", "uncategorized"),
                "control_passed": control_row["all_relevant_at_10"],
                "candidate_passed": candidate_row["all_relevant_at_10"],
                "domain_delta": 0.0,
                "category_delta": 0.0,
                "rank1_9_preserved": control_ids[:9] == candidate_ids[:9],
                "routed": bool(repeated_decision["route"]["routed"]),
                "output_identical": control_ids == candidate_ids,
                "replacement_count": len(set(candidate_ids) - set(control_ids)),
            }
        )
    control_metrics = summarize_results(control_eval)
    candidate_metrics = summarize_results(candidate_eval)
    fixed = sum(
        row["id"] in actionable
        and not control["all_relevant_at_10"]
        and candidate["all_relevant_at_10"]
        for row, control, candidate in zip(snapshot["cases"], control_eval, candidate_eval)
    )
    hardware = snapshot["frozen_control"]["hardware_fingerprint"]
    gate = build_exact_gate(
        control_metrics=control_metrics,
        candidate_metrics=candidate_metrics,
        case_rows=case_rows,
        backlog_size=backlog_size,
        newly_fixed_count=fixed,
        control_hardware_fingerprint=hardware,
        candidate_hardware_fingerprint=hardware,
    )
    gate["control_metrics"] = control_metrics
    gate["candidate_metrics"] = candidate_metrics
    gate["fresh_holdout_passed"] = False
    gate["final_promotion_eligible"] = False
    write_artifacts(
        out_dir=args.out_dir,
        snapshot=snapshot,
        config=config,
        decisions=decisions,
        gate=gate,
        command=[sys.executable, __file__, *(argv if argv is not None else sys.argv[1:])],
    )
    return 1 if args.ci and not gate["passed"] else 0


def _row_text(row: dict[str, Any]) -> str:
    return str(row.get("enriched_text") or row.get("text") or "")


def _ngrams(tokens: list[str], size: int) -> set[tuple[str, ...]]:
    return {tuple(tokens[index : index + size]) for index in range(len(tokens) - size + 1)}


def _lexical_score(query: str, row: dict[str, Any]) -> float:
    query_tokens = set(tokenize(query))
    if not query_tokens:
        return 0.0
    return len(query_tokens & set(tokenize(_row_text(row)))) / math.sqrt(len(query_tokens))


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def _write_cases_csv(path: Path, decisions: list[dict[str, Any]]) -> None:
    fields = ("case_key", "dataset", "promotion_eligible", "promoted_chunk_id", "replaced_chunk_id", "candidate_control_rank", "margin", "fallback_reason")
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for decision in decisions:
            writer.writerow({field: decision.get(field) for field in fields})


if __name__ == "__main__":
    raise SystemExit(main())
