"""Read-only verifier for the single authoritative question controller."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from tools.data.question_controller_v2_contract import verify_question_row
from tools.data.question_controller_v2_registry import verify_registry


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _canonical_hash(row: dict[str, Any]) -> str:
    raw = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def verify_current_controller(root: Path) -> dict[str, Any]:
    """Verify pointer, declared lifecycle rows, admitted rows and pair export."""
    root = root.resolve()
    pointer_path = root / "reports/question-pool-controller-v2/current-controller.json"
    issues: list[str] = []
    if not pointer_path.is_file():
        return {"verified": False, "issues": ["current_controller_pointer_missing"]}
    pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
    path_fields = {
        "controller": ("controller_path", "controller_sha256"),
        "train_dataset": ("train_dataset_path", "train_dataset_sha256"),
        "train_pairs": ("train_pairs_path", "train_pairs_sha256"),
        "summary": ("summary_path", "summary_sha256"),
        "registry": ("registry_path", "registry_sha256"),
    }
    paths: dict[str, Path] = {}
    pointer_hash_ok: dict[str, bool] = {}
    for label, (path_key, hash_key) in path_fields.items():
        rel = pointer.get(path_key)
        if not isinstance(rel, str) or Path(rel).is_absolute():
            issues.append(f"pointer_path_invalid:{label}")
            continue
        path = root / Path(rel)
        paths[label] = path
        pointer_hash_ok[label] = path.is_file() and _sha(path) == pointer.get(hash_key)
        if not pointer_hash_ok[label]:
            issues.append(f"pointer_hash_mismatch:{label}")

    registry_check: dict[str, Any] = {"verified": False, "issues": ["registry_unavailable"]}
    if "registry" in paths and paths["registry"].is_file():
        registry_check = verify_registry(paths["registry"], root=root)
        if not registry_check["verified"] or registry_check["current_controller_count"] != 1:
            issues.append("authoritative_registry_invalid")
        registry = json.loads(paths["registry"].read_text(encoding="utf-8"))
        current = [row for row in registry.get("entries", [])
                   if row.get("role") == "controller" and row.get("status") == "CURRENT"]
        if len(current) != 1 or current[0].get("artifact_path") != pointer.get("controller_path"):
            issues.append("registry_pointer_controller_mismatch")

    manifest_path = paths.get("registry", Path()).parent / "manifest.json"
    if not manifest_path.is_file():
        issues.append("current_manifest_missing")
    else:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        outputs = manifest.get("outputs", {})
        for rel, expected in outputs.items():
            out = root / Path(rel)
            if not out.is_file() or _sha(out) != expected:
                issues.append(f"manifest_output_hash_mismatch:{rel}")

    counts: dict[str, Any] = {}
    if "controller" in paths and paths["controller"].is_file() and pointer_hash_ok.get("controller"):
        rows = _jsonl(paths["controller"])
        declared_count = (pointer.get("counts") or {}).get("question_count")
        if type(declared_count) is not int or len(rows) != declared_count or len({row.get("id") for row in rows}) != declared_count:
            issues.append("controller_question_count_or_unique_ids_mismatch")
        for row in rows:
            row_issues = verify_question_row(row)
            if row_issues:
                issues.append(f"controller_row_invalid:{row.get('id')}:{','.join(row_issues)}")
        admitted = [row for row in rows if row.get("train_admitted") is True]
        blocked = [row for row in rows if row.get("disposition") == "BLOCKED"]
        if ("train_dataset" in paths and paths["train_dataset"].is_file()
                and pointer_hash_ok.get("train_dataset")):
            train_rows = _jsonl(paths["train_dataset"])
            if [_canonical_hash(row) for row in train_rows] != [_canonical_hash(row) for row in admitted]:
                issues.append("train_question_rows_do_not_match_controller")
        else:
            train_rows = []
        if ("train_pairs" in paths and paths["train_pairs"].is_file()
                and pointer_hash_ok.get("train_pairs")):
            pairs = _jsonl(paths["train_pairs"])
        else:
            pairs = []
        provenance_path = paths.get("train_pairs", Path()).with_name("train-pair-provenance.jsonl")
        provenance = _jsonl(provenance_path) if provenance_path.is_file() else []
        expected_pairs = []
        for row in admitted:
            facts = row.get("required_facts") or []
            for candidate in row.get("candidates", []):
                label_name = candidate.get("label")
                if label_name == "partial":
                    indices = candidate.get("supported_fact_indexes")
                    if (candidate.get("verified") is not True or candidate.get("uncertain") is not False
                            or candidate.get("fact_revision_sha256") != row.get("fact_revision_sha256")
                            or not isinstance(indices, list) or not indices
                            or any(type(index) is not int or index < 0 or index >= len(facts) for index in indices)
                            or len(set(indices)) != len(indices) or len(indices) >= len(facts)
                            or not isinstance(candidate.get("reason"), str) or not candidate["reason"].strip()):
                        issues.append(f"admitted_partial_candidate_invalid:{row.get('id')}")
                    continue
                if label_name not in {"positive", "negative"}:
                    issues.append(f"admitted_candidate_label_invalid:{row.get('id')}")
                    continue
                expected_pairs.append({
                    "query_id": row["id"], "query": row["query"],
                    "passage": candidate["passage"],
                    "label": 1.0 if label_name == "positive" else 0.0,
                })
        if [_canonical_hash(x) for x in pairs] != [_canonical_hash(x) for x in expected_pairs]:
            issues.append("train_pairs_do_not_match_admitted_candidates")
        if len(provenance) != len(pairs):
            issues.append("train_pair_provenance_count_mismatch")
        elif any(item.get("train_pair_sha256") != _canonical_hash(pair)
                 for item, pair in zip(provenance, pairs, strict=True)):
            issues.append("train_pair_provenance_hash_mismatch")
        counts = {"question_count": len(rows), "source_valid": sum(r.get("source_valid") is True for r in rows),
                  "gate_valid": sum(r.get("gate_valid") is True for r in rows),
                  "train_admitted": len(admitted), "blocked": len(blocked),
                  "train_question_rows": len(train_rows), "train_pairs": len(pairs),
                  "positive_pairs": sum(pair.get("label") == 1.0 for pair in pairs),
                  "negative_pairs": sum(pair.get("label") == 0.0 for pair in pairs)}
        if pointer.get("counts") != {k: counts[k] for k in
                                     ("question_count", "source_valid", "gate_valid", "train_admitted", "blocked")}:
            issues.append("pointer_lifecycle_counts_mismatch")
    return {"verified": not issues, "issues": sorted(set(issues)),
            "counts": counts, "registry": registry_check}
