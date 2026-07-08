import json

from traffic_eval.gates import rf7_issue_safety_gate as gate

from tests.rf7_test_helpers import rf7_fixture, write_jsonl


def test_rf7_issue_safety_blocks_unsupported_issue_answer(tmp_path):
    paths = rf7_fixture(tmp_path)
    rows = [json.loads(line) for line in paths["observation_log"].read_text(encoding="utf-8").splitlines()]
    rows[0]["unsupported_issue_count"] = 1
    write_jsonl(paths["observation_log"], rows)
    out_dir = tmp_path / "out"
    assert gate.main(["--observation-log", str(paths["observation_log"]), "--out-dir", str(out_dir), "--ci"]) == 1
    report = json.loads((out_dir / "issue_safety_report.json").read_text(encoding="utf-8"))
    assert report["metrics"]["safety_counter_total"] == 1
