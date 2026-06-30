"""Small real-API benchmark for hosted Gemma 4 text models."""

from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from traffic_rag.runtime.gemini import load_env_file, parse_key_pool


MODELS = ("gemma-4-26b-a4b-it", "gemma-4-31b-it")


@dataclass(frozen=True)
class Case:
    case_id: str
    prompt: str
    validate: Callable[[dict[str, Any]], bool]


CASES = (
    Case(
        "arithmetic",
        'Có 120 hồ sơ. Đã xử lý 42 hồ sơ buổi sáng và thêm 42 hồ sơ buổi chiều. '
        'Chỉ trả JSON: {"remaining": <số nguyên>}.',
        lambda value: value.get("remaining") == 36,
    ),
    Case(
        "classification",
        'Phân loại câu "Tôi muốn biết mức phạt vượt đèn đỏ" vào đúng một nhãn: '
        'penalty, procedure, definition. Chỉ trả JSON: {"label": "<nhãn>"}.',
        lambda value: value.get("label") == "penalty",
    ),
    Case(
        "extraction",
        'Trích xuất từ câu "Nguyễn An nộp 3 hồ sơ ngày 20/06/2026". '
        'Chỉ trả JSON: {"name":"...","count":<số nguyên>,"date":"YYYY-MM-DD"}.',
        lambda value: value
        == {"name": "Nguyễn An", "count": 3, "date": "2026-06-20"},
    ),
    Case(
        "text_transform",
        'Đổi chuỗi "  XIN   CHÀO  " thành chữ thường, bỏ khoảng trắng thừa. '
        'Chỉ trả JSON: {"text":"..."}.',
        lambda value: value.get("text") == "xin chào",
    ),
    Case(
        "structured_list",
        'Sắp xếp tăng dần các số 9, 2, 7, 2 và loại trùng. '
        'Chỉ trả JSON: {"numbers":[<các số>]}.',
        lambda value: value.get("numbers") == [2, 7, 9],
    ),
)


def extract_last_json(text: str) -> dict[str, Any] | None:
    decoder = json.JSONDecoder()
    candidates: list[dict[str, Any]] = []
    for index, character in enumerate(text):
        if character != "{":
            continue
        try:
            value, _ = decoder.raw_decode(text[index:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            candidates.append(value)
    return candidates[-1] if candidates else None


def request_model(*, api_key: str, model: str, prompt: str, max_output_tokens: int) -> dict[str, Any]:
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "maxOutputTokens": max_output_tokens,
            "temperature": 0.0,
            "responseMimeType": "application/json",
        },
    }
    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8", "x-goog-api-key": api_key},
        method="POST",
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            body = json.loads(response.read().decode("utf-8"))
            status = response.status
    except urllib.error.HTTPError as exc:
        body = json.loads(exc.read().decode("utf-8", errors="replace"))
        status = exc.code
    latency_ms = round((time.perf_counter() - started) * 1000, 2)
    candidate = (body.get("candidates") or [{}])[0]
    parts = ((candidate.get("content") or {}).get("parts") or [])
    text = "".join(
        part.get("text", "")
        for part in parts
        if not part.get("thought")
    )
    thought_text = "".join(
        part.get("text", "")
        for part in parts
        if part.get("thought")
    )
    return {
        "http_status": status,
        "latency_ms": latency_ms,
        "finish_reason": candidate.get("finishReason"),
        "text": text,
        "thought_chars": len(thought_text),
        "usage": body.get("usageMetadata") or {},
        "error": body.get("error"),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-output-tokens", type=int, default=8192)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/laws/eval/research/gemma4_api_benchmark.json"),
    )
    args = parser.parse_args()

    values = dict(load_env_file("config/gemini.keys.env"))
    values.update(os.environ)
    keys = parse_key_pool(values.get("GEMINI_API_KEYS") or values.get("GEMINI_API_KEY"))
    if not keys:
        raise SystemExit("Không tìm thấy Gemini API key")
    api_key = keys[0]

    rows: list[dict[str, Any]] = []
    for model in MODELS:
        for case in CASES:
            response = request_model(
                api_key=api_key,
                model=model,
                prompt=case.prompt,
                max_output_tokens=args.max_output_tokens,
            )
            parsed = extract_last_json(response["text"])
            strict_json = False
            try:
                strict_json = isinstance(json.loads(response["text"]), dict)
            except json.JSONDecodeError:
                pass
            rows.append(
                {
                    "model": model,
                    "case_id": case.case_id,
                    "http_status": response["http_status"],
                    "latency_ms": response["latency_ms"],
                    "finish_reason": response["finish_reason"],
                    "correct": bool(parsed is not None and case.validate(parsed)),
                    "strict_json": strict_json,
                    "json_recovered": parsed is not None,
                    "output_chars": len(response["text"]),
                    "thought_chars": response["thought_chars"],
                    "usage": response["usage"],
                    "error": response["error"],
                }
            )
            print(
                f"{model} {case.case_id}: "
                f"correct={rows[-1]['correct']} strict_json={strict_json} "
                f"latency={response['latency_ms']}ms"
            )

    summaries = {}
    for model in MODELS:
        model_rows = [row for row in rows if row["model"] == model]
        summaries[model] = {
            "cases": len(model_rows),
            "correct": sum(row["correct"] for row in model_rows),
            "strict_json": sum(row["strict_json"] for row in model_rows),
            "json_recovered": sum(row["json_recovered"] for row in model_rows),
            "average_latency_ms": round(
                statistics.mean(row["latency_ms"] for row in model_rows), 2
            ),
            "p95_latency_ms": sorted(row["latency_ms"] for row in model_rows)[
                max(0, math.ceil(len(model_rows) * 0.95) - 1)
            ],
        }

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "max_output_tokens": args.max_output_tokens,
        "cases_per_model": len(CASES),
        "summaries": summaries,
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summaries, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
