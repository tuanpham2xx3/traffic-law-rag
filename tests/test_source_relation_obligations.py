"""Source-bound relation provenance tests; these do not establish semantic truth."""
import copy
import hashlib

import pytest

from traffic_rag.runtime.source_relation_obligations import (
    augment_support_pack, citation_obligation_report, relation_catalogue,
    relation_review_prompt, validate_relation_review,
)


def chunk(path, text, sequence="0001", doc="TT-65-2024-BCA"):
    return {"chunk_id": f"{doc}::{path}::{sequence}", "doc_id": doc,
            "official_symbol": "65/2024/TT-BCA", "text": text,
            "content_hash": "original"}


def fixture():
    bridge = chunk("dieu_6::khoan_5", "Người lái xe phải kiểm tra theo khoản 3 Điều này.")
    target = chunk("dieu_6::khoan_3", "Bài kiểm tra gồm 25 câu hỏi.")
    unrelated = chunk("dieu_6::khoan_4", "Bài kiểm tra mô phỏng gồm 10 tình huống.")
    chunks = [bridge, target, unrelated]
    plan = {"aspects": [{"id": "a1", "role": "người lái xe",
                         "source_span": "Người lái xe kiểm tra gì?",
                         "query": "Người lái xe phải kiểm tra gì?"}]}
    catalogue = relation_catalogue(chunks, [target["chunk_id"]])
    relation = next(r for r in catalogue["relations"] if r["source_id"] == bridge["chunk_id"])
    payload = {"aspects": [{"aspect_id": "a1", "relations": [{
        "relation_id": relation["relation_id"], "target_ids": [target["chunk_id"]],
        "bridge_quote": bridge["text"], "reason": "Liên kết nghĩa vụ với bài kiểm tra."}]}]}
    pack = {"aspects": [{"aspect_id": "a1", "role": "người lái xe",
                        "requested_query": plan["aspects"][0]["query"], "status": "supported",
                        "extractive_supports": [{"chunk_id": target["chunk_id"],
                            "quote": target["text"], "source_context": target["text"]}]}],
            "semantic_vote_advisory": True}
    return chunks, plan, catalogue, payload, pack


def test_catalogue_discovers_incoming_bridge_with_exact_provenance():
    chunks, _, catalogue, _, _ = fixture()
    relation = catalogue["relations"][0]
    assert relation["source_id"] == chunks[0]["chunk_id"]
    assert relation["target_ids"] == [chunks[1]["chunk_id"]]
    assert relation["source_span"] == "khoản 3 Điều này"
    assert relation["source_quote"] == chunks[0]["text"]
    assert relation["source_body_sha256"] == "sha256:" + hashlib.sha256(chunks[0]["text"].encode()).hexdigest()
    assert catalogue == relation_catalogue(chunks, [chunks[1]["chunk_id"]])


def test_valid_review_augments_only_bridge_and_adds_mandatory_citations():
    chunks, plan, catalogue, payload, pack = fixture()
    before = copy.deepcopy((chunks, plan, catalogue, payload, pack))
    checked = validate_relation_review(payload, plan, chunks, catalogue)
    assert checked["semantic_vote_advisory"] is True
    augmented = augment_support_pack(pack, checked, chunks, catalogue)
    supports = augmented["aspects"][0]["extractive_supports"]
    assert {s["chunk_id"] for s in supports} == {chunks[0]["chunk_id"], chunks[1]["chunk_id"]}
    bridge = next(s for s in supports if s["chunk_id"] == chunks[0]["chunk_id"])
    assert bridge["quote"] == chunks[0]["text"]
    assert bridge["source_context"] == chunks[0]["text"]
    obligation = augmented["citation_obligations"][0]
    assert obligation["aspect_id"] == "a1"
    assert obligation["source_id"] == chunks[0]["chunk_id"]
    assert obligation["target_ids"] == [chunks[1]["chunk_id"]]
    assert citation_obligation_report(augmented, [chunks[0]["chunk_id"], chunks[1]["chunk_id"]])["complete"] is True
    report = citation_obligation_report(augmented, [chunks[1]["chunk_id"]])
    assert report["complete"] is False
    assert report["missing_ids"] == [chunks[0]["chunk_id"]]
    assert (chunks, plan, catalogue, payload, pack) == before


