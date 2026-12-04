from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
V41 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v41-codex"
PACKETS = V10 / "packets.jsonl"
BINDINGS = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl"
SCOPE_BINDINGS = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/source-bindings.jsonl"
BASE_PROGRESS = V41 / "root-progress-audit-v1.json"
BASE_REVIEW = V41 / "batches-063-064-review.json"
BASE_MANIFEST = V41 / "manifest.json"
PDF = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v6/raw/nd-67-2023/67-cp.signed.pdf"
SOURCE_ROOT = Path(r"C:\PROJECT\GP-corpus-clean-v2")
BATCHES = [65, 66]
PDF_SHA = "85daf36b0811c11299a0e05b28c4ba2afdd8f9216da1e8652136cf74d00b6933"
PAGES_BY_BODY = {
    "ae1569cb087ae2059391cfbc": [8],
    "90106c227eb58f393608d3b4": [8, 9],
    "59774c92ac3f742ca9c67fd4": [9],
    "5f9a8a0e9f2bcd409c02d8ea": [9],
    "e7a4f1b4ccbeee8d5dbc6225": [9],
    "0d24718cb6ff1cfbb6c3f150": [9, 10],
    "65cfd8c71af40ad8d761c054": [10],
    "105d66c5a4770ba5654f5912": [10],
    "0c3336fb1de3c89870848e21": [10],
    "b627febbe498d6deff0b47b6": [10],
    "e66eb27240eb43be42ec9e50": [10],
    "81b9c8c0e40fad0c69657ac5": [10],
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
    blocks = [re.sub(r"<!--.*?-->", " ", part, flags=re.S).strip() for part in re.split(r"\n\s*\n", body)]
    quotes = [part for part in blocks if norm(part)]
    source_norm = norm(source)
    assert quotes and all(norm(q) in source_norm for q in quotes), body[:180]
    return quotes


def main() -> None:
    packets = [json.loads(line) for line in PACKETS.read_text(encoding="utf-8").splitlines() if line.strip()]
    selected = [p for p in packets if p["batch"] in BATCHES]
    assert [p["batch"] for p in selected] == BATCHES
    expected_bodies = {b["id"]: b for p in selected for b in p["bodies"]}
    expected_units = {u["id"]: (b, u) for p in selected for b in p["bodies"] for u in b["units"]}
    assert len(expected_bodies) == len(PAGES_BY_BODY) == 12
    assert len(expected_units) == 18
    bindings = [json.loads(line) for line in BINDINGS.read_text(encoding="utf-8").splitlines() if line.strip()]
    scope = [json.loads(line) for line in SCOPE_BINDINGS.read_text(encoding="utf-8").splitlines() if line.strip()]
    all_bindings = [*bindings, *scope]

    unit_rows, body_rows, used_sources = [], [], set()
    pdf_doc = "Nghị định 67/2023/NĐ-CP"
    for body_id, body in expected_bodies.items():
        source_unit_id = body_id.split("|", 1)[1]
        family = body_id.split("::coverage_batch_", 1)[0]
        binding = next(
            row for row in all_bindings
            if (row.get("canonical_family") == family or re.split(r"::coverage_batch_\d+", row.get("packet_id", ""), maxsplit=1)[0] == family)
            and row.get("source_unit_id") == source_unit_id
        )
        record = binding["source_records"][0]
        source = source_path(record["source_md"])
        source_text = source.read_text(encoding="utf-8")
        # `content_hash` in these ledger records is a chunk hash, not a whole-file hash.
        # Pin the actual source file bytes in this revision instead of mislabeling it.
        if record.get("source_file_sha256"):
            assert sha(source) == record["source_file_sha256"], body_id
        used_sources.add(source)
        paragraph = body["body"]
        direct_quotes = exact_quotes(paragraph, source_text)
        loc = body_id.split("|sourcebody:", 1)[1]
        pages = PAGES_BY_BODY[loc]
        body_quote = norm(paragraph)
        body_rows.append({
            "body_id": body_id,
            "body_sha256": body["body_sha256"],
            "verdict": "complete_local",
            "reviewer": "Codex /root (manual source-grounded review)",
            "reason": "All atomic facts in this bounded source body were checked against the pinned text and visually inspected on the signed PDF page(s). This is source-relative coverage only; it is not a current-law conclusion or TRAIN admission.",
            "official_pdf_evidence": {
                "source_pdf": str(PDF), "pdf_sha256": PDF_SHA,
                "page": pages[0], "pages": pages, "quote": body_quote,
                "review_method": "Codex visual inspection of signed PDF rendered pages 8-10",
            },
            "train_admitted": False,
        })
        for unit in body["units"]:
            uid = unit["id"]
            unit_rows.append({
                "unit_id": uid, "body_id": body_id,
                "body_sha256": body["body_sha256"],
                "fact": unit["fact"],
                "fact_sha256": hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest(),
                "verdict": "supported",
                "reviewer": "Codex /root (manual source-grounded review)",
                "direct_evidence": {
                    "chunk_id": record.get("chunk_id"),
                    "quotes": direct_quotes,
                    "source_md": str(source),
                    "source_file_sha256": sha(source),
                },
                "official_pdf_evidence": {
                    "source_pdf": str(PDF), "pdf_sha256": PDF_SHA,
                    "page": pages[0], "pages": pages, "quote": body_quote,
                    "review_method": "Codex visual inspection of signed PDF rendered pages 8-10",
                },
                "heading_context_evidence": body.get("heading_context", []),
                "dependency_evidence": [],
                "reason": "The proposition preserves the source actor, triggering conditions, deadline/percentage and scope stated in this fact. The source passage and the corresponding printed page(s) were checked directly.",
                "train_admitted": False,
                "dataset_promotion": False,
            })

    result = {
        "schema": "codex-source-coverage-review-v1",
        "review_revision": "semantic-remaining-v42-codex",
        "input_packet": str(PACKETS.relative_to(ROOT)),
        "input_packet_sha256": sha(PACKETS),
        "packet_hashes": {str(p["batch"]): p["packet_sha256"] for p in selected},
        "bindings_path": str(BINDINGS.relative_to(ROOT)), "bindings_sha256": sha(BINDINGS),
        "scope_bindings_path": str(SCOPE_BINDINGS.relative_to(ROOT)), "scope_bindings_sha256": sha(SCOPE_BINDINGS),
        "source_documents": {str(path): sha(path) for path in sorted(used_sources)},
        "source_location": "Nghị định 67/2023/NĐ-CP, Điều 12 khoản 2 đến khoản 11, signed PDF printed pages 8-10 (v10 batches 65-66)",
        "reviewer": "Codex /root (manual source-grounded review)",
        "batches": BATCHES,
        "unit_count": len(unit_rows), "body_count": len(body_rows),
        "unit_verdicts": dict(Counter(row["verdict"] for row in unit_rows)),
        "body_verdicts": {key: sum(row["verdict"] == key for row in body_rows) for key in ("complete_local", "gap", "excluded_locator", "excluded_dependency")},
        "units": unit_rows, "bodies": body_rows,
        "train_admitted": False, "dataset_promotion": False,
        "limitations": [
            "Visually reviewed only the cited page spans in Nghị định 67/2023/NĐ-CP; this is not a whole-document OCR approval or current-validity conclusion.",
            "Bounded source coverage does not establish whole-corpus coverage, split safety, independent evaluation, or TRAIN readiness.",
            "Claims about compulsory motor-vehicle civil-liability insurance are scoped by the Chapter II heading visually checked on printed page 5 and Article 12 on printed pages 8-10; this does not cover voluntary motor insurance or other insurance products.",
        ],
    }
    review_path = HERE / "batches-065-066-review.json"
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
        "review_artifact": str(review_path.relative_to(ROOT)),
        "train_admitted": False, "dataset_promotion": False,
    }
    progress["provider_route"] = {
        "decision": "user_requested_codex_only_no_9router",
        "requests_in_this_review": 0,
        "prior_gemini_silent_attempts_are_quota_evidence": False,
    }
    progress["next_action"] = "Continue source-grounded Codex review at v10 batch 67. Keep all reviewed units outside TRAIN. PDF review remains page-bounded; ND-166/ND-176 source editions are not globally approved. After the bounded 613-unit scope is reviewed, reconcile whole-corpus denominator, pending controller dispositions, protected split, independent validation/test, and TRAIN-readiness gate."
    cov["supported_percent_of_bounded_units"] = round(cov["supported_units"] / cov["bounded_units"] * 100, 2)
    cov["reviewed_percent_of_bounded_units"] = round(cov["reviewed_units"] / cov["bounded_units"] * 100, 2)
    cov["unreviewed_percent_of_bounded_units"] = round(cov["unreviewed_units"] / cov["bounded_units"] * 100, 2)
    cov["complete_local_percent_of_bodies"] = round(cov["complete_local_bodies"] / cov["bodies"] * 100, 2)
    progress_path = HERE / "root-progress-audit-v1.json"
    progress_path.write_text(json.dumps(progress, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    manifest = {
        "schema": "codex-source-coverage-review-manifest-v1",
        "review_revision": "semantic-remaining-v42-codex",
        "inputs": {
            str(PACKETS.relative_to(ROOT)): sha(PACKETS),
            str(BASE_PROGRESS.relative_to(ROOT)): sha(BASE_PROGRESS),
            str(BASE_REVIEW.relative_to(ROOT)): sha(BASE_REVIEW),
            str(BASE_MANIFEST.relative_to(ROOT)): sha(BASE_MANIFEST),
            str(BINDINGS.relative_to(ROOT)): sha(BINDINGS),
            str(SCOPE_BINDINGS.relative_to(ROOT)): sha(SCOPE_BINDINGS),
            str(PDF): sha(PDF),
            **{str(path): sha(path) for path in used_sources},
        },
        "outputs": {
            review_path.name: sha(review_path), progress_path.name: sha(progress_path),
            Path(__file__).name: sha(Path(__file__)), "verify_v42.py": sha(HERE / "verify_v42.py"),
        },
        "provider_calls": 0, "reviewer": "Codex /root (manual source-grounded review)",
        "train_admitted": False,
    }
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"review": str(review_path), "batches": BATCHES, "units": len(unit_rows), "bodies": len(body_rows), "supported": len(unit_rows), "progress_percent": cov["reviewed_percent_of_bounded_units"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
