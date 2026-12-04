from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
BASE_DIR = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v44-codex"
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
PACKETS = V10 / "packets.jsonl"
BINDINGS = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl"
SCOPE_BINDINGS = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/source-bindings.jsonl"
BASE_PROGRESS = BASE_DIR / "root-progress-audit-v1.json"
BASE_REVIEW = BASE_DIR / "batches-069-070-review.json"
BASE_MANIFEST = BASE_DIR / "manifest.json"
PDF = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/tt-12-2025-bca/15-bca.signed.pdf"
SOURCE = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-source-edition-v3/documents/TT-12-2025-BCA-PART1.md"
BATCHES = [71, 72]
PDF_HASH = "307f993f81e3949da59812a0cbabef58f6d1c4b62caecf8362b84c65ae949ed3"
SOURCE_HASH = "3a875fc7a050187535878dd861d640d3ddee9f8f641dac886470949b7553837e"
PAGE_BY_SUFFIX = {
    "f87925ea15acf8c1dc2edd61": [13],
    "ff99e017be5402ca32217490": [15],
    "0baf7e3e309b37a0818dcc1d": [15],
    "e072e14c05944db6af29a4ee": [15],
    "5dfc7db11f5496f31813f517": [15],
    "f52462cdc636710ec8048d2a": [15],
    "83593b1be45ed38ec07106d0": [15],
    "f9ef8c44103869fd2f2fbfdc": [15],
    "b0b13990e230c47961da1a70": [16],
    "2fdff4a032d55a1506c7f141": [16],
    "6f6b0110be9c3e82a33b5513": [16],
    "63b821ce1835c835406e5665": [16],
}
DEPENDENCY_UNIT = "cf3b3f86214747dc91bb0fa4bc5bb9b76acabf5d"
DEPENDENCY_TARGET = "deaf2888c950ded3d33eba84374a0c7bef8fa636"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(value: str) -> str:
    value = re.sub(r"<!--.*?-->", " ", value, flags=re.S)
    return re.sub(r"\s+", " ", value).strip()


def source_path(raw: str) -> Path:
    path = Path(raw)
    options = [path] if path.is_absolute() else [ROOT / path]
    return next((candidate for candidate in options if candidate.is_file()), options[0])


def quotes_for(body: str, source_text: str) -> list[str]:
    # The packet extractor can attach the next printed page number to a body.
    body = re.sub(r"\n\s*\n\s*(?:15|16|17)\s*$", "", body)
    pieces = [part.strip() for part in re.split(r"\n\s*\n", body) if norm(part)]
    quotes = [part for part in pieces if not re.fullmatch(r"\d{1,3}", part)]
    assert quotes and all(norm(quote) in norm(source_text) for quote in quotes), body[:200]
    return quotes


