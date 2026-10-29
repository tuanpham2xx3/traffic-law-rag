import hashlib
import json

from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace

from tools.data.amendment_train_labels import (
    audit_label_rows,
    audit_pair_rows,
    audit_relation_rejudge_lineage,
    extract_article,
    build_label_stage_from_composition,
)


def fact_hash(facts):
    raw = json.dumps(facts, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def tokenizer():
    vocab = {"[UNK]": 0, "[SEP]": 1}
    words = ["query", "law", "fact", "quote", "other", "negative", "padding"]
    vocab.update({word: i + 2 for i, word in enumerate(words)})
    value = Tokenizer(WordLevel(vocab=vocab, unk_token="[UNK]"))
    value.pre_tokenizer = Whitespace()
    return value


def valid_label_row(query_id="q1"):
    facts = [{"fact": "law fact", "quote": "fact quote"}]
    revision = fact_hash(facts)
    return {
        "query_id": query_id,
        "query": "query law",
        "required_facts": facts,
        "fact_revision_sha256": revision,
        "prior_verdict_invalidated": True,
        "verdict": "pass",
        "reviewer": "Codex",
        "review_provenance": "source-bound packet",
        "candidates": [
            {"chunk_id": "p1", "label": "positive", "passage": "law fact quote",
             "supported_fact_indexes": [0], "fact_revision_sha256": revision,
             "verified": True},
            {"chunk_id": "n1", "label": "negative", "passage": "other negative",
             "supported_fact_indexes": [], "fact_revision_sha256": revision,
             "verified": True, "reason": "supports zero required facts"},
            {"chunk_id": "n2", "label": "negative", "passage": "negative padding",
             "supported_fact_indexes": [], "fact_revision_sha256": revision,
             "verified": True, "reason": "supports zero required facts"},
        ],
    }


def test_all_affected_ids_rejudged_on_current_fact_revision():
    rows = [valid_label_row(x) for x in ("a", "b", "c")]
    result = audit_label_rows(rows, affected_ids={"a", "b", "c"})
    assert result["gate"] == "PASS_LABEL_REJUDGE"
    assert result["rejudged_ids"] == ["a", "b", "c"]


def test_missing_affected_id_and_stale_fact_revision_fail_closed():
    rows = [valid_label_row("a"), valid_label_row("b")]
    rows[1]["candidates"][0]["fact_revision_sha256"] = "0" * 64
    result = audit_label_rows(rows, affected_ids={"a", "b", "c"})
    assert result["gate"] == "STOP_NOT_MET_LABEL_REJUDGE"
    assert result["missing_affected_ids"] == ["c"]
    assert result["fact_revision_mismatches"] == 1


def test_partial_and_unlabeled_are_not_coerced_to_negative():
    row = valid_label_row()
    row["candidates"].append({"chunk_id": "x", "label": "partial", "passage": "fact only",
        "supported_fact_indexes": [0], "fact_revision_sha256": row["fact_revision_sha256"], "verified": True})
    row["candidates"].append({"chunk_id": "u", "label": "unlabeled", "passage": "uncertain",
        "supported_fact_indexes": [], "fact_revision_sha256": row["fact_revision_sha256"], "verified": False})
    result = audit_label_rows([row], affected_ids={"q1"})
    assert result["gate"] == "PASS_LABEL_REJUDGE"
    assert result["partial_count"] == 1
    assert result["unlabeled_count"] == 1


def test_negative_must_support_zero_facts_and_have_reason():
    row = valid_label_row()
    row["candidates"][1]["supported_fact_indexes"] = [0]
    row["candidates"][1].pop("reason")
    result = audit_label_rows([row], affected_ids={"q1"})
    assert result["gate"] == "STOP_NOT_MET_LABEL_REJUDGE"
    assert result["invalid_negatives"] == 1


def test_two_negative_chunk_ids_with_same_content_are_not_distinct():
    row = valid_label_row()
    row["candidates"][2]["passage"] = "OTHER   negative"
    result = audit_label_rows([row], affected_ids={"q1"})
    assert result["gate"] == "STOP_NOT_MET_LABEL_REJUDGE"
    assert result["queries_with_lt2_verified_negatives"] == ["q1"]


def test_answer_null_does_not_invalidate_reranker_row():
    row = valid_label_row()
    row["answer"] = None
    assert audit_label_rows([row], affected_ids={"q1"})["gate"] == "PASS_LABEL_REJUDGE"


def test_pair384_requires_exact_quote_visible_in_runtime_pair():
    tok = tokenizer()
    row = valid_label_row()
    result = audit_pair_rows([row], tok, tokenizer_sha256="a" * 64, expected_tokenizer_sha256="a" * 64, max_length=384)
    assert result["gate"] == "PASS_PAIR384_VISIBILITY"
    assert result["missing_fact_quotes"] == 0


def test_pair384_rejects_quote_after_truncation():
    tok = tokenizer()
    row = valid_label_row()
    row["candidates"][0]["passage"] = " ".join(["padding"] * 390 + ["fact", "quote"])
    result = audit_pair_rows([row], tok, tokenizer_sha256="a" * 64, expected_tokenizer_sha256="a" * 64, max_length=384)
    assert result["gate"] == "STOP_NOT_MET_PAIR384_VISIBILITY"
    assert result["truncated_positive_quotes"] == 1


def test_pair384_rejects_wrong_tokenizer_hash_or_pair_contract():
    row = valid_label_row()
    result = audit_pair_rows([row], tokenizer(), tokenizer_sha256="a" * 64,
        expected_tokenizer_sha256="b" * 64, max_length=256, pair_mode="single")
    assert result["gate"] == "STOP_NOT_MET_PAIR384_VISIBILITY"
    assert "tokenizer_hash_mismatch" in result["contract_issues"]
    assert "max_length_must_be_384" in result["contract_issues"]
    assert "pair_mode_must_be_query_passage" in result["contract_issues"]


def test_relation_revision_is_not_mislabeled_as_frozen_reranker_contamination():
    ids = {"e1", "e2", "e3"}
    old = "Điều 12. old target quote"
    old_hash = hashlib.sha256(old.encode("utf-8")).hexdigest()
    registry = {"edges": [{"edge_id": edge_id, "target_provisions": [f"Điều12/khoản{i}"],
        "split": "quarantine", "admitted": False,
        "target_verification": {"target_quote": old, "target_quote_sha256": old_hash,
                                "target_canonical_verified": False}}
        for i, edge_id in enumerate(sorted(ids), 10)]}
    result = audit_relation_rejudge_lineage(registry, [{"id": "q", "doc_id": "OTHER"}],
        affected_ids=ids, revised_article_text="Điều 12. revised", revision_sha256="a" * 64)
    assert result["gate"] == "STOP_NOT_MET_RELATION_TARGET_COMPOSITION"
    assert result["relations_found"] == 3
    assert result["frozen_dataset_directly_affected"] is False
    assert all(item["prior_verdict_invalidated"] for item in result["dispositions"])


def test_extract_article_has_exact_single_boundary():
    text = "Điều 11. prior\nĐiều 12. wanted\nbody\nĐiều 13. next"
    assert extract_article(text, 12) == "Điều 12. wanted\nbody"


def test_label_stage_adapter_requires_passed_composition_and_all_three_ids():
    ids = ["a", "b", "c"]
    composition = {"gate": "PASS_AFFECTED_RELATION_REJUDGE", "passed": True,
        "relations_rejudged": 3, "train_admitted": 0,
        "relations": [{"edge_id": value, "target_canonical_verified": True,
                       "prior_verdict_invalidated": True, "admitted": False}
                      for value in ids]}
    lineage = {"frozen_reranker_rows_scanned": 299, "frozen_reranker_hits": [],
               "frozen_dataset_directly_affected": False}
    stage = build_label_stage_from_composition(composition, lineage,
        expected_ids=set(ids), input_bindings={"composition": "a" * 64, "lineage": "b" * 64})
    assert stage["gate"] == "PASS_LABEL_REJUDGE"
    assert stage["required_affected_ids"] == ids
    assert stage["rejudged_ids"] == ids
    assert stage["stale_verdicts"] == 0
    assert stage["fact_revision_mismatches"] == 0
    assert stage["unlabeled_as_negative"] == 0
    assert stage["train_admitted"] == 0


def test_label_stage_adapter_fails_closed_on_nonpass_composition():
    composition = {"gate": "STOP_NOT_MET_RELATION_TARGET_COMPOSITION", "passed": False,
                   "relations_rejudged": 0, "relations": [], "train_admitted": 0}
    stage = build_label_stage_from_composition(composition,
        {"frozen_reranker_rows_scanned": 299, "frozen_reranker_hits": []},
        expected_ids={"a", "b", "c"}, input_bindings={"composition": "a" * 64})
    assert stage["gate"] == "STOP_NOT_MET_LABEL_REJUDGE"
    assert "composition_gate_not_passed" in stage["issues"]
