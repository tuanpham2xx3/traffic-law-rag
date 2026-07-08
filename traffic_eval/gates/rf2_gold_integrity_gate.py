"""RF2 gold integrity gate.

This is the first RF2 fail-closed gate. It validates that the larger
real-corpus scenario-answer gold set has the fields needed for later owner
review and issue-level evidence filtering. It does not certify legal approval.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

from traffic_eval.gold_v2.core import duplicate_issues, load_cases, load_yaml, validate_case


CAMPAIGN = "rf2_gold_integrity_gate"
DEFAULT_GOLD_PATHS = [Path("evals/gold/rf2/framework-scenario-answer-real-corpus-gold-v1.yaml")]
DEFAULT_CHUNKS_PATH = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf2/gold_integrity")
SCHEMA_PATH = Path("evals/gold/schema-v2.yaml")
TAXONOMY_PATH = Path("evals/gold/taxonomy.yaml")
PASS_DECISION = "rf2_gold_integrity_pass"
BLOCK_DECISION = "rf2_gold_integrity_blocked"

CRITICAL_GROUPS = (
    "multi_issue_cross_article",
    "exception_scope",
    "exact_citation_bypass",
    "mixed_citation_plus_scenario",
    "validity_temporal",
    "ambiguous_or_refusal",
)
RF2_REQUIRED_FIELDS = (
    "intent_group_id",
    "taxonomy_group",
    "corpus_release",
    "corpus_chunk_sha256",
    "issues",
    "answer_units",
    "issue_expected_citations",
    "forbidden_citations",
)
REVIEW_FIELDS = ("devil_advocate_status", "source_check_status", "human_approval", "reviewer")
RAW_QUERY_SENTINEL = "RF1_RAW_QUERY_SHOULD_NOT_LEAK"


def _query_hash(query: str) -> str:
    return hashlib.sha256(query.encode("utf-8")).hexdigest()


def _load_chunk_map(path: Path) -> dict[str, dict[str, Any]]:
    chunks: dict[str, dict[str, Any]] = {}
    if not path.is_file():
        return chunks
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            chunks[str(row["chunk_id"])] = row
    return chunks


def _flatten_issue_citations(value: Any) -> set[str]:
    citations: set[str] = set()
    if isinstance(value, dict):
        for items in value.values():
            citations.update(map(str, items or []))
    elif isinstance(value, list):
        citations.update(map(str, value))
    return citations


def _issue_ids(case: dict[str, Any]) -> set[str]:
    ids = set()
    for issue in case.get("issues") or []:
        if isinstance(issue, dict) and issue.get("issue_id"):
            ids.add(str(issue["issue_id"]))
    return ids


def _add_issue(issues: list[dict[str, Any]], case_id: str, code: str, message: str, severity: str = "critical") -> None:
    issues.append({"case_id": case_id, "code": code, "severity": severity, "message": message})


def _validate_rf2_contract(case: dict[str, Any], known_chunk_ids: set[str]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    case_id = str(case.get("id") or "<missing>")
    for field in RF2_REQUIRED_FIELDS:
        if field not in case:
            _add_issue(issues, case_id, "missing_rf2_field", f"missing RF2 field: {field}")

    if not str(case.get("intent_group_id") or "").strip():
        _add_issue(issues, case_id, "missing_intent_group_id", "intent_group_id is required")
    if not str(case.get("taxonomy_group") or "").strip():
        _add_issue(issues, case_id, "missing_taxonomy_group", "taxonomy_group is required")

    review = case.get("review") or {}
    for field in REVIEW_FIELDS:
        if field not in review:
            _add_issue(issues, case_id, "missing_review_field", f"review missing {field}")

    source = case.get("source_provenance") or {}
    if source.get("origin") != "real_corpus":
        _add_issue(issues, case_id, "non_real_corpus_origin", "RF2 answer gold must be sourced from real corpus")

    issue_ids = _issue_ids(case)
    if not issue_ids:
        _add_issue(issues, case_id, "missing_issues", "issues[] must contain at least one issue")

    seen_units: set[str] = set()
    answer_units = case.get("answer_units") or []
    if case.get("answerable") and not answer_units:
        _add_issue(issues, case_id, "missing_answer_units", "answerable RF2 case needs answer_units[]")
    if not case.get("answerable") and answer_units:
        _add_issue(issues, case_id, "unanswerable_has_answer_units", "unanswerable RF2 case should not have answer units", "high")
    for idx, unit in enumerate(answer_units):
        if not isinstance(unit, dict):
            _add_issue(issues, case_id, "invalid_answer_unit", f"answer_units[{idx}] must be an object")
            continue
        unit_id = str(unit.get("unit_id") or "")
        if not unit_id:
            _add_issue(issues, case_id, "missing_answer_unit_id", f"answer_units[{idx}] missing unit_id")
        elif unit_id in seen_units:
            _add_issue(issues, case_id, "duplicate_answer_unit_id", f"duplicate answer unit {unit_id}")
        seen_units.add(unit_id)
        issue_id = str(unit.get("issue_id") or "")
        if issue_id not in issue_ids:
            _add_issue(issues, case_id, "answer_unit_unknown_issue", f"{unit_id or idx} references unknown issue {issue_id}")
        support = set(map(str, unit.get("supported_by") or []))
        if case.get("answerable") and not support:
            _add_issue(issues, case_id, "answer_unit_missing_support", f"{unit_id or idx} missing supported_by")
        missing = sorted(support - known_chunk_ids)
        if missing:
            _add_issue(issues, case_id, "answer_unit_missing_chunk", f"{unit_id or idx} references missing chunks: {missing[:5]}")

    issue_citations_raw = case.get("issue_expected_citations") or {}
    issue_citations = _flatten_issue_citations(issue_citations_raw)
    if case.get("answerable") and not issue_citations:
        _add_issue(issues, case_id, "missing_issue_expected_citations", "answerable case needs issue_expected_citations")
    if isinstance(issue_citations_raw, dict):
        for issue_id in issue_citations_raw:
            if str(issue_id) not in issue_ids:
                _add_issue(issues, case_id, "issue_citation_unknown_issue", f"citation map references unknown issue {issue_id}")
    missing_issue_citations = sorted(issue_citations - known_chunk_ids)
    if missing_issue_citations:
        _add_issue(
            issues,
            case_id,
            "issue_citation_missing_chunk",
            f"issue citations reference missing chunks: {missing_issue_citations[:5]}",
        )

    expected_citations = set(map(str, case.get("expected_citations") or []))
    if not expected_citations <= known_chunk_ids:
        _add_issue(issues, case_id, "expected_citation_missing_chunk", "expected_citations reference missing chunks")

    forbidden_citations = set(map(str, case.get("forbidden_citations") or []))
    missing_forbidden = sorted(forbidden_citations - known_chunk_ids)
    if missing_forbidden:
        _add_issue(
            issues,
            case_id,
            "forbidden_citation_missing_chunk",
            f"forbidden citations reference missing chunks: {missing_forbidden[:5]}",
            "high",
        )

    return issues


def _sanitize_case_row(case: dict[str, Any], issues: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "case_id": case.get("id"),
        "query_sha256": _query_hash(str(case.get("question") or "")),
        "split": case.get("split"),
        "status": case.get("status"),
        "taxonomy_group": case.get("taxonomy_group"),
        "intent_group_id": case.get("intent_group_id"),
        "answerable": case.get("answerable"),
        "issue_count": len(case.get("issues") or []),
        "answer_unit_count": len(case.get("answer_units") or []),
        "issue_count_with_expected_citations": len((case.get("issue_expected_citations") or {}).keys())
        if isinstance(case.get("issue_expected_citations"), dict)
        else 0,
        "issue_codes": [issue["code"] for issue in issues],
        "passed": not any(issue["severity"] in {"critical", "high"} for issue in issues),
    }


def evaluate_gold(
    *,
    gold_paths: Iterable[Path],
    chunks_path: Path = DEFAULT_CHUNKS_PATH,
    min_cases: int = 50,
    min_critical_group_count: int = 5,
) -> dict[str, Any]:
    gold_paths = list(gold_paths)
    schema = load_yaml(SCHEMA_PATH)
    taxonomy = load_yaml(TAXONOMY_PATH)
    chunk_map = _load_chunk_map(chunks_path)
    known_chunk_ids = set(chunk_map)
    cases = load_cases(gold_paths)
    group_counts = Counter(str(case.get("taxonomy_group") or "uncategorized") for case in cases)

    all_issues: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    for case in cases:
        case_id = str(case.get("id") or "<missing>")
        case_issues = [
            issue.to_dict()
            for issue in validate_case(case, schema=schema, taxonomy=taxonomy, known_chunk_ids=known_chunk_ids)
        ]
        case_issues.extend(_validate_rf2_contract(case, known_chunk_ids))
        all_issues.extend(case_issues)
        rows.append(_sanitize_case_row(case, case_issues))

    duplicate_and_split = [issue.to_dict() for issue in duplicate_issues(cases)]
    all_issues.extend(duplicate_and_split)

    critical_group_counts = {group: group_counts.get(group, 0) for group in CRITICAL_GROUPS}
    critical_or_high = [issue for issue in all_issues if issue["severity"] in {"critical", "high"}]
    missing_source_failures = [
        issue
        for issue in all_issues
        if any(token in issue["code"] for token in ("source", "chunk", "support", "citation"))
    ]
    duplicate_or_leakage = [
        issue for issue in all_issues if issue["code"] in {"duplicate_id", "split_leakage", "exact_duplicate_question", "near_duplicate_question"}
    ]
    checks = {
        "gold_paths_exist": all(path.is_file() for path in gold_paths),
        "chunks_exists": chunks_path.is_file(),
        "case_count_min": len(cases) >= min_cases,
        "critical_group_min_count": all(count >= min_critical_group_count for count in critical_group_counts.values()),
        "rf2_required_fields_present": not any(issue["code"] == "missing_rf2_field" for issue in all_issues),
        "issue_contract_present": not any(
            issue["code"] in {"missing_issues", "missing_answer_units", "missing_issue_expected_citations"}
            for issue in all_issues
        ),
        "citations_reference_known_chunks": not missing_source_failures,
        "duplicate_or_split_leakage_zero": not duplicate_or_leakage,
        "schema_critical_or_high_zero": not critical_or_high,
        "artifact_redaction_passed": True,
    }
    decision = PASS_DECISION if all(checks.values()) else BLOCK_DECISION
    return {
        "campaign": CAMPAIGN,
        "decision": decision,
        "checks": checks,
        "metrics": {
            "gold_cases": len(cases),
            "min_cases": min_cases,
            "critical_or_high_issue_count": len(critical_or_high),
            "schema_issue_count": len(all_issues),
            "known_chunk_count": len(known_chunk_ids),
        },
        "config": {
            "gold": [str(path) for path in gold_paths],
            "chunks": str(chunks_path),
            "min_cases": min_cases,
            "min_critical_group_count": min_critical_group_count,
        },
        "group_counts": dict(sorted(group_counts.items())),
        "critical_group_counts": critical_group_counts,
        "rows": rows,
        "issues": all_issues,
        "missing_source_failures": missing_source_failures,
        "duplicate_or_leakage_failures": duplicate_or_leakage,
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _raw_queries(paths: Iterable[Path]) -> list[str]:
    return [str(case.get("question") or "") for case in load_cases(paths)]


def _artifact_text(out_dir: Path) -> str:
    parts = []
    for path in sorted(out_dir.rglob("*")):
        if path.is_file():
            parts.append(path.read_text(encoding="utf-8", errors="ignore"))
    return "\n".join(parts)


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    public_report = {key: value for key, value in report.items() if key not in {"rows", "issues"}}
    _write_json(out_dir / "report.json", public_report)
    _write_json(out_dir / "metrics.json", report["metrics"])
    _write_json(out_dir / "group_counts.json", report["group_counts"])
    _write_jsonl(out_dir / "rows.jsonl", report["rows"])
    _write_jsonl(out_dir / "schema_failures.jsonl", report["issues"])
    _write_jsonl(out_dir / "missing_source_failures.jsonl", report["missing_source_failures"])
    _write_jsonl(out_dir / "duplicate_or_leakage_failures.jsonl", report["duplicate_or_leakage_failures"])

    lines = [
        "# RF2 Gold Integrity Gate",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "## Checks",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(
        [
            "",
            "## Metrics",
            "",
            f"- `gold_cases`: `{report['metrics']['gold_cases']}`",
            f"- `critical_or_high_issue_count`: `{report['metrics']['critical_or_high_issue_count']}`",
        ]
    )
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    (out_dir / "decision.md").write_text(
        "\n".join(
            [
                "# RF2 Gold Integrity Decision",
                "",
                f"Decision: `{report['decision']}`",
                "",
                "This gate validates RF2 gold structure and source references only.",
                "It does not certify owner/legal approval.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD_PATHS)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS_PATH)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--min-cases", type=int, default=50)
    parser.add_argument("--min-critical-group-count", type=int, default=5)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = evaluate_gold(
        gold_paths=args.gold,
        chunks_path=args.chunks,
        min_cases=args.min_cases,
        min_critical_group_count=args.min_critical_group_count,
    )
    write_artifacts(args.out_dir, report)
    artifact_text = _artifact_text(args.out_dir)
    raw_queries = _raw_queries(args.gold)
    if RAW_QUERY_SENTINEL in artifact_text or any(query and query in artifact_text for query in raw_queries):
        report["checks"]["artifact_redaction_passed"] = False
        report["decision"] = BLOCK_DECISION
        write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "checks": report["checks"],
                "metrics": report["metrics"],
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] == BLOCK_DECISION else 0


if __name__ == "__main__":
    raise SystemExit(main())
