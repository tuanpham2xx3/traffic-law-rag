import argparse
from pathlib import Path

from traffic_eval.gates.rf10_official_worktree_gate import build_report, write_artifacts
from traffic_rag.eval_ablation import schemas


def test_official_worktree_gate_reports_missing_worktree_without_create(tmp_path: Path) -> None:
    args = argparse.Namespace(
        worktree_path=tmp_path / "missing-worktree",
        clean_checkpoint=schemas.DEFAULT_CLEAN_CHECKPOINT,
        out_dir=tmp_path / "out",
        create=False,
    )

    report = build_report(args)

    assert report["decision"] == "rf10_official_worktree_blocked"
    assert report["missing"][0]["requirement"] == "official_clean_worktree"


def test_official_worktree_gate_writes_artifacts(tmp_path: Path) -> None:
    args = argparse.Namespace(
        worktree_path=tmp_path / "missing-worktree",
        clean_checkpoint=schemas.DEFAULT_CLEAN_CHECKPOINT,
        out_dir=tmp_path / "out",
        create=False,
    )
    report = build_report(args)
    write_artifacts(args.out_dir, report)

    assert (args.out_dir / "official_worktree_report.json").is_file()
    assert (args.out_dir / "official_worktree_report.md").is_file()
    assert (args.out_dir / "missing_requirements.json").is_file()
