import hashlib
import json

import pytest

from tools.data.question_controller_v2_registry import (
    RegistryError,
    build_registry,
    current_metric_rows,
    verify_registry,
)


def test_registry_rejects_two_current_controllers(tmp_path):
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    first.write_text("{}", encoding="utf-8")
    second.write_text("{}", encoding="utf-8")

    entries = [
        {"artifact_path": "first.json", "role": "controller", "status": "CURRENT"},
        {"artifact_path": "second.json", "role": "controller", "status": "CURRENT"},
    ]
    with pytest.raises(RegistryError, match="multiple_current_controllers"):
        build_registry(entries, root=tmp_path)


def test_registry_rejects_hash_drift(tmp_path):
    artifact = tmp_path / "source.json"
    artifact.write_text('{"version": 1}', encoding="utf-8")
    entries = [{
        "artifact_path": "source.json",
        "artifact_sha256": "0" * 64,
        "role": "immutable_parent",
        "status": "IMMUTABLE_PARENT",
    }]
    with pytest.raises(RegistryError, match="artifact_hash_mismatch"):
        build_registry(entries, root=tmp_path)


def test_historical_pass_flag_is_not_a_current_metric(tmp_path):
    current = tmp_path / "current.json"
    old = tmp_path / "old.json"
    current.write_text("{}", encoding="utf-8")
    old.write_text("{}", encoding="utf-8")
    rows = [
        {"artifact_path": "current.json", "role": "controller", "status": "CURRENT", "train_admitted": 4},
        {"artifact_path": "old.json", "role": "review", "status": "HISTORICAL", "passed": True, "train_admitted": 99},
    ]
    registry = build_registry(rows, root=tmp_path)

    assert [row["artifact_path"] for row in current_metric_rows(registry)] == ["current.json"]
    assert current_metric_rows(registry)[0]["train_admitted"] == 4


def test_verify_registry_rechecks_artifact_bytes(tmp_path):
    artifact = tmp_path / "parent.json"
    artifact.write_text('{"parent": true}', encoding="utf-8")
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    registry_path = tmp_path / "registry.json"
    registry = build_registry([{
        "artifact_path": "parent.json",
        "artifact_sha256": digest,
        "role": "immutable_parent",
        "status": "IMMUTABLE_PARENT",
    }], root=tmp_path)
    registry_path.write_text(json.dumps(registry), encoding="utf-8")

    assert verify_registry(registry_path, root=tmp_path)["verified"] is True
    artifact.write_text('{"parent": false}', encoding="utf-8")
    assert verify_registry(registry_path, root=tmp_path)["verified"] is False
