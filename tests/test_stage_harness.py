from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

import pytest

from tools.ops.stage_harness import (
    FileLock,
    HarnessBusy,
    HarnessConfigError,
    PipelineHarness,
    atomic_write_json,
    load_registry,
)


FAKE_STAGE = r'''from __future__ import annotations
import json, sys, time
from pathlib import Path

stage, gate_name, behavior, execution_id = sys.argv[1:5]
root = Path.cwd()
counter = root / "counter.txt"
counter.write_text(counter.read_text(encoding="utf-8") + stage + "\n" if counter.exists() else stage + "\n", encoding="utf-8")
if behavior == "fail-until-marker" and not (root / "allow-stage-2").exists():
    raise SystemExit(7)
if behavior == "timeout":
    time.sleep(2)
if behavior == "mutate-pinned":
    (root / "pinned.txt").write_text("changed", encoding="utf-8")
if behavior == "mutate-plan":
    (root / "plan.md").write_text("changed", encoding="utf-8")
artifact = root / "artifacts" / f"{stage}.txt"
gate = root / "gates" / f"{stage}.json"
artifact.parent.mkdir(parents=True, exist_ok=True)
gate.parent.mkdir(parents=True, exist_ok=True)
artifact.write_text(stage, encoding="utf-8")
gate.write_text(json.dumps({"gate": gate_name, "execution_id": execution_id, "metrics": {"rows": 1}}), encoding="utf-8")
'''


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _stage(stage_id: str, *, depends_on: list[str] | None = None,
           behavior: str = "pass", pass_gate: str | None = None,
           timeout: float = 5.0) -> dict:
    expected = pass_gate or f"PASS_{stage_id.upper()}"
    return {
        "id": stage_id,
        "depends_on": depends_on or [],
        "command": ["{python}", "fake_stage.py", stage_id, expected, behavior, "{execution_id}"],
        "gate_path": f"gates/{stage_id}.json",
        "pass_gates": [expected],
        "outputs": [f"artifacts/{stage_id}.txt", f"gates/{stage_id}.json"],
        "timeout_seconds": timeout,
    }


def _registry(tmp_path: Path, stages: list[dict]) -> Path:
    (tmp_path / "plan.md").write_text("plan", encoding="utf-8")
    (tmp_path / "spec.md").write_text("spec", encoding="utf-8")
    (tmp_path / "pinned.txt").write_text("original", encoding="utf-8")
    (tmp_path / "fake_stage.py").write_text(FAKE_STAGE, encoding="utf-8")
    payload = {
        "schema_version": 1,
        "pipeline_id": "fixture-pipeline",
        "edition": "fixture-v1",
        "plan": "plan.md",
        "spec": "spec.md",
        "ledger": "reports/ledger.json",
        "lock": "reports/pipeline.lock",
        "logs": "reports/logs",
        "pinned_inputs": {"pinned.txt": _sha(tmp_path / "pinned.txt")},
        "stages": stages,
    }
    path = tmp_path / "pipeline.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_registry_rejects_paths_outside_repository(tmp_path: Path) -> None:
    path = _registry(tmp_path, [_stage("s1")])
    data = json.loads(path.read_text(encoding="utf-8"))
    data["stages"][0]["outputs"] = ["../outside.txt"]
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(HarnessConfigError, match="outside_repository"):
        load_registry(path, root=tmp_path)


def test_registry_rejects_external_stage_script_and_secret_overrides(tmp_path: Path) -> None:
    path = _registry(tmp_path, [_stage("s1")])
    data = json.loads(path.read_text(encoding="utf-8"))
    data["stages"][0]["command"][1] = "../outside.py"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(HarnessConfigError, match="outside_repository"):
        load_registry(path, root=tmp_path)

    path = _registry(tmp_path, [_stage("s1")])
    data = json.loads(path.read_text(encoding="utf-8"))
    data["stages"][0]["env"] = {"API_KEY": "secret"}
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(HarnessConfigError, match="stage_environment_not_allowed"):
        load_registry(path, root=tmp_path)

    path = _registry(tmp_path, [_stage("s1")])
    data = json.loads(path.read_text(encoding="utf-8"))
    data["stages"][0]["command"].remove("{execution_id}")
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(HarnessConfigError, match="missing_execution_id_placeholder"):
        load_registry(path, root=tmp_path)


