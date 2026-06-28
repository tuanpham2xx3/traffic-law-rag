from pathlib import Path

from traffic_eval.campaigns.r45_finalize import ROUND_SPECS


def test_round_budget_is_bounded() -> None:
    assert len([name for name in ROUND_SPECS if name.startswith("p4_")]) == 3
    assert len([name for name in ROUND_SPECS if name.startswith("p5_")]) == 2
    assert "p4_r1_probe" not in ROUND_SPECS
    assert "p5_r1_probe" not in ROUND_SPECS


def test_round_reports_are_named_by_phase() -> None:
    for name, spec in ROUND_SPECS.items():
        expected = "phase4_report.json" if name.startswith("p4_") else "phase5_report.json"
        assert spec["report"] == expected
        assert Path(spec["report"]).suffix == ".json"
