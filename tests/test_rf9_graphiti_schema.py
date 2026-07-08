from traffic_rag.graphiti_sidecar.builder import facts_from_chunks
from traffic_rag.graphiti_sidecar.schema import route_policy, schema_contract
from traffic_rag.graphiti_sidecar.validator import validate_facts


def test_rf9_schema_requires_provenance_and_not_source_of_truth():
    contract = schema_contract()
    policy = route_policy()

    assert "source_chunk_id" in contract["required_provenance_fields"]
    assert contract["graphiti_source_of_truth"] is False
    assert policy["graphiti_can_generate_citations"] is False
    assert policy["graphiti_can_override_validity"] is False


def test_rf9_graph_facts_do_not_store_raw_text():
    facts = facts_from_chunks(
        [
            {
                "chunk_id": "chunk-1",
                "doc_id": "DOC-1",
                "article_path": {"article": "Dieu 1"},
                "text": "raw text must not be copied",
                "effective_date": "2025-01-01",
            }
        ]
    )
    metrics, failures = validate_facts([fact.to_dict() for fact in facts])

    assert metrics["graph_fact_count"] == 1
    assert metrics["graph_validation_failure_count"] == 0
    assert failures == []
    assert "text" not in facts[0].to_dict()
