from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
BASE_DIR = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v46-codex"
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
PACKETS = V10 / "packets.jsonl"
BINDINGS = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl"
SCOPE_BINDINGS = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/source-bindings.jsonl"
BASE_PROGRESS = BASE_DIR / "root-progress-audit-v1.json"
BASE_REVIEW = BASE_DIR / "batches-073-074-review.json"
BASE_MANIFEST = BASE_DIR / "manifest.json"
BATCHES = [75, 76]
SOURCE_ROOT = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-source-edition-v3/documents"
PAGE_BY_SUFFIX = {
    "6d58235837d6a40b5e27242f": [8],
    "9e44f187a399910a3ea65ce1": [8],
    "9d997812dc3489e0b2538a16": [8],
    "5d8ee12c957a524d6c9e0f44": [8],
    "72312427dad1561d8f664651": [8],
    "f95197a1fee64a7ec8924d39": [8],
    "cc42381d5976b1d2fe617f48": [9],
    "e1ecffb0be0dad133f2a9f7c": [9],
    "87647714df100802d7cc3369": [9],
    "2c944580b281ea265b49ff40": [9],
    "771a5a4916a9a73ed06d8d25": [9],
    "cfcf7551e36ac3d56c7cda4d": [9],
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(value: str) -> str:
    value = re.sub(r"<!--.*?-->", " ", value, flags=re.S)
    return re.sub(r"\s+", " ", value).strip()


def source_path(raw: str) -> Path:
    path = Path(raw)
    options = [path] if path.is_absolute() else [ROOT / path, SOURCE_ROOT / path]
    return next((candidate for candidate in options if candidate.is_file()), options[0])


def quotes_for(body: str, source_text: str) -> list[str]:
    body = re.sub(r"\n\s*\n\s*(?:8|9|16|17|32)\s*$", "", body)
    pieces = [part.strip() for part in re.split(r"\n\s*\n", body) if norm(part)]
    quotes = [part for part in pieces if not re.fullmatch(r"\d{1,3}", part)]
    assert quotes and all(norm(quote) in norm(source_text) for quote in quotes), body[:220]
    return quotes


def frontmatter_value(text: str, key: str) -> str:
    match = re.search(rf"^{re.escape(key)}:\s*(.*?)\s*$", text, flags=re.M)
    assert match, key
    return match.group(1)


def main() -> None:
    packets = [json.loads(line) for line in PACKETS.read_text(encoding="utf-8").splitlines() if line.strip()]
    selected = [packet for packet in packets if packet["batch"] in BATCHES]
    assert [packet["batch"] for packet in selected] == BATCHES
    expected_bodies = {body["id"]: body for packet in selected for body in packet["bodies"]}
    expected_units = {unit["id"]: (body, unit) for packet in selected for body in packet["bodies"] for unit in body["units"]}
    assert len(expected_bodies) == 12 and len(expected_units) == 12

    bindings = [json.loads(line) for path in (BINDINGS, SCOPE_BINDINGS)
                for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def binding_for(body_id: str) -> dict:
        source_unit_id = body_id.split("|", 1)[1]
        canonical = body_id.split("::coverage_batch_", 1)[0]
        return next(row for row in bindings
                    if row.get("source_unit_id") == source_unit_id
                    and (row.get("canonical_family") == canonical
                         or re.split(r"::coverage_batch_\d+", row.get("packet_id", ""), maxsplit=1)[0] == canonical))

    review_units: list[dict] = []
    review_bodies: list[dict] = []
    source_files: dict[Path, tuple[str, str, str]] = {}
    for body_id, body in expected_bodies.items():
        binding = binding_for(body_id)
        record = binding["source_records"][0]
        source = source_path(record["source_md"])
        assert source.is_file()
        source_text = source.read_text(encoding="utf-8")
        doc_hash = sha(source)
        declared_pdf = frontmatter_value(source_text, "source_pdf")
        pdf = Path(declared_pdf)
        declared_pdf_hash = frontmatter_value(source_text, "source_sha256")
        assert pdf.is_file() and sha(pdf) == declared_pdf_hash
        source_files[source] = (doc_hash, str(pdf), declared_pdf_hash)
        page_span = PAGE_BY_SUFFIX[body_id.split("|sourcebody:", 1)[1]]
        quotes = quotes_for(body["body"], source_text)
        pdf_ev = {
            "source_pdf": str(pdf), "pdf_sha256": declared_pdf_hash,
            "page": page_span[0], "pages": page_span,
            "quote": " ".join(norm(quote) for quote in quotes),
            "review_method": "Codex visual inspection of the pinned signed PDF printed page(s) " + ", ".join(map(str, page_span)),
        }
        review_bodies.append({
            "body_id": body_id, "body_sha256": body["body_sha256"],
            "verdict": "complete_local", "reviewer": "Codex /root (manual source-grounded review)",
            "reason": "The selected local body and its attached atomic fact(s) match the pinned document text and visually inspected signed-PDF page(s). Completeness is local to this selected body and does not establish current legal validity or whole-article completeness.",
            "official_pdf_evidence": pdf_ev, "train_admitted": False,
        })
        for unit in body["units"]:
            uid = unit["id"]
            reason = "The fact is supported by the exact local provision and its signed-PDF passage. Dates, values, actors, conditions and exceptions are retained as stated in the source; cross-references are not expanded beyond the text in this body."
            review_units.append({
                "unit_id": uid, "body_id": body_id, "body_sha256": body["body_sha256"],
                "fact": unit["fact"], "fact_sha256": hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest(),
                "verdict": "supported", "reviewer": "Codex /root (manual source-grounded review)",
                "direct_evidence": {
                    "chunk_id": record.get("chunk_id"), "quotes": quotes,
                    "source_md": str(source), "source_file_sha256": doc_hash,
                    "ledger_content_hash_kind": "chunk_content_hash_not_file_hash",
                },
                "official_pdf_evidence": pdf_ev,
                "heading_context_evidence": body.get("heading_context", []),
                "dependency_evidence": [], "reason": reason,
                "train_admitted": False, "dataset_promotion": False,
            })

    review_path = HERE / "batches-075-076-review.json"
    review = {
        "schema": "codex-source-coverage-review-v1",
        "review_revision": "semantic-remaining-v47-codex",
        "input_packet": str(PACKETS.relative_to(ROOT)), "input_packet_sha256": sha(PACKETS),
        "packet_hashes": {str(packet["batch"]): packet["packet_sha256"] for packet in selected},
        "bindings_path": str(BINDINGS.relative_to(ROOT)), "bindings_sha256": sha(BINDINGS),
        "scope_bindings_path": str(SCOPE_BINDINGS.relative_to(ROOT)), "scope_bindings_sha256": sha(SCOPE_BINDINGS),
        "source_documents": {str(path): metadata[0] for path, metadata in sorted(source_files.items())},
        "source_location": "TT-12-2025-BXD Article 14 clause 3(b) and Article 15 clause 1 points a-đ (signed PDF p.8), plus Article 15 clause 2 points a-đ (signed PDF p.9).",
        "reviewer": "Codex /root (manual source-grounded review)", "batches": BATCHES,
        "unit_count": len(review_units), "body_count": len(review_bodies),
        "unit_verdicts": dict(Counter(row["verdict"] for row in review_units)),
        "body_verdicts": {name: sum(row["verdict"] == name for row in review_bodies)
                           for name in ("complete_local", "gap", "excluded_locator", "excluded_dependency")},
        "units": review_units, "bodies": review_bodies,
        "train_admitted": False, "dataset_promotion": False,
        "limitations": [
            "Visually inspected TT-12-2025-BXD printed pages 8-9 against the signed-PDF hash recorded for the instrument.",
            "Article 14(3)(b) closes the previously identified missing triple-axle range in the selected Article 14 facts; the verdict is local to this one body and not a validity conclusion.",
            "Article 15 is not complete: the source page also contains later limits and clauses outside batches 75-76, including other tractor-semitrailer and trailer combinations. Do not treat this review as full Article 15 coverage.",
            "The bounded 613-unit denominator remains unverified as the whole corpus. No TRAIN admission or dataset promotion is authorized by this review.",
        ],
    }
    review_path.write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    progress = json.loads(BASE_PROGRESS.read_text(encoding="utf-8"))
    cov = progress["coverage"]
    cov["supported_units"] += len(review_units)
    cov["reviewed_units"] += len(review_units)
    cov["unreviewed_units"] -= len(review_units)
    cov["complete_local_bodies"] += len(review_bodies)
    cov["unreviewed_bodies"] -= len(review_bodies)
    progress["as_of"] = "2026-11-01"
    progress["source_coverage_manual_codex_v3"] = {
        "batches": BATCHES, "bodies_reviewed": len(review_bodies), "units_reviewed": len(review_units),
        "reviewer": "Codex /root (manual source-grounded review)",
        "review_artifact": str(review_path.relative_to(ROOT)),
        "train_admitted": False, "dataset_promotion": False,
    }
    progress["provider_route"] = {
        "decision": "user_requested_codex_only_no_9router", "requests_in_this_review": 0,
        "prior_gemini_silent_attempts_are_quota_evidence": False,
    }
    progress["next_action"] = "Continue bounded source-grounded Codex review at v10 batch 77 in a new hash-pinned revision. Preserve immutable prior reviews. Do not admit TRAIN until the actual corpus denominator, controller dispositions, source-group/protected splits, independent validation/test and TRAIN-readiness gates are verified."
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
        **{str(path): sha(path) for path in source_files},
        **{metadata[1]: metadata[2] for metadata in source_files.values()},
    }
    verifier = HERE / "verify_v46.py"
    outputs = {review_path.name: sha(review_path), progress_path.name: sha(progress_path),
               Path(__file__).name: sha(Path(__file__))}
    if verifier.is_file():
        outputs[verifier.name] = sha(verifier)
    manifest = {
        "schema": "codex-source-coverage-review-manifest-v1",
        "review_revision": "semantic-remaining-v47-codex", "inputs": inputs,
        "outputs": outputs, "provider_calls": 0,
        "reviewer": "Codex /root (manual source-grounded review)", "train_admitted": False,
    }
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "artifact": str(HERE.relative_to(ROOT)), "batches": BATCHES,
        "units": len(review_units), "supported": len(review_units), "bodies": len(review_bodies),
        "complete_local": len(review_bodies), "reviewed": cov["reviewed_units"],
        "pending": cov["unreviewed_units"], "reviewed_percent": cov["reviewed_percent_of_bounded_units"],
        "provider_calls": 0, "train_admitted": False,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
