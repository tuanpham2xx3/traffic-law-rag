import copy
import hashlib
import json

import pytest

from tools.data.question_pilot50_hardneg import apply_source_overlays, digest, validate_review


def fixture():
    candidates = {
        "car_speed": {"chunk_id": "car_speed", "passage": "Car speed penalties concern an excess of 10 km/h."},
        "bike_drink": {"chunk_id": "bike_drink", "passage": "Motorbike alcohol penalties apply to the motorbike driver."},
    }
    packet = {"question_id": "q1", "packet_sha256": "packet", "parent_question_sha256": "parent",
        "fact_revision_sha256": "current-facts", "required_facts": [{"text": "The queried car alcohol fine."}],
        "candidates": list(candidates.values())}
    rows = []
    for cid, c in candidates.items():
        rows.append({"chunk_id": cid, "passage_sha256": hashlib.sha256(c["passage"].encode()).hexdigest(),
            "label": "negative", "supported_fact_indices": [], "supported_quotes": [],
            "uncertain": False, "needs_external_context": False, "near_topic": True,
            "reason": "This passage supplies no fine for the queried car alcohol violation.",
            "hardness_reason": "A competing vehicle or offense condition changes the applicable penalty rule.",
            "confusable_dimension": "vehicle_or_offense"})
    review = {**{k: packet[k] for k in ("question_id", "packet_sha256", "parent_question_sha256", "fact_revision_sha256")},
        "reviewer": "Codex /root/test_reviewer", "provider_calls": 0, "candidate_reviews": rows,
        "selected_negative_ids": list(candidates)}
    return packet, review, candidates


def test_current_review_accepts_two_distinct_bound_zero_support_passages():
    packet, review, candidates = fixture()
    assert set(validate_review(packet, review, candidates)) == set(candidates)


@pytest.mark.parametrize("change,error", [
    (lambda p, r, c: r.update(fact_revision_sha256="stale"), "review_binding_mismatch"),
    (lambda p, r, c: r["candidate_reviews"][0].update(passage_sha256="wrong"), "review_passage_hash_mismatch"),
    (lambda p, r, c: r["candidate_reviews"][0].update(supported_fact_indices=[True]), "invalid_support_indices"),
    (lambda p, r, c: r["candidate_reviews"][0].update(uncertain=True), "negative_must_have_zero"),
    (lambda p, r, c: r["candidate_reviews"][0].update(needs_external_context=True), "negative_must_have_zero"),
    (lambda p, r, c: r["candidate_reviews"][0].update(near_topic=False), "selected_hard_negative"),
    (lambda p, r, c: r.update(provider_calls=False), "review_provenance_invalid"),
    (lambda p, r, c: r.update(candidate_reviews=r["candidate_reviews"][:1]), "review_candidate_set_incomplete"),
])
def test_review_rejects_stale_or_unsafe_receipts(change, error):
    packet, review, candidates = fixture()
    change(packet, review, candidates)
    with pytest.raises(ValueError, match=error):
        validate_review(packet, review, candidates)


def test_partial_support_is_preserved_and_cannot_be_selected_as_negative():
    packet, review, candidates = fixture()
    row = review["candidate_reviews"][0]
    row.update(label="partial", supported_fact_indices=[0],
        supported_quotes=[{"fact_index": 0, "quote": "Car speed penalties"}])
    with pytest.raises(ValueError, match="selected_hard_negative"):
        validate_review(packet, review, candidates)


def test_unseen_support_quote_cannot_certify_partial_or_positive():
    packet, review, candidates = fixture()
    review["candidate_reviews"][0].update(label="partial", supported_fact_indices=[0],
        supported_quotes=[{"fact_index": 0, "quote": "invisible answer"}])
    with pytest.raises(ValueError, match="support_quote_not_visible"):
        validate_review(packet, review, candidates)


def context_fixture(tmp_path, monkeypatch):
    import tools.data.question_pilot50_hardneg as module
    parent = tmp_path / "parent"
    parent.mkdir()
    (parent / "source-pool.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(module, "PARENT", parent)
    output = tmp_path / "revision"
    output.mkdir()
    prefix, body = "1. Exchange requirements", "b) Holder of a damaged driving licence;"
    h21, h22 = "\u0110i\u1ec1u 21. Exchange", "\u0110i\u1ec1u 22. Other"
    raw = "<!-- tc_page: 15 method: pdf -->\n" + h21 + "\n" + prefix + "\na) Other holders;\n" + body + "\n2. Dossier\n" + h22 + "\n"
    source = tmp_path / "source.md"
    source.write_text(raw, encoding="utf-8", newline="\n")
    passage = prefix + "\n\n" + body
    binding = {"chunk_id": "c", "parent_passage_sha256": hashlib.sha256(passage.encode()).hexdigest(),
        "context_prefix": prefix, "body": body, "source_mdpath": str(source), "source_mdhash": digest(source),
        "article_number": 21, "paragraph_number": 1,
        "character_offsets": {"article_start": raw.index(h21), "article_end": raw.index(h22),
            "prefix_start": raw.index(prefix), "body_start": raw.index(body)}}
    overlay = {"parent_pool_sha256": digest(parent / "source-pool.json"), "bindings": [binding]}
    pool = {"candidate_units": [{"chunk_id": "c", "passage": passage, "page_start": 15,
        "selected37_markdown_sha256": digest(source), "selected37_exact_text_match": False}]}
    (output / "source-overlays.json").write_text(json.dumps(overlay), encoding="utf-8")
    return pool, output, overlay


def test_context_revision_preserves_parent_and_verifies_noncontiguous_header_child(tmp_path, monkeypatch):
    pool, output, overlay = context_fixture(tmp_path, monkeypatch)
    before = copy.deepcopy(pool)
    derived = apply_source_overlays(pool, output)["candidate_units"][0]
    assert pool == before
    assert derived["passage"] == overlay["bindings"][0]["body"]
    assert derived["runtime_passage_proposed"] == pool["candidate_units"][0]["passage"]
    assert derived["selected37_exact_text_match"] is True


@pytest.mark.parametrize("mutate,error", [
    (lambda p, o: o["bindings"][0].update(parent_passage_sha256="wrong"), "parent_passage_mismatch"),
    (lambda p, o: o["bindings"][0]["character_offsets"].update(body_start=0), "offset_witness_failed"),
    (lambda p, o: p["candidate_units"][0].update(page_start=14), "page_identity_failed"),
    (lambda p, o: o["bindings"][0].update(article_number=22), "context_not_same_article_order"),
])
def test_context_binding_rejects_wrong_parent_span_page_or_article(tmp_path, monkeypatch, mutate, error):
    pool, output, overlay = context_fixture(tmp_path, monkeypatch)
    mutate(pool, overlay)
    (output / "source-overlays.json").write_text(json.dumps(overlay), encoding="utf-8")
    with pytest.raises(ValueError, match=error):
        apply_source_overlays(pool, output)
