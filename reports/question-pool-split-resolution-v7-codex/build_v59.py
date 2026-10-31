from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
V6 = ROOT / "reports/question-pool-split-resolution-v6"
Q40 = ROOT / "reports/question-pool-supported-split-proof-v1/quarantined40.jsonl"
P1 = ROOT / "reports/reranker-balanced-v1/P1-split-v3"
P1_MANIFEST = P1 / "manifest.json"
WAVE = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2"
REBIND = ROOT / "reports/reranker-source-correction-20261027/candidate-v5/conservative-split-rebind.json"

RESOLVABLE = {
    "LAW-DUONGBO-2024::dieu_4",
    "LAW-TTATGTDB-2024::dieu_74",
    "ND-166-2024::dieu_14",
}
EXPECTED_BLOCKED = {"ND-166-2024::dieu_11", "TT-11-2024-BGTVT::dieu_4"}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def j(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def jl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def verify_pins(manifest_path: Path, *, output_dir: Path | None = None) -> dict:
    manifest = j(manifest_path)
    for rel, expected in manifest.get("inputs", {}).items():
        path = Path(rel)
        if not path.is_absolute():
            path = ROOT / path
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"input_hash_mismatch:{path}")
    if output_dir:
        for rel, expected in manifest.get("outputs", {}).items():
            path = output_dir / rel
            if not path.is_file() or sha(path) != expected:
                raise ValueError(f"output_hash_mismatch:{path}")
    return manifest


