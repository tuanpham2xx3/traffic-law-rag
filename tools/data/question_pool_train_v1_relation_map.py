from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Iterable

from tools.data.question_pool_train_v1_rebind import DEFAULT_CORPUS_ROOT, ROOT, sha256_bytes


RELATIONS_DIR = ROOT / "reports/reranker-source-correction-20261027/relations-v2"
FAST_LANE_DIR = ROOT / "reports/question-pool-train-v1-fast-lane"
V72_DIR = ROOT / "reports/question-pool-label-token-split-v72"
DEFAULT_OUTPUT = ROOT / "reports/question-pool-train-v1-relation-map-v2"


def _doc_alias(value: str) -> str:
    for suffix in ("-P1", "-P2"):
        if value.endswith(suffix):
            return value[:-len(suffix)]
    return value


def _is_family_token(value: str) -> bool:
    # Article families retain the historical prefix rule. Appendix families
    # use an explicit Roman or Arabic numeral and reject arbitrary suffixes.
    return value.startswith("dieu_") or re.fullmatch(
        r"phu_luc_(?:[0-9]+|[ivxlcdm]+)", value, flags=re.IGNORECASE
    ) is not None


def _family_from_chunk_id(chunk_id: str) -> tuple[str, str] | None:
    parts = chunk_id.split("::")
    if len(parts) < 2 or not _is_family_token(parts[1]):
        return None
    return _doc_alias(parts[0]), parts[1]


def _family_parts(family: str) -> tuple[str, str] | None:
    parts = family.split("::")
    if len(parts) != 2 or not _is_family_token(parts[1]):
        return None
    return _doc_alias(parts[0]), parts[1]


