import pytest

from tools.eval.normalize_current_law_sources import normalize


def test_external_amendment_keeps_own_identity_and_explicit_target():
    rows = [{"source_id": "tt37", "canonical_legal_id": "37/2026/TT-BCA",
             "url": "https://datafiles.chinhphu.vn/37.pdf", "role": "signed"}]
    result = normalize(rows, {}, {"signed": "original"},
                       {"37/2026/TT-BCA": ["TT-79-2024-BCA"]})
    assert result[0]["canonical_legal_id"] == "37/2026/TT-BCA"
    assert result[0]["candidate_target_ids"] == ["TT-79-2024-BCA"]
    assert result[0]["role"] == "original"
    assert result[0]["review_status"] == "UNREVIEWED"


def test_symbol_maps_to_corpus_identity_without_admitting_event():
    result = normalize([{"source_id": "79", "canonical_legal_id": "79/2024/TT-BCA",
                         "url": "https://vbpl.vn/a", "role": "attrs"}],
                       {"79/2024/TT-BCA": "TT-79-2024-BCA"}, {"attrs": "properties"}, {})
    assert result[0]["canonical_legal_id"] == "TT-79-2024-BCA"
    assert result[0]["current_law_certified"] is False


def test_unknown_role_rejected_instead_of_silent_misclassification():
    with pytest.raises(ValueError, match="role"):
        normalize([{"source_id": "x", "role": "mystery"}], {}, {}, {})


def test_duplicate_source_rejected():
    row = {"source_id": "x", "role": "original", "url": "https://vbpl.vn/a",
           "canonical_legal_id": "X"}
    with pytest.raises(ValueError, match="duplicate"):
        normalize([row, row], {}, {"original": "original"}, {})
