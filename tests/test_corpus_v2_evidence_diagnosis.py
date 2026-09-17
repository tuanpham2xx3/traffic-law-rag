from scripts.diagnose_corpus_v2_evidence import classify, summarize


def test_classify_retrieval_expansion_and_missing():
    case = {
        "id": "q1",
        "answerable": True,
        "domain": "test",
        "required_facts": [
            {"text": "one", "supported_by": ["a"]},
            {"text": "two", "supported_by": ["b"]},
            {"text": "three", "supported_by": ["c"]},
        ],
    }
    response = {"meta": {"initial_retrieved_chunk_ids": ["a"], "retrieved_chunk_ids": ["a", "b"]}}
    assert classify(case, response) == {
        "initial_retrieval": 1,
        "context_expansion_rescue": 1,
        "evidence_missing": 1,
    }
    report = summarize([case], {"q1": response})
    assert report["initial_support_coverage"] == 1 / 3
    assert report["packed_support_coverage"] == 2 / 3
    assert report["metric_scope"] == "gold_support_presence_only_not_answer_quality"
