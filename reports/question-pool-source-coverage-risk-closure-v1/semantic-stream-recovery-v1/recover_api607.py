from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tools.data.question_pool_coverage_execution_v3_2 import parse_json_response
from tools.data.question_pool_campaign import sha

ROOT = Path.cwd()
SOURCE = ROOT / "reports/question-pool-semantic-review-v1/coverage-semantic-stream-probe-v2/raw"
PROBE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-stream-probe-v2"
OUT = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-stream-recovery-v1"


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if any((OUT / name).exists() for name in ("parsed-response.derived.json", "normalized-wire.derived.json", "root-review.json", "recovery-receipt.json")):
        raise SystemExit("immutable_recovery_exists_new_revision_required")
    request_path = next(SOURCE.glob("api-607-*.request.json"))
    failed_result_path = SOURCE / (request_path.name.removesuffix(".request.json") + ".json")
    sse_path = SOURCE / (request_path.name.removesuffix(".request.json") + ".sse.raw")
    request = read(request_path)
    preflight = read(PROBE / "preflight.json")
    body = read(PROBE / "body.json")
    prompt_bytes = request["prompt"].encode("utf-8")
    if hashlib.sha256(prompt_bytes).hexdigest() != request.get("prompt_sha256") or request.get("prompt_sha256") != preflight["prompt_sha256"]:
        raise SystemExit("STOP_PROMPT_HASH_MISMATCH")
    if request.get("model") != preflight["model"]:
        raise SystemExit("STOP_REQUESTED_MODEL_MISMATCH")
    raw = sse_path.read_bytes()
    text = raw.decode("utf-8", errors="strict")
    if not text.endswith("\n\n"):
        raise SystemExit("STOP_STREAM_NOT_CLEAN_EOF")
    models, finishes, contents, usage = set(), set(), [], {}
    for event in text.replace("\r\n", "\n").split("\n\n"):
        data = "\n".join(line[5:].lstrip() for line in event.split("\n") if line.startswith("data:"))
        if not data or data.strip() == "[DONE]":
            continue
        item = json.loads(data)
        if isinstance(item.get("model"), str):
            models.add(item["model"])
        if isinstance(item.get("usage"), dict):
            usage.update(item["usage"])
        for choice in item.get("choices", []):
            if isinstance(choice.get("finish_reason"), str):
                finishes.add(choice["finish_reason"])
            delta = choice.get("delta", {})
            if isinstance(delta, dict) and isinstance(delta.get("content"), str):
                contents.append(delta["content"])
    if models != {"gemini-3.8-flash-n"} or finishes != {"stop"}:
        raise SystemExit("STOP_MODEL_OR_COMPLETION_UNVERIFIED")
    content = "".join(contents).strip()
    parsed = parse_json_response(content)
    expected_unit_ids = {u["id"] for u in body["units"]}
    returned_units = parsed.get("units")
    returned_bodies = parsed.get("bodies")
    if not isinstance(returned_units, list) or {u.get("id") for u in returned_units if isinstance(u, dict)} != expected_unit_ids or len(returned_units) != len(expected_unit_ids):
        raise SystemExit("STOP_UNIT_IDS")
    if not isinstance(returned_bodies, list) or [b.get("id") for b in returned_bodies if isinstance(b, dict)] != [body["id"]] or len(returned_bodies) != 1:
        raise SystemExit("STOP_BODY_IDS")
    allowed_unit_verdicts = {"supported", "unsupported", "unresolved", "exclude_non_normative", "exclude_nonroad"}
    for verdict in returned_units:
        if verdict.get("verdict") not in allowed_unit_verdicts or not verdict.get("reason"):
            raise SystemExit("STOP_UNIT_SCHEMA")
        if any(type(verdict.get(k)) is not bool for k in ("actor_scope", "polarity_conditions_numbers", "enumeration_scope", "road_domain")):
            raise SystemExit("STOP_UNIT_BOOLEAN_SCHEMA")
        if verdict["verdict"] == "supported" and (not verdict.get("evidence") or verdict["evidence"] not in body["body"] or not all(verdict[k] is True for k in ("actor_scope", "polarity_conditions_numbers", "enumeration_scope", "road_domain"))):
            raise SystemExit("STOP_SUPPORTED_EVIDENCE_GATE")
    if returned_bodies[0].get("verdict") not in {"complete_local", "gap", "excluded_locator", "excluded_dependency", "excluded_non_normative", "unresolved"} or not returned_bodies[0].get("reason"):
        raise SystemExit("STOP_BODY_SCHEMA")

    stream_hash = sha(sse_path)
    wire = {
        "model": "gemini-3.8-flash-n",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
        "usage": usage,
        "_derived_from_sse": {"source_path": str(sse_path.relative_to(ROOT)), "source_sha256": stream_hash, "transformation": "concatenate choices[0].delta.content; ignore reasoning_content; parse exactly one outer json fence", "normal_eof": True, "done_marker_present": False},
    }
    review = {
        "reviewer": "Codex /root",
        "verdict": "PASS_SOURCE_RELATIVE_SUPPORT_FOR_THIS_ONE_UNIT",
        "reason": "The returned evidence is an exact substring of the supplied body. The fact matches point 3(d); Article 54 heading is used only to scope this clause to expressways, not to supply missing obligations. complete_local is local to this supplied body and does not certify the whole Article or corpus.",
        "limitations": ["No current-law validity certification", "No whole-corpus denominator", "No TRAIN admission", "One body only; Silver coverage evidence"],
    }
    recovered = OUT / "parsed-response.derived.json"
    wire_path = OUT / "normalized-wire.derived.json"
    review_path = OUT / "root-review.json"
    recovered.write_text(json.dumps(parsed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")
    wire_path.write_text(json.dumps(wire, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")
    review_path.write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")
    receipt = {
        "revision": "semantic-stream-recovery-v1",
        "request_id": request_path.name.removesuffix(".request.json"),
        "request_path": str(request_path.relative_to(ROOT)),
        "request_sha256": sha(request_path),
        "failed_client_result_path": str(failed_result_path.relative_to(ROOT)),
        "failed_client_result_sha256": sha(failed_result_path),
        "source_sse_path": str(sse_path.relative_to(ROOT)),
        "source_sse_sha256": stream_hash,
        "requested_model": request["model"],
        "verified_wire_model": "gemini-3.8-flash-n",
        "finish_reason": "stop",
        "done_marker_present": False,
        "normal_eof": True,
        "prompt_sha256": request["prompt_sha256"],
        "body_id": body["id"],
        "body_sha256": body["body_sha256"],
        "unit_ids": sorted(expected_unit_ids),
        "parsed_response_sha256": sha(recovered),
        "normalized_wire_sha256": sha(wire_path),
        "root_review_sha256": sha(review_path),
        "reported_usage": usage,
        "transformation": "Derived immutable reconstruction; original request, client result, partial-normalization state, and exact SSE bytes remain unchanged.",
        "semantic_verdict": review["verdict"],
        "coverage_promotion": False,
        "training_admitted": False,
    }
    (OUT / "recovery-receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")
    print(json.dumps({"gate": "PASS_DERIVED_RESPONSE_RECOVERY_AND_ONE_BODY_ROOT_REVIEW", **{k: receipt[k] for k in ("request_id", "source_sse_sha256", "verified_wire_model", "finish_reason", "done_marker_present", "normal_eof", "body_id", "unit_ids", "reported_usage", "semantic_verdict", "coverage_promotion", "training_admitted")}}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
