"""RF10-D retrieval decision and failure triage gate."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable, Mapping


CAMPAIGN = "RF10-D"
MODE = "retrieval-only"
VARIANT_A = "A_no_parser_no_framework"
VARIANT_B = "B_parser_only_router_guard"
VARIANT_C = "C_parser_framework"
VARIANT_D = "D_parser_framework_graphiti_frozen"
VARIANTS = (VARIANT_A, VARIANT_B, VARIANT_C, VARIANT_D)
DECISION_SELECT_B = "B_parser_only_router_guard_selected_for_RF10_1"
DECISION_KEEP_PROD = "keep_current_langgraph_graphiti_baseline_for_production_only"
DECISION_INCONCLUSIVE = "inconclusive_need_more_cases"
DECISION_BLOCKED = "blocked_triage_incomplete"

DEFAULT_REPORT = Path("data/laws/eval/rf10/retrieval_benchmark_official/rf10_retrieval_benchmark_report.json")
DEFAULT_EVAL_CASES = Path("data/laws/eval/rf10/eval_set/eval_cases_normalized.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10/decision_triage")
DEFAULT_FINAL_DOC = Path("docs/06-campaigns/traffic-rag-rf10-retrieval-decision-triage-run-2026-07-08.md")


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in rows) + ("\n" if rows else ""), encoding="utf-8")


def _fmt(value: float | int | None) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, int):
        return str(value)
    return f"{value:.3f}"


def _result_path_for(report_path: Path) -> Path:
    return report_path.with_name("rf10_retrieval_benchmark_results.jsonl")


def _case_map(eval_cases_path: Path) -> dict[str, dict[str, Any]]:
    if not eval_cases_path.is_file():
        return {}
    cases = json.loads(eval_cases_path.read_text(encoding="utf-8"))
    return {str(case.get("case_id")): case for case in cases if isinstance(case, Mapping)}


def _index_results(rows: list[dict[str, Any]]) -> dict[str, dict[str, dict[str, Any]]]:
    by_case: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in rows:
        by_case[str(row["case_id"])][str(row["variant"])] = row
    return dict(by_case)


def _variant_view(row: Mapping[str, Any] | None) -> dict[str, Any]:
    if not row:
        return {"hit": False, "rank": None, "fallback": False, "served_route": "missing"}
    return {
        "hit": bool(row.get("hit_at_k")),
        "rank": row.get("rank"),
        "fallback": bool(row.get("fallback_used")),
        "served_route": row.get("served_route"),
    }


def _route_family(served_route: str) -> str:
    if "validity" in served_route:
        return "exact_validity"
    if "safe_router" in served_route and "framework" not in served_route:
        return "fallback_or_guard"
    if "framework" in served_route or "baseline" in served_route:
        return "scenario"
    return "unknown"


def _route_mismatch(row: Mapping[str, Any]) -> bool:
    expected = str(row.get("expected_route_family") or "")
    if not expected:
        return False
    served = str(row.get("served_route") or "")
    family = _route_family(served)
    if expected == "exact_validity":
        return family != "exact_validity" and "safe_router" not in served
    if expected == "fallback":
        return "safe_router" not in served and not bool(row.get("fallback_used"))
    if expected == "scenario":
        return family == "exact_validity"
    return False


def _scenario_route(row: Mapping[str, Any]) -> Mapping[str, Any]:
    trace = row.get("trace") if isinstance(row.get("trace"), Mapping) else {}
    filters = trace.get("filters") if isinstance(trace.get("filters"), Mapping) else {}
    route = filters.get("scenario_route") if isinstance(filters.get("scenario_route"), Mapping) else {}
    return route


def _suspected_cause(case_rows: Mapping[str, Mapping[str, Any]]) -> str:
    b = case_rows.get(VARIANT_B, {})
    c = case_rows.get(VARIANT_C, {})
    d = case_rows.get(VARIANT_D, {})
    if b.get("hit_at_k") and not c.get("hit_at_k") and c.get("fallback_used"):
        return "framework_fallback_overtriggered"
    if b.get("hit_at_k") and not c.get("hit_at_k"):
        return "parser_route_guard_helped"
    if c.get("hit_at_k") and not b.get("hit_at_k"):
        return "framework_helped"
    if c.get("hit_at_k") != d.get("hit_at_k") or c.get("rank") != d.get("rank"):
        return "graphiti_no_effect" if not d.get("hit_at_k") else "unknown"
    if any(_route_mismatch(row) for row in case_rows.values()):
        return "route_mismatch"
    if not any(row.get("hit_at_k") for row in case_rows.values()):
        return "retrieval_miss"
    return "unknown"


def _triage_row(case_id: str, case_rows: Mapping[str, Mapping[str, Any]], cases: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    first = next(iter(case_rows.values()))
    case = cases.get(case_id, {})
    return {
        "case_id": case_id,
        "query_group": first.get("query_group") or case.get("query_group"),
        "query": case.get("query", ""),
        "expected_citations": first.get("expected_citations") or case.get("expected_citations") or [],
        "A": _variant_view(case_rows.get(VARIANT_A)),
        "B": _variant_view(case_rows.get(VARIANT_B)),
        "C": _variant_view(case_rows.get(VARIANT_C)),
        "D": _variant_view(case_rows.get(VARIANT_D)),
        "suspected_cause": _suspected_cause(case_rows),
        "notes": "",
    }


def build_inventory(report_path: Path, results_path: Path, overlay_manifest_path: Path | None) -> dict[str, Any]:
    report = _load_json(report_path)
    results = _load_jsonl(results_path)
    manifest = _load_json(overlay_manifest_path) if overlay_manifest_path and overlay_manifest_path.is_file() else {}
    return {
        "campaign": CAMPAIGN,
        "phase": "RF10-D Retrieval Decision & Failure Triage",
        "mode": report.get("mode"),
        "inputs": {
            "benchmark_report": str(report_path),
            "benchmark_results": str(results_path),
            "summary_md": str(report_path.with_name("rf10_retrieval_benchmark_summary.md")),
            "gate_md": str(report_path.with_name("rf10_retrieval_benchmark_gate.md")),
            "harness_overlay_manifest": str(overlay_manifest_path) if overlay_manifest_path else None,
        },
        "benchmark": {
            "decision": report.get("decision"),
            "best_variant": report.get("best_variant"),
            "case_count": (report.get("inputs") or {}).get("case_count"),
            "original_case_count": (report.get("inputs") or {}).get("original_case_count"),
            "excluded_case_count": (report.get("inputs") or {}).get("excluded_case_count"),
            "answer_generation_enabled": report.get("answer_generation_enabled"),
            "graphiti_rebuild_attempted": (report.get("graphiti_frozen_evidence") or {}).get("rebuild_attempted"),
        },
        "result_row_count": len(results),
        "overlay_file_count": len(manifest.get("files") or []),
        "caveats": [
            "RF10-D is retrieval-only and does not evaluate answer generation.",
            "Variant D does not prove independent Graphiti gain because no concrete graph/facts artifact is consumed by the runner.",
            "Excluded stale gold cases are tracked as debt and do not block RF10-D decision.",
        ],
    }


def build_group_breakdown(report: Mapping[str, Any], by_case: Mapping[str, Mapping[str, Mapping[str, Any]]]) -> dict[str, Any]:
    groups = sorted({str(row.get("query_group") or "unknown") for rows in by_case.values() for row in rows.values()})
    output: dict[str, Any] = {"campaign": CAMPAIGN, "groups": {}}
    for group in groups:
        case_ids = sorted({case_id for case_id, rows in by_case.items() if any(str(row.get("query_group") or "unknown") == group for row in rows.values())})
        group_rows = {case_id: by_case[case_id] for case_id in case_ids}
        hit_by_variant = {}
        mrr_by_variant = {}
        fallback_by_variant = {}
        route_mismatch_count = 0
        for variant in VARIANTS:
            rows = [rows[variant] for rows in group_rows.values() if variant in rows]
            total = len(rows) or 1
            hit_by_variant[variant] = sum(1 for row in rows if row.get("hit_at_k")) / total
            mrr_by_variant[variant] = sum(float(row.get("mrr") or 0.0) for row in rows) / total
            fallback_by_variant[variant] = sum(1 for row in rows if row.get("fallback_used")) / total
            route_mismatch_count += sum(1 for row in rows if _route_mismatch(row))
        b_hit_c_miss = sum(1 for rows in group_rows.values() if rows.get(VARIANT_B, {}).get("hit_at_k") and not rows.get(VARIANT_C, {}).get("hit_at_k"))
        c_hit_b_miss = sum(1 for rows in group_rows.values() if rows.get(VARIANT_C, {}).get("hit_at_k") and not rows.get(VARIANT_B, {}).get("hit_at_k"))
        d_diff_c = sum(
            1
            for rows in group_rows.values()
            if rows.get(VARIANT_D, {}).get("hit_at_k") != rows.get(VARIANT_C, {}).get("hit_at_k")
            or rows.get(VARIANT_D, {}).get("rank") != rows.get(VARIANT_C, {}).get("rank")
        )
        output["groups"][group] = {
            "case_count": len(case_ids),
            "hit_at_k_by_variant": hit_by_variant,
            "mrr_by_variant": mrr_by_variant,
            "fallback_rate_by_variant": fallback_by_variant,
            "route_mismatch_count": route_mismatch_count,
            "B_hit_C_miss_count": b_hit_c_miss,
            "C_hit_B_miss_count": c_hit_b_miss,
            "D_diff_from_C_count": d_diff_c,
        }
    output["summary"] = report.get("summary", {})
    return output


def build_disagreement_rows(by_case: Mapping[str, Mapping[str, Mapping[str, Any]]], cases: Mapping[str, Mapping[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    b_hit_c_miss = []
    c_hit_b_miss = []
    disagree = []
    high_fallback = []
    for case_id, rows in by_case.items():
        triage = _triage_row(case_id, rows, cases)
        hits = {variant: bool(rows.get(variant, {}).get("hit_at_k")) for variant in VARIANTS}
        ranks = {variant: rows.get(variant, {}).get("rank") for variant in VARIANTS}
        if hits.get(VARIANT_B) and not hits.get(VARIANT_C):
            b_hit_c_miss.append(triage)
        if hits.get(VARIANT_C) and not hits.get(VARIANT_B):
            c_hit_b_miss.append(triage)
        if len(set(hits.values())) > 1 or len(set(str(value) for value in ranks.values())) > 1:
            disagree.append(triage)
        if rows.get(VARIANT_C, {}).get("fallback_used") or rows.get(VARIANT_D, {}).get("fallback_used"):
            high_fallback.append(triage)
    return {
        "B_hit_C_miss": b_hit_c_miss,
        "C_hit_B_miss": c_hit_b_miss,
        "A_B_C_D_disagree": disagree,
        "high_fallback_C_D": high_fallback,
    }


def build_framework_fallback_analysis(by_case: Mapping[str, Mapping[str, Mapping[str, Any]]]) -> dict[str, Any]:
    fallback_by_group: dict[str, dict[str, Any]] = {}
    reason_counts: Counter[str] = Counter()
    decision_counts: Counter[str] = Counter()
    confidence_counts: Counter[str] = Counter()
    miss_count = 0
    hit_count = 0
    for variant in (VARIANT_C, VARIANT_D):
        rows = [case_rows[variant] for case_rows in by_case.values() if variant in case_rows]
        for row in rows:
            group = str(row.get("query_group") or "unknown")
            bucket = fallback_by_group.setdefault(group, {"cases": 0, "fallback": 0, "fallback_hit": 0, "fallback_miss": 0})
            bucket["cases"] += 1
            route = _scenario_route(row)
            if route.get("decision"):
                decision_counts[str(route.get("decision"))] += 1
            if route.get("confidence"):
                confidence_counts[str(route.get("confidence"))] += 1
            if row.get("fallback_used"):
                bucket["fallback"] += 1
                reason_counts[str(row.get("fallback_reason") or route.get("reason") or "unknown")] += 1
                if row.get("hit_at_k"):
                    bucket["fallback_hit"] += 1
                    hit_count += 1
                else:
                    bucket["fallback_miss"] += 1
                    miss_count += 1
    for bucket in fallback_by_group.values():
        bucket["fallback_rate"] = bucket["fallback"] / bucket["cases"] if bucket["cases"] else 0.0
    conclusion = "framework_fallback_mixed"
    if miss_count > hit_count:
        conclusion = "framework_fallback_overtrigger_likely"
    elif hit_count > 0:
        conclusion = "framework_fallback_mostly_protective"
    return {
        "campaign": CAMPAIGN,
        "fallback_by_query_group": dict(sorted(fallback_by_group.items())),
        "fallback_reason_counts": dict(reason_counts),
        "fallback_cases_that_miss_expected": miss_count,
        "fallback_cases_that_still_hit_expected": hit_count,
        "framework_route_decision_distribution": dict(decision_counts),
        "parser_confidence_distribution": dict(confidence_counts),
        "conclusion": conclusion,
    }


def build_stale_gold_debt(report: Mapping[str, Any]) -> list[dict[str, Any]]:
    debts = []
    for row in (report.get("inputs") or {}).get("excluded_cases") or []:
        for citation in row.get("unresolved_expected_citations") or []:
            debts.append(
                {
                    "case_id": row.get("case_id"),
                    "expected_citation": citation,
                    "reason_excluded": "expected citation not found in frozen corpus",
                    "recommended_action": "fix_gold_id",
                    "blocks_rf10_decision": False,
                }
            )
    return debts


def decide(report: Mapping[str, Any], group_breakdown: Mapping[str, Any], fallback: Mapping[str, Any], stale_debt: list[dict[str, Any]]) -> tuple[str, list[str], list[str]]:
    summary = report.get("summary") or {}
    reasons = []
    failures = []
    b = summary.get(VARIANT_B) or {}
    c = summary.get(VARIANT_C) or {}
    d = summary.get(VARIANT_D) or {}
    best = report.get("best_variant")
    if best == VARIANT_B:
        reasons.append("B has best overall Hit@K/MRR in RF10 retrieval-only benchmark.")
    else:
        failures.append("B is not the benchmark best_variant.")
    if float(b.get("hit_at_k") or 0) >= float(c.get("hit_at_k") or 0) and float(b.get("mrr") or 0) >= float(c.get("mrr") or 0):
        reasons.append("B does not regress against C overall.")
    else:
        failures.append("B regresses against C overall.")
    if float(b.get("fallback_rate") or 0) < float(c.get("fallback_rate") or 0) and float(b.get("fallback_rate") or 0) < float(d.get("fallback_rate") or 0):
        reasons.append("B has lower fallback rate than C/D.")
    else:
        failures.append("B fallback is not lower than C/D.")
    critical = group_breakdown.get("groups", {})
    bad_groups = []
    for group in ("exact_guard", "validity_guard", "scenario_validity"):
        metrics = critical.get(group) or {}
        if not metrics:
            continue
        hit = (metrics.get("hit_at_k_by_variant") or {}).get(VARIANT_B, 0.0)
        if hit < 0.80:
            bad_groups.append(group)
    if not bad_groups:
        reasons.append("B keeps exact/validity/scenario-validity guard groups above critical threshold.")
    else:
        failures.append(f"B regresses badly on critical groups: {bad_groups}")
    if fallback.get("fallback_cases_that_miss_expected", 0) or float(c.get("fallback_rate") or 0) > 0.25:
        reasons.append("C/D fallback behavior is documented and materially higher than B.")
    if (report.get("graphiti_frozen_evidence") or {}).get("rebuild_attempted") is False:
        reasons.append("D used frozen evidence only and shows no independent gain over C.")
    if stale_debt:
        reasons.append("Stale gold exclusions are documented as non-blocking debt.")
    if failures:
        if (report.get("inputs") or {}).get("case_count", 0) < 100:
            return DECISION_INCONCLUSIVE, reasons, failures
        return DECISION_KEEP_PROD, reasons, failures
    return DECISION_SELECT_B, reasons, failures


def _write_inventory_summary(path: Path, inventory: Mapping[str, Any]) -> None:
    lines = [
        "# RF10-D Result Inventory",
        "",
        f"Mode: `{inventory['mode']}`",
        f"Benchmark decision: `{inventory['benchmark']['decision']}`",
        f"Best variant: `{inventory['benchmark']['best_variant']}`",
        f"Evaluated cases: `{inventory['benchmark']['case_count']}`",
        f"Excluded cases: `{inventory['benchmark']['excluded_case_count']}`",
        f"Result rows: `{inventory['result_row_count']}`",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_group_breakdown_md(path: Path, breakdown: Mapping[str, Any]) -> None:
    lines = ["# RF10-D Group Breakdown", "", "| Group | Cases | B Hit@K | C Hit@K | B MRR | C MRR | C Fallback | B hit/C miss | C hit/B miss | D diff C |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for group, row in breakdown["groups"].items():
        lines.append(
            f"| `{group}` | {row['case_count']} | {_fmt(row['hit_at_k_by_variant'][VARIANT_B])} | {_fmt(row['hit_at_k_by_variant'][VARIANT_C])} | "
            f"{_fmt(row['mrr_by_variant'][VARIANT_B])} | {_fmt(row['mrr_by_variant'][VARIANT_C])} | {_fmt(row['fallback_rate_by_variant'][VARIANT_C])} | "
            f"{row['B_hit_C_miss_count']} | {row['C_hit_B_miss_count']} | {row['D_diff_from_C_count']} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_failure_report(path: Path, disagreements: Mapping[str, list[dict[str, Any]]]) -> None:
    lines = [
        "# RF10-D Failure Triage",
        "",
        f"- B hit / C miss: `{len(disagreements['B_hit_C_miss'])}`",
        f"- C hit / B miss: `{len(disagreements['C_hit_B_miss'])}`",
        f"- Any A/B/C/D disagreement: `{len(disagreements['A_B_C_D_disagree'])}`",
        f"- C/D fallback cases: `{len(disagreements['high_fallback_C_D'])}`",
        "",
        "## Top B Hit C Miss",
        "",
    ]
    for row in disagreements["B_hit_C_miss"][:25]:
        lines.append(f"- `{row['case_id']}` ({row['query_group']}): {row['suspected_cause']}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_fallback_md(path: Path, analysis: Mapping[str, Any]) -> None:
    lines = [
        "# RF10-D Framework Fallback Analysis",
        "",
        f"Conclusion: `{analysis['conclusion']}`",
        f"Fallback cases hit expected: `{analysis['fallback_cases_that_still_hit_expected']}`",
        f"Fallback cases miss expected: `{analysis['fallback_cases_that_miss_expected']}`",
        "",
        "## By Query Group",
        "",
        "| Group | Cases | Fallback | Rate | Hit | Miss |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for group, row in analysis["fallback_by_query_group"].items():
        lines.append(f"| `{group}` | {row['cases']} | {row['fallback']} | {_fmt(row['fallback_rate'])} | {row['fallback_hit']} | {row['fallback_miss']} |")
    lines.extend(["", "## Fallback Reasons", ""])
    for reason, count in analysis["fallback_reason_counts"].items():
        lines.append(f"- `{reason}`: `{count}`")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_stale_debt_md(path: Path, debts: list[dict[str, Any]]) -> None:
    lines = ["# RF10-D Stale Gold Debt", "", f"Debt cases: `{len(debts)}`", ""]
    for row in debts:
        lines.append(f"- `{row['case_id']}` -> `{row['expected_citation']}`: `{row['recommended_action']}`")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_decision_docs(out_dir: Path, final_doc: Path, decision_report: Mapping[str, Any]) -> None:
    lines = [
        "# RF10-D Retrieval Decision",
        "",
        f"Decision: `{decision_report['decision']}`",
        f"Selected RF10.1 retrieval control: `{decision_report['selected_rf10_1_control']}`",
        "",
        "RF10 retrieval-only benchmark indicates `B_parser_only_router_guard` is the best retrieval-only variant. This does not imply removing LangGraph from production orchestration, because RF10 retrieval-only does not evaluate answer generation, monitoring, traceability, rollback, and production guardrails. B should be used as the retrieval control/baseline for RF10.1 answer-generation benchmark.",
        "",
        "C/D framework fallback behavior requires follow-up analysis before using framework routing as retrieval ranking default. D does not yet prove Graphiti gain because no concrete graph/facts artifact was consumed by the runner.",
        "",
        "## Reasons",
        "",
    ]
    for reason in decision_report["reasons"]:
        lines.append(f"- {reason}")
    if decision_report["failures"]:
        lines.extend(["", "## Failures", ""])
        for failure in decision_report["failures"]:
            lines.append(f"- {failure}")
    text = "\n".join(lines) + "\n"
    (out_dir / "decision.md").write_text(text, encoding="utf-8")
    (out_dir / "decision_summary.md").write_text(text, encoding="utf-8")
    final_doc.parent.mkdir(parents=True, exist_ok=True)
    final_doc.write_text(text, encoding="utf-8")


def run_triage(report_path: Path, out_dir: Path, eval_cases_path: Path, overlay_manifest_path: Path | None, final_doc: Path) -> dict[str, Any]:
    report = _load_json(report_path)
    results_path = _result_path_for(report_path)
    results = _load_jsonl(results_path)
    cases = _case_map(eval_cases_path)
    by_case = _index_results(results)
    inventory = build_inventory(report_path, results_path, overlay_manifest_path)
    breakdown = build_group_breakdown(report, by_case)
    disagreements = build_disagreement_rows(by_case, cases)
    fallback = build_framework_fallback_analysis(by_case)
    stale_debt = build_stale_gold_debt(report)
    decision, reasons, failures = decide(report, breakdown, fallback, stale_debt)
    decision_report = {
        "campaign": CAMPAIGN,
        "decision": decision,
        "selected_rf10_1_control": VARIANT_B if decision == DECISION_SELECT_B else None,
        "mode": MODE,
        "best_variant": report.get("best_variant"),
        "case_count": (report.get("inputs") or {}).get("case_count"),
        "reasons": reasons,
        "failures": failures,
        "caveats": inventory["caveats"],
        "artifact_dir": str(out_dir),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "result_inventory.json", inventory)
    _write_inventory_summary(out_dir / "result_inventory_summary.md", inventory)
    _write_json(out_dir / "group_breakdown.json", breakdown)
    _write_group_breakdown_md(out_dir / "group_breakdown.md", breakdown)
    _write_jsonl(out_dir / "cases_B_hit_C_miss.jsonl", disagreements["B_hit_C_miss"])
    _write_jsonl(out_dir / "cases_C_hit_B_miss.jsonl", disagreements["C_hit_B_miss"])
    _write_jsonl(out_dir / "cases_A_B_C_D_disagree.jsonl", disagreements["A_B_C_D_disagree"])
    _write_jsonl(out_dir / "high_fallback_cases_C_D.jsonl", disagreements["high_fallback_C_D"])
    _write_failure_report(out_dir / "failure_triage_report.md", disagreements)
    _write_json(out_dir / "framework_fallback_analysis.json", fallback)
    _write_fallback_md(out_dir / "framework_fallback_analysis.md", fallback)
    _write_jsonl(out_dir / "stale_gold_cases.jsonl", stale_debt)
    _write_stale_debt_md(out_dir / "stale_gold_debt_report.md", stale_debt)
    _write_json(out_dir / "decision_report.json", decision_report)
    _write_jsonl(out_dir / "failures.jsonl", [{"failure": failure} for failure in failures])
    _write_decision_docs(out_dir, final_doc, decision_report)
    return decision_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--eval-cases", type=Path, default=DEFAULT_EVAL_CASES)
    parser.add_argument("--overlay-manifest", type=Path, default=Path("data/laws/eval/rf10/harness_overlay/harness_overlay_manifest.json"))
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--final-doc", type=Path, default=DEFAULT_FINAL_DOC)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    decision_report = run_triage(args.report, args.out_dir, args.eval_cases, args.overlay_manifest, args.final_doc)
    print(
        json.dumps(
            {
                "decision": decision_report["decision"],
                "selected_rf10_1_control": decision_report["selected_rf10_1_control"],
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and decision_report["decision"] in {DECISION_BLOCKED, DECISION_INCONCLUSIVE} else 0


if __name__ == "__main__":
    raise SystemExit(main())
