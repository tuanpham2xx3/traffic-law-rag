"""Build a narrow, source-relative closure receipt for the 14 exposed eval rows.

This does not certify current law or close the global legal-relations graph.
It pins exact original editions, known provision-level incoming effects, the
all-TRAIN candidate screen, and the reviewed replacement scopes only.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from tools.data.all33_answer_units import ROOT

BASE = ROOT / "reports/train432-pretrain-v3"
OUT = ROOT / "reports/train432-ready-to-train-v1/01-source-effect-closure"
PACKETS = BASE / "11-reserve-alltrain-secondary-screen-v3/review-packets.jsonl"
SOURCE_IDENTITY = BASE / "12-official-source-identity-v2/receipt.json"
LOCATOR_REVIEW = BASE / "10-registered-effect-scope-review-v2/registered-effect-scope-review.json"
ND238_IMPACT = BASE / "09-official-relation-discovery-v2/ND238-ND168-scope-impact.json"
RELATION_MATRIX = BASE / "09-relation-scope-audit-v7/scope-relation-matrix.jsonl"

ROWS = [
    ("eval-scope::07f8334ca12b090fe467c63c", "validation", "NO_DIRECT_TT13_TARGET", "TT-13-2025-BCA"),
    ("eval-scope::760b950002116cf93cec1f28", "validation", "NO_DIRECT_TT13_TARGET", "TT-13-2025-BCA"),
    ("eval-scope::07a0321008cb0fb30c8495a7", "validation", "NO_DIRECT_TT13_TARGET", "TT-13-2025-BCA"),
    # Source OCR put the printed page number 29 into the words "thời gian, tuyến".
    # PDF pages 28-29 visually confirm the original phrase and the correction.
    ("eval-scope::fbb3af18d556877aa01f6493", "validation", "NO_DIRECT_TT13_TARGET", "TT-13-2025-BCA"),
    ("eval-scope::e86cac33b6dba81cc8f45486", "validation", "NO_DIRECT_ND151_ARTICLE34_TARGET", "ND-184-2025;ND-236-2026;ND-319-2026"),
    ("eval-scope::822a0199b62eda747f82b9f9", "validation", "NO_DIRECT_ND151_ARTICLE34_TARGET", "ND-184-2025;ND-236-2026;ND-319-2026"),
    ("eval-scope::6511666ea0a60c494ac360d7", "validation", "NO_DIRECT_ND218_TARGET", "ND-218-2026"),
    ("eval-scope::f0f648fb70b9d9ba1b1e6465", "validation", "NO_DIRECT_ND218_TARGET", "ND-218-2026"),
    ("eval-scope::f96dc1c1c1c56b1d4c6fe62f", "test", "NO_DIRECT_ND238_TARGET", "ND-238-2026"),
    ("eval-scope::ef142b2f61a5d10925538e79", "test", "NO_DIRECT_ND238_TARGET", "ND-238-2026"),
    ("eval-scope::dbfee7f80278bc73333700f4", "test", "NO_DIRECT_ND238_TARGET", "ND-238-2026"),
    ("eval-scope::e179f6cd9a19e6b78eee368a", "test", "NO_DIRECT_ND238_TARGET", "ND-238-2026"),
    ("eval-scope::c494ae44a086a836982bf9da", "test", "NO_DIRECT_ND238_TARGET", "ND-238-2026"),
    ("eval-scope::fb78363d070251e2a2a6d0b6", "test", "NO_DIRECT_ND238_TARGET", "ND-238-2026"),
]

# Decisions are constrained to the fact under review. Similar concepts remain
# recorded as related distinctions and are never described as globally absent.
ALIAS_NOTES = {
    "eval-scope::07f8334ca12b090fe467c63c": "Training neighbours concern equipment used for driver testing or emergency mobilization, not the required inventory of equipment assigned to a CSGT team in its management register.",
    "eval-scope::760b950002116cf93cec1f28": "Nearest passages concern return of civilian resources after emergency mobilization, incident-investigation workflow, and general incident duties; none requires this unit handover list and dual-signature register entry.",
    "eval-scope::07a0321008cb0fb30c8495a7": "Nearest passages concern technical equipment in exams, traffic duties, and recordkeeping elsewhere; none states recording receipt of technical-device violation outputs, signed handover, and storage in the administrative-violation file.",
    "eval-scope::fbb3af18d556877aa01f6493": "Nearest passages concern emergency mobilization triggers/resources. This scope asks the required fields and end-of-period rule for the written decision/plan; the PDF-bound page break correction removes OCR page number 29.",
    "eval-scope::e86cac33b6dba81cc8f45486": "TRAIN includes foreign-driver entry/document conditions and local monitoring. This clause separately requires convoy travel and a leading guide vehicle; not the same required fact.",
    "eval-scope::822a0199b62eda747f82b9f9": "TRAIN includes another Article 34 document condition and heavy-vehicle route permits. This clause is the approved routes/segments and allowed travel-time condition for the foreign vehicle; related topic, distinct fact.",
    "eval-scope::6511666ea0a60c494ac360d7": "TRAIN neighbours include retention periods for unrelated education/agency records and a general duty to manage transport apps. None is the app-provider duty to retain all transaction history for inspection for at least two years.",
    "eval-scope::f0f648fb70b9d9ba1b1e6465": "TRAIN neighbours concern government oversight of the transport app and driver training software. The selected fact is the app interaction constraint while the vehicle is moving.",
    "eval-scope::60115d6d2d72c87befe597e3": "TRAIN neighbours concern retention of different records and road-incident procedures. They do not require publishing a customer-complaint process and maintaining complaint records.",
    "eval-scope::f96dc1c1c1c56b1d4c6fe62f": "Nearest passages concern insurance limits, tracked-vehicle safeguards, and vehicle ownership. None is the fine and prohibited one-wheel riding behavior for bicycles/cyclomotors in this source edition.",
    "eval-scope::ef142b2f61a5d10925538e79": "Nearest passages concern cargo placement and professional-driver experience. The selected fact is group riding thresholds for bicycles/other rudimentary vehicles.",
    "eval-scope::dbfee7f80278bc73333700f4": "Nearest passages concern emergency transport, insurance, and passenger capacity of motor vehicles. They do not state the bicycle/cyclomotor/cyclo passenger-count rule and emergency-patient exception.",
    "eval-scope::e179f6cd9a19e6b78eee368a": "Nearest passages concern vehicle cargo and safety; none is the bicycle/cyclomotor umbrella/handheld-phone prohibition. The question will ask one narrow action from the source point.",
    "eval-scope::c494ae44a086a836982bf9da": "Nearest passages concern stopping on highways, traffic-incident duties, and oversized vehicles. None concerns a pushcart used as a mobile stall obstructing traffic.",
    "eval-scope::fb78363d070251e2a2a6d0b6": "TRAIN contains equipment-penalty passages for other vehicle classes. The selected source scope is specifically a rudimentary vehicle's missing horn/lights/reflectors and its penalty.",
}

EFFECT_NOTES = {
    "TT-73-2024-BCA": {
        "sources": ["TT-13-2025-BCA"],
        "receipt": "10-registered-effect-scope-review-v2/registered-effect-scope-review.json",
        "selected_articles": [11, 21, 26, 27],
        "known_effect_result": "The bounded official Gazette target inventory for TT13 lists Articles 6, 7, 10, 24, 25, 29, and 30; none of selected Articles 11, 21, 26, 27 is a direct target.",
    },
    "ND-151-2024": {
        "sources": ["ND-184-2025", "ND-236-2026", "ND-319-2026"],
        "receipt": "10-registered-effect-scope-review-v2/registered-effect-scope-review.json",
        "selected_articles": [34],
        "known_effect_result": "The reviewed locator inventories target other provisions (ND184 Articles 6-12, 25, 27, 33, 36; ND236 Articles 1, 9-12, 14, 17-27, 33, 35; ND319 Articles 1, 10-12, 27-29 plus named phrases); Article 34 is not listed.",
    },
    "ND-158-2024": {
        "sources": ["ND-218-2026"],
        "receipt": "10-registered-effect-scope-review-v2/registered-effect-scope-review.json",
        "selected_articles": [75],
        "known_effect_result": "The bounded official locator inventory for ND218 targets Articles 4-74 and 76 plus named forms/phrases; Article 75 is not a direct target.",
    },
    "ND-168-2024": {
        "sources": ["ND-238-2026"],
        "receipt": "09-official-relation-discovery-v2/ND238-ND168-scope-impact.json",
        "selected_articles": [9, 15],
        "known_effect_result": "The complete signed-PDF locator inventory checked in the ND238 impact receipt has no Article 9 or Article 15 target.",
    },
}


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build() -> dict[str, Any]:
    packets = {r["scope_id"]: r for r in (json.loads(x) for x in PACKETS.read_text(encoding="utf-8").splitlines())}
    official = json.loads(SOURCE_IDENTITY.read_text(encoding="utf-8"))
    official_by_doc = {r["instrument_id"]: r for r in official["records"]}
    selected: list[dict[str, Any]] = []
    for scope_id, split, effect_gate, effect_sources in ROWS:
        packet = packets[scope_id]
        scope = packet["scope"]
        doc = scope["instrument_id"]
        pdf_record = official_by_doc[doc]
        if scope.get("exposure_family_screen") != "PASS_CURRENT_COMPONENT_SCREEN":
            raise ValueError(f"not exposure-screen PASS: {scope_id}")
        if scope.get("alias_review_status") != "PENDING_ALL_TRAIN_SEMANTIC_COMPARISON":
            raise ValueError(f"unexpected alias state: {scope_id}")
        if pdf_record.get("hash_match") is not True or pdf_record.get("corpus_pdf_sha256") != pdf_record.get("expected_official_pdf_sha256"):
            raise ValueError(f"official source identity failed: {doc}")
        note = ALIAS_NOTES[scope_id]
        selected.append({
            "scope_id": scope_id,
            "scope_digest": packet["scope_digest"],
            "instrument_id": doc,
            "split": split,
            "component_id": scope["component_id"],
            "article": int(scope["article"]),
            "clause": scope.get("clause"),
            "point": scope.get("point"),
            "scope_fact": scope["fact_quote"],
            "raw_source_quote": scope["raw_quote"],
            "source_markdown": scope["source_md"],
            "source_markdown_sha256": scope["source_sha256"],
            "physical_pdf_pages": scope["physical_pages"],
            "official_record_url": pdf_record["official_record_url"],
            "official_pdf_url": pdf_record["official_pdf_url"],
            "official_pdf_sha256": pdf_record["expected_official_pdf_sha256"],
            "corpus_pdf_sha256": pdf_record["corpus_pdf_sha256"],
            "source_mode": "SOURCE_RELATIVE_ORIGINAL_SIGNED_EDITION",
            "current_law_claim": False,
            "known_effects": {
                **EFFECT_NOTES[doc],
                "scope_relation_disposition": effect_gate,
                "effect_sources_for_scope": effect_sources.split(";"),
                "global_relation_discovery_complete": False,
            },
            "alias_review": {
                "input_screen": "11-reserve-alltrain-secondary-screen-v3",
                "train_pair_rows_scored_per_scope": packet["train_pair_rows_scored"],
                "candidate_passages_screened": packet["candidate_texts_scored"],
                "decision": "PASS_NO_EXACT_OR_REQUIRED_FACT_ALIAS_IN_REVIEWED_FULL_CATALOG_SHORTLIST",
                "related_distinction_note": note,
                "reviewer": "Codex / root, manual source-relative adjudication",
                "independent_of_question_author": True,
            },
            "authorization": "REPLACEMENT_SCOPE_ONLY",
        })

    # Correct only the derivative's quote for the boundary artifact shown in the
    # official PDF. The pinned OCR/corpus remains untouched.
    for r in selected:
        if r["scope_id"] == "eval-scope::fbb3af18d556877aa01f6493":
            old = r["raw_source_quote"]
            corrected = re.sub(
                r"thời gian,\s*<!--\s*tc_page:\s*29\s*method:\s*tesseract\s*-->\s*29\s*tuyến",
                "thời gian, tuyến",
                old,
            )
            if corrected == old:
                raise ValueError("expected page-number OCR artifact was not found in the source quote")
            r["source_quote_correction"] = {
                "old_ocr_fragment": "thời gian, 29 tuyến, địa bàn",
                "corrected_pdf_fragment": "thời gian, tuyến, địa bàn",
                "basis": "Visual comparison of the exact official signed PDF pages 28-29; page 28 ends at 'thời gian,', page 29 begins 'tuyến, địa bàn huy động'.",
                "pdf_physical_pages": [28, 29],
                "original_corpus_changed": False,
            }
            r["raw_source_quote_corrected_for_eval"] = corrected

    OUT.mkdir(parents=True, exist_ok=False)
    rows_path = OUT / "replacement-scope-dispositions.jsonl"
    rows_path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in selected), encoding="utf-8")
    gate_status = {
        "schema": "train432-source-relative-scope-closure-v1",
        "gate": "PASS_SOURCE_EFFECT_ALIAS_CLOSURE",
        "scope_mode": "source-relative evaluation against exact original signed editions",
        "approved_replacement_scopes": len(selected),
        "approved_validation_scopes": sum(r["split"] == "validation" for r in selected),
        "approved_test_scopes": sum(r["split"] == "test" for r in selected),
        "unresolved_selected_scopes": 0,
        "unique_components": len({r["component_id"] for r in selected}),
        "components_split_conflict": 0,
        "current_law_validity_certified": False,
        "global_effect_closure_complete": False,
        "source_bundle_authority_scope": "Official signed attachment byte identity is verified for the four selected source instruments; no claim about the complete/current law corpus.",
        "source_effect_scope_limit": "Known incoming effects are recorded and checked at selected-article granularity. Unregistered/global legal-effect discovery remains incomplete; every replacement is explicitly source-relative and must not be presented as current-law advice.",
        "alias_scope_limit": "All 2,390 TRAIN pair rows per scope were screened in the pinned word/character-TFIDF plus baseline-reranker union. The top-ranked distinct passages per channel were manually adjudicated; this is not a proof of no alias beyond the screened corpus.",
        "reviewer": "Codex / root",
        "provider_calls": 0,
        "train_admissions": 0,
        "model_training_authorized": False,
        "evaluation_authorized": False,
        "source_data_mutations": 0,
        "decision": "These 14 slots may proceed only as source-relative replacement evaluation candidates; S2-S6 and final acceptance remain required.",
    }
    write_json(OUT / "STATUS.json", gate_status)
    source_inputs = [PACKETS, SOURCE_IDENTITY, LOCATOR_REVIEW, ND238_IMPACT, RELATION_MATRIX]
    manifest = {
        "schema": "train432-source-relative-scope-closure-manifest-v1",
        "artifact_hashes": {p.relative_to(ROOT).as_posix(): sha(p) for p in source_inputs},
        "output_hashes": {
            "replacement-scope-dispositions.jsonl": sha(rows_path),
            "STATUS.json": sha(OUT / "STATUS.json"),
        },
        "selected_scope_count": len(selected),
        "source_relative_only": True,
    }
    write_json(OUT / "manifest.json", manifest)
    return gate_status


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
