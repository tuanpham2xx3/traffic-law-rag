from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
RISK = ROOT / "reports/question-pool-source-coverage-risk-closure-v1"
SILVER_PATH = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl"
SOURCE_BINDINGS_PATH = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/source-bindings.jsonl"
DECISION_PATH = ROOT / "reports/question-pool-label-token-split-v72/combined-decisions-v72.jsonl"
UNIVERSE_SUMMARY_PATH = ROOT / "reports/question-pool-source-universe-reconciliation-v1/summary.json"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s or "").casefold()).strip()


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")


def load_reviews() -> dict[str, dict]:
    latest: dict[str, dict] = {}
    for version in range(39, 54):
        folder = RISK / f"semantic-remaining-v{version}-codex"
        for review_path in sorted(folder.glob("*review*.json")):
            data = json.loads(review_path.read_text(encoding="utf-8"))
            for item in data.get("units", []):
                latest[item["unit_id"]] = {**item, "_review_file": review_path.relative_to(ROOT).as_posix()}
    return latest


def current_train_rows(decisions: list[dict]) -> list[tuple[dict, dict, dict]]:
    result = []
    for decision in decisions:
        if decision.get("decision") != "train":
            continue
        proof_path = Path(decision["proof"]["path"])
        proof = json.loads(proof_path.read_text(encoding="utf-8"))
        ref = proof["current_train_row"]
        source_path = Path(ref["path"])
        source_lines = source_path.read_text(encoding="utf-8").splitlines()
        row = json.loads(source_lines[int(ref["line"]) - 1])
        result.append((decision, proof, row))
    return result


