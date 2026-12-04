"""Durable per-ID checkpoints for source-safe negative reviews."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path


def _write_atomic(path: Path, value: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def persist_batch_checkpoint(items_dir: Path, results_path: Path, batch_record: dict) -> None:
    """Persist each per-ID disposition before appending the batch receipt."""
    decisions = batch_record.get("decisions")
    if not isinstance(decisions, list) or not decisions:
        raise ValueError("checkpoint_decisions_missing")
    ids = [d.get("id") for d in decisions if isinstance(d, dict)]
    if len(ids) != len(decisions) or any(not isinstance(x, str) or not x for x in ids) or len(set(ids)) != len(ids):
        raise ValueError("checkpoint_ids_invalid")
    # Validate serializability before writing any part of the checkpoint.
    json.dumps(batch_record, ensure_ascii=False)
    for decision in decisions:
        name = hashlib.sha256(decision["id"].encode("utf-8")).hexdigest() + ".json"
        _write_atomic(Path(items_dir) / name, decision)
    results_path = Path(results_path)
    results_path.parent.mkdir(parents=True, exist_ok=True)
    with results_path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(batch_record, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
