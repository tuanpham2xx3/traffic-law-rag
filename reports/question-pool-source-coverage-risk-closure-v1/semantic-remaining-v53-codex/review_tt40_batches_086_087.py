from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"
PREV = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v52-codex"
PACKETS = V10 / "packets.jsonl"
PDF = HERE / "source_refs/TT-40-2025-TT-BXD-official.pdf"
PDF_URL = "https://www.moc.gov.vn/Images/FileVanBan/BXD_40-2025-TT-BXD_28112025.pdf"
BATCHES = [86, 87]
PAGES = {
    "89209343fc8d6a4a1a6f1f43": [1, 2], "269ec307d7f0629e894e0e68": [2],
    "d4a1bd4b59e7155b888da9f3": [2], "8546d4f2d92c3593c2c5c945": [2],
    "3748b1caa07c3f2ffdddce93": [2], "efad0f25851aecd13dbcc97f": [2],
    "f3681450f310c95144c98f1f": [2], "792467024db20eb89ad4f398": [2],
    "37ab76b5c60deb5ee24654d5": [2, 3], "9c5bbdf75219a94328f6857f": [3],
}
DEP_CLAUSE3 = "62c89f274ac155fe0343c288aa7f308986744f91"


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def norm(value: str) -> str:
    value = re.sub(r"(?m)^\s*[1-3]\s*$", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def main() -> None:
    packets = [json.loads(x) for x in PACKETS.read_text(encoding="utf-8").splitlines() if x.strip()]
    selected = [p for p in packets if p["batch"] in BATCHES]
    assert [p["batch"] for p in selected] == BATCHES
    bodies = {b["id"]: (p["batch"], b) for p in selected for b in p["bodies"]
              if b["canonical_family"] == "TT-40-2025-BXD::dieu_3"}
    units = [(batch, body, unit) for batch, body in bodies.values() for unit in body["units"]]
    assert len(bodies) == 10 and len(units) == 10

    pdf_doc = fitz.open(PDF)
    page_text = {i + 1: pdf_doc[i].get_text() for i in range(len(pdf_doc))}
    full_text = norm(" ".join(page_text.values()))
    pdf_hash = sha(PDF)
    assert len(pdf_doc) == 3
    assert "40/2025/TT-BXD" in full_text and "20 tháng 01 năm 2026" in full_text

    unit_rows = []
    body_rows = []
    for body_id, (batch, body) in bodies.items():
        suffix = body_id.split("|sourcebody:", 1)[1]
        pages = PAGES[suffix]
        segments = [x.strip() for x in re.split(r"\n\s*\n", body["body"]) if x.strip()]
        assert segments and all(norm(segment) in full_text for segment in segments), body_id
        # Clause 8(b)'s opening condition and point b are separated by point a in
        # the official PDF, so preserve them as two distinct exact quote segments.
        body_rows.append({
            "body_id": body_id, "body_sha256": body["body_sha256"],
            "verdict": "complete_external_primary_source", "reviewer": "Codex /root (manual source-grounded review)",
            "official_pdf_evidence": {"url": PDF_URL, "local_copy": str(PDF.relative_to(ROOT)),
                "pdf_sha256": pdf_hash, "pages": pages,
                "quotes": segments, "page_labels": "printed page numbers 2-3; PDF has 3 pages"},
            "source_markdown_status": "not present in current checkout; review uses separately hash-pinned official PDF",
            "train_admitted": False,
        })
        for unit in body["units"]:
            uid = unit["id"]
            deps = []
            if uid == "ec54fd42eb863f355bb19ebab6559ae49589b2eb":
                dep_body = next(b for _, b in bodies.values() if any(u["id"] == DEP_CLAUSE3 for u in b["units"]))
                dep_quotes = [x.strip() for x in re.split(r"\n\s*\n", dep_body["body"]) if x.strip()]
                assert all(norm(q) in full_text for q in dep_quotes)
                deps.append({"unit_id": DEP_CLAUSE3, "quote_segments": dep_quotes,
                    "role": "cross-reference dependency; clause 3 specifies the reimbursable additional costs"})
            unit_rows.append({
                "unit_id": uid, "body_id": body_id, "body_sha256": body["body_sha256"],
                "fact": unit["fact"], "fact_sha256": sha_bytes(unit["fact"].encode("utf-8")),
                "verdict": "supported", "reviewer": "Codex /root (manual source-grounded review)",
                "direct_evidence": {"packet_batch": batch, "packet_sha256": next(p["packet_sha256"] for p in selected if p["batch"] == batch),
                    "quote_segments": segments, "official_source_url": PDF_URL, "official_pdf_sha256": pdf_hash,
                    "source_markdown_missing": True},
                "official_pdf_evidence": {"url": PDF_URL, "local_copy": str(PDF.relative_to(ROOT)),
                    "pdf_sha256": pdf_hash, "pages": pages, "quotes": segments,
                    "review_method": "Visual inspection of official PDF page image; text extraction used only to verify exact quote presence"},
                "dependency_evidence": deps,
                "reason": "The required fact preserves the actor, condition, amount/limit and exception stated in the official text. This confirms source wording only; it does not establish current legal validity, corpus approval or training eligibility.",
                "train_admitted": False, "dataset_promotion": False,
            })

    review_path = HERE / "batches-086-087-review.json"
    review = {
        "schema": "codex-source-coverage-review-v1", "review_revision": "semantic-remaining-v53-codex",
        "input_packet": str(PACKETS.relative_to(ROOT)), "input_packet_sha256": sha(PACKETS),
        "packet_hashes": {str(p["batch"]): p["packet_sha256"] for p in selected},
        "official_source": {"instrument": "Thông tư 40/2025/TT-BXD", "issuer": "Bộ Xây dựng",
            "url": PDF_URL, "pdf": str(PDF.relative_to(ROOT)), "pdf_sha256": pdf_hash,
            "corroborating_government_record": "https://vanban.chinhphu.vn/?docid=216144&orggroupid=4&pageid=27160"},
        "batches": BATCHES, "unit_count": len(unit_rows), "body_count": len(body_rows),
        "unit_verdicts": dict(Counter(x["verdict"] for x in unit_rows)),
        "body_verdicts": dict(Counter(x["verdict"] for x in body_rows)),
        "units": unit_rows, "bodies": body_rows, "reviewer": "Codex /root (manual source-grounded review)",
        "train_admitted": False, "dataset_promotion": False,
        "limitations": [
            "The source Markdown path recorded in the local ledger is absent. This review uses the Ministry of Construction's official PDF fetched on 2026-11-01 and stores its bytes/hash in this immutable revision.",
            "The official PDF pages were visually inspected. The body for clause 8(b) has two separated quote segments because point a occurs between the opening condition and point b in the source layout.",
            "The evidence verifies source text, not whether this instrument is currently effective or whether the local corpus has approved/promoted it.",
            "No provider calls, TRAIN admission or dataset promotion occurred. The bounded 613-unit set is not proven to represent the whole corpus.",
        ],
    }
    review_path.write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    progress = json.loads((PREV / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
    cov = progress["coverage"]
    cov["supported_units"] += 10; cov["reviewed_units"] += 10; cov["unreviewed_units"] -= 10
    cov["external_primary_source_bodies"] = cov.get("external_primary_source_bodies", 0) + 10
    cov["source_reviewed_bodies"] = cov["complete_local_bodies"] + cov["external_primary_source_bodies"]
    cov["source_reviewed_percent_of_bodies"] = round(cov["source_reviewed_bodies"] / cov["bodies"] * 100, 2)
    cov["unreviewed_bodies"] -= 10
    progress["as_of"] = "2026-11-01"
    progress["source_coverage_manual_codex_v4"] = {"batches": BATCHES, "bodies_reviewed": 10,
        "units_reviewed": 10, "reviewer": "Codex /root (manual source-grounded review)",
        "review_artifact": str(review_path.relative_to(ROOT)), "evidence": "official ministry PDF; source Markdown absent",
        "train_admitted": False, "dataset_promotion": False}
    progress["provider_route"] = {"decision": "user_requested_codex_only_no_9router", "requests_in_this_review": 0}
    progress["next_action"] = "Reconcile the 613-unit review against controller dispositions, source-family/split registry, protected Gold/heldout records and actual corpus denominator. Do not treat source-text support as TRAIN eligibility."
    cov["supported_percent_of_bounded_units"] = round(cov["supported_units"] / cov["bounded_units"] * 100, 2)
    cov["reviewed_percent_of_bounded_units"] = round(cov["reviewed_units"] / cov["bounded_units"] * 100, 2)
    cov["unreviewed_percent_of_bounded_units"] = round(cov["unreviewed_units"] / cov["bounded_units"] * 100, 2)
    cov["complete_local_percent_of_bodies"] = round(cov["complete_local_bodies"] / cov["bodies"] * 100, 2)
    progress_path = HERE / "root-progress-audit-v1.json"
    progress_path.write_text(json.dumps(progress, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    inputs = {str(PACKETS.relative_to(ROOT)): sha(PACKETS), str(PREV / "root-progress-audit-v1.json"): sha(PREV / "root-progress-audit-v1.json"),
        str(PREV / "batches-085-086-review.json"): sha(PREV / "batches-085-086-review.json"),
        str(PREV / "manifest.json"): sha(PREV / "manifest.json"), str(PDF.relative_to(ROOT)): pdf_hash}
    outputs = {review_path.name: sha(review_path), progress_path.name: sha(progress_path), Path(__file__).name: sha(Path(__file__)),
        "verify_v53.py": sha(HERE / "verify_v53.py")}
    manifest = {"schema": "codex-source-coverage-review-manifest-v1", "review_revision": "semantic-remaining-v53-codex",
        "inputs": inputs, "outputs": outputs, "provider_calls": 0, "reviewer": "Codex /root (manual source-grounded review)", "train_admitted": False}
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"artifact": str(HERE.relative_to(ROOT)), "batches": BATCHES, "units_supported": 10,
        "bodies_supported": 10, "supported_total": cov["supported_units"], "reviewed_total": cov["reviewed_units"],
        "pending": cov["unreviewed_units"], "reviewed_percent": cov["reviewed_percent_of_bounded_units"],
        "provider_calls": 0, "train_admitted": False}, ensure_ascii=False))


if __name__ == "__main__":
    main()
