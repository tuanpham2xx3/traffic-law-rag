"""Repair reviewed Gold risks with 9Router; keep originals and human decisions intact."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import sys
from copy import deepcopy
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.audit_gold_v2_9router import active_router_key
from scripts.generate_gold_provisional_9router import call_router


SYSTEM = """Bạn sửa Gold Question bị người dùng đánh dấu risk cho RAG luật giao thông Việt Nam.
Chỉ dùng evidence trong request, tuyệt đối không dùng trí nhớ/web. Giữ ID và ý định
câu hỏi nếu có thể. Sửa question nếu thiếu đối tượng/giai đoạn; sửa answer để nêu
đủ các trường hợp, điều kiện, ngoại lệ, mốc hiệu lực; không tự chọn mức phạt.
Với câu liệt kê 'tất cả', phải có đầy đủ mọi điểm của khoản/điều trong evidence.
Mỗi required_fact phải gắn đúng 1-3 chunk trực tiếp hỗ trợ riêng fact đó, không
gắn cả danh sách chunk chung. Nếu evidence không đủ thì trả needs_more_evidence.
Trả JSON duy nhất: {"status":"repaired|needs_more_evidence", "question":"...",
"expected_answer":"...", "required_facts":[{"text":"...","supported_by":["chunk_id"]}],
"expected_citations":["chunk_id"],"reason":"..."}.
Không tự nhận human-approved."""


def evidence_for_repair(case: dict, audit: dict, chunks: list[dict]) -> list[dict]:
    by_id = {str(row["chunk_id"]): row for row in chunks}
    wanted = list(dict.fromkeys(str(x) for x in (
        list(case.get("expected_citations") or []) + list(audit.get("supported_chunk_ids") or [])
    )))
    # The whole cited clause is needed for complete lists and exceptions.
    for cid in list(wanted):
        row = by_id.get(cid)
        if not row:
            continue
        path = row.get("article_path") or {}
        siblings = [str(other["chunk_id"]) for other in chunks
                    if other.get("doc_id") == row.get("doc_id")
                    and (other.get("article_path") or {}).get("article") == path.get("article")
                    and (other.get("article_path") or {}).get("clause") == path.get("clause")]
        wanted.extend(siblings[:30])
    wanted = list(dict.fromkeys(wanted))[:32]
    return [{"chunk_id": cid, "doc_id": by_id[cid].get("doc_id"),
             "article_path": by_id[cid].get("article_path"), "page_start": by_id[cid].get("page_start"),
             "text": str(by_id[cid].get("text") or "")[:1800]}
            for cid in wanted if cid in by_id]


def validate_repair(case: dict, raw: dict, evidence: list[dict]) -> str | None:
    if raw.get("status") != "repaired":
        return "needs_more_evidence"
    allowed = {str(row["chunk_id"]) for row in evidence}
    facts = raw.get("required_facts") or []
    citations = [str(x) for x in raw.get("expected_citations") or []]
    if not str(raw.get("question") or "").strip() or not str(raw.get("expected_answer") or "").strip():
        return "missing_question_or_answer"
    if not facts or not citations or not set(citations) <= allowed:
        return "missing_or_invalid_citations"
    for fact in facts:
        ids = [str(x) for x in fact.get("supported_by") or []]
        if not str(fact.get("text") or "").strip() or not ids or len(ids) > 3 or not set(ids) <= allowed:
            return "invalid_fact_source_mapping"
    if any(x not in citations for fact in facts for x in fact["supported_by"]):
        return "fact_source_not_in_citations"
    return None


def repair_one(case: dict, audit: dict, note: str, chunks: list[dict], *, key: str,
               base_url: str, model: str, timeout: int, cache_dir: Path) -> tuple[str, dict]:
    case_id = str(case["id"])
    cache = cache_dir / f"{case_id}.json"
    if cache.exists():
        return case_id, json.loads(cache.read_text(encoding="utf-8"))
    evidence = evidence_for_repair(case, audit, chunks)
    payload = {"case": case, "human_note": note, "audit": audit, "evidence": evidence}
    raw, usage = call_router(url=base_url, key=key, model=model, timeout=timeout,
                             system=SYSTEM, sources=[{"chunk_id": case_id, "doc_id": "repair",
                                                      "text": json.dumps(payload, ensure_ascii=False)}])
    reason = validate_repair(case, raw, evidence)
    result = {"status": "validated_draft" if reason is None else "unresolved",
              "reason": reason or str(raw.get("reason") or ""), "raw": raw,
              "evidence_chunk_ids": [row["chunk_id"] for row in evidence], "usage": usage}
    cache.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return case_id, result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--human-decisions", type=Path, required=True)
    parser.add_argument("--audit-decisions", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--base-url", default="http://127.0.0.1:20128/v1")
    parser.add_argument("--model", default="ag/gemini-3.1-pro-low")
    parser.add_argument("--router-db", type=Path, default=Path(r"C:\Users\phamt\AppData\Roaming\9router\db\data.sqlite"))
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    original = yaml.safe_load(args.gold.read_text(encoding="utf-8"))
    decisions = json.loads(args.human_decisions.read_text(encoding="utf-8"))["decisions"]
    risk_notes = {str(row["id"]): str(row.get("note") or "") for row in decisions if row.get("verdict") == "risk"}
    audits = {str(row["id"]): row for line in args.audit_decisions.read_text(encoding="utf-8").splitlines()
              if line.strip() for row in [json.loads(line)]}
    chunks = [json.loads(line) for line in args.chunks.read_text(encoding="utf-8").splitlines() if line.strip()]
    risks = [case for case in original["cases"] if str(case["id"]) in risk_notes]
    if len(risks) != len(risk_notes):
        raise ValueError("risk IDs do not match Gold")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    cache_dir = args.out.parent / "repair_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = active_router_key(args.router_db)
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(repair_one, case, audits[str(case["id"])], risk_notes[str(case["id"])],
                               chunks, key=key, base_url=args.base_url, model=args.model,
                               timeout=args.timeout, cache_dir=cache_dir) for case in risks]
        for future in concurrent.futures.as_completed(futures):
            case_id, result = future.result()
            results[case_id] = result
            print(f"{case_id}: {result['status']} ({len(results)}/{len(risks)})", flush=True)
    updated = deepcopy(original)
    for case in updated["cases"]:
        result = results.get(str(case["id"]))
        if result is None:
            continue
        case["status"] = "provisional_ai_repair_unresolved"
        case["prior_human_verdict"] = "risk"
        if result["status"] != "validated_draft":
            continue
        raw = result["raw"]
        for field in ("question", "expected_answer", "required_facts", "expected_citations"):
            case[field] = raw[field]
        case["expected_doc_ids"] = list(dict.fromkeys(str(cid).split("::", 1)[0]
                                                         for cid in case["expected_citations"]))
        case["status"] = "provisional_ai_repaired_needs_reaudit"
        case["repair_note"] = str(raw.get("reason") or "")
    args.out.write_text(yaml.safe_dump(updated, allow_unicode=True, sort_keys=False), encoding="utf-8")
    summary = {"risk_count": len(risks), "validated_drafts": sum(x["status"] == "validated_draft" for x in results.values()),
               "unresolved": [key for key, value in results.items() if value["status"] != "validated_draft"],
               "usage": {name: sum(int(value.get("usage", {}).get(name) or 0) for value in results.values())
                         for name in ("prompt_tokens", "completion_tokens", "total_tokens")}}
    args.out.with_suffix(".repair_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
