from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
V43 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v43-codex"
PACKETS = V10 / "packets.jsonl"
BINDINGS = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl"
SCOPE_BINDINGS = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/source-bindings.jsonl"
BASE_PROGRESS = V43 / "root-progress-audit-v1.json"
BASE_REVIEW = V43 / "batches-067-068-review.json"
BASE_MANIFEST = V43 / "manifest.json"
PDF = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/tt-12-2025-bca/15-bca.signed.pdf"
SOURCE_ROOT = Path(r"C:\PROJECT\GP-corpus-clean-v2")
BATCHES = [69, 70]
PDF_HASH = "307f993f81e3949da59812a0cbabef58f6d1c4b62caecf8362b84c65ae949ed3"
PAGES = {
    "fdc40deef9aa1d9cb1a45d89": [12], "b601260bb223a47b72e2aafc": [12],
    "d059be1438be46510d3d6905": [12], "78e44392d3b44ba98f6c308f": [12],
    "bb51e0130d24de40d3ef1744": [12], "5fcd1b364e7748bf79a0c94b": [12],
    "6d86040c13bd6cd0cd4679f3": [13], "61736c47259796677d2a0459": [13],
    "3ae100fac5993d1f8650bb48": [13], "7899620bf88dd863c82562ba": [13],
    "f7a9c91f571670d6741e1eb0": [13], "182f2f96dc8dc77cba8cf4dd": [13],
}
DEPENDENCIES = {
    "454b5b87ee0c740e22285be88dd21b2f2258f9bc": [
        "4f35710cc0f503a918b3fca8c87bfaedb5357aa1",
        "5dd323b0267033cdb939ca7a065642c84846fa2d",
        "734f9c8872e37ea00b8aee4c512d36438b3092e9",
    ],
    "78493468371071fcfcbd4ac21b2033fba8155006": [
        "4f35710cc0f503a918b3fca8c87bfaedb5357aa1",
    ],
    "b56fa28a9d8dce88546d4f0d232c49f313e7ee30": [
        "cdca5b178be50c04070282834b4c3702424c3289",
    ],
}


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
    pieces = [re.sub(r"<!--.*?-->", " ", part, flags=re.S).strip() for part in re.split(r"\n\s*\n", body)]
    quotes = [part for part in pieces if norm(part)]
    assert quotes and all(norm(q) in norm(source) for q in quotes), body[:160]
    return quotes


