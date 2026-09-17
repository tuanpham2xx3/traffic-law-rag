"""Audit legacy Gold v2 against the isolated clean corpus using Gemini/9Router.

The audit is read-only with respect to both the source Gold files and corpus.
It retrieves evidence from the clean candidate and asks Gemini for structured,
case-level verdicts. Results are advisory and written to a separate directory.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import sqlite3
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from traffic_corpus.chunking.bm25 import build_bm25_index, search

DOC_ALIASES = {"LAW-TTATGTDB-2024": ("LAW-TTATGTDB-2024-P1", "LAW-TTATGTDB-2024-P2")}

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(1024 * 1024):
            digest.update(block)
    return "sha256:" + digest.hexdigest()


def active_router_key(sqlite_path: Path) -> str:
    connection = sqlite3.connect(sqlite_path)
    try:
        row = connection.execute(
            "SELECT key FROM apiKeys WHERE isActive = 1 ORDER BY createdAt DESC LIMIT 1"
        ).fetchone()
    finally:
        connection.close()
    if not row or not row[0]:
        raise RuntimeError("9Router has no active local API key")
    return str(row[0])


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_gold(paths: list[Path]) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for path in paths:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        split_cases = raw.get("cases")
        if not isinstance(split_cases, list):
            raise ValueError(f"{path} does not contain a cases list")
        for case in split_cases:
            row = dict(case)
            row["_source_gold"] = path.as_posix()
            cases.append(row)
    ids = [str(case.get("id")) for case in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate Gold case IDs")
    return cases


def compact_case(case: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": case.get("id"),
        "split": case.get("split"),
        "question": case.get("question"),
        "answerable": case.get("answerable"),
        "domain": case.get("domain"),
        "reasoning_type": case.get("reasoning_type"),
        "as_of_date": case.get("as_of_date"),
        "expected_doc_ids": case.get("expected_doc_ids") or [],
        "expected_answer": case.get("expected_answer"),
        "required_facts": case.get("required_facts") or [],
        "forbidden_claims": case.get("forbidden_claims") or [],
        "expected_citations_v1": case.get("expected_citations") or case.get("relevant_chunk_ids") or [],
    }


def evidence_for_case(
    case: dict[str, Any],
    *,
    chunks: list[dict[str, Any]],
    chunks_by_id: dict[str, dict[str, Any]],
    index: dict[str, Any],
    top_k: int,
) -> list[dict[str, Any]]:
    question = str(case.get("question") or "")
    expected_docs = [
        alias
        for value in case.get("expected_doc_ids") or []
        for alias in DOC_ALIASES.get(str(value), (str(value),))
    ]
    result_ids: list[str] = []

    # Preserve exact legacy IDs when the clean chunker generated the same ID.
    for chunk_id in case.get("expected_citations") or case.get("relevant_chunk_ids") or []:
        if str(chunk_id) in chunks_by_id:
            result_ids.append(str(chunk_id))

    # Retrieve inside each expected document, then add global evidence. This
    # gives the reviewer both the claimed source and plausible counter-evidence.
    per_doc = max(2, top_k // max(1, len(expected_docs)))
    for doc_id in expected_docs:
        result_ids.extend(
            str(row["chunk_id"])
            for row in search(index, question, top_k=per_doc, doc_id=doc_id, query_strategy="normalized_rerank")
        )
    result_ids.extend(
        str(row["chunk_id"])
        for row in search(index, question, top_k=top_k, query_strategy="normalized_rerank")
    )

    selected: list[dict[str, Any]] = []
    seen: set[str] = set()
    for chunk_id in result_ids:
        if chunk_id in seen or chunk_id not in chunks_by_id:
            continue
        seen.add(chunk_id)
        chunk = chunks_by_id[chunk_id]
        text = str(chunk.get("text") or "")
        selected.append(
            {
                "chunk_id": chunk_id,
                "doc_id": chunk.get("doc_id"),
                "article_path": chunk.get("article_path"),
                "page_start": chunk.get("page_start"),
                "page_end": chunk.get("page_end"),
                "text": text[:2500],
            }
        )
        if len(selected) >= top_k + 2:
            break
    return selected


SYSTEM_PROMPT = """Bạn là kiểm định viên Gold Question cho RAG pháp luật giao thông Việt Nam.
Chỉ dùng EVIDENCE được cung cấp, không dùng trí nhớ hoặc web. Kiểm tra câu hỏi,
expected_answer, required_facts, forbidden_claims, expected_doc_ids và căn cứ.
Không sửa Gold. Nếu evidence thiếu, kết luận insufficient_evidence, không đoán.

Trả về JSON object duy nhất theo schema:
{"decisions":[{"id":"...","verdict":"pass|needs_fix|insufficient_evidence",
"severity":"none|low|medium|high|critical","issue_types":["..."],
"supported_doc_ids":["..."],"supported_chunk_ids":["..."],
"analysis":"ngắn gọn, cụ thể","suggested_action":"..."}]}

