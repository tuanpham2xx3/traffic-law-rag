import copy
import hashlib
from pathlib import Path

import pytest

from tools.data.amendment_relation_harness import adapt_current_artifacts, audit_registry


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def registry(tmp_path: Path, *, operation="amends", scope="provision"):
    source = tmp_path / "source.txt"
    source.write_text("Điều 1. Sửa đổi khoản 2 Điều 7 thành nội dung mới.\nCó hiệu lực từ 01/01/2026.", encoding="utf-8")
    quote = source.read_text(encoding="utf-8")
    edge = {
        "edge_id": "edge-1", "source_doc": "NEW", "source_provision": "Điều 1",
        "source_edition": "original", "operation": operation, "scope_kind": scope,
        "operative_quote": quote, "operative_quote_sha256": hashlib.sha256(quote.encode()).hexdigest(),
        "target_doc": "OLD", "target_edition": "original", "target_provisions": ["khoản 2 Điều 7"],
        "target_canonical_verified": True,
        "physical_pages": [1], "evidence": {"mode": "text_snapshot", "snapshot_path": str(source),
            "snapshot_sha256": sha(source.read_bytes()), "text_path": str(source), "text_sha256": sha(source.read_bytes())},
        "reviewer": "human", "review_provenance": "official_source",
        "effective_from": "2026-01-01", "effective_quote": "Có hiệu lực từ 01/01/2026.",
        "transition": None, "closure_complete": True, "verdict": "verified_scope", "block_reason": None,
        "admitted": False, "source_group": "component-1", "split": "train",
    }
    return {"schema": "legal-amendment-closure-v1", "inputs": [], "edges": [edge], "markers": [], "queue": [],
            "gold_split_impact": {"checked": True, "registry_path": str(source), "registry_sha256": sha(source.read_bytes())},
            "instrument_scans": [{"incoming_complete": True, "outgoing_complete": True,
                "temporal_complete": True, "edition_verified": True, "evidence_paths": [str(source)]}],
            "coverage_complete": True, "admitted": False}


@pytest.mark.parametrize("operation,scope", [
    ("amends", "provision"), ("adds", "provision"), ("replaces", "provision"),
    ("repeals", "provision"), ("guides", "provision"), ("corrects", "provision"),
    ("references", "provision"), ("replaces", "phrase"), ("replaces", "appendix"),
    ("repeals", "whole_instrument"), ("replaces", "effective_status"),
])
def test_supported_case_matrix_can_pass_when_fully_evidenced(tmp_path, operation, scope):
    data = registry(tmp_path, operation=operation, scope=scope)
    if scope == "appendix":
        data["edges"][0]["table_verified"] = True
    assert audit_registry(data, tmp_path)["gate"] == "PASS_AMENDMENT_CLOSURE"


def test_marker_is_not_an_amendment_edge(tmp_path):
    data = registry(tmp_path)
    data["markers"] = [{"marker_id": "m1", "doc_id": "OLD", "disposition": "pending", "relation_edge_ids": []}]
    result = audit_registry(data, tmp_path)
    assert result["gate"] == "STOP_NOT_MET_RELATION_CLOSURE"
    assert result["markers_blocked"] == 1


def test_appendix_plain_instructions_do_not_require_table_cells(tmp_path):
    data = registry(tmp_path, scope='appendix')
    data['edges'][0].update(payload_shape='plain_text', payload_verified=True)
    assert audit_registry(data, tmp_path)['gate'] == 'PASS_AMENDMENT_CLOSURE'
    data['edges'][0]['payload_verified'] = False
    assert 'appendix_table_not_verified' in audit_registry(data, tmp_path)['edge_results'][0]['issues']


def test_partial_repeal_keeps_exact_single_target(tmp_path):
    data = registry(tmp_path, operation="repeals")
    data["edges"][0]["target_provisions"] = ["khoản 3 Điều 27"]
    data["edges"].append(copy.deepcopy(data["edges"][0]))
    data["edges"][1]["edge_id"] = "edge-2"
    data["edges"][1]["target_provisions"] = ["khoản 4 Điều 27"]
    result = audit_registry(data, tmp_path)
    assert result["gate"] == "PASS_AMENDMENT_CLOSURE"
    assert result["edges_pass"] == 2


def test_multi_target_or_mixed_edge_is_blocked_until_atomized(tmp_path):
    data = registry(tmp_path)
    data["edges"][0]["target_provisions"] = ["Điều 7", "Điều 8"]
    data["edges"][0]["scope_kind"] = "mixed"
    data["edges"][0]["operation"] = "unknown"
    result = audit_registry(data, tmp_path)
    issues = result["edge_results"][0]["issues"]
    assert "edge_not_atomic" in issues
    assert "operation_or_scope_not_atomized" in issues


def test_appendix_without_table_verification_is_blocked(tmp_path):
    result = audit_registry(registry(tmp_path, operation="replaces", scope="appendix"), tmp_path)
    assert "appendix_table_not_verified" in result["edge_results"][0]["issues"]


