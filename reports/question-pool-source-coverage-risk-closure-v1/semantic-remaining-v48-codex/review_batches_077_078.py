from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
BASE_DIR = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v47-codex"
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
PACKETS = V10 / "packets.jsonl"
BINDINGS = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl"
SCOPE_BINDINGS = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/source-bindings.jsonl"
BASE_PROGRESS = BASE_DIR / "root-progress-audit-v1.json"
BASE_REVIEW = BASE_DIR / "batches-075-076-review.json"
BASE_MANIFEST = BASE_DIR / "manifest.json"
BATCHES = [77, 78]
PAGE_BY_SUFFIX = {
    "afeb180045531ad02f341b38": [9],
    "802ec3ecb15d451b96fdda41": [9],
    "91ee8f45b929aa96725dc304": [9],
    "79d302d74f853657a655f9dd": [9, 10],
    "8708b5549b8218b1b7eb9ba7": [10],
    "88221b8f2574688b86184820": [10],
    "2e797f8ff96b0bdd8acdf3d1": [10],
    "1b66f53f1fba8a37cf310032": [10],
    "9aa6de83c21a70a40136ab36": [10],
    "c1f689a42d4b0a23a59a83b6": [10],
    "adf8b1756b5f8aa23fa81695": [10],
    "b7facf52000302cffef87385": [19],
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(value: str) -> str:
    value = re.sub(r"<!--.*?-->", " ", value, flags=re.S)
    return re.sub(r"\s+", " ", value).strip()


def source_path(raw: str) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else ROOT / path


def quotes_for(body: str, source_text: str) -> list[str]:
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
    assert len(expected_bodies) == 12 and len(expected_units) == 14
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
    body_records: dict[str, dict] = {}
    for body_id, body in expected_bodies.items():
        binding = binding_for(body_id)
        record = binding["source_records"][0]
        source = source_path(record["source_md"])
        assert source.is_file()
        source_text = source.read_text(encoding="utf-8")
        doc_hash = sha(source)
        pdf = Path(frontmatter_value(source_text, "source_pdf"))
        declared_pdf_hash = frontmatter_value(source_text, "source_sha256")
        assert pdf.is_file() and sha(pdf) == declared_pdf_hash
        source_files[source] = (doc_hash, str(pdf), declared_pdf_hash)
        suffix = body_id.split("|sourcebody:", 1)[1]
        pages = PAGE_BY_SUFFIX[suffix]
        quotes = quotes_for(body["body"], source_text)
        page_review = "Visually inspected pinned official signed PDF printed page(s) " + ", ".join(map(str, pages))
        pdf_ev = {"source_pdf": str(pdf), "pdf_sha256": declared_pdf_hash, "page": pages[0], "pages": pages,
                  "quote": " ".join(norm(q) for q in quotes), "review_method": "Codex visual inspection of " + page_review}
        has_units = bool(body["units"])
        is_crossref_gap = suffix in {"c1f689a42d4b0a23a59a83b6", "adf8b1756b5f8aa23fa81695"}
        assert has_units != is_crossref_gap
        verdict = "complete_local" if has_units else "gap"
        reason = (
            "The selected local body and its attached atomic fact(s) match the pinned document text and visually inspected signed-PDF page(s). Completeness is local to this selected body; it does not establish current legal validity or whole-article completeness."
            if has_units else
            "This body only incorporates another law by cross-reference (Road Traffic Law Article 49(1)(đ) / Article 33(5)); the referenced rule is not expanded in this packet, so no atomic fact is certified and this body remains a coverage gap."
        )
        review_bodies.append({"body_id": body_id, "body_sha256": body["body_sha256"], "verdict": verdict,
                              "reviewer": "Codex /root (manual source-grounded review)", "reason": reason,
                              "official_pdf_evidence": pdf_ev, "train_admitted": False})
        body_records[body_id] = {"record": record, "source": source, "source_text": source_text,
                                 "doc_hash": doc_hash, "pdf_ev": pdf_ev, "quotes": quotes, "body": body}

    # Cross-reference evidence supports only the named source dependency; it does not
    # convert the parent formula/adjustment into a self-contained rule.
    dependency_ids = {
        "91f0a6a77b808b85fedc0568030a1dab8bae1d6c": [
            "TT-12-2025-BXD-PART1::dieu_15::khoan_1::diem_a::0083",
            "TT-12-2025-BXD-PART1::dieu_15::khoan_1::diem_b::0084",
            "TT-12-2025-BXD-PART1::dieu_15::khoan_1::diem_c::0085",
            "TT-12-2025-BXD-PART1::dieu_15::khoan_1::diem_d::0086",
            "TT-12-2025-BXD-PART1::dieu_15::khoan_1::diem_dd::0087",
            "TT-12-2025-BXD-PART1::dieu_14::khoan_1::0076",
            "TT-12-2025-BXD-PART1::dieu_14::khoan_2::diem_a::0077",
            "TT-12-2025-BXD-PART1::dieu_14::khoan_2::diem_b::0078",
            "TT-12-2025-BXD-PART1::dieu_14::khoan_2::diem_c::0079",
            "TT-12-2025-BXD-PART1::dieu_14::khoan_3::diem_a::0080",
            "TT-12-2025-BXD-PART1::dieu_14::khoan_3::diem_b::0081",
        ],
        "64dec84de91bd59b13ccb6c938c93cdbbc03ed00": [
            "TT-12-2025-BXD-PART1::dieu_15::khoan_2::diem_c::0090",
            "TT-12-2025-BXD-PART1::dieu_15::khoan_2::diem_dd::0092",
        ],
        "d193696dfbe07ca6abc36f771814bab6bb40d1dd": ["TT-12-2025-BXD-PART1::dieu_15::khoan_3::diem_a::0095"],
        "97ba37253b73818a6be6fb0b466d6f3214eacb37": ["TT-12-2025-BXD-PART1::dieu_15::khoan_3::diem_b::0096"],
    }
    records_by_chunk = {row.get("source_records", [{}])[0].get("chunk_id"): row
                        for row in bindings if row.get("source_records")}
    for body_id, body in expected_bodies.items():
        info = body_records[body_id]
        for unit in body["units"]:
            uid = unit["id"]
            deps = []
            for chunk in dependency_ids.get(uid, []):
                dep_record = records_by_chunk[chunk]["source_records"][0]
                dep_source = source_path(dep_record["source_md"])
                dep_text = dep_source.read_text(encoding="utf-8")
                match = re.search(r"^source_sha256:\s*(.*?)\s*$", dep_text, flags=re.M)
                dep_pdf = Path(frontmatter_value(dep_text, "source_pdf"))
                assert match and dep_pdf.is_file()
                deps.append({"chunk_id": chunk, "source_md": str(dep_source), "source_file_sha256": sha(dep_source),
                             "source_pdf": str(dep_pdf), "pdf_sha256": match.group(1),
                             "ledger_content_hash": dep_record.get("content_hash"),
                             "role": "cross_reference_dependency_not_added_fact"})
            reason = "The fact is supported by the exact local provision and signed-PDF passage. Numeric limits, conditions, vehicle configuration, and comparison operators are retained as stated; cross-references are recorded as dependencies and not expanded into extra facts."
            review_units.append({"unit_id": uid, "body_id": body_id, "body_sha256": body["body_sha256"],
                                 "fact": unit["fact"], "fact_sha256": hashlib.sha256(unit["fact"].encode()).hexdigest(),
                                 "verdict": "supported", "reviewer": "Codex /root (manual source-grounded review)",
                                 "direct_evidence": {"chunk_id": info["record"].get("chunk_id"), "quotes": info["quotes"],
                                                     "source_md": str(info["source"]), "source_file_sha256": info["doc_hash"],
                                                     "ledger_content_hash_kind": "chunk_content_hash_not_file_hash"},
                                 "official_pdf_evidence": info["pdf_ev"], "heading_context_evidence": body.get("heading_context", []),
                                 "dependency_evidence": deps, "reason": reason, "train_admitted": False, "dataset_promotion": False})

    review_path = HERE / "batches-077-078-review.json"
    review = {"schema": "codex-source-coverage-review-v1", "review_revision": "semantic-remaining-v48-codex",
              "input_packet": str(PACKETS.relative_to(ROOT)), "input_packet_sha256": sha(PACKETS),
              "packet_hashes": {str(p["batch"]): p["packet_sha256"] for p in selected},
              "bindings_path": str(BINDINGS.relative_to(ROOT)), "bindings_sha256": sha(BINDINGS),
              "scope_bindings_path": str(SCOPE_BINDINGS.relative_to(ROOT)), "scope_bindings_sha256": sha(SCOPE_BINDINGS),
              "source_documents": {str(p): meta[0] for p, meta in sorted(source_files.items())},
              "source_location": "TT-12-2025-BXD Articles 15-16 (signed PDF printed pp.9-10), and TT-14-2025-BXD Article 16(1)(a) (signed PDF printed p.19).",
              "reviewer": "Codex /root (manual source-grounded review)", "batches": BATCHES,
              "unit_count": len(review_units), "body_count": len(review_bodies),
              "unit_verdicts": dict(Counter(row["verdict"] for row in review_units)),
              "body_verdicts": {name: sum(row["verdict"] == name for row in review_bodies)
                                 for name in ("complete_local", "gap", "excluded_locator", "excluded_dependency")},
              "units": review_units, "bodies": review_bodies, "train_admitted": False, "dataset_promotion": False,
              "limitations": [
                  "Visually inspected the hash-pinned TT-12-2025-BXD printed pages 9-10 and TT-14-2025-BXD printed page 19.",
                  "TT-12-BXD Article 16 clauses 4 and 5 only cross-reference the Road Traffic Law; their referenced rules were not in these packet facts, so both are explicitly retained as gaps.",
                  "TT-12-BXD Article 15 clause 3 formula depends on Article 15(1) and Article 14; clause 4 reductions depend on the listed clause 2/3 configurations. Dependencies are linked but not treated as additional facts.",
                  "The bounded 613-unit denominator remains unverified as the whole corpus. No provider call, TRAIN admission or dataset promotion occurred.",
              ]}
    review_path.write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    progress = json.loads(BASE_PROGRESS.read_text(encoding="utf-8"))
    cov = progress["coverage"]
    cov["supported_units"] += len(review_units)
    cov["reviewed_units"] += len(review_units)
    cov["unreviewed_units"] -= len(review_units)
    cov["complete_local_bodies"] += sum(x["verdict"] == "complete_local" for x in review_bodies)
    cov["gap_bodies"] += sum(x["verdict"] == "gap" for x in review_bodies)
    cov["unreviewed_bodies"] -= len(review_bodies)
    progress["as_of"] = "2026-11-01"
    progress["source_coverage_manual_codex_v3"] = {"batches": BATCHES, "bodies_reviewed": len(review_bodies),
        "units_reviewed": len(review_units), "reviewer": "Codex /root (manual source-grounded review)",
        "review_artifact": str(review_path.relative_to(ROOT)), "train_admitted": False, "dataset_promotion": False}
    progress["provider_route"] = {"decision": "user_requested_codex_only_no_9router", "requests_in_this_review": 0,
        "prior_gemini_silent_attempts_are_quota_evidence": False}
    progress["next_action"] = "Continue bounded source-grounded Codex review at v10 batches 79-80 in a new hash-pinned revision. Preserve explicit gaps, cross-reference dependencies and unsupported facts. Do not admit TRAIN until the actual corpus denominator, controller dispositions, protected splits, independent validation/test and TRAIN-readiness gates are verified."
    cov["supported_percent_of_bounded_units"] = round(cov["supported_units"] / cov["bounded_units"] * 100, 2)
    cov["reviewed_percent_of_bounded_units"] = round(cov["reviewed_units"] / cov["bounded_units"] * 100, 2)
    cov["unreviewed_percent_of_bounded_units"] = round(cov["unreviewed_units"] / cov["bounded_units"] * 100, 2)
    cov["complete_local_percent_of_bodies"] = round(cov["complete_local_bodies"] / cov["bodies"] * 100, 2)
    progress_path = HERE / "root-progress-audit-v1.json"
    progress_path.write_text(json.dumps(progress, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    inputs = {str(PACKETS.relative_to(ROOT)): sha(PACKETS), str(BASE_PROGRESS.relative_to(ROOT)): sha(BASE_PROGRESS),
              str(BASE_REVIEW.relative_to(ROOT)): sha(BASE_REVIEW), str(BASE_MANIFEST.relative_to(ROOT)): sha(BASE_MANIFEST),
              str(BINDINGS.relative_to(ROOT)): sha(BINDINGS), str(SCOPE_BINDINGS.relative_to(ROOT)): sha(SCOPE_BINDINGS),
              **{str(path): meta[0] for path, meta in source_files.items()}, **{meta[1]: meta[2] for meta in source_files.values()}}
    outputs = {review_path.name: sha(review_path), progress_path.name: sha(progress_path), Path(__file__).name: sha(Path(__file__)),
               "verify_v48.py": sha(HERE / "verify_v48.py")}
    manifest = {"schema": "codex-source-coverage-review-manifest-v1", "review_revision": "semantic-remaining-v48-codex",
                "inputs": inputs, "outputs": outputs, "provider_calls": 0,
                "reviewer": "Codex /root (manual source-grounded review)", "train_admitted": False}
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"artifact": str(HERE.relative_to(ROOT)), "batches": BATCHES, "units": len(review_units),
        "supported": len(review_units), "bodies": len(review_bodies),
        "complete_local": cov["complete_local_bodies"], "gaps_total": cov["gap_bodies"],
        "reviewed": cov["reviewed_units"], "pending": cov["unreviewed_units"],
        "reviewed_percent": cov["reviewed_percent_of_bounded_units"], "provider_calls": 0, "train_admitted": False}, ensure_ascii=False))


if __name__ == "__main__":
    main()
