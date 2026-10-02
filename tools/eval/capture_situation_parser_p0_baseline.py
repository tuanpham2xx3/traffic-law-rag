"""Capture the deterministic, local-only P0 Situation Parser V1 baseline."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

from traffic_rag.query_understanding.rf15_flags import RF15Flags
from traffic_rag.query_understanding.scenario_router import build_scenario_route
from traffic_rag.query_understanding.situation_parser import parse_situation


LEGACY_FIXTURE = Path("tests/fixtures/situation-parser-gold-v1.yaml")
DEFAULT_OUT_DIR = Path("data/laws/eval/situation_parser_p0_baseline")
BASELINE_ID = "situation-parser-v1-p0-local-2026-09-06"
FIXED_QUERY_DATE = "2026-07-07"
LOCAL_V1_FLAGS = RF15Flags(enabled=False, parser_v2_mode="off")


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _git(*args: str) -> str:
    try:
        return subprocess.check_output(["git", *args], text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unavailable"


def _corpus_fingerprint() -> str:
    for path in (Path("data/laws/processed/chunks.jsonl"), Path("data/laws/chunks.jsonl")):
        if path.exists():
            return _sha256_bytes(path.read_bytes())
    return "unavailable_no_local_corpus_file"


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def capture(fixture_path: Path, out_dir: Path) -> None:
    fixture_bytes = fixture_path.read_bytes()
    fixture = yaml.safe_load(fixture_bytes) or {}
    cases = fixture.get("cases")
    if not isinstance(cases, list) or len(cases) != 55:
        raise ValueError("P0 baseline requires the reviewed 55-case V1 fixture")

    parse_rows: list[dict[str, Any]] = []
    route_rows: list[dict[str, Any]] = []
    evidence_rows: list[dict[str, Any]] = []
    for case in cases:
        case_id = str(case["id"])
        query = str(case["query"])
        query_sha256 = _sha256_bytes(query.encode("utf-8"))
        parsed = parse_situation(query, query_date=FIXED_QUERY_DATE)
        route = build_scenario_route(query, query_date=FIXED_QUERY_DATE, rf15_flags=LOCAL_V1_FLAGS)
        parse_rows.append({"case_id": case_id, "query_sha256": query_sha256, "parse": parsed.to_dict()})
        route_rows.append({"case_id": case_id, "query_sha256": query_sha256, "route": route.to_dict()})
        evidence_rows.append(
            {
                "case_id": case_id,
                "query_sha256": query_sha256,
                "route_decision": route.decision,
                "route_variant": route.delegated_variant,
                "retrieval_query_count": len(route.retrieval_queries),
                "legal_issue_count": len(parsed.legal_issues),
                "issue_actions": [issue.action for issue in parsed.issues],
            }
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "baseline_id": BASELINE_ID,
        "parser_version": "situation_parser_v1",
        "fixture": {"path": fixture_path.as_posix(), "sha256": _sha256_bytes(fixture_bytes), "case_count": len(cases)},
        "environment": {
            "execution": "deterministic_local_only",
            "external_services": "disabled",
            "query_date": FIXED_QUERY_DATE,
            "python_version": ".".join(map(str, sys.version_info[:3])),
            "runtime_flags": {"rf15_enabled": False, "parser_v2_mode": "off"},
        },
        "runtime": {
            "package": "traffic_rag",
            "v1_parser_module": "traffic_rag.query_understanding.situation_parser",
            "parser_v2": "2.0.0-alpha.1",
        },
        "deployment": {"target": "local_fixture_baseline", "fe_deployment": "not_contacted"},
        "git": {
            "branch": _git("branch", "--show-current"),
            "commit": _git("rev-parse", "HEAD"),
            "dirty": bool(_git("status", "--porcelain")),
        },
        "corpus_fingerprint": _corpus_fingerprint(),
    }
    _write_json(out_dir / "manifest.json", manifest)
    _write_jsonl(out_dir / "parse.jsonl", parse_rows)
    _write_jsonl(out_dir / "route.jsonl", route_rows)
    _write_jsonl(out_dir / "evidence-profile.jsonl", evidence_rows)
    _write_json(
        out_dir / "latency.json",
        {
            "measurement": "deterministic_operation_counts",
            "parse_calls_per_case": 1,
            "route_calls_per_case": 1,
            "case_count": len(cases),
            "wall_clock_ms": "not_recorded_non_deterministic",
        },
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=LEGACY_FIXTURE)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args(argv)
    capture(args.fixture, args.out_dir)
    print(f"P0 V1 baseline: 55 cases -> {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
