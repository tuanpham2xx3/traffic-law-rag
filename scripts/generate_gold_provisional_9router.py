"""Generate a small source-grounded provisional Gold draft through local 9Router.

Never mark synthetic cases human-approved. Do not use sealed evaluation cases.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import urllib.request
from pathlib import Path
from typing import Any

import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.audit_gold_v2_9router import active_router_key  # noqa: E402
from scripts.build_gold_pdf_review_html import citation_payload  # noqa: E402
from traffic_eval.gold_v2.core import normalize_text  # noqa: E402


SYSTEM = """Bạn tạo CÂU HỎI KIỂM THỬ RAG pháp luật giao thông Việt Nam từ đúng các đoạn nguồn được cung cấp.
Không dùng trí nhớ/web. Mỗi đoạn tạo tối đa một câu hỏi tự nhiên (người dân hỏi), đáp án ngắn, 1-3 fact độc lập.
Không hỏi về văn bản/điều số mấy đơn thuần. Không bịa mức phạt, ngoại lệ, ngày hiệu lực.
Nếu đoạn thiếu ngữ cảnh để trả lời an toàn, bỏ qua.
Trả về JSON duy nhất: {"cases":[{"source_chunk_id":"ID được đưa vào","question":"...","expected_answer":"...","required_facts":["..."],"risk_note":"..."}]}.
Không tự đánh giá pass hay human-approved."""


def parse_router_wire(wire: str) -> tuple[dict, dict]:
    if wire.lstrip().startswith("data:"):
        pieces = []
        usage = {}
        for line in wire.splitlines():
            if not line.startswith("data:"):
                continue
            fragment = line[5:].strip()
            if not fragment or fragment == "[DONE]":
                continue
            event = json.loads(fragment)
            for choice in event.get("choices") or []:
                delta = choice.get("delta") or {}
                if delta.get("content"):
                    pieces.append(str(delta["content"]))
            usage = event.get("usage") or usage
        content = "".join(pieces)
    else:
        raw = json.loads(wire)
        content = str(raw["choices"][0]["message"]["content"])
        usage = raw.get("usage") or {}
    start, end = content.find("{"), content.rfind("}")
    if start < 0 or end < start:
        raise ValueError("Gemini response contains no JSON object")
    return json.loads(content[start : end + 1]), usage


def select_sources(chunks: list[dict], *, count: int, seed: int) -> list[dict]:
    eligible = [
        row for row in chunks
        if (row.get("article_path") or {}).get("article")
        and (row.get("article_path") or {}).get("clause")
        and 180 <= len(str(row.get("text") or "")) <= 1300
        and row.get("page_start")
    ]
    random.Random(seed).shuffle(eligible)
    result: list[dict] = []
    seen_docs: set[str] = set()
    for row in eligible:
        doc_id = str(row.get("doc_id") or "")
        if doc_id not in seen_docs:
            result.append(row)
            seen_docs.add(doc_id)
        if len(result) >= count:
            break
    return result


def call_router(*, url: str, key: str, model: str, sources: list[dict], timeout: int,
                system: str = SYSTEM) -> tuple[dict, dict]:
    evidence = [{
        "chunk_id": row["chunk_id"], "doc_id": row["doc_id"],
        "title": row.get("title"), "page": row.get("page_start"),
        "text": row.get("text"),
    } for row in sources]
    payload = {
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps({"sources": evidence}, ensure_ascii=False)},
        ],
    }
    request = urllib.request.Request(
        url.rstrip("/") + "/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return parse_router_wire(response.read().decode("utf-8"))


def validate_generated(raw: dict, sources: list[dict], existing_questions: set[str]) -> tuple[list[dict], list[dict]]:
    by_id = {str(row["chunk_id"]): row for row in sources}
    accepted, rejected = [], []
    seen = set(existing_questions)
    for row in raw.get("cases") or []:
        if not isinstance(row, dict):
            rejected.append({"reason": "not_object"})
            continue
        chunk_id = str(row.get("source_chunk_id") or "")
        question = str(row.get("question") or "").strip()
        answer = str(row.get("expected_answer") or "").strip()
        facts = [str(value).strip() for value in row.get("required_facts") or [] if str(value).strip()]
        normalized = normalize_text(question)
        if chunk_id not in by_id or not question or not answer or not facts or normalized in seen:
            rejected.append({"source_chunk_id": chunk_id, "reason": "invalid_source_or_empty_or_duplicate"})
            continue
        seen.add(normalized)
        source = by_id[chunk_id]
        accepted.append({
            "id": "synthetic_" + hashlib.sha256((chunk_id + question).encode("utf-8")).hexdigest()[:12],
            "split": "dev",
            "status": "provisional_ai_generated",
            "question": question,
            "answerable": True,
            "domain": (source.get("topics") or ["unknown"])[0],
            "expected_answer": answer,
            "required_facts": [{"text": text, "supported_by": [chunk_id]} for text in facts],
            "expected_citations": [chunk_id],
            "source_provenance": {
                "origin": "gemini_9router_provisional",
                "doc_id": source["doc_id"],
                "source_page": source["page_start"],
                "risk_note": str(row.get("risk_note") or ""),
            },
        })
    return accepted, rejected


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--existing-gold", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--count", type=int, default=6)
    parser.add_argument("--seed", type=int, default=20260916)
    parser.add_argument("--base-url", default="http://127.0.0.1:20128/v1")
    parser.add_argument("--model", default="ag/gemini-3.1-pro-low")
    parser.add_argument("--router-db", type=Path, default=Path(r"C:\Users\phamt\AppData\Roaming\9router\db\data.sqlite"))
    parser.add_argument("--timeout", type=int, default=240)
    args = parser.parse_args()
    with args.chunks.open(encoding="utf-8") as handle:
        chunks = [json.loads(line) for line in handle if line.strip()]
    sources = select_sources(chunks, count=args.count, seed=args.seed)
    existing = yaml.safe_load(args.existing_gold.read_text(encoding="utf-8")) or {}
    existing_questions = {normalize_text(str(case.get("question") or "")) for case in existing.get("cases") or []}
    if len(sources) < args.count:
        raise SystemExit("not enough eligible distinct documents")
    raw, usage = call_router(
        url=args.base_url, key=active_router_key(args.router_db), model=args.model,
        sources=sources, timeout=args.timeout,
    )
    accepted, rejected = validate_generated(raw, sources, existing_questions)
    by_id = {str(row["chunk_id"]): row for row in sources}
    output_html = args.out.with_suffix(".html")
    for case in accepted:
        source = citation_payload(case["expected_citations"][0], by_id,
                                  Path("data/laws/workspace_v2/sources/pdfs"), output_html)
        if source.get("error"):
            raise SystemExit(f"source validation failed: {source['error']}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(yaml.safe_dump({"schema_version": "provisional-synthetic-gold-v1", "cases": accepted},
                                       allow_unicode=True, sort_keys=False), encoding="utf-8")
    args.out.with_suffix(".run.json").write_text(json.dumps({
        "model": args.model, "seed": args.seed, "source_chunk_ids": [row["chunk_id"] for row in sources],
        "accepted": len(accepted), "rejected": rejected, "usage": usage,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"accepted": len(accepted), "rejected": rejected, "usage": usage}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
