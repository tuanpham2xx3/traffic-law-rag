import json

from traffic_eval.gates.rf15_release_preflight import build_report


def test_checked_in_release_manifest_passes_preflight():
    report = build_report()
    assert report["decision"] == "rf15_release_preflight_pass"
    assert report["canary_authorized"] is False


def test_release_manifest_hash_drift_blocks(tmp_path):
    source = json.loads(open("data/laws/eval/rf15/fixtures/rf15_release_manifest.json", encoding="utf-8").read())
    source["fixture"]["sha256"] = "0" * 64
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(source), encoding="utf-8")
    report = build_report(path)
    assert report["decision"] == "rf15_release_preflight_blocked"
    assert "fixture_hash_mismatch" in report["errors"]