def main() -> None:
    verify_pins(V6 / "manifest.json", output_dir=V6)
    verify_pins(P1_MANIFEST, output_dir=P1)
    verify_pins(WAVE / "manifest.json", output_dir=WAVE)
    p1_manifest = j(P1_MANIFEST)
    wave_manifest = j(WAVE / "manifest.json")
    rebind = j(REBIND)

    gold_families: set[str] = set()
    gold_input_pins = []
    for item in rebind["gold_inputs"]:
        path = Path(item["path"])
        if not path.is_absolute():
            path = ROOT / path
        actual = sha(path)
        if actual != item["sha256"]:
            raise ValueError(f"gold_input_hash_mismatch:{path}")
        body = path.read_text(encoding="utf-8-sig")
        gold_families.update(re.findall(r"[A-Z0-9-]+::dieu_\d+", body))
        gold_input_pins.append({"path": str(path), "sha256": actual})

    registry = j(P1 / "component-registry.json")
    unresolved = j(P1 / "unresolved.json")
    unresolved_by_family: dict[str, list[dict]] = {}
    for witness in unresolved["reference_witnesses"]:
        unresolved_by_family.setdefault(witness.get("source_node_id", ""), []).append(witness)

    old_decisions = j(WAVE / "split-decisions.json")
    family_rows: dict[str, list[dict]] = {}
    for row in old_decisions:
        fam = row.get("canonical_family")
        if fam:
            family_rows.setdefault(fam, []).append(row)

    component_by_id = {c["component_id"]: c for c in registry}
    selected = RESOLVABLE | EXPECTED_BLOCKED
    component_results = []
    row_component: dict[str, dict] = {}

    for component_id in sorted(selected):
        component = component_by_id.get(component_id)
        if component is None:
            raise ValueError(f"missing_component:{component_id}")
        families = set(component["families"])
        if not families or not families.issubset(set(family_rows)):
            raise ValueError(f"component_family_missing_current_decision:{component_id}")
        actual_gold_overlap = sorted(families & gold_families)
        p1_gold_overlap = sorted(families & set(component.get("gold_members") or []))
        corrected = sorted(families & set(component.get("corrected_origin_members") or []))
        unresolved_witnesses = [w for fam in families for w in unresolved_by_family.get(fam, [])]
        chunks = [r for fam in families for r in family_rows[fam]]
        if any(r.get("road_domain_allowed") is not True for r in chunks):
            raise ValueError(f"non_road_chunk_in_component:{component_id}")
        if any(r.get("split") != "quarantine" or r.get("train_admitted") is not False for r in chunks):
            raise ValueError(f"unexpected_current_split_state:{component_id}")
        if actual_gold_overlap or p1_gold_overlap or corrected:
            raise ValueError(f"protected_or_corrected_component:{component_id}")
        is_resolvable = component_id in RESOLVABLE
        if is_resolvable:
            if component.get("reasons") != ["unassigned_family"]:
                raise ValueError(f"unexpected_quarantine_reason:{component_id}")
            if unresolved_witnesses:
                raise ValueError(f"unresolved_reference_in_candidate_component:{component_id}")
            if component.get("prior_splits") != ["train"]:
                raise ValueError(f"prior_split_not_train_only:{component_id}")
            split = "train"
            disposition = "split_reconciled_pending_label_and_source_admission_gates"
        else:
            if component.get("reasons") != ["unresolved_reference"] or not unresolved_witnesses:
                raise ValueError(f"expected_external_dependency_not_found:{component_id}")
            split = "quarantine"
            disposition = "quarantined_external_dependency_scope_unclosed"

        group_id = f"codex-source-group-v7::{component_id}"
        result = {
            "component_id": component_id,
            "source_group_id": group_id,
            "families": sorted(families),
            "member_chunk_count": len(chunks),
            "prior_splits": component.get("prior_splits", []),
            "prior_reasons": component.get("reasons", []),
            "gold_family_overlap": actual_gold_overlap,
            "p1_gold_members": p1_gold_overlap,
            "corrected_origin_overlap": corrected,
            "unresolved_external_reference_witnesses": unresolved_witnesses,
            "new_split": split,
            "train_admitted": False,
            "disposition": disposition,
        }
        component_results.append(result)
        for row in chunks:
            row_component[row["chunk_id"]] = result

    if set(component_by_id[c]["component_id"] for c in selected) != selected:
        raise ValueError("component_selection_mismatch")

    split_rows = []
    for old in old_decisions:
        selected_result = row_component.get(old.get("chunk_id"))
        if selected_result is None:
            continue
        updated = dict(old)
        updated.update({
            "previous_component_id": old.get("component_id"),
            "component_id": selected_result["source_group_id"],
            "source_group_id": selected_result["source_group_id"],
            "split": selected_result["new_split"],
            "reason": "codex_gold_closed_new_group_split_v7" if selected_result["new_split"] == "train" else "external_reference_scope_unclosed",
            "train_admitted": False,
            "split_revision": "question-pool-split-v7-codex",
        })
        split_rows.append(updated)

    q40 = jl(Q40)
    q_records = []
    for q in q40:
        chunks = q.get("split_witnesses", [])
        chunk_ids = {c.get("chunk_id") for c in chunks}
        matches = [row_component[cid] for cid in chunk_ids if cid in row_component]
        if len(matches) != 1:
            raise ValueError(f"question_chunk_not_bound_to_one_v7_component:{q['id']}")
        comp = matches[0]
        q_records.append({
            "question_id": q["id"],
            "question_row_sha256": q["row_sha256"],
            "positive_packet_sha256": q["positive_packet_sha256"],
            "fact_revision_sha256": q["fact_revision_sha256"],
            "canonical_family": q["canonical_family"],
            "source_group_id": comp["source_group_id"],
            "split_disposition": comp["disposition"],
            "new_split": comp["new_split"],
            "positive_runtime384_recomputed": q["positive_runtime384_recomputed"],
            "positive_quote_visibility_recomputed": q["positive_quote_visibility_recomputed"],
            "train_admitted": False,
            "reviewer": "Codex /root",
        })

    summary = {
        "schema": "question-pool-split-resolution-v7-codex",
        "as_of": "2026-11-01",
        "reviewer": "Codex /root (local evidence review; zero provider calls)",
        "pinned_gold_inputs": len(gold_input_pins),
        "pinned_gold_families_scanned": len(gold_families),
        "protected_overlap_components": 0,
        "reviewed_relation_components": len(component_results),
        "components_reconciled_to_train_group": sum(c["new_split"] == "train" for c in component_results),
        "components_remain_quarantined": sum(c["new_split"] == "quarantine" for c in component_results),
        "source_chunk_split_decisions": len(split_rows),
        "source_chunks_reconciled_to_train_group": sum(r["split"] == "train" for r in split_rows),
        "source_chunks_remain_quarantined": sum(r["split"] == "quarantine" for r in split_rows),
        "question_ids_from_quarantine40": len(q_records),
        "questions_split_reconciled_pending_label_gate": sum(r["new_split"] == "train" for r in q_records),
        "questions_remain_quarantined_external_dependency": sum(r["new_split"] == "quarantine" for r in q_records),
        "train_admitted": 0,
        "train_ready": False,
        "limitations": [
            "The split revision is a candidate group assignment only; it does not alter the pinned wave24 source admission or train.jsonl.",
            "Every reconciled question still needs current exact labels, negative review, controller integration and all final TRAIN gates.",
            "External legal-document references in two components are outside the current candidate inventory and remain quarantined until scope closure.",
            "No legal-currentness claim is made.",
        ],
    }

    inputs = {
        str((V6 / "manifest.json").relative_to(ROOT)): sha(V6 / "manifest.json"),
        str((V6 / "split-ledger.jsonl").relative_to(ROOT)): sha(V6 / "split-ledger.jsonl"),
        str(Q40.relative_to(ROOT)): sha(Q40),
        str(P1_MANIFEST.relative_to(ROOT)): sha(P1_MANIFEST),
        str((P1 / "component-registry.json").relative_to(ROOT)): sha(P1 / "component-registry.json"),
        str((P1 / "relation-evidence.jsonl").relative_to(ROOT)): sha(P1 / "relation-evidence.jsonl"),
        str((P1 / "unresolved.json").relative_to(ROOT)): sha(P1 / "unresolved.json"),
        str((WAVE / "manifest.json").relative_to(ROOT)): sha(WAVE / "manifest.json"),
        str((WAVE / "split-decisions.json").relative_to(ROOT)): sha(WAVE / "split-decisions.json"),
        str((WAVE / "train.jsonl").relative_to(ROOT)): sha(WAVE / "train.jsonl"),
        str(REBIND.relative_to(ROOT)): sha(REBIND),
    }
    inputs.update({str(Path(p["path"]).resolve()): p["sha256"] for p in gold_input_pins})

    (HERE / "component-decisions-v7.json").write_text(json.dumps(component_results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (HERE / "source-split-decisions-v7.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in split_rows), encoding="utf-8")
    (HERE / "question-dispositions-v7.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in q_records), encoding="utf-8")
    (HERE / "summary-v7.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    outputs = {p.name: sha(p) for p in HERE.iterdir() if p.is_file() and p.name != "manifest-v7.json"}
    (HERE / "manifest-v7.json").write_text(json.dumps({"inputs": inputs, "outputs": outputs}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