def build_relation_map(
    *,
    gold_rows: Iterable[dict],
    base_chunks: dict[str, dict],
    candidate_families: set[str],
    family_decisions: dict[str, dict],
    relation_edges: Iterable[dict],
    relation_chunk_ids: set[str] | None = None,
) -> dict:
    gold_rows = list(gold_rows)
    relation_edges = list(relation_edges)
    relation_chunk_ids = relation_chunk_ids or set()

    gold_mappings: list[dict] = []
    gold_families: set[str] = set()
    missing_base = 0
    family_mismatch = 0
    missing_family_mapping = 0
    missing_relation_chunk = 0
    for row in gold_rows:
        chunk_id = row.get("source_chunk_id")
        family = row.get("source_family_claim")
        base = base_chunks.get(chunk_id) if isinstance(chunk_id, str) else None
        chunk_parts = _family_from_chunk_id(chunk_id) if isinstance(chunk_id, str) else None
        claim_parts = _family_parts(family) if isinstance(family, str) else None
        status = "mapped"
        identity_valid = bool(base and chunk_parts and claim_parts and chunk_parts == claim_parts)
        if not base:
            missing_base += 1
            status = "source_chunk_missing_from_pinned_base"
        if chunk_id not in relation_chunk_ids:
            missing_relation_chunk += 1
        if not chunk_parts or not claim_parts or chunk_parts != claim_parts:
            family_mismatch += 1
            status = "source_family_chunk_mismatch"
        family_decision = family_decisions.get(family, {}) if isinstance(family, str) else {}
        relation_component = family_decision.get("component_id")
        if not identity_valid:
            missing_family_mapping += 1
        elif not family_decision or not relation_component:
            missing_family_mapping += 1
            status = "source_family_relation_component_missing"
        elif status == "mapped" and chunk_id not in relation_chunk_ids:
            status = "verified_family_fallback"
        if isinstance(family, str):
            gold_families.add(family)
        gold_mappings.append({
            "gold_id": row.get("id"),
            "source_chunk_id": chunk_id,
            "source_family_claim": family,
            "base_chunk_present": bool(base),
            "relation_chunk_decision_present": chunk_id in relation_chunk_ids,
            "relation_component_id": relation_component,
            "family_map_status": status,
        })

    candidate_missing = sorted(family for family in candidate_families
                               if not family_decisions.get(family, {}).get("component_id"))
    nodes = set(family_decisions)
    parent = {node: node for node in nodes}

    def find(node: str) -> str:
        parent.setdefault(node, node)
        if parent[node] != node:
            parent[node] = find(parent[node])
        return parent[node]

    def union(left: str, right: str) -> None:
        left_root, right_root = find(left), find(right)
        if left_root != right_root:
            low, high = sorted((left_root, right_root))
            parent[high] = low

    relation_component_owner: dict[str, str] = {}
    for family, decision in family_decisions.items():
        component_id = decision.get("component_id")
        if isinstance(component_id, str) and component_id:
            owner = relation_component_owner.setdefault(component_id, family)
            union(owner, family)
    for edge in relation_edges:
        left, right = edge.get("a"), edge.get("b")
        if isinstance(left, str) and isinstance(right, str):
            union(left, right)

    gold_roots = {find(family) for family in gold_families if family in parent}
    candidate_roots = {find(family) for family in candidate_families if family in parent}
    overlap_roots = candidate_roots & gold_roots
    overlap = sorted(
        min(family for family in nodes if find(family) == root)
        for root in overlap_roots
    )
    candidate_mappings = [{
        "canonical_family": family,
        "relation_component_id": family_decisions.get(family, {}).get("component_id"),
        "family_disposition": family_decisions.get(family, {}).get("status"),
        "train_admitted_by_relation_artifact": family_decisions.get(family, {}).get("train_admitted") is True,
    } for family in sorted(candidate_families)]
    summary = {
        "schema": "question-pool-train-v1-relation-map-summary-v1",
        "gold_reference_count": len(gold_rows),
        "gold_unique_chunk_count": len({row.get("source_chunk_id") for row in gold_rows}),
        "gold_unique_family_count": len(gold_families),
        "gold_chunk_missing_from_relation_chunk_index_count": len({
            row.get("source_chunk_id") for row in gold_rows
            if row.get("source_chunk_id") not in relation_chunk_ids
        }),
        "gold_chunk_missing_from_base_count": missing_base,
        "gold_chunk_family_mismatch_count": family_mismatch,
        "gold_chunk_missing_family_mapping_count": missing_family_mapping,
        "gold_family_fallback_reference_count": sum(
            row["family_map_status"] == "verified_family_fallback" for row in gold_mappings
        ),
        "candidate_family_count": len(candidate_families),
        "candidate_family_missing_relation_mapping_count": len(candidate_missing),
        "candidate_family_missing_relation_mapping": candidate_missing,
        "candidate_gold_component_overlap_count": len(overlap),
        "candidate_gold_component_overlap": overlap,
        "relation_edge_count": len(relation_edges),
        "relation_method_limit": "Exact normalized-text and lexical near-duplicate links only; not a complete legal amendment/semantic relation closure.",
        "relation_artifact_gate": "PASS_CONSERVATIVE_RELATIONS_FOR_REJUDGE",
        "relation_artifact_train_admitted": 0,
        "admission_gate": "NOT_AN_ADMISSION_GATE",
        "train_admitted": 0,
        "mapping_gate": "PASS_FAMILY_MAP_ONLY" if not (
            missing_base or family_mismatch or missing_family_mapping or candidate_missing or overlap
        ) else "STOP_NOT_MET_FAMILY_MAP",
        "provider_calls": 0,
        "reviewer": "Codex",
    }
    return {"summary": summary, "gold_mappings": gold_mappings, "candidate_mappings": candidate_mappings}


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def verify_output(output: Path, root: Path) -> dict:
    output, root = output.resolve(), root.resolve()
    names = ["gold-family-mappings.json", "candidate-family-mappings.json", "summary.json", "manifest.json"]
    missing = [name for name in names if not (output / name).is_file()]
    if missing:
        return {"gate": "FAIL_RELATION_MAP_VERIFY", "errors": [f"required_output_missing:{name}" for name in missing]}
    manifest = _read_json(output / "manifest.json")
    summary = _read_json(output / "summary.json")
    errors: list[str] = []
    for name in names[:-1]:
        if manifest.get("outputs", {}).get(name) != sha256_bytes((output / name).read_bytes()):
            errors.append(f"output_hash_mismatch:{name}")
    for recorded_path, expected in manifest.get("inputs", {}).items():
        path = Path(recorded_path)
        if not path.is_absolute():
            path = root / path
        if not path.is_file():
            errors.append(f"pinned_input_missing:{recorded_path}")
        elif sha256_bytes(path.read_bytes()) != expected:
            errors.append(f"pinned_input_hash_mismatch:{recorded_path}")
    if manifest.get("train_admitted") != 0 or summary.get("train_admitted") != 0:
        errors.append("relation_map_must_not_admit_train")
    if manifest.get("admission_gate") != "NOT_AN_ADMISSION_GATE" or summary.get("admission_gate") != "NOT_AN_ADMISSION_GATE":
        errors.append("relation_map_cannot_claim_admission_gate")
    if manifest.get("gate") != summary.get("mapping_gate"):
        errors.append("manifest_summary_gate_mismatch")
    return {
        "gate": "PASS_RELATION_MAP_VERIFY" if not errors else "FAIL_RELATION_MAP_VERIFY",
        "errors": errors,
        "gold_reference_count": summary.get("gold_reference_count"),
        "gold_unique_chunk_count": summary.get("gold_unique_chunk_count"),
        "candidate_family_count": summary.get("candidate_family_count"),
        "mapping_gate": summary.get("mapping_gate"),
        "admission_gate": summary.get("admission_gate"),
        "train_admitted": summary.get("train_admitted"),
    }


