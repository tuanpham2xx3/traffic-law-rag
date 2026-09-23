"""Build a guarded, replayable legal-query rewrite cache through local 9Router."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import sys
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.audit_gold_v2_9router import active_router_key  # noqa: E402
from scripts.generate_gold_provisional_9router import parse_router_wire  # noqa: E402
from traffic_eval.retrieval.ablation import load_gold_cases  # noqa: E402
from traffic_eval.retrieval.legal_query_rewrite import query_sha256  # noqa: E402


SYSTEM = """Bạn là tầng viết lại TRUY VẤN TÌM KIẾM cho RAG pháp luật giao thông Việt Nam.
Không trả lời câu hỏi, không kết luận pháp lý, không thêm mức phạt, số tiền, nồng độ, tốc độ,
số điều/khoản/điểm, ngày tháng hoặc số hiệu văn bản chưa có trong câu gốc.
Mỗi câu: giữ nguyên ý định và loại phương tiện; sửa lỗi gõ; diễn đạt lại bằng thuật ngữ pháp lý;
thêm tối đa 8 cụm từ đồng nghĩa ngắn. JSON duy nhất:
{"items":[{"source_query_sha256":"...","rewritten_query":"...","equivalent_terms":["..."]}]}"""


def _call_batch(*, base_url: str, key: str, model: str, items: list[dict[str, str]], timeout: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    payload = {
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": json.dumps({"items": items}, ensure_ascii=False)},
        ],
    }
    request = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw, usage = parse_router_wire(response.read().decode("utf-8"))
    return list(raw.get("items") or []), usage


def _batches(values: list[Any], size: int) -> list[list[Any]]:
    return [values[offset : offset + size] for offset in range(0, len(values), size)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, nargs="+", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:20128/v1")
    parser.add_argument("--model", default="ag/gemini-3.8-flash-high")
    parser.add_argument("--router-db", type=Path, default=Path(r"C:\Users\phamt\AppData\Roaming\9router\db\data.sqlite"))
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=240)
    args = parser.parse_args()

    cases = load_gold_cases(args.gold)
    unique = {query_sha256(str(case["query"])): str(case["query"]) for case in cases}
    pending = [{"source_query_sha256": digest, "query": query} for digest, query in sorted(unique.items())]
    key = active_router_key(args.router_db)
    records: dict[str, dict[str, Any]] = {}
    failures: list[dict[str, str]] = []
    usage_totals: dict[str, int] = {}

    def work(batch: list[dict[str, str]]):
        return batch, _call_batch(base_url=args.base_url, key=key, model=args.model, items=batch, timeout=args.timeout)

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        futures = [executor.submit(work, batch) for batch in _batches(pending, max(1, args.batch_size))]
        for future in concurrent.futures.as_completed(futures):
            try:
                batch, (rows, usage) = future.result()
                expected = {item["source_query_sha256"] for item in batch}
                returned: set[str] = set()
                for row in rows:
                    digest = str(row.get("source_query_sha256") or "")
                    if digest in expected:
                        records[digest] = {**row, "status": "ok"}
                        returned.add(digest)
                for digest in sorted(expected - returned):
                    failures.append({"source_query_sha256": digest, "reason": "missing_from_response"})
                for name, value in usage.items():
                    if isinstance(value, int):
                        usage_totals[name] = usage_totals.get(name, 0) + value
            except Exception as exc:  # keep other batches replayable
                failures.append({"source_query_sha256": "batch", "reason": type(exc).__name__ + ": " + str(exc)[:300]})

    output = {
        "schema_version": "legal-query-rewrite-cache-v1",
        "model": args.model,
        "query_count": len(unique),
        "record_count": len(records),
        "records": records,
        "failures": failures,
        "usage": usage_totals,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({key: output[key] for key in ("query_count", "record_count", "failures", "usage")}, ensure_ascii=False, indent=2))
    return 0 if records else 1


if __name__ == "__main__":
    raise SystemExit(main())
