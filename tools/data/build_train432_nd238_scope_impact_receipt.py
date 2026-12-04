"""Bind the ND-238/2026 amendment inventory to the held ND-168 scopes.

This is a source-relative locator receipt. It does not approve legal authority,
current status beyond the stated effective clause, evaluation, or training.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage

V3 = ROOT / "reports/train432-pretrain-v3"
OUT = V3 / "09-official-relation-discovery-v2"
PDF = ROOT / "data/laws/unified37/v1/sources/pdfs/f132e2e941d4b0d704b9790b65dc451c8642062624030cfc24f7c8186f5d7d21.pdf"
MARKDOWN = ROOT / "data/laws/unified37/v1/sources/markdown/ND-238-2026.md"
DECLARED = ROOT / "data/laws/unified37/v1/relationships/declared-document-relations.jsonl"
PACKETS = V3 / "07-held-scope-exposure-screen-v1/review-packets.jsonl"
PDF_BINDINGS = V3 / "08-pdf-binding-feasibility-v1/scope-pdf-bindings.jsonl"
DISPOSITIONS = V3 / "07-held-scope-exposure-review-verification-e3334381366a/scope-dispositions.jsonl"

ARTICLE19_TARGETS = {
    1: [6], 2: [6, 7, 8], 3: [6, 7, 8], 4: [6, 8], 5: [14],
    6: [20, 21], 7: [26], 8: [47], 9: [53], 10: [6],
    11: [3, 13, 18, 21, 26, 32, 40, 48], 12: [32], 13: [47],
    14: [48], 15: [53], 16: [55], 17: [32],
}
ARTICLE_HEADINGS_TARGETS = [3, 6, 13, 14, 17, 18, 20, 21, 26, 29, 32,
                            41, 42, 43, 44, 46, 50, 53]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    if OUT.exists():
        raise ValueError(f"immutable_output_exists:{OUT}")
    text = MARKDOWN.read_text(encoding="utf-8")
    article19 = text.split("## Điều 19.", 1)[1].split("## Điều 20.", 1)[0]
    article19_items = {int(n): body for n, body in re.findall(r"(?m)^(\d+)\.\s+(.+?)(?=^\d+\.\s+|\Z)", article19, flags=re.S)}
    if sorted(article19_items) != list(range(1, 18)):
        raise ValueError("article19_items_not_complete_1_to_17")

    scopes = []
    pdf_bindings = {r["scope_id"]: r for r in load_jsonl(PDF_BINDINGS)}
    reserve_ids = {r["scope_id"] for r in load_jsonl(DISPOSITIONS)
                   if r.get("disposition") == "NO_SHORTLISTED_TRAIN_FACT_EXPOSURE"}
    for packet in load_jsonl(PACKETS):
        scope = packet["scope"]
        if scope["instrument_id"] == "ND-168-2024" and scope["scope_id"] in reserve_ids:
            scopes.append({
                "scope_id": scope["scope_id"], "article": int(scope["article"]),
                "family": scope["family"], "component_id": scope["component_id"],
                "scope_digest": packet["scope_digest"],
                "pdf_binding": pdf_bindings[scope["scope_id"]]["locator_gate"],
            })
    if len(scopes) != 28:
        raise ValueError(f"expected_28_nd168_scopes_got_{len(scopes)}")

    changed = set(ARTICLE_HEADINGS_TARGETS)
    for targets in ARTICLE19_TARGETS.values():
        changed.update(targets)
    selected_articles = sorted({row["article"] for row in scopes})
    overlaps = sorted(set(selected_articles) & changed)
    if overlaps:
        raise ValueError(f"unexpected_selected_scope_overlap:{overlaps}")

    declared_rows = [json.loads(line) for line in DECLARED.read_text(encoding="utf-8").splitlines() if line.strip()]
    source_edge = next((r for r in declared_rows if r.get("source_doc") == "ND-238-2026"
                        and r.get("target_doc") == "ND-168-2024"), None)
    if not source_edge:
        raise ValueError("declared_nd238_to_nd168_edge_missing")

    import fitz
    doc = fitz.open(PDF)
    if doc.page_count != 14:
        raise ValueError(f"unexpected_pdf_page_count:{doc.page_count}")

    target_rows = []
    for article in ARTICLE_HEADINGS_TARGETS:
        target_rows.append({"target_article": article, "locator_source": "amendment_article_heading",
                            "source_provision": f"Điều {article} của Nghị định 238/2026/NĐ-CP"})
    for item, articles in sorted(ARTICLE19_TARGETS.items()):
        for article in articles:
            target_rows.append({"target_article": article, "locator_source": "article_19_item",
                                "source_provision": f"Điều 19 khoản {item} của Nghị định 238/2026/NĐ-CP"})

    inventory_edge = {
        "edge_id": "official-inventory:ND-238-2026:amends:ND-168-2024",
        "source_doc": "ND-238-2026", "target_doc": "ND-168-2024",
        "operation": "amends", "scope_kind": "complete_article_locator_inventory",
        "target_provisions": [f"Điều {n}" for n in sorted(changed)],
        "target_articles_reviewed": sorted(changed),
        "target_inventory_complete": True,
        "effective_from": "2026-08-15",
        "source_pdf_sha256": sha(PDF), "source_markdown_sha256": sha(MARKDOWN),
        "official_record_url": "https://vanban.chinhphu.vn/?classid=0&docid=218613&pageid=27160",
        "official_pdf_url": "https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/7/238-ndcp.signed.pdf",
        "reviewed_physical_pdf_pages": list(range(1, 14)),
        "effective_date_source": {"provision": "Điều 20 khoản 1", "physical_pdf_page": 13,
                                  "quote": "Nghị định này có hiệu lực thi hành từ ngày 15 tháng 8 năm 2026."},
        "article19_inventory": ARTICLE19_TARGETS,
        "article_heading_inventory": ARTICLE_HEADINGS_TARGETS,
        "review_method": "Read OCR locators for every amendment unit; visually compared physical PDF pages 1-13, including all amendment headings and Article 19 locator list.",
        "scope_review": {
            "selected_scope_count": len(scopes), "selected_articles": selected_articles,
            "changed_articles": sorted(changed), "overlap_articles": overlaps,
            "direct_effect_on_selected_scopes": False,
        },
        "limitations": [
            "This closes only the ND-238/2026-to-ND-168/2024 provision-locator question for the 28 listed scopes.",
            "It does not certify whole-corpus source authority/current validity, other amendment sources, evaluation isolation, or training readiness.",
            "The source-bundle source_approval remains not assessed; no evaluation slot is authorized.",
        ],
        "evaluation_authorized": False, "train_admitted": False,
    }
    report = {
        "schema": "train432-nd238-nd168-scope-impact-v1",
        "decision": "PASS_NO_DIRECT_ND238_TARGET_OVERLAP_FOR_28_HELD_ND168_SCOPES_SOURCE_APPROVAL_STILL_PENDING",
        "relationship_edge": inventory_edge,
        "declared_edge_digest": hashlib.sha256(json.dumps(source_edge, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest(),
        "scope_rows": scopes, "target_locator_rows": target_rows,
        "counts": {"held_nd168_scopes": len(scopes), "selected_articles": selected_articles,
                   "nd238_changed_article_count": len(changed), "scope_article_overlap_count": len(overlaps)},
        "evaluation_authorized": False, "model_training_authorized": False,
    }
    write_stage(OUT, {"ND238-ND168-scope-impact.json": report}, schema=report["schema"],
                inputs=[PDF, MARKDOWN, DECLARED, PACKETS, PDF_BINDINGS, DISPOSITIONS], passed=True)
    print(json.dumps({"output": str(OUT), "decision": report["decision"], "counts": report["counts"]},
                     ensure_ascii=True, sort_keys=True))


if __name__ == "__main__":
    main()
