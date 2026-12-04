"""Build a conservative relation-locator review for the 56 held source scopes.

This is an audit receipt only. It does not approve sources, clear scopes, open
evaluation slots, admit data, or authorize training.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage

V3 = ROOT / "reports/train432-pretrain-v3"
OUT = V3 / "10-registered-effect-scope-review-v1"
MATRIX = V3 / "09-relation-scope-audit-v7/scope-relation-matrix.jsonl"
EFFECTS = ROOT / "data/laws/unified37/v1/relationships/legal-effects.jsonl"
DECLARED = ROOT / "data/laws/unified37/v1/relationships/declared-document-relations.jsonl"
REL_MANIFEST = ROOT / "data/laws/unified37/v1/relationships/manifest.json"
SOURCE_MANIFEST = ROOT / "data/laws/unified37/v1/source-manifest.json"

DOCS = {
    "ND-151-2024": {
        "selected_articles": [34],
        "official_record": "https://vanban.chinhphu.vn/?classid=1&docid=211956&pageid=27160",
        "official_pdf": "https://datafiles.chinhphu.vn/cpp/files/vbpq/2024/12/151-cp.signed.pdf",
        "amendment_sources": ["ND-184-2025", "ND-236-2026", "ND-319-2026"],
        "official_review": "Original ND151 official signed PDF downloaded and SHA-256 matched to corpus source; amendment records identified, but full official target-locator review remains pending.",
    },
    "ND-158-2024": {
        "selected_articles": [31, 33, 38, 48, 52, 58, 75],
        "official_record": "https://vanban.chinhphu.vn/?classid=1&docid=212082&pageid=27160&typegroupid=4",
        "official_pdf": "https://datafiles.chinhphu.vn/cpp/files/vbpq/2024/12/158_2024_nd-cp_18122024-signed.pdf",
        "amendment_sources": ["ND-218-2026"],
        "official_review": "Original ND158 official signed PDF downloaded and SHA-256 matched to corpus source; amendment record identified, but full official target-locator review remains pending.",
    },
    "TT-73-2024-BCA": {
        "selected_articles": [11, 16, 17, 19, 21, 26, 27, 32],
        "official_record": "https://congbao.chinhphu.vn/van-ban/thong-tu-so-73-2024-tt-bca-43336/53041.htm",
        "official_pdf": "https://congbao.chinhphu.vn/tai-ve-van-ban-so-73-2024-tt-bca-43336-53041?format=pdf",
        "amendment_sources": ["TT-13-2025-BCA"],
        "official_review": "Official Gazette full text and TT13 amendment section reviewed. TT13's direct/phrase targets are Articles 6, 7, 10, 24, 25, 29 and 30; none overlap the selected reserve articles. This closes only the bounded TT13-to-selected-article locator check.",
    },
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def locator_articles(value: str) -> set[str]:
    """Read Vietnamese 'Điều N' locator numbers without relying on mojibake regexes."""
    result: set[str] = set()
    markers = ("\u0110i\u1ec1u", "\u0111i\u1ec1u")
    for marker in markers:
        pos = 0
        while True:
            pos = value.find(marker, pos)
            if pos < 0:
                break
            j = pos + len(marker)
            while j < len(value) and (value[j].isspace() or value[j] in ":./"):
                j += 1
            k = j
            while k < len(value) and value[k].isdigit():
                k += 1
            if k > j:
                result.add(value[j:k])
            pos += len(marker)
    return result


def main() -> None:
    if OUT.exists():
        raise ValueError(f"immutable_output_exists:{OUT}")

    rows = [r for r in load_jsonl(MATRIX) if r.get("instrument_id") in DOCS]
    expected = {"ND-151-2024": 5, "ND-158-2024": 33, "TT-73-2024-BCA": 18}
    counts = Counter(r["instrument_id"] for r in rows)
    if dict(counts) != expected:
        raise ValueError(f"unexpected_scope_counts:{dict(counts)}")

    effect_rows = load_jsonl(EFFECTS)
    declared_rows = load_jsonl(DECLARED)
    reviewed = []
    by_doc: dict[str, dict] = {}
    for doc_id, config in DOCS.items():
        selected = {str(n) for n in config["selected_articles"]}
        edges = [e for e in effect_rows if e.get("target_doc") == doc_id]
        direct: dict[str, list[dict]] = defaultdict(list)
        unlocated = []
        whole = []
        targets_by_source: dict[str, set[str]] = defaultdict(set)
        for e in edges:
            locators = []
            for key in ("target_provision", "target_provisions"):
                value = e.get(key)
                if isinstance(value, str) and value.strip():
                    locators.append(value.strip())
                elif isinstance(value, list):
                    locators.extend(v.strip() for v in value if isinstance(v, str) and v.strip())
            if e.get("scope_kind") == "whole_instrument":
                whole.append(e)
            if not locators and not e.get("target_inventory_complete"):
                unlocated.append(e)
            for locator in locators:
                for article in locator_articles(locator):
                    targets_by_source[str(e.get("source_doc"))].add(article)
                    if article in selected:
                        direct[article].append({
                            "edge_id": e.get("edge_id", e.get("record_id")),
                            "source_doc": e.get("source_doc"),
                            "operation": e.get("operation"),
                            "source_provision": e.get("source_provision"),
                            "target_locator": locator,
                            "effective_from": e.get("effective_from"),
                        })

        doc_scopes = []
        for row in rows:
            if row["instrument_id"] != doc_id:
                continue
            article = str(row.get("article") or "")
            doc_scopes.append({
                "scope_id": row["scope_id"],
                "article": article,
                "clause": row.get("clause"),
                "component_id": row.get("component_id"),
                "scope_digest": row.get("scope_digest"),
                "bounded_exposure_gate": row.get("bounded_exposure_gate"),
                "pdf_locator_gate": row.get("pdf_locator_gate"),
                "registered_exact_article_effects": direct.get(article, []),
                "evaluation_authorized": False,
            })

        overlapping_articles = sorted(a for a, matches in direct.items() if matches)
        by_doc[doc_id] = {
            "selected_articles": config["selected_articles"],
            "scope_count": len(doc_scopes),
            "registered_targeted_article_count_by_source": {
                source: sorted(articles, key=lambda x: int(x))
                for source, articles in sorted(targets_by_source.items())
            },
            "selected_article_overlap_in_registered_effects": overlapping_articles,
            "registered_unlocated_effect_count": len(unlocated),
            "registered_whole_instrument_effect_count": len(whole),
            "official_review_note": config["official_review"],
            "official_original_record_url": config["official_record"],
            "official_original_pdf_url": config["official_pdf"],
            "known_amendment_sources": config["amendment_sources"],
            "scope_rows": doc_scopes,
        }

    # TT13's official Gazette target inventory is independently checked against
    # the selected TT73 articles. The two Government decrees remain registry-only.
    tt13_targets = {"6", "7", "10", "24", "25", "29", "30"}
    tt73_selected = {str(n) for n in DOCS["TT-73-2024-BCA"]["selected_articles"]}
    tt13_overlap = sorted(tt13_targets & tt73_selected, key=int)
    if tt13_overlap:
        raise ValueError(f"unexpected_tt13_selected_article_overlap:{tt13_overlap}")

    registered_overlap = sorted({
        doc for doc, data in by_doc.items()
        if data["selected_article_overlap_in_registered_effects"]
    })
    if registered_overlap:
        decision = "HOLD_REGISTERED_EFFECT_TARGET_OVERLAP_REQUIRES_SCOPE_ADJUDICATION"
    else:
        decision = "PARTIAL_NO_REGISTERED_EXACT_ARTICLE_OVERLAP_SOURCE_CLOSURE_PENDING"

    report = {
        "schema": "train432-registered-effect-scope-review-v1",
        "as_of_date": "2026-11-05",
        "decision": decision,
        "summary": {
            "reviewed_scope_count": len(rows),
            "by_instrument_scope_count": dict(sorted(counts.items())),
            "registered_exact_article_overlap_count": sum(
                len(d["selected_article_overlap_in_registered_effects"]) for d in by_doc.values()
            ),
            "tt13_official_gazette_selected_article_overlap": tt13_overlap,
            "source_authority_assessed_for_bundle": False,
            "evaluation_authorized": False,
            "model_training_authorized": False,
        },
        "instruments": by_doc,
        "official_amendment_records": [
            {"source_doc": "ND-184-2025", "official_record_url": "https://vanban.chinhphu.vn/?classid=1&docid=214457&orggroupid=2&pageid=27160", "effective_from": "2025-07-01", "target_review": "registry_only_for_this_audit"},
            {"source_doc": "ND-236-2026", "official_record_url": "https://vanban.chinhphu.vn/?classid=0&docid=218618&pageid=27160", "official_pdf_url": "https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/6/236-ndcp.signed.pdf", "official_pdf_sha256": "7b89809792cc3656209b272918a2cd85f5997b3f84caf85a45868646661c9d4a", "effective_from": "2026-07-01", "target_review": "registry_only_for_this_audit"},
            {"source_doc": "ND-319-2026", "official_record_url": "https://vanban.chinhphu.vn/?classid=0&docid=219202&pageid=27160", "official_pdf_url": "https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/8/319_2026_nd-cp_13082026-signed.signed.pdf", "official_pdf_sha256": "064c84ed8858cc0bfeff27c8512d09253fc2e8f91828ef63433116772c67dda4", "effective_from": "2027-07-01", "target_review": "registry_only_for_this_audit"},
            {"source_doc": "ND-218-2026", "official_record_url": "https://vanban.chinhphu.vn/?amp=&docid=218537&pageid=27160", "official_pdf_url": "https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/6/218-ndcp.signed.pdf", "official_pdf_sha256": "5dc73f63af285c3f7ec9c707922d31d7070c50d83153121e26ab10fb85d4d8d3", "effective_from": "2026-08-10", "target_review": "registry_only_for_this_audit"},
            {"source_doc": "TT-13-2025-BCA", "official_record_url": "https://vanban.bocongan.gov.vn/co-so-du-lieu-van-ban/thong-tu-sua-doi-bo-sung-mot-so-dieu-cua-cac-thong-tu-quy-dinh-ve-trat-tu-an-toan-giao-thong-duong-bo-duong-sat-va-duong-thuy-noi-dia-1245", "official_gazette_pdf_url": "https://congbao.chinhphu.vn/tai-ve-van-ban-so-13-2025-tt-bca-44372-55293?format=pdf", "effective_from": "2025-03-01", "complete_direct_target_articles_reviewed": [6, 7, 10, 24, 25, 29, 30], "review_basis": "official Gazette searchable text, Article 11 amendment section", "target_review": "bounded_official_review_pass_for_selected_articles"},
        ],
        "limitations": [
            "No exact registered target on an article is only a bounded registry result, not proof that no legal effect exists.",
            "ND184/ND236/ND319 and ND218 target inventories were not independently re-reviewed page-by-page from their official PDFs in this receipt.",
            "The unified37 source manifest still marks source approval and current legal validity as not assessed.",
            "TT13 official Gazette review clears only its exact direct/phrase-target overlap with these selected TT73 articles; it does not certify the full corpus or current status.",
            "No scope disposition, question, split, label, admission, evaluation permission, or training permission is changed.",
        ],
        "evaluation_authorized": False,
        "model_training_authorized": False,
        "provider_calls": 0,
    }
    write_stage(
        OUT,
        {"registered-effect-scope-review.json": report},
        schema=report["schema"],
        inputs=[MATRIX, EFFECTS, DECLARED, REL_MANIFEST, SOURCE_MANIFEST],
        passed=False,
    )
    print(json.dumps({"output": str(OUT), "decision": decision, "summary": report["summary"]}, ensure_ascii=True, sort_keys=True))


if __name__ == "__main__":
    main()
