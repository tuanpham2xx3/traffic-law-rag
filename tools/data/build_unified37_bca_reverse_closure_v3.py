"""Persist official-source dispositions for two BCA reverse-search leads."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "reports/unified37-train-ready-controller-v1"
OUT = BASE / "bca-reverse-closure-v3"
OLD = BASE / "bca-reverse-closure-v2"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def enc(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def build() -> dict[str, bytes]:
    import fitz

    qd123 = OUT / "external-sources/QD-123-2026-DakLak.pdf"
    qd123_p1 = OUT / "external-sources/QD-123-2026-DakLak-p01.png"
    qd123_p2 = OUT / "external-sources/QD-123-2026-DakLak-p02.png"
    qd4685 = OUT / "external-sources/4685-QD-BCA-C08.pdf"
    qd4685_p1 = OUT / "external-sources/4685-QD-BCA-C08-p01.png"
    files = [qd123, qd123_p1, qd123_p2, qd4685, qd4685_p1]
    for p in files:
        if not p.is_file():
            raise FileNotFoundError(p)
    assert qd123.read_bytes().startswith(b"%PDF-")
    assert qd4685.read_bytes().startswith(b"%PDF-")
    d123 = fitz.open(qd123)
    d4685 = fitz.open(qd4685)
    assert len(d123) == 3 and len(d4685) == 40
    assert "236/2026" in d123[0].get_text()
    assert "151/2024" in d123[0].get_text() and "184/2025" in d123[0].get_text()
    assert "241/2026" in d123[1].get_text()
    # The 4685 document is image-only: identity/reference evidence is manual on p.1.
    assert len(d4685[0].get_text().strip()) == 0
    input_hashes = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in files}
    input_hashes["reports/unified37-train-ready-controller-v1/bca-reverse-closure-v2/manifest.json"] = sha((OLD / "manifest.json").read_bytes())

    findings = {
        "schema": "unified37-bca-incoming-candidate-dispositions-v3",
        "as_of": "2026-11-02",
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "candidates": [
            {
                "instrument": "QD-123-2026-DAKLAK",
                "official_symbol": "123/2026/QĐ-UBND",
                "issuing_body": "Ủy ban nhân dân tỉnh Đắk Lắk",
                "official_record_url": "https://congbao.daklak.gov.vn/van-ban/quyet-dinh-so-123-2026-qd-ubnd-11793.html",
                "official_pdf_url": "https://congbao.daklak.gov.vn/FileCongBao/3038_13839.pdf",
                "pdf_path": qd123.relative_to(ROOT).as_posix(),
                "pdf_sha256": sha(qd123.read_bytes()),
                "pdf_pages": 3,
                "identity_visual_check": {"page": 1, "image_path": qd123_p1.relative_to(ROOT).as_posix(), "image_sha256": sha(qd123_p1.read_bytes()), "verdict": "PASS"},
                "operative_rule_visual_check": {"page": 2, "image_path": qd123_p2.relative_to(ROOT).as_posix(), "image_sha256": sha(qd123_p2.read_bytes()), "verdict": "PASS"},
                "official_record_observation": "Official provincial gazette lists issue date 2026-10-16, effective date 2026-10-31, status ‘Còn hiệu lực’, and gazette issue 98. PDF identity and dates match.",
                "relations": [
                    {"target": "ND-236-2026", "type": "references", "evidence": "PDF p.1 recital says ND151 is amended by ND184 and ND236; no amendment instruction against ND236 in the inspected recital."},
                    {"target": "ND-151-2024", "type": "references", "evidence": "PDF p.1 legal-basis recital."},
                    {"target": "ND-184-2025", "type": "references", "evidence": "PDF p.1 legal-basis recital."},
                    {"target": "ND-165-2024 / ND-241-2026", "type": "operative_dependency", "evidence": "PDF p.2 Article 2(1) permits activity on roads bearing signs under Article 24(2) ND165, as amended by ND241."},
                    {"target": "LAW-TTATGTDB-2024", "type": "local_rule_scope", "evidence": "PDF p.1 Article 1(1)(a) states that its local time/scope rules implement Article 48(2) of Law 36/2024."}
                ],
                "scope_disposition": "OFFICIAL_EXTERNAL_LOCAL_RULE_RELEVANT_TO_FOUR_WHEELER_SCOPE; NOT_AN_AMENDMENT_TO_ND236; OUTSIDE_SELECTED37; DO_NOT_ADMIT_AUTOMATICALLY",
                "corpus_impact": "Potential coverage gap for local four-wheel vehicle routes/time in Đắk Lắk; requires a separate source-admission and split/protection review before authoring questions.",
                "full_current_effect_audit": False
            },
            {
                "instrument": "QD-4685-2026-BCA-C08",
                "official_symbol": "4685/QĐ-BCA-C08",
                "issuing_body": "Bộ Công an",
                "official_record_url": "https://congan.hungyen.gov.vn/quyet-dinh-so-4685qd-bca-c08-ngay-2372026-cua-bo-truong-bo-cong-an-c238786.html",
                "official_pdf_url": "https://congan.hungyen.gov.vn/updload_ubt/userfiles/files/quyet-dinh-so-4685c08.pdf",
                "pdf_path": qd4685.relative_to(ROOT).as_posix(),
                "pdf_sha256": sha(qd4685.read_bytes()),
                "pdf_pages": 40,
                "identity_visual_check": {"page": 1, "image_path": qd4685_p1.relative_to(ROOT).as_posix(), "image_sha256": sha(qd4685_p1.read_bytes()), "verdict": "PASS"},
                "official_record_observation": "Official police portal states issue/effective date 2026-07-23 and identifies it as publishing new, amended, and repealed administrative procedures; its attached official scan is 40 pages.",
                "relations": [
                    {"target": "ND-236-2026", "type": "references", "evidence": "Scanned PDF p.1 recital cites ND151 as amended by ND184 and ND236."},
                    {"target": "ND-151-2024", "type": "references", "evidence": "Scanned PDF p.1 recital and administrative-procedure subject."},
                    {"target": "QD-9303-2024 / QD-1383-2025 / QD-1842-2025 / selected items of QD-1025-2025", "type": "repeals_or_replaces_admin_procedure_publications", "evidence": "Official police portal page states the listed earlier procedure-publication decisions/items are repealed and replaced; this is not a repeal/amendment of ND236."}
                ],
                "scope_disposition": "OFFICIAL_EXTERNAL_ADMINISTRATIVE_PROCEDURE_PUBLICATION; ND236_EDGE_IS_RECITAL_REFERENCE_ONLY; NOT_AN_AMENDMENT_TO_ND236; OUTSIDE_SELECTED37; DO_NOT_ADMIT_AUTOMATICALLY",
                "corpus_impact": "May affect user questions about published Ministry of Public Security administrative procedures; not evidence of substantive change to ND236.",
                "full_document_visual_or_OCR_audit": False,
                "full_current_effect_audit": False
            }
        ],
        "incoming_lead_disposition_counts": {"official_identity_and_source_bound": 2, "ND236_references_only": 2, "verified_incoming_amend_or_repeal_of_ND236": 0},
        "bounded_search_exhaustive": False,
        "incoming_queue_empty_for_the_two_discovered_leads": True,
        "relation_closure_complete": False,
        "selected37_source_promotions": 0,
        "split_issued": False,
        "train_admitted": 0,
        "limitations": [
            "This disposes only two previously discovered leads; search coverage is not exhaustive.",
            "The 4685 scanned PDF was visually checked on p.1 for identity and citations only; its 40-page procedures were not fully OCR-audited.",
            "The two instruments remain outside the selected 37; this report does not admit their contents to the corpus or certify all current law."
        ]
    }
    summary = {
        "schema": "unified37-bca-reverse-closure-v3-summary",
        "candidate_leads_disposed": 2,
        "official_sources_hash_pinned": 2,
        "ND236_relations_confirmed": {"references_only": 2, "amends_or_repeals": 0},
        "domain_relevant_external_sources": 2,
        "unresolved_of_these_two_leads": 0,
        "reverse_search_exhaustive": False,
        "relation_closure_complete": False,
        "corpus_admissions": 0,
        "split_issued": False,
        "train_admitted": 0,
        "provider_calls": 0,
        "downstream_status": "C2_REMAINS_IN_PROGRESS: 102 outgoing marker rows and additional unsearched sources still require their own dispositions."
    }
    return {
        "incoming-candidate-dispositions.json": enc(findings),
        "summary.json": enc(summary),
        "inputs.json": enc({"inputs": input_hashes})
    }


def main() -> None:
    if any((OUT / name).exists() for name in ("manifest.json", "incoming-candidate-dispositions.json", "summary.json", "inputs.json")):
        raise SystemExit("REFUSE_OVERWRITE_CREATE_NEW_REVISION")
    outputs = build()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in outputs.items():
        (OUT / name).write_bytes(data)
    manifest = {
        "schema": "unified37-bca-reverse-closure-manifest-v3",
        "builder_sha256": sha(Path(__file__).read_bytes()),
        "outputs": {name: sha(data) for name, data in outputs.items()}
    }
    (OUT / "manifest.json").write_bytes(enc(manifest))
    print(json.dumps(json.loads(outputs["summary.json"]), ensure_ascii=False))


if __name__ == "__main__":
    main()
