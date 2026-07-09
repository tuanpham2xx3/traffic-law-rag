import argparse
import json
from pathlib import Path

from traffic_eval.gates.rf10_benchmark_readiness_gate import build_report, write_artifacts


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def test_benchmark_readiness_gate_passes_when_all_reports_are_ready(tmp_path: Path) -> None:
    setup = tmp_path / "setup.json"
    eval_report = tmp_path / "eval.json"
    worktree = tmp_path / "worktree.json"
    _write_json(setup, {"decision": "rf10_setup_pass", "official_benchmark_blockers": ["current_dirty"]})
    _write_json(
        eval_report,
        {
            "decision": "rf10_eval_set_final_ready",
            "summary": {"case_count": 338, "query_group_counts": {"natural_scenario": 96}},
        },
    )
    _write_json(
        worktree,
        {
            "decision": "rf10_official_worktree_ready",
            "official_benchmark_ready": True,
            "after": {"path": "C:/PROJECT/GP-rf10-official", "checkpoint_commit": "abc123"},
        },
    )
    args = argparse.Namespace(
        setup_report=setup,
        eval_report=eval_report,
        worktree_report=worktree,
        out_dir=tmp_path / "out",
    )

    report = build_report(args)
    write_artifacts(args.out_dir, report)

    assert report["decision"] == "rf10_official_benchmark_ready"
    assert report["missing"] == []
    assert (args.out_dir / "benchmark_readiness.json").is_file()


def test_benchmark_readiness_gate_blocks_when_eval_not_final(tmp_path: Path) -> None:
    setup = tmp_path / "setup.json"
    eval_report = tmp_path / "eval.json"
    worktree = tmp_path / "worktree.json"
    _write_json(setup, {"decision": "rf10_setup_pass"})
    _write_json(eval_report, {"decision": "rf10_eval_set_needs_gold_review", "summary": {}})
    _write_json(worktree, {"official_benchmark_ready": True, "after": {}})
    args = argparse.Namespace(
        setup_report=setup,
        eval_report=eval_report,
        worktree_report=worktree,
        out_dir=tmp_path / "out",
    )

    report = build_report(args)

    assert report["decision"] == "rf10_official_benchmark_blocked"
    assert report["missing"][0]["requirement"] == "rf10_eval_set_final_ready"
