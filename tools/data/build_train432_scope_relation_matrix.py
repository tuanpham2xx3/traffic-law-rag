"""Create a conservative, source-relative relation-obligation matrix for held scopes.

This is a read-only audit derivative. It never clears a scope or authorizes evaluation.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage

V3 = ROOT / "reports/train432-pretrain-v3"
OUT = V3 / "09-relation-scope-audit-v7"
PACKETS = V3 / "07-held-scope-exposure-screen-v1/review-packets.jsonl"
DISPOSITIONS = V3 / "07-held-scope-exposure-review-verification-e3334381366a/scope-dispositions.jsonl"
PDF_BINDINGS = V3 / "08-pdf-binding-feasibility-v1/scope-pdf-bindings.jsonl"
LEGAL_EFFECTS = ROOT / "data/laws/unified37/v1/relationships/legal-effects.jsonl"
DECLARED = ROOT / "data/laws/unified37/v1/relationships/declared-document-relations.jsonl"
REL_MANIFEST = ROOT / "data/laws/unified37/v1/relationships/manifest.json"
SOURCE_MANIFEST = ROOT / "data/laws/unified37/v1/source-manifest.json"
SOURCE_FILES = ROOT / "reports/missing12-source-revision-bundle-v2/source-files.jsonl"
SOURCE_BUNDLE_MANIFEST = ROOT / "reports/missing12-source-revision-bundle-v2/manifest.json"
EXTERNAL_RELATIONS = V3 / "09-official-relation-discovery-v1/ND166-2024-superseded-by-ND89-2026.json"
ND238_IMPACT = V3 / "09-official-relation-discovery-v2/ND238-ND168-scope-impact.json"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def relation_for_scope(scope: dict, edges: list[dict]) -> tuple[str, list[dict]]:
    doc = scope["instrument_id"]
    touching = [e for e in edges if e.get("target_doc") == doc or e.get("source_doc") == doc]
    targeting = [e for e in touching if e.get("target_doc") == doc]
    whole = [e for e in targeting if e.get("scope_kind") == "whole_instrument"]
    def target_locators(edge: dict) -> list[str]:
        values = []
        one = edge.get("target_provision")
        many = edge.get("target_provisions")
        if isinstance(one, str) and one.strip():
            values.append(one.strip())
        if isinstance(many, str) and many.strip():
            values.append(many.strip())
        elif isinstance(many, list):
            values.extend(v.strip() for v in many if isinstance(v, str) and v.strip())
        return values

    reviewed_pairs = {(e.get("source_doc"), e.get("target_doc")) for e in targeting
                      if e.get("target_inventory_complete") is True}
    unlocated = [e for e in targeting if not target_locators(e)
                 and (e.get("source_doc"), e.get("target_doc")) not in reviewed_pairs]
    exact_article = []
    article = str(scope.get("article") or "")
    for e in targeting:
        for locator in target_locators(e):
            # Relation records commonly store the exact locator in
            # target_provisions (plural). Do not treat those as document-only.
            import re
            articles = re.findall(r"Điều\s*(\d+[a-z]?)", locator, flags=re.IGNORECASE)
            if article and article in articles:
                exact_article.append(e)
                break
    if whole:
        gate = "HOLD_WHOLE_INSTRUMENT_EFFECT"
    elif unlocated:
        gate = "HOLD_TARGET_PROVISION_UNLOCATED"
    elif exact_article:
        gate = "HOLD_EXACT_ARTICLE_EFFECT_REQUIRES_SCOPE_REVIEW"
    elif targeting:
        gate = "NO_EXACT_ARTICLE_TARGET_IN_REGISTERED_EFFECTS_PENDING_SOURCE_APPROVAL"
    else:
        gate = "NO_REGISTERED_TARGET_EFFECT_FOUND_PENDING_SOURCE_APPROVAL"
    return gate, touching


def main() -> None:
    if OUT.exists():
        raise ValueError(f"immutable_output_exists:{OUT}")
    packets = {p["scope_id"]: p for p in load_jsonl(PACKETS)}
    dispositions = {r["scope_id"]: r for r in load_jsonl(DISPOSITIONS)}
    pdf = {r["scope_id"]: r for r in load_jsonl(PDF_BINDINGS)}
    reserve = [sid for sid, d in dispositions.items() if d["disposition"] == "NO_SHORTLISTED_TRAIN_FACT_EXPOSURE"]
    effects = load_jsonl(LEGAL_EFFECTS)
    declared = load_jsonl(DECLARED)
    nd166_edge = load_json(EXTERNAL_RELATIONS)
    nd238_report = load_json(ND238_IMPACT)
    external_edges = [nd166_edge, nd238_report["relationship_edge"]]
    edges = effects + declared + external_edges
    rows = []
    for sid in sorted(reserve):
        scope = packets[sid]["scope"]
        gate, touching = relation_for_scope(scope, edges)
        impacts = []
        for edge in touching:
            impacts.append({
                "edge_id": edge.get("edge_id", edge.get("record_id")),
                "source_doc": edge.get("source_doc"),
                "target_doc": edge.get("target_doc"),
                "operation": edge.get("operation"),
                "scope_kind": edge.get("scope_kind"),
                "source_provision": edge.get("source_provision"),
                "target_provision": edge.get("target_provision"),
                "target_provisions": edge.get("target_provisions"),
                "target_articles_reviewed": edge.get("target_articles_reviewed"),
                "target_inventory_complete": edge.get("target_inventory_complete", False),
                "effective_from": edge.get("effective_from") or (edge.get("evidence") or {}).get("effective_date"),
                "official_record_url": edge.get("official_record_url"),
                "official_pdf_url": edge.get("official_pdf_url"),
                "official_pdf_sha256": edge.get("official_pdf_sha256") or edge.get("source_pdf_sha256"),
                "source_resolution": edge.get("source_resolution"),
                "current_source_binding_verified": edge.get("current_source_binding_verified", False),
                "date_certified": edge.get("date_certified", False),
                "admitted": edge.get("admitted", False),
            })
        bind = pdf.get(sid)
        rows.append({
            "scope_id": sid,
            "scope_digest": packets[sid]["scope_digest"],
            "instrument_id": scope["instrument_id"],
            "family": scope["family"],
            "article": scope.get("article"),
            "clause": scope.get("clause"),
            "component_id": scope.get("component_id"),
            "bounded_exposure_gate": dispositions[sid]["disposition"],
            "component_screen": scope.get("exposure_family_screen"),
            "source_scope_gate": gate,
            "relation_records_touching_document": len(touching),
            "targeting_relation_count": sum(e.get("target_doc") == scope["instrument_id"] for e in touching),
            "relation_impacts": impacts,
            "pdf_locator_gate": bind.get("locator_gate") if bind else "MISSING",
            "evaluation_authorized": False,
            "train_admitted": False,
            "current_legal_validity_certified": False,
        })
    summary = {
        "schema": "train432-scope-relation-obligation-matrix-v3",
        "scopes": len(rows),
        "by_source_relation_gate": dict(Counter(r["source_scope_gate"] for r in rows)),
        "by_instrument": {
            doc: {
                "scope_count": sum(r["instrument_id"] == doc for r in rows),
                "relation_gate_counts": dict(Counter(r["source_scope_gate"] for r in rows if r["instrument_id"] == doc)),
                "component_ids": sorted({r["component_id"] for r in rows if r["instrument_id"] == doc}),
            }
            for doc in sorted({r["instrument_id"] for r in rows})
        },
        "pdf_bound_scopes": sum(r["pdf_locator_gate"] == "PASS_EXACT_SOURCE_HASH_AND_PDF_PAGE_BOUNDS" for r in rows),
        "component_screen_pass": sum(r["component_screen"] == "PASS_CURRENT_COMPONENT_SCREEN" for r in rows),
        "source_bundle_manifest_passed": load_json(SOURCE_BUNDLE_MANIFEST).get("passed"),
        "source_bundle_authority_assessed": load_json(SOURCE_BUNDLE_MANIFEST).get("source_approval_assessed", False),
        "externally_reviewed_relation_edges": [
            {k: edge.get(k) for k in ["source_doc", "target_doc", "operation", "scope_kind", "effective_from",
                                      "official_record_url", "official_pdf_url", "official_pdf_sha256", "physical_pdf_page",
                                      "source_provision", "target_inventory_complete", "target_articles_reviewed",
                                      "reviewed_physical_pdf_pages"]}
            for edge in external_edges
        ],
        "evaluation_authorized": False,
        "model_training_authorized": False,
        "model_trained": False,
        "decision": "FEASIBILITY_NOT_CLOSED_SOURCE_APPROVAL_AND_OTHER_RELATION_CLOSURE_REMAIN_UNRESOLVED",
        "limits": [
            "No registered edge is not proof that no amendment or repeal exists.",
            "Exact locator fields in target_provisions (plural) are parsed; exact-article matches still require scope review.",
            "A document-level declared relation is narrowed only when a source-bound complete locator inventory covers that exact source-target pair.",
            "PDF hash/page binding proves locator integrity only; it does not approve official-source authority or current legal validity.",
            "No scope, evaluation slot, question, label, split, or training permission is changed by this audit.",
        ],
    }
    report = {
        "summary": summary,
        "recommendation": (
            "Do not replace the 14 held rows yet. The ND-238/2026 amendment's full provision-target inventory has been checked against its signed PDF and shows no direct overlap with the 28 held ND-168 scopes (Articles 9 and 15). "
            "The ND-166/2024 repeal by ND-89/2026 and TT-12 whole-instrument effect remain explicit holds. Other candidates still need source-authority and relation-closure review; this matrix does not authorize evaluation."
        ),
    }
    inputs = [PACKETS, DISPOSITIONS, PDF_BINDINGS, LEGAL_EFFECTS, DECLARED, REL_MANIFEST,
              EXTERNAL_RELATIONS, ND238_IMPACT,
              SOURCE_MANIFEST, SOURCE_FILES, SOURCE_BUNDLE_MANIFEST]
    write_stage(OUT, {"scope-relation-matrix.jsonl": rows, "summary.json": report},
                schema=summary["schema"], inputs=inputs, passed=True)
    print(json.dumps({"output": str(OUT), "decision": summary["decision"],
                      "by_source_relation_gate": summary["by_source_relation_gate"],
                      "evaluation_authorized": summary["evaluation_authorized"]},
                     ensure_ascii=True, sort_keys=True))


if __name__ == "__main__":
    main()
