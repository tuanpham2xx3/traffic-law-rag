import json

from tools.data.question_pool_train_v1_relation_map import (
    _family_from_chunk_id,
    _family_parts,
    build_relation_map,
    verify_output,
)
from tools.data.question_pool_train_v1_rebind import sha256_bytes


def test_gold_chunk_without_chunk_decision_maps_through_verified_source_family():
    result = build_relation_map(
        gold_rows=[{
            "id": "g1",
            "source_chunk_id": "TT-13-2025-BCA-P1::dieu_10::khoan_1::0001",
            "source_family_claim": "TT-13-2025-BCA::dieu_10",
        }],
        base_chunks={"TT-13-2025-BCA-P1::dieu_10::khoan_1::0001": {"doc_id": "TT-13-2025-BCA-P1"}},
        candidate_families={"LAW-DUONGBO-2024::dieu_83"},
        family_decisions={
            "TT-13-2025-BCA::dieu_10": {"component_id": "protected::tt13-10", "explicit_gold_members": ["g1"]},
            "LAW-DUONGBO-2024::dieu_83": {"component_id": "candidate::law83", "explicit_gold_members": []},
        },
        relation_edges=[],
    )

    assert result["summary"]["gold_chunk_missing_from_relation_chunk_index_count"] == 1
    assert result["summary"]["gold_chunk_missing_family_mapping_count"] == 0
    assert result["summary"]["candidate_gold_component_overlap_count"] == 0
    assert result["summary"]["admission_gate"] == "NOT_AN_ADMISSION_GATE"
    assert result["gold_mappings"][0]["family_map_status"] == "verified_family_fallback"


def test_appendix_family_identity_is_supported_without_admitting_train():
    family = "ND-156-2024::phu_luc_i"
    chunk_id = family + "::bang_1::ghi_chu_1::0001"

    assert _family_from_chunk_id(chunk_id) == ("ND-156-2024", "phu_luc_i")
    assert _family_parts(family) == ("ND-156-2024", "phu_luc_i")
    assert _family_from_chunk_id("ND-156-2024-P1::phu_luc_2::0001") == (
        "ND-156-2024", "phu_luc_2"
    )
    assert _family_from_chunk_id("ND-156-2024::random_family::0001") is None

    result = build_relation_map(
        gold_rows=[],
        base_chunks={},
        candidate_families={family},
        family_decisions={},
        relation_edges=[],
    )
    assert result["candidate_mappings"] == [{
        "canonical_family": family,
        "relation_component_id": None,
        "family_disposition": None,
        "train_admitted_by_relation_artifact": False,
    }]
    assert result["summary"]["mapping_gate"] == "STOP_NOT_MET_FAMILY_MAP"
    assert result["summary"]["train_admitted"] == 0


def test_gold_source_family_must_match_chunk_document_and_article():
    result = build_relation_map(
        gold_rows=[{
            "id": "g1",
            "source_chunk_id": "ND-165-2024::dieu_47::khoan_1::0001",
            "source_family_claim": "ND-165-2024::dieu_46",
        }],
        base_chunks={"ND-165-2024::dieu_47::khoan_1::0001": {"doc_id": "ND-165-2024"}},
        candidate_families=set(),
        family_decisions={"ND-165-2024::dieu_46": {"component_id": "gold46"}},
        relation_edges=[],
    )

    assert result["summary"]["gold_chunk_family_mismatch_count"] == 1
    assert result["summary"]["gold_chunk_missing_family_mapping_count"] == 1


def test_candidate_component_connected_to_gold_component_is_reported():
    result = build_relation_map(
        gold_rows=[{
            "id": "g1",
            "source_chunk_id": "ND-165-2024::dieu_46::khoan_1::0001",
            "source_family_claim": "ND-165-2024::dieu_46",
        }],
        base_chunks={"ND-165-2024::dieu_46::khoan_1::0001": {"doc_id": "ND-165-2024"}},
        candidate_families={"ND-241-2026::dieu_19"},
        family_decisions={
            "ND-165-2024::dieu_46": {"component_id": "nd165-46"},
            "ND-241-2026::dieu_19": {"component_id": "nd241-19"},
        },
        relation_edges=[{"a": "ND-165-2024::dieu_46", "b": "ND-241-2026::dieu_19", "kind": "exact_normalized_body"}],
    )

    assert result["summary"]["candidate_gold_component_overlap_count"] == 1
    assert result["summary"]["candidate_gold_component_overlap"] == ["ND-165-2024::dieu_46"]


def test_relation_map_verifier_rejects_claimed_train_admission(tmp_path):
    output = tmp_path / "report"
    output.mkdir()
    payload = {"train_admitted": 0, "admission_gate": "NOT_AN_ADMISSION_GATE", "mapping_gate": "PASS_FAMILY_MAP_ONLY"}
    summary_bytes = (json.dumps(payload) + "\n").encode()
    (output / "summary.json").write_bytes(summary_bytes)
    mappings = []
    for name in ("gold-family-mappings.json", "candidate-family-mappings.json"):
        data = (json.dumps(mappings) + "\n").encode()
        (output / name).write_bytes(data)
    manifest = {
        "gate": "PASS_FAMILY_MAP_ONLY",
        "admission_gate": "NOT_AN_ADMISSION_GATE",
        "train_admitted": 0,
        "inputs": {},
        "outputs": {
            name: sha256_bytes((output / name).read_bytes())
            for name in ("gold-family-mappings.json", "candidate-family-mappings.json", "summary.json")
        },
    }
    (output / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    assert verify_output(output, tmp_path)["gate"] == "PASS_RELATION_MAP_VERIFY"

    manifest["train_admitted"] = 1
    (output / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert verify_output(output, tmp_path)["gate"] == "FAIL_RELATION_MAP_VERIFY"
