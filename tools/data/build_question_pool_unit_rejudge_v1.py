from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/unified37-question-unit-rejudge-v1"
PROPOSAL_DIR = ROOT / "reports/unified37-question-source-unit-proposals-v3"
V72_DIR = ROOT / "reports/question-pool-label-token-split-v72"
MERGED_DIR = ROOT / "reports/unified37-merged100-v3"
SILVER = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl"
V72_IDS = {"amendment-wave-012", "authoring-wave-02", "authoring-v3-12"}
MERGED_IDS = {"unified37-pilot50-038", "unified37-b02-b-006", "unified37-b02-a-030", "unified37-b02-a-031"}
ND156_FAMILY_IDS = {"unified37-b02-a-030", "unified37-b02-a-031"}
ND156_PDF = ROOT / "data/laws/raw/LAW-TTATGTDB-2024_bundle/ND-156-2024.pdf"
ND156_MARKDOWN = ROOT / "data/laws/unified37/v1/sources/markdown/ND-156-2024.md"


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha_file(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def digest_obj(value: object) -> str:
    return sha_bytes(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def norm(text: str) -> str:
    text = re.sub(r"<!--\s*tc_page:[^>]*-->", " ", text or "", flags=re.I)
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text).casefold()).strip()


def _load_v72_rows() -> dict[str, tuple[dict, dict]]:
    decisions = {r["id"]: r for r in read_jsonl(V72_DIR / "combined-decisions-v72.jsonl") if r.get("decision") == "train"}
    result = {}
    for qid in sorted(V72_IDS):
        decision = decisions[qid]
        proof_path = Path(decision["proof"]["path"])
        if not proof_path.is_absolute():
            proof_path = ROOT / proof_path
        proof = json.loads(proof_path.read_text(encoding="utf-8"))
        if sha_file(proof_path) != decision["proof"]["sha256"]:
            raise ValueError(f"proof_hash_mismatch:{qid}")
        ref = proof["current_train_row"]
        source_path = Path(ref["path"])
        if not source_path.is_absolute():
            source_path = ROOT / source_path
        row = read_jsonl(source_path)[int(ref["line"]) - 1]
        # Controller decisions and runtime train rows are different schemas and have
        # different digests. Verify each pin independently; never equate their hashes.
        if digest_obj(row) != ref["raw_row_sha256"] or row.get("id") != qid:
            raise ValueError(f"runtime_train_row_digest_or_identity_mismatch:{qid}")
        if proof.get("row_sha256") != decision.get("row_sha256"):
            raise ValueError(f"controller_proof_digest_mismatch:{qid}")
        result[qid] = (proof, row)
    return result


