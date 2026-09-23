"""Promote the reviewed six-document fee corpus into workspace_v2.

The operation is deterministic and refuses silent conflicts. Normative documents
are copied by filename, the ND-166 forms file is kept outside the normative
index, and semantic table facts are merged by ``fact_id``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def promote(source: Path, workspace: Path) -> dict[str, Any]:
    source_docs = source / "documents"
    target_docs = workspace / "documents"
    source_facts = source_docs / "tables_semantic" / "approved_table_facts.jsonl"
    target_facts = target_docs / "tables_semantic" / "approved_table_facts.jsonl"

    copied: list[dict[str, str]] = []
    for section in ("normative", "forms_raw"):
        for src in sorted((source_docs / section).glob("*.md")):
            dst = target_docs / section / src.name
            if dst.exists() and dst.read_bytes() != src.read_bytes():
                raise ValueError(f"refusing to overwrite different document: {dst}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied.append({"section": section, "path": dst.as_posix(), "sha256": _sha256(dst)})

    existing_rows = _read_jsonl(target_facts)
    incoming_rows = _read_jsonl(source_facts)
    merged = {str(row["fact_id"]): row for row in existing_rows}
    added = 0
    for row in incoming_rows:
        fact_id = str(row["fact_id"])
        if fact_id in merged and merged[fact_id] != row:
            raise ValueError(f"conflicting semantic table fact: {fact_id}")
        if fact_id not in merged:
            merged[fact_id] = row
            added += 1
    merged_rows = [merged[key] for key in sorted(merged)]
    _write_jsonl(target_facts, merged_rows)

    manifest = {
        "schema_version": "fee-six-promotion-v1",
        "source": source.as_posix(),
        "workspace": workspace.as_posix(),
        "documents_copied": copied,
        "existing_table_facts": len(existing_rows),
        "incoming_table_facts": len(incoming_rows),
        "table_facts_added": added,
        "table_facts_total": len(merged_rows),
        "table_facts_sha256": _sha256(target_facts),
    }
    manifest_path = workspace / "manifests" / "fee_six_promotion.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source",
        type=Path,
        default=Path("data/laws/workspace_v2/review/fee_six_pipeline"),
    )
    parser.add_argument("--workspace", type=Path, default=Path("data/laws/workspace_v2"))
    args = parser.parse_args()
    print(json.dumps(promote(args.source, args.workspace), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
