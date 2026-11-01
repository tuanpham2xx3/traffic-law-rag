from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[2]
FAST_LANE = ROOT / "reports/question-pool-train-v1-fast-lane"
SOURCE_UNIVERSE = ROOT / "reports/question-pool-source-universe-reconciliation-v1"
INVENTORY = ROOT / "reports/question-pool-coverage-source-inventory-v2/source-body-inventory.jsonl"
QUEUE = SOURCE_UNIVERSE / "train-candidate-review-queue-v1.jsonl"
DEFAULT_CORPUS_ROOT = ROOT.parent / "GP-corpus-clean-v2"
BASE_CHUNKS = DEFAULT_CORPUS_ROOT / "data/laws/workspace_v2/build/base/corpus_v1_chunks.jsonl"
DEFAULT_OUTPUT = ROOT / "reports/question-pool-train-v1-rebind-v1"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def _unique_index(rows: Iterable[dict], key, error_name: str) -> dict:
    result = {}
    for row in rows:
        value = key(row)
        if value in result:
            raise ValueError(f"{error_name}:{value}")
        result[value] = row
    return result


def _identity(row: dict, id_field: str) -> tuple[str, str]:
    unit_id = row.get(id_field)
    body_hash = row.get("body_sha256")
    if not isinstance(unit_id, str) or not unit_id:
        raise ValueError(f"missing_{id_field}")
    if not isinstance(body_hash, str) or len(body_hash) != 64:
        raise ValueError(f"invalid_body_sha256:{unit_id}")
    return unit_id, body_hash


def build_rebind(
    controller_rows: Iterable[dict],
    inventory_rows: Iterable[dict],
    current_chunks: Iterable[dict],
) -> tuple[list[dict], dict]:
    """Create a source-identity derivative without editing source text or splits."""
    controller_rows = list(controller_rows)
    inventory_rows = list(inventory_rows)
    current_chunks = list(current_chunks)

    controller_by_identity = _unique_index(
        controller_rows,
        lambda row: _identity(row, "source_unit_id"),
        "duplicate_controller_source_identity",
    )
    inventory_by_identity = _unique_index(
        inventory_rows,
        lambda row: _identity(row, "unit_id"),
        "duplicate_inventory_source_identity",
    )
    current_by_id = _unique_index(
        current_chunks,
        lambda row: row.get("chunk_id"),
        "duplicate_current_chunk_id",
    )

    output: list[dict] = []
    body_dispositions: dict[tuple[str, str], list[str]] = {}

    for identity, controller in controller_by_identity.items():
        unit_id, body_hash = identity
        text = controller.get("text")
        errors: list[str] = []
        if not isinstance(text, str) or sha256_text(text) != body_hash:
            errors.append("controller_body_hash_mismatch")

        inventory = inventory_by_identity.get(identity)
        if inventory is None:
            errors.append("pinned_inventory_identity_missing")
        elif inventory.get("text") != text:
            errors.append("pinned_inventory_text_mismatch")
        elif inventory.get("canonical_family") != controller.get("canonical_family"):
            errors.append("canonical_family_mismatch")
        elif sorted(inventory.get("source_groups", [])) != sorted(controller.get("source_groups", [])):
            errors.append("source_groups_mismatch")

        chunk_ids = controller.get("source_chunk_ids")
        source_records = controller.get("source_records")
        if not isinstance(chunk_ids, list) or not chunk_ids:
            errors.append("controller_chunk_ids_missing")
            chunk_ids = []
        if not isinstance(source_records, list):
            errors.append("controller_source_records_missing")
            source_records = []

        inventory_chunk_ids = inventory.get("chunk_ids", []) if inventory else []
        if sorted(chunk_ids) != sorted(inventory_chunk_ids):
            errors.append("inventory_chunk_mapping_mismatch")
        if inventory and sorted(inventory.get("source_groups", [])) != sorted(controller.get("source_groups", [])):
            errors.append("source_group_mapping_mismatch")

        source_by_chunk = _unique_index(
            source_records,
            lambda row: row.get("chunk_id"),
            f"duplicate_controller_source_record:{unit_id}",
        )
        inventory_records = inventory.get("source_records", []) if inventory else []
        inventory_by_chunk = _unique_index(
            inventory_records,
            lambda row: row.get("chunk_id"),
            f"duplicate_inventory_source_record:{unit_id}",
        )
        if set(source_by_chunk) != set(chunk_ids):
            errors.append("controller_source_record_mapping_mismatch")
        if set(inventory_by_chunk) != set(chunk_ids):
            errors.append("inventory_source_record_mapping_mismatch")

        for chunk_id in chunk_ids:
            source_record = source_by_chunk.get(chunk_id, {})
            inventory_record = inventory_by_chunk.get(chunk_id, {})
            if source_record.get("content_hash") != inventory_record.get("content_hash"):
                errors.append(f"pinned_source_record_hash_mismatch:{chunk_id}")

            current = current_by_id.get(chunk_id)
            old_hash = source_record.get("content_hash")
            current_hash = current.get("content_hash") if current else None
            if current is None:
                disposition = "blocked_missing_current_chunk"
            elif current.get("text") != text:
                disposition = "blocked_text_drift"
            elif not isinstance(current_hash, str) or not current_hash:
                disposition = "blocked_missing_current_hash"
            elif errors:
                disposition = "blocked_source_identity"
            elif current_hash == old_hash:
                disposition = "exact_current"
            else:
                disposition = "hash_revision_required"

            row = {
                "schema": "question-pool-train-v1-source-rebind-row-v1",
                "source_unit_id": unit_id,
                "body_sha256": body_hash,
                "chunk_id": chunk_id,
                "canonical_family": controller.get("canonical_family"),
                "source_groups": controller.get("source_groups", []),
                "source_md": source_record.get("source_md"),
                "source_content_hash": old_hash,
                "current_content_hash": current_hash,
                "current_text_sha256": sha256_text(current.get("text")) if current and isinstance(current.get("text"), str) else None,
                "source_text_matches_current": bool(current and current.get("text") == text),
                "identity_errors": sorted(set(errors)),
                "disposition": disposition,
                "train_admitted": False,
            }
            output.append(row)
            body_dispositions.setdefault(identity, []).append(disposition)

    counts = Counter(row["disposition"] for row in output)
    blocked_dispositions = {key for key in counts if key.startswith("blocked_")}
    blocked_bodies = sum(
        any(disposition in blocked_dispositions for disposition in dispositions)
        for dispositions in body_dispositions.values()
    )
    summary = {
        "schema": "question-pool-train-v1-source-rebind-summary-v1",
        "status": "PASS_SOURCE_REBIND" if blocked_bodies == 0 and len(controller_by_identity) == len(controller_rows) else "STOP_NOT_MET_SOURCE_REBIND",
        "gate": "PASS_SOURCE_REBIND" if blocked_bodies == 0 and len(controller_by_identity) == len(controller_rows) else "STOP_NOT_MET_SOURCE_REBIND",
        "body_count": len(controller_rows),
        "unique_source_identity_count": len(controller_by_identity),
        "chunk_reference_count": len(output),
        "exact_current_count": counts.get("exact_current", 0),
        "hash_revision_required_count": counts.get("hash_revision_required", 0),
        "blocked_reference_count": sum(value for key, value in counts.items() if key.startswith("blocked_")),
        "blocked_body_count": blocked_bodies,
        "disposition_counts": dict(sorted(counts.items())),
        "train_admitted": 0,
        "source_text_modified": False,
    }
    return output, summary


