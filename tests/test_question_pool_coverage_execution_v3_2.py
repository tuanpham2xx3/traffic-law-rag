import hashlib
import json

import pytest

from tools.data import question_pool_coverage_execution_v3_2 as coverage


def test_parse_json_accepts_single_outer_json_fence():
    assert coverage.parse_json_response('```json\n{"ok": true}\n```') == {"ok": True}


@pytest.mark.parametrize(
    "content",
    [
        "```json\n{not json}\n```",
        "preamble\n```json\n{}\n```",
        "```json\n{}\n```\ntrailing text",
        "```python\n{}\n```",
    ],
)
def test_parse_json_rejects_malformed_or_ambiguous_fences(content):
    with pytest.raises(ValueError, match="invalid_json_response"):
        coverage.parse_json_response(content)


def test_attempt_construction_binds_receipt_hashes_without_name_error(tmp_path):
    packet = {"id": "case-1", "canonical_family": "law::dieu_1"}
    raw = {"ok": False, "model": coverage.MODEL, "error": "JSONDecodeError"}
    request = {"model": coverage.MODEL, "prompt": "exact prompt", "prompt_sha256": hashlib.sha256(b"exact prompt").hexdigest()}
    wire = {"model": "gemini-3.8-flash-n", "choices": []}
    raw_path = tmp_path / "attempt.json"
    request_path = tmp_path / "attempt.request.json"
    wire_path = tmp_path / "attempt.wire.json"
    raw_path.write_text(json.dumps(raw), encoding="utf-8")
    request_path.write_text(json.dumps(request), encoding="utf-8")
    wire_path.write_text(json.dumps(wire), encoding="utf-8")

    attempt = coverage._attempt_record(packet, raw_path, request_path, wire_path, ["parser_recovery_pending"])

    assert attempt["packet_id"] == "case-1"
    assert attempt["raw_sha256"] == hashlib.sha256(raw_path.read_bytes()).hexdigest()
    assert attempt["request_sha256"] == hashlib.sha256(request_path.read_bytes()).hexdigest()
    assert attempt["wire_sha256"] == hashlib.sha256(wire_path.read_bytes()).hexdigest()
    assert attempt["provider_error"] == "JSONDecodeError"
    assert attempt["disposition"] == "unlabeled"


def test_authorized_nd39_split_uses_two_exact_source_spans():
    source = (
        "1. Bến xe, bãi đỗ xe, trạm dừng nghỉ được quy định như sau:\n\n"
        "b) Bãi đỗ xe được xây dựng phù hợp với nhu cầu đỗ xe tại các khu vực trong đô thị. "
        "Bãi đỗ xe gồm: bãi đỗ xe tải; bãi đỗ xe khách, xe con; bãi đỗ xe dùng cho nhiều loại xe;"
    )
    packet = {
        "canonical_family": "LAW-DUONGBO-2024::dieu_39",
        "bodies": [{"unit_id": "sourcebody:x", "text": "heading"}, {"unit_id": "sourcebody:y", "text": source}],
    }
    response = {"units": [{"id": "p2", "source_unit_id": "b2", "fact": "Bãi đỗ xe được xây phù hợp; bao gồm các loại xe."}]}

    normalized, record = coverage.apply_authorized_nd39_split(packet, response)

    assert [u["id"] for u in normalized["units"]] == ["p2a", "p2b"]
    assert normalized["units"][0]["fact"] == "Bãi đỗ xe được xây dựng phù hợp với nhu cầu đỗ xe tại các khu vực trong đô thị."
    assert normalized["units"][1]["fact"] == "Bãi đỗ xe gồm: bãi đỗ xe tải; bãi đỗ xe khách, xe con; bãi đỗ xe dùng cho nhiều loại xe;"
    assert record["reviewer"] == "Codex /root"
    assert response["units"][0]["id"] == "p2"  # source-derived input remains untouched

