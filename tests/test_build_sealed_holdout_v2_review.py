import json
import re

from scripts.build_sealed_holdout_v2_review import build_review_queue, render_review_html, validate_decisions
from scripts.build_sealed_holdout_v2_review import resolve_pdf_paths, load_review_inputs
import pytest
from pathlib import Path
from scripts.build_sealed_holdout_v2_review import main


def test_queue_unions_flagged_and_deterministic_sample():
    merged = {str(i): {"needs_human_review": i == 2, "pass_1_verdict": "pass", "pass_2_verdict": "risk" if i == 2 else "pass"} for i in range(20)}
    queue = build_review_queue(merged)
    assert "2" in queue and len(queue) >= 4
    assert len(queue) == len(set(queue))
    assert queue == build_review_queue(dict(reversed(list(merged.items()))))


def test_queue_samples_twelve_of_forty_one_both_pass_for_sixty_total():
    merged = {
        f"c{i}": {
            "needs_human_review": i >= 41,
            "pass_1_verdict": "pass",
            "pass_2_verdict": "risk" if i >= 41 else "pass",
        }
        for i in range(60)
    }
    queue = set(build_review_queue(merged))
    flagged = {f"c{i}" for i in range(41, 60)}
    sample = queue - flagged
    assert flagged <= queue
    assert len(sample) == 12
    assert sample <= {f"c{i}" for i in range(41)}


def test_queue_fails_when_both_pass_pool_cannot_supply_total_based_sample():
    merged = {
        f"c{i}": {
            "needs_human_review": i >= 11,
            "pass_1_verdict": "pass",
            "pass_2_verdict": "risk" if i >= 11 else "pass",
        }
        for i in range(60)
    }
    with pytest.raises(ValueError, match="both-pass pool"):
        build_review_queue(merged)


def test_html_has_evidence_and_decision_export():
    html = render_review_html([{"id": "x", "question": "<question>", "expected_answer": "answer", "required_facts": [{"text": "fact"}], "expected_citations": ["c"]}], {"c": {"text": "evidence", "doc_id": "D", "page_start": 2}}, {"x": {"pass_1_verdict": "pass", "pass_2_verdict": "risk"}}, ["x"], {"D": "law.pdf"})
    assert "&lt;question&gt;" in html and "evidence" in html and "law.pdf#page=2" in html
    assert all(word in html for word in ("approve", "edit", "reject", "case_id", "JSON"))


def test_html_renders_all_cases_and_labels_required_review_sources():
    cases = [
        {"id": f"c{i}", "question": f"q{i}", "expected_answer": "a", "expected_citations": [f"e{i}"]}
        for i in range(60)
    ]
    chunks = {
        f"e{i}": {"text": "ocr", "doc_id": "D", "page_start": 1}
        for i in range(60)
    }
    merged = {
        f"c{i}": {
            "needs_human_review": i < 19,
            "pass_1_verdict": "risk" if i < 19 else "pass",
            "pass_1_reasons": ["reason"],
            "pass_2_verdict": "pass",
            "pass_2_reasons": [],
        }
        for i in range(60)
    }
    queue = [f"c{i}" for i in range(31)]
    page = render_review_html(cases, chunks, merged, queue, {"D": "file:///D.pdf"})
    assert page.count('<article class="case') == 60
    assert page.count('data-review-kind="flagged"') == 19
    assert page.count('data-review-kind="sample"') == 12
    assert page.count('data-required="true"') == 31
    assert page.count("Audit-flagged · required") == 19
    assert page.count("Deterministic sample · required") == 12


def test_html_has_gold_style_filters_progress_persistence_and_safe_export():
    case = {"id": "x", "question": "q", "expected_answer": "a", "expected_citations": ["c"]}
    page = render_review_html(
        [case], {"c": {"text": "ocr", "doc_id": "D", "page_start": 2}},
        {"x": {"needs_human_review": True, "pass_1_verdict": "risk", "pass_1_reasons": ["r1"],
               "pass_2_verdict": "fail", "pass_2_reasons": ["r2"]}}, ["x"], {"D": "file:///D.pdf"},
    )
    assert 'class="top"' in page and 'id="count"' in page
    assert all(f'value="{name}"' in page for name in ("all", "pending", "flagged", "sample", "risk", "reject"))
    assert "localStorage" in page and "sealed-holdout-v2-review:" in page
    assert "requiredIds" in page and "Required reviews are incomplete" in page
    assert 'class="corrected"' in page and 'value="risk"' in page
    assert 'target="_blank" rel="noopener noreferrer"' in page
    assert "Pass 1" in page and "r1" in page and "Pass 2" in page and "r2" in page


def test_storage_namespace_is_candidate_specific_and_ignores_old_generic_key():
    chunks = {"c": {"text": "ocr", "doc_id": "D", "page_start": 1}}
    audit = {"x": {"needs_human_review": True, "pass_1_verdict": "risk", "pass_2_verdict": "pass"}}
    first = render_review_html(
        [{"id": "x", "question": "first", "expected_citations": ["c"]}], chunks, audit, ["x"], {"D": "D.pdf"}
    )
    second = render_review_html(
        [{"id": "x", "question": "changed", "expected_citations": ["c"]}], chunks, audit, ["x"], {"D": "D.pdf"}
    )
    key1 = re.search(r"storagePrefix='([^']+)'", first).group(1)
    key2 = re.search(r"storagePrefix='([^']+)'", second).group(1)
    assert key1 != key2
    assert key1.startswith("sealed-holdout-v2-review:")
    assert "storagePrefix+el.dataset.id" in first
    assert "localStorage.getItem('sealed-holdout-v2-review:'+el.dataset.id)" not in first