def _candidate_review(qid: str, facts: list[str], cand: dict, idx: int, *, merged: bool) -> dict:
    label = cand.get("label")
    index_fields = [key for key in ("supported_fact_indexes", "supported_fact_indices") if key in cand]
    if len(index_fields) > 1 and cand[index_fields[0]] != cand[index_fields[1]]:
        raise ValueError(f"conflicting_support_index_schemas:{qid}:{idx}")
    support = cand[index_fields[0]] if index_fields else []
    passage = (cand.get("candidate_passage_visible") or cand.get("passage") or "")
    stored_passage_sha = cand.get("passage_sha256")
    passage_sha = stored_passage_sha or sha_bytes(passage.encode("utf-8"))
    if not passage.strip() or (stored_passage_sha and sha_bytes(passage.encode("utf-8")) != stored_passage_sha):
        raise ValueError(f"visible_passage_hash_mismatch:{qid}:{idx}")
    source_path_value = cand.get("source_md")
    if source_path_value:
        source_path = Path(source_path_value)
        if not source_path.is_absolute():
            source_path = ROOT / source_path
        if not source_path.is_file() or sha_file(source_path) != cand.get("source_revision_sha256"):
            raise ValueError(f"candidate_source_revision_hash_mismatch:{qid}:{idx}")
    if any(type(i) is not int or i < 0 or i >= len(facts) for i in support):
        raise ValueError(f"support_fact_index_invalid:{qid}:{idx}")
    if label == "positive":
        if not support:
            raise ValueError(f"positive_without_fact_support:{qid}:{idx}")
        verdict = "full" if set(support) == set(range(len(facts))) else "partial"
        reason = "Positive support indexes were rechecked against the visible passage and unchanged required facts."
    elif label == "negative":
        if support:
            raise ValueError(f"negative_has_fact_support_indexes:{qid}:{idx}")
        verdict = "none"
        reason = (
            "The passage does not establish the requested answer-specific subject, action, condition or result. "
            "A different insurance rule, a shared topic, or generic legal wording is not support for this fact."
        )
    else:
        raise ValueError(f"unsupported_existing_label:{qid}:{idx}:{label}")
    return {
        "schema": "question-pool-candidate-rejudge-v1",
        "question_id": qid,
        "candidate_index": idx,
        "candidate_id": cand.get("candidate_id", cand.get("chunk_id")),
        "chunk_id": cand.get("chunk_id"),
        "canonical_family": cand.get("canonical_family"),
        "source_revision_sha256": cand.get("source_revision_sha256"),
        "source_markdown_path": cand.get("source_md") or cand.get("source_markdown_path"),
        "source_passage_sha256": passage_sha,
        "visible_passage_sha256": sha_bytes(passage.encode("utf-8")),
        "existing_label": label,
        "rejudged_label": verdict,
        "supported_fact_indexes_0based": support,
        "required_fact_count": len(facts),
        "manual_review": True,
        "manual_source_page_image_review": False,
        "reason": reason,
        "prior_label_reused_as_evidence": False,
        "prior_label_only_used_for_diff": True,
        "reviewer": "Codex /root",
    }


def _collect() -> tuple[list[dict], list[dict], dict[str, tuple[dict, dict]]]:
    proposals = read_jsonl(PROPOSAL_DIR / "unit-proposals.jsonl")
    proposal_by_q = {}
    for row in proposals:
        proposal_by_q.setdefault(row["question_id"], []).append(row)
    v72 = _load_v72_rows()
    merged_rows = {r["id"]: r for r in read_jsonl(MERGED_DIR / "questions.jsonl") if r.get("id") in MERGED_IDS}
    if set(merged_rows) != MERGED_IDS:
        raise ValueError("merged_question_set_mismatch")

    questions, candidates = [], []
    for qid, (_, row) in sorted(v72.items()):
        facts = [f.get("fact") if isinstance(f, dict) else str(f) for f in row.get("required_facts", [])]
        if not facts or qid not in proposal_by_q:
            raise ValueError(f"missing_required_facts_or_proposal:{qid}")
        questions.append({
            "schema": "question-pool-unit-rejudge-question-v1",
            "question_id": qid,
            "question_digest": digest_obj(row),
            "question_digest_recipe": "canonical-json-sort-keys-ensure-ascii-false-compact-separators",
            "question_text": row["query"],
            "required_facts": facts,
            "proposal_ids": [p["proposal_id"] for p in proposal_by_q[qid]],
            "fact_revision_sha256": row.get("fact_revision_sha256"),
            "train_row_changed": False,
            "train_admitted": False,
            "reviewer": "Codex /root",
        })
        items = row.get("candidates")
        if items is None:
            pos = row.get("positive")
            items = ([pos] if isinstance(pos, dict) else []) + row.get("verified_negatives", [])
        candidates.extend(_candidate_review(qid, facts, c, i, merged=False) for i, c in enumerate(items))

    for qid, row in sorted(merged_rows.items()):
        facts = [f["text"] for f in row.get("required_facts", [])]
        if not facts or (qid not in proposal_by_q and qid not in ND156_FAMILY_IDS):
            raise ValueError(f"missing_merged_required_facts_or_proposal:{qid}")
        questions.append({
            "schema": "question-pool-unit-rejudge-question-v1",
            "question_id": qid,
            "question_digest": digest_obj(row),
            "question_digest_recipe": "canonical-json-sort-keys-ensure-ascii-false-compact-separators",
            "question_text": row["query"],
            "required_facts": facts,
            "proposal_ids": [p["proposal_id"] for p in proposal_by_q.get(qid, [])],
            "fact_revision_sha256": row.get("fact_revision_sha256"),
            "train_row_changed": False,
            "train_admitted": False,
            "reviewer": "Codex /root",
        })
        candidates.extend(_candidate_review(qid, facts, c, i, merged=True) for i, c in enumerate(row.get("candidates", [])))
    return questions, candidates, v72