def test_empty_relation_selection_makes_no_unnecessary_support_addition():
    chunks, plan, catalogue, _, pack = fixture()
    payload = {"aspects": [{"aspect_id": "a1", "relations": []}]}
    checked = validate_relation_review(payload, plan, chunks, catalogue)
    augmented = augment_support_pack(pack, checked, chunks, catalogue)
    assert augmented["aspects"] == pack["aspects"]
    assert augmented.get("citation_obligations", []) == []
    assert citation_obligation_report(augmented, [])["complete"] is True


@pytest.mark.parametrize("field,value", [
    ("relation_id", "fabricated"), ("relation_id", []),
    ("target_ids", []), ("target_ids", ["UNKNOWN"]),
    ("bridge_quote", "Người lái xe không phải kiểm tra theo khoản 3 Điều này."),
    ("bridge_quote", "Người lái xe phải kiểm tra"),
    ("bridge_quote", ""), ("bridge_quote", []),
    ("reason", ""), ("reason", "x" * 601), ("reason", []),
])
def test_rejects_fabrication_and_malformed_relation_selection(field, value):
    chunks, plan, catalogue, payload, _ = fixture()
    payload["aspects"][0]["relations"][0][field] = value
    with pytest.raises(ValueError):
        validate_relation_review(payload, plan, chunks, catalogue)


def test_rejects_real_but_unconnected_target_and_duplicate_target():
    chunks, plan, catalogue, payload, _ = fixture()
    payload["aspects"][0]["relations"][0]["target_ids"] = [chunks[2]["chunk_id"]]
    with pytest.raises(ValueError):
        validate_relation_review(payload, plan, chunks, catalogue)
    payload["aspects"][0]["relations"][0]["target_ids"] = [chunks[1]["chunk_id"]] * 2
    with pytest.raises(ValueError):
        validate_relation_review(payload, plan, chunks, catalogue)


@pytest.mark.parametrize("mutation", ["unknown_aspect", "missing_aspect", "duplicate_aspect", "duplicate_relation", "aspect_budget"])
def test_aspects_and_relation_selection_budgets_fail_closed(mutation):
    chunks, plan, catalogue, payload, _ = fixture()
    if mutation == "unknown_aspect":
        payload["aspects"][0]["aspect_id"] = "a404"
    elif mutation == "missing_aspect":
        payload["aspects"] = []
    elif mutation == "duplicate_aspect":
        payload["aspects"] *= 2
    elif mutation == "duplicate_relation":
        payload["aspects"][0]["relations"] *= 2
    else:
        payload["aspects"][0]["relations"] *= 3
    with pytest.raises(ValueError):
        validate_relation_review(payload, plan, chunks, catalogue)


@pytest.mark.parametrize("field,value", [
    ("source_quote", "rewritten text"), ("source_body_sha256", "sha256:fake"),
    ("target_ids", ["UNKNOWN"]), ("source_span", "invented reference"),
    ("source_id", "UNKNOWN"), ("relation_id", "forged-id"),
])
def test_catalogue_tampering_is_rejected_even_when_review_matches(field, value):
    chunks, plan, catalogue, payload, _ = fixture()
    catalogue["relations"][0][field] = value
    if field == "relation_id":
        payload["aspects"][0]["relations"][0]["relation_id"] = value
    with pytest.raises(ValueError):
        validate_relation_review(payload, plan, chunks, catalogue)


def test_source_drift_rejected_against_previous_catalogue():
    chunks, plan, catalogue, payload, _ = fixture()
    chunks[0]["text"] += " Nội dung khác."
    with pytest.raises(ValueError):
        validate_relation_review(payload, plan, chunks, catalogue)


