"""Fail-closed finalization gate for the frozen corpus-v2 demo release."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from traffic_rag.corpus_release import validate_release, warm_release


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _metric(report: dict[str, Any], variant: str, name: str) -> float:
    return float(report["summary"][variant][name])


def finalize(
    *,
    release_dir: Path,
    common_report_path: Path,
    fee_report_path: Path,
    out_path: Path,
) -> dict[str, Any]:
    release = validate_release(release_dir)
    warm = warm_release(release_dir)
    common = _load(common_report_path)
    fee = _load(fee_report_path)

    checks = {
        "release_chunk_count_5612": int(warm["chunks"]) == 5612,
        "common_case_count_76": int(common["case_count"]) == 76,
        "common_bm25_full_all_recall_at_10_gte_0_78": _metric(common, "bm25_full", "all_recall_at_10") >= 0.78,
        "common_safe_router_all_recall_at_10_gte_0_67": _metric(common, "bm25_safe_router", "all_recall_at_10") >= 0.67,
        "common_bm25_empty_result_rate_zero": _metric(common, "bm25_full", "empty_result_rate") == 0.0,
        "fee_case_count_24": int(fee["case_count"]) == 24,
        "fee_safe_router_all_recall_at_10_gte_0_90": _metric(fee, "bm25_safe_router", "all_recall_at_10") >= 0.90,
        "fee_hybrid_all_recall_at_10_gte_0_95": _metric(fee, "hybrid_bm25_e5_base_bm25_2x_rrf", "all_recall_at_10") >= 0.95,
        "fee_supporting_doc_recall_at_10_equals_1": _metric(fee, "bm25_safe_router", "mean_supporting_doc_recall_at_10") == 1.0,
    }
    passed = all(checks.values())
    result = {
        "schema_version": "corpus-v2-freeze-v1",
        "decision": "approved_for_demo" if passed else "blocked",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "release": {
            "corpus_version": release["corpus_version"],
            "fingerprint": release["fingerprint"],
            "path": release_dir.as_posix(),
            "chunks": warm["chunks"],
            "files": release["files"],
        },
        "benchmarks": {
            "common_gold": {
                "cases": common["case_count"],
                "bm25_full_all_recall_at_10": _metric(common, "bm25_full", "all_recall_at_10"),
                "bm25_full_mrr_at_10": _metric(common, "bm25_full", "mrr_at_10"),
                "safe_router_all_recall_at_10": _metric(common, "bm25_safe_router", "all_recall_at_10"),
            },
            "fee_smoke": {
                "cases": fee["case_count"],
                "safe_router_all_recall_at_10": _metric(fee, "bm25_safe_router", "all_recall_at_10"),
                "safe_router_mrr_at_10": _metric(fee, "bm25_safe_router", "mrr_at_10"),
                "best_hybrid_all_recall_at_10": _metric(fee, "hybrid_bm25_e5_base_bm25_2x_rrf", "all_recall_at_10"),
            },
        },
        "checks": checks,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if not passed:
        failed = [name for name, value in checks.items() if not value]
        raise RuntimeError(f"corpus freeze blocked: {failed}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--release-dir", type=Path, required=True)
    parser.add_argument("--common-report", type=Path, required=True)
    parser.add_argument("--fee-report", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = finalize(
        release_dir=args.release_dir,
        common_report_path=args.common_report,
        fee_report_path=args.fee_report,
        out_path=args.out,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