def main() -> None:
    assert sha(PDF) == PDF_HASH and sha(SOURCE) == SOURCE_HASH
    packets = [json.loads(line) for line in PACKETS.read_text(encoding="utf-8").splitlines() if line.strip()]
    selected = [packet for packet in packets if packet["batch"] in BATCHES]
    all_relevant = [packet for packet in packets if packet["batch"] in {71, 72}]
    assert [packet["batch"] for packet in selected] == BATCHES
    expected_bodies = {body["id"]: body for packet in selected for body in packet["bodies"]}
    expected_units = {unit["id"]: (body, unit) for packet in selected for body in packet["bodies"] for unit in body["units"]}
    assert len(expected_bodies) == 12 and len(expected_units) == 14

    binding_rows = [json.loads(line) for path in (BINDINGS, SCOPE_BINDINGS)
                    for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def binding_for(body_id: str) -> dict:
        source_unit_id = body_id.split("|", 1)[1]
        canonical = body_id.split("::coverage_batch_", 1)[0]
        return next(row for row in binding_rows
                    if row.get("source_unit_id") == source_unit_id
                    and (row.get("canonical_family") == canonical
                         or re.split(r"::coverage_batch_\d+", row.get("packet_id", ""), maxsplit=1)[0] == canonical))

    source_text = SOURCE.read_text(encoding="utf-8")
    unit_rows: list[dict] = []
    body_rows: list[dict] = []
    dependency_record = None
    for body_id, body in expected_bodies.items():
        binding = binding_for(body_id)
        record = binding["source_records"][0]
        assert source_path(record["source_md"]) == SOURCE
        pages = PAGE_BY_SUFFIX[body_id.split("|sourcebody:", 1)[1]]
        body_quotes = quotes_for(body["body"], source_text)
        pdf_ev = {
            "source_pdf": str(PDF), "pdf_sha256": PDF_HASH,
            "page": pages[0], "pages": pages, "quote": " ".join(norm(q) for q in body_quotes),
            "review_method": "Codex visual inspection of signed PDF printed page(s) " + ", ".join(map(str, pages)),
        }
        body_rows.append({
            "body_id": body_id, "body_sha256": body["body_sha256"],
            "verdict": "complete_local", "reviewer": "Codex /root (manual source-grounded review)",
            "reason": "The selected local body and its atomic fact(s) were checked against the pinned source text and signed-PDF page. This is local body completeness only; it does not certify the whole article or current legal validity.",
            "official_pdf_evidence": pdf_ev, "train_admitted": False,
        })
        for unit in body["units"]:
            uid = unit["id"]
            dependencies = []
            if uid == DEPENDENCY_UNIT:
                target_body, target_unit = expected_units[DEPENDENCY_TARGET]
                target_binding = binding_for(target_body["id"])
                target_record = target_binding["source_records"][0]
                target_quotes = quotes_for(target_body["body"], source_text)
                dependency_record = {
                    "chunk_id": target_record["chunk_id"], "source_locator": target_body["id"],
                    "quotes": target_quotes, "source_md": str(SOURCE), "source_file_sha256": SOURCE_HASH,
                    "source_pdf": str(PDF), "pdf_sha256": PDF_HASH, "pdf_page": 15,
                    "dependency_unit_id": target_unit["id"],
                    "dependency_fact": target_unit["fact"],
                    "reason": "Article 21 clause 2 point d incorporates the information defined in clause 1 point d; the expanded field list is grounded in that separate local source body.",
                }
                dependencies.append(dependency_record)

            # Article 17(6) says "exam-result records"; "driver-license" is supported
            # by the subject/title and Chapter II/Article 17 headings, not by that
            # clause's literal sentence alone. Keep the context as separate evidence.
            context_pdf = None
            heading_context = list(body.get("heading_context", []))
            if uid == "1250b22f6761601683e7f4e41d290d3340afda36":
                heading_context = [
                    "Document title: Quy định về sát hạch, cấp giấy phép lái xe; cấp, sử dụng giấy phép lái xe quốc tế",
                    *heading_context,
                ]
                context_pdf = {
                    "source_pdf": str(PDF), "pdf_sha256": PDF_HASH, "page": 1, "pages": [1],
                    "quote": "THÔNG TƯ — Quy định về sát hạch, cấp giấy phép lái xe; cấp, sử dụng giấy phép lái xe quốc tế",
                    "review_method": "Codex visual inspection of signed PDF printed page 1 for document-title context",
                }

            caution = ""
            if uid == "0bffb6933d527facd94277ba1095b3112d9d6a9d":
                caution = " The fact preserves the source's literal 'và ... hoặc ...' syntax; this review does not resolve Boolean grouping or make a broader interpretive claim."
            reason = "The fact matches the text in the pinned local source body. Explicit references are recorded as dependencies rather than filled from outside knowledge."
            if uid == "1250b22f6761601683e7f4e41d290d3340afda36":
                reason = "The clause literally concerns digitizing and storing examination-result records. The added words 'lái xe' are supported only by the signed document title and the Chapter II/Article 17 context, recorded separately; they are not represented as a literal quote from clause 6."
            reason += caution
            unit_rows.append({
                "unit_id": uid, "body_id": body_id, "body_sha256": body["body_sha256"],
                "fact": unit["fact"], "fact_sha256": hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest(),
                "verdict": "supported", "reviewer": "Codex /root (manual source-grounded review)",
                "direct_evidence": {
                    "chunk_id": record.get("chunk_id"), "quotes": body_quotes,
                    "source_md": str(SOURCE), "source_file_sha256": SOURCE_HASH,
                    "ledger_content_hash_kind": "chunk_content_hash_not_file_hash",
                },
                "official_pdf_evidence": pdf_ev,
                "context_pdf_evidence": context_pdf,
                "heading_context_evidence": heading_context,
                "dependency_evidence": dependencies, "reason": reason,
                "train_admitted": False, "dataset_promotion": False,
            })

    assert dependency_record is not None and len(unit_rows) == 14
    review_path = HERE / "batches-071-072-review.json"
    review = {
        "schema": "codex-source-coverage-review-v1",
        "review_revision": "semantic-remaining-v45-codex",
        "input_packet": str(PACKETS.relative_to(ROOT)), "input_packet_sha256": sha(PACKETS),
        "packet_hashes": {str(packet["batch"]): packet["packet_sha256"] for packet in selected},
        "bindings_path": str(BINDINGS.relative_to(ROOT)), "bindings_sha256": sha(BINDINGS),
        "scope_bindings_path": str(SCOPE_BINDINGS.relative_to(ROOT)), "scope_bindings_sha256": sha(SCOPE_BINDINGS),
        "source_documents": {str(SOURCE): SOURCE_HASH},
        "source_location": "TT-12-2025-BCA Articles 17 clause 6 and 21 clauses 1-3(a), signed PDF printed pages 1, 13, 15-16.",
        "reviewer": "Codex /root (manual source-grounded review)", "batches": BATCHES,
        "unit_count": len(unit_rows), "body_count": len(body_rows),
        "unit_verdicts": dict(Counter(row["verdict"] for row in unit_rows)),
        "body_verdicts": {name: sum(row["verdict"] == name for row in body_rows)
                           for name in ("complete_local", "gap", "excluded_locator", "excluded_dependency")},
        "units": unit_rows, "bodies": body_rows, "train_admitted": False, "dataset_promotion": False,
        "limitations": [
            "All 13 selected facts were manually compared with the pinned source text and signed PDF pages. No whole-document or current-validity conclusion is made.",
            "Article 17(6) adds 'lái xe' only from document-title and heading context; that wording is not literal clause text.",
            "Article 21(1)(e) retains the source's 'và ... hoặc ...' syntax; the review does not resolve its Boolean grouping.",
            "Article 21(2)(d)'s expanded field list is linked to the exact Article 21(1)(d) source chunk.",
            "The bounded 613-unit tally does not establish the whole-corpus denominator, split safety, independent evaluation or TRAIN readiness.",
        ],
    }
    review_path.write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    progress = json.loads(BASE_PROGRESS.read_text(encoding="utf-8"))
    cov = progress["coverage"]
    cov["supported_units"] += len(unit_rows)
    cov["reviewed_units"] += len(unit_rows)
    cov["unreviewed_units"] -= len(unit_rows)
    cov["complete_local_bodies"] += len(body_rows)
    cov["unreviewed_bodies"] -= len(body_rows)
    progress["as_of"] = "2026-11-01"
    progress["source_coverage_manual_codex_v3"] = {
        "batches": BATCHES, "bodies_reviewed": len(body_rows), "units_reviewed": len(unit_rows),
        "reviewer": "Codex /root (manual source-grounded review)",
        "review_artifact": str(review_path.relative_to(ROOT)), "train_admitted": False, "dataset_promotion": False,
    }
    progress["provider_route"] = {
        "decision": "user_requested_codex_only_no_9router", "requests_in_this_review": 0,
        "prior_gemini_silent_attempts_are_quota_evidence": False,
    }
    progress["next_action"] = "Continue bounded source-grounded Codex review at v10 batch 73 in a new hash-pinned revision. Preserve immutable prior reviews. Do not admit TRAIN until the actual corpus denominator, controller dispositions, source-group/protected splits, independent validation/test and TRAIN-readiness gates are verified."
    cov["supported_percent_of_bounded_units"] = round(cov["supported_units"] / cov["bounded_units"] * 100, 2)
    cov["reviewed_percent_of_bounded_units"] = round(cov["reviewed_units"] / cov["bounded_units"] * 100, 2)
    cov["unreviewed_percent_of_bounded_units"] = round(cov["unreviewed_units"] / cov["bounded_units"] * 100, 2)
    cov["complete_local_percent_of_bodies"] = round(cov["complete_local_bodies"] / cov["bodies"] * 100, 2)
    progress_path = HERE / "root-progress-audit-v1.json"
    progress_path.write_text(json.dumps(progress, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    inputs = {
        str(PACKETS.relative_to(ROOT)): sha(PACKETS),
        str(BASE_PROGRESS.relative_to(ROOT)): sha(BASE_PROGRESS),
        str(BASE_REVIEW.relative_to(ROOT)): sha(BASE_REVIEW),
        str(BASE_MANIFEST.relative_to(ROOT)): sha(BASE_MANIFEST),
        str(BINDINGS.relative_to(ROOT)): sha(BINDINGS),
        str(SCOPE_BINDINGS.relative_to(ROOT)): sha(SCOPE_BINDINGS),
        str(PDF): sha(PDF), str(SOURCE): sha(SOURCE),
    }
    manifest = {
        "schema": "codex-source-coverage-review-manifest-v1",
        "review_revision": "semantic-remaining-v45-codex", "inputs": inputs,
        "outputs": {review_path.name: sha(review_path), progress_path.name: sha(progress_path),
                    Path(__file__).name: sha(Path(__file__)), "verify_v45.py": "generated-after-verifier"},
        "provider_calls": 0, "reviewer": "Codex /root (manual source-grounded review)",
        "train_admitted": False,
    }
    # The verifier is created alongside this runner. Pin it after the file exists.
    verifier = HERE / "verify_v45.py"
    if verifier.is_file():
        manifest["outputs"][verifier.name] = sha(verifier)
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "artifact": str(HERE.relative_to(ROOT)), "batches": BATCHES,
        "units": len(unit_rows), "supported": len(unit_rows), "bodies": len(body_rows),
        "complete_local": len(body_rows), "dependency_links": 1,
        "reviewed": cov["reviewed_units"], "pending": cov["unreviewed_units"],
        "reviewed_percent": cov["reviewed_percent_of_bounded_units"], "provider_calls": 0,
        "train_admitted": False,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