def verify_rebind(rows: Iterable[dict], expected_body_count: int | None = None) -> list[str]:
    rows = list(rows)
    errors: list[str] = []
    seen = set()
    identities = set()
    for index, row in enumerate(rows):
        unit_id = row.get("source_unit_id")
        body_hash = row.get("body_sha256")
        chunk_id = row.get("chunk_id")
        key = (unit_id, body_hash, chunk_id)
        if key in seen:
            errors.append(f"duplicate_rebind_identity:{index}")
        seen.add(key)
        identities.add((unit_id, body_hash))
        if row.get("train_admitted") is not False:
            errors.append(f"train_admitted_must_remain_false:{index}")
        if row.get("disposition") not in {
            "exact_current", "hash_revision_required", "blocked_missing_current_chunk",
            "blocked_text_drift", "blocked_missing_current_hash", "blocked_source_identity",
        }:
            errors.append(f"invalid_disposition:{index}")
        if row.get("disposition") == "exact_current" and row.get("source_content_hash") != row.get("current_content_hash"):
            errors.append(f"exact_hash_mismatch:{index}")
        if row.get("disposition") == "hash_revision_required":
            if not row.get("source_text_matches_current") or row.get("source_content_hash") == row.get("current_content_hash"):
                errors.append(f"invalid_hash_revision_classification:{index}")
        if row.get("disposition") == "blocked_text_drift" and row.get("source_text_matches_current"):
            errors.append(f"invalid_text_drift_classification:{index}")
    if expected_body_count is not None and len(identities) != expected_body_count:
        errors.append(f"body_count_mismatch:{len(identities)}:{expected_body_count}")
    return errors


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_jsonl(path: Path, rows: Iterable[dict]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def _verify_pinned_inputs(root: Path, controller_path: Path, inventory_path: Path, queue_path: Path) -> None:
    fast_manifest_path = root / "reports/question-pool-train-v1-fast-lane/manifest-v1.json"
    source_manifest_path = root / "reports/question-pool-source-universe-reconciliation-v1/manifest.json"
    fast_manifest = json.loads(fast_manifest_path.read_text(encoding="utf-8"))
    source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
    controller_rel = controller_path.relative_to(root).as_posix()
    inventory_rel = inventory_path.relative_to(root).as_posix()
    queue_rel = queue_path.relative_to(root).as_posix()
    checks = [
        (fast_manifest.get("outputs", {}).get(controller_rel), sha256_bytes(controller_path.read_bytes()), "fast_lane_controller"),
        (fast_manifest.get("inputs", {}).get(inventory_rel), sha256_bytes(inventory_path.read_bytes()), "fast_lane_inventory"),
        (fast_manifest.get("inputs", {}).get(queue_rel), sha256_bytes(queue_path.read_bytes()), "fast_lane_source_queue"),
        (source_manifest.get("inputs", {}).get(inventory_rel), sha256_bytes(inventory_path.read_bytes()), "source_universe_inventory"),
        (source_manifest.get("outputs", {}).get("train-candidate-review-queue-v1.jsonl"), sha256_bytes(queue_path.read_bytes()), "source_universe_queue"),
    ]
    for expected, observed, label in checks:
        if expected != observed:
            raise ValueError(f"pinned_input_hash_mismatch:{label}")


def run_rebind(root: Path, corpus_root: Path, output: Path) -> dict:
    root = root.resolve()
    corpus_root = corpus_root.resolve()
    output = output.resolve()
    if output.exists():
        raise FileExistsError(output)

    controller_path = root / "reports/question-pool-train-v1-fast-lane/controller-v1.jsonl"
    inventory_path = root / "reports/question-pool-coverage-source-inventory-v2/source-body-inventory.jsonl"
    queue_path = root / "reports/question-pool-source-universe-reconciliation-v1/train-candidate-review-queue-v1.jsonl"
    base_chunks_path = corpus_root / "data/laws/workspace_v2/build/base/corpus_v1_chunks.jsonl"
    required = [controller_path, inventory_path, queue_path, base_chunks_path]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError("required_input_missing:" + ",".join(missing))
    _verify_pinned_inputs(root, controller_path, inventory_path, queue_path)

    controller = _read_jsonl(controller_path)
    inventory = _read_jsonl(inventory_path)
    chunks = _read_jsonl(base_chunks_path)
    rows, summary = build_rebind(controller, inventory, chunks)
    verifier_errors = verify_rebind(rows, expected_body_count=len(controller))
    if verifier_errors:
        raise ValueError("rebind_verifier_failed:" + ";".join(verifier_errors))
    summary["verifier"] = "PASS_READ_ONLY_REBIND"

    output.mkdir(parents=True, exist_ok=False)
    rows_path = output / "rebind-v1.jsonl"
    summary_path = output / "rebind-summary.json"
    _write_jsonl(rows_path, rows)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    inputs = {
        str(path.relative_to(root) if path.is_relative_to(root) else path): sha256_bytes(path.read_bytes())
        for path in [controller_path, inventory_path, queue_path,
                     root / "reports/question-pool-train-v1-fast-lane/manifest-v1.json",
                     root / "reports/question-pool-source-universe-reconciliation-v1/manifest.json"]
    }
    inputs[str(base_chunks_path)] = sha256_bytes(base_chunks_path.read_bytes())
    manifest = {
        "schema": "question-pool-train-v1-source-rebind-manifest-v1",
        "gate": summary["gate"],
        "reviewer": "Luna",
        "provider_calls": 0,
        "train_admitted": 0,
        "inputs": inputs,
        "outputs": {
            rows_path.name: sha256_bytes(rows_path.read_bytes()),
            summary_path.name: sha256_bytes(summary_path.read_bytes()),
        },
        "verifier_errors": verifier_errors,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"summary": summary, "manifest": manifest, "output": str(output)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--corpus-root", type=Path, default=DEFAULT_CORPUS_ROOT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    result = run_rebind(args.root, args.corpus_root, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["summary"]["gate"] == "PASS_SOURCE_REBIND" else 2


if __name__ == "__main__":
    raise SystemExit(main())