def test_dependency_order_is_topological_not_registry_order(tmp_path: Path) -> None:
    path = _registry(tmp_path, [_stage("s2", depends_on=["s1"]), _stage("s1")])
    result = PipelineHarness(load_registry(path, root=tmp_path)).run(resume=False)
    assert result.status == "PASS_PIPELINE"
    assert (tmp_path / "counter.txt").read_text(encoding="utf-8").splitlines() == ["s1", "s2"]


def test_zero_exit_with_wrong_gate_stops_fail_closed(tmp_path: Path) -> None:
    stage = _stage("s1", pass_gate="PASS_EXPECTED")
    stage["command"][3] = "PASS_WRONG"
    result = PipelineHarness(load_registry(_registry(tmp_path, [stage]), root=tmp_path)).run(resume=False)
    assert result.status == "STOP_NOT_MET_GATE"
    ledger = json.loads((tmp_path / "reports/ledger.json").read_text(encoding="utf-8"))
    assert ledger["stages"]["s1"]["status"] == "STOP_NOT_MET_GATE"


def test_stage_controlled_stop_preserves_reason_and_blocks_downstream(tmp_path: Path) -> None:
    stage = _stage("s1")
    stage["command"][3] = "STOP_NOT_MET_SPLIT"
    path = _registry(tmp_path, [stage, _stage("s2", depends_on=["s1"])])
    result = PipelineHarness(load_registry(path, root=tmp_path)).run(resume=False)
    assert result.status == "STOP_NOT_MET_SPLIT"
    assert result.next_stage == "s1"
    assert (tmp_path / "counter.txt").read_text(encoding="utf-8").splitlines() == ["s1"]
    ledger = json.loads((tmp_path / "reports/ledger.json").read_text(encoding="utf-8"))
    assert ledger["stages"]["s1"]["gate"] == "STOP_NOT_MET_SPLIT"
    assert ledger["stages"]["s1"]["artifact_sha256"]


def test_zero_exit_cannot_reuse_stale_gate_and_outputs(tmp_path: Path) -> None:
    stage = _stage("s1")
    stage["command"] = ["{python}", "noop.py", "{execution_id}"]
    path = _registry(tmp_path, [stage])
    (tmp_path / "noop.py").write_text("raise SystemExit(0)\n", encoding="utf-8")
    (tmp_path / "artifacts").mkdir()
    (tmp_path / "gates").mkdir()
    (tmp_path / "artifacts/s1.txt").write_text("old", encoding="utf-8")
    (tmp_path / "gates/s1.json").write_text(
        json.dumps({"gate": "PASS_S1", "execution_id": "old-attempt"}), encoding="utf-8"
    )
    result = PipelineHarness(load_registry(path, root=tmp_path)).run(resume=False)
    assert result.status == "STOP_NOT_MET_GATE_PROVENANCE"


def test_pinned_input_drift_is_detected_after_stage(tmp_path: Path) -> None:
    path = _registry(tmp_path, [_stage("s1", behavior="mutate-pinned")])
    result = PipelineHarness(load_registry(path, root=tmp_path)).run(resume=False)
    assert result.status == "STOP_SOURCE_INTEGRITY"
    assert json.loads((tmp_path / "reports/ledger.json").read_text(encoding="utf-8"))["status"] == "STOP_SOURCE_INTEGRITY"


def test_plan_drift_during_stage_is_detected(tmp_path: Path) -> None:
    path = _registry(tmp_path, [_stage("s1", behavior="mutate-plan")])
    result = PipelineHarness(load_registry(path, root=tmp_path)).run(resume=False)
    assert result.status == "STOP_CONFIG_CHANGED"


def test_resume_skips_passed_stage_and_retries_first_unfinished(tmp_path: Path) -> None:
    path = _registry(tmp_path, [
        _stage("s1"),
        _stage("s2", depends_on=["s1"], behavior="fail-until-marker"),
    ])
    harness = PipelineHarness(load_registry(path, root=tmp_path))
    first = harness.run(resume=False)
    assert first.status == "STOP_NOT_MET_STAGE_FAILED"
    (tmp_path / "allow-stage-2").write_text("yes", encoding="utf-8")
    second = harness.run(resume=True)
    assert second.status == "PASS_PIPELINE"
    assert (tmp_path / "counter.txt").read_text(encoding="utf-8").splitlines() == ["s1", "s2", "s2"]


