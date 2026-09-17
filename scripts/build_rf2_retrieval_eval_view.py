"""Build evaluator-compatible answerable/refusal views from frozen RF2 Gold."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import yaml


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gold", type=Path, default=Path("data/laws/workspace_v2/eval/gold_rf2_primary_verified/framework-scenario-answer-real-corpus-gold-v1.yaml"))
    parser.add_argument("--out", type=Path, default=Path("data/laws/workspace_v2/eval/rf2_primary_benchmark_view"))
    args = parser.parse_args(argv)
    raw = yaml.safe_load(args.gold.read_text(encoding="utf-8")) or {}
    cases = raw.get("cases") or []
    answerable = [case for case in cases if case.get("answerable") is True]
    refusals = [case for case in cases if case.get("answerable") is False]
    if len(answerable) + len(refusals) != len(cases) or any(not case.get("relevant_chunk_ids") for case in answerable):
        raise ValueError("RF2 Gold has invalid answerability/citation partition")
    args.out.mkdir(parents=True, exist_ok=True)
    metadata = {"schema_version": "rf2-retrieval-view-v1", "source_sha256": "sha256:" + hashlib.sha256(args.gold.read_bytes()).hexdigest(), "source_modified": False}
    (args.out / "answerable.yaml").write_text(yaml.safe_dump({**metadata, "cases": answerable}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (args.out / "refusal.yaml").write_text(yaml.safe_dump({**metadata, "cases": refusals}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print({"total": len(cases), "answerable": len(answerable), "refusal": len(refusals)})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
