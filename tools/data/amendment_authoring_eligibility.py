"""Audit expansion families eligible for TRAIN authoring without admitting them."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def base_doc(doc_id: str) -> str:
    return re.sub(r"-PART\d+$", "", doc_id, flags=re.IGNORECASE)


def audit_eligibility(
    new_split: list[dict[str, Any]],
    old_split: list[dict[str, Any]],
    relation_edges: list[dict[str, Any]],
    source_docs: set[str],
) -> dict[str, Any]:
    issues: list[str] = []
    if any(row.get("split") == "train" or row.get("train_admitted") is True for row in new_split):
        issues.append("expansion_input_already_admitted")
    protected_splits = {"gold_blocked", "validation", "test", "heldout"}
    protected_families = {
        row.get("canonical_family") for row in old_split
        if row.get("canonical_family") and row.get("split") in protected_splits
    }
    new_families = sorted({row.get("canonical_family") for row in new_split if row.get("canonical_family")})

    parent: dict[str, str] = {}

    def find(value: str) -> str:
        parent.setdefault(value, value)
        while parent[value] != value:
            parent[value] = parent[parent[value]]
            value = parent[value]
        return value

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    blocked_relation_docs: set[str] = set()
    considered_edges = []
    for edge in relation_edges:
        source = base_doc(str(edge.get("source_doc") or ""))
        target = base_doc(str(edge.get("target_doc") or ""))
        if not source or not target or not ({source, target} & source_docs):
            continue
        union(source, target)
        considered_edges.append(edge.get("edge_id"))
        if edge.get("disposition") != "admitted" or edge.get("admitted") is not True:
            blocked_relation_docs.update((source, target))

    component_members: dict[str, set[str]] = {}
    for doc in parent:
        component_members.setdefault(find(doc), set()).add(doc)
    protected_docs = {family.split("::", 1)[0] for family in protected_families}
    protected_components = {
        root for root, members in component_members.items() if members & protected_docs
    }

    eligible = []
    blocked = []
    for family in new_families:
        doc = base_doc(family.split("::", 1)[0])
        component_root = find(doc) if doc in parent else None
        record = {
            "canonical_family": family,
            "doc_id": doc,
            "relation_component": component_root,
            "train_admitted": False,
        }
        if family in protected_families:
            record.update(disposition="blocked_gold_or_heldout", reason="family_present_in_protected_registry")
            blocked.append(record)
        elif component_root in protected_components:
            record.update(disposition="blocked_relation_to_protected_component", reason="relation_component_contains_protected_family")
            blocked.append(record)
        elif doc in blocked_relation_docs:
            record.update(disposition="blocked_unclosed_amendment_relation", reason="relation_edge_not_admitted")
            blocked.append(record)
        else:
            record.update(
                disposition="eligible_for_authoring_review",
                reason="no_protected_family_overlap_and_no_unclosed_relation_edge",
                current_split="quarantine",
            )
            eligible.append(record)
    return {
        "gate": "PASS_AUTHORING_ELIGIBILITY_AUDIT" if not issues else "STOP_NOT_MET_AUTHORING_ELIGIBILITY",
        "passed": not issues,
        "train_admitted": False,
        "new_family_count": len(new_families),
        "protected_registry_family_count": len(protected_families),
        "direct_protected_overlap": sum(family in protected_families for family in new_families),
        "relation_edges_considered": len(considered_edges),
        "relation_components": [sorted(members) for members in sorted(component_members.values(), key=lambda x: sorted(x))],
        "eligible_family_count": len(eligible),
        "blocked_family_count": len(blocked),
        "eligible": eligible,
        "blocked": blocked,
        "issues": issues,
        "policy": "Eligibility permits authoring only; all families remain quarantine until labels, pair384, split and review gates pass.",
    }


def run(new_split: Path, old_split: Path, relations: Path, source_manifest: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(str(output))
    sources = json.loads(source_manifest.read_text(encoding="utf-8"))["sources"]
    source_docs = {base_doc(row["doc_id"]) for row in sources}
    result = audit_eligibility(
        json.loads(new_split.read_text(encoding="utf-8")),
        json.loads(old_split.read_text(encoding="utf-8")),
        json.loads(relations.read_text(encoding="utf-8")),
        source_docs,
    )
    output.mkdir(parents=True, exist_ok=False)
    for name, rows in (("eligible-authoring-families.jsonl", result["eligible"]), ("blocked-families.jsonl", result["blocked"])):
        (output / name).write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    summary = {key: value for key, value in result.items() if key not in {"eligible", "blocked"}}
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    inputs = [new_split, old_split, relations, source_manifest]
    outputs = [output / "eligible-authoring-families.jsonl", output / "blocked-families.jsonl", output / "summary.json"]
    (output / "manifest.json").write_text(json.dumps({
        "inputs": {str(path): digest(path) for path in inputs},
        "outputs": {path.name: digest(path) for path in outputs},
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--new-split", type=Path, required=True)
    parser.add_argument("--old-split", type=Path, required=True)
    parser.add_argument("--relations", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.new_split, args.old_split, args.relations, args.source_manifest, args.output), ensure_ascii=False))


if __name__ == "__main__":
    main()
