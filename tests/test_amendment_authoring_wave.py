from tools.data.amendment_authoring_wave import clean_article29_span, audit_wave_scope


def test_article29_boundary_repair_stops_before_administrative_footer_and_appendix():
    source = "Trước\nĐiều 29. Tổ chức thực hiện\nBộ Công an chủ trì thực hiện.\nNơi nhận:\n- A\nPhụ lục I\nMẫu"
    span = clean_article29_span(source)
    assert span == "Điều 29. Tổ chức thực hiện\nBộ Công an chủ trì thực hiện."
    assert "Nơi nhận" not in span and "Phụ lục" not in span


def test_wave_scope_requires_exact_remaining_26_and_no_pilot_family_overlap():
    pilot = {f"p{i}" for i in range(12)}
    eligible = pilot | {f"w{i}" for i in range(26)}
    rows = [{"canonical_family": f"w{i}", "train_admitted": False} for i in range(26)]
    result = audit_wave_scope(rows, eligible_families=eligible, pilot_families=pilot)
    assert result["gate"] == "PASS_AUTHORING_WAVE_SCOPE"
    assert result["remaining_families"] == 26


def test_wave_scope_blocks_overlap_missing_or_admission():
    rows = [{"canonical_family": f"w{i}", "train_admitted": False} for i in range(25)]
    rows.append({"canonical_family": "p0", "train_admitted": True})
    result = audit_wave_scope(rows, eligible_families={f"w{i}" for i in range(26)} | {"p0"},
                              pilot_families={"p0"})
    assert result["gate"] == "STOP_NOT_MET_AUTHORING_WAVE_SCOPE"
    assert "pilot_family_overlap" in result["issues"]
    assert "premature_train_admission" in result["issues"]