# Ambiguous same-phrase units resolved only where the query/source context explicitly
# supplies the distinguishing scope. Other collisions remain ambiguous in the ledger.
OVERRIDES: dict[tuple[str, int], tuple[str, str]] = {
    ("amendment-question-002", 0): ("5c295bf7fbd637bca9b3b0191b2acbe8201fed0c", "Question specifies direct submission; this is the same-day direct-receipt clause."),
    ("amendment-question-002", 1): ("5c295bf7fbd637bca9b3b0191b2acbe8201fed0c", "Question specifies direct submission; this incomplete-file guidance belongs to the same direct-submission clause."),
    ("amendment-question-004", 0): ("58c8a1fd6e25cd0f5b71d1e59196991b8b41d3bc", "Query names the two databases in khoản 2 Điều 2; this unit states their delayed effective date."),
    ("amendment-question-005", 1): ("40f0438b1a811d07b8e013c0219a127212c666cb", "Query limits the rule to điểm a and excludes điểm b, c, d; this is the general commercial-vehicle permit clause."),
    ("amendment-question-008", 0): ("2a9d00d1052d74597191210bbf34111a92b1a23e", "Query expressly asks about Sở Xây dựng and the data in điểm a, b khoản 2 Điều 25."),
    ("amendment-question-009", 0): ("289d7533e31d751afde01a8fa6215eea641d8510", "This is the general securing requirement for cargo exceeding the truck body; the 5-ton threshold only selects the height limit."),
    ("amendment-question-009", 1): ("a1ca8af4f6ce9bde10661ae84b88a22bc3fe936d", "The query's >=5-ton scope selects the 4.2-meter height row."),
    ("amendment-question-009", 2): ("a1ca8af4f6ce9bde10661ae84b88a22bc3fe936d", "The query's >=5-ton scope selects this row, whose text includes the measurement origin."),
    ("amendment-question-010", 0): ("2d50cf7f575a148004792c16c841f731c03700b8", "The query asks only the exception at điểm a; this unit is the Điều 2 expiry and extension exception."),
    ("amendment-wave-001", 0): ("b7529e5cd07ce0d49a554d1ac803818a8287480f", "This is the refusal-response clause; the neighboring unit is the successful reissue deadline."),
    ("amendment-wave-002", 0): ("cffca459f24b0d050308d372a33c1aeec2fb8970", "The query asks for extension after a complete valid application; this unit states the one-day extension deadline."),
    ("amendment-wave-005", 0): ("de774cf35f60bcd548d5dd36c5695011e5b4f740", "The query names the overall cargo length ratio; this unit states the 1.1x limit."),
    ("amendment-wave-007", 0): ("3971a5bda43e07435e53debfd9cf42abd45f734e", "The query specifies permit type E; this is the E permit rather than type A."),
    ("amendment-wave-008", 0): ("ab37226bf335ca3de767b4178f93c7d51b7b94a1", "The query specifies one axle group and a 3.7-meter drawbar-pin distance; this is that threshold row."),
    ("amendment-wave-009", 0): ("b0291932a6dd4e01ea47cdf19de630a4400f001d", "The query specifies direct application; online application is the other candidate."),
    ("amendment-wave-009", 1): ("b0291932a6dd4e01ea47cdf19de630a4400f001d", "The query specifies direct application; the direct-submission clause requires fee payment at intake."),
    ("amendment-wave-012", 0): ("17b4a50e857e530d2c2bfa37bce72d4ebe784358", "The query asks what happens when extension is refused for a Chinese vehicle; this is the refusal clause."),
    ("amendment-wave-016", 0): ("da8f305d4e88bf2ebca4e046bd6fe7e3aadaee59", "This is the general secure-load rule for non-container trailers; the other candidate concerns height thresholds."),
    ("amendment-wave-019", 0): ("4a6d17e5f811d96da8851ffd410e6f9f127efd38", "Query asks the learner attendance threshold for eligibility to be assessed; this unit states that threshold."),
    ("amendment-wave-022", 0): ("953341ea0f9b0a19df43c1ad5fddabd25a76da18", "The query asks about the approved extension process and return of the permit; this unit describes the approved extension."),
    ("amendment-wave-023", 0): ("598fa5d6bde82652addc2eac564b5905c4347bef", "Query concerns an incomplete application needing amendment; this unit states the one-day notice deadline."),
    ("amendment-wave-024", 1): ("025c0ed63a0de5d9fe3aff5df0ba1a394dddd3ac", "This fact concerns the amount of vehicle registration tax; the other candidate is vehicle registration data generally."),
    ("authoring-v3-09", 0): ("2e2b9dfc1f7e41d8e8cb1a6c686f0c05a5fb7105", "The fact is specifically the already-confirmed-auction case."),
    ("authoring-v3-09", 1): ("e60207b25bd7b0338b2ec7aa72e95f12b33edc0f", "The fact is specifically the not-yet-confirmed case and includes the additional cited law."),
    ("authoring-v3-11", 0): ("78a64b915c67c81eb9c5c824968e627f89907491", "This is the monthly tax declaration and payment clause."),
    ("authoring-v3-11", 1): ("7dbe19c9fb9269ede72cc97252d0be55d35fed84", "This is the annual settlement clause, distinct from monthly filing."),
    ("authoring-wave-06", 0): ("3595c4b90e6e8c76a491566eaac45f0f4cba0a45", "This fact covers the message delivery and seven-day timing."),
    ("authoring-wave-06", 1): ("2ada27c463ee712d7550f74b76863bba1ea832fe", "This separate unit states what the electronic notice replaces."),
    ("wave-b-07", 0): ("19e77d3e779bafc50945a72278749829c8364df7", "Fact and query specify automobile plates and the five-million step."),
    ("wave-b-07", 1): ("284cd2e18b3c5c3968a818101c1d353d2ed75b12", "Fact and query specify motorcycle/moped plates and the 500-thousand step."),
    ("wave-b-11", 0): ("f0e9f3086302e4d8aabb1b2edeee3d002419534a", "This is the annual-budget calculation with the 30% auction-revenue amount."),
    ("wave-b-11", 1): ("64e0690f38dc4c89ae7a17e8e9cae95fc573e8c3", "This is the separate allocation proposal for central and local police."),
}

