"""Fail-closed structural checks for expanded provisional Gold splits."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.build_gold_pdf_review_html import citation_payload
from scripts.generate_gold_pilot_blueprint_9router import BLUEPRINT, source_group, too_similar
from traffic_eval.gold_v2.core import normalize_text


def validate(dev: dict, holdout: dict, chunks: list[dict], pdf_dir: Path, output: Path,
             allow_dev_type_drift: bool = False) -> dict:
    by_id = {str(row["chunk_id"]): row for row in chunks}
    errors: list[str] = []
    dev_cases, holdout_cases = dev.get("cases") or [], holdout.get("cases") or []
    for name, cases, multiplier, split in (("dev", dev_cases, 5, "dev"),
                                          ("holdout_candidate", holdout_cases, 2, "holdout_candidate")):
        counts = Counter(c.get("question_type") for c in cases)
        target = {key: value * multiplier for key, value in BLUEPRINT.items()}
        if counts != target and not (name == "dev" and allow_dev_type_drift
                                     and sum(counts.values()) == sum(target.values())
                                     and set(counts) <= set(target)):
            errors.append(f"{name}: wrong counts {dict(counts)} != {target}")
        if any(c.get("split") != split for c in cases):
            errors.append(f"{name}: split mismatch")
        if len({c.get("id") for c in cases}) != len(cases):
            errors.append(f"{name}: duplicate IDs")
        for case in cases:
            citations = list(case.get("expected_citations") or [])
            if not citations:
                errors.append(f"{case.get('id')}: no citation")
            if not case.get("required_facts"):
                errors.append(f"{case.get('id')}: no facts")
            for cid in citations:
                if str(cid) not in by_id:
                    errors.append(f"{case.get('id')}: missing chunk {cid}")
                    continue
                evidence = citation_payload(str(cid), by_id, pdf_dir, output)
                if evidence.get("error"):
                    errors.append(f"{case.get('id')}: {evidence['error']} {cid}")
    dev_ids = {str(cid) for c in dev_cases for cid in c.get("expected_citations") or []}
    holdout_ids = {str(cid) for c in holdout_cases for cid in c.get("expected_citations") or []}
    shared_ids = dev_ids & holdout_ids
    if shared_ids:
        errors.append(f"shared citation chunks: {len(shared_ids)}")
    dev_groups = {source_group(by_id[cid]) for cid in dev_ids if cid in by_id}
    holdout_groups = {source_group(by_id[cid]) for cid in holdout_ids if cid in by_id}
    shared_groups = dev_groups & holdout_groups
    if shared_groups:
        errors.append(f"shared source groups: {len(shared_groups)}")
    questions = [normalize_text(str(c.get("question") or "")) for c in dev_cases + holdout_cases]
    exact_duplicate_count = len(questions) - len(set(questions))
    if exact_duplicate_count:
        errors.append(f"duplicate questions: {exact_duplicate_count}")
    near_pairs = []
    for i, q in enumerate(questions):
        for j in range(i):
            if too_similar(q, {questions[j]}):
                near_pairs.append((str((dev_cases + holdout_cases)[j]["id"]),
                                   str((dev_cases + holdout_cases)[i]["id"])))
    if near_pairs:
        errors.append(f"near-duplicate pairs: {len(near_pairs)}")
    return {"dev": len(dev_cases), "holdout_candidate": len(holdout_cases),
            "dev_type_counts": dict(Counter(c.get("question_type") for c in dev_cases)),
            "dev_type_drift_allowed": allow_dev_type_drift,
            "shared_chunk_count": len(shared_ids), "shared_group_count": len(shared_groups),
            "near_duplicate_pairs": near_pairs, "errors": errors, "pass": not errors}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dev", type=Path, required=True)
    parser.add_argument("--holdout", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--pdf-dir", type=Path, default=Path("data/laws/workspace_v2/sources/pdfs"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--allow-dev-type-drift", action="store_true",
                        help="Permit type reclassification after dev Gold repairs; keep all other gates.")
    args = parser.parse_args()
    chunks = [json.loads(line) for line in args.chunks.read_text(encoding="utf-8").splitlines() if line.strip()]
    result = validate(yaml.safe_load(args.dev.read_text(encoding="utf-8")),
                      yaml.safe_load(args.holdout.read_text(encoding="utf-8")),
                      chunks, args.pdf_dir, args.out, args.allow_dev_type_drift)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["pass"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