def main() -> None:
    packets = [json.loads(line) for line in PACKETS.read_text(encoding="utf-8").splitlines() if line.strip()]
    selected = [p for p in packets if p["batch"] in BATCHES]
    assert [p["batch"] for p in selected] == BATCHES
    all_relevant_packets = [p for p in packets if p["batch"] in {67, 68, 69, 70}]
    bodies_by_unit = {u["id"]: b for p in all_relevant_packets for b in p["bodies"] for u in b["units"]}
    units_by_id = {u["id"]: u for p in all_relevant_packets for b in p["bodies"] for u in b["units"]}
    expected_bodies = {b["id"]: b for p in selected for b in p["bodies"]}
    expected_units = {u["id"]: (b, u) for p in selected for b in p["bodies"] for u in b["units"]}
    assert len(expected_bodies) == len(PAGES) == 12 and len(expected_units) == 12

    bindings = [json.loads(line) for line in BINDINGS.read_text(encoding="utf-8").splitlines() if line.strip()]
    scope = [json.loads(line) for line in SCOPE_BINDINGS.read_text(encoding="utf-8").splitlines() if line.strip()]
    all_bindings = [*bindings, *scope]

    def get_binding(body_id: str):
        source_unit_id = body_id.split("|", 1)[1]
        canonical = body_id.split("::coverage_batch_", 1)[0]
        return next(row for row in all_bindings
                    if (row.get("canonical_family") == canonical or re.split(r"::coverage_batch_\d+", row.get("packet_id", ""), maxsplit=1)[0] == canonical)
                    and row.get("source_unit_id") == source_unit_id)

    unit_rows, body_rows, used_sources = [], [], set()
    target_records = {}
    for uid, body in bodies_by_unit.items():
        if uid not in {u for refs in DEPENDENCIES.values() for u in refs}:
            continue
        binding = get_binding(body["id"])
        record = binding["source_records"][0]
        src = source_path(record["source_md"])
        text = src.read_text(encoding="utf-8")
        used_sources.add(src)
        target_quotes = exact_quotes(body["body"], text)
        target_records[uid] = {
            "chunk_id": record["chunk_id"], "source_locator": body["id"],
            "quotes": target_quotes, "source_md": str(src),
            "source_file_sha256": sha(src), "source_pdf": str(PDF),
            "pdf_sha256": PDF_HASH, "pdf_page": 12 if uid != "cdca5b178be50c04070282834b4c3702424c3289" else 13,
        }

    for body_id, body in expected_bodies.items():
        binding = get_binding(body_id)
        record = binding["source_records"][0]
        source = source_path(record["source_md"])
        source_text = source.read_text(encoding="utf-8")
        used_sources.add(source)
        assert source.is_file()
        pages = PAGES[body_id.split("|sourcebody:", 1)[1]]
        direct_quotes = exact_quotes(body["body"], source_text)
        pdf_evidence = {
            "source_pdf": str(PDF), "pdf_sha256": sha(PDF), "page": pages[0], "pages": pages,
            "quote": norm(body["body"]),
            "review_method": "Codex visual inspection of signed PDF printed pages 12-13",
        }
        body_rows.append({
            "body_id": body_id, "body_sha256": body["body_sha256"],
            "verdict": "complete_local",
            "reviewer": "Codex /root (manual source-grounded review)",
            "reason": "The selected local body and its attached atomic fact were checked against the pinned source and the signed PDF page. Cross-clause expansions carry explicit source-chunk dependencies below. This does not certify the whole article or current legal validity.",
            "official_pdf_evidence": pdf_evidence, "train_admitted": False,
        })
        for unit in body["units"]:
            uid = unit["id"]
            deps = [target_records[x] for x in DEPENDENCIES.get(uid, [])]
            unit_rows.append({
                "unit_id": uid, "body_id": body_id, "body_sha256": body["body_sha256"],
                "fact": unit["fact"], "fact_sha256": hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest(),
                "verdict": "supported", "reviewer": "Codex /root (manual source-grounded review)",
                "direct_evidence": {
                    "chunk_id": record.get("chunk_id"), "quotes": direct_quotes,
                    "source_md": str(source), "source_file_sha256": sha(source),
                    "ledger_content_hash_kind": "chunk_content_hash_not_file_hash",
                },
                "official_pdf_evidence": pdf_evidence,
                "heading_context_evidence": body.get("heading_context", []),
                "dependency_evidence": deps,
                "reason": "The listed information matches the source. Where the fact expands an explicit cross-reference, the referenced local source chunks are separately pinned as dependencies; no outside legal rule is inferred.",
                "train_admitted": False, "dataset_promotion": False,
            })

    result = {
        "schema": "codex-source-coverage-review-v1", "review_revision": "semantic-remaining-v44-codex",
        "input_packet": str(PACKETS.relative_to(ROOT)), "input_packet_sha256": sha(PACKETS),
        "packet_hashes": {str(p["batch"]): p["packet_sha256"] for p in selected},
        "bindings_path": str(BINDINGS.relative_to(ROOT)), "bindings_sha256": sha(BINDINGS),
        "scope_bindings_path": str(SCOPE_BINDINGS.relative_to(ROOT)), "scope_bindings_sha256": sha(SCOPE_BINDINGS),
        "source_documents": {str(path): sha(path) for path in sorted(used_sources)},
        "source_location": "TT-12-2025-BCA Article 17 clauses 1(c,d,đ,e,g), 2, 3(a-c), 4 and 5(a-b), signed PDF printed pages 12-13.",
        "reviewer": "Codex /root (manual source-grounded review)", "batches": BATCHES,
        "unit_count": len(unit_rows), "body_count": len(body_rows),
        "unit_verdicts": dict(Counter(x["verdict"] for x in unit_rows)),
        "body_verdicts": {name: sum(x["verdict"] == name for x in body_rows) for name in ("complete_local", "gap", "excluded_locator", "excluded_dependency")},
        "units": unit_rows, "bodies": body_rows, "train_admitted": False, "dataset_promotion": False,
        "limitations": [
            "Visually reviewed the selected TT-12-2025-BCA Article 17 bodies on printed pages 12-13. No whole-document or current-validity conclusion is made.",
            "Cross-referenced lists were expanded only with explicit local dependencies and signed-PDF page evidence. The review adds no unsourced facts.",
            "The bounded 613-unit tally does not establish the whole-corpus denominator, split safety, independent evaluation or TRAIN readiness.",
        ],
    }
    review_path = HERE / "batches-069-070-review.json"
    review_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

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
    progress["provider_route"] = {"decision": "user_requested_codex_only_no_9router", "requests_in_this_review": 0, "prior_gemini_silent_attempts_are_quota_evidence": False}
    progress["next_action"] = "Continue source-grounded Codex review at v10 batch 71. Keep all reviewed units outside TRAIN. The selected Article 17 clauses 1-5 have now been reviewed across V43-V44; review remaining packet bodies, then reconcile whole-corpus denominator, pending controller dispositions, protected split, independent validation/test and TRAIN-readiness gate."
    cov["supported_percent_of_bounded_units"] = round(cov["supported_units"] / cov["bounded_units"] * 100, 2)
    cov["reviewed_percent_of_bounded_units"] = round(cov["reviewed_units"] / cov["bounded_units"] * 100, 2)
    cov["unreviewed_percent_of_bounded_units"] = round(cov["unreviewed_units"] / cov["bounded_units"] * 100, 2)
    cov["complete_local_percent_of_bodies"] = round(cov["complete_local_bodies"] / cov["bodies"] * 100, 2)
    progress_path = HERE / "root-progress-audit-v1.json"
    progress_path.write_text(json.dumps(progress, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "schema": "codex-source-coverage-review-manifest-v1", "review_revision": "semantic-remaining-v44-codex",
        "inputs": {
            str(PACKETS.relative_to(ROOT)): sha(PACKETS), str(BASE_PROGRESS.relative_to(ROOT)): sha(BASE_PROGRESS),
            str(BASE_REVIEW.relative_to(ROOT)): sha(BASE_REVIEW), str(BASE_MANIFEST.relative_to(ROOT)): sha(BASE_MANIFEST),
            str(BINDINGS.relative_to(ROOT)): sha(BINDINGS), str(SCOPE_BINDINGS.relative_to(ROOT)): sha(SCOPE_BINDINGS),
            str(PDF): sha(PDF), **{str(path): sha(path) for path in used_sources},
        },
        "outputs": {review_path.name: sha(review_path), progress_path.name: sha(progress_path), Path(__file__).name: sha(Path(__file__)), "verify_v44.py": sha(HERE / "verify_v44.py")},
        "provider_calls": 0, "reviewer": "Codex /root (manual source-grounded review)", "train_admitted": False,
    }
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"review": str(review_path), "batches": BATCHES, "units": len(unit_rows), "supported": len(unit_rows), "bodies": len(body_rows), "dependencies": sum(len(x["dependency_evidence"]) for x in unit_rows), "reviewed_percent": cov["reviewed_percent_of_bounded_units"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
