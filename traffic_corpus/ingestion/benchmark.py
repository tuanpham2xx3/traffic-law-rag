"""Compare old/new OCR ingestion and chunking artifacts."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


def _load_json(path: Path | None) -> dict[str, Any]:
    if path is None or not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _counts(rows: list[dict[str, Any]], key: str) -> dict[str, int]:
    return dict(sorted(Counter(str(row.get(key) or "unknown") for row in rows).items()))


def _doc_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    return _counts(rows, "doc_id")


def _page_coverage(rows: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(rows)
    with_page = sum(row.get("page_start") is not None and row.get("page_end") is not None for row in rows)
    return {
        "chunks_total": total,
        "chunks_with_page_span": with_page,
        "coverage_ratio": round(with_page / total, 4) if total else 0.0,
    }


def _count_quality_issues(report: dict[str, Any]) -> dict[str, Any]:
    issues = report.get("issues") or []
    if not isinstance(issues, list):
        issues = []
    severities = Counter(str(issue.get("severity") or "unknown") for issue in issues if isinstance(issue, dict))
    types = Counter(str(issue.get("type") or "unknown") for issue in issues if isinstance(issue, dict))
    return {
        "issues_total": len(issues),
        "by_severity": dict(sorted(severities.items())),
        "by_type": dict(sorted(types.items())),
    }


def _route_summary(report: dict[str, Any]) -> dict[str, Any]:
    files = report.get("files") or []
    if not isinstance(files, list):
        files = []
    backends = Counter(str(row.get("selected_backend") or "unknown") for row in files if isinstance(row, dict))
    statuses = Counter(str(row.get("status") or "unknown") for row in files if isinstance(row, dict))
    warning_count = sum(len(row.get("warnings") or []) for row in files if isinstance(row, dict))
    return {
        "requested_backend": report.get("requested_backend"),
        "files": len(files),
        "selected_backends": dict(sorted(backends.items())),
        "statuses": dict(sorted(statuses.items())),
        "warnings": warning_count,
    }


def compare_artifacts(
    *,
    baseline_chunks: Path,
    candidate_chunks: Path,
    baseline_stats: Path | None = None,
    candidate_stats: Path | None = None,
    baseline_route_report: Path | None = None,
    candidate_route_report: Path | None = None,
    baseline_quality_report: Path | None = None,
    candidate_quality_report: Path | None = None,
) -> dict[str, Any]:
    baseline_rows = _load_jsonl(baseline_chunks)
    candidate_rows = _load_jsonl(candidate_chunks)
    baseline_ids = {str(row.get("chunk_id")) for row in baseline_rows}
    candidate_ids = {str(row.get("chunk_id")) for row in candidate_rows}
    baseline_hashes = {str(row.get("content_hash")) for row in baseline_rows if row.get("content_hash")}
    candidate_hashes = {str(row.get("content_hash")) for row in candidate_rows if row.get("content_hash")}

    baseline_doc_counts = _doc_counts(baseline_rows)
    candidate_doc_counts = _doc_counts(candidate_rows)
    docs = sorted(set(baseline_doc_counts) | set(candidate_doc_counts))
    by_doc = {
        doc_id: {
            "baseline_chunks": baseline_doc_counts.get(doc_id, 0),
            "candidate_chunks": candidate_doc_counts.get(doc_id, 0),
            "delta": candidate_doc_counts.get(doc_id, 0) - baseline_doc_counts.get(doc_id, 0),
        }
        for doc_id in docs
    }

    return {
        "schema_version": "ocr-benchmark-v1",
        "baseline": {
            "chunks": len(baseline_rows),
            "chunk_ids": len(baseline_ids),
            "content_hashes": len(baseline_hashes),
            "stats": _load_json(baseline_stats),
            "extract_methods": _counts(baseline_rows, "extract_method"),
            "page_coverage": _page_coverage(baseline_rows),
            "route": _route_summary(_load_json(baseline_route_report)),
            "quality": _count_quality_issues(_load_json(baseline_quality_report)),
        },
        "candidate": {
            "chunks": len(candidate_rows),
            "chunk_ids": len(candidate_ids),
            "content_hashes": len(candidate_hashes),
            "stats": _load_json(candidate_stats),
            "extract_methods": _counts(candidate_rows, "extract_method"),
            "page_coverage": _page_coverage(candidate_rows),
            "route": _route_summary(_load_json(candidate_route_report)),
            "quality": _count_quality_issues(_load_json(candidate_quality_report)),
        },
        "delta": {
            "chunks": len(candidate_rows) - len(baseline_rows),
            "chunk_ids_added": sorted(candidate_ids - baseline_ids),
            "chunk_ids_removed": sorted(baseline_ids - candidate_ids),
            "content_hashes_added": len(candidate_hashes - baseline_hashes),
            "content_hashes_removed": len(baseline_hashes - candidate_hashes),
            "by_doc": by_doc,
        },
    }


def render_markdown(report: dict[str, Any]) -> str:
    delta = report["delta"]
    lines = [
        "# OCR Benchmark Report",
        "",
        "## Summary",
        "",
        f"- Baseline chunks: {report['baseline']['chunks']}",
        f"- Candidate chunks: {report['candidate']['chunks']}",
        f"- Chunk delta: {delta['chunks']}",
        f"- Added chunk IDs: {len(delta['chunk_ids_added'])}",
        f"- Removed chunk IDs: {len(delta['chunk_ids_removed'])}",
        f"- Added content hashes: {delta['content_hashes_added']}",
        f"- Removed content hashes: {delta['content_hashes_removed']}",
        "",
        "## Extraction",
        "",
        f"- Baseline methods: `{json.dumps(report['baseline']['extract_methods'], ensure_ascii=False)}`",
        f"- Candidate methods: `{json.dumps(report['candidate']['extract_methods'], ensure_ascii=False)}`",
        f"- Baseline page coverage: {report['baseline']['page_coverage']['coverage_ratio']}",
        f"- Candidate page coverage: {report['candidate']['page_coverage']['coverage_ratio']}",
        "",
        "## OCR Quality",
        "",
        f"- Baseline issues: {report['baseline']['quality']['issues_total']}",
        f"- Candidate issues: {report['candidate']['quality']['issues_total']}",
        "",
        "## By Document",
        "",
        "| doc_id | baseline | candidate | delta |",
        "| --- | ---: | ---: | ---: |",
    ]
    for doc_id, row in delta["by_doc"].items():
        lines.append(f"| {doc_id} | {row['baseline_chunks']} | {row['candidate_chunks']} | {row['delta']} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare old/new OCR chunk artifacts.")
    parser.add_argument("--baseline-chunks", type=Path, required=True)
    parser.add_argument("--candidate-chunks", type=Path, required=True)
    parser.add_argument("--baseline-stats", type=Path, default=None)
    parser.add_argument("--candidate-stats", type=Path, default=None)
    parser.add_argument("--baseline-route-report", type=Path, default=None)
    parser.add_argument("--candidate-route-report", type=Path, default=None)
    parser.add_argument("--baseline-quality-report", type=Path, default=None)
    parser.add_argument("--candidate-quality-report", type=Path, default=None)
    parser.add_argument("--out-json", type=Path, default=None)
    parser.add_argument("--out-md", type=Path, default=None)
    args = parser.parse_args(argv)

    report = compare_artifacts(
        baseline_chunks=args.baseline_chunks,
        candidate_chunks=args.candidate_chunks,
        baseline_stats=args.baseline_stats,
        candidate_stats=args.candidate_stats,
        baseline_route_report=args.baseline_route_report,
        candidate_route_report=args.candidate_route_report,
        baseline_quality_report=args.baseline_quality_report,
        candidate_quality_report=args.candidate_quality_report,
    )
    payload = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(payload + "\n", encoding="utf-8")
    else:
        print(payload)
    if args.out_md:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        args.out_md.write_text(render_markdown(report), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
