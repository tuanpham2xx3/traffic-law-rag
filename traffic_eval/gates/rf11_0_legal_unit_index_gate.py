"""RF11.0 deterministic legal unit index gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.legal_index import build_legal_indexes, load_corpus_rows, write_legal_index_artifacts


DEFAULT_CORPUS = Path("data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/runtime/legal_index/current")
DECISION_PASS = "rf11_0_legal_unit_index_pass"
DECISION_PASS_WITH_WARNINGS = "rf11_0_legal_unit_index_pass_with_warnings"
DECISION_BLOCKED = "rf11_0_legal_unit_index_blocked"


def _blocked(reason: str, *, detail: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return {
        "campaign": "RF11.0",
        "decision": DECISION_BLOCKED,
        "blocked_reason": reason,
        "detail": dict(detail or {}),
    }


def _decision(validation_report: Mapping[str, Any], warning_count: int) -> str:
    basis = validation_report.get("decision_basis") or {}
    fatal_errors = basis.get("fatal_errors") or []
    if fatal_errors:
        return DECISION_BLOCKED
    if not basis.get("has_article_clause_point"):
        return DECISION_BLOCKED
    if not basis.get("has_clause_parent_child_relations"):
        return DECISION_BLOCKED
    if not basis.get("has_point_parent_child_relations"):
        return DECISION_BLOCKED
    return DECISION_PASS_WITH_WARNINGS if warning_count else DECISION_PASS


def build_gate_report(*, corpus: Path, out_dir: Path) -> dict[str, Any]:
    if not corpus.is_file():
        return _blocked("missing_corpus", detail={"corpus": str(corpus)})
    try:
        rows = load_corpus_rows(corpus)
    except Exception as exc:
        return _blocked("corpus_load_failed", detail={"corpus": str(corpus), "error": repr(exc)})
    if not rows:
        return _blocked("empty_corpus", detail={"corpus": str(corpus)})
    try:
        result = build_legal_indexes(rows, corpus_path=corpus)
        write_legal_index_artifacts(out_dir, result)
    except Exception as exc:
        return _blocked("index_build_failed", detail={"corpus": str(corpus), "out_dir": str(out_dir), "error": repr(exc)})

    decision = _decision(result.validation_report, len(result.warnings))
    report = {
        "campaign": "RF11.0",
        "decision": decision,
        "corpus": str(corpus),
        "out_dir": str(out_dir),
        "manifest": result.manifest,
        "validation": result.validation_report,
        "warning_count": len(result.warnings),
    }
    result.validation_report["gate_decision"] = decision
    write_legal_index_artifacts(out_dir, result)
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_gate_report(corpus=args.corpus, out_dir=args.out_dir)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "corpus_rows": ((report.get("manifest") or {}).get("corpus_rows")),
                "indexed_units": ((report.get("manifest") or {}).get("indexed_units")),
                "level_counts": ((report.get("manifest") or {}).get("level_counts")),
                "warning_count": report.get("warning_count"),
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())

