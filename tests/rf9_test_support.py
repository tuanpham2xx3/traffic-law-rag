import json
from pathlib import Path


def seed_rf8_4_and_corpus(root: Path) -> None:
    files = [
        "data/laws/eval/rf8_4/decision/report.json",
        "data/laws/eval/rf8_4/decision/summary.md",
        "data/laws/eval/rf8_4/decision/decision.md",
        "docs/06-campaigns/traffic-rag-rf8-4-implementation-run-2026-07-08.md",
        "docs/06-campaigns/traffic-rag-rf8-4-production-adapter-dispatcher-wiring-plan.md",
    ]
    report = {
        "campaign": "RF8.4",
        "decision": "production_adapter_wired",
        "scope": {
            "eligible_natural_scenario_default": "langgraph_scenario_candidate",
            "exact_validity_route": "bm25_validity_location_locked_candidate",
            "safe_rollback_route": "bm25_safe_router",
            "previous_natural_scenario_default": "framework_scenario_candidate",
            "graphiti_enabled": False,
        },
    }
    for rel in files:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix == ".json":
            path.write_text(json.dumps(report), encoding="utf-8")
        else:
            path.write_text("RF8.4 fixture\n", encoding="utf-8")
    chunks = root / "data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl"
    chunks.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "chunk_id": "ND-168-2024::dieu_7::0001",
        "doc_id": "ND-168-2024",
        "article_path": {"article": "Dieu 7", "clause": None, "point": None},
        "effective_date": "2025-01-01",
        "status_hint": "in_force",
        "text": "not copied into graph facts",
    }
    chunks.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
