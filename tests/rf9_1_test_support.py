import json
from pathlib import Path


def seed_rf9(root: Path) -> None:
    report = {
        "campaign": "RF9",
        "decision": "graphiti_experimental_pass",
        "scope": {
            "experimental_route": "langgraph_graphiti_sidecar_candidate",
            "control_route": "langgraph_scenario_candidate",
            "production_default": "langgraph_scenario_candidate",
            "exact_validity_route": "bm25_validity_location_locked_candidate",
            "safe_rollback_route": "bm25_safe_router",
            "graphiti_promoted": False,
            "graphiti_source_of_truth": False,
        },
    }
    json_files = {
        "data/laws/eval/rf9/decision/report.json": report,
        "data/laws/eval/rf9/design/graphiti_schema_contract.json": {
            "campaign": "RF9",
            "route": "langgraph_graphiti_sidecar_candidate",
            "graphiti_source_of_truth": False,
            "read_only": True,
            "allow_online_writes": False,
        },
        "data/laws/eval/rf9/smoke/smoke_report.json": {
            "campaign": "RF9",
            "decision": "graphiti_smoke_pass",
        },
        "data/laws/eval/rf9/trace_redaction/trace_redaction_report.json": {
            "campaign": "RF9",
            "metrics": {"trace_redaction_violation_count": 0},
        },
    }
    text_files = [
        "data/laws/eval/rf9/decision/summary.md",
        "data/laws/eval/rf9/decision/decision.md",
        "docs/06-campaigns/traffic-rag-rf9-implementation-run-2026-07-08.md",
        "docs/06-campaigns/traffic-rag-rf9-graphiti-sidecar-experiment-plan.md",
    ]
    for rel, payload in json_files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    for rel in text_files:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("RF9 fixture\n", encoding="utf-8")
