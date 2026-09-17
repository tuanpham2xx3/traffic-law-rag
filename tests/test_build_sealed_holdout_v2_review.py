import json

from scripts.build_sealed_holdout_v2_review import build_review_queue, render_review_html, validate_decisions


def test_queue_unions_flagged_and_deterministic_sample():
    merged = {str(i): {"needs_human_review": i == 2} for i in range(20)}
    queue = build_review_queue(merged)
    assert "2" in queue and len(queue) >= 4
    assert queue == build_review_queue(dict(reversed(list(merged.items()))))


def test_html_has_evidence_and_decision_export():
    html = render_review_html([{"id": "x", "question": "<question>", "expected_answer": "answer", "required_facts": [{"text": "fact"}], "expected_citations": ["c"]}], {"c": {"text": "evidence", "doc_id": "D", "page_start": 2}}, {"x": {"pass_1_verdict": "pass", "pass_2_verdict": "risk"}}, ["x"], {"D": "law.pdf"})
    assert "&lt;question&gt;" in html and "evidence" in html and "law.pdf#page=2" in html
    assert all(word in html for word in ("approve", "edit", "reject", "case_id", "JSON"))


def test_decisions_require_content_and_revalidation():
    assert validate_decisions([{"case_id": "x", "verdict": "approve", "note": "Checked"}], ["x"]) == []
    assert validate_decisions([{"case_id": "x", "verdict": "edit", "note": "fixed", "corrected_fields": {"expected_answer": "new"}}], ["x"])
    assert validate_decisions([{"case_id": "x", "verdict": "reject", "note": ""}], ["x"])
    assert not validate_decisions([{"case_id": "x", "verdict": "edit", "note": "fixed", "corrected_fields": {"expected_answer": "new"}, "revalidated": {"contamination": True, "structural": True}}], ["x"])
