import json

from traffic_eval.gates.situation_parser_gate import evaluate_cases, main


def test_situation_parser_gate_emits_group_and_check_metrics_without_raw_query(tmp_path):
    cases = [
        {
            "id": "case-1",
            "group": "single_action_scenario",
            "query": "Tôi đi xe máy vượt đèn đỏ thì bị phạt không?",
            "expected": {
                "query_type": "natural_scenario_lookup",
                "vehicle_type": ["xe mô tô", "xe gắn máy"],
                "actions": ["không chấp hành hiệu lệnh đèn tín hiệu giao thông"],
                "conditions": ["đèn tín hiệu giao thông màu đỏ"],
                "legal_issues_count": 1,
            },
        },
        {
            "id": "case-2",
            "group": "exact_citation_bypass",
            "query": "điểm b khoản 1 Điều 32 Nghị định 168 quy định gì?",
            "expected": {
                "query_type": "exact_citation_lookup",
                "should_bypass_situation_parser": True,
                "retrieval_query_count": 0,
            },
        },
    ]

    report = evaluate_cases(cases)

    assert report["passed"] == 2
    assert report["group_metrics"]["single_action_scenario"]["passed"] == 1
    assert report["check_metrics"]["query_type"]["passed"] == 2
    assert "query" not in report["rows"][0]
    assert report["rows"][0]["query_sha256"]


def test_situation_parser_gate_cli_writes_rows_and_group_summary(tmp_path):
    fixture = tmp_path / "fixture.yaml"
    out_dir = tmp_path / "out"
    fixture.write_text(
        """
cases:
  - id: low-confidence
    group: ambiguous_scenario
    query: "Phạt sao?"
    expected:
      query_type: natural_scenario_lookup
      confidence: low
      needs_clarification: true
      missing_fields: [actions]
""".lstrip(),
        encoding="utf-8",
    )

    assert main(["--fixture", str(fixture), "--out-dir", str(out_dir), "--ci", "--min-cases", "1"]) == 0

    summary = json.loads((out_dir / "parser_eval_summary.json").read_text(encoding="utf-8"))
    rows = [json.loads(line) for line in (out_dir / "parser_eval_rows.jsonl").read_text(encoding="utf-8").splitlines()]
    assert summary["group_metrics"]["ambiguous_scenario"]["pass_rate"] == 1.0
    assert rows[0]["id"] == "low-confidence"
    assert "query" not in rows[0]
    assert (out_dir / "confusion_by_group.json").exists()
