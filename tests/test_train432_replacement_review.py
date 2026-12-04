from tools.data.verify_train432_replacement_questions_v2 import digest, sha, validate_receipts


def packet():
    question = {"primary_scope_id": "s", "query": "Câu hỏi có dấu?", "expected_answer": "Hai năm.", "required_facts": ["Tối thiểu 02 năm."], "positive_evidence": [{"quote_sha256": "source-hash"}]}
    receipt = {"scope_id": "s", "query_sha256": sha(question["query"].encode()), "expected_answer_sha256": sha(question["expected_answer"].encode()), "required_facts_sha256": digest(question["required_facts"]), "quote_sha256": "source-hash", "reviewer": "Codex /root/independent-reviewer", "decision": "PASS", "reason": "Read exact source and checked the two-year retention condition."}
    receipt.update(independent_of_author=True, question_record_sha256=digest(question), parent_context_witnesses_sha256=digest([]))
    return question, receipt


def test_independent_pass_is_rejected_after_an_answer_edit():
    question, receipt = packet()
    assert validate_receipts([question], [receipt])["complete"] is True
    question["expected_answer"] = "Ba năm."
    result = validate_receipts([question], [receipt])
    assert result["complete"] is False
    assert "stale_review_expected_answer_sha256:s" in result["errors"]


def test_duplicate_and_same_author_review_do_not_open_gate():
    question, receipt = packet()
    receipt["reviewer"] = "Codex /root"
    result = validate_receipts([question], [receipt, receipt])
    assert result["complete"] is False
    assert "reviewer_not_independent_or_reason_missing:s" in result["errors"]
    assert "unknown_or_duplicate_review_scope:s" in result["errors"]
