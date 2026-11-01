from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable

from tools.data.question_pool_train_v1_rebind import (
    DEFAULT_CORPUS_ROOT,
    FAST_LANE,
    ROOT,
    _read_jsonl,
    sha256_bytes,
    verify_rebind,
)


WAVE_DIR = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2"
DEFAULT_OUTPUT = ROOT / "reports/question-pool-train-v1-split-v3"
RELATION_MAP_DIR = ROOT / "reports/question-pool-train-v1-relation-map-v2"


def _unique_index(rows: Iterable[dict], key, error_name: str) -> dict:
    result = {}
    for row in rows:
        value = key(row)
        if value in result:
            raise ValueError(f"{error_name}:{value}")
        result[value] = row
    return result


def build_split_audit(
    controller_rows: Iterable[dict],
    rebind_rows: Iterable[dict],
    split_rows: Iterable[dict],
    v72_decisions: Iterable[dict],
    v72_registry: Iterable[dict],
    source_block_rows: Iterable[dict],
    *,
    review_states: dict[str, str],
    unmapped_gold_chunk_count: int,
    relation_map_summary: dict | None = None,
) -> tuple[list[dict], list[dict], dict, dict]:
    controller_rows = list(controller_rows)
    rebind_rows = list(rebind_rows)
    split_rows = list(split_rows)
    v72_decisions = list(v72_decisions)
    v72_registry = list(v72_registry)
    source_block_rows = list(source_block_rows)
    relation_map_summary = relation_map_summary or {}
    relation_closure_complete = (
        relation_map_summary.get("relation_closure_complete") is True
        if relation_map_summary else True
    )
    relation_map_gate = relation_map_summary.get("mapping_gate")
    relation_map_overlap = relation_map_summary.get("candidate_gold_component_overlap_count", 0)

    rebind_by_key = _unique_index(
        rebind_rows,
        lambda row: (row.get("source_unit_id"), row.get("body_sha256"), row.get("chunk_id")),
        "duplicate_rebind_key",
    )
    split_by_chunk = _unique_index(split_rows, lambda row: row.get("chunk_id"), "duplicate_split_chunk_id")
    registry_by_id = _unique_index(v72_registry, lambda row: row.get("id"), "duplicate_v72_registry_id")
    blocked_by_family: dict[str, list[dict]] = defaultdict(list)
    for row in source_block_rows:
        family = row.get("canonical_family")
        if isinstance(family, str):
            blocked_by_family[family].append(row)

    decisions_by_family: dict[str, set[str]] = defaultdict(set)
    gold_families: set[str] = set()
    gold_source_chunk_ids: list[str] = []
    for decision in v72_decisions:
        registry = registry_by_id.get(decision.get("id"), {})
        family = registry.get("source_family_claim")
        if isinstance(family, str) and family:
            decisions_by_family[family].add(decision.get("decision", "unknown"))
            if decision.get("decision") == "gold_reserved":
                gold_families.add(family)
        if decision.get("decision") == "gold_reserved":
            source_id = registry.get("source_chunk_id")
            if isinstance(source_id, str) and source_id:
                gold_source_chunk_ids.append(source_id)

    candidate_families = {row.get("canonical_family") for row in controller_rows}
    direct_gold_families = candidate_families & gold_families
    historical_quarantined_source_families = {
        family for family in candidate_families
        if "quarantined_source" in decisions_by_family.get(family, set())
    }
    historical_quarantined_scope_families = {
        family for family in candidate_families
        if "quarantined_scope" in decisions_by_family.get(family, set())
    }

    candidate_component_ids: set[str] = set()
    candidate_component_by_family: dict[str, set[str]] = defaultdict(set)
    for candidate in controller_rows:
        for chunk_id in candidate.get("source_chunk_ids", []):
            current = split_by_chunk.get(chunk_id)
            component_id = current.get("component_id") if current else None
            if isinstance(component_id, str) and component_id:
                candidate_component_ids.add(component_id)
                candidate_component_by_family[candidate.get("canonical_family")].add(component_id)

    gold_components: set[str] = set()
    split_chunk_ids = set(split_by_chunk)
    for chunk_id in gold_source_chunk_ids:
        row = split_by_chunk.get(chunk_id)
        if row and isinstance(row.get("component_id"), str) and row["component_id"]:
            gold_components.add(row["component_id"])
    candidate_gold_component_overlap = candidate_component_ids & gold_components
    gold_chunk_reference_missing_count = sum(chunk_id not in split_chunk_ids for chunk_id in gold_source_chunk_ids)
    gold_unique_chunk_missing_count = len(set(gold_source_chunk_ids) - split_chunk_ids)

    out_rows: list[dict] = []
    family_rows: dict[str, list[dict]] = defaultdict(list)
    for candidate in controller_rows:
        unit_id = candidate.get("source_unit_id")
        body_hash = candidate.get("body_sha256")
        state = review_states.get(unit_id, "unknown")
        chunk_ids = candidate.get("source_chunk_ids", [])
        if not chunk_ids:
            chunk_ids = [None]
        for chunk_id in chunk_ids:
            rebind = rebind_by_key.get((unit_id, body_hash, chunk_id))
            current = split_by_chunk.get(chunk_id) if chunk_id else None
            family = candidate.get("canonical_family")
            blockers: list[str] = []
            if state != "verified":
                blockers.append("semantic_source_review_blocked" if state == "blocked" else "semantic_source_review_unresolved")
            if rebind is None:
                blockers.append("source_rebind_row_missing")
            elif str(rebind.get("disposition", "")).startswith("blocked_"):
                blockers.append("source_rebind_blocked")
            if current is None:
                blockers.append("current_split_row_missing")
            else:
                if current.get("canonical_family") != family:
                    blockers.append("current_split_family_mismatch")
                if current.get("split") != "train":
                    blockers.append("current_split_not_train")
                if current.get("train_admitted") is not True:
                    blockers.append("current_train_not_admitted")
                if not (current.get("source_group_id") or current.get("component_id")):
                    blockers.append("current_source_group_missing")
            if family in direct_gold_families:
                blockers.append("direct_gold_family_overlap")
            component_id = current.get("component_id") if current else None
            if component_id in candidate_gold_component_overlap:
                blockers.append("gold_component_overlap")
            family_blocks = blocked_by_family.get(family, [])
            if family_blocks:
                blockers.append("source_block_ledger_exclusion")
            if unmapped_gold_chunk_count:
                blockers.append("protected_registry_incomplete")
            if relation_map_gate and relation_map_gate != "PASS_FAMILY_MAP_ONLY":
                blockers.append("protected_family_mapping_incomplete")
            if relation_map_overlap:
                blockers.append("conservative_relation_gold_component_overlap")
            if not relation_closure_complete:
                blockers.append("relation_closure_incomplete")

            admitted = not blockers
            row = {
                "schema": "question-pool-train-v1-split-decision-v1",
                "source_unit_id": unit_id,
                "body_sha256": body_hash,
                "chunk_id": chunk_id,
                "canonical_family": family,
                "current_content_hash": rebind.get("current_content_hash") if rebind else None,
                "source_review_state": state,
                "current_split": current.get("split") if current else None,
                "current_train_admitted": current.get("train_admitted") if current else None,
                "current_source_group_id": current.get("source_group_id") if current else None,
                "current_component_id": component_id,
                "proposed_source_group_id": (current.get("source_group_id") if admitted and current else None),
                "relation_closure_verified": admitted,
                "proposed_split": "train" if admitted else "quarantine",
                "train_admitted": admitted,
                "blockers": sorted(set(blockers)),
                "v72_decisions_for_family": sorted(decisions_by_family.get(family, set())),
                "source_block_ledger_row_ids": sorted(row.get("id", "") for row in family_blocks),
                "direct_gold_family_overlap": family in direct_gold_families,
                "gold_component_overlap": component_id in candidate_gold_component_overlap,
            }
            out_rows.append(row)
            family_rows[family].append(row)

    components: dict[str, dict] = {}
    for family, rows in family_rows.items():
        ids = {row.get("current_component_id") for row in rows if row.get("current_component_id")}
        for component_id in ids or {f"unresolved::{family}"}:
            entry = components.setdefault(component_id, {
                "component_id": component_id,
                "candidate_families": [],
                "candidate_source_unit_ids": [],
                "candidate_chunk_ids": [],
                "current_split_counts": Counter(),
                "relation_closure_verified": False,
                "train_admitted": False,
            })
            entry["candidate_families"].append(family)
            for row in rows:
                entry["candidate_source_unit_ids"].append(row["source_unit_id"])
                if row.get("chunk_id"):
                    entry["candidate_chunk_ids"].append(row["chunk_id"])
                entry["current_split_counts"][str(row.get("current_split"))] += 1
    component_rows = []
    for component_id, entry in sorted(components.items()):
        member_rows = [row for row in out_rows if row.get("current_component_id") == component_id]
        component_admitted = bool(member_rows) and all(row.get("train_admitted") is True for row in member_rows)
        component_rows.append({
            **entry,
            "candidate_families": sorted(set(entry["candidate_families"])),
            "candidate_source_unit_ids": sorted(set(entry["candidate_source_unit_ids"])),
            "candidate_chunk_ids": sorted(set(entry["candidate_chunk_ids"])),
            "current_split_counts": dict(sorted(entry["current_split_counts"].items())),
            "relation_closure_verified": component_admitted,
            "train_admitted": component_admitted,
        })

    body_count_by_family = Counter(row.get("canonical_family") for row in controller_rows)
    historical_quarantine_source_bodies = sum(
        body_count_by_family[family] for family in historical_quarantined_source_families
    )
    historical_quarantine_scope_bodies = sum(
        body_count_by_family[family] for family in historical_quarantined_scope_families
    )
    direct_source_block_body_count = sum(body_count_by_family[family] for family in set(blocked_by_family) & candidate_families)
    protected_status = "clear" if (
        not direct_gold_families
        and not candidate_gold_component_overlap
        and not relation_map_overlap
        and not (set(blocked_by_family) & candidate_families)
        and not unmapped_gold_chunk_count
        and relation_closure_complete
    ) else "not_certified"
    protected = {
        "schema": "question-pool-train-v1-protected-scope-audit-v1",
        "protected_scope_status": protected_status,
        "candidate_family_count": len(candidate_families),
        "candidate_component_count": len(candidate_component_ids),
        "direct_gold_family_overlap_count": len(direct_gold_families),
        "direct_gold_family_overlap": sorted(direct_gold_families),
        "candidate_gold_component_overlap_count": len(candidate_gold_component_overlap),
        "candidate_gold_component_overlap": sorted(candidate_gold_component_overlap),
        "relation_map_gate": relation_map_summary.get("mapping_gate"),
        "relation_map_candidate_gold_overlap_count": relation_map_overlap,
        "relation_closure_status": "complete" if relation_closure_complete else "incomplete_conservative_graph",
        "historical_question_quarantine_source_family_count": len(historical_quarantined_source_families),
        "historical_question_quarantine_source_body_count": historical_quarantine_source_bodies,
        "historical_question_quarantine_scope_family_count": len(historical_quarantined_scope_families),
        "historical_question_quarantine_scope_body_count": historical_quarantine_scope_bodies,
        "source_block_ledger_candidate_family_count": len(set(blocked_by_family) & candidate_families),
        "source_block_ledger_candidate_body_count": direct_source_block_body_count,
        "source_block_ledger_candidate_row_count": sum(len(blocked_by_family[f]) for f in candidate_families),
        "gold_source_reference_count": len(gold_source_chunk_ids),
        "gold_source_reference_without_exact_split_row_count": gold_chunk_reference_missing_count,
        "gold_unique_source_chunk_without_exact_split_row_count": gold_unique_chunk_missing_count,
        "gold_source_family_mapping_missing_count": unmapped_gold_chunk_count,
        "gold_source_relation_chunk_index_missing_count": relation_map_summary.get("gold_chunk_missing_from_relation_chunk_index_count"),
        "quarantine_is_not_proof_of_gold_leakage": True,
        "direct_gold_overlap_is_not_inferred_from_quarantine": True,
        "issues": [],
    }
    if direct_gold_families:
        protected["issues"].append("candidate_family_directly_reserved_for_gold")
    if candidate_gold_component_overlap:
        protected["issues"].append("candidate_component_overlaps_mapped_gold_component")
    if relation_map_overlap:
        protected["issues"].append("candidate_component_overlaps_conservative_relation_gold_component")
    if not relation_closure_complete:
        protected["issues"].append("relation_graph_incomplete_for_legal_amendment_scope")
    if set(blocked_by_family) & candidate_families:
        protected["issues"].append("candidate_family_has_source_block_ledger_exclusion")
    if unmapped_gold_chunk_count:
        protected["issues"].append("some_gold_source_chunks_have_no_exact_current_split_row")

    review_counts = Counter(review_states.get(row.get("source_unit_id"), "unknown") for row in controller_rows)
    decision_counts = Counter(row.get("current_split") or "missing" for row in out_rows)
    admitted_count = sum(row["train_admitted"] for row in out_rows)
    eligible_count = sum(
        review_states.get(row.get("source_unit_id")) == "verified"
        and not (row.get("source_unit_id") is None)
        for row in out_rows
    )
    gate = "PASS_SPLIT_ADMISSION" if (
        eligible_count > 0
        and admitted_count == eligible_count
        and protected_status == "clear"
        and all(not row["blockers"] for row in out_rows if row["source_review_state"] == "verified")
    ) else "STOP_NOT_MET_PROTECTED_SCOPE"
    summary = {
        "schema": "question-pool-train-v1-split-summary-v1",
        "gate": gate,
        "controller_body_count": len(controller_rows),
        "candidate_family_count": len(candidate_families),
        "component_count": len(component_rows),
        "review_state_counts": dict(sorted(review_counts.items())),
        "current_split_body_counts": dict(sorted(decision_counts.items())),
        "eligible_source_supported_body_count": eligible_count,
        "train_admitted": admitted_count,
        "blocked_body_count": sum(not row["train_admitted"] for row in out_rows),
        "source_rebind_reference_count": len(rebind_rows),
        "protected_scope_status": protected_status,
        "relation_map_gate": relation_map_summary.get("mapping_gate"),
        "relation_closure_status": protected["relation_closure_status"],
        "gold_source_family_mapping_missing_count": unmapped_gold_chunk_count,
        "provider_calls": 0,
        "reviewer": "Codex",
        "next_locked_action": (
            "Resolve current source-block ledger exclusions against hash-pinned relation and admission evidence; complete candidate/Gold document and article relation closure, "
            "reconcile current split and source-group assignments, and resolve blocked source reviews. Create a new hash-pinned source-group/split revision and rejudge affected rows. "
            "Do not train or author Task 3 questions before PASS_SPLIT_ADMISSION."
            if gate != "PASS_SPLIT_ADMISSION" else "Proceed to Task 3 using only admitted answer units."
        ),
    }
    return out_rows, component_rows, protected, summary


