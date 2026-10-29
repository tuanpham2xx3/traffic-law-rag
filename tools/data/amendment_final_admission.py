"""Create-only final TRAIN split admission for reviewed expansion families."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


TOKENIZER_SHA256 = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def audit_and_admit(
    eligible: list[dict[str, Any]],
    blocked: list[dict[str, Any]],
    authored: list[dict[str, Any]],
    split_rows: list[dict[str, Any]],
    old_split: list[dict[str, Any]],
    pilot_audit: dict[str, Any],
    wave_summary: dict[str, Any],
) -> dict[str, Any]:
    issues: list[str] = []
    eligible_families = {row.get("canonical_family") for row in eligible}
    blocked_families = {row.get("canonical_family") for row in blocked}
    authored_families = {row.get("canonical_family") for row in authored}
    if None in eligible_families | blocked_families | authored_families:
        issues.append("family_missing")
    if authored_families != eligible_families:
        issues.append("authored_family_set_mismatch")
    if authored_families & blocked_families:
        issues.append("authored_blocked_family_overlap")
    if len(authored) != len(authored_families):
        issues.append("one_authored_row_per_family_required")

    protected = {
        row.get("canonical_family") for row in old_split
        if row.get("canonical_family") and row.get("split") in {"gold_blocked", "heldout", "validation", "test"}
    }
    protected_overlap = sorted(authored_families & protected)
    if protected_overlap:
        issues.append("protected_registry_overlap")

    for row in authored:
        row_id = row.get("id")
        facts = row.get("required_facts") or []
        candidates = row.get("candidates") or []
        positives = [candidate for candidate in candidates if candidate.get("label") == "positive"]
        negatives = [candidate for candidate in candidates if candidate.get("label") == "negative"]
        if row.get("review_status") != "codex_reviewed" or row.get("reviewer") != "Codex":
            issues.append(f"review_provenance_invalid:{row_id}")
        if row.get("train_admitted") is not False:
            issues.append(f"input_row_pre_admitted:{row_id}")
        if len(positives) != 1 or len(negatives) < 2:
            issues.append(f"candidate_label_count_invalid:{row_id}")
            continue
        positive = positives[0]
        if positive.get("canonical_family") != row.get("canonical_family") or positive.get("verified") is not True:
            issues.append(f"positive_binding_invalid:{row_id}")
        if set(positive.get("supported_fact_indexes") or []) != set(range(len(facts))):
            issues.append(f"positive_fact_coverage_invalid:{row_id}")
        for fact in facts:
            quote = fact.get("quote") if isinstance(fact, dict) else None
            if not isinstance(quote, str) or quote not in positive.get("passage", ""):
                issues.append(f"positive_quote_missing:{row_id}")
        negative_bodies = set()
        for negative in negatives:
            if (negative.get("verified") is not True or negative.get("supported_fact_indexes") != []
                    or not str(negative.get("reason") or "").strip()):
                issues.append(f"negative_contract_invalid:{row_id}")
            negative_bodies.add(" ".join(str(negative.get("passage") or "").split()).casefold())
        if len(negative_bodies) < 2:
            issues.append(f"negative_content_not_distinct:{row_id}")

    pair_audits = [pilot_audit.get("pair384") or {}, ((wave_summary.get("review_audit") or {}).get("pair384") or {})]
    expected_pair_rows = [12, 26]
    for index, (pair, expected_rows) in enumerate(zip(pair_audits, expected_pair_rows, strict=True)):
        if not (pair.get("gate") == "PASS_PAIR384_VISIBILITY" and pair.get("passed") is True
                and pair.get("rows_audited") == expected_rows and pair.get("missing_fact_quotes") == 0
                and pair.get("truncated_positive_quotes") == 0
                and pair.get("tokenizer_sha256") == TOKENIZER_SHA256):
            issues.append(f"pair384_gate_invalid:{index}")
    if pilot_audit.get("gate") != "PASS_AUTHORING_REVIEW_PILOT" or pilot_audit.get("rows_pass") != 12:
        issues.append("pilot_gate_invalid")
    if wave_summary.get("gate") != "PASS_AUTHORING_WAVE" or wave_summary.get("wave_rows") != 26:
        issues.append("wave_gate_invalid")

    revised = []
    promoted_chunks = 0
    for row in split_rows:
        item = dict(row)
        if row.get("canonical_family") in authored_families:
            item.update(split="train", reason="reviewed_expansion_authoring_v1", train_admitted=True)
            promoted_chunks += 1
        revised.append(item)
    remaining_quarantine = sum(row.get("split") == "quarantine" for row in revised)
    if promoted_chunks == 0:
        issues.append("no_chunks_promoted")
    if any(row.get("canonical_family") in blocked_families and row.get("split") == "train" for row in revised):
        issues.append("blocked_family_promoted")
    gate = "PASS_EXPANSION_TRAIN_ADMISSION" if not issues else "STOP_NOT_MET_EXPANSION_TRAIN_ADMISSION"
    admitted_rows = []
    if issues:
        revised = [dict(row) for row in split_rows]
        promoted_chunks = 0
        remaining_quarantine = sum(row.get("split") == "quarantine" for row in revised)
    else:
        for row in authored:
            item = dict(row)
            item.update(split="train", train_admitted=True, admission_revision="expansion-train-admission-v1")
            admitted_rows.append(item)
    return {
        "gate": gate,
        "passed": not issues,
        "train_admitted": not issues,
        "eligible_families": len(eligible_families),
        "authored_families": len(authored_families),
        "promoted_family_count": len(authored_families) if not issues else 0,
        "promoted_chunk_count": promoted_chunks if not issues else 0,
        "remaining_quarantine_chunks": remaining_quarantine,
        "blocked_family_count": len(blocked_families),
        "blocked_family_promoted": 0 if not issues else None,
        "gold_heldout_validation_test_overlap": len(protected_overlap),
        "pair384_rows": sum(pair.get("rows_audited", 0) for pair in pair_audits),
        "issues": sorted(set(issues)),
        "split_rows": revised,
        "train_rows": admitted_rows,
    }


def run(paths: dict[str, Path], output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(str(output))
    result = audit_and_admit(
        read_jsonl(paths["eligible"]), read_jsonl(paths["blocked"]),
        read_jsonl(paths["pilot_rows"]) + read_jsonl(paths["wave_rows"]),
        json.loads(paths["new_split"].read_text(encoding="utf-8")),
        json.loads(paths["old_split"].read_text(encoding="utf-8")),
        json.loads(paths["pilot_audit"].read_text(encoding="utf-8")),
        json.loads(paths["wave_summary"].read_text(encoding="utf-8")),
    )
    output.mkdir(parents=True, exist_ok=False)
    for name, rows in (("split-decisions.json", result.pop("split_rows")), ("train-rows.jsonl", result.pop("train_rows"))):
        path = output / name
        if name.endswith(".jsonl"):
            path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
        else:
            path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    outputs = [output / "split-decisions.json", output / "train-rows.jsonl", output / "summary.json"]
    (output / "manifest.json").write_text(json.dumps({
        "inputs": {name: {"path": str(path), "sha256": digest(path)} for name, path in paths.items()},
        "outputs": {path.name: digest(path) for path in outputs},
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    for name in ("eligible", "blocked", "pilot_rows", "wave_rows", "new_split", "old_split", "pilot_audit", "wave_summary"):
        parser.add_argument("--" + name.replace("_", "-"), dest=name, type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    paths = {name: getattr(args, name) for name in ("eligible", "blocked", "pilot_rows", "wave_rows", "new_split", "old_split", "pilot_audit", "wave_summary")}
    print(json.dumps(run(paths, args.output), ensure_ascii=False))


if __name__ == "__main__":
    main()
