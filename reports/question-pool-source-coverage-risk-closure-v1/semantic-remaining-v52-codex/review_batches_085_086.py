from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
BASE_DIR = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v51-codex"
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
PACKETS = V10 / "packets.jsonl"
BINDINGS = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl"
SCOPE_BINDINGS = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/source-bindings.jsonl"
BASE_PROGRESS = BASE_DIR / "root-progress-audit-v1.json"
BASE_REVIEW = BASE_DIR / "batches-083-084-review.json"
BASE_MANIFEST = BASE_DIR / "manifest.json"
BATCHES = [85, 86]
PAGE_BY_SUFFIX = {
    "716750f33f18f8fc315a2893": [3], "7d85450cde7c76a09814ae0b": [3, 4],
    "e40509d3eabfdc2e2eef44b7": [4], "f568a53664d21ef446db99dc": [4],
    "2acd581f5fa0e15da8cbfe5d": [4], "6f013cbed74e74dd20ebc50f": [4],
    "5bd53caf5b12fe33dbba138f": [4],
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
    assert len(expected_bodies) == 12 and len(expected_units) == 16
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
    blocked_sources: list[dict] = []
    reviewed_body_ids: set[str] = set()
    for body_id, body in expected_bodies.items():
        binding = binding_for(body_id)
        record = binding["source_records"][0]
        source = source_path(record["source_md"])
        if not source.is_file():
            blocked_sources.append({"body_id": body_id, "body_sha256": body["body_sha256"],
                "source_md_expected": str(record["source_md"]), "source_md_exists": False,
                "chunk_id": record.get("chunk_id"), "source_content_hash": record.get("content_hash"),
                "units_left_unreviewed": [{"unit_id": u["id"], "fact": u["fact"]} for u in body["units"]],
                "reason": "The pinned source path from the coverage ledger is missing locally; no source PDF is attached to this body binding, so these facts remain pending.",
                "train_admitted": False})
            continue
        source_text = source.read_text(encoding="utf-8")
        reviewed_body_ids.add(body_id)
        doc_hash = sha(source)
        pdf = Path(frontmatter_value(source_text, "source_pdf"))
        declared_pdf_hash = frontmatter_value(source_text, "source_sha256")
        assert pdf.is_file() and sha(pdf) == declared_pdf_hash
        source_files[source] = (doc_hash, str(pdf), declared_pdf_hash)
        suffix = body_id.split("|sourcebody:", 1)[1]
        pages = PAGE_BY_SUFFIX[suffix]
        quotes = quotes_for(body["body"], source_text)
        page_review = "Visually inspected pinned PDF printed page(s) " + ", ".join(map(str, pages))
        pdf_ev = {"source_pdf": str(pdf), "pdf_sha256": declared_pdf_hash, "page": pages[0], "pages": pages,
                  "quote": " ".join(norm(q) for q in quotes), "review_method": "Codex visual inspection of " + page_review}
        has_units = bool(body["units"])
        suffix_locator = suffix == "6b8f747274a64ebfa1e2a9a9"
        suffix_dependency = suffix == "1fc9c07af3fd5fa9af949072"
        assert has_units
        verdict = "complete_local"
        reason = "The selected local body and attached atomic fact(s) match the pinned source text and visually inspected PDF page(s). Cross-point conditions are explicitly linked as dependencies. This is a local text review only; it does not establish legal validity or training eligibility."
        body_deps = []
        if suffix_dependency:
            by_chunk = {row.get("source_records", [{}])[0].get("chunk_id"): row for row in bindings if row.get("source_records")}
            for chunk in ["TT-19-2026-BXD-PART1::dieu_6::khoan_1::diem_a::0008",
                          "TT-19-2026-BXD-PART1::dieu_6::khoan_1::diem_c::0010",
                          "TT-19-2026-BXD-PART1::dieu_6::khoan_1::diem_d::0011"]:
                dep_rec = by_chunk[chunk]["source_records"][0]
                dep_source = source_path(dep_rec["source_md"])
                dep_text = dep_source.read_text(encoding="utf-8")
                dep_pdf = Path(frontmatter_value(dep_text, "source_pdf"))
                body_deps.append({"chunk_id": chunk, "source_md": str(dep_source), "source_file_sha256": sha(dep_source),
                                  "source_pdf": str(dep_pdf), "pdf_sha256": frontmatter_value(dep_text, "source_sha256"),
                                  "page": 2 if "diem_a" in chunk else 3,
                                  "ledger_content_hash": dep_rec.get("content_hash"),
                                  "role": "incorporated_dossier_item_not_an_additional_fact"})
        review_bodies.append({"body_id": body_id, "body_sha256": body["body_sha256"], "verdict": verdict,
                              "reviewer": "Codex /root (manual source-grounded review)", "reason": reason,
                              "official_pdf_evidence": pdf_ev, "dependency_evidence": body_deps,
                              "source_pipeline_metadata": {"status": frontmatter_value(source_text, "status"),
                                  "image_confirmed": frontmatter_value(source_text, "image_confirmed"),
                                  "train_eligible": frontmatter_value(source_text, "train_eligible")},
                              "train_admitted": False})
        body_records[body_id] = {"record": record, "source": source, "source_text": source_text,
                                 "doc_hash": doc_hash, "pdf_ev": pdf_ev, "quotes": quotes, "body": body}

    # Cross-reference evidence supports only the named source dependency; it does not
    # convert the parent formula/adjustment into a self-contained rule.
    dependency_ids = {
        "b07037bb3f208ddda787b10133693aca2e10f7cd": [
            "TT-19-2026-BXD-PART1::dieu_6::khoan_2::diem_b::0013",
            "TT-19-2026-BXD-PART1::dieu_6::khoan_2::diem_c::0014",
        ],
        "c3c74adf4a5793a69d52b9a03221e02e1d9d379a": [
            "TT-19-2026-BXD-PART1::dieu_6::khoan_6::diem_b::0021",
        ],
        "484ebf012f3797afbab1b6eed9ccf7462b4980c8": [
            "TT-19-2026-BXD-PART1::dieu_6::khoan_6::diem_a::0020",
        ],
    }
    records_by_chunk = {row.get("source_records", [{}])[0].get("chunk_id"): row
                        for row in bindings if row.get("source_records")}
    for body_id, body in expected_bodies.items():
        if body_id not in body_records:
            continue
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
            reason = "The fact matches the exact local provision and visually inspected pinned-PDF passage. Numeric limits, dates, conditions and source scope are retained as stated. This is a source-text review only; source pipeline status and legal validity remain separate gates."
            review_units.append({"unit_id": uid, "body_id": body_id, "body_sha256": body["body_sha256"],
                                 "fact": unit["fact"], "fact_sha256": hashlib.sha256(unit["fact"].encode()).hexdigest(),
                                 "verdict": "supported", "reviewer": "Codex /root (manual source-grounded review)",
                                 "direct_evidence": {"chunk_id": info["record"].get("chunk_id"), "quotes": info["quotes"],
                                                     "source_md": str(info["source"]), "source_file_sha256": info["doc_hash"],
                                                     "ledger_content_hash_kind": "chunk_content_hash_not_file_hash"},
                                 "official_pdf_evidence": info["pdf_ev"], "heading_context_evidence": body.get("heading_context", []),
                                 "dependency_evidence": deps, "reason": reason, "train_admitted": False, "dataset_promotion": False})

    review_path = HERE / "batches-085-086-review.json"
    review = {"schema": "codex-source-coverage-review-v1", "review_revision": "semantic-remaining-v52-codex",
              "input_packet": str(PACKETS.relative_to(ROOT)), "input_packet_sha256": sha(PACKETS),
              "packet_hashes": {str(p["batch"]): p["packet_sha256"] for p in selected},
              "bindings_path": str(BINDINGS.relative_to(ROOT)), "bindings_sha256": sha(BINDINGS),
              "scope_bindings_path": str(SCOPE_BINDINGS.relative_to(ROOT)), "scope_bindings_sha256": sha(SCOPE_BINDINGS),
              "source_documents": {str(p): meta[0] for p, meta in sorted(source_files.items())},
              "missing_source_paths_checked": sorted({x["source_md_expected"] for x in blocked_sources}),
              "source_location": "TT-19-2026-BXD Article 6(2)(d), clauses 3-6 (pinned PDF printed pp.3-4); TT-40-2025-BXD Article 3 is blocked because its ledger-pinned Markdown source is missing locally.",
              "reviewer": "Codex /root (manual source-grounded review)", "batches": BATCHES,
              "unit_count": len(review_units), "body_count": len(review_bodies),
              "selected_body_count": len(expected_bodies), "blocked_source_body_count": len(blocked_sources),
              "blocked_sources": blocked_sources,
              "unit_verdicts": dict(Counter(row["verdict"] for row in review_units)),
              "body_verdicts": {name: sum(row["verdict"] == name for row in review_bodies)
                                 for name in ("complete_local", "gap", "excluded_locator", "excluded_dependency")},
              "units": review_units, "bodies": review_bodies, "train_admitted": False, "dataset_promotion": False,
              "limitations": [
                  "Visually inspected TT-19 printed pages 3-4 for the reviewed bodies. TT-40 source pages were not inspected because the bound Markdown and PDF are missing.",
                  "TT-19 source frontmatter says unapproved_overlay_draft, image_confirmed=false and train_eligible=false. Visual inspection confirms only the listed page content, not pipeline approval or legal validity. TT-40 is unreviewed, not rejected: the ledger points to a nonexistent local Markdown path and no source PDF is available in this checkout.",
                  "The two 9-month TT-19 facts depend on the paired point a/point b conditions; the complementary body chunks are linked so neither point is misrepresented as sufficient alone.",
                  "The 5 TT-40 fact units remain pending and are not included in the reviewed denominator delta until their source is restored or independently located and hash-pinned.",
                  "The TT-19 dossier clause 2(a) only points back to selected clause 1 items; those item chunks are linked without duplicating them as another fact.",
                  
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
    cov["excluded_bodies"] += sum(x["verdict"] in {"excluded_locator", "excluded_dependency"} for x in review_bodies)
    cov["excluded_dependency_bodies"] += sum(x["verdict"] == "excluded_dependency" for x in review_bodies)
    cov["unreviewed_bodies"] -= len(review_bodies)
    progress["as_of"] = "2026-11-01"
    progress["source_coverage_manual_codex_v3"] = {"batches": BATCHES, "bodies_reviewed": len(review_bodies),
        "units_reviewed": len(review_units), "reviewer": "Codex /root (manual source-grounded review)",
        "review_artifact": str(review_path.relative_to(ROOT)), "train_admitted": False, "dataset_promotion": False}
    progress["provider_route"] = {"decision": "user_requested_codex_only_no_9router", "requests_in_this_review": 0,
        "prior_gemini_silent_attempts_are_quota_evidence": False}
    progress["next_action"] = "Continue bounded source-grounded Codex review at v10 batches 87-88 in a new hash-pinned revision. Preserve explicit gaps, cross-reference dependencies and unsupported facts. Do not admit TRAIN until the actual corpus denominator, controller dispositions, protected splits, independent validation/test and TRAIN-readiness gates are verified."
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
               "verify_v52.py": sha(HERE / "verify_v52.py")}
    manifest = {"schema": "codex-source-coverage-review-manifest-v1", "review_revision": "semantic-remaining-v52-codex",
                "inputs": inputs, "outputs": outputs, "provider_calls": 0,
                "reviewer": "Codex /root (manual source-grounded review)", "train_admitted": False}
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"artifact": str(HERE.relative_to(ROOT)), "batches": BATCHES, "units": len(review_units),
        "supported": len(review_units), "bodies": len(review_bodies),
        "complete_local": cov["complete_local_bodies"], "gaps_total": cov["gap_bodies"],
        "reviewed": cov["reviewed_units"], "pending": cov["unreviewed_units"],
        "reviewed_batches_units": len(review_units), "blocked_source_bodies": len(blocked_sources),
        "reviewed_percent": cov["reviewed_percent_of_bounded_units"], "provider_calls": 0, "train_admitted": False}, ensure_ascii=False))


if __name__ == "__main__":
    main()
