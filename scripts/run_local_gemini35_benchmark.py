"""Run the reviewed local gold set with Gemini 3.5 Flash Lite and durable quota accounting."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from traffic_rag.eval_ablation.answer_benchmark import (
    PROMPT_VARIANT_FACT_SLOT_PLANNER_V4,
    run_benchmark,
)
from traffic_rag.runtime.gemini import GeminiRuntime, config_from_env


MODEL_ID = "gemini-3.5-flash-lite"
SAFE_DAILY_REQUESTS_PER_KEY = 450


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", type=Path, default=Path(".env"))
    parser.add_argument(
        "--eval-cases",
        type=Path,
        default=Path("data/laws/workspace_v2/eval/gold_scale_150/answer_dev_138/inputs_scope_corrected/eval_cases_normalized.json"),
    )
    parser.add_argument(
        "--retrieval-results",
        type=Path,
        default=Path("data/laws/workspace_v2/eval/gold_scale_150/answer_dev_138/inputs_scope_corrected/retrieval_results.jsonl"),
    )
    parser.add_argument(
        "--chunks",
        type=Path,
        default=Path("data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl"),
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("data/laws/workspace_v2/eval/gemini35_flash_lite_local"),
    )
    parser.add_argument("--max-cases", type=int, default=30)
    parser.add_argument("--case-mode", choices=("answerable", "insufficient"), default="answerable")
    args = parser.parse_args()

    config = config_from_env({}, env_path=args.env)
    config = replace(
        config,
        provider="google_gemini",
        model_id=MODEL_ID,
        usage_daily_limit=SAFE_DAILY_REQUESTS_PER_KEY,
        usage_database_path=Path("state/gemini_api_usage.sqlite3"),
    )
    if not config.api_keys:
        raise SystemExit("No Gemini keys found in GEMINI_API_KEY or GEMINI_API_KEYS")

    runtime = GeminiRuntime(config)
    report = run_benchmark(
        eval_cases_path=args.eval_cases,
        retrieval_results_path=args.retrieval_results,
        chunks_path=args.chunks,
        gemini_env=args.env,
        out_dir=args.out_dir,
        max_cases=args.max_cases,
        context_chunks=18,
        context_chars=1200,
        prompt_variant=PROMPT_VARIANT_FACT_SLOT_PLANNER_V4,
        runtime=runtime,
        model_id=MODEL_ID,
        case_mode=args.case_mode,
    )
    print(json.dumps(report["summary"], ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
