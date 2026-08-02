"""Quota-aware Gemini runtime comparison benchmark.

This harness deliberately goes through ``GeminiRuntime`` instead of calling the
Google endpoint directly, so API key rotation and SQLite quota accounting stay
on the same path as production.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import time
import uuid
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from traffic_rag.api_usage import load_usage_profiles
from traffic_rag.runtime.cache import sha256_text
from traffic_rag.runtime.gemini import (
    GeminiRuntime,
    GeminiRuntimeConfig,
    GeminiRuntimeError,
    config_from_env,
    parse_json_object_text,
)


DEFAULT_OUTPUT = Path("data/laws/eval/research/gemini_runtime_comparison.json")


@dataclass(frozen=True)
class BenchmarkCase:
    case_id: str
    prompt: str
    expected_json: dict[str, Any] | None = None


DEFAULT_CASES = (
    BenchmarkCase(
        case_id="arithmetic",
        prompt=(
            'Có 120 hồ sơ. Đã xử lý 42 hồ sơ buổi sáng và thêm 42 hồ sơ buổi chiều. '
            'Chỉ trả JSON object: {"remaining": <số nguyên>}.'
        ),
        expected_json={"remaining": 36},
    ),
    BenchmarkCase(
        case_id="classification",
        prompt=(
            'Phân loại câu "Tôi muốn biết mức phạt vượt đèn đỏ" vào đúng một nhãn: '
            'penalty, procedure, definition. Chỉ trả JSON object: {"label": "<nhãn>"}.'
        ),
        expected_json={"label": "penalty"},
    ),
    BenchmarkCase(
        case_id="extraction",
        prompt=(
            'Trích xuất từ câu "Nguyễn An nộp 3 hồ sơ ngày 20/06/2026". '
            'Chỉ trả JSON object: {"name":"...","count":<số nguyên>,"date":"YYYY-MM-DD"}.'
        ),
        expected_json={"name": "Nguyễn An", "count": 3, "date": "2026-06-20"},
    ),
    BenchmarkCase(
        case_id="text_transform",
        prompt=(
            'Đổi chuỗi "  XIN   CHÀO  " thành chữ thường, bỏ khoảng trắng thừa. '
            'Chỉ trả JSON object: {"text":"..."}.'
        ),
        expected_json={"text": "xin chào"},
    ),
    BenchmarkCase(
        case_id="structured_list",
        prompt=(
            "Sắp xếp tăng dần các số 9, 2, 7, 2 và loại trùng. "
            'Chỉ trả JSON object: {"numbers":[<các số>]}.'
        ),
        expected_json={"numbers": [2, 7, 9]},
    ),
)


def benchmark_response_validator(response: dict[str, Any]) -> dict[str, Any]:
    """Accept any JSON object shape while preserving runtime metadata handling."""
    if not isinstance(response, dict):
        raise GeminiRuntimeError("malformed_response")
    return {"answer": json.dumps(response, ensure_ascii=False, sort_keys=True), "citations": []}


def extract_last_json(text: str) -> dict[str, Any] | None:
    decoder = json.JSONDecoder()
    candidates: list[dict[str, Any]] = []
    for index, character in enumerate(str(text)):
        if character != "{":
            continue
        try:
            value, _ = decoder.raw_decode(str(text)[index:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            candidates.append(value)
    return candidates[-1] if candidates else None


def extract_response_json(answer_text: str) -> dict[str, Any] | None:
    parsed = parse_json_object_text(answer_text)
    if parsed is not None:
        nested_answer = parsed.get("answer")
        if isinstance(nested_answer, str):
            nested = parse_json_object_text(nested_answer) or extract_last_json(nested_answer)
            if nested is not None:
                return nested
        return parsed
    return extract_last_json(answer_text)


def strict_json_object(text: str) -> bool:
    try:
        return isinstance(json.loads(text), dict)
    except json.JSONDecodeError:
        return False


def load_cases(path: Path | None, *, limit: int | None = None) -> list[BenchmarkCase]:
    if path is None:
        cases = list(DEFAULT_CASES)
    else:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError("cases JSON must be a list")
        cases = [case_from_mapping(item) for item in raw]
    if limit is not None:
        cases = cases[: max(0, int(limit))]
    if not cases:
        raise ValueError("benchmark needs at least one case")
    return cases


def case_from_mapping(value: Any) -> BenchmarkCase:
    if not isinstance(value, dict):
        raise ValueError("each case must be an object")
    case_id = str(value.get("case_id") or "").strip()
    prompt = str(value.get("prompt") or "").strip()
    expected = value.get("expected_json")
    if not case_id or not prompt:
        raise ValueError("each case needs case_id and prompt")
    if expected is not None and not isinstance(expected, dict):
        raise ValueError(f"case {case_id} expected_json must be an object")
    return BenchmarkCase(case_id=case_id, prompt=prompt, expected_json=expected)


def config_for_model(
    *,
    env_path: Path,
    model: str,
    max_output_tokens: int | None,
) -> GeminiRuntimeConfig:
    env = dict(os.environ)
    env["GEMINI_PRIMARY_MODEL"] = model
    config = config_from_env(env, env_path=env_path)
    profile = load_usage_profiles(config.usage_profiles_path).get(model)
    if profile is not None:
        config = replace(
            config,
            usage_rpm_limit=profile.rpm,
            usage_daily_limit=profile.rpd,
            usage_tpm_limit=profile.tpm,
        )
    if max_output_tokens is not None:
        config = replace(config, max_output_tokens=max(1, int(max_output_tokens)))
    return config


def run_case(
    *,
    runtime: GeminiRuntime,
    model: str,
    case: BenchmarkCase,
    repeat_index: int,
    max_key_attempts: int | None,
    include_answers: bool,
) -> dict[str, Any]:
    result = runtime.generate(
        prompt=case.prompt,
        query=case.case_id,
        request_id=f"bench-{case.case_id}-{repeat_index}-{uuid.uuid4()}",
        task_role="benchmark",
        response_validator=benchmark_response_validator,
        max_key_attempts=max_key_attempts,
    )
    answer_text = str(result.get("answer") or "")
    parsed = extract_response_json(answer_text) if result.get("ok") else None
    correct = parsed == case.expected_json if case.expected_json is not None else None
    meta = result.get("meta") if isinstance(result.get("meta"), dict) else {}
    row = {
        "model": model,
        "case_id": case.case_id,
        "repeat_index": repeat_index,
        "prompt_sha256": sha256_text(case.prompt),
        "ok": bool(result.get("ok")),
        "correct": correct,
        "strict_json": strict_json_object(answer_text) if result.get("ok") else False,
        "json_recovered": parsed is not None,
        "parsed": parsed,
        "expected_json": case.expected_json,
        "latency_ms": round(float(meta.get("latency_ms") or 0.0), 2),
        "provider_attempts": int(meta.get("provider_attempts") or 0),
        "key_rotation_count": int(meta.get("key_rotation_count") or 0),
        "provider_error_class": meta.get("provider_error_class"),
        "usage": meta.get("usage") if isinstance(meta.get("usage"), dict) else {},
        "error": result.get("error"),
    }
    if include_answers:
        row["answer"] = answer_text
    return row


def percentile(values: Iterable[float], ratio: float) -> float | None:
    ordered = sorted(float(value) for value in values)
    if not ordered:
        return None
    index = max(0, math.ceil(len(ordered) * ratio) - 1)
    return round(ordered[index], 2)


def summarize_rows(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    summaries: dict[str, dict[str, Any]] = {}
    for model in sorted({str(row["model"]) for row in rows}):
        model_rows = [row for row in rows if row["model"] == model]
        latencies = [float(row["latency_ms"]) for row in model_rows if row.get("ok")]
        judged = [row for row in model_rows if row.get("correct") is not None]
        errors: dict[str, int] = {}
        for row in model_rows:
            error_class = None
            if isinstance(row.get("error"), dict):
                error_class = row["error"].get("class")
            error_class = error_class or row.get("provider_error_class")
            if error_class:
                errors[str(error_class)] = errors.get(str(error_class), 0) + 1
        summaries[model] = {
            "cases": len(model_rows),
            "ok": sum(1 for row in model_rows if row.get("ok")),
            "correct": sum(1 for row in judged if row.get("correct") is True),
            "accuracy": (
                round(sum(1 for row in judged if row.get("correct") is True) / len(judged), 4)
                if judged
                else None
            ),
            "strict_json": sum(1 for row in model_rows if row.get("strict_json")),
            "json_recovered": sum(1 for row in model_rows if row.get("json_recovered")),
            "average_latency_ms": round(statistics.mean(latencies), 2) if latencies else None,
            "p95_latency_ms": percentile(latencies, 0.95),
            "input_tokens": sum(int((row.get("usage") or {}).get("input_tokens") or 0) for row in model_rows),
            "output_tokens": sum(int((row.get("usage") or {}).get("output_tokens") or 0) for row in model_rows),
            "thought_tokens": sum(int((row.get("usage") or {}).get("thought_tokens") or 0) for row in model_rows),
            "total_tokens": sum(int((row.get("usage") or {}).get("total_tokens") or 0) for row in model_rows),
            "errors": errors,
        }
    return summaries


def run_benchmark(args: argparse.Namespace) -> dict[str, Any]:
    cases = load_cases(args.cases_json, limit=args.limit_cases)
    base_config = config_from_env(dict(os.environ), env_path=args.env_path)
    models = args.models or [base_config.model_id]
    rows: list[dict[str, Any]] = []
    usage_before: dict[str, list[dict[str, object]]] = {}
    usage_after: dict[str, list[dict[str, object]]] = {}

    for model in models:
        config = config_for_model(
            env_path=args.env_path,
            model=model,
            max_output_tokens=args.max_output_tokens,
        )
        if config.provider != "google_gemini":
            raise SystemExit(
                f"{model}: GEMINI_PROVIDER must be google_gemini for a real API benchmark"
            )
        if not config.api_keys:
            raise SystemExit(f"{model}: missing GEMINI_API_KEYS")
        runtime = GeminiRuntime(config)
        usage_before[model] = runtime.usage_status()
        for repeat_index in range(args.repeat):
            for case in cases:
                row = run_case(
                    runtime=runtime,
                    model=model,
                    case=case,
                    repeat_index=repeat_index,
                    max_key_attempts=args.max_key_attempts,
                    include_answers=args.include_answers,
                )
                rows.append(row)
                print(
                    f"{model} {case.case_id}#{repeat_index}: "
                    f"ok={row['ok']} correct={row['correct']} "
                    f"latency={row['latency_ms']}ms"
                )
                if args.sleep_seconds > 0:
                    time.sleep(args.sleep_seconds)
        usage_after[model] = runtime.usage_status()

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "env_path": str(args.env_path),
        "models": models,
        "cases_per_model": len(cases) * args.repeat,
        "repeat": args.repeat,
        "include_answers": bool(args.include_answers),
        "summaries": summarize_rows(rows),
        "usage_before": usage_before,
        "usage_after": usage_after,
        "rows": rows,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run a quota-aware GeminiRuntime comparison benchmark."
    )
    parser.add_argument("--env-path", type=Path, default=Path("config/gemini.keys.env"))
    parser.add_argument("--model", dest="models", action="append")
    parser.add_argument("--cases-json", type=Path)
    parser.add_argument("--limit-cases", type=int)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--max-key-attempts", type=int)
    parser.add_argument("--max-output-tokens", type=int)
    parser.add_argument("--sleep-seconds", type=float, default=0.0)
    parser.add_argument("--include-answers", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    args.repeat = max(1, int(args.repeat))

    cases = load_cases(args.cases_json, limit=args.limit_cases)
    base_config = config_from_env(dict(os.environ), env_path=args.env_path)
    models = args.models or [base_config.model_id]
    if args.dry_run:
        print(
            json.dumps(
                {
                    "env_path": str(args.env_path),
                    "provider": base_config.provider,
                    "default_model": base_config.model_id,
                    "key_count": len(base_config.api_keys),
                    "models": models,
                    "cases_per_model": len(cases) * args.repeat,
                    "output": str(args.output),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    report = run_benchmark(args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report["summaries"], ensure_ascii=False, indent=2))
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
