"""Build an isolated 60-case provisional holdout candidate (never an official run)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from traffic_eval.holdout_v2.registry import build_registry, case_overlap_reasons, source_group, write_registry
from traffic_eval.holdout_v2.validation import HOLDOUT_V2_QUOTAS
from traffic_eval.gold_v2.core import normalize_text
from traffic_rag.query_understanding.legal_evidence_profiles import PROFILES


def _default_runner(argv: list[str]) -> int:
    return subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "generate_gold_pilot_blueprint_9router.py"), *argv], check=False).returncode


def _observed_datasets(observed: list[Path]) -> list[dict]:
    required_counts = {"gold_scale_150": 150, "sealed_holdout_v1": 26}
    categories = {key: False for key in required_counts}
    datasets = []
    for path in observed:
        if not path.is_file():
            raise ValueError(f"observed input missing: {path}")
        payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(payload, dict) or not isinstance(payload.get("cases"), list) or not payload["cases"]:
            raise ValueError(f"observed input has no cases: {path}")
        datasets.append(payload)
        for category in categories:
            if category in path.parts:
                ids = [str(case.get("id") or "") for case in payload["cases"] if isinstance(case, dict)]
                if (len(ids) < required_counts[category] or len(set(ids)) != len(ids) or not all(ids)
                        or any(not str(case.get("question") or "").strip() for case in payload["cases"])):
                    raise ValueError(f"observed {category} has incomplete or duplicate case coverage: {path}")
                categories[category] = True
    if not all(categories.values()):
        raise ValueError(f"observed inputs must include Gold 150 and sealed holdout v1: {categories}")
    return datasets


def _check_candidate_structure(cases: list[dict], chunks_by_id: dict[str, dict]) -> None:
    errors = []
    ids = set()
    questions = set()
    for position, case in enumerate(cases):
        case_id = str(case.get("id") or "")
        citations = case.get("expected_citations") or []
        facts = case.get("required_facts") or []
        provenance = case.get("source_provenance") or {}
        if not case_id or case_id in ids:
            errors.append(f"{position}:id")
        ids.add(case_id)
        question = normalize_text(str(case.get("question") or ""))
        if question and question in questions:
            errors.append(f"{position}:duplicate_question")
        questions.add(question)
        if case.get("split") != "holdout_candidate" or case.get("status") != "provisional_ai_generated_holdout_candidate":
            errors.append(f"{position}:split_status")
        if not str(case.get("question") or "").strip() or not str(case.get("expected_answer") or "").strip():
            errors.append(f"{position}:question_answer")
        if not isinstance(citations, list) or not citations or any(str(cid) not in chunks_by_id for cid in citations):
            errors.append(f"{position}:citations")
        if not isinstance(facts, list) or not facts or any(
            not isinstance(fact, dict) or not str(fact.get("text") or "").strip()
            or not fact.get("supported_by") or not set(fact["supported_by"]) <= set(citations)
            for fact in facts
        ):
            errors.append(f"{position}:facts")
        pid = str(provenance.get("primary_chunk_id") or "")
        if pid not in chunks_by_id or not provenance.get("source_page") or (
            pid in chunks_by_id and provenance.get("source_group") != source_group(chunks_by_id[pid])
        ):
            errors.append(f"{position}:provenance")
        if case.get("question_type") == "insufficient_context" and (
            case.get("answerable") is not False or not case.get("clarification_fields")
            or len(case.get("covered_scenarios") or []) < 2
        ):
            errors.append(f"{position}:insufficient_context")
    if errors:
        raise ValueError(f"candidate structural integrity failed: {errors}")


def build_candidate(*, chunks: Path, observed: list[Path], out_dir: Path,
                    seed: int = 20260918, model: str = "ag/gemini-3.1-pro-low",
                    runner=_default_runner) -> None:
    rows = [json.loads(line) for line in chunks.read_text(encoding="utf-8").splitlines() if line.strip()]
    chunks_by_id = {str(row["chunk_id"]): row for row in rows}
    datasets = _observed_datasets(observed)
    profile_targets = {str(cid) for profile in PROFILES for cid in profile.target_chunk_ids}
    registry = build_registry(datasets=datasets, chunks_by_id=chunks_by_id, profile_targets=profile_targets)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_registry(out_dir / "contamination-registry.json", registry)
    observed_file = observed[0]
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
        rejected_ids = {str(row.get("primary_chunk_id")) for row in run.get("rejected") or []
                        if row.get("primary_chunk_id")}
        rejected_groups = {source_group(chunks_by_id[cid]) for cid in rejected_ids if cid in chunks_by_id}
        if rejected_ids:
            registry = replace(registry,
                citation_ids=registry.citation_ids | rejected_ids,
                source_groups=registry.source_groups | rejected_groups)
            write_registry(out_dir / "contamination-registry.json", registry)
        usage.update({key: value for key, value in (run.get("usage") or {}).items() if isinstance(value, (int, float))})
        if counts == Counter(HOLDOUT_V2_QUOTAS):
            break
        if len(cases) <= previous_count:
            raise ValueError(f"candidate generation stalled at {dict(counts)}")
        previous_count = len(cases)
    else:
        raise ValueError(f"candidate generation exhausted attempts at {dict(counts)}")
    _check_candidate_structure(cases, chunks_by_id)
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
