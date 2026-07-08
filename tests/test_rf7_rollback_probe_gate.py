import json

from traffic_eval.gates import rf7_rollback_probe_gate as gate

from tests.rf7_test_helpers import rf7_fixture, write_json


def test_rf7_rollback_probe_requires_kill_switch_event(tmp_path):
    paths = rf7_fixture(tmp_path)
    payload = json.loads(paths["rollback"].read_text(encoding="utf-8"))
    payload["events"] = [row for row in payload["events"] if row["event"] != "kill_switch_probe_available"]
    write_json(paths["rollback"], payload)
    out_dir = tmp_path / "out"
    assert gate.main(["--rollback-report", str(paths["rollback"]), "--out-dir", str(out_dir), "--ci"]) == 1
    report = json.loads((out_dir / "rollback_probe_gate_report.json").read_text(encoding="utf-8"))
    assert report["checks"]["kill_switch_probe_pass"] is False
