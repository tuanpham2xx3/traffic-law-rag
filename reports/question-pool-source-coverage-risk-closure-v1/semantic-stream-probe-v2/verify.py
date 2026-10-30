from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tools.data.question_pool_coverage_execution_v3_2 import parse_json_response
from tools.data.question_pool_campaign import sha

ROOT = Path.cwd()
OUT = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-stream-probe-v2"
RAW = ROOT / "reports/question-pool-semantic-review-v1/coverage-semantic-stream-probe-v2/raw"


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    pre = read(OUT / "preflight.json")
    receipt = read(OUT / "attempt-receipt.json")
    rid = receipt["request_id"]
    raw_path, wire_path, sse_path = (RAW / f"{rid}{suffix}" for suffix in (".json", ".wire.json", ".sse.raw"))
    for path in (raw_path, wire_path, sse_path):
        if not path.is_file() or receipt["files"].get(path.name) != sha(path):
            raise SystemExit("FAIL_FILE_MISSING_OR_HASH_DRIFT:" + path.name)
    result, wire = read(raw_path), read(wire_path)
    sse_bytes = sse_path.read_bytes()
    sse_hash = hashlib.sha256(sse_bytes).hexdigest()
    if result.get("ok") is not True or receipt.get("ok") is not True:
        raise SystemExit("FAIL_TRANSPORT_NOT_COMPLETE")
    if result.get("actual_model") != "gemini-3.8-flash-n" or wire.get("model") != "gemini-3.8-flash-n":
        raise SystemExit("FAIL_ACTUAL_MODEL_ALIAS")
    if result.get("finish_reason") != "stop" or wire.get("choices", [{}])[0].get("finish_reason") != "stop":
        raise SystemExit("FAIL_FINISH_REASON")
    reconstruction = wire.get("_stream_reconstruction", {})
    if reconstruction.get("raw_sse_sha256") != sse_hash or reconstruction.get("done_marker") is not True:
        raise SystemExit("FAIL_RAW_STREAM_BINDING_OR_TERMINATION")
    if b"data: [DONE]" not in sse_bytes:
        raise SystemExit("FAIL_DONE_MARKER_NOT_IN_RAW_STREAM")
    content = wire["choices"][0]["message"]["content"]
    parsed = parse_json_response(content)
    if parsed != result.get("response"):
        raise SystemExit("FAIL_RECONSTRUCTED_JSON_MISMATCH")
    body = read(OUT / "body.json")
    if body.get("id") != pre["selected_body"] or body.get("body_sha256") != pre["body_sha256"]:
        raise SystemExit("FAIL_SOURCE_BODY_BINDING")
    expected_ids = sorted(u["id"] for u in body["units"])
    returned = parsed.get("units")
    if not isinstance(returned, list) or sorted(x.get("id") for x in returned if isinstance(x, dict)) != expected_ids:
        raise SystemExit("FAIL_UNIT_IDS")
    bodies = parsed.get("bodies")
    if not isinstance(bodies, list) or [x.get("id") for x in bodies if isinstance(x, dict)] != [body["id"]]:
        raise SystemExit("FAIL_BODY_IDS")
    for verdict in returned:
        if verdict.get("verdict") == "supported":
            quote = verdict.get("evidence")
            if not isinstance(quote, str) or not quote or quote not in body["body"]:
                raise SystemExit("FAIL_EXACT_SOURCE_EVIDENCE")
    report = {
        "gate": "PASS_STREAM_TRANSPORT_AND_STRUCTURAL_SOURCE_BINDING_ONLY",
        "request_id": rid,
        "wire_model": wire["model"],
        "finish_reason": wire["choices"][0]["finish_reason"],
        "raw_sse_sha256": sse_hash,
        "done_marker": True,
        "unit_ids_exact": True,
        "body_id_exact": True,
        "supported_quotes_are_exact_substrings": True,
        "semantic_root_review": "PENDING",
        "coverage_promotion": False,
        "training_admitted": False,
    }
    (OUT / "transport-verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
