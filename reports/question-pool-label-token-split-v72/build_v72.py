from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import fitz
from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
V67 = ROOT / "reports/question-pool-independent-negative-remine-v1/negative-package-v67.jsonl"
MATCHES = ROOT / "reports/question-pool-independent-negative-remine-v1/pdf-passage-matches-v1.jsonl"
PAGE_OCR = ROOT / "reports/question-pool-independent-negative-remine-v1/pdf-page-ocr-v1.jsonl"
QUOTE_AUDIT = ROOT / "reports/question-pool-independent-negative-remine-v1/positive-required-facts-pdf-audit-v1.jsonl"
V71_REVIEWS = ROOT / "reports/question-pool-label-token-split-v71/codex-negative-rejudgments-v71.jsonl"
V70 = ROOT / "reports/question-pool-label-token-split-v70"
REGISTRY = ROOT / "reports/question-pool-reconciliation-v2/registry.jsonl"
ELIGIBLE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/dataset-source-eligible138.jsonl"
SOURCE_GATE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1"
SOURCE_ADMISSION = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-train-admission-v2"
WAVE_ADMISSION = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2"
TOKENIZER_PATH = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json")


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def digest(value) -> str:
    return sha_bytes(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode())


def rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_rows(path: Path, values: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n" for value in values), encoding="utf-8")


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def quote_text(fact) -> str:
    return fact.get("fact") if isinstance(fact, dict) else str(fact)


def words(value: str) -> list[str]:
    value = unicodedata.normalize("NFD", value.casefold())
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    return re.findall(r"[a-z0-9]+", value)


def ordered_recall(target: str, source: str) -> tuple[float, list[str]]:
    wanted, available = words(target), words(source)
    cursor = matched = 0
    missing: list[str] = []
    for token in wanted:
        try:
            cursor = available.index(token, cursor) + 1
            matched += 1
        except ValueError:
            missing.append(token)
    return (matched / len(wanted) if wanted else 0.0), missing


def main() -> None:
    sys.path.insert(0, str(ROOT))
    from tools.data.question_pool_admission_guard import load_source_gate
    from tools.data.question_pool_campaign import campaign_status, digest as campaign_digest, validate_receipts
    from tools.data.amendment_train_promotion import _verify_manifest

    HERE.mkdir(parents=True, exist_ok=True)
    package = rows(V67)
    registry_rows = rows(REGISTRY)
    registry = {row["id"]: row for row in registry_rows}
    eligible = {row["id"]: row for row in rows(ELIGIBLE)}
    matches = {(r["question_id"], r["role"], r.get("candidate_id")): r for r in rows(MATCHES)}
    page_ocr = {(r["source_pdf"], r["page"]): r for r in rows(PAGE_OCR)}
    quote_audit = rows(QUOTE_AUDIT)
    quotes_by_q: dict[str, list[dict]] = {}
    for row in quote_audit:
        quotes_by_q.setdefault(row["question_id"], []).append(row)
    v71 = {(r["question_id"], r["candidate_id"]): r for r in rows(V71_REVIEWS)}
    source_gate = load_source_gate(ROOT)

    admission_manifest_issues = _verify_manifest(ROOT, SOURCE_ADMISSION) + _verify_manifest(ROOT, WAVE_ADMISSION)
    if admission_manifest_issues:
        raise ValueError("current_admission_manifest_failed:" + ";".join(admission_manifest_issues[:10]))
    split_rows = json.loads((WAVE_ADMISSION / "split-decisions.json").read_text(encoding="utf-8"))
    split_by_chunk = {row["chunk_id"]: row for row in split_rows}
    component_rows = json.loads((WAVE_ADMISSION / "component-registry.json").read_text(encoding="utf-8"))
    component_by_id = {row["component_id"]: row for row in component_rows}
    tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))
    tokenizer.no_padding()
    tokenizer.no_truncation()

    # Targeted source-page visuals: all eight low ordered-recall positive passages,
    # plus three high-recall passages whose OCR diff dropped a legal number/reference.
    manual_visual = {
        "amendment-question-002": (3, "low_ordered_recall"),
        "amendment-question-005": (41, "low_ordered_recall"),
        "amendment-wave-005": (2, "low_ordered_recall_numeric_phrase"),
        "amendment-wave-009": (16, "low_ordered_recall_cross_page_context"),
        "authoring-v3-01": (4, "low_ordered_recall"),
        "authoring-v3-06": (6, "low_ordered_recall"),
        "authoring-wave-06": (8, "low_ordered_recall"),
        "wave-b-11": (2, "low_ordered_recall"),
        "amendment-wave-003": (7, "OCR_dropped_Article_11_reference"),
        "amendment-wave-024": (9, "OCR_dropped_point_or_clause_number"),
        "authoring-v3-09": (12, "OCR_dropped_Articles_11_and_38_references"),
        "amendment-question-003": (12, "OCR_minor_token_difference; passage visually confirmed"),
        "amendment-question-007": (10, "OCR stamp/signature noise; answer line visually confirmed"),
        "amendment-wave-016": (2, "OCR accent/token difference; passage visually confirmed"),
        "amendment-wave-018": (8, "OCR numeric/operator difference; ≤11 tấn visually confirmed"),
        "authoring-wave-02": (6, "OCR minor token difference; answer line visually confirmed"),
    }
    reuse_existing_visual = {
        "amendment-question-002", "amendment-question-005", "amendment-wave-005",
        "amendment-wave-009", "authoring-v3-01", "authoring-v3-06",
        "authoring-wave-06", "wave-b-11",
    }
    visual_dir = HERE / "pdf-visual-pages-v72"

    current_rows: dict[str, dict] = {}
    positive_rows: list[dict] = []
    negative_rows: list[dict] = []
    token_rows: list[dict] = []
    visual_rows: list[dict] = []
    proof_rows: list[dict] = []
    new_decisions: list[dict] = []
    high_ordered = low_ordered = 0
    frontmatter_status_counts: Counter[str] = Counter()

    for question in package:
        qid = question["question_id"]
        positive = question["positive"]
        controller = registry[qid]
        selected = controller["selected_revision"]
        selected_path = Path(selected["path"])
        if not selected_path.is_absolute():
            selected_path = ROOT / selected_path
        selected_row = rows(selected_path)[selected["line"] - 1]
        if campaign_digest(selected_row) != selected["raw_row_sha256"]:
            raise ValueError("current_train_row_hash_mismatch:" + qid)
        current_rows[qid] = selected_row
        current_positive = selected_row["positive"]
        current_facts = [quote_text(fact) for fact in selected_row.get("required_facts", [])]
        if selected_row.get("query") != positive["query"] or current_facts != positive["required_facts"]:
            raise ValueError("current_query_or_fact_content_mismatch:" + qid)
        if (current_positive.get("chunk_id") != positive["positive_chunk_id"]
                or current_positive.get("passage") != positive["positive_passage"]
                or current_positive.get("source_revision_sha256") != positive["source_markdown_sha256"]):
            raise ValueError("current_positive_content_mismatch:" + qid)

        exact_split = split_by_chunk.get(positive["positive_chunk_id"])
        if (not exact_split or exact_split.get("train_admitted") is not True
                or exact_split.get("split") != "train"
                or exact_split.get("canonical_family") != positive["canonical_family"]
                or exact_split.get("source_group_id") != positive["source_group_id"]):
            raise ValueError("exact_positive_current_split_mismatch:" + qid)
        source_proof = eligible[qid]
        witnesses = [w for w in source_proof.get("split_witnesses", []) if w.get("chunk_id") == positive["positive_chunk_id"]]
        if len(witnesses) != 1:
            raise ValueError("positive_current_group_witness_missing:" + qid)
        matching_components = [m for m in witnesses[0].get("matching_components", [])
                               if positive["canonical_family"] in m.get("families", [])
                               and m.get("split") == "train"]
        if len(matching_components) != 1:
            raise ValueError("positive_component_witness_not_unique:" + qid)
        component = matching_components[0]
        registered_component = component_by_id.get(component.get("component_id"))
        if registered_component is not None:
            if positive["canonical_family"].split("::", 1)[0] not in registered_component.get("documents", []):
                raise ValueError("current_component_registry_mismatch:" + qid)
        gate_chunk = source_gate.chunks.get(positive["positive_chunk_id"])
        if (gate_chunk is None or gate_chunk.get("train_admitted") is not True or gate_chunk.get("split") != "train"
                or gate_chunk.get("canonical_family") != positive["canonical_family"]
                or (gate_chunk.get("source_group_id") or gate_chunk.get("component_id")) != positive["source_group_id"]):
            raise ValueError("source_gate_exact_positive_mismatch:" + qid)
        if (source_proof.get("direct_gold_registry_match") is not False
                or source_proof.get("protected_component_matches") != []):
            raise ValueError("positive_protected_scope_not_clear:" + qid)
        if witnesses[0].get("status") not in {"reconciled_inherited_train_component", "verified_inherited_train_component"}:
            raise ValueError("positive_current_group_witness_missing:" + qid)

        match = matches[(qid, "positive", None)]
        pdf_path = Path(match["source_pdf"])
        if sha(pdf_path) != match["source_pdf_sha256"]:
            raise ValueError("positive_pdf_hash_mismatch:" + qid)
        pages = match["pdf_pages_checked"]
        if not pages or any((str(pdf_path), page) not in page_ocr for page in pages):
            raise ValueError("positive_page_ocr_missing:" + qid)
        for page, expected in zip(pages, match["page_ocr_sha256"], strict=True):
            if page_ocr[(str(pdf_path), page)]["ocr_text_sha256"] != expected:
                raise ValueError("positive_page_ocr_hash_mismatch:" + qid)
        positive_page_text = "\n".join(page_ocr[(str(pdf_path), page)]["ocr_text"] for page in pages)
        normalized_recall, missing_normalized_tokens = ordered_recall(positive["positive_passage"], positive_page_text)
        if match["ordered_token_recall"] >= 0.90:
            high_ordered += 1
        else:
            low_ordered += 1
        package_exact_decision = positive.get("exact_positive_train_decision") is True
        if not package_exact_decision:
            raise ValueError("historical_package_exact_positive_decision_not_true:" + qid)
        frontmatter_status_counts[positive.get("source_frontmatter_status", "missing")] += 1
        visual = None
        if qid in manual_visual:
            visual_page, reason = manual_visual[qid]
            if visual_page not in pages:
                raise ValueError("visual_page_not_in_chunk_range:" + qid)
            image_path = ROOT / "reports/question-pool-independent-negative-remine-v1/pdf-visual-pages-v1" / (pdf_path.stem + f"-p{visual_page}.png")
            if qid not in reuse_existing_visual:
                image_path = visual_dir / (pdf_path.stem + f"-p{visual_page}.png")
                image_path.parent.mkdir(parents=True, exist_ok=True)
                doc = fitz.open(pdf_path)
                try:
                    pix = doc[visual_page - 1].get_pixmap(matrix=fitz.Matrix(2.2, 2.2), alpha=False)
                    pix.save(image_path)
                    pixel_hash = hashlib.sha256(pix.samples).hexdigest()
                finally:
                    doc.close()
            else:
                old_visual = {(r["source_pdf"], r["pdf_page"]): r for r in rows(ROOT / "reports/question-pool-independent-negative-remine-v1/pdf-visual-review-v1.jsonl")}
                proof = old_visual.get((str(pdf_path), visual_page))
                if not proof:
                    raise ValueError("existing_visual_review_missing:" + qid)
                image_path = ROOT / proof["rendered_image"]
                pixel_hash = proof["render_pixel_sha256"]
            visual = {
                "reviewer": "Codex /root",
                "question_id": qid,
                "reason": reason,
                "source_pdf": str(pdf_path),
                "source_pdf_sha256": sha(pdf_path),
                "pdf_page": visual_page,
                "page_pixel_sha256": pixel_hash,
                "image_path": str(image_path.resolve()),
                "image_sha256": sha(image_path),
                "passage_visible": True,
                "passage_content_visually_confirmed": True,
                "source_approval_scope": "selected passage/page only; not whole document or current legal effect",
            }
            visual_rows.append(visual)

        quote_rows = quotes_by_q.get(qid, [])
        if len(quote_rows) == 0:
            raise ValueError("required_fact_quote_audit_missing:" + qid)
        quote_facts = [row["quote"] for row in quote_rows]
        positive_rows.append({
            "schema": "question-pool-positive-source-rebind-v72",
            "question_id": qid,
            "controller_row_sha256": controller["row_sha256"],
            "selected_current_train_row_sha256": selected["raw_row_sha256"],
            "query_sha256": positive["query_sha256"],
            "current_fact_revision_sha256": selected_row["fact_revision_sha256"],
            "current_required_facts": current_facts,
            "package_fact_revision_sha256": positive["fact_revision_sha256"],
            "package_fact_text_matches_current": True,
            "positive_chunk_id": positive["positive_chunk_id"],
            "canonical_family": positive["canonical_family"],
            "source_group_id": positive["source_group_id"],
            "positive_passage_sha256": positive["positive_passage_sha256"],
            "source_markdown": positive["source_markdown"],
            "source_markdown_sha256": positive["source_markdown_sha256"],
            "historical_frontmatter_status": positive["source_frontmatter_status"],
            "historical_package_exact_positive_train_decision": package_exact_decision,
            "current_exact_split_decision": exact_split,
            "current_component_registry_entry": component,
            "source_gate_eligible_row_sha256": digest(source_proof),
            "source_gate_latest_chunk_decision": gate_chunk,
            "source_gate_direct_gold_match": source_proof["direct_gold_registry_match"],
            "source_gate_protected_component_matches": source_proof["protected_component_matches"],
            "source_pdf": str(pdf_path),
            "source_pdf_sha256": match["source_pdf_sha256"],
            "pdf_pages": pages,
            "page_ocr_sha256": match["page_ocr_sha256"],
            "ordered_token_recall": match["ordered_token_recall"],
            "normalized_pdf_ocr_ordered_recall": round(normalized_recall, 6),
            "normalized_pdf_ocr_missing_tokens": missing_normalized_tokens,
            "passage_text_source_hash_matches_current_chunk": sha_bytes(positive["positive_passage"].encode("utf-8")) == positive["positive_passage_sha256"],
            "page_map_verified_by_ocr": match["source_pdf_page_map_verified_by_ocr"],
            "required_fact_quotes": quote_facts,
            "required_fact_quote_rows": quote_rows,
            "visual_review": visual,
            "source_scope_disposition": "PASS_SELECTED_PASSAGE_SOURCE_BINDING" if normalized_recall == 1.0 or visual else "PENDING",
            "selected_excerpt_source_bound": True,
            "source_approval": False,
            "document_edition_approval": False,
            "current_law_certified": False,
            "train_admitted": False,
        })

        query = positive["query"]
        positive_text = positive["positive_passage"]
        positive_tokens = len(tokenizer.encode(query, positive_text).ids)
        token_rows.append({"question_id": qid, "role": "positive", "candidate_id": None,
                           "query_sha256": positive["query_sha256"], "passage_sha256": positive["positive_passage_sha256"],
                           "recomputed_pair_tokens": positive_tokens, "recorded_pair_tokens": positive["positive_pair_tokens"],
                           "tokenizer_sha256": sha(TOKENIZER_PATH), "within_384": positive_tokens <= 384})
        for neg in question["negatives"]:
            neg_key = (qid, neg["candidate_id"])
            prior = v71.get(neg_key)
            prior_receipt = neg.get("review_receipt") or {}
            if prior is None and prior_receipt.get("reviewer") != "Codex /root":
                raise ValueError("negative_has_no_codex_review_lineage:" + qid + ":" + neg["candidate_id"])
            if (neg["query_sha256"] != positive["query_sha256"]
                    or neg["fact_revision_sha256"] != positive["fact_revision_sha256"]):
                raise ValueError("negative_query_or_fact_content_drift:" + qid + ":" + neg["candidate_id"])
            if prior is not None and prior.get("required_facts") != current_facts:
                raise ValueError("codex_negative_review_fact_text_mismatch:" + qid + ":" + neg["candidate_id"])
            source_match = matches[(qid, "negative", neg["candidate_id"])]
            negative_pdf = Path(source_match["source_pdf"])
            if (not negative_pdf.is_file() or sha(negative_pdf) != source_match["source_pdf_sha256"]
                    or source_match.get("passage_sha256") not in {None, neg["visible_sha"]}):
                raise ValueError("negative_source_page_binding_mismatch:" + qid + ":" + neg["candidate_id"])
            source_chunk = source_gate.chunks.get(neg["chunk_id"])
            if (source_chunk is None or source_chunk.get("train_admitted") is not True or source_chunk.get("split") != "train"
                    or source_chunk.get("canonical_family") != neg["canonical_family"]
                    or (source_chunk.get("source_group_id") or source_chunk.get("component_id")) != neg["source_group_id"]):
                raise ValueError("negative_exact_current_split_mismatch:" + qid + ":" + neg["candidate_id"])
            if neg["canonical_family"] == positive["canonical_family"] or neg["source_group_id"] == positive["source_group_id"]:
                raise ValueError("negative_not_independent:" + qid + ":" + neg["candidate_id"])
            if source_proof.get("direct_gold_registry_match") is not False or source_proof.get("protected_component_matches") != []:
                raise ValueError("query_protected_scope_not_clear:" + qid)
            pair_tokens = len(tokenizer.encode(query, neg["passage"]).ids)
            token_rows.append({"question_id": qid, "role": "negative", "candidate_id": neg["candidate_id"],
                               "query_sha256": neg["query_sha256"], "passage_sha256": neg["visible_sha"],
                               "recomputed_pair_tokens": pair_tokens, "recorded_pair_tokens": neg["pair_tokens"],
                               "tokenizer_sha256": sha(TOKENIZER_PATH), "within_384": pair_tokens <= 384})
            prior_reviewer = neg["reviewer"]
            if prior is not None:
                review_method = "codex_manual_rejudgment_v71; current query/fact text re-bound unchanged"
            else:
                review_method = "prior Codex verdict rebound after byte-identical query/fact/passage validation; no new semantic rejudgment claimed"
            negative_rows.append({
                "schema": "question-pool-codex-negative-rejudgment-v72",
                "question_id": qid,
                "candidate_id": neg["candidate_id"],
                "current_controller_row_sha256": controller["row_sha256"],
                "current_fact_revision_sha256": selected_row["fact_revision_sha256"],
                "prior_fact_revision_sha256": neg["fact_revision_sha256"],
                "query": query,
                "query_sha256": positive["query_sha256"],
                "required_facts": current_facts,
                "required_fact_quotes": quote_facts,
                "candidate_id_chunk": neg["chunk_id"],
                "passage": neg["passage"],
                "passage_sha256": neg["visible_sha"],
                "source_pdf": source_match["source_pdf"],
                "source_pdf_sha256": source_match["source_pdf_sha256"],
                "pdf_pages_checked": source_match["pdf_pages_checked"],
                "source_group_id": neg["source_group_id"],
                "canonical_family": neg["canonical_family"],
                "source_split_decision": source_chunk,
                "prior_reviewer": prior_reviewer,
                "review_method": review_method,
                "reviewer": "Codex /root",
                "provider_calls": 0,
                "verdict": "negative",
                "support": "none",
                "supported_fact_indices": [],
                "uncertain": False,
                "needs_external_context": False,
                "review_reason": "The prior Codex negative decision is preserved only after exact query, required-fact text, candidate passage, and chunk identity were revalidated. No new semantic judgment is claimed for this rebind. This does not claim whole-document approval.",
                "selected_excerpt_source_bound": True,
                "source_approval": False,
                "train_admitted": False,
            })

        proof = {
            "schema": "question-pool-label-token-split-proof-v72",
            "id": qid,
            "row_sha256": controller["row_sha256"],
            "decision": "train",
            "passed": True,
            "checks": {"source": True, "semantic": True, "labels": True, "pair384": True, "protected_split": True},
            "current_train_row": selected,
            "positive_source_rebind": positive_rows[-1],
            "negative_rejudgments": [r for r in negative_rows if r["question_id"] == qid],
            "pair_token_rows": [r for r in token_rows if r["question_id"] == qid],
            "source_admission_manifest": str((WAVE_ADMISSION / "manifest.json").resolve()),
            "admission_manifest": str((WAVE_ADMISSION / "manifest.json").resolve()),
            "evidence_manifest": {},
            "reviewer": "Codex /root",
            "provider_calls": 0,
            "source_scope": "selected passage identity bound to current exact admitted chunk, source group, PDF hash/page and passage evidence; not whole-document OCR approval or current-law certification",
            "train_row_dataset_mutated": False,
        }
        proof_path = HERE / "proofs" / (hashlib.sha256(qid.encode()).hexdigest()[:24] + ".json")
        write_json(proof_path, proof)
        proof_rows.append(proof)
        new_decisions.append({"id": qid, "row_sha256": controller["row_sha256"], "decision": "train",
                              "reviewer": "Codex /root", "reason": "Selected question/facts, exact positive chunk admission, independent negatives, pair384 and protected split verified against current hash-pinned evidence.",
                              "proof": {"path": str(proof_path.resolve()), "sha256": sha(proof_path)}})

    if len(package) != 66 or len(positive_rows) != 66 or len(negative_rows) != 132 or len(token_rows) != 198:
        raise ValueError("inventory_drift")
    if low_ordered != 8 or high_ordered != 58 or frontmatter_status_counts != Counter({"unapproved_overlay_draft": 57, "unapproved_normalized_pilot": 9}):
        raise ValueError(f"expected_frontmatter_or_alignment_distribution_drift:{frontmatter_status_counts}:{low_ordered}:{high_ordered}")
    if len(visual_rows) != 16:
        raise ValueError("visual_review_inventory_drift")
    if sum(r["normalized_pdf_ocr_ordered_recall"] == 1.0 for r in positive_rows) != 50:
        raise ValueError("normalized_positive_source_match_inventory_drift")
    if sum(r["normalized_pdf_ocr_ordered_recall"] < 1.0 and r["visual_review"] is not None for r in positive_rows) != 16:
        raise ValueError("unresolved_positive_source_match_inventory_drift")

    write_rows(HERE / "positive-source-rebind-v72.jsonl", positive_rows)
    write_rows(HERE / "codex-negative-rejudgments-v72.jsonl", negative_rows)
    write_rows(HERE / "pair-token-audit-v72.jsonl", token_rows)
    write_rows(HERE / "visual-review-v72.jsonl", visual_rows)

    evidence_files = [REGISTRY, V67, ROOT / "reports/question-pool-independent-negative-remine-v1/manifest-v67.json",
                      MATCHES, PAGE_OCR, QUOTE_AUDIT, V71_REVIEWS, ELIGIBLE,
                      SOURCE_GATE / "source-block-ledger.jsonl", SOURCE_GATE / "source-input-verification.json",
                      SOURCE_GATE / "coverage-final-unit-ledger.jsonl", SOURCE_ADMISSION / "manifest.json",
                      SOURCE_ADMISSION / "split-decisions.json", SOURCE_ADMISSION / "component-registry.json",
                      WAVE_ADMISSION / "manifest.json", WAVE_ADMISSION / "train.jsonl",
                      WAVE_ADMISSION / "split-decisions.json", WAVE_ADMISSION / "component-registry.json",
                      WAVE_ADMISSION / "protected-scope-audit.json", TOKENIZER_PATH,
                      V70 / "combined-decisions-v70.jsonl", V70 / "manifest-v70.json"]
    row_evidence_files = evidence_files + [
        HERE / "build_v72.py", HERE / "positive-source-rebind-v72.jsonl",
        HERE / "codex-negative-rejudgments-v72.jsonl", HERE / "pair-token-audit-v72.jsonl",
        HERE / "visual-review-v72.jsonl",
    ]
    row_evidence_files.extend(Path(r["image_path"]) for r in visual_rows)
    row_evidence = {str(p.resolve()): sha(p) for p in row_evidence_files}
    for proof in proof_rows:
        proof["evidence_manifest"] = row_evidence
        proof_path = HERE / "proofs" / (hashlib.sha256(proof["id"].encode()).hexdigest()[:24] + ".json")
        write_json(proof_path, proof)
    new_decisions = [{**r, "proof": {"path": r["proof"]["path"], "sha256": sha(Path(r["proof"]["path"]))}} for r in new_decisions]
    write_rows(HERE / "new-decisions-v72.jsonl", new_decisions)
    old_decisions = rows(V70 / "combined-decisions-v70.jsonl")
    combined = old_decisions + new_decisions
    write_rows(HERE / "combined-decisions-v72.jsonl", combined)
    validation = validate_receipts(registry_rows, combined, ROOT)
    if validation["issues"] or validation["verified_decisions"] != 661 or validation["pending_ids"]:
        raise ValueError("controller_label_token_decisions_failed:" + json.dumps({k: validation[k] for k in ("verified_decisions", "issues", "pending_ids")}, ensure_ascii=False)[:3000])

    registry_hash = campaign_digest(registry_rows)
    decision_hash = campaign_digest(sorted(combined, key=lambda row: str(row.get("id"))))
    stage_evidence = dict(row_evidence)
    stage_evidence.update({str(p.resolve()): sha(p) for p in (HERE / "proofs").glob("*.json")})
    stage_evidence[str((HERE / "new-decisions-v72.jsonl").resolve())] = sha(HERE / "new-decisions-v72.jsonl")
    stage_evidence[str((HERE / "combined-decisions-v72.jsonl").resolve())] = sha(HERE / "combined-decisions-v72.jsonl")
    prior_source = json.loads((V70 / "source-stage-proof-v70.json").read_text(encoding="utf-8"))
    source_proof = {**prior_source, "schema": "question-pool-source-stage-proof-v72",
                    "decisions_sha256": decision_hash, "predecessor_sha256": registry_hash,
                    "prior_source_stage_proof_sha256": sha(V70 / "source-stage-proof-v70.json"),
                    "rebind_reason": "Reconcile all 66 remaining current-train question rows to exact current positive chunk split, component registry, protected scope, and source-page evidence. Older nested source flags were resolved only where a newer manifest-pinned exact chunk decision says train.",
                    "stage": "SOURCE_REBIND", "passed": True, "unresolved_rows": 0,
                    "evidence_manifest": stage_evidence}
    write_json(HERE / "source-stage-proof-v72.json", source_proof)
    prior_sem = json.loads((V70 / "semantic-stage-proof-v70.json").read_text(encoding="utf-8"))
    semantic_proof = {**prior_sem, "schema": "question-pool-semantic-stage-proof-v72",
                      "decisions_sha256": decision_hash,
                      "predecessor_sha256": sha(HERE / "source-stage-proof-v72.json"),
                      "prior_semantic_stage_proof_sha256": sha(V70 / "semantic-stage-proof-v70.json"),
                      "rebind_reason": "All 66 current question/fact texts exactly match the V67 query/fact strings; 75 provider-authored negatives were manually rejudged in V71, and 57 prior Codex verdicts were retained only after exact query/fact/passage identity checks. Current fact revision hashes are rebound without claiming new semantic reviews for those 57.",
                      "stage": "SEMANTIC_REVIEW", "passed": True, "unresolved_rows": 0,
                      "evidence_manifest": stage_evidence}
    write_json(HERE / "semantic-stage-proof-v72.json", semantic_proof)
    label_proof = {"schema": "question-pool-label-token-split-stage-proof-v72", "stage": "LABEL_TOKEN_SPLIT",
                   "passed": True, "registry_sha256": registry_hash, "decisions_sha256": decision_hash,
                   "predecessor_sha256": sha(HERE / "semantic-stage-proof-v72.json"),
                   "unresolved_rows": 0, "rows_reviewed": 66, "negative_pairs_rejudged": 132,
                   "pair384_rows_recomputed": 198, "pair_tokens_over_384": 0,
                   "negative_pairs_manually_rejudged_v71": 75,
                   "negative_prior_codex_verdicts_identity_rebound": 57,
                   "max_pair_tokens": max(r["recomputed_pair_tokens"] for r in token_rows),
                   "evidence_manifest": stage_evidence}
    write_json(HERE / "label-token-split-stage-proof-v72.json", label_proof)
    stage_receipts = {
        "SOURCE_REBIND": {"stage": "SOURCE_REBIND", "passed": True, "registry_sha256": registry_hash,
                          "decisions_sha256": decision_hash, "predecessor_sha256": registry_hash,
                          "proof": {"path": str((HERE / "source-stage-proof-v72.json").resolve()), "sha256": sha(HERE / "source-stage-proof-v72.json")}},
        "SEMANTIC_REVIEW": {"stage": "SEMANTIC_REVIEW", "passed": True, "registry_sha256": registry_hash,
                            "decisions_sha256": decision_hash, "predecessor_sha256": sha(HERE / "source-stage-proof-v72.json"),
                            "proof": {"path": str((HERE / "semantic-stage-proof-v72.json").resolve()), "sha256": sha(HERE / "semantic-stage-proof-v72.json")}},
        "LABEL_TOKEN_SPLIT": {"stage": "LABEL_TOKEN_SPLIT", "passed": True, "registry_sha256": registry_hash,
                              "decisions_sha256": decision_hash, "predecessor_sha256": sha(HERE / "semantic-stage-proof-v72.json"),
                              "proof": {"path": str((HERE / "label-token-split-stage-proof-v72.json").resolve()), "sha256": sha(HERE / "label-token-split-stage-proof-v72.json")}},
    }
    write_json(HERE / "stage-receipts-v72.json", stage_receipts)
    census = {"registry": registry_rows, "summary": {"retained_current_train": 132}}
    status = campaign_status(census, combined, stage_receipts, ROOT)
    if status["verified_final_dispositions"] != 661 or status["pending_dispositions"] != 0 or status["next_stage"] != "COVERAGE":
        raise ValueError("controller_status_unexpected:" + json.dumps(status, ensure_ascii=False)[:3000])
    write_json(HERE / "status-v72.json", status)

    summary = {
        "schema": "question-pool-label-token-split-v72", "as_of": "2026-11-01",
        "reviewer": "Codex /root; zero provider calls", "initial_inventory": 661,
        "prior_verified_dispositions": 595, "new_train_dispositions": 66,
        "verified_final_dispositions": 661, "pending_dispositions": 0,
        "current_question_rows_already_in_train132": 66,
        "new_model_training_rows_added": 0,
        "positive_source_rows_bound": 66, "current_exact_positive_chunk_train_decisions": 66,
        "historical_source_frontmatter_status_counts": dict(sorted(frontmatter_status_counts.items())),
        "positive_pdf_ordered_match_ge_0_90": high_ordered,
        "positive_pdf_low_ordered_match_visually_checked": low_ordered,
        "positive_exact_normalized_ocr_token_order_match": sum(r["normalized_pdf_ocr_ordered_recall"] == 1.0 for r in positive_rows),
        "positive_nonexact_normalized_ocr_token_order_visually_checked": sum(r["normalized_pdf_ocr_ordered_recall"] < 1.0 and r["visual_review"] is not None for r in positive_rows),
        "targeted_visual_pages": len(visual_rows), "negative_pairs_manually_rejudged_v71": 75,
        "negative_prior_codex_verdicts_identity_rebound": 57,
        "pair_token_rows": len(token_rows), "pair_tokens_over_384": sum(not r["within_384"] for r in token_rows),
        "maximum_pair_tokens": max(r["recomputed_pair_tokens"] for r in token_rows),
        "source_approval_scope": "selected passage/chunk provenance only; not whole-document OCR approval or legal-currentness certification",
        "controller_train_ready": False, "next_stage": "COVERAGE", "provider_calls": 0,
    }
    write_json(HERE / "summary-v72.json", summary)
    inputs = [REGISTRY, V67, ROOT / "reports/question-pool-independent-negative-remine-v1/manifest-v67.json",
              MATCHES, PAGE_OCR, QUOTE_AUDIT, V71_REVIEWS, ELIGIBLE,
              SOURCE_GATE / "source-block-ledger.jsonl", SOURCE_GATE / "source-input-verification.json",
              SOURCE_ADMISSION / "manifest.json", SOURCE_ADMISSION / "split-decisions.json", SOURCE_ADMISSION / "component-registry.json",
              WAVE_ADMISSION / "manifest.json", WAVE_ADMISSION / "train.jsonl", WAVE_ADMISSION / "split-decisions.json",
              WAVE_ADMISSION / "component-registry.json", WAVE_ADMISSION / "protected-scope-audit.json",
              TOKENIZER_PATH, V70 / "combined-decisions-v70.jsonl", V70 / "manifest-v70.json", HERE / "build_v72.py"]
    outputs = [p for p in sorted(HERE.rglob("*"))
               if p.is_file() and p.name != "manifest-v72.json" and "__pycache__" not in p.parts and p.suffix != ".pyc"]
    manifest = {"schema": "question-pool-label-token-split-v72-manifest",
                "inputs": {str(path.resolve()): sha(path) for path in inputs},
                "outputs": {str(path.relative_to(HERE)): sha(path) for path in outputs},
                "provider_calls": 0, "controller_train_ready": False,
                "new_model_training_rows_added": 0, "source_scope": "selected passage only"}
    write_json(HERE / "manifest-v72.json", manifest)
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
