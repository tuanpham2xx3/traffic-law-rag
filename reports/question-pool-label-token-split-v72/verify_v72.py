from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import fitz
from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from tools.data.question_pool_admission_guard import load_source_gate
from tools.data.question_pool_campaign import campaign_status, digest, validate_receipts
from tools.data.amendment_train_promotion import _verify_manifest

V67 = ROOT / "reports/question-pool-independent-negative-remine-v1"
V70 = ROOT / "reports/question-pool-label-token-split-v70"
V71 = ROOT / "reports/question-pool-label-token-split-v71"
REGISTRY = ROOT / "reports/question-pool-reconciliation-v2/registry.jsonl"
WAVE = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2"
TOKENIZER_PATH = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json")
REUSE_VISUAL = {
    "amendment-question-002", "amendment-question-005", "amendment-wave-005",
    "amendment-wave-009", "authoring-v3-01", "authoring-v3-06",
    "authoring-wave-06", "wave-b-11",
}


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def words(value: str) -> list[str]:
    value = unicodedata.normalize("NFD", value.casefold())
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    return re.findall(r"[a-z0-9]+", value)


def ordered_recall(target: str, source: str) -> tuple[float, list[str]]:
    wanted, available = words(target), words(source)
    cursor = matched = 0
    missing = []
    for token in wanted:
        try:
            cursor = available.index(token, cursor) + 1
            matched += 1
        except ValueError:
            missing.append(token)
    return (matched / len(wanted) if wanted else 0.0), missing