def test_transition_requires_quote_and_condition(tmp_path):
    data = registry(tmp_path)
    data["edges"][0]["transition"] = {"quote": "", "condition": "existing dossiers"}
    assert "invalid_transition" in audit_registry(data, tmp_path)["edge_results"][0]["issues"]


def test_hash_and_quote_drift_fail_closed(tmp_path):
    data = registry(tmp_path)
    data["edges"][0]["evidence"]["snapshot_sha256"] = "0" * 64
    result = audit_registry(data, tmp_path)
    assert result["gate"] == "STOP_NOT_MET_RELATION_CLOSURE"
    assert "snapshot_hash_mismatch" in result["edge_results"][0]["issues"]


def test_missing_snapshot_path_becomes_controlled_blocker(tmp_path):
    data = registry(tmp_path)
    data["edges"][0]["evidence"]["snapshot_path"] = None
    result = audit_registry(data, tmp_path)
    assert result["gate"] == "STOP_NOT_MET_RELATION_CLOSURE"
    assert "snapshot_path_invalid" in result["edge_results"][0]["issues"]


def test_string_false_is_not_a_boolean(tmp_path):
    data = registry(tmp_path)
    data["edges"][0]["closure_complete"] = "false"
    assert "closure_complete_must_be_boolean" in audit_registry(data, tmp_path)["edge_results"][0]["issues"]


def test_gold_split_gate_is_independent(tmp_path):
    data = registry(tmp_path)
    data["gold_split_impact"]["checked"] = False
    assert audit_registry(data, tmp_path)["gate"] == "STOP_NOT_MET_GOLD_SPLIT_IMPACT"


def test_source_input_hash_drift_is_data_integrity_stop(tmp_path):
    data = registry(tmp_path)
    manifest = tmp_path / "manifest.json"
    manifest.write_text("{}", encoding="utf-8")
    data["inputs"] = [{"path": str(manifest), "sha256": "f" * 64}]
    assert audit_registry(data, tmp_path)["gate"] == "STOP_NOT_MET_DATA_INTEGRITY"


def test_text_snapshot_can_use_normalized_utf8_text_hash(tmp_path):
    data = registry(tmp_path)
    text_path = Path(data["edges"][0]["evidence"]["text_path"])
    text_path.write_bytes(text_path.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8"))
    evidence = data["edges"][0]["evidence"]
    evidence["snapshot_sha256"] = sha(text_path.read_bytes())
    data["gold_split_impact"]["registry_sha256"] = sha(text_path.read_bytes())
    evidence["text_hash_mode"] = "utf8_text"
    evidence["text_sha256"] = hashlib.sha256(text_path.read_text(encoding="utf-8").encode()).hexdigest()
    assert audit_registry(data, tmp_path)["gate"] == "PASS_AMENDMENT_CLOSURE"


def test_current_artifact_inventory_is_complete_and_truthfully_blocked():
    data = adapt_current_artifacts()
    report = audit_registry(data)
    assert len(data["edges"]) == 27
    assert len(data["markers"]) == 209
    assert report["edges_verified_scope"] == 4
    assert report["edges_discovery_blocked"] == 23
    assert report["gate"] == "STOP_NOT_MET_RELATION_CLOSURE"


def test_empty_inventory_cannot_claim_closure(tmp_path):
    data = registry(tmp_path)
    data["edges"] = []
    assert audit_registry(data, tmp_path)["gate"] == "STOP_NOT_MET_DATA_INTEGRITY"


def test_effective_quote_must_be_visible_in_source(tmp_path):
    data = registry(tmp_path)
    data["edges"][0]["effective_quote"] = "Fabricated effective date"
    report = audit_registry(data, tmp_path)
    assert "effective_quote_not_in_text_snapshot" in report["edge_results"][0]["issues"]


def test_gold_checked_flag_without_pinned_registry_is_insufficient(tmp_path):
    data = registry(tmp_path)
    data["gold_split_impact"] = {"checked": True}
    assert audit_registry(data, tmp_path)["gate"] == "STOP_NOT_MET_GOLD_SPLIT_IMPACT"


def test_queue_empty_without_bidirectional_scan_is_insufficient(tmp_path):
    data = registry(tmp_path)
    data["instrument_scans"] = []
    assert audit_registry(data, tmp_path)["gate"] == "STOP_NOT_MET_RELATION_CLOSURE"


def test_target_article_presence_does_not_certify_exact_clause(tmp_path):
    data = registry(tmp_path)
    data["edges"][0]["target_canonical_verified"] = False
    assert 'target_canonical_not_verified' in audit_registry(data,tmp_path)['edge_results'][0]['issues']


def test_literal_source_reference_conflict_cannot_be_bypassed(tmp_path):
    data=registry(tmp_path)
    data['source_internal_reference_conflicts']=[{'literal_reference':'Điều12','described_subject':'different procedure'}]
    assert audit_registry(data,tmp_path)['gate']=='STOP_NOT_MET_SOURCE_INTERNAL_REFERENCE_CONFLICT'
