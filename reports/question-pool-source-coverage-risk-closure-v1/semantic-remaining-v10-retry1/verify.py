from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path.cwd()
OUT = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10-retry1"
RAW = ROOT / "reports/question-pool-semantic-review-v1/coverage-semantic-risk-v7/raw"


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def sha(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def hbytes(value: bytes):
    return hashlib.sha256(value).hexdigest()


packets = rows(OUT / "packets.jsonl")
by_batch = {x["batch"]: x for x in packets}
attempt_path = OUT / "attempts.jsonl"
attempts = rows(attempt_path) if attempt_path.exists() else []
unit_out, body_out, errors = [], [], []
for packet in packets:
    for body in packet["bodies"]:
        if hbytes(body["body"].encode("utf-8")) != body["body_sha256"]:
            errors.append({"batch": packet["batch"], "issues": ["source_body_hash:" + body["id"]]})

for attempt in attempts:
    packet = by_batch.get(attempt.get("batch"))
    issues = []
    if packet is None:
        errors.append({"batch": attempt.get("batch"), "issues": ["unknown_batch"]})
        continue
    raw_path = Path(attempt["raw"])
    raw = read(raw_path) if raw_path.is_file() else {}
    wire_path = raw_path.with_suffix(".wire.json")
    request_path = raw_path.with_suffix(".request.json")
    sse_path = raw_path.with_suffix(".sse.raw")
    wire = read(wire_path) if wire_path.is_file() else {}
    request = read(request_path) if request_path.is_file() else {}
    if not raw_path.is_file() or sha(raw_path) != attempt.get("raw_sha256"):
        issues.append("raw_hash")
    if attempt.get("packet_sha256") != packet["packet_sha256"]:
        issues.append("packet_hash_receipt")
    if attempt.get("prompt_sha256") != packet["prompt_sha256"]:
        issues.append("prompt_hash_receipt")
    if request.get("prompt_sha256") != packet["prompt_sha256"] or hbytes(request.get("prompt", "").encode("utf-8")) != packet["prompt_sha256"]:
        issues.append("request_prompt_hash")
    if hbytes(json.dumps(packet["bodies"], ensure_ascii=False, sort_keys=True).encode("utf-8")) != packet["packet_sha256"]:
        issues.append("packet_payload_hash")
    if raw.get("ok") is not True or attempt.get("ok") is not True:
        issues.append("response_not_ok")
    choices = wire.get("choices", [])
    if wire.get("model") != "gemini-3.8-flash-n" or len(choices) != 1 or choices[0].get("finish_reason") != "stop":
        issues.append("wire_identity_or_completion")
    if not sse_path.is_file():
        issues.append("raw_sse_missing")
    else:
        sse_sha = sha(sse_path)
        rec = wire.get("_stream_reconstruction", {})
        if rec.get("raw_sse_sha256") != sse_sha or rec.get("normal_eof") is not True:
            issues.append("stream_raw_binding")
        if rec.get("done_marker") is not True and choices and choices[0].get("finish_reason") != "stop":
            issues.append("stream_termination")
    response = raw.get("response") if isinstance(raw.get("response"), dict) else {}
    if not isinstance(raw.get("response"), dict):
        issues.append("missing_json_response")
    expected_units = {u["id"]: b for b in packet["bodies"] for u in b["units"]}
    expected_bodies = {b["id"]: b for b in packet["bodies"]}
    units = response.get("units", [])
    bodies = response.get("bodies", [])
    if not isinstance(units, list) or Counter(x.get("id") for x in units if isinstance(x, dict)) != Counter(expected_units):
        issues.append("unit_ids")
    if not isinstance(bodies, list) or Counter(x.get("id") for x in bodies if isinstance(x, dict)) != Counter(expected_bodies):
        issues.append("body_ids")
    for unit in units if isinstance(units, list) else []:
        if not isinstance(unit, dict) or unit.get("id") not in expected_units:
            continue
        valid = bool(unit.get("reason")) and unit.get("verdict") in {"supported", "unsupported", "unresolved", "exclude_non_normative", "exclude_nonroad"}
        valid = valid and all(type(unit.get(k)) is bool for k in ("actor_scope", "polarity_conditions_numbers", "enumeration_scope", "road_domain"))
        if unit.get("verdict") == "supported":
            valid = valid and bool(unit.get("evidence")) and unit["evidence"] in expected_units[unit["id"]]["body"] and all(unit.get(k) is True for k in ("actor_scope", "polarity_conditions_numbers", "enumeration_scope", "road_domain"))
        if not valid:
            issues.append("invalid_unit:" + str(unit.get("id")))
    for body_verdict in bodies if isinstance(bodies, list) else []:
        if not isinstance(body_verdict, dict) or body_verdict.get("verdict") not in {"complete_local", "gap", "excluded_locator", "excluded_dependency", "excluded_non_normative", "unresolved"} or not body_verdict.get("reason"):
            issues.append("invalid_body:" + str(body_verdict.get("id") if isinstance(body_verdict, dict) else "not_object"))
    valid_receipt = not issues
    if issues:
        errors.append({"batch": attempt.get("batch"), "issues": sorted(set(issues))})
    for unit in units if isinstance(units, list) else []:
        if isinstance(unit, dict):
            unit_out.append({**unit, "batch": attempt["batch"], "schema_valid": valid_receipt, "verdict_effective": unit.get("verdict") if valid_receipt else "unresolved_receipt_invalid", "raw": str(raw_path.relative_to(ROOT)), "raw_sha256": attempt.get("raw_sha256"), "packet_sha256": packet["packet_sha256"], "reviewer": "9router/ag/gemini-3.8-flash-high; wire=gemini-3.8-flash-n", "train_admitted": False})
    for body_verdict in bodies if isinstance(bodies, list) else []:
        if isinstance(body_verdict, dict):
            body_out.append({**body_verdict, "batch": attempt["batch"], "schema_valid": valid_receipt, "verdict_effective": body_verdict.get("verdict") if valid_receipt else "unresolved_receipt_invalid", "reviewer": "9router/ag/gemini-3.8-flash-high; wire=gemini-3.8-flash-n", "train_admitted": False})

seen_units = {x.get("id") for x in unit_out}
seen_bodies = {x.get("id") for x in body_out}
for packet in packets:
    for body in packet["bodies"]:
        if body["id"] not in seen_bodies:
            body_out.append({"id": body["id"], "verdict_effective": "unreviewed_blocked", "train_admitted": False})
        for unit in body["units"]:
            if unit["id"] not in seen_units:
                unit_out.append({"id": unit["id"], "verdict_effective": "unreviewed_blocked", "train_admitted": False})

for name, items in (("unit-verdicts.jsonl", unit_out), ("body-verdicts.jsonl", body_out)):
    (OUT / name).write_bytes("".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in items).encode("utf-8"))
summary = {
    "revision": "semantic-remaining-v10-retry1", "attempts": len(attempts), "planned_calls": len(packets),
    "remaining_units": len(unit_out), "remaining_bodies": len(body_out),
    "unit_verdicts": dict(Counter(x.get("verdict_effective") for x in unit_out)),
    "body_verdicts": dict(Counter(x.get("verdict_effective") for x in body_out)), "errors": errors,
    "all_v7_bodies_semantically_reviewed": len(attempts) == len(packets) and not errors,
    "whole_corpus_denominator_verified": False, "train_admitted": False, "dataset_promotion": False,
    "gate": "PASS_V7_BOUNDED_SEMANTIC_REVIEW_WITH_GAPS" if len(attempts) == len(packets) and not errors else "BLOCKED_PENDING_OR_INVALID_SEMANTIC_RECEIPTS",
}
(OUT / "coverage-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")
print(json.dumps(summary, ensure_ascii=False))
