"""Freeze the immutable 37-file / 33-instrument source registry for coverage work."""
from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class RegistryError(ValueError):
    """Raised when a source or prior disposition cannot be verified."""


@dataclass(frozen=True)
class RegistryResult:
    source_files: list[dict[str, Any]]
    instruments: list[dict[str, Any]]
    source_manifest_sha256: str
    eligibility_ledger_sha256: str


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RegistryError(f"invalid_json:{path}:{exc}") from exc


def _jsonl(path: Path) -> list[dict[str, Any]]:
    try:
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, json.JSONDecodeError) as exc:
        raise RegistryError(f"invalid_jsonl:{path}:{exc}") from exc


def _safe_source_path(root: Path, relpath: str) -> Path:
    candidate = (root / relpath).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise RegistryError(f"source_path_escapes_root:{relpath}") from exc
    return candidate


def _unique_index(rows: list[dict[str, Any]], key: str, label: str) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        value = row.get(key)
        if not isinstance(value, str) or not value:
            raise RegistryError(f"missing_{label}_id:{key}")
        if value in result:
            raise RegistryError(f"duplicate_{label}_id:{value}")
        result[value] = row
    return result


def build_registry(
    source_root: Path,
    prior_ledger: Path,
    *,
    expected_source_count: int = 37,
    expected_instrument_count: int = 33,
) -> RegistryResult:
    """Cross-check the unified source manifest, local bytes, and eligibility ledger."""
    source_root = Path(source_root).resolve()
    docs = _jsonl(source_root / "documents.jsonl")
    sources = _jsonl(source_root / "sources.jsonl")
    source_manifest_path = source_root / "source-manifest.json"
    source_manifest = _json(source_manifest_path)
    ledger_path = Path(prior_ledger).resolve()
    ledger_rows = _json(ledger_path)

    if source_manifest.get("schema") != "unified37-source-manifest-v1":
        raise RegistryError("unsupported_source_manifest_schema")
    if not isinstance(ledger_rows, list):
        raise RegistryError("eligibility_ledger_must_be_array")
    if len(sources) != expected_source_count:
        raise RegistryError(f"source_count_mismatch:{len(sources)}:{expected_source_count}")
    if len(docs) != expected_instrument_count:
        raise RegistryError(f"instrument_count_mismatch:{len(docs)}:{expected_instrument_count}")
    if len(ledger_rows) != expected_instrument_count:
        raise RegistryError(f"ledger_instrument_count_mismatch:{len(ledger_rows)}:{expected_instrument_count}")

    doc_by_id = _unique_index(docs, "instrument_id", "instrument")
    source_by_id = _unique_index(sources, "source_id", "source")
    ledger_by_id = _unique_index(ledger_rows, "instrument", "ledger_instrument")
    if set(doc_by_id) != set(ledger_by_id):
        raise RegistryError("document_ledger_instrument_set_mismatch")

    # The manifest pins every source file; registry JSONL files are pinned separately.
    manifest_files = source_manifest.get("files", [])
    manifest_by_path: dict[str, dict[str, Any]] = {}
    for item in manifest_files:
        path = item.get("path")
        if path in manifest_by_path:
            raise RegistryError(f"duplicate_source_manifest_path:{path}")
        manifest_by_path[path] = item

    source_records: list[dict[str, Any]] = []
    grouped: dict[str, list[str]] = {}
    for source_id, source in sorted(source_by_id.items()):
        instrument_id = source.get("canonical_instrument_id") or source.get("instrument_id")
        if instrument_id not in doc_by_id:
            raise RegistryError(f"source_has_unknown_instrument:{source_id}:{instrument_id}")
        markdown_rel = source.get("markdown_path")
        expected_md_hash = source.get("markdown_sha256")
        if not markdown_rel or not expected_md_hash:
            raise RegistryError(f"markdown_binding_missing:{source_id}")
        markdown_path = _safe_source_path(source_root, markdown_rel)
        if not markdown_path.is_file():
            raise RegistryError(f"markdown_missing:{source_id}:{markdown_rel}")
        actual_md_hash = _sha(markdown_path)
        if actual_md_hash != expected_md_hash:
            raise RegistryError(f"markdown_hash_mismatch:{source_id}")
        manifest_md = manifest_by_path.get(markdown_rel)
        if not manifest_md or manifest_md.get("sha256") != actual_md_hash:
            raise RegistryError(f"markdown_manifest_mismatch:{source_id}")

        pdf_records: list[dict[str, Any]] = []
        for binding in source.get("pdf_bindings", []):
            pdf_rel, expected_pdf_hash = binding.get("path"), binding.get("sha256")
            if not pdf_rel or not expected_pdf_hash:
                raise RegistryError(f"pdf_binding_missing:{source_id}")
            pdf_path = _safe_source_path(source_root, pdf_rel)
            if not pdf_path.is_file():
                raise RegistryError(f"pdf_missing:{source_id}:{pdf_rel}")
            actual_pdf_hash = _sha(pdf_path)
            if actual_pdf_hash != expected_pdf_hash:
                raise RegistryError(f"pdf_hash_mismatch:{source_id}:{pdf_rel}")
            manifest_pdf = manifest_by_path.get(pdf_rel)
            if not manifest_pdf or manifest_pdf.get("sha256") != actual_pdf_hash:
                raise RegistryError(f"pdf_manifest_mismatch:{source_id}:{pdf_rel}")
            pdf_records.append({
                "path": pdf_rel,
                "sha256": actual_pdf_hash,
                "page_count": binding.get("page_count"),
                "part_id": binding.get("part_id"),
                "page_coordinate_system": binding.get("page_coordinate_system"),
                "original_path": binding.get("original_path"),
            })
        if not pdf_records:
            raise RegistryError(f"pdf_binding_absent:{source_id}")

        grouped.setdefault(instrument_id, []).append(source_id)
        source_records.append({
            "source_id": source_id,
            "doc_id": source.get("doc_id"),
            "instrument_id": instrument_id,
            "part_id": source.get("part_id"),
            "origin": source.get("origin"),
            "markdown_path": markdown_rel,
            "markdown_sha256": actual_md_hash,
            "original_markdown_path": source.get("original_markdown_path"),
            "page_count": source.get("frontmatter_page_metadata", {}).get("page_count"),
            "page_markers": source.get("markdown_page_markers"),
            "pdf_bindings": pdf_records,
            "source_approval": source.get("source_approval", "not assessed"),
            "current_legal_validity": source.get("current_legal_validity", "not assessed"),
            "train_admission": source.get("train_admission", "not assessed"),
        })

    if set(grouped) != set(doc_by_id):
        raise RegistryError("source_document_instrument_set_mismatch")

    instrument_records: list[dict[str, Any]] = []
    for instrument_id, doc in sorted(doc_by_id.items()):
        actual_sources = sorted(grouped[instrument_id])
        doc_sources = sorted(doc.get("source_ids", []))
        if actual_sources != doc_sources:
            raise RegistryError(f"document_source_membership_mismatch:{instrument_id}")
        ledger = ledger_by_id[instrument_id]
        if sorted(ledger.get("source_ids", [])) != actual_sources:
            raise RegistryError(f"ledger_source_membership_mismatch:{instrument_id}")
        expected_by_path = {row.get("markdown_path"): row.get("markdown_sha256") for row in ledger.get("sources", [])}
        for source in (row for row in source_records if row["instrument_id"] == instrument_id):
            if expected_by_path.get(source["markdown_path"]) != source["markdown_sha256"]:
                raise RegistryError(f"ledger_source_hash_mismatch:{instrument_id}:{source['source_id']}")
        instrument_records.append({
            "instrument_id": instrument_id,
            "source_ids": actual_sources,
            "source_count": len(actual_sources),
            "source_approval": doc.get("source_approval", "not assessed"),
            "current_legal_validity": doc.get("current_legal_validity", "not assessed"),
            "disposition": ledger.get("disposition"),
            "relation_component": ledger.get("relation_component"),
            "relation_documents": sorted(ledger.get("relation_documents", [])),
            "train_queries": ledger.get("train_queries"),
            "new_question_quota_under_locked_split": ledger.get("new_question_quota"),
            "protected_policy_changed": ledger.get("protected_policy_changed"),
        })

    return RegistryResult(
        source_files=source_records,
        instruments=instrument_records,
        source_manifest_sha256=_sha(source_manifest_path),
        eligibility_ledger_sha256=_sha(ledger_path),
    )


