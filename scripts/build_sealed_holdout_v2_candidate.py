"""Build an isolated 60-case provisional holdout candidate (never an official run)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from traffic_eval.holdout_v2.registry import build_registry, case_overlap_reasons, source_group, write_registry
from traffic_eval.holdout_v2.validation import HOLDOUT_V2_QUOTAS
from traffic_rag.query_understanding.legal_evidence_profiles import PROFILES


def _default_runner(argv: list[str]) -> int:
    return subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "generate_gold_pilot_blueprint_9router.py"), *argv], check=False).returncode


def build_candidate(*, chunks: Path, observed: list[Path], out_dir: Path,
                    seed: int = 20260918, model: str = "ag/gemini-3.1-pro-low",
                    runner=_default_runner) -> None:
    rows = [json.loads(line) for line in chunks.read_text(encoding="utf-8").splitlines() if line.strip()]
    chunks_by_id = {str(row["chunk_id"]): row for row in rows}
    datasets = [yaml.safe_load(path.read_text(encoding="utf-8")) or {} for path in observed]
    profile_targets = {str(cid) for profile in PROFILES for cid in profile.target_chunk_ids}
    registry = build_registry(datasets=datasets, chunks_by_id=chunks_by_id, profile_targets=profile_targets)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_registry(out_dir / "contamination-registry.json", registry)
    # The pilot CLI requires a Gold file even when registry exclusions are passed directly.
    observed_file = observed[0] if observed else out_dir / "empty-observed.yaml"
    if not observed:
        observed_file.write_text("cases: []\n", encoding="utf-8")
    provisional = out_dir / "provisional.yaml"
    all_rejected: list[dict] = []
    usage: Counter = Counter()
    previous_count = -1
    for attempt in range(20):
        argv = ["--chunks", str(chunks), "--existing-gold", str(observed_file),
                "--out", str(provisional), "--seed", str(seed + attempt),
                "--model", model, "--split", "holdout_candidate", "--target-multiplier", "2"]
        if provisional.exists():
            argv.extend(["--append-from", str(provisional)])
        for path in observed[1:]:
            argv.extend(["--exclude-sources-from", str(path)])
        for cid in sorted(registry.citation_ids | registry.profile_targets):
            argv.extend(["--exclude-primary-id", cid])
        profile_groups = {source_group(chunks_by_id[cid]) for cid in registry.profile_targets if cid in chunks_by_id}
        for group in sorted(registry.source_groups | profile_groups):
            argv.extend(["--exclude-source-group", group])
        code = runner(argv)
        if code not in (0, 2):
            raise RuntimeError(f"generator failed with exit code {code}")
        payload = yaml.safe_load(provisional.read_text(encoding="utf-8")) or {}
        cases = payload.get("cases") or []
        counts = Counter(str(case.get("question_type")) for case in cases)
        run_path = provisional.with_suffix(".run.json")
        run = json.loads(run_path.read_text(encoding="utf-8"))
        all_rejected.extend(run.get("rejected") or [])
        usage.update({key: value for key, value in (run.get("usage") or {}).items() if isinstance(value, (int, float))})
        if counts == Counter(HOLDOUT_V2_QUOTAS):
            break
        if len(cases) <= previous_count:
            raise ValueError(f"candidate generation stalled at {dict(counts)}")
        previous_count = len(cases)
    else:
        raise ValueError(f"candidate generation exhausted attempts at {dict(counts)}")
    overlap = {str(case.get("id")): reasons for case in cases
               if (reasons := case_overlap_reasons(case, registry, chunks_by_id))}
    if overlap:
        raise ValueError(f"candidate contamination: {overlap}")
    (out_dir / "generation-run.json").write_text(json.dumps({
        "model": model, "seed": seed, "attempts": attempt + 1,
        "accepted": len(cases), "accepted_by_type": dict(counts),
        "usage": dict(usage), "rejected": all_rejected,
        "observed_paths": [str(path) for path in observed],
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--observed", type=Path, action="append", default=[])
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/workspace_v2/eval/sealed_holdout_v2/candidate"))
    parser.add_argument("--seed", type=int, default=20260918)
    parser.add_argument("--model", default="ag/gemini-3.1-pro-low")
    args = parser.parse_args()
    build_candidate(chunks=args.chunks, observed=args.observed, out_dir=args.out_dir,
                    seed=args.seed, model=args.model)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
