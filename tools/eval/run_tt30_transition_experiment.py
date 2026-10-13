"""Source-bound offline predicate experiment. Never admits current-law validity."""
import argparse
import hashlib
import json
import unicodedata
from pathlib import Path

import fitz

from tools.eval.tt30_transition_predicate import evaluate_transition


def _bind_dependency(path, root, visual_review=None, expected_visual_review_sha=None):
    raw = Path(path).read_bytes()
    payload = json.loads(raw)
    rows = [row for row in payload.get("source_reviews", []) if row.get("identity") == "89/2026/NĐ-CP"]
    if len(rows) != 1:
        raise ValueError("Expected unique ND89 dependency identity")
    row = rows[0]
    data = (root / row["archive"]).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != row.get("sha256"):
        raise ValueError("Dependency source hash mismatch")
    normalize = lambda text: " ".join(unicodedata.normalize("NFC", text).split())
    with fitz.open(stream=data, filetype="pdf") as document:
        if len(document) < 7:
            raise ValueError("Dependency physical page7 unavailable")
        native = normalize(document[6].get_text())
        visual = None
        visual_hash = None
        if not native:
            if not visual_review or not expected_visual_review_sha:
                raise ValueError("Dependency page7 native text unavailable; pinned visual adjudication required")
            visual_bytes = Path(visual_review).read_bytes()
            visual_hash = hashlib.sha256(visual_bytes).hexdigest()
            if visual_hash != expected_visual_review_sha:
                raise ValueError("Visual adjudication trusted hash mismatch")
            visual = json.loads(visual_bytes)
            if visual.get("source_identity") != row["identity"] or visual.get("source_sha256") != digest or type(visual.get("physical_page")) is not int or visual["physical_page"] != 7:
                raise ValueError("Visual adjudication source/page mismatch")
            if visual.get("render_spec") != dict(engine="PyMuPDF", matrix=[1.5, 1.5], alpha=False):
                raise ValueError("Unexpected visual render specification")
            png = document[6].get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False).tobytes("png")
            if hashlib.sha256(png).hexdigest() != visual.get("render_png_sha256"):
                raise ValueError("Visual deterministic render hash mismatch")
        for article in ("13(4)", "13(5)"):
            provisions = [p for p in row.get("provisions", []) if p.get("article") == article]
            if len(provisions) != 1 or type(provisions[0].get("page")) is not int or provisions[0]["page"] != 7:
                raise ValueError("Dependency provision/page binding missing")
            quote = provisions[0].get("quote")
            if not isinstance(quote, str) or not normalize(quote):
                raise ValueError("Dependency quote empty or invalid")
            if native and normalize(quote) not in native:
                raise ValueError("Dependency quote does not match physical page7")
            if visual:
                approved = [p for p in visual.get("approved_quotes", []) if p.get("article") == article]
                if len(approved) != 1 or normalize(approved[0].get("quote", "")) != normalize(quote):
                    raise ValueError("Dependency quote differs from pinned visual adjudication")
    return dict(identity="89/2026/NĐ-CP", dependency_review_sha256=hashlib.sha256(raw).hexdigest(), source_sha256=digest, archive=row["archive"], physical_page=7, bound_provisions=["13(4)", "13(5)"], quote_binding="PINNED_VISUAL_ADJUDICATION_AND_DETERMINISTIC_RENDER" if visual else "NFC_WHITESPACE_EXACT_NATIVE_EXCERPTS", visual_adjudication_sha256=visual_hash, history_closed=False, limitation="Exact reviewed excerpts only; not independent current-law closure or registry verification.")


