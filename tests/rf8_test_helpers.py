import json
from pathlib import Path

from traffic_eval.gates import rf8_langgraph_parity_gate
from traffic_eval.gates import rf8_langgraph_smoke_gate
from traffic_eval.gates import rf8_regression_gate
from traffic_eval.gates import rf8_trace_redaction_gate
from traffic_rag.orchestration.langgraph_nodes import node_contracts, route_policy
from traffic_rag.runtime.framework_maintenance_baseline import write_json


def write_rf8_design(base: Path) -> dict[str, Path]:
    design = base / "design"
    paths = {
        "node_contracts": design / "langgraph_node_contracts.json",
        "route_policy": design / "langgraph_route_policy.json",
    }
    write_json(paths["node_contracts"], node_contracts())
    write_json(paths["route_policy"], route_policy())
    (design / "langgraph_design.md").parent.mkdir(parents=True, exist_ok=True)
    (design / "langgraph_design.md").write_text("# RF8 LangGraph Design\n\nExperimental-only orchestration route.\n", encoding="utf-8")
    return paths


def write_rf8_freeze(base: Path) -> dict[str, Path]:
    freeze = base / "freeze"
    manifest = {
        "campaign": "RF8",
        "source_campaign": "RF7.1",
        "valid": True,
        "artifacts": [{"path": "data/laws/eval/rf7_1/decision/report.json", "exists": True, "sha256": "test"}],
    }
    snapshot = {
        "campaign": "RF8",
        "rf7_1_decision": "baseline_freeze_complete",
        "current_scenario_default": "framework_scenario_candidate",
        "rollback_route": "bm25_safe_router",
        "exact_validity_route": "bm25_validity_location_locked_candidate",
        "langgraph_enabled": False,
        "graphiti_enabled": False,
    }
    paths = {"freeze": freeze / "rf7_1_artifact_manifest.json", "snapshot": freeze / "rf7_1_decision_snapshot.json"}
    write_json(paths["freeze"], manifest)
    write_json(paths["snapshot"], snapshot)
    return paths


def write_rf7_1_report(path: Path) -> Path:
    write_json(
        path,
        {
            "campaign": "RF7.1",
            "decision": "baseline_freeze_complete",
            "scope": {
                "eligible_natural_scenario_default": "framework_scenario_candidate",
                "rollback_route": "bm25_safe_router",
                "exact_validity_route": "bm25_validity_location_locked_candidate",
                "langgraph_enabled": False,
                "graphiti_enabled": False,
            },
        },
    )
    return path


def run_rf8_gates(base: Path) -> dict[str, Path]:
    paths = {}
    paths.update(write_rf8_design(base))
    paths.update(write_rf8_freeze(base))
    graph_dir = base / "graph_runtime"
    trace_dir = base / "trace_redaction"
    parity_dir = base / "parity_eval"
    regression_dir = base / "regression"
    rf7_1 = write_rf7_1_report(base / "rf7_1_report.json")
    assert rf8_langgraph_smoke_gate.main(["--out-dir", str(graph_dir), "--ci"]) == 0
    assert rf8_trace_redaction_gate.main(["--trace", str(graph_dir / "graph_trace_sample.jsonl"), "--out-dir", str(trace_dir), "--ci"]) == 0
    assert rf8_langgraph_parity_gate.main(["--out-dir", str(parity_dir), "--ci"]) == 0
    assert rf8_regression_gate.main(["--rf7-1-report", str(rf7_1), "--out-dir", str(regression_dir), "--ci"]) == 0
    paths.update(
        {
            "smoke": graph_dir / "graph_smoke_report.json",
            "trace": trace_dir / "trace_redaction_report.json",
            "parity": parity_dir / "parity_report.json",
            "regression": regression_dir / "regression_report.json",
        }
    )
    return paths
