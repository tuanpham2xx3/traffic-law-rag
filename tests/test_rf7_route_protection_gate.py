import json

from traffic_eval.gates import rf7_route_protection_gate as gate

from tests.rf7_test_helpers import rf7_fixture, write_jsonl


def test_rf7_route_protection_blocks_exact_framework_route(tmp_path):
    paths = rf7_fixture(tmp_path)
    rows = [json.loads(line) for line in paths["observation_log"].read_text(encoding="utf-8").splitlines()]
    exact = next(row for row in rows if row["query_type"] == "exact_citation_lookup")
    exact["served_route"] = "framework_scenario_candidate"
    exact["served_retriever"] = "framework_scenario_candidate"
    write_jsonl(paths["observation_log"], rows)
    out_dir = tmp_path / "out"
    assert gate.main(["--observation-log", str(paths["observation_log"]), "--out-dir", str(out_dir), "--ci"]) == 1
    report = json.loads((out_dir / "route_protection_report.json").read_text(encoding="utf-8"))
    assert report["metrics"]["exact_citation_framework_route_count"] == 1