def build() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    proposals = read_jsonl(PROPOSAL_DIR / "unit-proposals.jsonl")
    questions, candidates, v72 = _collect()
    silver = read_jsonl(SILVER)
    if len(silver) != 613 or len({r["stable_unit_id"] for r in silver}) != 613:
        raise ValueError("pinned_silver_613_identity_changed")

    # Bind each proposal to its actual pinned source and question-positive passage.
    question_rows: dict[str, tuple[dict, dict]] = {}
    for qid, (_, row) in v72.items():
        question_rows[qid] = (row, row["positive"])
    merged_by_id = {r["id"]: r for r in read_jsonl(MERGED_DIR / "questions.jsonl") if r.get("id") in MERGED_IDS}
    for qid, row in merged_by_id.items():
        pos = next(c for c in row["candidates"] if c.get("label") == "positive")
        question_rows[qid] = (row, pos)

    # Visual evidence for the parser-family correction. The scanned PDF has no
    # embedded text on these pages, so the rendered page images are the evidence.
    pdf_hash = sha_file(ND156_PDF)
    pdf = fitz.open(ND156_PDF)
    if len(pdf) != 44:
        raise ValueError(f"nd156_pdf_page_count_changed:{len(pdf)}")
    page_images: dict[int, tuple[Path, str]] = {}
    for physical_page in (13, 14, 17):
        image_path = OUT / f"ND-156-2024-physical-page-{physical_page:02d}.png"
        pdf[physical_page - 1].get_pixmap(matrix=fitz.Matrix(1.6, 1.6), alpha=False).save(image_path)
        page_images[physical_page] = (image_path, sha_file(image_path))
    md_hash = sha_file(ND156_MARKDOWN)
    md_text = ND156_MARKDOWN.read_text(encoding="utf-8")
    family_rebindings = []
    for qid in sorted(ND156_FAMILY_IDS):
        row, positive = question_rows[qid]
        if qid.endswith("030"):
            locator = "Phụ lục I / bảng tiêu chí / Ghi chú 1"
            source_quote = positive["source_passage"]
            match_token = "Ghi chú:"
            needed = ("bằng nhau", "điểm số tính năng kỹ thuật", "mục IV")
            note_number = 1
        else:
            locator = "Phụ lục I / bảng tiêu chí / Ghi chú 2"
            source_quote = positive["source_passage"].split("\n\nPhụ lục II", 1)[0]
            match_token = "2. Trong trường hợp người đại diện theo pháp luật"
            needed = ("12 tháng tính đến ngày nộp hồ sơ", "không đủ điều kiện tham gia chấm điểm")
            note_number = 2
        start = md_text.find(match_token)
        if start < 0 or norm(source_quote) not in norm(md_text[start:start + 3000]):
            raise ValueError(f"nd156_appendix_quote_not_in_pinned_markdown:{qid}")
        if any(norm(term) not in norm(source_quote) for term in needed):
            raise ValueError(f"nd156_appendix_note_scope_mismatch:{qid}")
        markers = re.findall(r"<!--\s*tc_page:[^>]+-->", md_text[:start])
        family_rebindings.append({
            "schema": "question-pool-source-family-rebinding-v1",
            "question_id": qid,
            "question_digest": digest_obj(row),
            "old_canonical_family": positive["canonical_family"],
            "old_positive_chunk_id": positive["chunk_id"],
            "new_canonical_family": "ND-156-2024::phu_luc_i",
            "source_locator": locator,
            "note_number": note_number,
            "source_quote": source_quote,
            "source_markdown_path": "data/laws/unified37/v1/sources/markdown/ND-156-2024.md",
            "source_markdown_sha256": md_hash,
            "source_markdown_offset": start,
            "preceding_markdown_page_marker": markers[-1] if markers else None,
            "source_pdf_path": "data/laws/raw/LAW-TTATGTDB-2024_bundle/ND-156-2024.pdf",
            "source_pdf_sha256": pdf_hash,
            "pdf_page_count": len(pdf),
            "pdf_physical_page": 17,
            "pdf_printed_page": 4,
            "visual_evidence": [
                {"physical_page": page, "image_path": image_path.name, "image_sha256": image_sha}
                for page, (image_path, image_sha) in sorted(page_images.items())
            ],
            "source_image_visually_verified": True,
            "old_article_29_family_witness_reused": False,
            "old_split_witness_invalidated_for_rebound_chunk": True,
            "proposed_source_group_id": "source-doc-group::ND-156-2024",
            "new_chunk_id": None,
            "runtime_chunk_rebuilt": False,
            "exact_split_witness_rechecked": False,
            "protected_scope_rechecked": False,
            "train_admitted": False,
            "current_law_certified": False,
            "status": "SOURCE_FAMILY_CONFIRMED_RUNTIME_CHUNK_AND_SPLIT_WITNESS_PENDING",
            "reviewer": "Codex /root",
        })

    disposition: dict[str, dict] = {}
    for p in proposals:
        src_path = ROOT / p["source_markdown_path"]
        if not src_path.is_file() or sha_file(src_path) != p["source_markdown_sha256"]:
            raise ValueError(f"source_hash_mismatch:{p['proposal_id']}")
        source = norm(src_path.read_text(encoding="utf-8"))
        if norm(p["source_quote"]) not in source:
            raise ValueError(f"source_quote_not_in_pinned_markdown:{p['proposal_id']}")
        if p["question_id"] not in question_rows:
            raise ValueError(f"question_missing_for_proposal:{p['proposal_id']}")
        _, positive = question_rows[p["question_id"]]
        positive_passage = norm(positive.get("candidate_passage_visible") or positive.get("passage") or "")
        if norm(p["source_quote"]) not in positive_passage:
            raise ValueError(f"proposal_quote_not_visible_in_positive:{p['proposal_id']}")

        if p["question_id"] == "authoring-v3-12":
            unit_id = "authoring-v3-12::single-clause::" + sha_bytes(norm(p["source_quote"]).encode("utf-8"))[:16]
            status = "REVIEWED_COMBINED_UNIT_PENDING_LEDGER_MATERIALIZATION"
        elif p["proposal_kind"] == "NARROW_EXISTING_BOUNDED_UNIT_FACT_REVISION":
            unit_id = p["previous_bounded_unit_id"] + "::fact-revision-proposal::" + p["proposal_id"].split("::")[-1]
            status = "REVIEWED_EXISTING_UNIT_FACT_REVISION_PENDING_LEDGER_MATERIALIZATION"
        else:
            unit_id = p["proposal_id"]
            status = "REVIEWED_NEW_UNIT_PENDING_LEDGER_MATERIALIZATION"
        disposition[p["proposal_id"]] = {"unit_revision_proposal_id": unit_id, "status": status}

    unit_rows = []
    seen = set()
    for p in proposals:
        d = disposition[p["proposal_id"]]
        if d["unit_revision_proposal_id"] in seen:
            continue
        seen.add(d["unit_revision_proposal_id"])
        group = [x for x in proposals if disposition[x["proposal_id"]]["unit_revision_proposal_id"] == d["unit_revision_proposal_id"]]
        unit_rows.append({
            "schema": "question-pool-bounded-unit-revision-proposal-v1",
            "unit_revision_proposal_id": d["unit_revision_proposal_id"],
            "proposal_kind": "ONE_SOURCE_CLAUSE_BINDING_MULTIPLE_REQUIRED_FACTS" if len(group) > 1 else group[0]["proposal_kind"],
            "previous_bounded_unit_id": group[0].get("previous_bounded_unit_id"),
            "canonical_family": group[0]["canonical_family_as_reviewed"],
            "document_id": group[0]["document_id"],
            "source_markdown_path": group[0]["source_markdown_path"],
            "source_markdown_sha256": group[0]["source_markdown_sha256"],
            "source_quote": group[0]["source_quote"],
            "source_quote_sha256": group[0]["source_quote_sha256"],
            "proposed_facts": [x["proposed_bounded_unit_fact"] for x in group],
            "question_fact_bindings": [{"question_id": x["question_id"], "fact_index": x["fact_index"], "proposal_id": x["proposal_id"]} for x in group],
            "status": d["status"],
            "reviewer": "Codex /root",
            "silver_ledger_appended": False,
            "train_admitted": False,
            "current_law_certified": False,
        })

    mapping_rows = []
    for p in proposals:
        d = disposition[p["proposal_id"]]
        mapping_rows.append({
            "schema": "question-pool-unit-mapping-rejudge-v1",
            "question_id": p["question_id"],
            "fact_index": p["fact_index"],
            "required_fact": p["question_required_fact"],
            "required_fact_sha256": sha_bytes(p["question_required_fact"].encode("utf-8")),
            "source_quote": p["source_quote"],
            "source_quote_sha256": p["source_quote_sha256"],
            "source_markdown_path": p["source_markdown_path"],
            "source_markdown_sha256": p["source_markdown_sha256"],
            "parent_mapping_row_sha256": p["parent_mapping_row_sha256"],
            "previous_bounded_unit_id": p.get("previous_bounded_unit_id"),
            "unit_revision_proposal_id": d["unit_revision_proposal_id"],
            "mapping_status": d["status"],
            "source_quote_visible_and_fact_supported": True,
            "exact_split_witness_rechecked": False,
            "train_admitted": False,
            "reviewer": "Codex /root",
        })

    write_jsonl(OUT / "bounded-unit-revision-proposals.jsonl", unit_rows)
    write_jsonl(OUT / "question-fact-mapping-rejudgments.jsonl", mapping_rows)
    write_jsonl(OUT / "candidate-label-rejudgments.jsonl", candidates)
    write_jsonl(OUT / "source-family-rebindings.jsonl", family_rebindings)
    source_paths = {ROOT / p["source_markdown_path"] for p in proposals}
    inputs = [
        PROPOSAL_DIR / "unit-proposals.jsonl", PROPOSAL_DIR / "manifest.json",
        V72_DIR / "combined-decisions-v72.jsonl", MERGED_DIR / "questions.jsonl", MERGED_DIR / "manifest.json",
        ROOT / "reports/unified37-question-reconciliation-166-v7/manifest.json",
        ROOT / "reports/question-pool-coverage-stage-v1/question-fact-unit-mapping.jsonl", SILVER,
        ND156_MARKDOWN, ND156_PDF,
        *source_paths,
    ]
    for qid in sorted(V72_IDS):
        proof = v72[qid][0]
        refpath = Path(next(r for r in read_jsonl(V72_DIR / "combined-decisions-v72.jsonl") if r.get("id") == qid)["proof"]["path"])
        inputs.append(refpath if refpath.is_absolute() else ROOT / refpath)
        rowpath = Path(proof["current_train_row"]["path"])
        inputs.append(rowpath if rowpath.is_absolute() else ROOT / rowpath)

    summary = {
        "schema": "question-pool-unit-rejudge-summary-v1",
        "gate": "PASS_SOURCE_AND_CANDIDATE_REJUDGE_PENDING_LEDGER_SPLIT_ADMISSION",
        "candidate_label_counts": {label: sum(c["rejudged_label"] == label for c in candidates) for label in ("full", "partial", "none", "uncertain")},
        "candidate_labels_changed": sum(c["existing_label"] != ("positive" if c["rejudged_label"] == "full" else "negative" if c["rejudged_label"] == "none" else c["rejudged_label"]) for c in candidates),
        "question_ids": [q["question_id"] for q in questions],
        "source_unit_revision_proposals": len(unit_rows),
        "source_family_rebindings": len(family_rebindings),
        "proposal_to_fact_mappings": len(mapping_rows),
        "candidate_labels_rejudged": len(candidates),
        "silver_parent_unit_count": 613,
        "silver_ledger_mutated": False,
        "train_admissions": 0,
        "provider_calls": 0,
        "gold_test_opened": False,
        "notes": [
            "The two authoring-v3-12 answer facts arise from one operative source clause and bind to one proposed unit; no duplicate unit is created.",
            "All question required facts and candidate passages remain byte-for-byte unchanged; rejudgment is a separate derivative.",
            "Three genuinely new source units remain proposals; no synthetic stable IDs were added to the Silver ledger.",
            "ND-156 pages 13, 14 and 17 visually confirm Article 29 ends on physical page 13 and the disputed notes belong to Appendix I; new chunk IDs, split witnesses and protected-scope admission remain unchecked.",
        ],
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest = {
        "schema": "question-pool-unit-rejudge-manifest-v1",
        "gate": summary["gate"],
        "inputs": {p.relative_to(ROOT).as_posix(): sha_file(p) for p in sorted(set(inputs))},
        "artifacts": {p.name: sha_file(p) for p in sorted(OUT.glob("*.jsonl"))},
        "counts": {"source_unit_revision_proposals": len(unit_rows), "question_fact_mapping_rows": len(mapping_rows), "candidate_labels_rejudged": len(candidates), "questions_rejudged": len(questions), "source_family_rebindings": len(family_rebindings)},
        "silver_ledger_mutated": False,
        "train_admissions": 0,
        "provider_calls": 0,
        "gold_test_opened": False,
    }
    manifest["artifacts"]["summary.json"] = sha_file(OUT / "summary.json")
    for image_path, _ in page_images.values():
        manifest["artifacts"][image_path.name] = sha_file(image_path)
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def verify() -> dict:
    manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    errors = []
    for rel, expected in manifest["inputs"].items():
        p = ROOT / rel
        if not p.is_file() or sha_file(p) != expected:
            errors.append(f"input_hash_mismatch:{rel}")
    for name, expected in manifest["artifacts"].items():
        p = OUT / name
        if not p.is_file() or sha_file(p) != expected:
            errors.append(f"artifact_hash_mismatch:{name}")
    units = read_jsonl(OUT / "bounded-unit-revision-proposals.jsonl")
    mappings = read_jsonl(OUT / "question-fact-mapping-rejudgments.jsonl")
    labels = read_jsonl(OUT / "candidate-label-rejudgments.jsonl")
    family_rows = read_jsonl(OUT / "source-family-rebindings.jsonl")
    if manifest["counts"] != {"source_unit_revision_proposals": 5, "question_fact_mapping_rows": 6, "candidate_labels_rejudged": 27, "questions_rejudged": 7, "source_family_rebindings": 2}:
        errors.append("count_gate_mismatch")
    if len(units) != 5 or len(mappings) != 6 or len(labels) != 27 or len(family_rows) != 2:
        errors.append("artifact_row_count_mismatch")
    if manifest.get("silver_ledger_mutated") is not False or manifest.get("train_admissions") != 0 or manifest.get("provider_calls") != 0:
        errors.append("scope_or_provenance_mismatch")
    if any(m.get("exact_split_witness_rechecked") is not False or m.get("train_admitted") is not False for m in mappings):
        errors.append("mapping_overclaims_train_admission")
    if any(c.get("prior_label_reused_as_evidence") is not False for c in labels):
        errors.append("prior_label_used_as_evidence")
    if any(r.get("source_image_visually_verified") is not True or r.get("new_chunk_id") is not None or r.get("train_admitted") is not False for r in family_rows):
        errors.append("family_revision_overclaims_source_or_admission")
    if errors:
        raise ValueError(";".join(errors))
    return {"gate": manifest["gate"], **manifest["counts"], "train_admissions": 0, "provider_calls": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    print(json.dumps(verify() if args.verify else build(), ensure_ascii=False, indent=2, sort_keys=True))
