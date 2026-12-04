import copy
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/eval"))
from citation_identity_audit import CitationIndex, audit, legal_location


def chunk(identifier, body="body"):
    return {"chunk_id": identifier, "text": body, "page_start": 2, "source_pdf": "law.pdf"}


def test_identity_classes_and_document_scope():
    index = CitationIndex([chunk("A::dieu_1::0010"), chunk("A::dieu_2::0011"),
                           chunk("A::dieu_3::0012"), chunk("A::dieu_3::0013")])
    assert index.diagnose("A::dieu_1::0010")["status"] == "exact_id"
    assert index.diagnose("A::dieu_2::0002")["status"] == "unique_legal_location_match"
    assert index.diagnose("A::dieu_3::0003")["status"] == "ambiguous"
    assert index.diagnose("B::dieu_2::0002")["status"] == "absent"
    assert legal_location("A::section_or_paragraph::0002") is None
    assert legal_location("A::dieu_2::garbage") is None


def test_same_location_does_not_imply_same_body_or_semantics():
    old_id, new_id = "A::dieu_2::0002", "A::dieu_2::0011"
    index = CitationIndex([chunk(new_id, "different")])
    legacy = CitationIndex([chunk(old_id)])
    result = index.diagnose(old_id, legacy)
    assert result["body_comparison"]["candidates"][0]["exact_text_equal"] is False
    assert result["semantic_support"] == "not_assessed"
    assert result["candidates"][0]["source_pdf"] == "law.pdf"
    assert index.diagnose(old_id)["body_comparison"]["status"] == "legacy_body_unavailable"


def test_duplicate_exact_ids_are_ambiguous():
    index = CitationIndex([chunk("A::dieu_1::0001"), chunk("A::dieu_1::0001", "other")])
    assert index.diagnose("A::dieu_1::0001")["status"] == "ambiguous"


def test_split_document_matches_only_with_retrieved_official_symbol():
    old = chunk("LAW::dieu_56::khoan_1::diem_a::0313")
    old["official_symbol"] = "36/2024/QH15"
    new = chunk("LAW-P2::dieu_56::khoan_1::diem_a::0313")
    new["official_symbol"] = "36/2024/QH15"
    index = CitationIndex([new])
    assert index.diagnose(old["chunk_id"])["status"] == "absent"
    result = index.diagnose(old["chunk_id"], CitationIndex([old]))
    assert result["status"] == "unique_legal_location_match"
    assert result["match_basis"] == "retrieved_legacy_official_symbol_and_legal_path"
    assert result["body_comparison"]["candidates"][0]["exact_text_equal"] is True
    new["official_symbol"] = "different"
    assert CitationIndex([new]).diagnose(old["chunk_id"], CitationIndex([old]))["status"] == "absent"


def test_audit_preserves_inputs_and_original_metrics(tmp_path):
    corpus = tmp_path / "corpus.jsonl"
    corpus.write_text(json.dumps(chunk("A::dieu_1::0002")) + "\n", encoding="utf-8")
    gold = tmp_path / "gold.yaml"
    gold.write_text('cases:\n- id: case1\n  question: q\n  expected_citations: ["A::dieu_1::0001"]\n', encoding="utf-8")
    report = tmp_path / "report.json"
    metrics = {"citation_precision": 0, "citation_recall": 0, "facts": [{"passed": True}]}
    phase = {"draft": {"citations": ["A::dieu_1::0002"]}, "legacy_gold_metrics": metrics}
    report.write_text(json.dumps({"rows": [{"id": "case1:repeat1", "before": phase, "after": copy.deepcopy(phase)}]}), encoding="utf-8")
    before = [p.read_bytes() for p in (corpus, gold, report)]
    result = audit(corpus, [gold], [report])
    assert result["rows"][0]["replay_runs"][0]["original_legacy_gold_metrics"]["after"] == metrics
    assert result["rows"][0]["citation_diagnostics"][0]["candidate_cited_by_runs"][0]["candidate_ids"] == ["A::dieu_1::0002"]
    assert [p.read_bytes() for p in (corpus, gold, report)] == before
    assert result["metrics_recomputed"] is False
