"""Repair the proposed split using recovered baseline lineage and reviewed aliases.

Outputs remain proposals until all required semantic reviews are complete.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage
from tools.data.all33_component_closure import UnionFind

PRICE_ALIAS_UNITS = [
    "au::8fdcab49c296a7bebb1844ef",  # consolidated original fee provision
    "au::074c61ee3050e358e27d1732",  # original TT238 fee provision
    "au::e99447c9beaab924226c4ffe",  # TT11 price display/tax duties
    "au::ebb31187892f9855f60c4ce7",  # TT40 declaration/display duties
]


def repair_split(components: list[dict], proposals: list[dict], baseline_metadata: list[dict],
                 aliases: list[list[str]]) -> tuple[list[dict], list[dict], dict]:
    by_family = {family: row["component_id"] for row in components for family in row["families"]}
    uf = UnionFind(row["component_id"] for row in components)
    for families in aliases:
        ids = {by_family[family] for family in families}
        for cid in ids:
            uf.union(min(ids), cid)
    lineage_families = {row["family"] for row in baseline_metadata}
    unlocated_docs = {row["family"].split("::")[0] for row in baseline_metadata if row.get("location_status") != "exact_chunk_family"}
    old_split = {row["component_id"]: row for row in proposals}
    groups = {}
    for row in components:
        groups.setdefault(uf.find(row["component_id"]), []).append(row)
    revised_components, revised_split = [], []
    changed = []
    for members in sorted(groups.values(), key=lambda rows: rows[0]["component_id"]):
        families = sorted({family for row in members for family in row["families"]})
        old_ids = sorted(row["component_id"] for row in members)
        cid = old_ids[0] if len(old_ids) == 1 else "component::" + sha_bytes("\n".join(families).encode())[:24]
        seen = sorted(f for f in families if f in lineage_families or f.split("::")[0] in unlocated_docs)
        previous = {old_split[old_id]["split"] for old_id in old_ids}
        status = "quarantined" if any(row["disposition"] == "quarantined" for row in members) else "candidate" if any(row["disposition"] == "candidate" for row in members) else "excluded"
        if status == "quarantined":
            target, basis = "quarantine", "preserve_unresolved_effect_quarantine"
        elif status == "excluded":
            target, basis = "excluded", "no_eligible_unit"
        elif seen or "train" in previous:
            target, basis = "train", "recovered_baseline_exposure_or_prior_train_requires_train"
        elif len(previous) == 1:
            target, basis = next(iter(previous)), "preserve_unexposed_component_proposal"
        else:
            target, basis = "quarantine", "merged_evaluation_component_needs_explicit_assignment"
        component = {"component_id": cid, "families": families, "instruments": sorted({doc for row in members for doc in row["instruments"]}),
                     "candidate_units": sum(row["candidate_units"] for row in members), "disposition": status,
                     "parent_component_ids": old_ids, "semantic_duplicate_closure_reviewed": False,
                     "reviewed_alias_merge": len(old_ids) > 1, "train_admitted": False}
        revised_components.append(component)
        revised_split.append({**component, "split": target, "basis": basis, "baseline_exposed_families": seen,
                              "previous_splits": sorted(previous), "status": "proposal_pending_global_semantic_review"})
        if previous != {target} or len(old_ids) > 1:
            changed.append({"component_id": cid, "parent_component_ids": old_ids, "previous_splits": sorted(previous),
                            "new_split": target, "baseline_exposed_families": seen, "basis": basis})
    leaks = [family for row in revised_split if row["split"] in {"validation", "test"} for family in row["baseline_exposed_families"]]
    audit = {"schema": "all33-lineage-repaired-split-v1", "passed": not leaks,
             "baseline_lineage_overlap_after_repair": leaks, "components": len(revised_components),
             "component_split_counts": dict(Counter(row["split"] for row in revised_split)),
             "candidate_unit_split_counts": {split: sum(row["candidate_units"] for row in revised_split if row["split"] == split)
                                              for split in sorted({row["split"] for row in revised_split})},
             "changed_components": changed, "semantic_duplicate_closure_reviewed": False,
             "split_frozen_for_authoring": False, "authoring_authorized": False}
    return revised_components, revised_split, audit


def main() -> None:
    base = ROOT / "reports/all33-coverage-v2-r4"
    lineage = ROOT / "reports/all33-baseline-lineage-v1/audit-v2"
    source_reviews = ROOT / "reports/all33-source-scope-review-v1"
    units = {row["unit_id"]: row for row in load_jsonl(base / "02-answer-units/answer-units.jsonl")}
    alias_units = [units[uid] for uid in PRICE_ALIAS_UNITS]
    alias_receipts = []
    reference = alias_units[0]
    for unit in alias_units[1:]:
        if not all(term in unit["quote"].casefold() for term in ("đăng kiểm", "niêm yết", "công khai", "giá dịch vụ")):
            raise ValueError("manually_reviewed_price_alias_source_changed")
        alias_receipts.append({"left_unit_id": reference["unit_id"], "right_unit_id": unit["unit_id"],
                               "left_quote_sha256": reference["quote_sha256"], "right_quote_sha256": unit["quote_sha256"],
                               "left_family": reference["family"], "right_family": unit["family"],
                               "shared_fact_scope": "Đơn vị/cơ sở đăng kiểm phải niêm yết, công khai thông tin giá dịch vụ.",
                               "scope": "shared obligation subset only; not complete legal equivalence or timeline certification",
                               "reviewer": "Codex /root", "review_is_independent": False})
    components = load_jsonl(base / "03-components/components.jsonl")
    proposals = load_jsonl(base / "04-split/component-split.jsonl")
    metadata = load_jsonl(lineage / "baseline-train-chunks.jsonl") + load_jsonl(lineage / "baseline-protected-chunk-metadata.jsonl")
    revised, split, audit = repair_split(components, proposals, metadata, [[row["family"] for row in alias_units]])
    family_components = {family: row for row in split for family in row["families"]}
    approved = load_jsonl(source_reviews / "source-scope-approved-units.jsonl")
    witnesses = []
    for row in approved:
        component = family_components[row["unit"]["family"]]
        witnesses.append({"review_id": row["review_id"], "unit_id": row["unit"]["unit_id"], "family": row["unit"]["family"],
                          "new_component_id": component["component_id"], "new_split": component["split"],
                          "source_scope_reviewed": True, "authoring_authorized": False})
    audit["reviewed_source_units"] = len(witnesses)
    audit["reviewed_source_units_in_proposed_train"] = sum(row["new_split"] == "train" for row in witnesses)
    audit["reviewed_alias_pairs"] = len(alias_receipts)
    if any(row["new_split"] != "train" for row in witnesses):
        raise ValueError("approved_source_unit_did_not_remain_in_proposed_train")
    write_stage(ROOT / "reports/all33-lineage-repaired-split-v1", {"components.jsonl": revised, "component-split.jsonl": split,
                "split-audit.json": audit, "manual-semantic-alias-receipts.jsonl": alias_receipts,
                "reviewed50-split-witnesses.jsonl": witnesses}, schema="all33-lineage-repaired-split-manifest-v1",
                inputs=[base / "02-answer-units/answer-units.jsonl", base / "03-components/components.jsonl", base / "04-split/component-split.jsonl",
                        lineage / "manifest.json", lineage / "baseline-train-chunks.jsonl", lineage / "baseline-protected-chunk-metadata.jsonl",
                        source_reviews / "manifest.json", source_reviews / "source-scope-approved-units.jsonl", Path(__file__)], passed=audit["passed"])
    print(json.dumps({key: value for key, value in audit.items() if key != "changed_components"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