def test_progress_and_export_share_full_decision_validity_predicate():
    case = {"id": "x", "question": "q", "expected_citations": ["c"]}
    page = render_review_html(
        [case], {"c": {"text": "ocr", "doc_id": "D", "page_start": 1}},
        {"x": {"needs_human_review": True, "pass_1_verdict": "pass", "pass_2_verdict": "pass"}},
        ["x"], {"D": "D.pdf"},
    )
    assert "function decisionValidity" in page
    assert "!s.note.trim()" in page
    assert "JSON.parse" in page
    assert "Array.isArray(corrected)" in page and "Object.keys(corrected).length" in page
    assert "decisionValidity(state(el)).valid" in page  # progress: blank note/invalid edit do not count
    assert "const check=decisionValidity(s)" in page  # export uses identical predicate
    assert "invalid/incomplete" in page


def test_decisions_require_content_and_revalidation():
    assert validate_decisions([{"case_id": "x", "verdict": "approve", "note": "Checked"}], ["x"]) == []
    assert not validate_decisions([{"case_id": "x", "verdict": "edit", "note": "fixed", "corrected_fields": {"expected_answer": "new"}}], ["x"])
    assert validate_decisions([{"case_id": "x", "verdict": "reject", "note": ""}], ["x"])
    assert not validate_decisions([{"case_id": "x", "verdict": "edit", "note": "fixed", "corrected_fields": {"expected_answer": "new"}, "revalidated": {"contamination": True, "structural": True}}], ["x"])
    assert not validate_decisions([{"case_id": "x", "verdict": "risk", "note": "needs counsel"}], ["x"])


def test_realistic_split_pdf_file_uri_and_fact_citations(tmp_path):
    pdf_dir = tmp_path / "pdfs"
    pdf_dir.mkdir()
    (pdf_dir / "LAW-TTATGTDB-2024__phan1.pdf").write_bytes(b"%PDF-1.4\n")
    mapping = resolve_pdf_paths(pdf_dir, {"LAW-TTATGTDB-2024-P1"})
    case = {"id": "x", "question": "q", "expected_citations": ["a"],
            "required_facts": [{"text": "fact", "supported_by": ["b"]}],
            "answer_units": [{"supported_by": ["c"]}], "relevant_chunk_ids": ["d"]}
    chunks = {cid: {"text": cid, "doc_id": "LAW-TTATGTDB-2024-P1", "page_start": 2} for cid in "abcd"}
    html = render_review_html([case], chunks, {"x": {"pass_1_verdict": "pass", "pass_2_verdict": "risk"}}, ["x"], mapping)
    assert 'href="file:///' in html and '#page=2' in html
    assert 'file%3A' not in html
    assert all(f'<code>{cid}</code>' in html for cid in "abcd")
    with pytest.raises(ValueError, match="PDF"):
        resolve_pdf_paths(pdf_dir, {"UNKNOWN"})


def test_review_input_rejects_missing_duplicate_and_stale_rows(tmp_path):
    candidate = tmp_path / "candidate.yaml"
    candidate.write_text("cases:\n- id: x\n", encoding="utf-8")
    one, two = tmp_path / "one.jsonl", tmp_path / "two.jsonl"
    one.write_text('{"case_id":"x","audit_pass":1,"verdict":"pass","reasons":[]}\n', encoding="utf-8")
    two.write_text('{"case_id":"x","audit_pass":2,"verdict":"pass","reasons":[]}\n', encoding="utf-8")
    assert load_review_inputs(candidate, one, two)[0][0]["id"] == "x"
    two.write_text(two.read_text(encoding="utf-8") * 2, encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        load_review_inputs(candidate, one, two)
    two.write_text('{"case_id":"stale","audit_pass":2,"verdict":"pass","reasons":[]}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="coverage"):
        load_review_inputs(candidate, one, two)


def test_planned_cli_writes_realistic_offline_review(tmp_path, monkeypatch):
    import sys
    candidate = tmp_path / "provisional.yaml"
    candidate.write_text("cases:\n- id: x\n  question: q\n  expected_citations: [c]\n", encoding="utf-8")
    chunks = tmp_path / "corpus.jsonl"
    chunks.write_text(json.dumps({"chunk_id": "c", "doc_id": "LAW-TTATGTDB-2024-P1", "page_start": 3, "text": "source"}) + "\n", encoding="utf-8")
    pdf_dir = tmp_path / "pdfs"
    pdf_dir.mkdir()
    (pdf_dir / "LAW-TTATGTDB-2024__phan1.pdf").write_bytes(b"%PDF-1.4\n")
    paths = []
    for number in (1, 2):
        path = tmp_path / f"audit-pass-{number}.jsonl"
        path.write_text(json.dumps({"case_id": "x", "audit_pass": number, "verdict": "pass", "reasons": []}) + "\n", encoding="utf-8")
        paths.append(path)
    out = tmp_path / "review.html"
    monkeypatch.setattr(sys, "argv", ["review", "--candidate", str(candidate), "--audit-1", str(paths[0]), "--audit-2", str(paths[1]), "--chunks", str(chunks), "--pdf-dir", str(pdf_dir), "--out", str(out), "--seed", "20260918"])
    main()
    assert 'href="file:///' in out.read_text(encoding="utf-8")
    assert json.loads((tmp_path / "review-sample-ids.json").read_text(encoding="utf-8")) == ["x"]
