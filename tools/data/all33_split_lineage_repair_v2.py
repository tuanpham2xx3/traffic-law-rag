"""Rebind the reviewed scopes to corrected wrapped-reference parsing and close known aliases."""
from __future__ import annotations

import json
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage
from tools.data.all33_split_lineage_repair import PRICE_ALIAS_UNITS, repair_split


def main() -> None:
    base = ROOT / "reports/all33-coverage-v2-r5"
    lineage = ROOT / "reports/all33-baseline-lineage-v1/audit-v2"
    reviews = ROOT / "reports/all33-source-scope-review-v1"
    units = {row["unit_id"]: row for row in load_jsonl(base / "02-answer-units/answer-units.jsonl")}
    by_family = {}
    for unit in units.values():
        by_family.setdefault(unit["family"], []).append(unit)
    flag_pointer = [unit for unit in by_family["ND-151-2024::dieu_19"] if "Đối với cờ hiệu ưu tiên" in unit["quote"]]
    if len(flag_pointer) != 1 or "Phụ lục I kèm theo Nghị định này" not in flag_pointer[0]["quote"]:
        raise ValueError("wrapped_flag_appendix_pointer_not_restored")
    groups = [[units[uid] for uid in PRICE_ALIAS_UNITS],
              [units["au::4bbc2a93cc141761ff2c4ece"], flag_pointer[0]],
              [units["au::cf7dcc4f3284466da0806611"], units["au::697caef885b15050e77ae354"]]]
    reasons = ["Shared subset: registry units must post and disclose service prices.",
               "Shared appendix identity: ND151 Appendix I contains priority-signal technical requirements, including flags. A TRAIN fact already uses this pointer.",
               "Shared funding-source subset: road-safety fines and plate-auction proceeds after state-budget payment. Treat the database-specific use and general source rule conservatively in one component."]
    receipts = []
    for group, reason in zip(groups, reasons):
        for unit in group[1:]:
            receipts.append({"left_unit_id": group[0]["unit_id"], "right_unit_id": unit["unit_id"],
                             "left_quote_sha256": group[0]["quote_sha256"], "right_quote_sha256": unit["quote_sha256"],
                             "left_family": group[0]["family"], "right_family": unit["family"], "reason": reason,
                             "reviewer": "Codex /root", "review_is_independent": False,
                             "scope": "conservative shared-fact subset grouping; not full legal or temporal equivalence"})
    metadata = load_jsonl(lineage / "baseline-train-chunks.jsonl") + load_jsonl(lineage / "baseline-protected-chunk-metadata.jsonl")
    components, split, audit = repair_split(load_jsonl(base / "03-components/components.jsonl"),
                                          load_jsonl(base / "04-split/component-split.jsonl"), metadata,
                                          [[unit["family"] for unit in group] for group in groups])
    assigned = {family: row for row in split for family in row["families"]}
    approved = load_jsonl(reviews / "source-scope-approved-units.jsonl")
    witnesses = []
    for row in approved:
        unit = units[row["unit"]["unit_id"]]
        if sha_bytes(json.dumps(unit, ensure_ascii=False, sort_keys=True).encode()) != row["source_packet_sha256"]:
            raise ValueError(f"reviewed_unit_metadata_changed_requires_rejudge:{row['review_id']}")
        component = assigned[unit["family"]]
        witnesses.append({"review_id": row["review_id"], "unit_id": unit["unit_id"], "family": unit["family"],
                          "new_component_id": component["component_id"], "new_split": component["split"],
                          "source_scope_receipt_unchanged": True, "authoring_authorized": False})
    if len(witnesses) != 50 or any(row["new_split"] != "train" for row in witnesses):
        raise ValueError("reviewed50_source_or_split_witness_failed")
    audit.update({"reviewed_source_units": 50, "reviewed_source_units_in_proposed_train": 50,
                  "reviewed_alias_pairs": len(receipts), "wrapped_appendix_reference_parser_fixed": True,
                  "unit_scope_receipts_rebound_unchanged": 50})
    parent_files = [base / "02-answer-units/answer-units.jsonl", base / "03-components/components.jsonl",
                    base / "04-split/component-split.jsonl", lineage / "manifest.json",
                    lineage / "baseline-train-chunks.jsonl", lineage / "baseline-protected-chunk-metadata.jsonl",
                    reviews / "manifest.json", reviews / "source-scope-approved-units.jsonl", Path(__file__),
                    ROOT / "tools/data/all33_split_lineage_repair.py"]
    write_stage(ROOT / "reports/all33-lineage-repaired-split-v2", {"components.jsonl": components,
                "component-split.jsonl": split, "split-audit.json": audit,
                "manual-semantic-alias-receipts.jsonl": receipts, "reviewed50-split-witnesses.jsonl": witnesses},
                schema="all33-lineage-repaired-split-manifest-v2", inputs=parent_files, passed=audit["passed"])
    print(json.dumps({key: value for key, value in audit.items() if key != "changed_components"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
