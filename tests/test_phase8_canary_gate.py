import json

from traffic_eval.gates.phase8_canary_gate import main


def test_phase8_canary_gate_mock_writes_artifacts(tmp_path):
    out_dir = tmp_path / "phase8"

    rc = main(["--out-dir", str(out_dir)])

    assert rc == 0
    report = json.loads((out_dir / "phase8-report.json").read_text(encoding="utf-8"))
    assert report["campaign"] == "phase8_canary"
    assert report["decision"] == "phase8_shadow_canary_pass"
    assert report["checks"]["runtime_smoke_ok"] is True
    assert report["checks"]["traces_written"] is True
    assert (out_dir / "phase8-summary.md").exists()
    assert (out_dir / "phase8-cases.csv").exists()
    assert (out_dir / "phase8-traces.jsonl").exists()
    assert (out_dir / "phase8-decision.md").exists()