def verify_split_audit(rows: Iterable[dict], components: Iterable[dict], protected: dict, summary: dict) -> list[str]:
    rows = list(rows)
    components = list(components)
    errors: list[str] = []
    keys = set()
    for index, row in enumerate(rows):
        key = (row.get("source_unit_id"), row.get("body_sha256"), row.get("chunk_id"))
        if key in keys:
            errors.append(f"duplicate_split_decision:{index}")
        keys.add(key)
        admitted = row.get("train_admitted")
        if type(admitted) is not bool:
            errors.append(f"admission_flag_not_boolean:{index}")
        if admitted is not (not row.get("blockers")):
            errors.append(f"admission_conflicts_with_blockers:{index}")
        if admitted is False and row.get("proposed_split") != "quarantine":
            errors.append(f"blocked_row_not_quarantined:{index}")
        if row.get("source_review_state") != "verified" and admitted is True:
            errors.append(f"non_verified_source_admitted:{index}")
        if row.get("relation_closure_verified") is not admitted:
            errors.append(f"relation_closure_admission_mismatch:{index}")
    admitted = sum(row.get("train_admitted") is True for row in rows)
    if summary.get("train_admitted") != admitted:
        errors.append("summary_admitted_count_mismatch")
    if summary.get("protected_scope_status") != protected.get("protected_scope_status"):
        errors.append("protected_scope_status_mismatch")
    if summary.get("gate") == "STOP_NOT_MET_PROTECTED_SCOPE" and admitted:
        errors.append("stop_gate_has_admitted_rows")
    if summary.get("gate") == "PASS_SPLIT_ADMISSION" and (
        not admitted or protected.get("protected_scope_status") != "clear"
    ):
        errors.append("pass_gate_without_admitted_clear_scope")
    for component in components:
        if component.get("train_admitted") is True and not component.get("relation_closure_verified"):
            errors.append(f"component_admitted_without_relation_closure:{component.get('component_id')}")
    return errors


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _verify_manifest_entry(manifest: dict, path: Path, root: Path, *, output: bool = False, names: tuple[str, ...] = ()) -> None:
    actual = sha256_bytes(path.read_bytes())
    mapping = manifest.get("outputs" if output else "inputs", {})
    keys = list(names)
    try:
        relative_path = path.resolve().relative_to(root.resolve())
        keys.extend([str(relative_path), relative_path.as_posix()])
    except ValueError:
        keys.append(str(path.resolve()))
    keys.extend([path.name, path.as_posix()])
    keys.extend([str(path.resolve()), str(path.resolve()).replace("/", "\\")])
    keys.append(path.as_posix().replace("/", "\\"))
    for key in keys:
        if mapping.get(key) == actual:
            return
    raise ValueError(f"pinned_manifest_entry_missing_or_mismatch:{path}")


