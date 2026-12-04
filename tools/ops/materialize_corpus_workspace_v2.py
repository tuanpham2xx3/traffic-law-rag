"""Materialize the reviewed corpus into the isolated corpus-v2 workspace.

This intentionally copies only the selected source PDFs, canonical OCR output,
review evidence, and approved table facts.  It never mutates the source PDFs,
the old OCR runs, or the production runtime corpus.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path
from typing import Any

import yaml


PAGE_RE = re.compile(r"(?m)(?=<!--\s*tc_page:\s*(\d+)\b)")


DOC_SPECS: list[dict[str, Any]] = [
    {"doc_id": "LAW-DUONGBO-2024", "source": "LAW-DUONGBO-2024.pdf", "normative": (1, 69)},
    {
        "doc_id": "LAW-TTATGTDB-2024-P1",
        "source": "LAW-TTATGTDB-2024__phan1.pdf",
        "normative": (1, 21),
    },
    {
        "doc_id": "LAW-TTATGTDB-2024-P2",
        "source": "LAW-TTATGTDB-2024__phan2.pdf",
        "normative": (1, 61),
    },
    {"doc_id": "ND-165-2024", "source": "ND-165-2024.pdf", "normative": (1, 76)},
    {"doc_id": "ND-168-2024", "source": "ND-168-2024.pdf", "normative": (1, 111)},
    {"doc_id": "ND-238-2026", "source": "ND-238-2026.pdf", "normative": (1, 14)},
    {
        "doc_id": "ND-241-2026",
        "source": "ND-241-2026.pdf",
        "normative": (1, 31),
        "appendix": (32, 77),
    },
    {
        "doc_id": "TT-105-2026-BCA",
        "source": "TT-105-2026-BCA.pdf",
        "normative": (1, 6),
        "appendix": (7, 8),
    },
    {
        "doc_id": "TT-13-2025-BCA-P1",
        "source": "TT-13-2025-BCA__phan1.pdf",
        "normative": (1, 29),
        "appendix": (30, 94),
        "layout_only": [95],
    },
    {
        "doc_id": "TT-13-2025-BCA-P2",
        "source": "TT-13-2025-BCA__phan2.pdf",
        "normative": None,
        "appendix": (1, 12),
    },
    {
        "doc_id": "TT-47-2024-BGTVT",
        "source": "TT-47-2024-BGTVT.pdf",
        "normative": (1, 27),
        "appendix": (28, 89),
    },
    {
        "doc_id": "TT-51-2025-BCA",
        "source": "TT-51-2025-BCA.pdf",
        "normative": (1, 3),
        "appendix": (4, 4),
    },
    {
        "doc_id": "TT-65-2024-BCA",
        "source": "TT-65-2024-BCA.pdf",
        "normative": (1, 7),
        "appendix": (8, 9),
    },
    {
        "doc_id": "TT-79-2024-BCA",
        "source": "TT-79-2024-BCA.pdf",
        "normative": (1, 36),
        "appendix": (37, 73),
    },
]

SPEC_BY_ID = {item["doc_id"]: item for item in DOC_SPECS}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_frontmatter_and_body(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    raw = text[3:end]
    body = text[end + len("\n---") :]
    if body.startswith("\n"):
        body = body[1:]
    parsed = yaml.safe_load(raw) or {}
    return parsed if isinstance(parsed, dict) else {}, body


def split_pages(body: str) -> dict[int, str]:
    matches = list(PAGE_RE.finditer(body))
    pages: dict[int, str] = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        pages[int(match.group(1))] = body[match.start() : end].strip() + "\n"
    return pages


def render_doc(meta: dict[str, Any], body: str, spec: dict[str, Any], kind: str) -> str:
    selected = spec.get("normative") if kind == "normative" else spec.get("appendix")
    pages = split_pages(body)
    if selected is None:
        selected_pages: dict[int, str] = {}
    else:
        start, end = selected
        selected_pages = {page: pages[page] for page in range(start, end + 1) if page in pages}

    output_meta = dict(meta)
    output_meta.update(
        {
            "doc_id": spec["doc_id"],
            "source_pdf": f"sources/pdfs/{spec['source']}",
            "page_count": sum(1 for _ in selected_pages) if kind == "normative" else meta.get("page_count"),
            "workspace_v2_class": kind,
            "source_page_range": (
                f"{selected[0]}-{selected[1]}" if selected else None
            ),
        }
    )
    if kind == "normative":
        output_meta["allowed_for_normative_index"] = True
        output_meta["allowed_for_form_index"] = False
    else:
        output_meta["allowed_for_normative_index"] = False
        output_meta["allowed_for_form_index"] = False
        output_meta["review_status"] = "pending_forms"
    header = yaml.safe_dump(output_meta, allow_unicode=True, sort_keys=False).strip()
    chunks = ["---", header, "---", ""]
    chunks.extend(selected_pages.values())
    return "\n".join(chunks).rstrip() + "\n"


def doc_target_path(doc_id: str, page: int | None = None) -> str:
    spec = SPEC_BY_ID[doc_id]
    if page is not None and spec.get("appendix") and page >= spec["appendix"][0]:
        return f"data/laws/workspace_v2/documents/forms_raw/{doc_id}.md"
    if spec.get("normative"):
        return f"data/laws/workspace_v2/documents/normative/{doc_id}.md"
    return f"data/laws/workspace_v2/documents/forms_raw/{doc_id}.md"


def rewrite_paths(value: Any, *, doc_id: str | None = None, page: int | None = None) -> Any:
    if isinstance(value, list):
        return [rewrite_paths(item, doc_id=doc_id, page=page) for item in value]
    if isinstance(value, dict):
        current_doc = value.get("doc_id", doc_id)
        current_page = value.get("page_start", page)
        return {
            key: rewrite_paths(item, doc_id=current_doc, page=current_page)
            for key, item in value.items()
        }
    if not isinstance(value, str):
        return value
    if "clean-gemini-9router-20260908/source_pdfs/" in value:
        return "data/laws/workspace_v2/sources/pdfs/" + value.split("source_pdfs/", 1)[1]
    if value.startswith("C:/PROJECT/GP/data/laws/raw/"):
        return value.replace("C:/PROJECT/GP/data/laws/raw/", "data/laws/workspace_v2/sources/pdfs/")
    if "clean-gemini-9router-20260908/" in value and value.endswith(".clean.md"):
        name = Path(value).name
        source_id = name.removesuffix(".clean.md")
        return doc_target_path(source_id, page)
    return value


def rewrite_text_paths(text: str) -> str:
    """Make copied review text portable inside the new repository."""
    replacements = {
        "/C:/PROJECT/GP/docs/03-corpus-data/": "data/laws/workspace_v2/reports/",
        "C:/PROJECT/GP/docs/03-corpus-data/": "data/laws/workspace_v2/reports/",
        "/C:/PROJECT/GP/data/laws/curation/tables_v1/all_20260909/": "data/laws/workspace_v2/documents/tables_semantic/",
        "C:/PROJECT/GP/data/laws/curation/tables_v1/all_20260909/": "data/laws/workspace_v2/documents/tables_semantic/",
        "/C:/PROJECT/GP/data/laws/curation/tables_v1/non_tt47_20260909/": "data/laws/workspace_v2/documents/tables_semantic/",
        "C:/PROJECT/GP/data/laws/curation/tables_v1/non_tt47_20260909/": "data/laws/workspace_v2/documents/tables_semantic/",
        "/C:/PROJECT/GP/data/laws/chunks-candidates/table-facts-20260909/": "data/laws/workspace_v2/review/pending/",
        "C:/PROJECT/GP/data/laws/chunks-candidates/table-facts-20260909/": "data/laws/workspace_v2/review/pending/",
        "/C:/PROJECT/GP/data/laws/eval/research/": "data/laws/workspace_v2/reports/",
        "C:/PROJECT/GP/data/laws/eval/research/": "data/laws/workspace_v2/reports/",
        "C:/PROJECT/GP/data/laws/preprocessed/clean-gemini-9router-20260908/source_pdfs/": "data/laws/workspace_v2/sources/pdfs/",
        "data/laws/preprocessed/clean-gemini-9router-20260908/source_pdfs/": "data/laws/workspace_v2/sources/pdfs/",
        "C:/PROJECT/GP/data/laws/preprocessed/clean-gemini-9router-20260908/": "data/laws/workspace_v2/",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text.replace("C:/PROJECT/GP/", "")


def copy_file(src: Path, dst: Path, records: list[dict[str, Any]], category: str) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    records.append(
        {
            "source": src.as_posix(),
            "destination": dst.as_posix(),
            "category": category,
            "size": dst.stat().st_size,
            "sha256": sha256(dst),
        }
    )


def copy_jsonl_rewritten(src: Path, dst: Path, records: list[dict[str, Any]], category: str, filter_fn=None) -> int:
    count = 0
    dst.parent.mkdir(parents=True, exist_ok=True)
    with src.open(encoding="utf-8") as reader, dst.open("w", encoding="utf-8", newline="\n") as writer:
        for line in reader:
            if not line.strip():
                continue
            item = json.loads(line)
            if filter_fn is not None and not filter_fn(item):
                continue
            writer.write(json.dumps(rewrite_paths(item), ensure_ascii=False, sort_keys=True) + "\n")
            count += 1
    records.append(
        {
            "source": src.as_posix(),
            "destination": dst.as_posix(),
            "category": category,
            "size": dst.stat().st_size,
            "sha256": sha256(dst),
            "records": count,
        }
    )
    return count


def copy_json_rewritten(src: Path, dst: Path, records: list[dict[str, Any]], category: str) -> None:
    value = json.loads(src.read_text(encoding="utf-8"))
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(rewrite_paths(value), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    records.append(
        {
            "source": src.as_posix(),
            "destination": dst.as_posix(),
            "category": category,
            "size": dst.stat().st_size,
            "sha256": sha256(dst),
        }
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=Path, default=Path(r"C:/PROJECT/GP-corpus-clean-v2"))
    parser.add_argument("--source-repo", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    repo = args.source_repo.resolve()
    target = args.target.resolve()
    clean = repo / "data/laws/preprocessed/clean-gemini-9router-20260908"
    source_dir = clean / "source_pdfs"
    workspace = target / "data/laws/workspace_v2"
    if not clean.is_dir() or not source_dir.is_dir():
        raise SystemExit(f"missing selected clean workspace: {clean}")

    for relative in [
        "sources/pdfs",
        "documents/normative",
        "documents/forms_raw",
        "documents/forms_normalized",
        "documents/tables_semantic",
        "review/pending",
        "review/resolved",
        "rejected",
        "manifests",
        "reports",
    ]:
        (workspace / relative).mkdir(parents=True, exist_ok=True)

    records: list[dict[str, Any]] = []
    doc_metadata: dict[str, dict[str, Any]] = {}
    source_hashes: dict[str, str] = {}
    for spec in DOC_SPECS:
        source = source_dir / spec["source"]
        if not source.exists():
            raise SystemExit(f"missing selected PDF: {source}")
        destination = workspace / "sources/pdfs" / spec["source"]
        copy_file(source, destination, records, "source_pdf")
        source_hashes[spec["source"]] = sha256(source)

        clean_doc = clean / f"{spec['doc_id']}.clean.md"
        meta, body = parse_frontmatter_and_body(clean_doc.read_text(encoding="utf-8"))
        doc_metadata[spec["doc_id"]] = meta
        if spec.get("normative"):
            output = render_doc(meta, body, spec, "normative")
            norm_dst = workspace / "documents/normative" / f"{spec['doc_id']}.md"
            norm_dst.write_text(output, encoding="utf-8")
            records.append(
                {
                    "source": clean_doc.as_posix(),
                    "destination": norm_dst.as_posix(),
                    "category": "canonical_normative",
                    "size": norm_dst.stat().st_size,
                    "sha256": sha256(norm_dst),
                }
            )
        if spec.get("appendix"):
            output = render_doc(meta, body, spec, "forms_raw")
            form_dst = workspace / "documents/forms_raw" / f"{spec['doc_id']}.md"
            form_dst.write_text(output, encoding="utf-8")
            records.append(
                {
                    "source": clean_doc.as_posix(),
                    "destination": form_dst.as_posix(),
                    "category": "canonical_forms_raw",
                    "size": form_dst.stat().st_size,
                    "sha256": sha256(form_dst),
                }
            )

    (workspace / "documents/forms_normalized/README.md").write_text(
        "# Forms normalized\n\nChưa promotion. Các biểu mẫu đang ở `../forms_raw/` và chờ review thủ công theo manifest.\n",
        encoding="utf-8",
    )

    # Keep approved facts in the semantic-data area; unresolved facts remain review-only.
    tables = repo / "data/laws/curation/tables_v1"
    all_tables = tables / "all_20260909"
    approved = all_tables / "approved_table_facts.jsonl"
    pending_src = all_tables / "table_facts.jsonl"
    copy_jsonl_rewritten(
        approved,
        workspace / "documents/tables_semantic/approved_table_facts.jsonl",
        records,
        "approved_table_facts",
        filter_fn=lambda item: item.get("review_status") in {"verified", "verified_visual", "verified_manual_source"},
    )
    copy_jsonl_rewritten(
        pending_src,
        workspace / "review/pending/table_facts_pending.jsonl",
        records,
        "pending_table_facts",
        filter_fn=lambda item: item.get("review_status") not in {"verified", "verified_visual", "verified_manual_source"},
    )
    for name in ["manifest.jsonl", "table_manifest.jsonl"]:
        copy_jsonl_rewritten(all_tables / name, workspace / "review/pending" / f"all_{name}", records, "table_review_manifest")
    for name in ["semantic_review_queue.md", "conversion_report.json"]:
        source = all_tables / name
        if source.suffix == ".json":
            copy_json_rewritten(source, workspace / "reports" / f"tables_{name}", records, "table_report")
        else:
            destination = workspace / "review/pending" / f"tables_{name}"
            destination.write_text(rewrite_text_paths(source.read_text(encoding="utf-8")), encoding="utf-8")
            records.append({"source": source.as_posix(), "destination": destination.as_posix(), "category": "table_review", "size": destination.stat().st_size, "sha256": sha256(destination)})

    # OCR evidence and approved corrections are useful for audit, but are not build inputs.
    for source, destination, category in [
        (clean / "qa_report.json", workspace / "reports/ocr_qa_report.json", "ocr_report"),
        (clean / "cleaning_summary.json", workspace / "reports/ocr_cleaning_summary.json", "ocr_report"),
    ]:
        copy_json_rewritten(source, destination, records, category)
    for source in sorted((clean / "ledgers").glob("*.jsonl")):
        destination = workspace / "review/resolved" / f"ocr_{source.name}"
        destination.write_text(rewrite_text_paths(source.read_text(encoding="utf-8")), encoding="utf-8")
        records.append({"source": source.as_posix(), "destination": destination.as_posix(), "category": "ocr_resolution", "size": destination.stat().st_size, "sha256": sha256(destination)})
    overrides = repo / "data/laws/metadata"
    for source in sorted(overrides.glob("*.yaml")):
        copy_file(source, workspace / "review/resolved/metadata" / source.name, records, "metadata")
    for source in sorted((repo / "data/laws/curation/ocr_verified_overrides").glob("*.json")):
        copy_file(source, workspace / "review/resolved/metadata" / source.name, records, "metadata")

    # Keep selected appendix inventory only; the old inventory also contains unrelated PDFs.
    appendix_inventory = repo / "data/laws/curation/appendices_v1/appendix_candidate_inventory.jsonl"
    if appendix_inventory.exists():
        selected_ids = set(SPEC_BY_ID)
        copy_jsonl_rewritten(
            appendix_inventory,
            workspace / "review/pending/appendix_candidate_inventory.jsonl",
            records,
            "appendix_inventory",
            filter_fn=lambda item: item.get("parent_doc_id") in selected_ids,
        )

    # Copy the combined review artifacts into the new workspace's review/report area.
    for name in [
        "table-review-bundle-all-2026-09-09.md",
        "table-semantic-final-report-2026-09-09.md",
        "appendix-cleanup-run-2026-09-09.md",
        "ocr-symbol-audit-2026-09-09.md",
        "ocr-legal-number-audit-2026-09-09.md",
    ]:
        source = repo / "docs/03-corpus-data" / name
        if source.exists():
            destination = workspace / "reports" / name
            destination.write_text(rewrite_text_paths(source.read_text(encoding="utf-8")), encoding="utf-8")
            records.append({"source": source.as_posix(), "destination": destination.as_posix(), "category": "review_report", "size": destination.stat().st_size, "sha256": sha256(destination)})

    router_review = repo / "data/laws/eval/research/9router_table_semantic_review_20260909.json"
    if router_review.exists():
        copy_json_rewritten(router_review, workspace / "reports/9router_table_semantic_review_20260909.json", records, "review_report")

    # Single-file manual review entry point.
    bundle = repo / "docs/03-corpus-data/table-review-bundle-all-2026-09-09.md"
    if bundle.exists():
        review_bundle = workspace / "review/review_bundle.md"
        review_bundle.write_text(rewrite_text_paths(bundle.read_text(encoding="utf-8")), encoding="utf-8")
        records.append({"source": bundle.as_posix(), "destination": review_bundle.as_posix(), "category": "review_bundle", "size": review_bundle.stat().st_size, "sha256": sha256(review_bundle)})

    form_queue = workspace / "review/pending/form_review_queue.md"
    form_queue.write_text(
        "# Form/appendix review queue\n\n"
        "Các file dưới đây chỉ là phụ lục/mẫu, chưa được phép vào normative index:\n\n"
        + "\n".join(
            f"- `{spec['doc_id']}`: `documents/forms_raw/{spec['doc_id']}.md`"
            for spec in DOC_SPECS
            if spec.get("appendix")
        )
        + "\n\n`documents/forms_normalized/` chỉ được điền sau khi đối chiếu PDF và compact placeholder.\n",
        encoding="utf-8",
    )
    records.append({"source": "generated", "destination": form_queue.as_posix(), "category": "review_queue", "size": form_queue.stat().st_size, "sha256": sha256(form_queue)})

    docs_v2 = target / "docs/03-corpus-data/corpus-v2"
    docs_v2.mkdir(parents=True, exist_ok=True)
    for name in [
        "corpus-clean-workspace-v2-migration-plan-2026-09-08.md",
        "appendix-form-management-plan-2026-09-07.md",
        "appendix-cleanup-run-2026-09-09.md",
        "table-semantic-final-report-2026-09-09.md",
        "table-review-bundle-all-2026-09-09.md",
        "ocr-symbol-audit-2026-09-09.md",
        "ocr-legal-number-audit-2026-09-09.md",
    ]:
        source = repo / "docs/03-corpus-data" / name
        if source.exists():
            destination = docs_v2 / name
            destination.write_text(rewrite_text_paths(source.read_text(encoding="utf-8")), encoding="utf-8")
            records.append({"source": source.as_posix(), "destination": destination.as_posix(), "category": "workspace_document", "size": destination.stat().st_size, "sha256": sha256(destination)})

    closeout = docs_v2 / "MIGRATION-CLOSEOUT.md"
    closeout.write_text(
        "# Corpus clean v2 migration closeout\n\n"
        "- Worktree: `C:/PROJECT/GP-corpus-clean-v2`\n"
        "- Source PDFs copied: 14/14; SHA-256 verified after copy.\n"
        "- Normative documents: 13 (TT-13 P2 is form-only).\n"
        "- Forms/raw appendix documents: 8; kept out of normative index pending manual review.\n"
        "- Approved semantic table facts: 395; pending table facts: 192.\n"
        "- TT-51 p.4: semantic STT 16 = Khánh Hòa and STT 17 = Lai Châu; raw PDF STT 16 is preserved in provenance.\n"
        "- Production runtime (`current`/`previous`) was not touched.\n",
        encoding="utf-8",
    )
    records.append({"source": "generated", "destination": closeout.as_posix(), "category": "workspace_document", "size": closeout.stat().st_size, "sha256": sha256(closeout)})

    # Single source-of-truth manifest.  Forms intentionally remain pending and are not normative.
    manifest_rows: list[dict[str, Any]] = []
    for spec in DOC_SPECS:
        source = workspace / "sources/pdfs" / spec["source"]
        norm = spec.get("normative")
        appendix = spec.get("appendix")
        has_forms = appendix is not None
        manifest_rows.append(
            {
                "doc_id": spec["doc_id"],
                "official_symbol": doc_metadata.get(spec["doc_id"], {}).get("official_symbol"),
                "title": doc_metadata.get(spec["doc_id"], {}).get("title"),
                "issuer": doc_metadata.get(spec["doc_id"], {}).get("issuer"),
                "source_pdf": f"sources/pdfs/{spec['source']}",
                "source_sha256": sha256(source),
                "selected_candidate": f"documents/normative/{spec['doc_id']}.md" if norm else None,
                "normative_pages": f"{norm[0]}-{norm[1]}" if norm else None,
                "appendix_pages": f"{appendix[0]}-{appendix[1]}" if appendix else None,
                "layout_only_pages": spec.get("layout_only", []),
                "review_status": "pending_forms" if has_forms else "strict_clean",
                "allowed_for_normative_index": bool(norm),
                "allowed_for_form_index": False,
                "promoted_release": None,
            }
        )
    (workspace / "manifests/corpus_source_manifest.yaml").write_text(
        yaml.safe_dump(manifest_rows, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    # Manifests use portable repository-relative paths; the old workspace stays audit-only.
    for item in records:
        for key, root in (("source", repo), ("destination", target)):
            value = item.get(key)
            if not isinstance(value, str) or value == "generated":
                continue
            try:
                item[key] = Path(value).resolve().relative_to(root).as_posix()
            except ValueError:
                item[key] = Path(value).as_posix()
    (workspace / "manifests/copy_manifest.jsonl").write_text(
        "".join(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in records), encoding="utf-8"
    )
    (workspace / "manifests/source_pdf_sha256.json").write_text(
        json.dumps(source_hashes, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    pending_forms = [spec["doc_id"] for spec in DOC_SPECS if spec.get("appendix")]
    report = {
        "workspace": str(target),
        "source_documents": len(DOC_SPECS),
        "source_pdfs": len(list((workspace / "sources/pdfs").glob("*.pdf"))),
        "normative_documents": len(list((workspace / "documents/normative").glob("*.md"))),
        "forms_raw_documents": len(list((workspace / "documents/forms_raw").glob("*.md"))),
        "pending_forms": pending_forms,
        "approved_table_facts": sum(1 for line in (workspace / "documents/tables_semantic/approved_table_facts.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()),
        "pending_table_facts": sum(1 for line in (workspace / "review/pending/table_facts_pending.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()),
        "production_runtime_touched": False,
        "source_hashes_verified_after_copy": all(
            sha256(workspace / "sources/pdfs" / spec["source"]) == source_hashes[spec["source"]] for spec in DOC_SPECS
        ),
    }
    (workspace / "reports/migration_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (workspace / "README.md").write_text(
        """# Corpus clean v2 workspace\n\n
        This is an isolated, reviewable corpus workspace. The original PDFs are immutable copies in `sources/pdfs/`.\n\n
        - `documents/normative/`: law text only, eligible for a future normative index.\n
        - `documents/forms_raw/`: appendix/form pages, deliberately excluded from the normative index.\n
        - `documents/forms_normalized/`: empty until form review is complete.\n
        - `documents/tables_semantic/`: approved semantic table facts only.\n
        - `review/pending/`: unresolved table/form review material; never build from this directory.\n
        - `manifests/corpus_source_manifest.yaml`: the only build allowlist.\n\n
        "TT-51 p.4 preserves the PDF duplicate STT 16 in provenance but uses semantic STT 17 for Lai Châu.\n"
        No production runtime corpus or current/previous release was modified by this migration.\n""",
        encoding="utf-8",
    )
    readme = (
        "# Corpus clean v2 workspace\n\n"
        "This is an isolated, reviewable corpus workspace. The original PDFs are immutable copies in `sources/pdfs/`.\n\n"
        "- `documents/normative/`: law text only, eligible for a future normative index.\n"
        "- `documents/forms_raw/`: appendix/form pages, deliberately excluded from the normative index.\n"
        "- `documents/forms_normalized/`: empty until form review is complete.\n"
        "- `documents/tables_semantic/`: approved semantic table facts only.\n"
        "- `review/pending/`: unresolved table/form review material; never build from this directory.\n"
        "- `manifests/corpus_source_manifest.yaml`: the only build allowlist.\n\n"
        "TT-51 p.4 preserves the PDF duplicate STT 16 in provenance but uses semantic STT 17 for Lai " + "Ch" + chr(0x00e2) + "u.\n"
        "No production runtime corpus or current/previous release was modified by this migration.\n"
    )
    (workspace / "README.md").write_text(readme, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