def write_registry(result: RegistryResult, out_dir: Path, source_root: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    output_files = {
        "source-files.jsonl": result.source_files,
        "instruments.jsonl": result.instruments,
    }
    manifest: dict[str, Any] = {
        "schema": "all33-coverage-registry-v1",
        "source_root": str(Path(source_root).resolve()),
        "source_manifest_sha256": result.source_manifest_sha256,
        "eligibility_ledger_sha256": result.eligibility_ledger_sha256,
        "source_file_count": len(result.source_files),
        "instrument_count": len(result.instruments),
        "source_approval": "not assessed by this registry",
        "current_legal_validity": "not assessed",
        "files": [],
    }
    for name, rows in output_files.items():
        path = out_dir / name
        data = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows).encode("utf-8")
        path.write_bytes(data)
        manifest["files"].append({"path": name, "sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)})
    manifest_path = out_dir / "manifest.json"
    data = json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8") + b"\n"
    manifest_path.write_bytes(data)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=Path("data/laws/unified37/v1"))
    parser.add_argument("--prior-ledger", type=Path, default=Path("reports/train33-eligibility-ledger-v4/instrument-ledger.json"))
    parser.add_argument("--out", type=Path, default=Path("reports/all33-coverage-v2/01-registry"))
    args = parser.parse_args()
    result = build_registry(args.source_root, args.prior_ledger)
    summary = write_registry(result, args.out, args.source_root)
    print(f"PASS_REGISTRY: {summary['source_file_count']} files / {summary['instrument_count']} instruments")
    print(f"Wrote: {args.out.resolve()}")


if __name__ == "__main__":
    main()