def test_external_reference_is_unresolved_and_cannot_be_selected():
    source = chunk("dieu_6::khoan_5", "Theo khoản 3 Điều 6 Nghị định 99/2024/NĐ-CP.")
    target = chunk("dieu_6::khoan_3", "Bài kiểm tra.")
    catalogue = relation_catalogue([source, target], [source["chunk_id"]])
    assert catalogue["relations"] == []
    assert catalogue["unresolved"]


def test_augmentation_rejects_target_not_already_supporting_that_aspect():
    chunks, plan, catalogue, payload, pack = fixture()
    checked = validate_relation_review(payload, plan, chunks, catalogue)
    pack["aspects"][0]["extractive_supports"][0]["chunk_id"] = chunks[2]["chunk_id"]
    with pytest.raises(ValueError):
        augment_support_pack(pack, checked, chunks, catalogue)


def test_existing_bridge_is_not_duplicated():
    chunks, plan, catalogue, payload, pack = fixture()
    pack["aspects"][0]["extractive_supports"].append({"chunk_id": chunks[0]["chunk_id"],
        "quote": chunks[0]["text"], "source_context": chunks[0]["text"]})
    checked = validate_relation_review(payload, plan, chunks, catalogue)
    augmented = augment_support_pack(pack, checked, chunks, catalogue)
    assert len(augmented["aspects"][0]["extractive_supports"]) == 2


def test_prompt_exposes_bounded_source_only_selection_and_no_automatic_semantic_pass():
    chunks, plan, catalogue, _, _ = fixture()
    prompt = relation_review_prompt("Người lái xe kiểm tra gì?", plan, chunks, catalogue)
    assert isinstance(prompt, str)
    assert catalogue["relations"][0]["relation_id"] in prompt
    assert "bridge_quote" in prompt and "target_ids" in prompt and "aspect_id" in prompt
    assert chunks[0]["text"] in prompt
    assert "Gold" not in prompt


def test_missing_selected_target_is_mandatory_even_if_bridge_is_cited():
    chunks, plan, catalogue, payload, pack = fixture()
    augmented = augment_support_pack(pack, validate_relation_review(payload, plan, chunks, catalogue), chunks, catalogue)
    result = citation_obligation_report(augmented, [chunks[0]["chunk_id"], "unrelated"])
    assert result["complete"] is False
    assert result["missing_ids"] == [chunks[1]["chunk_id"]]


def test_total_relation_budget_across_distinct_aspects():
    chunks, _, _, _, _ = fixture()
    chunks.append(chunk("dieu_6::khoan_7", "Người lái xe thực hiện khoản 3 Điều này."))
    catalogue = relation_catalogue(chunks, [chunks[1]["chunk_id"]])
    assert len(catalogue["relations"]) == 2
    plan = {"aspects": [{"id": f"a{i}"} for i in range(1, 4)]}
    selections = [{"relation_id": r["relation_id"], "target_ids": r["target_ids"],
                   "bridge_quote": r["source_quote"], "reason": "Required relationship"}
                  for r in catalogue["relations"]]
    payload = {"aspects": [{"aspect_id": f"a{i}", "relations": copy.deepcopy(selections)}
                           for i in range(1, 4)]}
    with pytest.raises(ValueError):
        validate_relation_review(payload, plan, chunks, catalogue)


def test_addition_cannot_exceed_four_supports_or_mutate_input():
    chunks, plan, catalogue, payload, pack = fixture()
    for index in range(3):
        extra = chunk(f"dieu_7::khoan_{index + 1}", f"Additional source {index}.")
        chunks.append(extra)
        pack["aspects"][0]["extractive_supports"].append({"chunk_id": extra["chunk_id"],
            "quote": extra["text"], "source_context": extra["text"]})
    catalogue = relation_catalogue(chunks, [chunks[1]["chunk_id"]])
    checked = validate_relation_review(payload, plan, chunks, catalogue)
    before = copy.deepcopy(pack)
    with pytest.raises(ValueError):
        augment_support_pack(pack, checked, chunks, catalogue)
    assert pack == before