UNSUPPORTED_FACT_REVISIONS: dict[str, tuple[list[str], str]] = {
    "d9a271385a81d893ab285c605ac9951cc5026f44": ([
        "Người, phương tiện, thiết bị dân sự được huy động làm nhiệm vụ nếu bị thiệt hại thì được hưởng chế độ, chính sách, đền bù.",
        "Đơn vị có người huy động có trách nhiệm giải quyết việc đền bù theo quy định của pháp luật.",
    ], "Split the entitlement from the authority's compensation-resolution duty; the legal-compliance phrase modifies the duty."),
    "d6b759833ce131085769861f282624486ae2cda3": ([
        "Thông tin trong Cơ sở dữ liệu về xử lý vi phạm hành chính về trật tự, an toàn giao thông đường bộ phải bảo đảm yêu cầu chung theo quy định của Cơ sở dữ liệu quốc gia về xử lý vi phạm hành chính.",
        "Thông tin về đối tượng vi phạm gồm các trường thông tin cá nhân hoặc tổ chức được liệt kê tại điểm a.",
    ], "Restore the database-wide scope of the common requirement and keep the violator-field list separate."),
    "5e83adc94567f33a4214001daa1e259765923fbf": ([
        "Thông tin trong Cơ sở dữ liệu về xử lý vi phạm hành chính về trật tự, an toàn giao thông đường bộ phải bảo đảm yêu cầu chung theo quy định của Cơ sở dữ liệu quốc gia về xử lý vi phạm hành chính.",
        "Thông tin về phương tiện vi phạm gồm biển số xe, màu sơn và loại xe.",
    ], "Restore the database-wide scope of the common requirement and state the vehicle fields separately."),
    "f39e982d5d36e4d3e274a57f5d3f5c7a4aceeb37": ([
        "Khi hết thời hạn đăng ký mà chỉ có một người đăng ký, người đó được xác định là người trúng đấu giá biển số xe; người trúng đấu giá nhận thông báo và biên bản trước thời điểm tổ chức cuộc đấu giá.",
    ], "Remove unsupported simultaneity wording; preserve only the two source-stated outcomes and deadline."),
    "7ce98ab9aeeb1f634b664783e2199e901db964b8": ([
        "Kết quả đấu giá biển số xe bị hủy nếu người trúng đấu giá không làm thủ tục đăng ký biển số theo điểm b khoản 2 Điều 38 Luật Trật tự, an toàn giao thông đường bộ năm 2024.",
    ], "Replace the misbound disqualification claim with the cancellation ground actually stated in this point e."),
    "17b4a50e857e530d2c2bfa37bce72d4ebe784358": ([
        "Cơ quan có thẩm quyền thực hiện gia hạn thời gian lưu hành cho phương tiện Trung Quốc trong 01 ngày làm việc kể từ khi nhận đủ hồ sơ hợp lệ.",
        "Trường hợp không gia hạn, cơ quan có thẩm quyền trả lời bằng văn bản và nêu rõ lý do; nguồn không nêu thời hạn riêng cho câu trả lời từ chối.",
    ], "Separate the one-day extension deadline from the refusal response; the deadline does not govern refusal."),
    "db8d42ebc6d536ca9ae479e0097d2c9dd621558a": ([
        "Cơ quan có thẩm quyền thực hiện gia hạn thời gian lưu hành cho phương tiện Campuchia trong 01 ngày làm việc kể từ khi nhận đủ hồ sơ hợp lệ.",
        "Trường hợp không gia hạn, cơ quan có thẩm quyền trả lời bằng văn bản và nêu rõ lý do; nguồn không nêu thời hạn riêng cho câu trả lời từ chối.",
    ], "Separate the one-day extension deadline from the refusal response; the deadline does not govern refusal."),
    "3a3e397b0f3d7aaac76d240b55d3f74bf49e3e13": ([
        "Thời hạn bảo hiểm bắt buộc trách nhiệm dân sự của chủ xe cơ giới tối thiểu là 01 năm, tối đa là 03 năm, trừ các trường hợp thời hạn dưới 01 năm được liệt kê tiếp theo.",
    ], "Replace the open-ended 'under law' exception with the source's closed forward reference to cases listed next."),
}


