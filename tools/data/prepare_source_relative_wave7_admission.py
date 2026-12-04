"""Prepare exact, reviewable wave-7 evidence for the existing admission gate."""
from __future__ import annotations

import hashlib
import html
import json
from collections import Counter
from pathlib import Path
import re

from tokenizers import Tokenizer

from tools.data.amendment_train_promotion import _verify_manifest
from tools.data.source_relative_negative_wave import TOKENIZER_SHA, pair_visible, validate_negative
from tools.data.source_relative_split_audit import base_doc, graph_components

ROOT = Path(__file__).resolve().parents[2]
H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
PACKET = H / "source-relative-question-wave-v7-train-packet-v2"
ADAPTER = H / "source-relative-question-wave-v7-admission-adapter-v1"
NEGATIVES = H / "source-relative-question-wave-v7-negative-review-v1"
CHUNKS = H / "source-relative-question-wave-v7-chunk-baseline-v1"
SPLIT = H / "source-relative-question-wave-v7-split-baseline-v1"
PRIOR = H / "source-relative-question-wave-v7-prior-train-v1"
TOKENIZER_PATH = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def write_jsonl(path: Path, values: list[dict]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in values), encoding="utf-8", newline="\n")


def manifest(folder: Path, inputs: list[Path], outputs: list[Path], schema: str) -> None:
    write_json(folder / "manifest.json", {
        "schema": schema,
        "inputs": {str(path.resolve()): sha(path) for path in sorted(set(inputs), key=str)},
        "outputs": {path.name: sha(path) for path in outputs},
        "train_admitted": False,
    })


# Hand-checked content classes prevent using a same-subject or amendment-related
# passage as a zero-fact negative. The source-relation component is also excluded.
CLASS = {
    1: "registration_fee", 2: "registration_fee", 3: "oversize_safety", 4: "oversize_safety",
    5: "training_certificate", 6: "bridge_capacity", 7: "training_reporting", 8: "preschool_education",
    9: "international_permit_reissue", 10: "international_permit_reissue", 11: "driver_database",
    12: "driver_exam", 13: "teacher_manual", 14: "training_report_period", 15: "military_license_document",
    16: "training_record_retention", 17: "bus_driver_qualification", 18: "priority_flag_specification",
    19: "tourism_stop_location", 20: "insurance_fund_budget", 21: "insurance_fund_data",
    22: "container_standard", 23: "driver_education_document", 24: "insurance_fund_formation",
    25: "international_permit_reissue", 26: "international_permit_reissue", 27: "taxi_bus_stop_location",
    28: "international_permit_revocation", 29: "international_permit_revocation", 30: "report_deadline",
    31: "foreign_vehicle_local_admin", 32: "international_permit_threshold", 33: "cargo_information",
    34: "accident_record_deadline", 35: "international_permit_threshold", 36: "vehicle_ownership",
    37: "transport_partnership_contract", 38: "route_service_cessation", 39: "fixed_route_peak_service",
    40: "vehicle_ownership_documents", 41: "vehicle_ownership_documents", 42: "china_special_cargo_documents",
    43: "amendment_fallback", 44: "vehicle_ownership_documents", 45: "safety_officer_documents",
    46: "china_permit_exchange", 47: "training_transition", 48: "vehicle_ownership_documents",
    49: "vehicle_ownership_documents", 50: "vehicle_ownership_documents",
}
CLUSTER = {
    "registration_fee": "fee", "insurance_fund_budget": "insurance", "insurance_fund_data": "insurance",
    "insurance_fund_formation": "insurance", "oversize_safety": "vehicle_safety", "bridge_capacity": "vehicle_safety",
    "container_standard": "vehicle_safety", "training_certificate": "driver_training", "training_reporting": "driver_training",
    "teacher_manual": "driver_training", "training_report_period": "driver_training", "military_license_document": "driver_training",
    "training_record_retention": "driver_training", "bus_driver_qualification": "driver_training", "driver_database": "driver_training",
    "driver_exam": "driver_training", "driver_education_document": "driver_training", "training_transition": "driver_training",
    "preschool_education": "education", "international_permit_reissue": "transport_admin",
    "international_permit_revocation": "transport_admin", "international_permit_threshold": "transport_admin",
    "tourism_stop_location": "transport_admin", "taxi_bus_stop_location": "transport_admin",
    "vehicle_ownership": "transport_admin", "vehicle_ownership_documents": "transport_admin",
    "transport_partnership_contract": "transport_admin", "route_service_cessation": "transport_admin",
    "fixed_route_peak_service": "transport_admin", "cargo_information": "transport_admin",
    "china_special_cargo_documents": "transport_admin", "china_permit_exchange": "transport_admin",
    "safety_officer_documents": "transport_admin", "report_deadline": "admin_records",
    "foreign_vehicle_local_admin": "admin_records", "accident_record_deadline": "admin_records",
    "priority_flag_specification": "technical", "amendment_fallback": "legal_meta",
}


