"""Create nested S150/S300/S431 subsets from the exact safe 431 handoff derivative."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage
from tools.data.freeze_train432_nested_subsets import (
    _query_equivalence_groups, fact_coverage_units, _order_units, sampling_risk,
)

V3 = ROOT / "reports/train432-pretrain-v3"
TRAIN = V3 / "06-safe-training-data-v1"
OVERLAP = ROOT / "reports/train432-pretrain-v2/overlap-topic-review/pair-adjudications.jsonl"
OUT = V3 / "06-nested-safe-train431-v1"


def sha(value: object) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def build() -> dict[str, dict]:
    source_rows = load_jsonl(TRAIN / "questions.jsonl")
    pairs = load_jsonl(TRAIN / "train-pairs.jsonl")
    if len(source_rows) != 431 or len({r["id"] for r in source_rows}) != 431:
        raise ValueError("expected_431_safe_train_rows")
    if any(r["id"] == "next50-026" for r in source_rows):
        raise ValueError("quarantined_row_present")
    # Add only explicit split metadata for sampling; unknown topic remains unknown.
    rows = []
    for row in source_rows:
        r = dict(row)
        family = r.get("canonical_family")
        if not family:
            raise ValueError(f"missing_family:{r['id']}")
        r["instrument_id"] = family.split("::", 1)[0]
        r["topic"] = r.get("topic") or "unknown"
        rows.append(r)
    ids = {r["id"] for r in rows}
    if any(p["query_id"] not in ids for p in pairs):
        raise ValueError("orphan_training_pair")
    query_unit = _query_equivalence_groups(rows)
    fact_units = fact_coverage_units(rows)
    ordered_units = _order_units(rows, query_unit, fact_units)
    grouped: dict[str, list[dict]] = {}
    for r in rows:
        grouped.setdefault(query_unit[r["id"]], []).append(r)
    representatives = {unit: sorted(group, key=lambda r: r["id"])[0]["id"] for unit, group in grouped.items()}
    unit_count = len(ordered_units)
    if unit_count <= 300:
        raise ValueError(f"insufficient_unique_query_equivalence_units:{unit_count}")
    selected = {
        "S150": {representatives[u] for u in ordered_units[:150]},
        "S300": {representatives[u] for u in ordered_units[:300]},
        "S431": set(ids),
    }
    if not selected["S150"] < selected["S300"] < selected["S431"]:
        raise ValueError("subsets_not_strictly_nested")
    out: dict[str, dict] = {}
    for name, chosen in selected.items():
        subset_rows = [r for r in rows if r["id"] in chosen]
        subset_pairs = [p for p in pairs if p["query_id"] in chosen]
        selection = [{
            "query_id": r["id"],
            "query_equivalence_id": query_unit[r["id"]],
            "fact_coverage_unit_ids": fact_units[r["id"]],
            "sampling_complexity": sampling_risk(r),
            "selection_role": "all_rows" if name == "S431" else (
                "unit_representative" if representatives[query_unit[r["id"]]] == r["id"] else "equivalent_example_held_out"
            ),
            "topic_metadata_source": "handoff field; missing values set unknown; not a re-adjudicated taxonomy",
        } for r in subset_rows]
        out[name] = {
            "questions.jsonl": subset_rows,
            "train-pairs.jsonl": subset_pairs,
            "selection.jsonl": selection,
            "summary.json": {
                "subset": name,
                "questions": len(subset_rows), "pairs": len(subset_pairs),
                "positive_pairs": sum(p["label"] == 1.0 for p in subset_pairs),
                "negative_pairs": sum(p["label"] == 0.0 for p in subset_pairs),
                "query_equivalence_units_total": unit_count,
                "selected_equivalence_units": len({query_unit[qid] for qid in chosen}),
                "fact_coverage_units": len({u for r in subset_rows for u in fact_units[r["id"]]}),
                "topic_counts_unadjudicated": dict(sorted(Counter(r["topic"] for r in subset_rows).items())),
                "current_law_certified": False, "model_training_authorized": False,
            },
        }
    return out


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"immutable_output_exists:{OUT}")
    stages = build()
    inputs = [TRAIN / "manifest.json", TRAIN / "questions.jsonl", TRAIN / "train-pairs.jsonl", OVERLAP, Path(__file__)]
    for name, payload in stages.items():
        write_stage(OUT / name, payload, schema=f"train431-nested-{name.lower()}-v1", inputs=inputs, passed=True)
    summary = {name: payload["summary.json"] for name, payload in stages.items()}
    (OUT / "nested-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT / "nested-manifest.json").write_text(json.dumps({
        "schema": "train431-nested-subsets-v1", "passed": True,
        "inputs": [{"path": str(p.resolve()), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in inputs],
        "subsets": {name: sha(payload["selection.jsonl"]) for name, payload in stages.items()},
        "question_counts": {name: payload["summary.json"]["questions"] for name, payload in stages.items()},
        "train_admitted": False, "model_training_authorized": False, "current_law_certified": False,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
