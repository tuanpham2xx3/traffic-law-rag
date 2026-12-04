from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
V42 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v42-codex"
PACKETS = V10 / "packets.jsonl"
BINDINGS = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl"
SCOPE_BINDINGS = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/source-bindings.jsonl"
BASE_PROGRESS = V42 / "root-progress-audit-v1.json"
BASE_REVIEW = V42 / "batches-065-066-review.json"
BASE_MANIFEST = V42 / "manifest.json"
ND67_PDF = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v6/raw/nd-67-2023/67-cp.signed.pdf"
TT12_PDF = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/tt-12-2025-bca/15-bca.signed.pdf"
SOURCE_ROOT = Path(r"C:\PROJECT\GP-corpus-clean-v2")
BATCHES = [67, 68]
PDFS_BY_FAMILY = {"ND-67-2023": ND67_PDF, "TT-12-2025-BCA": TT12_PDF}
PAGES_BY_BODY = {
    "a263ff162ba5098fbdab3e4a": [5],
    "98c6d74a88ef1244e70919d2": [5],
    "93e6522db031c2c86b112364": [5],
    "6b0e09cab8fb323a02864a4b": [6],
    "1aad4f5e4bc18bd1cee2243f": [6],
    "dfc056c2c4eb6c3a18484755": [6],
    "2d0cf56fc2538bba15ba55b7": [6],
    "6a64135099c171c33a7d8c4b": [7],
    "48f1554e1f7727fdde40d08f": [7],
    "6a79df2b3874b4d28680208e": [7],
    "3c79e242033a40495d05c398": [12],
    "e0de27ca6608bcb4e830e144": [12],
}
UNSUPPORTED_UNITS = {"3a3e397b0f3d7aaac76d240b55d3f74bf49e3e13"}
NO_FACT_GAP = "ND-67-2023::dieu_8::coverage_batch_1|sourcebody:6b0e09cab8fb323a02864a4b"
UNSUPPORTED_REASON = (
    "The source states the default 1-to-3-year term and then limits shorter terms to the cases enumerated immediately after it. "
    "This fact replaces that closed 'following cases' scope with the open-ended phrase 'under law', so it can imply additional exceptions. "
    "Keep unsupported as phrased and keep the local body in gap status; do not rewrite the source or admit this unit to TRAIN."
)
GAP_REASON = (
    "This normative sentence sends vehicle-specific premium amounts to Appendix I, but this bounded packet contains no atomic fact for the table. "
    "Keep an explicit coverage gap; do not treat an empty-unit body as complete or infer the premium values."
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(value: str) -> str:
    value = re.sub(r"<!--.*?-->", " ", value, flags=re.S)
    return re.sub(r"\s+", " ", value).strip()


def source_path(raw: str) -> Path:
    p = Path(raw)
    options = [p] if p.is_absolute() else [SOURCE_ROOT / p, ROOT / p]
    return next((x for x in options if x.is_file()), options[0])


def exact_quotes(body: str, source: str) -> list[str]:
    blocks = [re.sub(r"<!--.*?-->", " ", part, flags=re.S).strip() for part in re.split(r"\n\s*\n", body)]
    quotes = [part for part in blocks if norm(part)]
    assert quotes and all(norm(q) in norm(source) for q in quotes), body[:180]
    return quotes


def main() -> None:
    packets = [json.loads(line) for line in PACKETS.read_text(encoding="utf-8").splitlines() if line.strip()]
    selected = [p for p in packets if p["batch"] in BATCHES]
    assert [p["batch"] for p in selected] == BATCHES
    expected_bodies = {b["id"]: b for p in selected for b in p["bodies"]}
    expected_units = {u["id"]: (b, u) for p in selected for b in p["bodies"] for u in b["units"]}
    assert len(expected_bodies) == len(PAGES_BY_BODY) == 12 and len(expected_units) == 12
    bindings = [json.loads(line) for line in BINDINGS.read_text(encoding="utf-8").splitlines() if line.strip()]
    scope = [json.loads(line) for line in SCOPE_BINDINGS.read_text(encoding="utf-8").splitlines() if line.strip()]
    all_bindings = [*bindings, *scope]
    unit_rows, body_rows, used_sources, used_pdfs = [], [], set(), set()

    for body_id, body in expected_bodies.items():
        source_unit_id = body_id.split("|", 1)[1]
        family = body_id.split("::", 1)[0]
        canonical_family = body_id.split("::coverage_batch_", 1)[0]
        binding = next(
            row for row in all_bindings
            if (row.get("canonical_family") == canonical_family or re.split(r"::coverage_batch_\d+", row.get("packet_id", ""), maxsplit=1)[0] == canonical_family)
            and row.get("source_unit_id") == source_unit_id
        )
        record = binding["source_records"][0]
        source = source_path(record["source_md"])
        source_text = source.read_text(encoding="utf-8")
        used_sources.add(source)
        pdf = PDFS_BY_FAMILY[family]
        used_pdfs.add(pdf)
        pages = PAGES_BY_BODY[body_id.split("|sourcebody:", 1)[1]]
        paragraph = body["body"]
        direct_quotes = exact_quotes(paragraph, source_text)
        body_id_units = body.get("units", [])
        statuses = ["unsupported" if unit["id"] in UNSUPPORTED_UNITS else "supported" for unit in body_id_units]
        body_verdict = "gap" if not statuses or "unsupported" in statuses else "complete_local"
        body_reason = GAP_REASON if not statuses else (
            "At least one fact in this bounded body overstates the closed exception scope stated in the source; preserve the unsupported label and keep the body blocked pending a fact revision."
            if "unsupported" in statuses else
            "Every fact in this selected local body matches its source proposition. This does not imply that other clauses or list items in the same document are covered."
        )
        pdf_evidence = {
            "source_pdf": str(pdf), "pdf_sha256": sha(pdf),
            "page": pages[0], "pages": pages, "quote": norm(paragraph),
            "review_method": "Codex visual inspection of signed PDF printed page(s)",
        }
        body_rows.append({
            "body_id": body_id, "body_sha256": body["body_sha256"],
            "verdict": body_verdict,
            "reviewer": "Codex /root (manual source-grounded review)",
            "reason": body_reason, "official_pdf_evidence": pdf_evidence,
            "train_admitted": False,
        })
        for unit in body_id_units:
            uid = unit["id"]
            unit_rows.append({
                "unit_id": uid, "body_id": body_id,
                "body_sha256": body["body_sha256"], "fact": unit["fact"],
                "fact_sha256": hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest(),
                "verdict": "unsupported" if uid in UNSUPPORTED_UNITS else "supported",
                "reviewer": "Codex /root (manual source-grounded review)",
                "direct_evidence": {
                    "chunk_id": record.get("chunk_id"), "quotes": direct_quotes,
                    "source_md": str(source), "source_file_sha256": sha(source),
                    "ledger_content_hash_kind": "chunk_content_hash_not_file_hash",
                },
                "official_pdf_evidence": pdf_evidence,
                "heading_context_evidence": body.get("heading_context", []),
                "dependency_evidence": [],
                "reason": UNSUPPORTED_REASON if uid in UNSUPPORTED_UNITS else
                    "The factual amount, actor, vehicle class or condition is preserved from the selected source clause and was checked against the printed PDF page. Source-relative only; no current-validity conclusion.",
                "train_admitted": False, "dataset_promotion": False,
            })

    result = {
        "schema": "codex-source-coverage-review-v1",
        "review_revision": "semantic-remaining-v43-codex",
        "input_packet": str(PACKETS.relative_to(ROOT)), "input_packet_sha256": sha(PACKETS),
        "packet_hashes": {str(p["batch"]): p["packet_sha256"] for p in selected},
        "bindings_path": str(BINDINGS.relative_to(ROOT)), "bindings_sha256": sha(BINDINGS),
        "scope_bindings_path": str(SCOPE_BINDINGS.relative_to(ROOT)), "scope_bindings_sha256": sha(SCOPE_BINDINGS),
        "source_documents": {str(path): sha(path) for path in sorted(used_sources)},
        "source_location": "ND-67-2023 Articles 6, 8 and 9 (printed pages 5-7); TT-12-2025-BCA Article 17 clause 1 points a-b (printed page 12).",
        "reviewer": "Codex /root (manual source-grounded review)",
        "batches": BATCHES, "unit_count": len(unit_rows), "body_count": len(body_rows),
        "unit_verdicts": dict(Counter(x["verdict"] for x in unit_rows)),
        "body_verdicts": {name: sum(x["verdict"] == name for x in body_rows) for name in ("complete_local", "gap", "excluded_locator", "excluded_dependency")},
        "units": unit_rows, "bodies": body_rows,
        "train_admitted": False, "dataset_promotion": False,
        "limitations": [
            "Printed pages 5-7 of ND-67-2023 and printed page 12 of TT-12-2025-BCA were visually reviewed for these selected bodies only; this is not whole-document OCR approval or a current-law conclusion.",
            "ND-67-2023 Article 8 clause 1 points to the premium table in Appendix I but has no atomic fact in this packet, so the body remains a gap.",
            "TT-12-2025-BCA Article 17 clause 1 has seven listed records; this batch reviewed only points a and b, not the rest of the list or the entire article.",
            "The bounded 613-unit tally does not establish the whole-corpus denominator, split safety, independent evaluation, or TRAIN readiness.",
        ],
    }
    review_path = HERE / "batches-067-068-review.json"
    review_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    progress = json.loads(BASE_PROGRESS.read_text(encoding="utf-8"))
    cov = progress["coverage"]
    unit_counts = Counter(x["verdict"] for x in unit_rows)
    body_counts = Counter(x["verdict"] for x in body_rows)
    cov["supported_units"] += unit_counts["supported"]
    cov["unsupported"] += unit_counts["unsupported"]
    cov["reviewed_units"] += len(unit_rows)
    cov["unreviewed_units"] -= len(unit_rows)
    cov["complete_local_bodies"] += body_counts["complete_local"]
    cov["gap_bodies"] += body_counts["gap"]
    cov["unreviewed_bodies"] -= len(body_rows)
    progress["as_of"] = "2026-11-01"
    progress["source_coverage_manual_codex_v3"] = {
        "batches": BATCHES, "bodies_reviewed": len(body_rows), "units_reviewed": len(unit_rows),
        "reviewer": "Codex /root (manual source-grounded review)",
        "review_artifact": str(review_path.relative_to(ROOT)),
        "train_admitted": False, "dataset_promotion": False,
    }
    progress["provider_route"] = {"decision": "user_requested_codex_only_no_9router", "requests_in_this_review": 0, "prior_gemini_silent_attempts_are_quota_evidence": False}
    progress["next_action"] = "Continue source-grounded Codex review at v10 batch 69. Keep all reviewed units outside TRAIN. Page review remains bounded; source editions are not globally approved. After the bounded 613-unit scope is reviewed, reconcile the actual corpus denominator, pending controller dispositions, protected split, independent validation/test and TRAIN-readiness gate."
    cov["supported_percent_of_bounded_units"] = round(cov["supported_units"] / cov["bounded_units"] * 100, 2)
    cov["reviewed_percent_of_bounded_units"] = round(cov["reviewed_units"] / cov["bounded_units"] * 100, 2)
    cov["unreviewed_percent_of_bounded_units"] = round(cov["unreviewed_units"] / cov["bounded_units"] * 100, 2)
    cov["complete_local_percent_of_bodies"] = round(cov["complete_local_bodies"] / cov["bodies"] * 100, 2)
    progress_path = HERE / "root-progress-audit-v1.json"
    progress_path.write_text(json.dumps(progress, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    manifest = {
        "schema": "codex-source-coverage-review-manifest-v1", "review_revision": "semantic-remaining-v43-codex",
        "inputs": {
            str(PACKETS.relative_to(ROOT)): sha(PACKETS), str(BASE_PROGRESS.relative_to(ROOT)): sha(BASE_PROGRESS),
            str(BASE_REVIEW.relative_to(ROOT)): sha(BASE_REVIEW), str(BASE_MANIFEST.relative_to(ROOT)): sha(BASE_MANIFEST),
            str(BINDINGS.relative_to(ROOT)): sha(BINDINGS), str(SCOPE_BINDINGS.relative_to(ROOT)): sha(SCOPE_BINDINGS),
            **{str(path): sha(path) for path in used_pdfs | used_sources},
        },
        "outputs": {review_path.name: sha(review_path), progress_path.name: sha(progress_path), Path(__file__).name: sha(Path(__file__)), "verify_v43.py": sha(HERE / "verify_v43.py")},
        "provider_calls": 0, "reviewer": "Codex /root (manual source-grounded review)", "train_admitted": False,
    }
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"review": str(review_path), "batches": BATCHES, "units": len(unit_rows), "supported": unit_counts["supported"], "unsupported": unit_counts["unsupported"], "bodies": dict(Counter(x["verdict"] for x in body_rows)), "reviewed_percent": cov["reviewed_percent_of_bounded_units"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
