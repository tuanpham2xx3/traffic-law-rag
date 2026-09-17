from traffic_eval.holdout_v2.freeze import freeze_holdout, verify_frozen_bundle


def test_freeze_refuses_unvalidated_inputs(tmp_path):
    result = freeze_holdout(cases=[{"id": "a"}], validation={"pass": False},
                            output_dir=tmp_path, inputs={}, protocol={})
    assert result["frozen"] is False
    assert not (tmp_path / "frozen").exists()


def test_verify_refuses_missing_bundle(tmp_path):
    assert verify_frozen_bundle(tmp_path)["passed"] is False


def test_self_attested_validation_cannot_freeze(tmp_path):
    result = freeze_holdout(cases=[], validation={"pass": True, "revalidated": True},
                            output_dir=tmp_path, inputs={}, protocol={})
    assert result["frozen"] is False
    assert not (tmp_path / "frozen").exists()


def test_verify_detects_manifest_tamper(tmp_path):
    frozen = tmp_path / "frozen"
    frozen.mkdir()
    (frozen / "manifest.json").write_text('{"official_run_count": 0, "hashes": {}}')
    (frozen / "manifest.sha256").write_text("0" * 64)
    assert verify_frozen_bundle(tmp_path)["passed"] is False
