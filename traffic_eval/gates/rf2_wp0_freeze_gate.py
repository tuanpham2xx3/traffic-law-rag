"""RF2 WP0 freeze gate.

This gate snapshots the RF1 closure evidence that RF2 depends on. It is a
read-only artifact writer: it hashes the RF1 docs, fixtures, corpus chunks and
gate reports, then verifies that RF1 remained an experimental success rather
than a production/canary promotion.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any, Iterable


CAMPAIGN = "rf2_wp0_freeze_gate"
DEFAULT_OUT_DIR = Path("data/laws/eval/rf2/wp0_rf1_freeze")
PASS_DECISION = "rf2_wp0_freeze_pass"
BLOCK_DECISION = "rf2_wp0_freeze_blocked"

DEFAULT_FILE_PATHS = [
    Path("docs/06-campaigns/traffic-rag-rf1-rag-framework-architecture-campaign-plan.md"),
    Path("docs/06-campaigns/traffic-rag-rf1-implementation-run-2026-07-07.md"),
    Path("tests/fixtures/framework-scenario-answer-real-corpus-gold-v1.yaml"),
    Path("tests/fixtures/framework-scenario-answer-gold-v1.yaml"),
    Path("tests/fixtures/framework-scenario-answer-chunks-v1.jsonl"),
    Path("data/laws/chunks/corpus_v1_chunks.jsonl"),
]
DEFAULT_REPORT_PATHS = {
    "candidate": Path("data/laws/eval/framework_scenario_candidate/report.json"),
    "preflight": Path("data/laws/eval/framework_scenario_answer_preflight/report.json"),
    "offline": Path("data/laws/eval/framework_scenario_answer_offline/report.json"),
    "real_corpus": Path("data/laws/eval/framework_scenario_answer_real_corpus/report.json"),
}
EXPECTED_DECISIONS = {
    "candidate": "framework_scenario_candidate_pass",
    "preflight": "framework_scenario_answer_preflight_pass",
    "offline": "framework_scenario_answer_offline_pass",
    "real_corpus": "framework_scenario_answer_real_corpus_pass",
}
REDACTION_SCAN_DIRS = [
    Path("data/laws/eval/framework_scenario_answer_real_corpus"),
    Path("data/laws/eval/framework_scenario_answer_offline"),
    Path("data/laws/eval/framework_scenario_answer_preflight"),
    Path("data/laws/eval/framework_scenario_candidate"),
]
RAW_QUERY_SENTINEL = "RF1_RAW_QUERY_SHOULD_NOT_LEAK"
FORBIDDEN_KEYS = {"raw_query", "retrieval_query", "retrieval_queries", "source_span"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _git_status() -> str:
    try:
        result = subprocess.run(
            ["git", "status", "--short"],
            cwd=Path.cwd(),
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except Exception as exc:  # pragma: no cover - diagnostic only
        return f"<git status unavailable: {exc}>"
    return result.stdout


def _walk_json_for_forbidden(value: Any, path: str, violations: list[dict[str, str]]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if key in FORBIDDEN_KEYS:
                violations.append({"path": path, "kind": f"forbidden_key:{key}"})
            _walk_json_for_forbidden(child, path, violations)
    elif isinstance(value, list):
        for child in value:
            _walk_json_for_forbidden(child, path, violations)
    elif isinstance(value, str) and RAW_QUERY_SENTINEL in value:
        violations.append({"path": path, "kind": "raw_query_canary"})


def redaction_violations(paths: Iterable[Path]) -> list[dict[str, str]]:
    violations: list[dict[str, str]] = []
    for root in paths:
        if not root.exists():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            if RAW_QUERY_SENTINEL in text:
                violations.append({"path": str(path), "kind": "raw_query_canary_text"})
            if path.suffix == ".json":
                _walk_json_for_forbidden(json.loads(text), str(path), violations)
            elif path.suffix == ".jsonl":
                for line_no, line in enumerate(text.splitlines(), start=1):
                    if line.strip():
                        _walk_json_for_forbidden(json.loads(line), f"{path}:{line_no}", violations)
    return violations


def _report_decision_passed(name: str, report: dict[str, Any]) -> bool:
    return report.get("decision") == EXPECTED_DECISIONS[name]


def _scope_still_experimental(report: dict[str, Any]) -> bool:
    scope = report.get("scope") or {}
    return (
        scope.get("production_default_changed") is not True
        and scope.get("a2_protocol_changed") is not True
        and scope.get("promotion_gate") is not True
    )


def build_report(*, file_paths: Iterable[Path], report_paths: dict[str, Path]) -> dict[str, Any]:
    file_paths = list(file_paths)
    files = {
        str(path): {
            "exists": path.is_file(),
            "sha256": sha256_file(path) if path.is_file() else None,
            "bytes": path.stat().st_size if path.is_file() else 0,
        }
        for path in file_paths
    }
    reports = {name: _load_json(path) for name, path in report_paths.items()}
    report_files = {
        name: {
            "path": str(path),
            "exists": path.is_file(),
            "sha256": sha256_file(path) if path.is_file() else None,
            "decision": reports[name].get("decision"),
        }
        for name, path in report_paths.items()
    }
    violations = redaction_violations(REDACTION_SCAN_DIRS)
    checks = {
        "all_freeze_files_exist": all(item["exists"] for item in files.values()),
        "all_rf1_reports_exist": all(item["exists"] for item in report_files.values()),
        "rf1_candidate_pass": _report_decision_passed("candidate", reports["candidate"]),
        "rf1_preflight_pass": _report_decision_passed("preflight", reports["preflight"]),
        "rf1_offline_pass": _report_decision_passed("offline", reports["offline"]),
        "rf1_real_corpus_pass": _report_decision_passed("real_corpus", reports["real_corpus"]),
        "rf1_scopes_still_experimental": all(_scope_still_experimental(report) for report in reports.values() if report),
        "redaction_scan_clean": not violations,
    }
    decision = PASS_DECISION if all(checks.values()) else BLOCK_DECISION
    real_metrics = (reports.get("real_corpus") or {}).get("metrics") or {}
    return {
        "campaign": CAMPAIGN,
        "decision": decision,
        "checks": checks,
        "metrics": {
            "rf1_real_corpus_gold_cases": real_metrics.get("gold_cases"),
            "rf1_real_corpus_candidate_fact_recall": real_metrics.get("candidate_required_fact_recall"),
            "rf1_real_corpus_candidate_citation_recall": real_metrics.get("candidate_citation_recall"),
            "redaction_violation_count": len(violations),
        },
        "files": files,
        "report_files": report_files,
        "redaction_violations": violations,
        "git_status_short": _git_status(),
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "report.json", {key: value for key, value in report.items() if key != "git_status_short"})
    _write_json(out_dir / "file_hashes.json", report["files"])
    _write_json(out_dir / "report_hashes.json", report["report_files"])
    _write_json(out_dir / "redaction_scan.json", {"violations": report["redaction_violations"]})
    (out_dir / "git_status.txt").write_text(report["git_status_short"], encoding="utf-8")
    lines = [
        "# RF2 WP0 RF1 Freeze",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "## Checks",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Metrics", ""])
    for key, value in report["metrics"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "rf1_closure_summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    (out_dir / "decision.md").write_text(
        "\n".join(
            [
                "# RF2 WP0 Decision",
                "",
                f"Decision: `{report['decision']}`",
                "",
                "RF2 may proceed only as a hardening/eval campaign; this artifact does not approve production, canary, or promotion.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = build_report(file_paths=DEFAULT_FILE_PATHS, report_paths=DEFAULT_REPORT_PATHS)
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