def run_experiment(review_path, root, dependency_review=None, visual_review=None, expected_visual_review_sha=None):
    review_path, root = Path(review_path), Path(root)
    dependency_binding = _bind_dependency(dependency_review, root, visual_review, expected_visual_review_sha) if dependency_review else "PENDING_ND89_REVIEW_NOT_VERIFIED_BY_THIS_RUN"
    raw = review_path.read_bytes()
    review = json.loads(raw)
    if review.get("source_doc") != "TT-30-2026-BXD" or review.get("scope") != "Article31 issued inspection certificates/stamps only":
        raise ValueError("Unexpected source identity or scope")
    if review.get("effective_from") != "2026-07-01":
        raise ValueError("Unexpected commencement")
    if type(review.get("source_page")) is not int or review["source_page"] != 35:
        raise ValueError("Unexpected physical source page")
    if not all(isinstance(review.get(k), str) and review[k].strip() for k in ("quote", "date_quote")):
        raise ValueError("Missing reviewed operative quote")
    pdf = root / review["source_pdf"]
    pdf_hash = hashlib.sha256(pdf.read_bytes()).hexdigest()
    if pdf_hash != review.get("source_sha256"):
        raise ValueError("Source PDF hash mismatch")
    with fitz.open(pdf) as document:
        pages = len(document)
        if pages < 35:
            raise ValueError("Source physical page unavailable")
        native = document[34].get_text()
        if not native.strip():
            raise ValueError("No native body text: independent pinned visual review required")
        normalize = lambda text: " ".join(unicodedata.normalize("NFC", text).split())
        for field in ("quote", "date_quote"):
            if normalize(review[field]) not in normalize(native):
                raise ValueError(f"Reviewed {field} quote does not match physical page35")
    base = dict(document_kind="inspection_certificate", issued_at="2026-06-30", expires_at="2027-06-30", query_date="2026-10-13")
    scenarios = [
        ("prior_issue_future_expiry", {}, "eligible"),
        ("issue_on_commencement", {"issued_at": "2026-07-01"}, "not_eligible"),
        ("expired", {"expires_at": "2026-10-12"}, "not_eligible"),
        ("unknown_issue", {"issued_at": None}, "unknown"),
        ("unknown_expiry", {"expires_at": None}, "unknown"),
        ("other_certificate", {"document_kind": "driving_licence"}, "not_eligible"),
        ("revoked", {"revoked": True}, "not_eligible"),
        ("suspended", {"suspended": True}, "not_eligible"),
        ("followup_dates_supplied", {"document_kind": "inspection_stamp"}, "eligible"),
        ("inclusive_expiry", {"expires_at": "2026-10-13"}, "eligible"),
        ("commencement_boundary", {"query_date": "2026-07-01"}, "eligible"),
        ("before_commencement", {"query_date": "2026-06-30"}, "not_eligible"),
        ("malformed_date", {"issued_at": "2026-02-30"}, "unknown"),
        ("contradictory_dates", {"expires_at": "2026-06-29"}, "unknown"),
        ("unknown_adverse_status", {"revoked": None}, "unknown"),
    ]
    for adverse in ("unsafe_or_environmentally_noncompliant", "lost_or_revoked_software_flag",
                    "replaced_by_another_certificate", "failed_inspection",
                    "illegal_modification", "improper_issuance"):
        scenarios.append((adverse, {adverse: True}, "not_eligible"))
    cases = []
    for case_id, changes, expected in scenarios:
        facts = {**base, **changes}
        observed = evaluate_transition(**facts)
        cases.append(dict(case_id=case_id, facts=facts, expected_status=expected, observed=observed, passed=observed["status"] == expected and observed["current_law_admitted"] is False and observed["individual_validity_verified"] is False))
    return dict(schema="tt30_source_relative_predicate_experiment_v1", review_sha256=hashlib.sha256(raw).hexdigest(), source_pdf=str(pdf), source_sha256=pdf_hash, source_page=35, physical_page_count=pages, quote_binding="NFC_WHITESPACE_EXACT_PHYSICAL_PAGE35_NATIVE_TEXT", higher_level_source_binding=dependency_binding, cases=cases, passed_cases=sum(c["passed"] for c in cases), gate="SOURCE_RELATIVE_PREDICATE_PASS" if all(c["passed"] for c in cases) else "STOP_NOT_MET_PREDICATE", current_law_admitted=False, coverage_certificate=None, assurance="Source integrity and offline predicate behavior only; no independent legal-history closure, authenticity or individual validity verified.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", required=True)
    parser.add_argument("--root", default=".")
    parser.add_argument("--output", required=True)
    parser.add_argument("--dependency-review")
    parser.add_argument("--visual-review")
    parser.add_argument("--expected-visual-review-sha")
    args = parser.parse_args()
    result = run_experiment(args.review, args.root, args.dependency_review, args.visual_review, args.expected_visual_review_sha)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{result['gate']}: {result['passed_cases']}/{len(result['cases'])}")


if __name__ == "__main__":
    main()
