from traffic_rag.query_understanding import legal_evidence_profiles as profiles


def test_exact_point_maps_to_its_unique_reviewed_profile() -> None:
    profile = profiles.profile_for_exact_legal_location(
        "Điểm b khoản 9 Điều 6 Nghị định 168 quy định gì?"
    )

    assert profile is not None
    assert profile.profile_id == "traffic_light_car"


def test_partial_clause_and_article_locks_do_not_infer_a_profile() -> None:
    assert (
        profiles.profile_for_exact_legal_location(
            "Khoản 2 Điều 7 Nghị định 168 quy định gì?"
        )
        is None
    )
    assert (
        profiles.profile_for_exact_legal_location(
            "Điều 32 Nghị định 168 quy định gì?"
        )
        is None
    )


def test_encoded_vietnamese_point_matches_parser_canonical_point() -> None:
    profile = profiles.profile_for_exact_legal_location(
        "Diem d khoan 2 Dieu 9 Nghi dinh 168 quy dinh gi?"
    )

    assert profile is not None
    assert profile.profile_id == "traffic_light_bicycle"


def test_location_shared_by_multiple_profiles_is_ambiguous() -> None:
    assert (
        profiles.profile_for_exact_legal_location(
            "Khoản 3 Điều 7 Nghị định 168 quy định gì?"
        )
        is None
    )


def test_parser_ambiguity_or_missing_document_fails_closed() -> None:
    assert (
        profiles.profile_for_exact_legal_location(
            "Điểm dd khoản 2 Điều 9 Nghị định 168 quy định gì?"
        )
        is None
    )
    assert (
        profiles.profile_for_exact_legal_location(
            "Điểm b khoản 9 Điều 6 quy định gì?"
        )
        is None
    )


def test_lockable_non_profile_location_returns_none() -> None:
    assert (
        profiles.profile_for_exact_legal_location(
            "Điểm z khoản 99 Điều 99 Nghị định 168 quy định gì?"
        )
        is None
    )


def test_duplicate_profile_match_fails_closed(monkeypatch) -> None:
    original = profiles.profile_by_id("traffic_light_car")
    assert original is not None
    duplicate = profiles.LegalEvidenceProfile(
        "duplicate_profile",
        "different_intent",
        "different_vehicle",
        original.target_chunk_ids,
    )
    monkeypatch.setattr(profiles, "PROFILES", (original, duplicate))

    assert (
        profiles.profile_for_exact_legal_location(
            "Điểm b khoản 9 Điều 6 Nghị định 168 quy định gì?"
        )
        is None
    )
