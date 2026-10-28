from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from tools.ops.stage_harness import load_registry


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "ops" / "balanced_dataset_supervisor.py"
REAL_REGISTRY = ROOT / "tools" / "ops" / "balanced_dataset_pipeline.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _fixture_registry(tmp_path: Path) -> Path:
    (tmp_path / "plan.md").write_text("plan", encoding="utf-8")
    (tmp_path / "spec.md").write_text("spec", encoding="utf-8")
    (tmp_path / "pinned.txt").write_text("pinned", encoding="utf-8")
    (tmp_path / "stage.py").write_text(
        """import json, sys
from pathlib import Path

stage, execution_id = sys.argv[1:3]
root = Path.cwd()
counter = root / "counter.txt"
counter.write_text((counter.read_text() if counter.exists() else "") + stage + "\\n")
(root / "artifacts").mkdir(exist_ok=True)
(root / "gates").mkdir(exist_ok=True)
(root / "artifacts" / f"{stage}.txt").write_text(stage)
(root / "gates" / f"{stage}.json").write_text(
    json.dumps({"gate": f"PASS_{stage.upper()}", "execution_id": execution_id, "metrics": {"rows": 1}})
)
""",
        encoding="utf-8",
    )
    stages = []
    for index, stage_id in enumerate(("s1", "s2")):
        stages.append({
            "id": stage_id,
            "depends_on": [] if index == 0 else ["s1"],
            "command": ["{python}", "stage.py", stage_id, "{execution_id}"],
            "gate_path": f"gates/{stage_id}.json",
            "pass_gates": [f"PASS_{stage_id.upper()}"],
            "outputs": [f"artifacts/{stage_id}.txt", f"gates/{stage_id}.json"],
            "timeout_seconds": 5,
        })
    registry = {
        "schema_version": 1,
        "pipeline_id": "cli-fixture",
        "edition": "v1",
        "plan": "plan.md",
        "spec": "spec.md",
        "ledger": "reports/ledger.json",
        "lock": "reports/lock",
        "logs": "reports/logs",
        "pinned_inputs": {"pinned.txt": _sha(tmp_path / "pinned.txt")},
        "stages": stages,
    }
    path = tmp_path / "pipeline.json"
    path.write_text(json.dumps(registry), encoding="utf-8")
    return path


def _run(tmp_path: Path, registry: Path, action: str, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CLI), action, "--root", str(tmp_path),
         "--registry", str(registry), "--json", *extra],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def test_validate_is_read_only_and_reports_stage_order(tmp_path: Path) -> None:
    registry = _fixture_registry(tmp_path)
    result = _run(tmp_path, registry, "validate")
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["status"] == "PASS_HARNESS_PREFLIGHT"
    assert payload["stage_order"] == ["s1", "s2"]
    assert not (tmp_path / "reports/ledger.json").exists()


def test_cli_pauses_then_resumes_without_replaying_passed_stage(tmp_path: Path) -> None:
    registry = _fixture_registry(tmp_path)
    first = _run(tmp_path, registry, "run", "--max-stages", "1")
    assert first.returncode == 0, first.stderr
    assert json.loads(first.stdout)["status"] == "PAUSED_MAX_STAGES"
    second = _run(tmp_path, registry, "resume")
    assert second.returncode == 0, second.stderr
    assert json.loads(second.stdout)["status"] == "PASS_PIPELINE"
    assert (tmp_path / "counter.txt").read_text(encoding="utf-8").splitlines() == ["s1", "s2"]


def test_real_registry_declares_all_nine_plan_tasks() -> None:
    registry = load_registry(REAL_REGISTRY, root=ROOT)
    assert [stage.stage_id for stage in registry.stages] == [
        "task-1-inventory", "task-2-split", "task-3-propositions",
        "task-4-allocation", "task-5-authoring", "task-6-pairs",
        "task-7-freeze", "task-8-learning-curve", "task-9-closeout",
    ]
    assert registry.pipeline_id == "balanced-legal-reranker-dataset"
    required = {
        "task-1-inventory": {"articles.jsonl", "legal-unit-candidates.jsonl", "row-dispositions.jsonl"},
        "task-2-split": {"relation-evidence.jsonl", "component-registry.json", "split-decisions.json"},
        "task-3-propositions": {"propositions.jsonl", "taxonomy-v1.json", "review-provenance.jsonl"},
        "task-4-allocation": {"slots-150.json", "slots-300.json", "slots-450.json", "slots-550.json"},
        "task-5-authoring": {"train-queries.jsonl", "validation-queries.jsonl", "test-queries.jsonl"},
        "task-6-pairs": {"pairs.jsonl", "candidate-verdicts.jsonl"},
        "task-7-freeze": {"train-150.jsonl", "train-300.jsonl", "train-450.jsonl", "train-550.jsonl"},
        "task-8-learning-curve": {"baseline.json", "metrics.json", "model-hashes.json", "resources.json"},
        "task-9-closeout": {"FINAL_REPORT.md", "closeout-manifest.json"},
    }
    for stage in registry.stages:
        assert required[stage.stage_id].issubset({Path(value).name for value in stage.outputs})


def test_default_cli_uses_corrected_registry_without_overwriting_v1() -> None:
    from tools.ops.balanced_dataset_supervisor import build_parser
    args = build_parser().parse_args(['status'])
    registry = load_registry(ROOT / args.registry, root=ROOT)
    assert registry.edition == 'balanced-v4'
    assert registry.ledger == 'reports/reranker-balanced-v1/execution-ledger-v4.json'
    assert registry.stages[0].gate_path.endswith('/P0-inventory-v4/gate.json')
    assert registry.stages[1].gate_path.endswith('/P1-assigned-v4/gate.json')
    assert registry.stages[2].stage_id == 'task-3-capacity-preflight'
    assert registry.stages[3].depends_on == ('task-3-capacity-preflight',)
