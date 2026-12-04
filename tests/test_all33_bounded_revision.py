from tools.data.all33_bounded_revision import certify_bounded_revision


def _unit(uid, doc, *, disposition="eligible", reviewed=False):
    return {
        "unit_id": uid,
        "instrument_id": doc,
        "disposition": disposition,
        "reason": "original",
        "semantic_reviewed": reviewed,
    }


def test_unreviewed_candidate_is_quarantined_not_counted_as_eligible():
    rows, summary = certify_bounded_revision([
        _unit("reviewed", "A", reviewed=True),
        _unit("pending", "A", reviewed=False),
        _unit("excluded", "A", disposition="excluded"),
    ], protected_instruments=set(), expected_instruments=1, minimum_eligible=1)

    by_id = {row["unit_id"]: row for row in rows}
    assert by_id["reviewed"]["disposition"] == "eligible"
    assert by_id["pending"]["disposition"] == "quarantined"
    assert by_id["pending"]["reason"] == "not_semantically_reviewed_in_bounded_revision"
    assert summary["semantic_answer_unit_completeness_certified"] is True
    assert summary["eligible_units"] == 1
    assert summary["unreviewed_eligible_units"] == 0


def test_protected_instrument_never_remains_eligible():
    rows, summary = certify_bounded_revision([
        _unit("protected", "LOCKED", reviewed=True),
        _unit("safe", "SAFE", reviewed=True),
    ], protected_instruments={"LOCKED"}, expected_instruments=2, minimum_eligible=1)

    by_id = {row["unit_id"]: row for row in rows}
    assert by_id["protected"]["disposition"] == "quarantined"
    assert by_id["protected"]["reason"] == "protected_instrument_not_authorized_for_train"
    assert by_id["safe"]["disposition"] == "eligible"
    assert summary["protected_eligible_units"] == 0


def test_revision_refuses_to_certify_without_required_eligible_capacity():
    try:
        certify_bounded_revision(
            [_unit("pending", "A")],
            protected_instruments=set(),
            expected_instruments=1,
            minimum_eligible=1,
        )
    except ValueError as exc:
        assert str(exc) == "insufficient_reviewed_eligible_capacity:0<1"
    else:
        raise AssertionError("expected capacity gate to fail")