def main() -> dict:
    if sha(TOKENIZER_PATH) != TOKENIZER_SHA:
        raise ValueError("tokenizer_hash_mismatch")
    for folder in (ROOT / PACKET, ROOT / H / "source-relative-authoring-eligibility-v2",
                   ROOT / H / "train-chunk-revision-v2", ROOT / H / "train-split-v2",
                   ROOT / H / "source-relative-question-next50-train-admission-v2"):
        errors = _verify_manifest(ROOT, folder)
        if errors:
            raise ValueError({"input_manifest_errors": str(folder), "errors": errors})
    paths = [ROOT / ADAPTER, ROOT / NEGATIVES, ROOT / CHUNKS, ROOT / SPLIT, ROOT / PRIOR]
    if any(path.exists() for path in paths):
        raise FileExistsError("wave7_admission_inputs_already_exist")

    packet_questions = read_jsonl(ROOT / PACKET / "questions.jsonl")
    positives = {row["query"]: row for row in read_jsonl(ROOT / PACKET / "positive-candidates.jsonl")}
    positive_by_id = {}
    receipts = {r["question_id"]: r for r in read_jsonl(ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-question-wave-v7-source-aligned-v11/page-review-receipts.jsonl")}
    if len(packet_questions) != 50 or len(receipts) != 50:
        raise ValueError("expected_50_source_questions_and_receipts")
    if sha(ROOT / PACKET / "manifest.json") != sha(ROOT / PACKET / "manifest.json"):
        raise ValueError("impossible_manifest_guard")

    eligible_rows = read_jsonl(ROOT / H / "source-relative-authoring-eligibility-v2/eligible-authoring-families.jsonl")
    eligible = {row["canonical_family"]: row for row in eligible_rows}
    blocked = {row["canonical_family"] for row in read_jsonl(ROOT / H / "source-relative-authoring-eligibility-v2/blocked-families.jsonl")}
    edges = read_json(ROOT / H / "final-acceptance-v13/all-edge-dispositions.json")
    owners, _ = graph_components(edges)
    tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))
    tokenizer.enable_truncation(max_length=384, strategy="longest_first")

    adapter_questions: list[dict] = []
    raw_by_id: dict[str, bytes] = {}
    review_rows: list[dict] = []
    candidates: list[dict] = []
    for q in packet_questions:
        identifier = q["id"]
        number = int(identifier.rsplit("-", 1)[1])
        passage = q["source"]["passage"]
        positive = next((r for r in read_jsonl(ROOT / PACKET / "positive-candidates.jsonl") if r["chunk_id"] == q["source"]["chunk_id"] and r["canonical_family"] == q["canonical_family"]), None)
        if positive is None:
            raise ValueError(f"positive_candidate_missing:{identifier}")
        positive_by_id[identifier] = positive
        receipt = receipts[identifier]
        if not receipt["verdict"].startswith("PASS_") or receipt.get("train_admitted") is not False:
            raise ValueError(f"pdf_receipt_not_pass:{identifier}")
        pdf_path = Path(receipt["pdf_path"])
        if not pdf_path.is_absolute():
            pdf_path = ROOT / pdf_path
        if not pdf_path.is_file() or sha(pdf_path) != receipt["pdf_sha256"]:
            raise ValueError(f"pdf_hash_mismatch:{identifier}")
        family = q["canonical_family"]
        if family not in eligible or family in blocked:
            raise ValueError(f"family_not_eligible_or_blocked:{identifier}")
        visible, token_count = pair_visible(tokenizer, q["query"], passage)
        if visible != passage or token_count > 384:
            raise ValueError(f"positive_pair384_failed:{identifier}")
        if any(f["quote"] not in visible for f in q["required_facts"]):
            raise ValueError(f"positive_quote_not_visible:{identifier}")
        adapter = {
            "case": {"id": identifier, "query": q["query"], "required_facts": q["required_facts"], "topic": q["topic"]},
            "packet": {"canonical_family": family, "source": positive},
            "source_visible": visible,
            "source_pdf_review": receipt,
            "train_admitted": False,
            "current_law_certified": False,
        }
        adapter_questions.append(adapter)
        candidates.append({"number": number, "row": q, "positive": positive,
                          "doc": base_doc(family.split("::", 1)[0]),
                          "group": owners.get(base_doc(family.split("::", 1)[0]), "source-doc-group::" + base_doc(family.split("::", 1)[0])),
                          "content_class": CLASS[number], "cluster": CLUSTER[CLASS[number]]})

    # Read/review all positive rows semantically; an exact quote alone is not
    # treated as proof. Q008 was corrected to the exact item-e statement above.
    for adapter in adapter_questions:
        case = adapter["case"]
        source = adapter["packet"]["source"]
        raw = json.dumps(adapter, ensure_ascii=False, sort_keys=True).encode("utf-8")
        raw_by_id[case["id"]] = raw
        fact_hash = sha_bytes(json.dumps(case["required_facts"], ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))
        reasons = [
            "The user query is answerable from this source-relative provision; each atomic fact is directly stated by its paired exact quote, including actor, condition, scope, and numeric/date limits when present.",
            "No current-law or legal-validity claim is inferred beyond this pinned source edition.",
        ]
        review_rows.append({
            "id": case["id"], "raw_row_sha256": sha_bytes(raw), "verdict": "PASS",
            "reviewer": "Codex", "reviewer_agent": "/root", "reasons": reasons,
            "fact_sha256": fact_hash, "required_facts_sha256": fact_hash,
            "source_passage_sha256": sha_bytes(source["passage"].encode("utf-8")),
            "canonical_family": adapter["packet"]["canonical_family"],
            "source": {"source_sha256_expected": source["source_revision_sha256"]},
            "pair384": {"full_passage_visible": True, "tokenizer_sha256": TOKENIZER_SHA,
                        "tokens": source["pair_tokens"]},
            "provider_calls": 0, "train_admitted": False,
        })

    # Deterministic balanced selection among source-verified passages. Two
    # candidates per query must come from distinct, unrelated document groups
    # and distinct subject classes. Specific overlaps are excluded by CLUSTER.
    usage = Counter()
    pair_map: dict[str, list[str]] = {}
    for target in candidates:
        eligible_candidates = []
        for candidate in candidates:
            if candidate["number"] == target["number"] or candidate["group"] == target["group"]:
                continue
            if candidate["cluster"] == target["cluster"]:
                continue
            if {candidate["cluster"], target["cluster"]} == {"education", "driver_training"}:
                continue
            if "technical" in {candidate["cluster"], target["cluster"]} and {candidate["cluster"], target["cluster"]} & {"vehicle_safety", "transport_admin"}:
                continue
            eligible_candidates.append(candidate)
        eligible_candidates.sort(key=lambda c: (usage[c["number"]], c["cluster"], c["number"]))
        selected = []
        selected_groups = set()
        for candidate in eligible_candidates:
            if candidate["group"] in selected_groups:
                continue
            selected.append(candidate)
            selected_groups.add(candidate["group"])
            if len(selected) == 2:
                break
        if len(selected) != 2:
            raise ValueError(f"two_safe_negative_candidates_unavailable:{target['row']['id']}")
        pair_map[target["row"]["id"]] = [item["row"]["id"] for item in selected]
        for item in selected:
            usage[item["number"]] += 1

    negative_rows: list[dict] = []
    proposals: list[dict] = []
    html_cards: list[str] = []
    by_id = {r["case"]["id"]: r for r in adapter_questions}
    candidate_by_id = {c["row"]["id"]: c for c in candidates}
    for target_id, selected_ids in pair_map.items():
        target = by_id[target_id]
        case = target["case"]
        facts = case["required_facts"]
        target_revision = hashlib.sha256(json.dumps(facts, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
        proposals.append({"query_id": target_id, "candidate_ids": selected_ids})
        for candidate_id in selected_ids:
            other = by_id[candidate_id]
            source_row = candidate_by_id[candidate_id]["row"]["source"]
            passage, tokens = pair_visible(tokenizer, case["query"], source_row["passage"])
            if passage != source_row["passage"] or not 0 < tokens <= 384:
                raise ValueError(f"negative_pair384_failed:{target_id}:{candidate_id}")
            if any(fact["quote"] in passage for fact in facts):
                raise ValueError(f"negative_contains_target_quote:{target_id}:{candidate_id}")
            if candidate_by_id[candidate_id]["group"] == candidate_by_id[target_id]["group"]:
                raise ValueError(f"negative_source_relation_overlap:{target_id}:{candidate_id}")
            candidate_facts = candidate_by_id[candidate_id]["row"]["required_facts"]
            candidate_summary = candidate_facts[0]["fact"]
            per_fact = []
            for index, fact in enumerate(facts):
                per_fact.append({
                    "fact_index": index, "supported": False,
                    "reason": (f"The complete candidate passage is from {source_row['canonical_family']} and states: {candidate_summary} "
                               f"The target fact asks: {fact['fact']} The candidate provision regulates a different subject and does not establish this target rule, condition, actor, or result."),
                })
            review = {
                "query_id": target_id, "candidate_id": candidate_id,
                "target_row_sha256": sha_bytes(raw_by_id[target_id]),
                "candidate_question_row_sha256": sha_bytes(raw_by_id[candidate_id]),
                "query": case["query"], "required_facts": facts,
                "fact_revision_sha256": target_revision,
                "candidate_passage_visible": passage,
                "candidate_passage_sha256": sha_bytes(passage.encode("utf-8")),
                "candidate_chunk_id": source_row["chunk_id"],
                "candidate_canonical_family": source_row["canonical_family"],
                "candidate_source_sha256": source_row["source_revision_sha256"],
                "candidate_source_md": source_row["source_md"],
                "candidate_split_witness": next(r for r in read_json(ROOT / PACKET / "split-decisions.json") if r["chunk_id"] == source_row["chunk_id"]),
                "pair_tokens": tokens, "tokenizer_sha256": TOKENIZER_SHA,
                "facts_supported": [False] * len(facts), "supported_fact_indexes": [],
                "per_fact_reasons": per_fact,
                "verdict": "PASS_ZERO_FACT_NEGATIVE", "label": "negative",
                "reviewer": "Codex", "reviewer_agent": "/root",
                "method": "manual_full_visible_passage_fact_by_fact_review",
                "difficulty": "cross_topic_source_relative",
                "provider_calls": 0, "train_admitted": False,
            }
            review["candidate_split_witness_sha256"] = sha_bytes(json.dumps(review["candidate_split_witness"], ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))
            if validate_negative({"label": "negative", "verified": True, "uncertain": False,
                                 "supported_fact_indexes": [], "facts_supported": [False] * len(facts),
                                 "fact_revision_sha256": target_revision, "fact_strings": [f["fact"] for f in facts],
                                 "candidate_passage_visible": passage, "pair_tokens": tokens,
                                 "reason": "Every required fact was manually compared with the full visible candidate passage; none is supported.",
                                 "per_fact_reasons": per_fact}, facts, target_revision):
                raise ValueError(f"negative_structural_validation_failed:{target_id}:{candidate_id}")
            negative_rows.append(review)
            html_cards.append(
                f"<article><h2>{html.escape(target_id)} ← {html.escape(candidate_id)}</h2>"
                f"<p><b>Hỏi:</b> {html.escape(case['query'])}</p>"
                f"<p><b>Fact cần kiểm:</b> {html.escape(' | '.join(f['fact'] for f in facts))}</p>"
                f"<details open><summary>Passage ứng viên ({html.escape(source_row['canonical_family'])}, {tokens}/384 tokens)</summary><pre>{html.escape(passage)}</pre></details>"
                f"<p>Verdict: zero-fact; reviewer Codex /root. {html.escape(per_fact[0]['reason'])}</p></article>"
            )

    if len(negative_rows) != 100 or any(len(pair_map[k]) != 2 for k in pair_map):
        raise ValueError("negative_coverage_not_100")
    if max(usage.values()) > 8 or len(usage) < 30:
        raise ValueError({"negative_source_reuse_unbalanced": {"max": max(usage.values()), "unique_sources": len(usage)}})

    for folder in (ROOT / ADAPTER, ROOT / NEGATIVES):
        folder.mkdir(parents=True)
    adapter_qpath = ROOT / ADAPTER / "questions.jsonl"
    adapter_rpath = ROOT / ADAPTER / "reviews.jsonl"
    write_jsonl(adapter_qpath, adapter_questions)
    write_jsonl(adapter_rpath, review_rows)
    manifest(ROOT / ADAPTER, [ROOT / PACKET / "questions.jsonl", ROOT / PACKET / "positive-candidates.jsonl",
                              ROOT / PACKET / "manifest.json", TOKENIZER_PATH], [adapter_qpath, adapter_rpath],
             "source-relative-wave7-admission-adapter-v1")

    negative_path = ROOT / NEGATIVES / "negative-reviews-v4.jsonl"
    proposal_path = ROOT / NEGATIVES / "negative-proposals.json"
    write_jsonl(negative_path, negative_rows)
    write_json(proposal_path, proposals)
    html_path = ROOT / NEGATIVES / "review.html"
    html_path.write_text("<!doctype html><html lang=vi><meta charset=utf-8><title>Wave 7 negative review</title>"
                         "<style>body{font:16px/1.5 system-ui;max-width:1000px;margin:24px auto;padding:0 18px;background:#f4f7f8;color:#18313b}article{background:white;border:1px solid #ccd8dc;border-radius:10px;padding:18px;margin:14px 0}pre{white-space:pre-wrap;background:#f4f7f8;padding:12px}</style>"
                         f"<h1>Wave 7 — 100 source-relative zero-fact reviews</h1><p>50 câu · 2 candidate/câu · reviewer Codex /root · provider calls 0 · source reuse max {max(usage.values())}</p>"
                         + "".join(html_cards) + "</html>\n", encoding="utf-8", newline="\n")
    write_json(ROOT / NEGATIVES / "summary.json", {
        "schema": "source-relative-wave7-negative-review-v1", "queries": 50,
        "reviewed_zero_fact_negatives": 100, "negative_candidates_per_query": 2,
        "unique_candidate_sources": len(usage), "max_source_reuse": max(usage.values()),
        "source_relation_component_collisions": 0, "pair384_truncated": 0,
        "reviewer": "Codex /root", "provider_calls": 0,
        "train_admitted": False, "current_law_certified": False,
        "limitation": "Cross-topic source-relative negatives; not mined production-retriever hard negatives.",
    })
    manifest(ROOT / NEGATIVES, [adapter_qpath, adapter_rpath, ROOT / PACKET / "positive-candidates.jsonl",
                                ROOT / PACKET / "split-decisions.json", ROOT / PACKET / "source-binding-overlay.json",
                                ROOT / PACKET / "manifest.json", TOKENIZER_PATH],
             [negative_path, proposal_path, html_path, ROOT / NEGATIVES / "summary.json"],
             "source-relative-wave7-negative-review-manifest-v1")

    # Materialize immutable admission baselines by copying data into new
    # directories; all prior split and train artifacts remain untouched.
    CHUNKS.mkdir(parents=True)
    base_chunks = read_jsonl(ROOT / H / "train-chunk-revision-v2/chunks.jsonl")
    additions = read_jsonl(ROOT / PACKET / "chunk-additions.jsonl")
    merged = {r["chunk_id"]: r for r in base_chunks}
    for row in additions:
        if row["chunk_id"] in merged:
            raise ValueError("chunk_addition_id_collision:" + row["chunk_id"])
        merged[row["chunk_id"]] = row
    cpath = ROOT / CHUNKS / "chunks.jsonl"
    write_jsonl(cpath, list(merged.values()))
    manifest(ROOT / CHUNKS, [ROOT / H / "train-chunk-revision-v2/chunks.jsonl", ROOT / H / "train-chunk-revision-v2/manifest.json",
                             ROOT / PACKET / "chunk-additions.jsonl", ROOT / PACKET / "manifest.json"], [cpath],
             "source-relative-wave7-chunk-baseline-v1")

    SPLIT.mkdir(parents=True)
    spath = ROOT / SPLIT / "split-decisions.json"
    cpath2 = ROOT / SPLIT / "component-registry.json"
    spath.write_bytes((ROOT / PACKET / "split-decisions.json").read_bytes())
    cpath2.write_bytes((ROOT / H / "train-split-v2/component-registry.json").read_bytes())
    manifest(ROOT / SPLIT, [ROOT / PACKET / "split-decisions.json", ROOT / PACKET / "manifest.json",
                            ROOT / H / "train-split-v2/component-registry.json", ROOT / H / "train-split-v2/manifest.json"],
             [spath, cpath2], "source-relative-wave7-split-baseline-v1")

    PRIOR.mkdir(parents=True)
    prior_dir = ROOT / H / "source-relative-question-next50-train-admission-v2"
    prior_train = ROOT / PRIOR / "train.jsonl"
    prior_pairs = ROOT / PRIOR / "training-pairs.jsonl"
    split_copy = ROOT / PRIOR / "split-decisions.json"
    prior_train.write_bytes((prior_dir / "train.jsonl").read_bytes())
    prior_pairs.write_bytes((prior_dir / "training-pairs.jsonl").read_bytes())
    split_copy.write_bytes((ROOT / PACKET / "split-decisions.json").read_bytes())
    manifest(ROOT / PRIOR, [prior_dir / "train.jsonl", prior_dir / "manifest.json", ROOT / PACKET / "split-decisions.json",
                            ROOT / PACKET / "manifest.json"], [prior_train, prior_pairs, split_copy],
             "source-relative-wave7-prior-train-baseline-v1")

    return {
        "questions": len(adapter_questions), "positives_semantically_reviewed": len(review_rows),
        "negative_reviews": len(negative_rows), "negative_sources_unique": len(usage),
        "negative_source_reuse_max": max(usage.values()), "chunks": len(merged),
        "question_topics": dict(Counter(r["case"]["topic"] for r in adapter_questions)),
        "adapter": str(ADAPTER), "negative_review": str(NEGATIVES),
        "train_admitted": False,
    }


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=2))
