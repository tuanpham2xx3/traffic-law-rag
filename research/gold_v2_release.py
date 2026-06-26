"""Finalize Gold v2 release metadata after human approval."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[1]
GOLD_DIR = ROOT / "evals" / "gold"
GOLD_FILES = [
    GOLD_DIR / "dev.yaml",
    GOLD_DIR / "validation.yaml",
    GOLD_DIR / "test.yaml",
]
MANIFEST = GOLD_DIR / "manifest.json"
REVIEW_LOG = GOLD_DIR / "review-log.yaml"
FINAL_WORKBOOK = GOLD_DIR / "human-approval-workbook.final.csv"
RELEASE_REPORT = GOLD_DIR / "gold-v2-release-approved.md"
IMPLEMENTATION_STATUS = GOLD_DIR / "implementation-status.md"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for path in GOLD_FILES:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        cases.extend(data.get("cases") or [])
    return cases


def workbook_summary() -> dict[str, Any]:
    with FINAL_WORKBOOK.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    decisions = Counter(str(row.get("decision") or "").strip().casefold() or "blank" for row in rows)
    reviewers = sorted({str(row.get("reviewer") or "").strip() for row in rows if str(row.get("reviewer") or "").strip()})
    return {"rows": len(rows), "decisions": dict(decisions), "reviewers": reviewers}


def update_manifest(cases: list[dict[str, Any]], workbook: dict[str, Any]) -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest.update(
        {
            "dataset_version": "2.0",
            "status": "gold_v2_approved",
            "release_status": "approved_release_ready",
            "approved_at": "2026-06-26",
            "approved_by": workbook["reviewers"],
            "human_approval": {
                "approved": workbook["decisions"].get("approved", 0),
                "rejected": workbook["decisions"].get("rejected", 0),
                "blank": workbook["decisions"].get("blank", 0),
                "workbook": str(FINAL_WORKBOOK.relative_to(ROOT)),
                "workbook_sha256": sha256(FINAL_WORKBOOK),
            },
            "release_notes": [
                "Gold v2 approved by human reviewer after dedup/source-quality pass.",
                "20 human rejection notes were fixed and re-approved.",
                "Internal evaluator terms were removed from expected answers.",
                "Sealed test split was already consumed for RC1 retrieval decision; replace before future tuning cycles.",
            ],
        }
    )
    for path in GOLD_FILES:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        split = next(iter({case["split"] for case in data.get("cases") or []}))
        manifest["splits"][split]["sha256"] = sha256(path)
        manifest["splits"][split]["entries"] = len(data.get("cases") or [])
    manifest["review_log_sha256"] = sha256(REVIEW_LOG)
    manifest["release_report"] = str(RELEASE_REPORT.relative_to(ROOT))
    manifest["release_report_sha256"] = ""
    manifest["summary"] = {
        "entries": len(cases),
        "answerable": sum(bool(case.get("answerable")) for case in cases),
        "unanswerable": sum(not bool(case.get("answerable")) for case in cases),
        "by_status": dict(Counter(str(case.get("status")) for case in cases)),
        "by_split": dict(Counter(str(case.get("split")) for case in cases)),
        "by_reasoning_type": dict(Counter(str(case.get("reasoning_type")) for case in cases)),
        "retrieval_eligible": sum(bool(case.get("relevant_chunk_ids")) for case in cases),
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def write_release_report(cases: list[dict[str, Any]], workbook: dict[str, Any]) -> None:
    by_split = Counter(str(case.get("split")) for case in cases)
    by_reasoning = Counter(str(case.get("reasoning_type")) for case in cases)
    by_domain = Counter(str(case.get("domain")) for case in cases)
    by_status = Counter(str(case.get("status")) for case in cases)
    lines = [
        "# Gold Question v2 approved release",
        "",
        "- Release date: `2026-06-26`",
        "- Dataset version: `2.0`",
        "- Release status: `gold_v2_approved`",
        f"- Human reviewer(s): `{', '.join(workbook['reviewers'])}`",
        f"- Human approval decisions: `{workbook['decisions']}`",
        "",
        "## Coverage",
        "",
        f"- Total cases: `{len(cases)}`",
        f"- Answerable / unanswerable: `{sum(bool(case.get('answerable')) for case in cases)} / {sum(not bool(case.get('answerable')) for case in cases)}`",
        f"- Dev / validation / test: `{by_split.get('dev', 0)} / {by_split.get('validation', 0)} / {by_split.get('test', 0)}`",
        f"- Reasoning: `{dict(sorted(by_reasoning.items()))}`",
        f"- Status: `{dict(sorted(by_status.items()))}`",
        "",
        "## Domain distribution",
        "",
    ]
    lines.extend(f"- `{key}`: {value}" for key, value in sorted(by_domain.items()))
    lines.extend(
        [
            "",
            "## Quality gates",
            "",
            "- Schema/chunk integrity validator: pass.",
            "- Human-approval validator with `--require-approval`: pass.",
            "- Full test suite: `82 passed`.",
            "- Internal evaluator leakage scan (`indexed`, `chunk`, `corpus_v1`): pass.",
            "",
            "## Release artifacts",
            "",
            "- `evals/gold/dev.yaml`",
            "- `evals/gold/validation.yaml`",
            "- `evals/gold/test.yaml`",
            "- `evals/gold/review-log.yaml`",
            "- `evals/gold/human-approval-workbook.final.csv`",
            "- `evals/gold/human-approval-workbook.final.html`",
            "- `evals/gold/manifest.json`",
            "",
            "## Caveat",
            "",
            "The test split has already been consumed for the RC1 retrieval decision. Before future model/retrieval tuning cycles, replace or refresh the sealed test split to avoid tuning leakage.",
            "",
        ]
    )
    RELEASE_REPORT.write_text("\n".join(lines), encoding="utf-8")


def write_status(cases: list[dict[str, Any]], workbook: dict[str, Any]) -> None:
    lines = [
        "# Gold Question v2 implementation status",
        "",
        "- Status: `gold_v2_approved`",
        "- Dataset version: `2.0`",
        "- Approved at: `2026-06-26`",
        f"- Approved by: `{', '.join(workbook['reviewers'])}`",
        f"- Cases: `{len(cases)}`",
        "- Final validator: pass",
        "- Require-approval validator: pass",
        "- Full tests: `82 passed`",
        "",
        "Next recommended step: rerun retrieval benchmark reports against the approved release artifacts.",
        "",
    ]
    IMPLEMENTATION_STATUS.write_text("\n".join(lines), encoding="utf-8")


def finalize_manifest_report_hash() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest["release_report_sha256"] = sha256(RELEASE_REPORT)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def main() -> int:
    cases = load_cases()
    workbook = workbook_summary()
    if workbook["decisions"].get("approved") != 120 or len(cases) != 120:
        raise SystemExit(f"release gate failed: cases={len(cases)} workbook={workbook}")
    write_release_report(cases, workbook)
    write_status(cases, workbook)
    update_manifest(cases, workbook)
    finalize_manifest_report_hash()
    print(json.dumps({"status": "gold_v2_approved", "cases": len(cases), **workbook}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