def test_forged_checked_object_is_revalidated_before_augmentation():
    chunks, plan, catalogue, payload, pack = fixture()
    checked = validate_relation_review(payload, plan, chunks, catalogue)
    checked["aspects"][0]["relations"][0]["bridge_quote"] = "Invented legal obligation."
    with pytest.raises(ValueError):
        augment_support_pack(pack, checked, chunks, catalogue)


def test_reference_locator_appearing_elsewhere_does_not_validate_wrong_occurrence():
    source = chunk("dieu_6::khoan_5", 'Ghi chú “khoản 3 Điều này”. Người lái xe theo khoản 3 Điều này.')
    target = chunk("dieu_6::khoan_3", "Bài kiểm tra.")
    chunks = [source, target]
    catalogue = relation_catalogue(chunks, [source["chunk_id"]])
    relation = catalogue["relations"][0]
    payload = {"aspects": [{"aspect_id": "a1", "relations": [{
        "relation_id": relation["relation_id"], "target_ids": [target["chunk_id"]],
        "bridge_quote": 'Ghi chú “khoản 3 Điều này”', "reason": "Required"}]}]}
    with pytest.raises(ValueError):
        validate_relation_review(payload, {"aspects": [{"id": "a1"}]}, chunks, catalogue)


def test_selected_collection_targets_must_all_be_current_aspect_supports():
    source = chunk("dieu_6::khoan_5", "Người lái xe theo khoản 3 Điều này.")
    target_a = chunk("dieu_6::khoan_3::diem_a", "Kiểm tra lý thuyết.")
    target_b = chunk("dieu_6::khoan_3::diem_b", "Kiểm tra mô phỏng.")
    chunks = [source, target_a, target_b]
    catalogue = relation_catalogue(chunks, [target_a["chunk_id"]])
    relation = catalogue["relations"][0]
    payload = {"aspects": [{"aspect_id": "a1", "relations": [{
        "relation_id": relation["relation_id"], "target_ids": relation["target_ids"],
        "bridge_quote": source["text"], "reason": "Required"}]}]}
    checked = validate_relation_review(payload, {"aspects": [{"id": "a1"}]}, chunks, catalogue)
    pack = {"aspects": [{"aspect_id": "a1", "extractive_supports": [{
        "chunk_id": target_a["chunk_id"], "quote": target_a["text"],
        "source_context": target_a["text"]}]}]}
    with pytest.raises(ValueError):
        augment_support_pack(pack, checked, chunks, catalogue)


def test_unhashable_aspect_id_rejected_with_controlled_contract_error():
    chunks, plan, catalogue, payload, _ = fixture()
    payload["aspects"][0]["aspect_id"] = ["a1"]
    with pytest.raises(ValueError):
        validate_relation_review(payload, plan, chunks, catalogue)


@pytest.mark.parametrize("field,value", [
    ("source_context", "Invented legal body."),
    ("quote", "Bài kiểm tra gồm 99 câu hỏi."),
    ("source_context", "Bài kiểm tra gồm 25 câu hỏi. Invented tail."),
])
def test_base_support_provenance_tampering_rejected_before_relation_addition(field, value):
    chunks, plan, catalogue, payload, pack = fixture()
    checked = validate_relation_review(payload, plan, chunks, catalogue)
    pack["aspects"][0]["extractive_supports"][0][field] = value
    with pytest.raises(ValueError):
        augment_support_pack(pack, checked, chunks, catalogue)


def test_normalized_whitespace_quote_is_allowed_only_with_raw_canonical_context():
    chunks, plan, _, _, pack = fixture()
    chunks[1]["text"] = "Bài kiểm tra gồm 25\n câu hỏi."
    pack["aspects"][0]["extractive_supports"][0]["source_context"] = chunks[1]["text"]
    catalogue = relation_catalogue(chunks, [chunks[1]["chunk_id"]])
    payload = {"aspects": [{"aspect_id": "a1", "relations": []}]}
    checked = validate_relation_review(payload, plan, chunks, catalogue)
    assert augment_support_pack(pack, checked, chunks, catalogue)["aspects"] == pack["aspects"]
