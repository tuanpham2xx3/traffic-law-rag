import hashlib

import pytest

from tools.data.amendment_train_composition import compose_target_edition, rejudge_relation_edges


def sha_text(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


TARGET = """Điều 12. Thu thập thông tin
8. Nội dung khoản tám có điểm d khoản 5 Điều này.
9. Nội dung khoản chín.

Điều 13. Quy định tiếp theo
1. Nội dung khác.
"""

SOURCE = """4. Bổ sung khoản 10, khoản 11, khoản 12 vào sau khoản 9 như sau:
“10. Thông tin thứ mười được thu thập từ Cơ sở dữ liệu A.
11. Thông tin thứ mười một được thu thập từ Cơ sở dữ liệu B.
12. Thông tin thứ mười hai được thu thập từ Cơ sở dữ liệu C.”.
"""


def edge(edge_id, clause):
    return {
        "edge_id": edge_id,
        "source_doc": "ND-236-2026",
        "source_provision": "Điều4/khoản4",
        "target_doc": "ND-151-2024",
        "target_provisions": [f"Điều12/khoản{clause}"],
        "operation": "adds",
        "scope_kind": "provision",
        "operative_quote": SOURCE,
        "operative_quote_sha256": sha_text(SOURCE),
        "source_binding_status": "verified",
        "split": "quarantine",
        "admitted": False,
        "evidence": {"snapshot_path": "source.pdf", "snapshot_sha256": "a" * 64,
                     "reviewed_images": [{"physical_page": 5, "path": "p5.png", "sha256": "b" * 64}]},
        "target_verification": {"target_canonical_verified": False},
    }


def test_compose_inserts_exact_three_clauses_after_clause9():
    result = compose_target_edition(TARGET, SOURCE, article=12, clauses=(10, 11, 12))
    assert result["gate"] == "PASS_TARGET_COMPOSITION"
    assert result["composed_text"].index("9. Nội dung khoản chín") < result["composed_text"].index("10. Thông tin")
    assert result["composed_text"].index("12. Thông tin") < result["composed_text"].index("Điều 13.")
    assert list(result["clauses"]) == ["10", "11", "12"]


def test_compose_rejects_existing_or_missing_clause():
    with pytest.raises(ValueError, match="target_clause_already_exists"):
        compose_target_edition(TARGET.replace("9. Nội dung", "10. existing\n9. Nội dung"), SOURCE)
    with pytest.raises(ValueError, match="source_clause_set_mismatch"):
        compose_target_edition(TARGET, SOURCE.replace("12. Thông tin", "13. Thông tin"))


def test_rejudge_requires_three_consistent_verified_edges():
    edges = [edge("a", 10), edge("b", 11), edge("c", 12)]
    composed = compose_target_edition(TARGET, SOURCE)["composed_text"]
    result = rejudge_relation_edges(edges, composed_text=composed,
                                    target_revision_sha256=sha_text(composed),
                                    target_revision_text_sha256=sha_text(composed),
                                    source_pdf_sha256="a" * 64,
                                    source_image_sha256="b" * 64)
    assert result["gate"] == "PASS_AFFECTED_RELATION_REJUDGE"
    assert result["relations_rejudged"] == 3
    assert all(row["target_canonical_verified"] for row in result["relations"])
    assert all(row["admitted"] is False for row in result["relations"])


def test_rejudge_fails_if_edge_source_hash_or_binding_differs():
    edges = [edge("a", 10), edge("b", 11), edge("c", 12)]
    edges[1]["operative_quote_sha256"] = "0" * 64
    composed = compose_target_edition(TARGET, SOURCE)["composed_text"]
    result = rejudge_relation_edges(edges, composed_text=composed,
                                    target_revision_sha256=sha_text(composed),
                                    target_revision_text_sha256=sha_text(composed),
                                    source_pdf_sha256="a" * 64,
                                    source_image_sha256="b" * 64)
    assert result["gate"] == "STOP_NOT_MET_RELATION_TARGET_COMPOSITION"
    assert "operative_quote_hash_mismatch:b" in result["issues"]