def test_interrupted_attempt_is_reserved_before_launch_and_resume_does_not_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _registry(tmp_path, [_stage("s1")])
    harness = PipelineHarness(load_registry(path, root=tmp_path))

    def interrupt(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        raise KeyboardInterrupt

    monkeypatch.setattr("tools.ops.stage_harness.subprocess.run", interrupt)
    with pytest.raises(KeyboardInterrupt):
        harness.run(resume=False)
    ledger = json.loads((tmp_path / "reports/ledger.json").read_text(encoding="utf-8"))
    assert ledger["stages"]["s1"]["status"] == "RUNNING"
    assert ledger["stages"]["s1"]["attempts"][0]["execution_id"]

    resumed = PipelineHarness(load_registry(path, root=tmp_path)).run(resume=True)
    assert resumed.status == "STOP_NOT_MET_INTERRUPTED_ATTEMPT"


def test_resume_rejects_stale_pass_after_stage_code_changes(tmp_path: Path) -> None:
    path = _registry(tmp_path, [_stage("s1")])
    harness = PipelineHarness(load_registry(path, root=tmp_path))
    assert harness.run(resume=False).status == "PASS_PIPELINE"
    (tmp_path / "fake_stage.py").write_text(FAKE_STAGE + "\n# changed\n", encoding="utf-8")
    result = PipelineHarness(load_registry(path, root=tmp_path)).run(resume=True)
    assert result.status == "STOP_IMPLEMENTATION_INTEGRITY"


def test_timeout_is_a_controlled_stop(tmp_path: Path) -> None:
    path = _registry(tmp_path, [_stage("s1", behavior="timeout", timeout=0.05)])
    result = PipelineHarness(load_registry(path, root=tmp_path)).run(resume=False)
    assert result.status == "STOP_NOT_MET_TIMEOUT"


def test_single_process_lock_rejects_second_owner(tmp_path: Path) -> None:
    lock_path = tmp_path / "pipeline.lock"
    with FileLock(lock_path):
        with pytest.raises(HarnessBusy):
            with FileLock(lock_path):
                pass


def test_atomic_write_failure_preserves_previous_ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "ledger.json"
    target.write_text('{"status":"old"}', encoding="utf-8")
    real_replace = os.replace

    def broken_replace(source: str | os.PathLike[str], destination: str | os.PathLike[str]) -> None:
        if Path(destination) == target:
            raise OSError("simulated interruption")
        real_replace(source, destination)

    monkeypatch.setattr(os, "replace", broken_replace)
    with pytest.raises(OSError, match="simulated interruption"):
        atomic_write_json(target, {"status": "new"})
    assert json.loads(target.read_text(encoding="utf-8")) == {"status": "old"}


def test_resume_rejects_registry_identity_drift(tmp_path: Path) -> None:
    path = _registry(tmp_path, [_stage("s1")])
    PipelineHarness(load_registry(path, root=tmp_path)).run(resume=False)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["edition"] = "fixture-v2"
    path.write_text(json.dumps(data), encoding="utf-8")
    result = PipelineHarness(load_registry(path, root=tmp_path)).run(resume=True)
    assert result.status == "STOP_CONFIG_CHANGED"


def test_run_executes_implemented_prefix_then_stops_at_missing_stage(tmp_path: Path) -> None:
    missing = _stage("s2", depends_on=["s1"])
    missing["command"][1] = "missing_stage.py"
    path = _registry(tmp_path, [_stage("s1"), missing])
    harness = PipelineHarness(load_registry(path, root=tmp_path))
    assert harness.validate().status == "STOP_NOT_MET_STAGE_IMPLEMENTATION"

    result = harness.run(resume=False)

    assert result.status == "STOP_NOT_MET_STAGE_IMPLEMENTATION"
    assert result.next_stage == "s2"
    assert (tmp_path / "counter.txt").read_text(encoding="utf-8").splitlines() == ["s1"]
    ledger = json.loads((tmp_path / "reports/ledger.json").read_text(encoding="utf-8"))
    assert ledger["stages"]["s1"]["status"] == "PASS"
