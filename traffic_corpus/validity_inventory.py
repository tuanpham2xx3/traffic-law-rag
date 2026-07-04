"""Build deterministic V1 validity inventory and gap artifacts."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import yaml

from traffic_corpus.validity import load_validity_metadata, validate_validity_references


def load_chunks(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_inventory(
    chunks: list[dict[str, Any]],
    metadata: dict[str, Any],
    *,
    expected_document_count: int | None = 7,
    expected_chunk_rows: int | None = 4076,
) -> dict[str, Any]:
    validate_validity_references(metadata, chunks)
    by_doc = Counter(str(row.get("doc_id") or "") for row in chunks)
    by_id: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in chunks:
        by_id[str(row.get("chunk_id") or "")].append(row)
    duplicates = []
    for chunk_id, rows in sorted(by_id.items()):
        if len(rows) > 1:
            duplicates.append(
                {
                    "chunk_id": chunk_id,
                    "count": len(rows),
                    "content_hashes": sorted(str(row.get("content_hash") or "") for row in rows),
                    "source_md": sorted(str(row.get("source_md") or "") for row in rows),
                    "classification": "split_source_baseline" if len({row.get("content_hash") for row in rows}) == len(rows) else "invalid_duplicate",
                }
            )
    docs = metadata.get("documents") or {}
    return {
        "schema_version": "validity-inventory-v1",
        "chunk_rows": len(chunks),
        "unique_chunk_ids": len(by_id),
        "document_count": len(by_doc),
        "documents": {
            doc_id: {
                "chunk_count": count,
                "default_present": doc_id in docs,
                "effective_date": (docs.get(doc_id) or {}).get("effective_date"),
                "effective_date_verified": (docs.get(doc_id) or {}).get("effective_date_verified", False),
                "status_hint": (docs.get(doc_id) or {}).get("status_hint"),
                "official_source_refs": (docs.get(doc_id) or {}).get("official_source_refs") or [],
            }
            for doc_id, count in sorted(by_doc.items())
        },
        "chunk_override_count": len(metadata.get("chunks") or {}),
        "provision_override_count": len(metadata.get("provisions") or {}),
        "duplicate_chunk_ids": duplicates,
        "approved_chunk_id_migration": (
            "data/laws/eval/validity_v1/chunk-id-migration.json" if duplicates else None
        ),
        "dangling_overrides": [],
        "gate": {
            "expected_document_count": expected_document_count is None or len(by_doc) == expected_document_count,
            "expected_chunk_rows": expected_chunk_rows is None or len(chunks) == expected_chunk_rows,
            "all_documents_have_defaults": all(doc_id in docs for doc_id in by_doc),
            "duplicates_are_explained_split_sources": all(
                item["classification"] == "split_source_baseline" for item in duplicates
            ),
        },
    }


def build_evidence_ledger(metadata: dict[str, Any]) -> dict[str, Any]:
    entries = []
    for doc_id, value in sorted((metadata.get("documents") or {}).items()):
        entries.append(
            {
                "doc_id": doc_id,
                "effective_date": value.get("effective_date"),
                "effective_date_verified": value.get("effective_date_verified", False),
                "source_chunk_ids": value.get("source_chunk_ids") or [],
                "official_source_refs": value.get("official_source_refs") or [],
                "review_status": "primary_source_reviewed" if value.get("effective_date_verified") else "unresolved",
                "review_date": "2026-07-04",
                "second_review_required": False,
                "amended_by": value.get("amended_by") or [],
            }
        )
    independently_reviewed = {
        "LAW-DUONGBO-2024::dieu_42::khoan_2::diem_a",
        "LAW-DUONGBO-2024::dieu_42::khoan_2::diem_b",
        "LAW-DUONGBO-2024::dieu_43",
        "LAW-DUONGBO-2024::dieu_50",
        "LAW-DUONGBO-2024::dieu_84::khoan_1",
        "LAW-DUONGBO-2024::dieu_85::khoan_2::0750",
        "LAW-TTATGTDB-2024::dieu_10::khoan_3::0099",
        "ND-168-2024::dieu_6::khoan_1::diem_m::0078",
        "ND-168-2024::dieu_26::khoan_4::diem_e::0523",
        "ND-168-2024::dieu_27::khoan_1::diem_b::0552",
        "ND-168-2024::dieu_32::khoan_1::diem_a::0581",
        "TT-79-2024-BCA::dieu_39::khoan_6::0323",
        "TT-79-2024-BCA::dieu_39::khoan_7::0324",
    }
    for scope in ("provisions", "chunks"):
        for key, value in sorted((metadata.get(scope) or {}).items()):
            if not (
                "effective_date" in value
                or "transition_until" in value
                or value.get("status_hint") == "conditional_effective_date"
            ):
                continue
            reviewed = key in independently_reviewed
            entries.append(
                {
                    "scope": scope.removesuffix("s"),
                    "id": key,
                    "effective_date": value.get("effective_date"),
                    "effective_date_verified": value.get("effective_date_verified", False),
                    "status_hint": value.get("status_hint"),
                    "source_chunk_ids": value.get("source_chunk_ids") or [],
                    "official_source_refs": value.get("official_source_refs") or [],
                    "review_status": "independently_reviewed" if reviewed else "second_review_pending",
                    "reviewer": "legal_evidence_audit" if reviewed else None,
                    "review_date": "2026-07-04" if reviewed else None,
                    "second_review_required": not reviewed,
                    "validity_note": value.get("validity_note"),
                }
            )
    return {"schema_version": "validity-evidence-ledger-v1", "entries": entries}


def gaps_markdown(inventory: dict[str, Any]) -> str:
    gaps = []
    if not inventory["gate"]["all_documents_have_defaults"]:
        gaps.append("- One or more documents do not have a default validity state.")
    invalid = [item["chunk_id"] for item in inventory["duplicate_chunk_ids"] if item["classification"] == "invalid_duplicate"]
    if invalid:
        gaps.append(f"- Invalid duplicate chunk IDs: {', '.join(invalid)}.")
    incomplete = [
        doc_id
        for doc_id, item in inventory["documents"].items()
        if item.get("status_hint") == "in_force_as_amended_corpus_incomplete"
    ]
    if incomplete:
        gaps.append(f"- Amending instruments are still missing from corpus text for: {', '.join(incomplete)}.")
    else:
        gaps.append("- No corpus-incomplete amendment blocker remains in validity metadata.")
    duplicate_note = "\n".join(
        f"- `{item['chunk_id']}`: {item['count']} distinct rows, classified `{item['classification']}`."
        for item in inventory["duplicate_chunk_ids"]
    ) or "- None."
    return (
        "# V1 Validity Metadata Gap Report\n\n"
        f"- Documents: {inventory['document_count']}\n"
        f"- Chunk rows: {inventory['chunk_rows']}\n"
        f"- Unique chunk IDs: {inventory['unique_chunk_ids']}\n"
        f"- Exact chunk overrides: {inventory['chunk_override_count']}\n\n"
        "## Baseline duplicates\n\n"
        f"{duplicate_note}\n\n"
        "## Remaining gaps\n\n"
        + "\n".join(gaps)
        + "\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chunks", type=Path, default=Path("data/laws/chunks/corpus_v1_chunks.jsonl"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/validity_v1"))
    parser.add_argument("--expected-document-count", type=int, default=7)
    parser.add_argument("--expected-chunk-rows", type=int, default=4076)
    args = parser.parse_args(argv)
    metadata = load_validity_metadata()
    inventory = build_inventory(
        load_chunks(args.chunks),
        metadata,
        expected_document_count=args.expected_document_count,
        expected_chunk_rows=args.expected_chunk_rows,
    )
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "inventory.json").write_text(
        json.dumps(inventory, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (args.out_dir / "gaps.md").write_text(gaps_markdown(inventory), encoding="utf-8")
    (args.out_dir / "evidence-ledger.yaml").write_text(
        yaml.safe_dump(build_evidence_ledger(metadata), allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    print(json.dumps(inventory["gate"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
