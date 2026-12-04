"""Create S150/S300/S431 from final reviewed source-relative TRAIN431 data."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage
from tools.data import freeze_train432_nested_subsets as subset_logic

V3 = ROOT / "reports/train432-pretrain-v3"
TRAIN = V3 / "06-safe-training-data-v3"
OVERLAP_STAGE = V3 / "03-semantic-closure-v3"
OUT = V3 / "06-nested-safe-train431-v4"


def sha(value: object) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def build() -> dict[str, dict]:
    subset_logic.OVERLAP = OVERLAP_STAGE / "pair-adjudications.jsonl"
    source_rows = load_jsonl(TRAIN / "questions.jsonl")
    pairs = load_jsonl(TRAIN / "train-pairs.jsonl")
    if len(source_rows) != 431 or len({r["id"] for r in source_rows}) != 431:
        raise ValueError("expected_431_final_train_questions")
    if any(r["id"] == "next50-026" for r in source_rows):
        raise ValueError("quarantine_in_final_train")
    rows = []
    for row in source_rows:
        r = dict(row)
        family = r.get("canonical_family") or (r.get("candidates") or [{}])[0].get("canonical_family")
        if not family:
            raise ValueError(f"missing_canonical_family:{r['id']}")
        r["canonical_family"] = family
        r["instrument_id"] = family.split("::", 1)[0]
        r["topic"] = r.get("topic") or "unknown"
        rows.append(r)
    ids = {r["id"] for r in rows}
    if len(pairs) != 1349 or any(p["query_id"] not in ids for p in pairs):
        raise ValueError("final_train_pair_shape_invalid")
    q_equiv = subset_logic._query_equivalence_groups(rows)
    f_units = subset_logic.fact_coverage_units(rows)
    order = subset_logic._order_units(rows, q_equiv, f_units)
    grouped: dict[str, list[dict]] = {}
    for r in rows:
        grouped.setdefault(q_equiv[r["id"]], []).append(r)
    reps = {unit: sorted(group, key=lambda r: r["id"])[0]["id"] for unit, group in grouped.items()}
    if len(order) <= 300:
        raise ValueError("insufficient_train_query_units")
    chosen = {
        "S150": {reps[u] for u in order[:150]},
        "S300": {reps[u] for u in order[:300]},
        "S431": set(ids),
    }
    if not chosen["S150"] < chosen["S300"] < chosen["S431"]:
        raise ValueError("subsets_not_strictly_nested")
    outputs = {}
    for name, qids in chosen.items():
        qs = [r for r in rows if r["id"] in qids]
        ps = [p for p in pairs if p["query_id"] in qids]
        selection = [{
            "query_id": r["id"], "query_equivalence_id": q_equiv[r["id"]],
            "fact_coverage_unit_ids": f_units[r["id"]],
            "sampling_complexity": subset_logic.sampling_risk(r),
            "selection_role": "all_rows" if name == "S431" else (
                "unit_representative" if reps[q_equiv[r["id"]]] == r["id"] else "equivalent_example_held_out"
            ),
            "topic_metadata_source": "audited source handoff field; absent values remain unknown; taxonomy not fully harmonized",
        } for r in qs]
        outputs[name] = {
            "questions.jsonl": qs, "train-pairs.jsonl": ps, "selection.jsonl": selection,
            "summary.json": {
                "subset": name, "questions": len(qs), "pairs": len(ps),
                "positive_pairs": sum(p["label"] == 1.0 for p in ps),
                "negative_pairs": sum(p["label"] == 0.0 for p in ps),
                "query_equivalence_units_total": len(order),
                "selected_equivalence_units": len({q_equiv[qid] for qid in qids}),
                "fact_coverage_units": len({unit for r in qs for unit in f_units[r["id"]]}),
                "topic_counts_unadjudicated": dict(sorted(Counter(r["topic"] for r in qs).items())),
                "current_law_certified": False, "model_training_authorized": False,
            },
        }
    return outputs


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"immutable_output_exists:{OUT}")
    stages = build()
    inputs = [TRAIN / "manifest.json", TRAIN / "questions.jsonl", TRAIN / "train-pairs.jsonl",
              OVERLAP_STAGE / "manifest.json", OVERLAP_STAGE / "pair-adjudications.jsonl", Path(__file__)]
    for name, payload in stages.items():
        write_stage(OUT / name, payload, schema=f"train431-final-nested-{name.lower()}-v1", inputs=inputs, passed=True)
    summary = {name: payload["summary.json"] for name, payload in stages.items()}
    (OUT / "nested-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT / "nested-manifest.json").write_text(json.dumps({
        "schema": "train431-final-nested-subsets-v1", "passed": True,
        "inputs": [{"path": str(p.resolve()), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in inputs],
        "subsets": {name: sha(payload["selection.jsonl"]) for name, payload in stages.items()},
        "question_counts": {name: payload["summary.json"]["questions"] for name, payload in stages.items()},
        "train_admitted": False, "model_training_authorized": False, "current_law_certified": False,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
