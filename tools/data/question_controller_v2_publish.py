"""Publish one hash-pinned current controller and its admitted training rows."""
from __future__ import annotations

import copy
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from tools.data.question_controller_v2_contract import summarize_terminal_rows, verify_question_row
from tools.data.question_controller_v2_registry import build_registry, verify_registry

TOKENIZER_SHA256 = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"

ROWS_NAME = "questions.lifecycle-prepublication.jsonl"
SUMMARY_NAME = "summary.json"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _jsonl_bytes(rows: list[dict[str, Any]]) -> bytes:
    return "".join(json.dumps(row, ensure_ascii=False, sort_keys=True,
                              separators=(",", ":")) + "\n" for row in rows).encode("utf-8")


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _canonical_hash(row: dict[str, Any]) -> str:
    return _sha(json.dumps(row, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":")).encode("utf-8"))


def _pair_tokens(candidate: dict[str, Any]) -> int:
    audit = candidate.get("merge_runtime_pair384") or candidate.get("runtime_pair384") or {}
    tokens = audit.get("tokens")
    if (audit.get("max_length") != 384 or audit.get("tokenizer_sha256") != TOKENIZER_SHA256
            or not isinstance(tokens, int) or isinstance(tokens, bool) or not 1 <= tokens <= 384
            or audit.get("entire_passage_visible") is not True):
        raise ValueError("train_pair_runtime_audit_invalid")
    return tokens


