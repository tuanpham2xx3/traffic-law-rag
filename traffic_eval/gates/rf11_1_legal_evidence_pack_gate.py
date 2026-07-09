"""RF11.1 legal evidence pack gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from traffic_rag.legal_evidence import build_evidence_pack
from traffic_rag.legal_evidence.store import DEFAULT_CORPUS, DEFAULT_INDEX_DIR, load_corpus_by_chunk_id, load_legal_indexes


DEFAULT_OUT_DIR = Path("data/laws/eval/rf11/rf11_1_evidence_pack")
DECISION_PASS = "rf11_1_legal_evidence_pack_pass"
DECISION_PASS_WITH_WARNINGS = "rf11_1_legal_evidence_pack_pass_with_warnings"
DECISION_BLOCKED = "rf11_1_legal_evidence_pack_blocked"


SMOKE_CASES = [
    {
        "case_id": "rf11_1_clause_enumeration_nd168_32_1",
        "query": "Các hành vi vi phạm tại khoản 1 Điều 32 gồm những gì?",
        "seed_hint": "ND-168-2024::dieu_32::khoan_1",
        "expect_required_units": True,
    },
    {
        "case_id": "rf11_1_point_lookup_nd168_32_1_b",
        "query": "Điểm b khoản 1 Điều 32 quy định gì?",
        "seed_hint": "ND-168-2024::dieu_32::khoan_1::diem_b",
        "expect_required_units": False,
    },
]


def _seed_chunk_ids(location_index: dict[str, Any], hint: str) -> list[str]:
    locations = location_index.get("locations") or {}
    return list(locations.get(hint) or [])


def build_report(*, index_dir: Path, corpus: Path, out_dir: Path) -> dict[str, Any]:
    if not index_dir.is_dir():
        return {"decision": DECISION_BLOCKED, "blocked_reason": "missing_index_dir", "index_dir": str(index_dir)}
    if not corpus.is_file():
        return {"decision": DECISION_BLOCKED, "blocked_reason": "missing_corpus", "corpus": str(corpus)}
    indexes = load_legal_indexes(index_dir)
    corpus_by_id = load_corpus_by_chunk_id(corpus)
    packs = []
    failures = []
    for case in SMOKE_CASES:
        seeds = _seed_chunk_ids(indexes["location_index"], case["seed_hint"])
        pack = build_evidence_pack(
            query=case["query"],
            retrieved_chunk_ids=seeds[:3],
            legal_indexes=indexes,
            corpus_by_id=corpus_by_id,
        )
        pack_row = pack.as_dict() | {"case_id": case["case_id"], "seed_chunk_ids": seeds[:3]}
        packs.append(pack_row)
        if not pack.allowed_chunk_ids:
            failures.append({"case_id": case["case_id"], "failure": "empty_allowed_chunk_ids"})
        if not all("::" in chunk_id for chunk_id in pack.allowed_chunk_ids):
            failures.append({"case_id": case["case_id"], "failure": "non_chunk_id_allowed_citation"})
        if case["expect_required_units"] and not pack.required_legal_units:
            failures.append({"case_id": case["case_id"], "failure": "missing_required_legal_units"})
    warning_count = sum(len(pack.get("warnings") or []) for pack in packs)
    if failures:
        decision = DECISION_BLOCKED
    elif warning_count:
        decision = DECISION_PASS_WITH_WARNINGS
    else:
        decision = DECISION_PASS
    report = {
        "campaign": "RF11.1",
        "decision": decision,
        "index_dir": str(index_dir),
        "corpus": str(corpus),
        "packs": packs,
        "failures": failures,
        "warning_count": warning_count,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "rf11_1_legal_evidence_pack_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (out_dir / "rf11_1_legal_evidence_pack_results.jsonl").write_text(
        "".join(json.dumps(pack, ensure_ascii=False, sort_keys=True) + "\n" for pack in packs),
        encoding="utf-8",
    )
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index-dir", type=Path, default=DEFAULT_INDEX_DIR)
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(index_dir=args.index_dir, corpus=args.corpus, out_dir=args.out_dir)
    print(json.dumps({"decision": report["decision"], "warning_count": report.get("warning_count"), "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())

