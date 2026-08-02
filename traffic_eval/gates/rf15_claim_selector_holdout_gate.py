"""Fail-closed shadow gate for a frozen RF15 claim-selector holdout.

The gate reads questions only in memory and persists HMACs/IDs/counts.  It is
intentionally separate from WP0 so a sealed holdout cannot be used as a tuning
loop or accidentally become part of the ordinary development matrix.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import json
from pathlib import Path
from typing import Any

import yaml

from traffic_rag.runtime.legal_candidate_selector import SELECTOR_VERSION, select_claim_aware_evidence
from traffic_rag.runtime.legal_claims import CLAIM_DECOMPOSITION_VERSION, build_evidence_claim_plan
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig


HOLDOUT_GATE_VERSION = "rf15-claim-selector-holdout-gate-v1"
MATRIX_FIELDS = (
    "case_id", "query_hmac", "answerable", "expected_citation_count",
    "retrieval_hit_at_50", "selector_pass", "selector_reason_code",
    "selector_admitted_ids", "selector_covered_claim_ids",
    "selector_uncovered_claim_ids", "selector_expected_hit_any",
    "selector_expected_hit_all",
)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _query_hmac(query: str, key: str | None) -> str:
    secret = (key or "rf15-holdout-redacted").encode("utf-8")
    return hmac.new(secret, query.encode("utf-8"), hashlib.sha256).hexdigest()


def _safe_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def run_holdout(*, holdout_path: Path, chunks_path: Path, out_dir: Path, hmac_key: str | None = None) -> dict[str, Any]:
    payload = yaml.safe_load(holdout_path.read_text(encoding="utf-8")) or {}
    cases = payload.get("cases") if isinstance(payload, dict) else None
    if not isinstance(cases, list) or not cases:
        raise ValueError("holdout must contain a non-empty cases list")
    frozen = payload.get("status") == "frozen" and bool(payload.get("approval_authority"))
    retriever = RuntimeRetriever(RuntimeRetrieverConfig(chunks_path=chunks_path, top_k=10, candidate_k=50))
    rows: list[dict[str, Any]] = []
    for case in cases:
        case_id = str(case.get("id") or "<missing>")
        query = str(case.get("question") or "")
        expected = tuple(str(value) for value in (case.get("expected_citations") or ()))
        result: dict[str, Any] = {
            "case_id": case_id,
            "query_hmac": _query_hmac(query, hmac_key),
            "answerable": bool(case.get("answerable")),
            "expected_citation_count": len(expected),
            "retrieval_hit_at_50": False,
            "selector_pass": False,
            "selector_reason_code": "unanswerable_holdout_case" if not case.get("answerable") else "pending",
            "selector_admitted_ids": [],
            "selector_covered_claim_ids": [],
            "selector_uncovered_claim_ids": [],
            "selector_expected_hit_any": False,
            "selector_expected_hit_all": False,
        }
        if not case.get("answerable"):
            rows.append(result)
            continue
        retrieval = retriever.retrieve(query)
        pool_ids = tuple(str(value) for value in (retrieval.get("candidate_pool_ids") or [])[:50])
        ranks = {
            str(item.get("chunk_id")): int(item.get("rank") or 10_000)
            for item in (retrieval.get("candidate_pool") or retrieval.get("ranked_chunks") or [])
            if isinstance(item, dict) and item.get("chunk_id")
        }
        pool_chunks = [retriever.chunks_by_id[value] for value in pool_ids if value in retriever.chunks_by_id]
        context_chunks = [
            retriever.chunks_by_id[value]
            for value in (retrieval.get("retrieved_chunk_ids") or [])
            if value in retriever.chunks_by_id
        ]
        plan = build_evidence_claim_plan(query)
        selection = select_claim_aware_evidence(
            query,
            retrieval,
            context_chunks,
            candidate_pool_chunks=pool_chunks or None,
            claim_plan=plan,
        )
        admitted = set(selection.admitted_chunk_ids)
        expected_hit = [value for value in expected if value in admitted]
        result.update({
            "retrieval_hit_at_50": any(ranks.get(value, 10_000) <= 50 for value in expected),
            "selector_pass": selection.passed,
            "selector_reason_code": selection.reason_code,
            "selector_admitted_ids": list(selection.admitted_chunk_ids),
            "selector_covered_claim_ids": list(selection.covered_claim_ids),
            "selector_uncovered_claim_ids": list(selection.uncovered_claim_ids),
            "selector_expected_hit_any": bool(expected_hit),
            "selector_expected_hit_all": bool(expected) and len(expected_hit) == len(expected),
        })
        rows.append(result)

    answerable_rows = [row for row in rows if row["answerable"]]
    report = {
        "gate_version": HOLDOUT_GATE_VERSION,
        "selector_version": SELECTOR_VERSION,
        "claim_decomposition_version": CLAIM_DECOMPOSITION_VERSION,
        "holdout": {
            "path": str(holdout_path),
            "sha256": _sha256_file(holdout_path),
            "status": payload.get("status"),
            "approval_authority_present": bool(payload.get("approval_authority")),
            "case_count": len(cases),
        },
        "metrics": {
            "case_count": len(rows),
            "answerable_count": len(answerable_rows),
            "selector_pass_count": sum(bool(row["selector_pass"]) for row in answerable_rows),
            "selector_pass_rate": (
                sum(bool(row["selector_pass"]) for row in answerable_rows) / len(answerable_rows)
                if answerable_rows else 0.0
            ),
            "selector_expected_hit_any_count": sum(bool(row["selector_expected_hit_any"]) for row in answerable_rows),
            "selector_expected_hit_all_count": sum(bool(row["selector_expected_hit_all"]) for row in answerable_rows),
            "retrieval_hit_at_50_count": sum(bool(row["retrieval_hit_at_50"]) for row in answerable_rows),
        },
        "redaction": {"raw_query_persisted": False, "query_field": "query_hmac"},
    }
    # This is a readiness gate, not a tuning report: any incomplete freeze or
    # uncovered claim keeps the selector out of canary/serve.
    report["decision"] = "pass" if frozen and all(row["selector_pass"] for row in answerable_rows) else "blocked_preflight"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "holdout-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (out_dir / "holdout-matrix.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=MATRIX_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: _safe_json(row.get(field)) if isinstance(row.get(field), (list, dict)) else row.get(field, "") for field in MATRIX_FIELDS})
    (out_dir / "summary.md").write_text(
        f"# RF15 claim-selector holdout\n\nDecision: **{report['decision']}**\n\n"
        f"Answerable: **{report['metrics']['answerable_count']}**; selector pass rate: **{report['metrics']['selector_pass_rate']:.2%}**.\n",
        encoding="utf-8",
    )
    return {"report": report, "rows": rows}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--holdout", type=Path, required=True)
    parser.add_argument("--chunks-path", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--hmac-key")
    args = parser.parse_args()
    result = run_holdout(
        holdout_path=args.holdout,
        chunks_path=args.chunks_path,
        out_dir=args.out_dir,
        hmac_key=args.hmac_key,
    )
    print(json.dumps({"decision": result["report"]["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 0 if result["report"]["decision"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