def _assert_pin(mapping: dict, path: Path, hashes: tuple[str, ...] = ()) -> None:
    digest = sha256_bytes(path.read_bytes())
    candidates = [path.name, path.as_posix(), path.as_posix().replace("/", "\\"), str(path.resolve())]
    try:
        relative = path.resolve().relative_to(ROOT.resolve())
        candidates.extend([relative.as_posix(), str(relative), str(relative).replace("/", "\\")])
    except ValueError:
        pass
    candidates.extend(hashes)
    if not any(mapping.get(key) == digest for key in candidates):
        raise ValueError(f"pinned_hash_missing_or_mismatch:{path}")


def run(root: Path, corpus_root: Path, output: Path) -> dict:
    root, corpus_root, output = root.resolve(), corpus_root.resolve(), output.resolve()
    if output.exists():
        raise FileExistsError(output)
    relation_manifest_path = RELATIONS_DIR / "manifest.json"
    relation_manifest = _read_json(relation_manifest_path)
    relation_outputs = relation_manifest.get("outputs", {})
    family_path = RELATIONS_DIR / "family-decisions.json"
    edges_path = RELATIONS_DIR / "relation-edges.json"
    relation_summary_path = RELATIONS_DIR / "summary.json"
    for path in (family_path, edges_path, relation_summary_path):
        _assert_pin(relation_outputs, path)

    fast_manifest_path = FAST_LANE_DIR / "manifest-v1.json"
    fast_manifest = _read_json(fast_manifest_path)
    controller_path = FAST_LANE_DIR / "controller-v1.jsonl"
    _assert_pin(fast_manifest.get("outputs", {}), controller_path)
    controller = _read_jsonl(controller_path)
    candidate_families = {row.get("canonical_family") for row in controller if row.get("canonical_family")}

    v72_manifest_path = V72_DIR / "manifest-v72.json"
    v72_manifest = _read_json(v72_manifest_path)
    decisions_path = V72_DIR / "combined-decisions-v72.jsonl"
    registry_path = root / "reports/question-pool-reconciliation-v2/registry.jsonl"
    _assert_pin(v72_manifest.get("outputs", {}), decisions_path)
    _assert_pin(v72_manifest.get("inputs", {}), registry_path)
    registry = _read_jsonl(registry_path)
    decisions = _read_jsonl(decisions_path)
    registry_by_id = {row.get("id"): row for row in registry}
    gold_rows = [
        registry_by_id[row.get("id")]
        for row in decisions
        if row.get("decision") == "gold_reserved" and row.get("id") in registry_by_id
    ]

    base_path = corpus_root / "data/laws/workspace_v2/build/base/corpus_v1_chunks.jsonl"
    wanted = {row.get("source_chunk_id") for row in gold_rows}
    base_chunks: dict[str, dict] = {}
    with base_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            item = json.loads(line)
            chunk_id = item.get("chunk_id")
            if chunk_id in wanted:
                base_chunks[chunk_id] = item
    family_decisions = _read_json(family_path)
    edges = _read_json(edges_path)
    relation_chunks_path = RELATIONS_DIR / "chunk-decisions.json"
    _assert_pin(relation_outputs, relation_chunks_path)
    relation_chunk_rows = _read_json(relation_chunks_path)
    result = build_relation_map(
        gold_rows=gold_rows,
        base_chunks=base_chunks,
        candidate_families=candidate_families,
        family_decisions=family_decisions,
        relation_edges=edges,
        relation_chunk_ids={row.get("chunk_id") for row in relation_chunk_rows},
    )
    result["summary"]["relation_artifact_gate"] = relation_manifest.get("gate")

    output.mkdir(parents=True, exist_ok=False)
    paths = {
        "gold-family-mappings.json": result["gold_mappings"],
        "candidate-family-mappings.json": result["candidate_mappings"],
        "summary.json": result["summary"],
    }
    for name, payload in paths.items():
        (output / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    input_paths = [relation_manifest_path, family_path, edges_path, relation_summary_path,
                   FAST_LANE_DIR / "manifest-v1.json", controller_path,
                   v72_manifest_path, decisions_path, registry_path, base_path,
                   relation_chunks_path, Path(__file__)]
    inputs = {}
    for path in input_paths:
        try:
            key = path.resolve().relative_to(root).as_posix()
        except ValueError:
            key = str(path.resolve())
        inputs[key] = sha256_bytes(path.read_bytes())
    manifest = {
        "schema": "question-pool-train-v1-relation-map-manifest-v1",
        "gate": result["summary"]["mapping_gate"],
        "admission_gate": "NOT_AN_ADMISSION_GATE",
        "train_admitted": 0,
        "provider_calls": 0,
        "reviewer": "Codex",
        "inputs": inputs,
        "outputs": {name: sha256_bytes((output / name).read_bytes()) for name in paths},
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"output": str(output), "summary": result["summary"], "manifest": manifest}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--corpus-root", type=Path, default=DEFAULT_CORPUS_ROOT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = verify_output(args.output, args.root) if args.verify else run(args.root, args.corpus_root, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    passed = result.get("gate") == "PASS_RELATION_MAP_VERIFY" if args.verify else result["summary"]["mapping_gate"] == "PASS_FAMILY_MAP_ONLY"
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
