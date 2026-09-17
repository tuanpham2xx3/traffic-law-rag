"""Ask Gemini/9Router to cluster dev/validation retrieval failures only."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import yaml


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.audit_gold_v2_9router import active_router_key, request_batch  # noqa: E402


GOLD = Path("data/laws/workspace_v2/eval/dev_validation_generalization_v1/gold.yaml")
EVAL = Path(
    "data/laws/workspace_v2/eval/dev_validation_generalization_v1/rulefix1/candidate/answer_eval_report.json"
)
CORPUS = Path("data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl")
OUT = Path("data/laws/workspace_v2/eval/dev_validation_generalization_v1/gemini_failure_clusters.json")
ROUTER_DB = Path.home() / "AppData/Roaming/9router/db/data.sqlite"


SYSTEM = """Bạn phân tích lỗi truy hồi BM25 cho RAG pháp luật giao thông.
Chỉ phân tích các case dev/validation được cung cấp. Không sửa Gold, không đề xuất
hard-code chunk_id và không tạo rule riêng theo id câu hỏi. Hãy gom lỗi thành các
quy tắc ngôn ngữ tổng quát có thể áp dụng cho câu hỏi mới.

Trả JSON object:
{"decisions":[{"id":"...","failure_class":"...",
"query_concepts":["..."],"recommended_expansions":["..."],
"safe_rule":"...","risk":"low|medium|high"}]}
"""


def main() -> int:
    cases = {str(row["id"]): row for row in yaml.safe_load(GOLD.read_text(encoding="utf-8"))["cases"]}
    report = json.loads(EVAL.read_text(encoding="utf-8"))
    chunks = {
        str(row["chunk_id"]): row
        for row in (
            json.loads(line) for line in CORPUS.read_text(encoding="utf-8").splitlines() if line.strip()
        )
    }
    items = []
    for row in report["results"]:
        if not row.get("failure_buckets") or not row.get("expected_citations"):
            continue
        case = cases[str(row["case_id"])]
        evidence = []
        for chunk_id in row["expected_citations"]:
            chunk = chunks.get(str(chunk_id)) or {}
            evidence.append(
                {
                    "doc_id": chunk.get("doc_id"),
                    "article_path": chunk.get("article_path"),
                    "text": str(chunk.get("text") or "")[:1800],
                }
            )
        items.append(
            {
                "id": row["case_id"],
                "question": case.get("question"),
                "domain": case.get("domain"),
                "reasoning_type": case.get("reasoning_type"),
                "evidence": evidence,
            }
        )

    # request_batch uses its module system prompt; temporarily supply the same
    # wire contract with our triage-specific system instruction by replacing
    # the imported module constant for this isolated advisory call.
    import scripts.audit_gold_v2_9router as router

    previous = router.SYSTEM_PROMPT
    router.SYSTEM_PROMPT = SYSTEM
    try:
        decisions, usage = request_batch(
            base_url="http://127.0.0.1:20128/v1",
            api_key=active_router_key(ROUTER_DB),
            model="ag/gemini-3.1-pro-low",
            items=items,
            timeout=180,
            retries=2,
        )
    finally:
        router.SYSTEM_PROMPT = previous
    payload = {"case_count": len(items), "usage": usage, "decisions": decisions}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"case_count": len(items), "usage": usage, "out": str(OUT)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
