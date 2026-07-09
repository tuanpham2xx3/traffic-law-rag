"""RF11.2 citation auditor gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from traffic_rag.legal_evidence import audit_citations


DEFAULT_RF11_1_REPORT = Path("data/laws/eval/rf11/rf11_1_evidence_pack/rf11_1_legal_evidence_pack_results.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf11/rf11_2_citation_auditor")
DECISION_PASS = "rf11_2_citation_auditor_pass"
DECISION_PASS_WITH_WARNINGS = "rf11_2_citation_auditor_pass_with_warnings"
DECISION_BLOCKED = "rf11_2_citation_auditor_blocked"


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def build_report(*, pack_results: Path, out_dir: Path) -> dict[str, Any]:
    if not pack_results.is_file():
        return {"campaign": "RF11.2", "decision": DECISION_BLOCKED, "blocked_reason": "missing_rf11_1_pack_results", "path": str(pack_results)}
    packs = _load_jsonl(pack_results)
    rows = []
    failures = []
    for pack in packs:
        citations = list(pack.get("allowed_chunk_ids") or [])[:1]
        answer = "Câu trả lời dựa trên căn cứ trong nguồn được cung cấp."
        if pack.get("intent") == "enumerate_violations" and pack.get("pack_context"):
            citations = [row["chunk_id"] for row in pack.get("pack_context") or [] if "::diem_" in row.get("chunk_id", "")]
            answer = "Các hành vi được liệt kê theo các điểm trong khoản được hỏi."
        audit = audit_citations(answer=answer, citations=citations, evidence_pack=pack)
        row = {"case_id": pack.get("case_id"), "audit": audit.as_dict()}
        rows.append(row)
        if not audit.passed:
            failures.append({"case_id": pack.get("case_id"), "audit": audit.as_dict()})
    decision = DECISION_BLOCKED if failures else DECISION_PASS
    report = {"campaign": "RF11.2", "decision": decision, "rows": rows, "failures": failures}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "rf11_2_citation_auditor_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack-results", type=Path, default=DEFAULT_RF11_1_REPORT)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(pack_results=args.pack_results, out_dir=args.out_dir)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())

