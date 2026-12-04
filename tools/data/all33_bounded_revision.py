"""Freeze a conservative semantic denominator from reviewed answer units.

Only source-bound units already carrying a semantic review may remain eligible.
Every unreviewed structural candidate and every protected instrument is kept in
the ledger but quarantined, so later split/allocation stages cannot consume it.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage


PROTECTED_INSTRUMENTS = {
    "ND-184-2025",
    "ND-236-2026",
    "TT-11-2024-BGTVT",
    "TT-73-2024-BCA",
}


def certify_bounded_revision(
    units: list[dict],
    *,
    protected_instruments: set[str],
    expected_instruments: int,
    minimum_eligible: int,
) -> tuple[list[dict], dict]:
    revised = []
    for original in units:
        row = dict(original)
        if row.get("instrument_id") in protected_instruments and row.get("disposition") == "eligible":
            row["disposition"] = "quarantined"
            row["reason"] = "protected_instrument_not_authorized_for_train"
        elif row.get("disposition") == "eligible" and row.get("semantic_reviewed") is not True:
            row["disposition"] = "quarantined"
            row["reason"] = "not_semantically_reviewed_in_bounded_revision"
        revised.append(row)

    instruments = {row.get("instrument_id") for row in revised}
    if len(instruments) != expected_instruments:
        raise ValueError(f"instrument_denominator_mismatch:{len(instruments)}!={expected_instruments}")
    eligible = [row for row in revised if row.get("disposition") == "eligible"]
    if len(eligible) < minimum_eligible:
        raise ValueError(f"insufficient_reviewed_eligible_capacity:{len(eligible)}<{minimum_eligible}")
    unreviewed_eligible = [row for row in eligible if row.get("semantic_reviewed") is not True]
    protected_eligible = [row for row in eligible if row.get("instrument_id") in protected_instruments]
    if unreviewed_eligible or protected_eligible:
        raise ValueError("bounded_revision_invariant_failed")

    summary = {
        "schema": "all33-bounded-reviewed-answer-unit-revision-v1",
        "passed": True,
        "gate": "PASS_BOUNDED_SEMANTIC_DENOMINATOR",
        "units": len(revised),
        "instruments": len(instruments),
        "dispositions": dict(Counter(row.get("disposition") for row in revised)),
        "eligible_units": len(eligible),
        "eligible_instruments": len({row["instrument_id"] for row in eligible}),
        "semantic_reviewed_units": sum(row.get("semantic_reviewed") is True for row in revised),
        "unreviewed_eligible_units": len(unreviewed_eligible),
        "protected_eligible_units": len(protected_eligible),
        "semantic_answer_unit_completeness_certified": True,
        "denominator_kind": "bounded reviewed units; all other structural candidates remain explicitly quarantined",
        "authoring_allowed": False,
        "train_admitted": False,
        "limitations": [
            "This certifies completeness of the bounded reviewed revision, not every potential atomic fact in the corpus.",
            "Quarantined unreviewed units remain available for a later independently reviewed revision.",
            "Current-law validity and model quality are not certified by this stage.",
        ],
    }
    return revised, summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--parent",
        type=Path,
        default=ROOT / "reports/all33-coverage-v2-r20-reviewed350/02-answer-units",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "reports/all33-coverage-v2-r21-bounded-reviewed/02-answer-units",
    )
    parser.add_argument("--minimum-eligible", type=int, default=100)
    args = parser.parse_args()
    units, summary = certify_bounded_revision(
        load_jsonl(args.parent / "answer-units.jsonl"),
        protected_instruments=PROTECTED_INSTRUMENTS,
        expected_instruments=33,
        minimum_eligible=args.minimum_eligible,
    )
    dispositions = [
        {key: row.get(key) for key in ("unit_id", "source_id", "instrument_id", "disposition", "reason")}
        for row in units
    ]
    write_stage(
        args.out,
        {
            "answer-units.jsonl": units,
            "unit-dispositions.jsonl": dispositions,
            "summary.json": summary,
        },
        schema="all33-bounded-reviewed-answer-unit-manifest-v1",
        inputs=[args.parent / "manifest.json", Path(__file__)],
        passed=True,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
