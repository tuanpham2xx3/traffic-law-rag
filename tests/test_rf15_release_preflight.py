import json
from pathlib import Path

from traffic_eval.rf15_coverage.execution_contract import (
    build_canonical_text_tree,
    sha256_canonical_text_file,
)
from traffic_eval.gates.rf15_release_preflight import build_report
from tools.build_rf15_release_manifest import build_manifest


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


def test_release_hash_is_stable_across_lf_and_crlf(tmp_path):
    source = open(
        "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.candidates.jsonl",
        "rb",
    ).read()
    crlf = tmp_path / "fixture.jsonl"
    crlf.write_bytes(source.replace(b"\n", b"\r\n"))
    assert sha256_canonical_text_file(crlf) == sha256_canonical_text_file(
        Path("data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.candidates.jsonl")
    )


def test_release_manifest_builder_pins_complete_reviewed_tuple():
    manifest = build_manifest()
    assert manifest["schema_version"] == "rf15-release-manifest-v3"
    assert manifest["hash_mode"] == "canonical_lf_sha256"
    assert manifest["fixture"]["case_count"] == 300
    assert manifest["contract"]["case_count"] == 300
    assert manifest["promotion_manifest"]["approved_count"] == 300
    assert manifest["profile_registry"]["profile_count"] == 15
    assert manifest["runtime_corpus"]["content_tree"]["hash_mode"] == (
        "canonical_lf_path_sha256_v1"
    )
    assert len(manifest["runtime_corpus"]["content_tree"]["files"]) == 4
    assert len(manifest["release_tuple_sha256"]) == 64


def test_corpus_content_tree_is_path_order_and_line_ending_stable(tmp_path):
    root = tmp_path / "corpus"
    root.mkdir()
    (root / "a.json").write_bytes(b"{\r\n  \"a\": 1\r\n}\r\n")
    (root / "b.jsonl").write_bytes(b"{\"b\": 2}\n")

    first = build_canonical_text_tree(root, ["b.jsonl", "a.json"])
    (root / "a.json").write_bytes(b"{\n  \"a\": 1\n}\n")
    second = build_canonical_text_tree(root, ["a.json", "b.jsonl"])

    assert first == second


def test_corpus_content_drift_blocks_preflight(tmp_path):
    source = json.loads(
        open(
            "data/laws/eval/rf15/fixtures/rf15_release_manifest.json",
            encoding="utf-8",
        ).read()
    )
    source["runtime_corpus"]["content_tree"]["sha256"] = "0" * 64
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(source), encoding="utf-8")

    report = build_report(path)

    assert report["decision"] == "rf15_release_preflight_blocked"
    assert "runtime_corpus_content_tree_mismatch" in report["errors"]
