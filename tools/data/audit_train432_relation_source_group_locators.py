"""Compare explicit target-article locators in operative amendment text to source_group metadata.

Read-only diagnostic. A disagreement is a HOLD signal, not automatic source correction.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl

EFFECTS = ROOT / "data/laws/unified37/v1/relationships/legal-effects.jsonl"
DOCS = {"ND-151-2024", "ND-158-2024", "ND-166-2024", "ND-168-2024", "TT-12-2025-BCA", "TT-73-2024-BCA"}


def explicit_target_article(quote: str) -> str | None:
    """Read only the amendment instruction, excluding its new quoted replacement text."""
    text = " ".join(quote.split())
    # Find the first operative instruction, then inspect only its lead-in.
    starts = [m.start() for m in re.finditer(r"(?:sửa đổi|bãi bỏ|bổ sung|thay thế)", text, flags=re.I)]
    if not starts:
        return None
    tail = text[starts[0]:]
    cut = len(tail)
    for marker in ("như sau", '“', '"', "‘"):
        at = tail.lower().find(marker.lower())
        if at >= 0:
            cut = min(cut, at)
    lead = tail[:cut]
    matches = list(re.finditer(r"Điều\s*(\d+[a-z]?)", lead, flags=re.I))
    return matches[-1].group(1) if matches else None


def group_article(group: str | None, target_doc: str | None) -> str | None:
    if not group or not target_doc or not group.startswith(target_doc + "::dieu_"):
        return None
    return group.split("::dieu_", 1)[1].split("::", 1)[0]


def main() -> None:
    rows = []
    for edge in load_jsonl(EFFECTS):
        if edge.get("target_doc") not in DOCS:
            continue
        inferred = explicit_target_article(edge.get("operative_quote") or "")
        grouped = group_article(edge.get("source_group"), edge.get("target_doc"))
        if inferred and grouped and inferred != grouped:
            state = "HOLD_EXPLICIT_LOCATOR_DISAGREES_WITH_SOURCE_GROUP"
        elif inferred:
            state = "EXPLICIT_TARGET_LOCATOR_MATCHES_GROUP" if grouped else "EXPLICIT_TARGET_LOCATOR_NO_TARGET_GROUP"
        else:
            state = "NO_EXPLICIT_TARGET_LOCATOR_IN_STORED_OPERATIVE_QUOTE"
        rows.append({
            "edge_id": edge.get("edge_id"), "source_doc": edge.get("source_doc"),
            "target_doc": edge.get("target_doc"), "operation": edge.get("operation"),
            "scope_kind": edge.get("scope_kind"), "source_provision": edge.get("source_provision"),
            "target_provision": edge.get("target_provision"), "source_group": edge.get("source_group"),
            "source_group_article": grouped, "explicit_article_in_operative_quote": inferred,
            "locator_audit": state, "effective_from": edge.get("effective_from"),
            "physical_pages": edge.get("physical_pages"), "operative_quote": edge.get("operative_quote"),
        })
    by_doc = {}
    for doc in sorted(DOCS):
        subset = [r for r in rows if r["target_doc"] == doc]
        by_doc[doc] = {"edges": len(subset), "audit_counts": dict(Counter(r["locator_audit"] for r in subset)),
                       "mismatches": [r["edge_id"] for r in subset if r["locator_audit"] == "HOLD_EXPLICIT_LOCATOR_DISAGREES_WITH_SOURCE_GROUP"],
                       "unlocated_count": sum(r["locator_audit"] == "NO_EXPLICIT_TARGET_LOCATOR_IN_STORED_OPERATIVE_QUOTE" for r in subset)}
    result = {"schema": "train432-relation-source-group-locator-audit-v1", "edges": len(rows),
              "by_target_document": by_doc,
              "limits": ["String parsing is only a diagnostic of stored metadata.",
                         "A mismatch or missing locator must be checked against the official signed amendment PDF and exact target edition.",
                         "This audit does not adjudicate legal effects, change registry records, or authorize evaluation/training."]}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    # Rows can be saved by a separate immutable producer after method review; this diagnostic is stdout-only.


if __name__ == "__main__":
    main()
