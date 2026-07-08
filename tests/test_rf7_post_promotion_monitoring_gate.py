import json

from traffic_eval.gates import rf7_post_promotion_monitoring_gate as gate

from tests.rf7_test_helpers import rf7_fixture, write_jsonl


def _args(paths, out_dir):
    return [
        "--policy", str(paths["policy"]),
        "--fingerprint", str(paths["config"]),
        "--observation-log", str(paths["observation_log"]),
        "--router-access-log", str(paths["router_log"]),
        "--out-dir", str(out_dir),
    ]


def test_rf7_monitoring_gate_passes_with_diverse_schema_clean_rows(tmp_path):
    paths = rf7_fixture(tmp_path)
    out_dir = tmp_path / "out"
    assert gate.main([*_args(paths, out_dir), "--ci"]) == 0
    report = json.loads((out_dir / "monitoring_report.json").read_text(encoding="utf-8"))
    assert report["decision"] == gate.DECISION_PASS
    assert report["checks"]["query_type_diversity_pass"] is True
    assert report["metrics"]["schema_violation_count"] == 0


def test_rf7_monitoring_gate_blocks_missing_required_field(tmp_path):
    paths = rf7_fixture(tmp_path)
    rows = [json.loads(line) for line in paths["observation_log"].read_text(encoding="utf-8").splitlines()]
    rows[0].pop("served_route")
    write_jsonl(paths["observation_log"], rows)
    out_dir = tmp_path / "out"
    assert gate.main([*_args(paths, out_dir), "--ci"]) == 1
    report = json.loads((out_dir / "monitoring_report.json").read_text(encoding="utf-8"))
    assert report["decision"] == gate.DECISION_BLOCKED
    assert report["metrics"]["schema_violation_count"] > 0