def _build_train_pairs(train_rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    pairs: list[dict[str, Any]] = []
    provenance: list[dict[str, Any]] = []
    for row in train_rows:
        facts = row.get("required_facts") or []
        candidates = row.get("candidates") or []
        positives = [candidate for candidate in candidates if candidate.get("label") == "positive"]
        negatives = [candidate for candidate in candidates if candidate.get("label") == "negative"]
        partials = [candidate for candidate in candidates if candidate.get("label") == "partial"]
        if (len(positives) != 1 or len(negatives) < 2
                or len(positives) + len(negatives) + len(partials) != len(candidates)):
            raise ValueError(f"train_candidate_label_counts_invalid:{row.get('id')}")
        positive = positives[0]
        if (positive.get("verified") is not True
                or set(positive.get("supported_fact_indexes") or []) != set(range(len(facts)))
                or positive.get("fact_revision_sha256") != row.get("fact_revision_sha256")):
            raise ValueError(f"train_positive_contract_invalid:{row.get('id')}")
        for fact in facts:
            quote = fact.get("quote") if isinstance(fact, dict) else None
            if not isinstance(quote, str) or quote not in positive.get("passage", ""):
                raise ValueError(f"train_positive_quote_missing:{row.get('id')}")
        negative_content: set[str] = set()
        for candidate in negatives:
            passage = candidate.get("passage")
            if (candidate.get("verified") is not True
                    or candidate.get("supported_fact_indexes") != []
                    or candidate.get("fact_revision_sha256") != row.get("fact_revision_sha256")
                    or not isinstance(candidate.get("reason"), str)
                    or not candidate["reason"].strip()
                    or not isinstance(passage, str) or not passage.strip()):
                raise ValueError(f"train_negative_contract_invalid:{row.get('id')}")
            normalized = " ".join(unicodedata.normalize("NFC", passage).casefold().split())
            negative_content.add(normalized)
        for candidate in partials:
            indices = candidate.get("supported_fact_indexes")
            if (candidate.get("verified") is not True or candidate.get("uncertain") is not False
                    or candidate.get("fact_revision_sha256") != row.get("fact_revision_sha256")
                    or not isinstance(indices, list) or not indices
                    or any(type(index) is not int or index < 0 or index >= len(facts) for index in indices)
                    or len(set(indices)) != len(indices) or len(indices) >= len(facts)
                    or not isinstance(candidate.get("reason"), str) or not candidate["reason"].strip()
                    or not isinstance(candidate.get("passage"), str) or not candidate["passage"].strip()):
                raise ValueError(f"train_partial_candidate_contract_invalid:{row.get('id')}")
        if len(negative_content) < 2:
            raise ValueError(f"train_negative_content_not_distinct:{row.get('id')}")

        for candidate in [positive, *negatives]:
            tokens = _pair_tokens(candidate)
            label = 1.0 if candidate["label"] == "positive" else 0.0
            pair = {"query_id": row["id"], "query": row["query"],
                    "passage": candidate["passage"], "label": label}
            pairs.append(pair)
            provenance.append({
                "query_id": row["id"], "fact_revision_sha256": row["fact_revision_sha256"],
                "candidate_label": candidate["label"], "candidate_hash": _canonical_hash(candidate),
                "chunk_id": candidate.get("chunk_id"),
                "canonical_family": candidate.get("canonical_family"),
                "source_group_id": candidate.get("source_group_id"),
                "page_start": candidate.get("page_start"), "page_end": candidate.get("page_end"),
                "split_witness_sha256": (candidate.get("source_admission_witness_sha256")
                                          or (candidate.get("split_witness") or {}).get("witness_sha256")),
                "pair_tokens": tokens, "max_length": 384,
                "pair_mode": "query_passage", "tokenizer_sha256": TOKENIZER_SHA256,
                "train_pair_sha256": _canonical_hash(pair),
                "reviewer": row.get("reviewer"),
            })
    return pairs, provenance


def _verify_parent_manifest(revision_dir: Path) -> list[dict[str, Any]]:
    manifest_path = revision_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    outputs = manifest.get("outputs")
    if not isinstance(outputs, dict) or ROWS_NAME not in outputs or SUMMARY_NAME not in outputs:
        raise ValueError("prepublication_manifest_outputs_missing")
    for name, expected in outputs.items():
        path = revision_dir / name
        if not path.is_file() or _sha(path.read_bytes()) != expected:
            raise ValueError(f"input_manifest_hash_mismatch:{name}")
    rows = _read_jsonl(revision_dir / ROWS_NAME)
    expected_count = manifest.get("question_count")
    if type(expected_count) is not int or expected_count < 1:
        summary = json.loads((revision_dir / SUMMARY_NAME).read_text(encoding="utf-8"))
        expected_count = summary.get("question_count")
    if (type(expected_count) is not int or expected_count < 1 or len(rows) != expected_count
            or len({row.get("id") for row in rows}) != expected_count):
        raise ValueError("prepublication_question_count_or_unique_ids_invalid")
    issues = {row.get("id"): verify_question_row(row) for row in rows}
    if any(issues.values()):
        raise ValueError(f"prepublication_lifecycle_invalid:{issues}")
    return rows


def publish_current_controller(revision_dir: Path, registry: dict[str, Any], *,
                               revision: str = "current-merged100-r1") -> dict[str, Any]:
    """Publish one immutable controller revision and move its predecessor to history."""
    if not re.fullmatch(r"current-merged[1-9][0-9]*-r[1-9][0-9]*", revision):
        raise ValueError("controller_revision_invalid")
    revision_number = int(revision.rsplit("-", 1)[-1][1:])
    entries = registry.get("entries")
    if not isinstance(entries, list):
        raise ValueError("artifact_registry_entries_invalid")
    actual_current = sum(row.get("role") == "controller" and row.get("status") == "CURRENT"
                         for row in entries if isinstance(row, dict))
    declared_count = registry.get("current_controller_count")
    if revision_number == 1:
        if actual_current or declared_count != 0:
            raise ValueError("current_controller_already_exists")
    elif actual_current != 1 or declared_count != 1:
        raise ValueError("previous_current_controller_missing_or_ambiguous")

    rows = _verify_parent_manifest(revision_dir)
    published: list[dict[str, Any]] = []
    for source in rows:
        row = copy.deepcopy(source)
        if row.get("assessment_status") == "pilot_quality_gates_verified":
            if row.get("gate_valid") is not True or row.get("source_valid") is not True:
                raise ValueError(f"pilot_row_not_gate_valid:{row.get('id')}")
            if row.get("blockers") != ["awaiting_controller_publication"]:
                raise ValueError(f"pilot_blockers_changed:{row.get('id')}")
            row["gate_results"]["controller_admission"] = True
            row["train_admitted"] = True
            row["disposition"] = "TRAIN_ADMITTED"
            row["blockers"] = []
            row["controller_admission_basis"] = "published_current_controller_after_all_pilot_quality_gates"
        elif row.get("assessment_status") == "carried_forward_current_controller":
            if (row.get("train_admitted") is not True or row.get("disposition") != "TRAIN_ADMITTED"
                    or row.get("blockers") != []
                    or any(row.get("gate_results", {}).get(name) is not True for name in (
                        "source", "unit", "labels", "pair384", "split_witness", "protected_scope",
                        "controller_admission"))):
                raise ValueError(f"carried_forward_row_not_previously_admitted:{row.get('id')}")
            row["gate_results"]["controller_admission"] = True
            row["train_admitted"] = True
            row["disposition"] = "TRAIN_ADMITTED"
            row["blockers"] = []
            row["controller_admission_basis"] = "carried_forward_from_verified_predecessor_controller"
        else:
            row["gate_results"]["controller_admission"] = False
            row["train_admitted"] = False
            row["disposition"] = "BLOCKED"
        issues = verify_question_row(row)
        if issues:
            raise ValueError(f"published_lifecycle_invalid:{row.get('id')}:{','.join(issues)}")
        published.append(row)

    train_rows = [row for row in published if row["train_admitted"] is True]
    if not train_rows:
        raise ValueError("no_gate_valid_train_rows_to_publish")
    train_pairs, pair_provenance = _build_train_pairs(train_rows)
    reviewed_count = sum(row.get("assessment_status") == "pilot_quality_gates_verified"
                         for row in published)
    carried_forward_count = sum(row.get("assessment_status") == "carried_forward_current_controller"
                                and row.get("train_admitted") is True for row in published)
    reviewed_blocked_count = sum(row.get("assessment_status") == "source_reviewed_blocked"
                                 for row in published)
    unreviewed_count = len(published) - reviewed_count - reviewed_blocked_count - carried_forward_count
    summary = {
        "schema": "question-controller-current-summary-v1",
        "revision": revision,
        "question_count": len(published),
        **summarize_terminal_rows(published),
        "current_controller_published": True,
        "source_reviewed_blocked_count": reviewed_blocked_count,
        "carried_forward_count": carried_forward_count,
        "unreviewed_blocked_count": unreviewed_count,
        "provider_calls": 0,
        "gold_test_text_opened": False,
        "limitations": [
            f"{reviewed_count} rows were newly revalidated and admitted in this controller revision.",
            f"{carried_forward_count} rows were carried forward from the verified predecessor controller.",
            f"{reviewed_blocked_count} reviewed rows remain blocked by explicit source/unit/evidence gates.",
            f"{unreviewed_count} rows remain blocked as not revalidated in this controller revision.",
            "Source checks cover cited PDF page spans only and do not certify whole-document approval or current legal validity.",
        ],
    }

    repo_root = revision_dir.resolve().parents[2]
    output_dir = revision_dir / f"current-r{revision_number}"
    output_dir.mkdir(parents=True, exist_ok=True)
    rows_path = output_dir / "questions.lifecycle.jsonl"
    train_path = output_dir / "train-admitted.jsonl"
    pairs_path = output_dir / "train-pairs.jsonl"
    pair_provenance_path = output_dir / "train-pair-provenance.jsonl"
    summary_path = output_dir / "summary.json"
    receipt_path = output_dir / "receipt.md"
    rows_path.write_bytes(_jsonl_bytes(published))
    train_path.write_bytes(_jsonl_bytes(train_rows))
    pairs_path.write_bytes(_jsonl_bytes(train_pairs))
    pair_provenance_path.write_bytes(_jsonl_bytes(pair_provenance))
    summary_path.write_bytes(_json_bytes(summary))
    receipt = [
        f"# Current question controller receipt — {revision}",
        "",
        "## Result",
        "",
        f"{summary['train_admitted']} questions are admitted to the current TRAIN dataset. The current controller has {summary['question_count']} lifecycle rows; {reviewed_blocked_count} reviewed rows are blocked by gates and {unreviewed_count} are not revalidated in this revision.",
        "",
        f"- Questions: {summary['question_count']}; source-valid: {summary['source_valid']}; gate-valid: {summary['gate_valid']}; TRAIN-admitted: {summary['train_admitted']}; blocked: {summary['blocked']}.",
        f"- Training pairs: {len(train_pairs)} (positive: {sum(row['label'] == 1.0 for row in train_pairs)}, negative: {sum(row['label'] == 0.0 for row in train_pairs)}); maximum encoded pair: {max(item['pair_tokens'] for item in pair_provenance)}/384 tokens.",
        f"- Admitted question IDs: {', '.join(row['id'] for row in train_rows)}.",
        "- Provider calls: 0; Gold/test question text opened: no.",
        "",
        "## Limits",
        "",
        "This admits data to the reranker training dataset; it does not train or promote a model. Source review covered the cited PDF page spans only, not whole-document OCR approval or current legal validity. Blocked questions are not in the training export.",
        "",
        "See `current-controller.json`, the controller manifest, and `train-pair-provenance.jsonl` for hashes and source lineage.",
    ]
    receipt_path.write_text("\n".join(receipt) + "\n", encoding="utf-8", newline="\n")

    relative = lambda path: path.resolve().relative_to(repo_root).as_posix()
    registry_entries_new = copy.deepcopy(entries)
    for entry in registry_entries_new:
        if entry.get("role") == "controller" and entry.get("status") == "CURRENT":
            entry["status"] = "HISTORICAL"
            entry["reason"] = f"Superseded by {revision}; original artifact bytes remain immutable."
    registry_entries_new += [
        {"artifact_path": relative(rows_path), "role": "controller", "status": "CURRENT",
         "reason": f"The only current {len(published)}-row lifecycle controller; only admitted rows pass all gates."},
        {"artifact_path": relative(train_path), "role": "training_dataset", "status": "DERIVATIVE",
         "reason": "Question-level rows admitted by the current controller."},
        {"artifact_path": relative(pairs_path), "role": "training_pair_dataset", "status": "DERIVATIVE",
         "reason": "query_id/query/passage/label pairs exported for the existing cross-encoder training contract."},
        {"artifact_path": relative(pair_provenance_path), "role": "training_pair_provenance", "status": "DERIVATIVE",
         "reason": "Hash-pinned source and pair-length lineage for each train pair."},
        {"artifact_path": relative(summary_path), "role": "controller_summary", "status": "DERIVATIVE",
         "reason": "Lifecycle counts computed from the current controller rows."},
        {"artifact_path": relative(receipt_path), "role": "controller_receipt", "status": "DERIVATIVE",
         "reason": "Human-readable summary of current admission scope and limits."},
    ]
    current_registry = build_registry(registry_entries_new, root=repo_root)
    if current_registry["current_controller_count"] != 1:
        raise ValueError("current_controller_registry_count_not_one")
    registry_dir = revision_dir.parent / f"artifact-registry-current-r{revision_number}"
    registry_dir.mkdir(parents=True, exist_ok=True)
    registry_path = registry_dir / "registry.json"
    registry_path.write_bytes(_json_bytes(current_registry))
    verified = verify_registry(registry_path, root=repo_root)
    if not verified["verified"] or verified["current_controller_count"] != 1:
        raise ValueError(f"current_registry_verification_failed:{verified}")

    pointer = {
        "schema": "question-controller-current-pointer-v1",
        "revision": revision,
        "controller_path": relative(rows_path),
        "controller_sha256": _sha(rows_path.read_bytes()),
        "train_dataset_path": relative(train_path),
        "train_dataset_sha256": _sha(train_path.read_bytes()),
        "train_pairs_path": relative(pairs_path),
        "train_pairs_sha256": _sha(pairs_path.read_bytes()),
        "summary_path": relative(summary_path),
        "summary_sha256": _sha(summary_path.read_bytes()),
        "registry_path": relative(registry_path),
        "registry_sha256": _sha(registry_path.read_bytes()),
        "counts": {key: summary[key] for key in
                   ("question_count", "source_valid", "gate_valid", "train_admitted", "blocked")},
        "provider_calls": 0,
        "gold_test_text_opened": False,
    }
    pointer_path = revision_dir.parent / "current-controller.json"
    pointer_path.write_bytes(_json_bytes(pointer))
    manifest = {
        "schema": "question-controller-current-manifest-v1",
        "revision": revision,
        "input_manifest_sha256": _sha((revision_dir / "manifest.json").read_bytes()),
        "outputs": {
            relative(rows_path): _sha(rows_path.read_bytes()),
            relative(train_path): _sha(train_path.read_bytes()),
            relative(pairs_path): _sha(pairs_path.read_bytes()),
            relative(pair_provenance_path): _sha(pair_provenance_path.read_bytes()),
            relative(summary_path): _sha(summary_path.read_bytes()),
            relative(receipt_path): _sha(receipt_path.read_bytes()),
            relative(registry_path): _sha(registry_path.read_bytes()),
            relative(pointer_path): _sha(pointer_path.read_bytes()),
        },
        "provider_calls": 0,
        "gold_test_text_opened": False,
    }
    manifest_path = registry_dir / "manifest.json"
    manifest_path.write_bytes(_json_bytes(manifest))
    return {"rows": published, "train_rows": train_rows, "summary": summary,
            "train_pairs": train_pairs, "pair_provenance": pair_provenance,
            "pointer": pointer, "registry": current_registry, "verified": verified,
            "manifest": manifest}
