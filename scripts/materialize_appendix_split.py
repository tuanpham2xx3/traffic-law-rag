"""Materialize reviewed OCR documents into normative and form-only views.

The appendix inventory is the authority for page boundaries.  Form/certificate
pages are kept for audit but excluded from the normative view used to build
legal chunks.  Normative/reference appendices remain with the legal document.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any


PAGE_RE = re.compile(r"<!--\s*tc_page:\s*(?P<page>\d+)\s+method:\s*(?P<method>[^>]+)-->\s*")
FORM_CLASSES = {"attached_form", "certificate_template", "checklist_template", "layout_artifact"}


def normalize_normative_structure(text: str) -> str:
    """Normalize equivalent Markdown styling so legal headings stay parseable."""

    return re.sub(r"(?m)^\*\*(Điều\s+\d+\..*?)\*\*[ \t]*$", r"## \1", text)


def set_normative_approval(text: str, approved: bool) -> str:
    if not approved:
        return text
    if "allowed_for_normative_index:" in text[:4000]:
        return re.sub(r"(?m)^allowed_for_normative_index:\s*.*$", "allowed_for_normative_index: true", text, count=1)
    return text.replace("\n---\n", "\nallowed_for_normative_index: true\n---\n", 1)


def split_document(text: str, form_pages: set[int]) -> tuple[str, str, list[int]]:
    matches = list(PAGE_RE.finditer(text))
    if not matches:
        raise ValueError("document has no tc_page markers")
    header = text[: matches[0].start()].rstrip()
    normative: list[str] = [header]
    forms: list[str] = [header]
    observed: list[int] = []
    for index, match in enumerate(matches):
        page = int(match.group("page"))
        observed.append(page)
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        block = text[match.start() : end].strip()
        (forms if page in form_pages else normative).append(block)
    render = lambda parts: "\n\n".join(part for part in parts if part).rstrip() + "\n"
    return render(normative), render(forms), observed


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--approve-normative", action="store_true")
    args = parser.parse_args()

    index = json.loads(args.index.read_text(encoding="utf-8"))
    candidates = [json.loads(line) for line in args.inventory.read_text(encoding="utf-8").splitlines() if line.strip()]
    pages_by_doc: dict[str, set[int]] = defaultdict(set)
    inventory_by_doc: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for candidate in candidates:
        doc_id = str(candidate.get("parent_doc_id") or "")
        inventory_by_doc[doc_id].append(candidate)
        if candidate.get("decision") == "accepted" and candidate.get("predicted_class") in FORM_CLASSES:
            pages_by_doc[doc_id].update(range(int(candidate["page_start"]), int(candidate["page_end"]) + 1))

    normative_root = args.out / "documents" / "normative"
    forms_root = args.out / "documents" / "forms_raw"
    normative_root.mkdir(parents=True, exist_ok=True)
    forms_root.mkdir(parents=True, exist_ok=True)
    manifest: list[dict[str, Any]] = []
    form_manifest: list[dict[str, Any]] = []
    for row in index.get("documents", []):
        doc_id = str(row["doc_id"])
        source = Path(str(row["candidate"]))
        text = source.read_text(encoding="utf-8")
        normative, forms, observed = split_document(text, pages_by_doc.get(doc_id, set()))
        normative = normalize_normative_structure(normative)
        normative = set_normative_approval(normative, args.approve_normative)
        (normative_root / f"{doc_id}.md").write_text(normative, encoding="utf-8")
        if pages_by_doc.get(doc_id):
            (forms_root / f"{doc_id}.md").write_text(forms, encoding="utf-8")
        manifest.append({
            "doc_id": doc_id,
            "source": str(source).replace("\\", "/"),
            "page_count": len(observed),
            "normative_pages": [page for page in observed if page not in pages_by_doc.get(doc_id, set())],
            "form_pages": sorted(pages_by_doc.get(doc_id, set())),
            "appendix_candidates": len(inventory_by_doc.get(doc_id, [])),
        })
        for candidate in inventory_by_doc.get(doc_id, []):
            if candidate.get("decision") != "accepted" or candidate.get("predicted_class") not in FORM_CLASSES:
                continue
            form_manifest.append({
                "form_id": candidate["candidate_id"],
                "parent_doc_id": doc_id,
                "content_class": candidate["predicted_class"],
                "appendix_label": candidate.get("appendix_label"),
                "heading_raw": candidate.get("heading_raw"),
                "page_start": candidate["page_start"],
                "page_end": candidate["page_end"],
                "legal_authority_source": "parent_document",
                "effective_status": "inherited_unverified",
                "embedding_eligible": False,
                "review_status": candidate.get("review_status", "needs_manual_review"),
            })
    (args.out / "split_manifest.json").write_text(
        json.dumps({"documents": manifest}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (forms_root / "form_manifest.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in form_manifest), encoding="utf-8"
    )
    print(json.dumps({
        "documents": len(manifest),
        "normative_pages": sum(len(row["normative_pages"]) for row in manifest),
        "form_pages": sum(len(row["form_pages"]) for row in manifest),
        "form_candidates": len(form_manifest),
        "out": str(args.out),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