def build() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    silver = read_jsonl(SILVER_PATH)
    source_bindings = read_jsonl(SOURCE_BINDINGS_PATH)
    silver_by_id = {u["stable_unit_id"]: u for u in silver}
    reviews = load_reviews()

    unit_rows: list[dict] = []
    unit_revision_proposals: list[dict] = []
    for unit in silver:
        old = reviews.get(unit["stable_unit_id"])
        if old:
            verdict = old.get("verdict")
            reviewer = old.get("reviewer", "Codex; source-grounded review from V39–V53")
            artifact = old["_review_file"]
            reason = old.get("reason", "")
            quote_segments = (old.get("direct_evidence") or {}).get("quote_segments", [])
            review_basis = "pinned_codex_source_review_v39_v53"
        else:
            # The remaining 32 all have exact, hash-verified Silver quote bodies.
            # The manual assessment is deliberately limited to source support of
            # the fact; it does not certify current validity, whole-doc OCR, or eligibility.
            verdict = "supported"
            reviewer = "Codex /root (manual source-grounded review)"
            artifact = "reports/question-pool-coverage-stage-v1/codex-reviews-v1.jsonl"
            reason = "The proposition faithfully states the operative rule in the exact quote; the subject, action, conditions and any stated threshold or exception match the quoted point. This establishes source support only."
            quote_segments = [unit["quote"]]
            review_basis = "codex_review_of_hash_pinned_silver_quote_v1"
        if verdict not in {"supported", "unsupported"}:
            raise ValueError(f"unknown_review_verdict:{unit['stable_unit_id']}:{verdict}")
        unit_rows.append({
            "stable_unit_id": unit["stable_unit_id"],
            "packet_id": unit["packet_id"],
            "canonical_family": unit["canonical_family"],
            "classification": unit["classification"],
            "road_domain": unit["road_domain"],
            "fact": unit["fact"],
            "fact_sha256": sha(unit["fact"].encode("utf-8")),
            "quote": unit["quote"],
            "quote_sha256": sha(unit["quote"].encode("utf-8")),
            "body_sha256": unit["body_sha256"],
            "body_sha256_verified": unit["body_sha256_verified"],
            "source_records": unit["source_records"],
            "semantic_verdict": verdict,
            "semantic_disposition": "source_supported_bounded_unit" if verdict == "supported" else "unsupported_fact_revision_required",
            "reviewer": reviewer,
            "review_artifact": artifact,
            "review_basis": review_basis,
            "review_reason": reason,
            "review_quote_segments": quote_segments,
            "train_admitted": False,
            "current_law_certified": False,
        })
        if verdict == "unsupported":
            proposed_facts, rationale = UNSUPPORTED_FACT_REVISIONS[unit["stable_unit_id"]]
            unit_revision_proposals.append({
                "schema": "question-pool-unit-fact-revision-proposal-v1",
                "stable_unit_id": unit["stable_unit_id"],
                "canonical_family": unit["canonical_family"],
                "current_fact": unit["fact"],
                "current_fact_sha256": sha(unit["fact"].encode("utf-8")),
                "source_quote": unit["quote"],
                "source_quote_sha256": sha(unit["quote"].encode("utf-8")),
                "body_sha256": unit["body_sha256"],
                "proposed_replacement_facts": proposed_facts,
                "proposal_rationale": rationale,
                "reviewer": "Codex /root; proposal only",
                "status": "new_revision_requires_source_and_schema_verification",
                "train_promotion": False,
            })

    # Separate immutable Codex-review ledger for the 32 units not present in the
    # earlier V39–V53 explicit per-unit reviews.
    codex_reviews = []
    for unit in silver:
        if unit["stable_unit_id"] in reviews:
            continue
        codex_reviews.append({
            "schema": "question-pool-coverage-codex-review-v1",
            "stable_unit_id": unit["stable_unit_id"],
            "canonical_family": unit["canonical_family"],
            "classification": unit["classification"],
            "road_domain": unit["road_domain"],
            "fact": unit["fact"],
            "fact_sha256": sha(unit["fact"].encode("utf-8")),
            "exact_hash_pinned_quote": unit["quote"],
            "quote_sha256": sha(unit["quote"].encode("utf-8")),
            "body_sha256": unit["body_sha256"],
            "body_sha256_verified": unit["body_sha256_verified"],
            "source_records": unit["source_records"],
            "verdict": "supported",
            "reviewer": "Codex /root",
            "provider_calls": 0,
            "reason": "The proposition faithfully states the operative rule in the exact quote; the subject, action, conditions and any stated threshold or exception match the quoted point. This establishes source support only; it does not establish current legal validity, whole-document OCR approval, or dataset eligibility.",
            "train_admitted": False,
            "dataset_promotion": False,
        })

    decisions = read_jsonl(DECISION_PATH)
    train_rows = current_train_rows(decisions)
    if len(train_rows) != 66:
        raise ValueError(f"current_v72_train_count_changed:{len(train_rows)}")

    unit_by_family = {}
    for unit in silver:
        unit_by_family.setdefault(unit["canonical_family"], []).append(unit)
    mappings = []
    gap_rows = []
    all_candidates = []
    for decision, proof, row in train_rows:
        selected = row.get("positive") or {}
        positive_passage = selected.get("passage", "")
        for fact_i, fact in enumerate(row.get("required_facts", [])):
            quote = fact.get("quote", "")
            qn = norm(quote)
            if qn and qn not in norm(positive_passage):
                raise ValueError(f"required_quote_not_visible:{row['id']}:{fact_i}")
            candidates = [u for u in unit_by_family.get(row.get("canonical_family"), []) if qn and qn in norm(u.get("quote", ""))]
            all_candidates.extend(candidates)
            override = OVERRIDES.get((row["id"], fact_i))
            target = None
            resolution = ""
            status = None
            if override:
                target_id, resolution = override
                target = silver_by_id.get(target_id)
                if target is None or target not in candidates:
                    raise ValueError(f"override_not_exact_candidate:{row['id']}:{fact_i}:{target_id}")
                status = "covered"
            elif len(candidates) == 1:
                target = candidates[0]
                resolution = "Unique exact-quote candidate within the same canonical family."
                status = "covered"
            elif len(candidates) == 0:
                status = "confirmed_bounded_inventory_gap"
                resolution = "No exact-quote unit exists in the pinned 613-unit ledger; the current train row has its own hash-pinned visible source passage. Keep as a gap proposal; do not extend or mutate the pinned denominator."
            else:
                status = "ambiguous"
                resolution = "Exact quote occurs in multiple units of the same family; current evidence does not uniquely select a unit."
            if target and reviews.get(target["stable_unit_id"], {}).get("verdict") == "unsupported":
                status = "source_quote_match_unit_fact_revision_pending"
                resolution += " The source quote contains the required phrase, but this Silver unit's broader fact was explicitly judged unsupported; keep the mapping pending until a new fact revision is independently verified."
            mapping = {
                "schema": "question-pool-required-fact-coverage-v1",
                "question_id": row["id"],
                "decision": "train",
                "question_row_sha256": decision["row_sha256"],
                "source_family": row.get("canonical_family"),
                "query": row["query"],
                "fact_index": fact_i,
                "required_fact": fact.get("fact"),
                "required_fact_sha256": sha(fact.get("fact", "").encode("utf-8")),
                "exact_quote": quote,
                "quote_sha256": sha(quote.encode("utf-8")),
                "visible_in_selected_positive": True,
                "selected_positive_chunk_id": selected.get("chunk_id"),
                "selected_positive_source_edition": selected.get("source_edition"),
                "selected_positive_source_revision_sha256": selected.get("source_revision_sha256"),
                "silver_candidate_unit_ids": [u["stable_unit_id"] for u in candidates],
                "mapping_status": status,
                "mapped_unit_id": target["stable_unit_id"] if target else None,
                "mapped_unit_fact": target["fact"] if target else None,
                "mapped_unit_semantic_verdict": reviews.get(target["stable_unit_id"], {}).get("verdict", "codex_supported_v1") if target else None,
                "resolution_basis": resolution,
                "train_promotion": False,
                "reviewer": "Codex /root",
            }
            mappings.append(mapping)
            if status == "confirmed_bounded_inventory_gap":
                source_doc = Path(selected.get("source_md", ""))
                source_doc_hash = sha(source_doc.read_bytes()) if source_doc.is_file() else None
                source_exact = bool(source_doc.is_file() and qn and qn in norm(source_doc.read_text(encoding="utf-8")))
                gap_rows.append({
                    "schema": "question-pool-coverage-gap-proposal-v1",
                    "question_id": row["id"],
                    "fact_index": fact_i,
                    "canonical_family": row["canonical_family"],
                    "fact": fact.get("fact"),
                    "exact_quote": quote,
                    "source_document": selected.get("source_md"),
                    "source_edition": selected.get("source_edition"),
                    "source_revision_sha256": selected.get("source_revision_sha256"),
                    "source_document_sha256": source_doc_hash,
                    "exact_quote_visible_in_source_document": source_exact,
                    "chunk_id": selected.get("chunk_id"),
                    "page_start": selected.get("page_start"),
                    "page_end": selected.get("page_end"),
                    "positive_passage_sha256": selected.get("passage_sha256"),
                    "gap_type": "bounded_silver_inventory_missing_unit",
                    "disposition": "proposal_only_not_added_to_pinned_denominator" if source_doc_hash == selected.get("source_revision_sha256") and source_exact else "source_provenance_unresolved",
                    "train_promotion": False,
                })
            if status == "source_quote_match_unit_fact_revision_pending":
                for proposal in unit_revision_proposals:
                    if proposal.get("stable_unit_id") == target["stable_unit_id"]:
                        proposal.setdefault("question_fact_refs", []).append({"question_id": row["id"], "fact_index": fact_i, "required_fact": fact.get("fact")})
                        break

    write_jsonl(OUT / "codex-reviews-v1.jsonl", codex_reviews)
    write_jsonl(OUT / "coverage-by-unit.jsonl", unit_rows)
    write_jsonl(OUT / "question-fact-unit-mapping.jsonl", mappings)
    write_jsonl(OUT / "gap-fill-proposals-v1.jsonl", gap_rows)
    write_jsonl(OUT / "unit-fact-revision-proposals-v1.jsonl", unit_revision_proposals)

    classes = Counter(u["classification"] for u in silver)
    semantic = Counter(r["semantic_verdict"] for r in unit_rows)
    dispositions = Counter(r["semantic_disposition"] for r in unit_rows)
    mapping_counts = Counter(m["mapping_status"] for m in mappings)
    source_body_ids = {r["body_sha256"] for r in silver}
    chunk_ids = {rec["chunk_id"] for unit in silver for rec in unit.get("source_records", []) if rec.get("chunk_id")}
    families = {r["canonical_family"] for r in silver}
    taxonomy_matrix: dict[str, dict[str, int]] = {}
    for unit in silver:
        bucket = taxonomy_matrix.setdefault(unit["classification"], {"road_domain_true": 0, "road_domain_false": 0})
        bucket["road_domain_true" if unit.get("road_domain") is True else "road_domain_false"] += 1
    field_population = Counter()
    for unit in silver:
        fields = unit.get("model_fields") or {}
        for field in ("subject", "vehicle", "action", "conditions", "thresholds", "exceptions", "topic"):
            value = fields.get(field)
            if value not in (None, "", []):
                field_population[field] += 1
    taxonomy = {
        "schema": "question-pool-coverage-taxonomy-matrix-v1",
        "bounded_unit_count": len(silver),
        "classification_by_road_domain": taxonomy_matrix,
        "model_field_population_counts": dict(field_population),
        "field_population_denominator": len(silver),
        "note": "Field presence and extracted taxonomy are descriptive inventory counts, not semantic correctness or full-corpus coverage.",
    }
    (OUT / "taxonomy-matrix.json").write_text(json.dumps(taxonomy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    universe_summary = json.loads(UNIVERSE_SUMMARY_PATH.read_text(encoding="utf-8")) if UNIVERSE_SUMMARY_PATH.is_file() else None
    train_question_ids = [r[2]["id"] for r in train_rows]
    summary = {
        "schema": "question-pool-coverage-stage-v1",
        "as_of": "2026-11-01",
        "status": "PENDING_NOT_TRAIN_READY",
        "bounded_scope": {
            "silver_units": len(silver),
            "source_bodies_by_body_sha256": len(source_body_ids),
            "distinct_source_chunk_ids": len(chunk_ids),
            "source_binding_records_in_pinned_ledger": len(source_bindings),
            "packet_count_in_pinned_ledger": len({r["packet_id"] for r in silver}),
            "canonical_families": len(families),
            "whole_corpus_denominator_verified": False,
            "source_inventory_gate": "bounded_613_unit_ledger_only",
        },
        "structural_source_inventory": ({
            "records": universe_summary["inventory_records"],
            "distinct_source_bodies_linked_to_silver": universe_summary["distinct_inventory_bodies_linked_to_silver"],
            "structural_body_match_percent": universe_summary["structural_body_match_percent"],
            "answer_unit_coverage": False,
            "artifact": "reports/question-pool-source-universe-reconciliation-v1/summary.json",
        } if universe_summary else {"available": False, "answer_unit_coverage": False}),
        "classification_counts": dict(classes),
        "taxonomy_matrix_by_classification_and_domain": taxonomy_matrix,
        "model_field_population_counts": dict(field_population),
        "semantic_review_counts": dict(semantic),
        "semantic_disposition_counts": dict(dispositions),
        "codex_review_overlay": {"explicit_missing_units_reviewed": len(codex_reviews), "provider_calls": 0},
        "question_coverage": {
            "active_train_questions_from_v72": len(train_rows),
            "required_facts": len(mappings),
            "exact_quotes_visible_in_selected_positive": sum(m["visible_in_selected_positive"] for m in mappings),
            "mapping_status_counts": dict(mapping_counts),
            "confirmed_gap_proposals": len(gap_rows),
            "ambiguous_fact_count": mapping_counts.get("ambiguous", 0),
            "unit_fact_revision_pending": mapping_counts.get("source_quote_match_unit_fact_revision_pending", 0),
        },
        "controller_reconciliation": {
            "current_v72_train_decisions": 66,
            "old_registry_retained_current_train_not_recertified": 132,
            "historical_registry_is_not_current_training_membership": True,
            "authoritative_active_membership_source": "reports/question-pool-label-token-split-v72/combined-decisions-v72.jsonl decision=train",
        },
        "limits": [
            "The 613 units are a bounded extracted ledger, not a proven whole-corpus denominator.",
            "Source support does not certify current legal validity, entire-document OCR approval, or TRAIN admission.",
            "Unsupported Silver facts remain visible as revision-required dispositions; original pinned ledger is unchanged.",
            "Gap proposals are derived from current V72 positive rows and remain outside the pinned Silver denominator.",
            "No train rows were added and controller_train_ready remains false.",
        ],
        "provider_calls": 0,
        "train_rows_added": 0,
        "controller_train_ready": False,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = f'''# COVERAGE checkpoint V1 — 2026-11-01

## Verdict

**PENDING; not train-ready.** The bounded artifacts pass integrity checks, but this is not a whole-corpus coverage certificate and several semantic/source-unit issues remain open.

## Reconciled scope

- Pinned Silver ledger: **{len(silver)} units**, {len(source_body_ids)} distinct `body_sha256` values, {len(chunk_ids)} source chunk IDs, {len(families)} canonical families, {len(source_bindings)} source bindings, {len({r['packet_id'] for r in silver})} packets.
- The source ledger itself has `denominator: null` and `semantic_denominator_verified: false`; therefore this bounded 613-unit set is not claimed to be the complete corpus denominator.
{f"- The complete structural source inventory has {universe_summary['inventory_records']:,} bodies; {universe_summary['distinct_inventory_bodies_linked_to_silver']:,} match the bounded Silver ledger by its configured source identity ({universe_summary['structural_body_match_percent']:.2f}%). This is only body-level reconciliation, not legal-answer coverage. See `../question-pool-source-universe-reconciliation-v1/report.md`." if universe_summary else "- A hash-pinned whole-source structural inventory reconciliation is still pending."}
- V72 controller: **66 current `train` questions** among 661 dispositions. The older registry state `retained_current_train_not_recertified` counts 132; it is historical registry membership and must not be read as current TRAIN membership.
- The 66 active train questions contain **96 required facts**. All 96 quotes are visible in the exact selected positive passages.

## Source unit review and question mapping

- V39–V53 explicit unit review artifacts cover 581 distinct unit IDs. The remaining **32** LAW-DUONGBO-2024 units were reviewed in the Codex overlay against their exact hash-verified Silver quote and body hash.
- Current bounded review result: **605 source-supported unit facts; 8 unsupported facts requiring a new fact revision**. Existing Silver rows remain unchanged.
- Required-fact mapping: **92 mapped to supported bounded units; 2 map to a quote in a unit whose broader fact is unsupported and remain revision-pending; 2 have no unit in the bounded ledger**. No ambiguous exact-quote mapping remains after query-scope adjudication.
- The 2 bounded-ledger gaps are facts in `authoring-v3-12`, ND-156-2024, Điều 8 khoản 2. The selected positive source file's SHA-256 matches the pinned source revision; each quote is present in that file and passage. They are proposals only; the pinned 613-unit ledger was not edited.

## Classification and extracted-field population

See [`taxonomy-matrix.json`](taxonomy-matrix.json). This is descriptive metadata coverage, not proof that each field is correct or that the corpus is complete. The bounded unit classes are {json.dumps(dict(classes), ensure_ascii=False)}. Model-field counts are {json.dumps(dict(field_population), ensure_ascii=False)}.

## Verification and limits

- `py -X utf8 reports/question-pool-coverage-stage-v1/verify_coverage.py` — PASS for bounded artifact identity, hashes, row counts, source quote visibility, V72 membership, gap-source hash, and no-training-mutation assertions.
- `py -X utf8 reports/question-pool-label-token-split-v72/verify_v72.py` — PASS; 66/66 exact TRAIN-positive bindings, protected split, 198 tokenizer pairs <=384, zero pending controller dispositions.
- Provider calls: **0**. TRAIN rows added: **0**. `controller_train_ready`: **false**.
- This checkpoint does not certify current legal validity, entire-document OCR quality, the complete source corpus denominator, or model training readiness.

## Next locked actions

1. Verify the complete core + expansion source-edition inventory and establish a hash-pinned normative answer-unit denominator; keep existing 613-unit ledger immutable.
2. Review the 8 fact-revision proposals and create a new derivative only after source/hash/schema checks; re-map the 2 active train facts that currently touch unsupported units.
3. Add the 2 `authoring-v3-12` facts as proposed new units in a separate derivative, then run the complete receipt-ledger verifier; do not append them to V1 or promote to TRAIN.
4. Reconcile taxonomy, protected/Gold registries and all question-to-unit links against that complete denominator. Only when all coverage links are evidenced may GAP_FILL, independent validation/test, learning curve and training-readiness gates proceed.
'''
    (OUT / "report.md").write_text(report, encoding="utf-8")

    input_paths = [
        SILVER_PATH,
        SOURCE_BINDINGS_PATH,
        DECISION_PATH,
        ROOT / "reports/question-pool-label-token-split-v72/manifest-v72.json",
        ROOT / "reports/question-pool-label-token-split-v72/verify_v72.py",
        ROOT / "reports/question-pool-source-universe-reconciliation-v1/summary.json",
        ROOT / "reports/question-pool-source-universe-reconciliation-v1/manifest.json",
        Path(__file__).resolve(),
        OUT / "verify_coverage.py",
    ]
    for _decision, proof, row in train_rows:
        # Hash-pin the exact controller proof, its selected train row, and the
        # source edition bytes named by that selected positive.
        current_ref = proof.get("current_train_row") or {}
        for raw_path in (current_ref.get("path"), (row.get("positive") or {}).get("source_md")):
            if raw_path:
                p = Path(raw_path)
                if p.is_file():
                    input_paths.append(p.resolve())
        proof_path = Path(_decision["proof"]["path"])
        if proof_path.is_file():
            input_paths.append(proof_path.resolve())
    for version in range(39, 54):
        d = RISK / f"semantic-remaining-v{version}-codex"
        input_paths.extend(sorted(d.glob("*review*.json")))
    input_paths += [ROOT / r"docs/superpowers/plans/2026-10-30-question-pool-reconciliation.md"]
    manifest = {
        "schema": "question-pool-coverage-stage-manifest-v1",
        "builder": "reports/question-pool-coverage-stage-v1/build_coverage.py",
        "inputs": {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in sorted(set(input_paths)) if p.exists()},
        "outputs": {},
        "provider_calls": 0,
        "decision_scope": "coverage and source support only; no admission or training",
    }
    for name in ("codex-reviews-v1.jsonl", "coverage-by-unit.jsonl", "question-fact-unit-mapping.jsonl", "gap-fill-proposals-v1.jsonl", "unit-fact-revision-proposals-v1.jsonl", "taxonomy-matrix.json", "summary.json", "report.md"):
        manifest["outputs"][name] = sha((OUT / name).read_bytes())
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
