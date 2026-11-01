from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Iterable


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _records_by_key(rows: Iterable[dict], key: str) -> dict[str, dict]:
    result = {}
    for row in rows:
        value = row.get(key)
        if not isinstance(value, str) or not value or value in result:
            raise ValueError(f"invalid_or_duplicate_{key}:{value}")
        result[value] = row
    return result


def audit_fast_lane(
    controller_rows: Iterable[dict],
    inventory_rows: Iterable[dict],
    split_rows: Iterable[dict],
    blocked_rows: Iterable[dict],
) -> dict:
    controller_rows = list(controller_rows)
    inventory_rows = list(inventory_rows)
    split_rows = list(split_rows)
    blocked_rows = list(blocked_rows)
    inventory_by_hash: dict[str, list[dict]] = {}
    for row in inventory_rows:
        inventory_by_hash.setdefault(row.get("body_sha256", ""), []).append(row)
    split_by_chunk = _records_by_key(split_rows, "chunk_id")
    blocked_families = {r.get("canonical_family") for r in blocked_rows}
    blocked_family_overlap_families = sorted({
        row.get("canonical_family")
        for row in controller_rows
        if row.get("canonical_family") in blocked_families
    })

    identity_issues: list[str] = []
    identity_matched = 0
    disposition_counts: Counter[str] = Counter()
    split_counts: Counter[str] = Counter()
    blocked_family_overlap_bodies = 0
    train_admitted_bodies = 0
    split_train_not_admitted_bodies = 0
    missing_split_chunks: list[str] = []

    for row in controller_rows:
        row_identity_ok = True
        unit_id = row.get("source_unit_id", "")
        body_hash = row.get("body_sha256", "")
        text = row.get("text", "")
        if not isinstance(text, str) or _sha(text) != body_hash:
            identity_issues.append(f"controller_body_hash_mismatch:{unit_id}")
            row_identity_ok = False
        matches = inventory_by_hash.get(body_hash, [])
        if len(matches) != 1:
            identity_issues.append(f"inventory_match_count_{len(matches)}:{unit_id}")
            row_identity_ok = False
            inventory = matches[0] if len(matches) == 1 else None
        else:
            inventory = matches[0]
        if inventory is not None:
            if inventory.get("text") != text:
                identity_issues.append(f"body_text_mismatch:{unit_id}")
                row_identity_ok = False
            if sorted(inventory.get("chunk_ids", [])) != sorted(row.get("source_chunk_ids", [])):
                identity_issues.append(f"chunk_id_mapping_mismatch:{unit_id}")
                row_identity_ok = False
            if sorted(inventory.get("source_groups", [])) != sorted(row.get("source_groups", [])):
                identity_issues.append(f"source_group_mismatch:{unit_id}")
                row_identity_ok = False
            if inventory.get("canonical_family") != row.get("canonical_family"):
                identity_issues.append(f"canonical_family_mismatch:{unit_id}")
                row_identity_ok = False
            expected_records = {
                r.get("chunk_id"): r.get("content_hash")
                for r in inventory.get("source_records", [])
            }
            actual_records = {
                r.get("chunk_id"): r.get("content_hash")
                for r in row.get("source_records", [])
            }
            if expected_records != actual_records:
                identity_issues.append(f"source_record_hash_mapping_mismatch:{unit_id}")
                row_identity_ok = False
        if row_identity_ok:
            identity_matched += 1

        family = row.get("canonical_family")
        if family in blocked_families:
            blocked_family_overlap_bodies += 1

        decisions = []
        for chunk_id in row.get("source_chunk_ids", []):
            decision = split_by_chunk.get(chunk_id)
            if decision is None:
                missing_split_chunks.append(chunk_id)
            else:
                decisions.append(decision)
        if len(decisions) != len(row.get("source_chunk_ids", [])) or not decisions:
            split_counts["missing"] += 1
            continue
        if all(
            d.get("split") == "train"
            and d.get("train_admitted") is True
            and (d.get("source_group_id") or d.get("component_id"))
            for d in decisions
        ):
            split_counts["train_admitted"] += 1
            train_admitted_bodies += 1
        elif all(d.get("split") == "train" for d in decisions):
            split_counts["train_not_admitted"] += 1
            split_train_not_admitted_bodies += 1
        elif any(d.get("split") == "quarantine" for d in decisions):
            split_counts["quarantine"] += 1
        else:
            split_counts["other_or_mixed"] += 1

    gate = "PASS_SOURCE_SPLIT" if (
        not identity_issues
        and not missing_split_chunks
        and train_admitted_bodies == len(controller_rows)
    ) else "STOP_NOT_MET_CURRENT_SPLIT"
    return {
        "controller_body_count": len(controller_rows),
        "source_identity_match_count": identity_matched,
        "source_identity_issues": identity_issues,
        "current_split_body_counts": dict(sorted(split_counts.items())),
        "current_train_admitted_body_count": train_admitted_bodies,
        "current_split_train_not_admitted_body_count": split_train_not_admitted_bodies,
        "missing_split_chunk_count": len(missing_split_chunks),
        "missing_split_chunks": missing_split_chunks,
        "source_blocked_family_overlap_body_count": blocked_family_overlap_bodies,
        "source_blocked_family_overlap_families": blocked_family_overlap_families,
        "source_blocked_family_overlap_is_not_gold_leakage_proof": True,
        "gold_protected_scope_status": "not_certified",
        "gate": gate,
    }


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--corpus-root", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    corpus_root = args.corpus_root or (root.parent / "GP-corpus-clean-v2")
    here = root / "reports/question-pool-train-v1-fast-lane"
    controller = _read_jsonl(here / "controller-v1.jsonl")
    receipts = []
    for path in sorted((here / "receipts/controller-batches").glob("batch-*.jsonl")):
        receipts.extend(_read_jsonl(path))
    from tools.data.question_pool_train_v1_review import reduce_state
    from tools.data.question_pool_train_v1_progress import compute_progress

    state = reduce_state(controller, receipts)
    progress = compute_progress(state, receipts)
    inventory = _read_jsonl(root / "reports/question-pool-coverage-source-inventory-v2/source-body-inventory.jsonl")
    source_manifest_path = root / "reports/question-pool-source-universe-reconciliation-v1/manifest.json"
    source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
    inventory_rel = "reports/question-pool-coverage-source-inventory-v2/source-body-inventory.jsonl"
    queue_rel = "reports/question-pool-source-universe-reconciliation-v1/train-candidate-review-queue-v1.jsonl"
    inventory_hash = hashlib.sha256((root / inventory_rel).read_bytes()).hexdigest()
    queue_hash = hashlib.sha256((root / queue_rel).read_bytes()).hexdigest()
    manifest_errors = []
    if source_manifest.get("inputs", {}).get(inventory_rel) != inventory_hash:
        manifest_errors.append("source_inventory_hash_mismatch")
    if source_manifest.get("outputs", {}).get("train-candidate-review-queue-v1.jsonl") != queue_hash:
        manifest_errors.append("source_candidate_queue_hash_mismatch")
    wave_dir = root / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2"
    split_path = wave_dir / "split-decisions.json"
    split_rows = json.loads(split_path.read_text(encoding="utf-8"))
    split_by_chunk = {row["chunk_id"]: row for row in split_rows}
    from tools.data.amendment_train_promotion import _verify_manifest
    split_manifest_issues = _verify_manifest(root, wave_dir)
    from tools.data.question_pool_admission_guard import load_source_gate
    source_gate = load_source_gate(root)
    blocked = _read_jsonl(root / "reports/question-pool-source-coverage-risk-closure-v1/source-block-ledger.jsonl")
    result = audit_fast_lane(controller, inventory, split_rows, blocked)
    base_chunks_path = corpus_root / "data/laws/workspace_v2/build/base/corpus_v1_chunks.jsonl"
    current_chunk_binding = {"status": "not_available"}
    if base_chunks_path.is_file():
        current_chunks = _read_jsonl(base_chunks_path)
        current_by_id = _records_by_key(current_chunks, "chunk_id")
        exact_text = exact_hash = missing = 0
        for row in controller:
            for source in row.get("source_records", []):
                current = current_by_id.get(source.get("chunk_id"))
                if current is None:
                    missing += 1
                    continue
                exact_text += current.get("text") == row.get("text")
                exact_hash += current.get("content_hash") == source.get("content_hash")
        total_refs = sum(len(row.get("source_records", [])) for row in controller)
        current_chunk_binding = {
            "status": "audited",
            "corpus_chunks_path": str(base_chunks_path),
            "exact_text_ref_count": exact_text,
            "exact_source_record_hash_ref_count": exact_hash,
            "hash_mismatch_with_text_exact_ref_count": exact_text - exact_hash,
            "missing_chunk_ref_count": missing,
            "total_chunk_refs": total_refs,
        }
    v72 = _read_jsonl(root / "reports/question-pool-label-token-split-v72/combined-decisions-v72.jsonl")
    registry = {
        row["id"]: row
        for row in _read_jsonl(root / "reports/question-pool-reconciliation-v2/registry.jsonl")
    }
    families_by_decision: dict[str, set[str]] = {}
    for decision in v72:
        family = registry.get(decision.get("id"), {}).get("source_family_claim")
        if family:
            families_by_decision.setdefault(decision["decision"], set()).add(family)
    candidate_families = {row.get("canonical_family") for row in controller}
    bodies_by_family = Counter(row.get("canonical_family") for row in controller)
    gold_overlap = candidate_families & families_by_decision.get("gold_reserved", set())
    quarantine_source = candidate_families & families_by_decision.get("quarantined_source", set())
    quarantine_scope = candidate_families & families_by_decision.get("quarantined_scope", set())
    current_train_families = candidate_families & families_by_decision.get("train", set())
    gold_source_refs = [
        registry.get(decision.get("id"), {}).get("source_chunk_id")
        for decision in v72
        if decision.get("decision") == "gold_reserved"
    ]
    split_chunk_ids = {r.get("chunk_id") for r in split_rows}
    gold_source_ids = {source_id for source_id in gold_source_refs if source_id}
    mapped_gold_source_ids = {source_id for source_id in gold_source_ids if source_id in split_chunk_ids}
    gold_components = {
        split_by_chunk[chunk_id].get("component_id")
        for chunk_id in mapped_gold_source_ids
        if chunk_id in split_by_chunk and split_by_chunk[chunk_id].get("component_id")
    }
    candidate_components = {
        split_by_chunk[chunk_id].get("component_id")
        for row in controller
        for chunk_id in row.get("source_chunk_ids", [])
        if chunk_id in split_by_chunk and split_by_chunk[chunk_id].get("component_id")
    }
    result.update({
        "schema": "question-pool-train-v1-fast-lane-audit-v1",
        "audit_execution": "complete",
        "review_progress": progress,
        "review_state_counts": dict(Counter(row["state"] for row in state)),
        "answer_unit_count": sum(len(row.get("answer_units", [])) for row in state),
        "provider_calls": sum(row.get("provider_calls", 0) for row in receipts),
        "train_admitted_by_semantic_receipt_count": sum(row.get("train_admitted") is True for row in receipts),
        "source_candidate_queue_sha256": queue_hash,
        "controller_sha256": hashlib.sha256((here / "controller-v1.jsonl").read_bytes()).hexdigest(),
        "source_inventory_sha256": inventory_hash,
        "current_split_sha256": hashlib.sha256(split_path.read_bytes()).hexdigest(),
        "current_base_chunk_binding": current_chunk_binding,
        "source_gate_blocked_family_count": len(source_gate.blocked_families),
        "source_manifest_issues": manifest_errors,
        "current_split_manifest_issues": split_manifest_issues,
        "reviewer": "Codex /root",
        "gold_scope_note": "No candidate-specific Gold/protected clearance is inferred by this audit.",
        "current_v72_family_audit": {
            "candidate_family_count": len(candidate_families),
            "gold_reserved_family_count": len(families_by_decision.get("gold_reserved", set())),
            "exact_gold_reserved_family_overlap_count": len(gold_overlap),
            "exact_gold_reserved_family_overlap": sorted(gold_overlap),
            "quarantined_source_overlap_family_count": len(quarantine_source),
            "quarantined_source_overlap_body_count": sum(bodies_by_family[f] for f in quarantine_source),
            "quarantined_scope_overlap_family_count": len(quarantine_scope),
            "quarantined_scope_overlap_body_count": sum(bodies_by_family[f] for f in quarantine_scope),
            "quarantine_source_scope_union_family_count": len(quarantine_source | quarantine_scope),
            "quarantine_source_scope_union_body_count": sum(bodies_by_family[f] for f in quarantine_source | quarantine_scope),
            "families_in_both_quarantine_classes": sorted(quarantine_source & quarantine_scope),
            "exact_current_train_family_overlap_count": len(current_train_families),
            "gold_reserved_source_reference_row_count": len(gold_source_refs),
            "gold_reserved_unique_source_chunk_count": len(gold_source_ids),
            "gold_reserved_source_reference_rows_without_exact_split_row_count": sum(source_id not in split_chunk_ids for source_id in gold_source_refs),
            "gold_reserved_unique_source_chunks_without_exact_split_row_count": len(gold_source_ids - mapped_gold_source_ids),
            "candidate_component_count": len(candidate_components),
            "mapped_gold_component_count": len(gold_components),
            "candidate_gold_component_overlap_count": len(candidate_components & gold_components),
            "interpretation": "Exact Gold-family overlap is reported separately; quarantined or unmapped families remain blocked and do not prove Gold leakage.",
        },
    })
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not manifest_errors and not split_manifest_issues else 2


if __name__ == "__main__":
    raise SystemExit(main())