def run_split(root: Path, corpus_root: Path, rebind_dir: Path, output: Path) -> dict:
    root = root.resolve()
    corpus_root = corpus_root.resolve()
    rebind_dir = rebind_dir.resolve()
    output = output.resolve()
    relation_map_dir = RELATION_MAP_DIR.resolve()
    if output.exists():
        raise FileExistsError(output)

    from tools.data.verify_question_pool_train_v1_rebind import verify_output as verify_rebind_output
    rebind_verification = verify_rebind_output(rebind_dir, root)
    if rebind_verification.get("gate") != "PASS_REBIND_VERIFY":
        raise ValueError("source_rebind_verification_failed:" + json.dumps(rebind_verification, ensure_ascii=False))
    from tools.data.question_pool_train_v1_relation_map import verify_output as verify_relation_map_output
    relation_map_verification = verify_relation_map_output(relation_map_dir, root)
    if relation_map_verification.get("gate") != "PASS_RELATION_MAP_VERIFY":
        raise ValueError("relation_map_verification_failed:" + json.dumps(relation_map_verification, ensure_ascii=False))
    relation_map_summary = _read_json(relation_map_dir / "summary.json")

    controller_path = FAST_LANE / "controller-v1.jsonl"
    fast_manifest_path = FAST_LANE / "manifest-v1.json"
    audit_path = FAST_LANE / "checkpoints/audit-v1.json"
    rebind_path = rebind_dir / "rebind-v1.jsonl"
    rebind_summary_path = rebind_dir / "rebind-summary.json"
    rebind_manifest_path = rebind_dir / "manifest.json"
    split_path = WAVE_DIR / "split-decisions.json"
    split_manifest_path = WAVE_DIR / "manifest.json"
    v72_dir = root / "reports/question-pool-label-token-split-v72"
    v72_decisions_path = v72_dir / "combined-decisions-v72.jsonl"
    v72_manifest_path = v72_dir / "manifest-v72.json"
    registry_path = root / "reports/question-pool-reconciliation-v2/registry.jsonl"
    source_block_path = root / "reports/question-pool-source-coverage-risk-closure-v1/source-block-ledger.jsonl"
    source_block_manifest_path = root / "reports/question-pool-source-coverage-risk-closure-v1/final-manifest.json"
    source_universe_path = root / "reports/question-pool-source-universe-reconciliation-v1/manifest.json"
    inventory_path = root / "reports/question-pool-coverage-source-inventory-v2/source-body-inventory.jsonl"
    queue_path = root / "reports/question-pool-source-universe-reconciliation-v1/train-candidate-review-queue-v1.jsonl"
    base_chunks_path = corpus_root / "data/laws/workspace_v2/build/base/corpus_v1_chunks.jsonl"
    required = [controller_path, fast_manifest_path, audit_path, rebind_path, rebind_summary_path,
                rebind_manifest_path, split_path, split_manifest_path, v72_decisions_path,
                v72_manifest_path, registry_path, source_block_path,
                source_block_manifest_path, source_universe_path, inventory_path, queue_path,
                base_chunks_path, relation_map_dir / "manifest.json", relation_map_dir / "summary.json"]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError("required_input_missing:" + ",".join(missing))

    fast_manifest = _read_json(fast_manifest_path)
    _verify_manifest_entry(fast_manifest, controller_path, root, output=True)
    _verify_manifest_entry(fast_manifest, audit_path, root, output=True)
    _verify_manifest_entry(fast_manifest, inventory_path, root)
    _verify_manifest_entry(fast_manifest, queue_path, root)
    _verify_manifest_entry(fast_manifest, split_manifest_path, root)
    _verify_manifest_entry(fast_manifest, split_path, root)

    rebind_manifest = _read_json(rebind_manifest_path)
    _verify_manifest_entry(rebind_manifest, rebind_path, root, output=True)
    _verify_manifest_entry(rebind_manifest, rebind_summary_path, root, output=True)
    split_manifest = _read_json(split_manifest_path)
    _verify_manifest_entry(split_manifest, split_path, root, output=True, names=("split-decisions.json",))
    from tools.data.amendment_train_promotion import _verify_manifest as verify_wave_manifest
    wave_manifest_issues = verify_wave_manifest(root, WAVE_DIR)
    if wave_manifest_issues:
        raise ValueError("current_split_manifest_invalid:" + ";".join(wave_manifest_issues))

    v72_manifest = _read_json(v72_manifest_path)
    _verify_manifest_entry(v72_manifest, v72_decisions_path, root, output=True)
    _verify_manifest_entry(v72_manifest, registry_path, root)
    _verify_manifest_entry(v72_manifest, source_block_path, root)
    source_block_manifest = _read_json(source_block_manifest_path)
    _verify_manifest_entry(source_block_manifest, source_block_path, root, output=True)
    source_universe_manifest = _read_json(source_universe_path)
    _verify_manifest_entry(source_universe_manifest, inventory_path, root)
    _verify_manifest_entry(source_universe_manifest, queue_path, root, output=True,
                           names=("train-candidate-review-queue-v1.jsonl",))

    controller = _read_jsonl(controller_path)
    rebind_rows = _read_jsonl(rebind_path)
    _verify_errors = verify_rebind(rebind_rows, expected_body_count=len(controller))
    if _verify_errors:
        raise ValueError("rebind_rows_invalid:" + ";".join(_verify_errors))
    current_split_rows = _read_json(split_path)
    v72_decisions = _read_jsonl(v72_decisions_path)
    registry = _read_jsonl(registry_path)
    source_block_rows = _read_jsonl(source_block_path)
    fast_audit = _read_json(audit_path)
    receipts_dir = FAST_LANE / "receipts/controller-batches"
    receipts = []
    for path in sorted(receipts_dir.glob("batch-*.jsonl")):
        receipts.extend(_read_jsonl(path))
    from tools.data.question_pool_train_v1_review import reduce_state
    review_state_rows = reduce_state(controller, receipts)
    review_states = {row["source_unit_id"]: row.get("state", "unknown") for row in review_state_rows}

    unmapped_gold_chunk_count = relation_map_summary.get("gold_chunk_missing_family_mapping_count")
    if not isinstance(unmapped_gold_chunk_count, int):
        raise ValueError("relation_map_missing_gold_family_mapping_count")

    rows, components, protected, summary = build_split_audit(
        controller, rebind_rows, current_split_rows, v72_decisions, registry, source_block_rows,
        review_states=review_states, unmapped_gold_chunk_count=unmapped_gold_chunk_count,
        relation_map_summary=relation_map_summary,
    )
    verifier_errors = verify_split_audit(rows, components, protected, summary)
    if verifier_errors:
        raise ValueError("split_audit_verifier_failed:" + ";".join(verifier_errors))
    prior_v72 = fast_audit.get("current_v72_family_audit", {})
    comparisons = {
        "direct_gold_family_overlap_count": prior_v72.get("exact_gold_reserved_family_overlap_count"),
        "candidate_gold_component_overlap_count": prior_v72.get("candidate_gold_component_overlap_count"),
        "gold_source_reference_without_exact_split_row_count": prior_v72.get("gold_reserved_source_reference_rows_without_exact_split_row_count"),
        "gold_unique_source_chunk_without_exact_split_row_count": prior_v72.get("gold_reserved_unique_source_chunks_without_exact_split_row_count"),
        "source_block_ledger_candidate_body_count": fast_audit.get("source_block_ledger_family_overlap_body_count"),
    }
    for field, expected in comparisons.items():
        if expected is not None and protected.get(field) != expected:
            raise ValueError(f"recomputed_protected_audit_mismatch:{field}:{protected.get(field)}:{expected}")

    output.mkdir(parents=True, exist_ok=False)
    rows_path = output / "split-decisions.json"
    components_path = output / "component-registry.json"
    protected_path = output / "protected-scope-audit.json"
    summary_path = output / "summary.json"
    rows_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    components_path.write_text(json.dumps(components, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    protected_path.write_text(json.dumps(protected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary["verifier"] = "PASS_SPLIT_AUDIT_INTEGRITY"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    input_paths = [controller_path, fast_manifest_path, audit_path, rebind_path, rebind_summary_path,
                   rebind_manifest_path, split_path, split_manifest_path, v72_decisions_path,
                   v72_manifest_path, registry_path, source_block_path,
                   source_block_manifest_path, source_universe_path, inventory_path, queue_path,
                   base_chunks_path, relation_map_dir / "manifest.json", relation_map_dir / "summary.json",
                   relation_map_dir / "gold-family-mappings.json", relation_map_dir / "candidate-family-mappings.json",
                   Path(__file__), Path(__file__).with_name("question_pool_train_v1_relation_map.py"),
                   Path(__file__).with_name("verify_question_pool_train_v1_split.py")]
    inputs = {}
    for path in input_paths:
        try:
            key = path.resolve().relative_to(root).as_posix()
        except ValueError:
            key = str(path.resolve())
        inputs[key] = sha256_bytes(path.read_bytes())
    outputs = {
        path.name: sha256_bytes(path.read_bytes())
        for path in [rows_path, components_path, protected_path, summary_path]
    }
    manifest = {
        "schema": "question-pool-train-v1-split-manifest-v1",
        "gate": summary["gate"],
        "reviewer": "Codex",
        "provider_calls": 0,
        "train_admitted": summary["train_admitted"],
        "inputs": inputs,
        "outputs": outputs,
        "verifier_errors": verifier_errors,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"output": str(output), "summary": summary, "protected_scope": protected, "manifest": manifest}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--corpus-root", type=Path, default=DEFAULT_CORPUS_ROOT)
    parser.add_argument("--rebind-dir", type=Path, default=ROOT / "reports/question-pool-train-v1-rebind-v1")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    result = run_split(args.root, args.corpus_root, args.rebind_dir, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["summary"]["gate"] == "PASS_SPLIT_ADMISSION" else 2


if __name__ == "__main__":
    raise SystemExit(main())