def main() -> None:
    manifest = json.loads((HERE / "manifest-v72.json").read_text(encoding="utf-8"))
    for raw, expected in manifest["inputs"].items():
        path = Path(raw)
        assert path.is_file() and sha(path) == expected, f"input_hash:{raw}"
    for rel, expected in manifest["outputs"].items():
        path = HERE / rel
        assert path.is_file() and sha(path) == expected, f"output_hash:{rel}"
    assert manifest["provider_calls"] == 0
    assert manifest["controller_train_ready"] is False
    assert manifest["new_model_training_rows_added"] == 0
    assert _verify_manifest(ROOT, WAVE) == []
    source_admission = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-train-admission-v2"
    assert _verify_manifest(ROOT, source_admission) == []

    package = {r["question_id"]: r for r in rows(V67 / "negative-package-v67.jsonl")}
    registry_rows = rows(REGISTRY)
    registry = {r["id"]: r for r in registry_rows}
    eligible = {r["id"]: r for r in rows(ROOT / "reports/question-pool-source-coverage-risk-closure-v1/dataset-source-eligible138.jsonl")}
    matches = {(r["question_id"], r["role"], r.get("candidate_id")): r for r in rows(V67 / "pdf-passage-matches-v1.jsonl")}
    page_ocr = {(r["source_pdf"], r["page"]): r for r in rows(V67 / "pdf-page-ocr-v1.jsonl")}
    quote_rows = rows(V67 / "positive-required-facts-pdf-audit-v1.jsonl")
    quotes_by_q: dict[str, list[dict]] = {}
    for row in quote_rows:
        quotes_by_q.setdefault(row["question_id"], []).append(row)
    positive_rows = {r["question_id"]: r for r in rows(HERE / "positive-source-rebind-v72.jsonl")}
    negatives = rows(HERE / "codex-negative-rejudgments-v72.jsonl")
    token_rows = rows(HERE / "pair-token-audit-v72.jsonl")
    visuals = rows(HERE / "visual-review-v72.jsonl")
    visual_by_q = {r["question_id"]: r for r in visuals}
    assert len(package) == len(positive_rows) == 66
    assert len(negatives) == 132 and len(token_rows) == 198 and len(visuals) == 16

    split_by_chunk = {r["chunk_id"]: r for r in json.loads((WAVE / "split-decisions.json").read_text(encoding="utf-8"))}
    component_rows = json.loads((WAVE / "component-registry.json").read_text(encoding="utf-8"))
    component_by_id = {r["component_id"]: r for r in component_rows}
    source_gate = load_source_gate(ROOT)
    tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))
    tokenizer.no_padding()
    tokenizer.no_truncation()

    historical_frontmatter = Counter()
    exact_ocr = visual_ocr_diff = 0
    for qid, question in package.items():
        p = question["positive"]
        out = positive_rows[qid]
        current = registry[qid]
        selected = current["selected_revision"]
        selected_path = Path(selected["path"])
        if not selected_path.is_absolute():
            selected_path = ROOT / selected_path
        current_row = rows(selected_path)[selected["line"] - 1]
        assert digest(current_row) == selected["raw_row_sha256"]
        current_facts = [f.get("fact") if isinstance(f, dict) else str(f) for f in current_row.get("required_facts", [])]
        assert current_row["query"] == p["query"]
        assert current_facts == p["required_facts"]
        assert out["current_required_facts"] == current_facts
        assert out["package_fact_text_matches_current"] is True
        assert out["current_fact_revision_sha256"] == current_row["fact_revision_sha256"]
        assert out["package_fact_revision_sha256"] == p["fact_revision_sha256"]
        assert out["positive_chunk_id"] == p["positive_chunk_id"]
        assert out["positive_passage_sha256"] == p["positive_passage_sha256"]
        assert out["source_approval"] is False and out["document_edition_approval"] is False
        assert out["current_law_certified"] is False and out["train_admitted"] is False
        assert out["selected_excerpt_source_bound"] is True
        assert out["historical_package_exact_positive_train_decision"] is True
        historical_frontmatter[out["historical_frontmatter_status"]] += 1

        split = split_by_chunk[p["positive_chunk_id"]]
        assert split["train_admitted"] is True and split["split"] == "train"
        assert split["canonical_family"] == p["canonical_family"]
        assert split["source_group_id"] == p["source_group_id"]
        source_proof = eligible[qid]
        witness = [w for w in source_proof["split_witnesses"] if w["chunk_id"] == p["positive_chunk_id"]]
        assert len(witness) == 1 and witness[0]["status"] in {"reconciled_inherited_train_component", "verified_inherited_train_component"}
        component_matches = [c for c in witness[0]["matching_components"] if p["canonical_family"] in c["families"] and c.get("split") == "train"]
        assert len(component_matches) == 1 and out["current_component_registry_entry"] == component_matches[0]
        registered = component_by_id.get(component_matches[0]["component_id"])
        if registered is not None:
            assert p["canonical_family"].split("::", 1)[0] in registered["documents"]
        assert source_proof["direct_gold_registry_match"] is False
        assert source_proof["protected_component_matches"] == []
        gate_chunk = source_gate.chunks[p["positive_chunk_id"]]
        assert gate_chunk["train_admitted"] is True and gate_chunk["split"] == "train"
        assert gate_chunk["canonical_family"] == p["canonical_family"]

        match = matches[(qid, "positive", None)]
        pdf = Path(match["source_pdf"])
        assert pdf.is_file() and sha(pdf) == match["source_pdf_sha256"] == out["source_pdf_sha256"]
        assert out["pdf_pages"] == match["pdf_pages_checked"]
        source_page_text = "\n".join(page_ocr[(str(pdf), n)]["ocr_text"] for n in match["pdf_pages_checked"])
        recall, missing = ordered_recall(p["positive_passage"], source_page_text)
        assert round(recall, 6) == out["normalized_pdf_ocr_ordered_recall"]
        assert missing == out["normalized_pdf_ocr_missing_tokens"]
        assert out["passage_text_source_hash_matches_current_chunk"] is True
        if recall == 1.0:
            exact_ocr += 1
        else:
            visual_ocr_diff += 1
            assert qid in visual_by_q and visual_by_q[qid]["passage_content_visually_confirmed"] is True
        for page, expected in zip(match["pdf_pages_checked"], match["page_ocr_sha256"], strict=True):
            assert page_ocr[(str(pdf), page)]["ocr_text_sha256"] == expected

        related_quotes = quotes_by_q[qid]
        assert related_quotes and [r["quote"] for r in related_quotes] == out["required_fact_quotes"]
        assert all(r["positive_chunk_id"] == p["positive_chunk_id"] and r["source_pdf_sha256"] == sha(pdf) for r in related_quotes)

    assert dict(historical_frontmatter) == {"unapproved_overlay_draft": 57, "unapproved_normalized_pilot": 9}
    assert exact_ocr == 50 and visual_ocr_diff == 16

    old_visual = {(r["source_pdf"], r["pdf_page"]): r for r in rows(V67 / "pdf-visual-review-v1.jsonl")}
    for visual in visuals:
        assert visual["reviewer"] == "Codex /root" and visual["passage_visible"] is True
        pdf = Path(visual["source_pdf"])
        image = Path(visual["image_path"])
        assert pdf.is_file() and sha(pdf) == visual["source_pdf_sha256"]
        assert image.is_file() and sha(image) == visual["image_sha256"]
        if visual["question_id"] in REUSE_VISUAL:
            prior = old_visual[(str(pdf), visual["pdf_page"])]
            assert visual["page_pixel_sha256"] == prior["render_pixel_sha256"]
            assert visual["image_sha256"] == prior["rendered_image_sha256"]
        else:
            doc = fitz.open(pdf)
            try:
                pix = doc[visual["pdf_page"] - 1].get_pixmap(matrix=fitz.Matrix(2.2, 2.2), alpha=False)
                assert sha_bytes(pix.samples) == visual["page_pixel_sha256"]
            finally:
                doc.close()

    review_v71 = {(r["question_id"], r["candidate_id"]): r for r in rows(V71 / "codex-negative-rejudgments-v71.jsonl")}
    negative_by_key = {(r["question_id"], r["candidate_id"]): r for r in negatives}
    assert len(negative_by_key) == 132
    manual_rejudged = rebound_prior = 0
    for qid, question in package.items():
        positive = question["positive"]
        for neg in question["negatives"]:
            row = negative_by_key[(qid, neg["candidate_id"])]
            prior = review_v71.get((qid, neg["candidate_id"]))
            assert row["reviewer"] == "Codex /root" and row["provider_calls"] == 0
            assert row["query"] == positive["query"] and row["query_sha256"] == positive["query_sha256"]
            assert row["required_facts"] == positive["required_facts"]
            assert row["candidate_id_chunk"] == neg["chunk_id"]
            assert row["passage"] == neg["passage"] and sha_bytes(row["passage"].encode("utf-8")) == neg["visible_sha"]
            assert row["current_fact_revision_sha256"] == positive_rows[qid]["current_fact_revision_sha256"]
            assert row["verdict"] == "negative" and row["support"] == "none"
            assert row["supported_fact_indices"] == [] and row["uncertain"] is False and row["needs_external_context"] is False
            assert row["source_approval"] is False and row["selected_excerpt_source_bound"] is True
            split = split_by_chunk[neg["chunk_id"]]
            assert split["train_admitted"] is True and split["split"] == "train"
            assert split["canonical_family"] == neg["canonical_family"]
            assert split["source_group_id"] == neg["source_group_id"]
            assert neg["canonical_family"] != positive["canonical_family"]
            assert neg["source_group_id"] != positive["source_group_id"]
            if prior is not None:
                manual_rejudged += 1
                assert row["review_method"].startswith("codex_manual_rejudgment_v71")
                assert row["prior_reviewer"] == prior["prior_reviewer"]
            else:
                rebound_prior += 1
                assert row["review_method"].startswith("prior Codex verdict rebound")
                assert (neg.get("review_receipt") or {}).get("reviewer") == "Codex /root"
    assert manual_rejudged == 75 and rebound_prior == 57

    quote_words = {qid: [words(row["quote"]) for row in values] for qid, values in quotes_by_q.items()}
    for (qid, _), neg in negative_by_key.items():
        passage_words = " ".join(words(neg["passage"]))
        for quote in quote_words.get(qid, []):
            norm = " ".join(quote)
            assert len(quote) < 4 or norm not in passage_words, f"own_fact_quote_in_negative:{qid}"

    token_audit = {(r["question_id"], r["role"], r.get("candidate_id")): r for r in token_rows}
    assert len(token_audit) == 198 and sha(TOKENIZER_PATH) == manifest["inputs"][str(TOKENIZER_PATH.resolve())]
    for qid, question in package.items():
        positive = question["positive"]
        candidates = [("positive", None, positive["positive_passage"], positive["positive_pair_tokens"])]
        candidates.extend(("negative", n["candidate_id"], n["passage"], n["pair_tokens"]) for n in question["negatives"])
        for role, candidate_id, passage, recorded in candidates:
            audit = token_audit[(qid, role, candidate_id)]
            computed = len(tokenizer.encode(positive["query"], passage).ids)
            assert computed == audit["recomputed_pair_tokens"] == audit["recorded_pair_tokens"] == recorded
            assert computed <= 384 and audit["within_384"] is True
            assert audit["tokenizer_sha256"] == sha(TOKENIZER_PATH)

    new = rows(HERE / "new-decisions-v72.jsonl")
    combined = rows(HERE / "combined-decisions-v72.jsonl")
    validation = validate_receipts(registry_rows, combined, ROOT)
    assert validation["issues"] == [] and validation["verified_decisions"] == 661 and validation["pending_ids"] == []
    stage_receipts = json.loads((HERE / "stage-receipts-v72.json").read_text(encoding="utf-8"))
    saved_status = json.loads((HERE / "status-v72.json").read_text(encoding="utf-8"))
    status = campaign_status({"registry": registry_rows, "summary": {"retained_current_train": 132}}, combined, stage_receipts, ROOT)
    assert status == saved_status and status["verified_final_dispositions"] == 661
    assert status["pending_dispositions"] == 0 and status["next_stage"] == "COVERAGE"
    assert status["train_ready"] is False and status["complete"] is False
    assert all(r["decision"] == "train" and r["reviewer"] == "Codex /root" for r in new)

    summary = json.loads((HERE / "summary-v72.json").read_text(encoding="utf-8"))
    assert summary["verified_final_dispositions"] == 661 and summary["pending_dispositions"] == 0
    assert summary["new_model_training_rows_added"] == 0 and summary["controller_train_ready"] is False
    assert summary["negative_pairs_manually_rejudged_v71"] == 75
    assert summary["negative_prior_codex_verdicts_identity_rebound"] == 57
    assert summary["pair_tokens_over_384"] == 0 and summary["maximum_pair_tokens"] == 331
    assert summary["provider_calls"] == 0 and summary["next_stage"] == "COVERAGE"
    print("PASS V72: 66/66 exact current TRAIN-positive chunk bindings and protected-split checks; 50 exact normalized OCR token-sequence matches plus 16 manually inspected source pages; 75 negative pairs manually rejudged in V71 and 57 prior Codex reviews identity-rebound; 198/198 tokenizer pairs <=384; controller 661/661 with zero pending. No TRAIN data rows or whole-document approvals were added. Next stage COVERAGE.")


if __name__ == "__main__":
    main()