needs_fix khi Gold sai/thiếu/mơ hồ so với evidence. high/critical dành cho sai văn
bản, sai điều khoản, đảo nghĩa, thiếu ngoại lệ làm thay đổi kết luận hoặc sai hiệu
lực. Với mức phạt, bắt buộc câu hỏi xác định loại phương tiện/chủ thể nếu mức phạt
thay đổi theo đối tượng. Với câu hỏi yêu cầu các/tất cả nguyên tắc hoặc điều kiện,
đáp án phải bao phủ đầy đủ danh sách. Phải kiểm tra nội dung điều khoản được dẫn
chiếu và ngoại lệ, không chỉ chunk chính. Câu cố ý thiếu dữ kiện phải yêu cầu làm rõ,
không được tự chọn một trường hợp mặc định. Không đánh trượt chỉ vì cách diễn đạt
khác nhưng cùng nghĩa."""


def request_batch(
    *,
    base_url: str,
    api_key: str,
    model: str,
    items: list[dict[str, Any]],
    timeout: int,
    retries: int,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    payload = {
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps({"cases": items}, ensure_ascii=False)},
        ],
    }
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        request = urllib.request.Request(
            base_url.rstrip("/") + "/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                wire = response.read().decode("utf-8")
            # Local 9Router can return OpenAI SSE chunks even without an
            # explicit stream request. Reassemble them before parsing.
            if wire.lstrip().startswith("data:"):
                content_parts: list[str] = []
                usage_raw: dict[str, Any] = {}
                for line in wire.splitlines():
                    if not line.startswith("data:"):
                        continue
                    fragment = line.removeprefix("data:").strip()
                    if not fragment or fragment == "[DONE]":
                        continue
                    event = json.loads(fragment)
                    choices = event.get("choices") or []
                    if choices:
                        delta = choices[0].get("delta") or {}
                        if delta.get("content"):
                            content_parts.append(str(delta["content"]))
                    if isinstance(event.get("usage"), dict):
                        usage_raw = event["usage"]
                raw = {
                    "choices": [{"message": {"content": "".join(content_parts)}}],
                    "usage": usage_raw,
                }
            else:
                raw = json.loads(wire)
            content = str(raw["choices"][0]["message"]["content"]).strip()
            if content.startswith("```"):
                lines = content.splitlines()[1:]
                if lines and lines[-1].strip() == "```":
                    lines.pop()
                content = "\n".join(lines)
            # Some router/model combinations prepend a short reasoning note even
            # when response_format requests JSON. Keep only the outer object.
            object_start = content.find("{")
            object_end = content.rfind("}")
            if object_start < 0 or object_end < object_start:
                raise ValueError("response contains no JSON object")
            parsed = json.loads(content[object_start : object_end + 1])
            decisions = parsed.get("decisions")
            if not isinstance(decisions, list):
                raise ValueError("response has no decisions list")
            usage_raw = raw.get("usage") or {}
            usage = {
                "prompt_tokens": int(usage_raw.get("prompt_tokens") or 0),
                "completion_tokens": int(usage_raw.get("completion_tokens") or 0),
                "total_tokens": int(usage_raw.get("total_tokens") or 0),
            }
            return decisions, usage
        except (OSError, ValueError, KeyError, IndexError, json.JSONDecodeError, urllib.error.HTTPError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(2**attempt)
    raise RuntimeError(f"9Router batch failed: {last_error}")


def write_report(path: Path, summary: dict[str, Any], decisions: list[dict[str, Any]]) -> None:
    lines = [
        "# Gemini Gold v2 audit",
        "",
        f"- Model: `{summary['model']}`",
        f"- Gold cases: **{summary['case_count']}**",
        f"- Corpus chunks: **{summary['chunk_count']}**",
        f"- Verdicts: `{summary['verdicts']}`",
        f"- Severities: `{summary['severities']}`",
        f"- Token usage: **{summary['usage']['total_tokens']:,}**",
        "- Source Gold and corpus were not modified.",
        "",
        "## Cases requiring attention",
        "",
    ]
    flagged = [row for row in decisions if row.get("verdict") != "pass"]
    if not flagged:
        lines.append("No case was flagged.")
    for row in sorted(flagged, key=lambda value: (str(value.get("severity")), str(value.get("id")))):
        lines.extend(
            [
                f"### {row.get('id')} — {row.get('verdict')} / {row.get('severity')}",
                "",
                f"- Types: `{', '.join(str(x) for x in row.get('issue_types') or [])}`",
                f"- Supported docs: `{', '.join(str(x) for x in row.get('supported_doc_ids') or [])}`",
                f"- Analysis: {row.get('analysis')}",
                f"- Suggested action: {row.get('suggested_action')}",
                "",
            ]
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit Gold v2 through Gemini/9Router against clean corpus v2")
    parser.add_argument("--gold-root", type=Path, default=Path("evals/gold"))
    parser.add_argument("--gold-file", type=Path, action="append", default=[], help="Audit explicit Gold YAML files instead of dev/validation/test.")
    parser.add_argument("--chunks", type=Path, default=Path("data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl"))
    parser.add_argument("--out", type=Path, default=Path("data/laws/workspace_v2/eval/gold_v2_gemini_audit_20260916"))
    parser.add_argument("--router-db", type=Path, default=Path(r"C:\Users\phamt\AppData\Roaming\9router\db\data.sqlite"))
    parser.add_argument("--base-url", default="http://127.0.0.1:20128/v1")
    parser.add_argument("--model", default="ag/gemini-3.1-pro-low")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=3)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--retries", type=int, default=2)
    parser.add_argument("--case-id", action="append", default=[], help="Audit only a named Gold case; repeatable, useful for fail-closed retries.")
    parser.add_argument("--additional-decisions", type=Path, action="append", default=[], help="Merge a verified one-case retry decisions.jsonl into the final audit.")
    args = parser.parse_args(argv)

    gold_paths = args.gold_file or [args.gold_root / name for name in ("dev.yaml", "validation.yaml", "test.yaml")]
    cases = load_gold(gold_paths)
    requested_case_ids = {str(value) for value in args.case_id}
    if requested_case_ids:
        cases = [case for case in cases if str(case.get("id")) in requested_case_ids]
        found_case_ids = {str(case.get("id")) for case in cases}
        missing_requested = sorted(requested_case_ids - found_case_ids)
        if missing_requested:
            raise ValueError(f"unknown Gold case IDs: {missing_requested}")
    chunks = load_jsonl(args.chunks)
    chunks_by_id = {str(chunk["chunk_id"]): chunk for chunk in chunks}
    index = build_bm25_index(chunks, text_mode="enriched_text_lite")
    items = [
        {
            "gold": compact_case(case),
            "evidence": evidence_for_case(case, chunks=chunks, chunks_by_id=chunks_by_id, index=index, top_k=args.top_k),
        }
        for case in cases
    ]
    batches = [items[i : i + args.batch_size] for i in range(0, len(items), args.batch_size)]
    api_key = active_router_key(args.router_db)
    decisions: list[dict[str, Any]] = []
    usage = Counter()
    cache_dir = args.out / "batch_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    pending_batches: list[tuple[int, list[dict[str, Any]], Path]] = []
    for batch_no, batch in enumerate(batches, start=1):
        batch_ids = [str(item["gold"]["id"]) for item in batch]
        batch_key = hashlib.sha256(json.dumps(batch_ids, sort_keys=True).encode("utf-8")).hexdigest()[:16]
        cache_path = cache_dir / f"batch_{batch_no:03d}_{batch_key}.json"
        if cache_path.exists():
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            decisions.extend(cached["decisions"])
            usage.update(cached.get("usage") or {})
        else:
            pending_batches.append((batch_no, batch, cache_path))
    for additional_path in args.additional_decisions:
        decisions.extend(load_jsonl(additional_path))
    print(f"Gold audit: {len(batches) - len(pending_batches)} cached batches, {len(pending_batches)} pending", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {
            pool.submit(
                request_batch,
                base_url=args.base_url,
                api_key=api_key,
                model=args.model,
                items=batch,
                timeout=args.timeout,
                retries=args.retries,
            ): (batch_no, cache_path)
            for batch_no, batch, cache_path in pending_batches
        }
        for future in concurrent.futures.as_completed(futures):
            batch_decisions, batch_usage = future.result()
            batch_no, cache_path = futures[future]
            cache_path.write_text(
                json.dumps({"decisions": batch_decisions, "usage": batch_usage}, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            decisions.extend(batch_decisions)
            usage.update(batch_usage)
            print(f"Completed batch {batch_no}/{len(batches)}", flush=True)

    case_ids = {str(case["id"]) for case in cases}
    decision_ids = [str(row.get("id")) for row in decisions]
    if set(decision_ids) != case_ids or len(decision_ids) != len(case_ids):
        missing = sorted(case_ids - set(decision_ids))
        duplicates = sorted(key for key, count in Counter(decision_ids).items() if count > 1)
        raise RuntimeError(f"incomplete Gemini audit: missing={missing}, duplicates={duplicates}")

    decisions.sort(key=lambda row: str(row.get("id")))
    args.out.mkdir(parents=True, exist_ok=True)
    verdicts = Counter(str(row.get("verdict")) for row in decisions)
    severities = Counter(str(row.get("severity")) for row in decisions)
    summary = {
        "schema_version": "gold-v2-gemini-audit-v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model": args.model,
        "case_count": len(cases),
        "chunk_count": len(chunks),
        "gold_sha256": {path.name: sha256_file(path) for path in gold_paths},
        "chunks_sha256": sha256_file(args.chunks),
        "verdicts": dict(verdicts),
        "severities": dict(severities),
        "usage": dict(usage),
        "gold_modified": False,
        "corpus_modified": False,
    }
    (args.out / "decisions.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in decisions),
        encoding="utf-8",
    )
    (args.out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    write_report(args.out / "REPORT.md", summary, decisions)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
