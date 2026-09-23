from traffic_corpus.ingestion.gemini_ocr_review import _model_matches


def test_router_reasoning_profile_alias_matches_reported_base_model() -> None:
    assert _model_matches("ag/gemini-3.8-flash-high", "gemini-3.8-flash")


def test_different_model_version_does_not_match() -> None:
    assert not _model_matches("ag/gemini-3.8-flash-high", "gemini-3.1-pro")
