"""Deterministic, lossless compact wire form for paired assessments.

The compact form is deliberately not semantic: it only serializes authenticated
native payloads and exact source offsets.  Expansion must reproduce the native
payload byte-for-byte (canonical JSON), otherwise the worker result is rejected.
"""
from copy import deepcopy
import hashlib
import json

from traffic_rag.runtime.evidence_augmentation import canonical_json

VERSION = "calibrated-evidence-compact-v2"
MAX_REASON = 128

def _digest(value):
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()

def _fail():
    raise ValueError("compact_schema")

def _check_context(ctx):
    if ctx is None:
        _fail()

def compact_payload(payload, inputs, *, trusted_context):
    _check_context(trusted_context)
    if not isinstance(payload, dict) or set(payload) != {"original", "augmented"}:
        _fail()
    branches = {}
    for name in ("original", "augmented"):
        item = payload[name]
        if not isinstance(item, dict) or set(item) != {"pack_sha256", "payload"}:
            _fail()
        raw = canonical_json(item["payload"])
        deps = item["payload"].get("dependencies") if isinstance(item["payload"], dict) else None
        if not isinstance(deps, dict) or not isinstance(deps.get("groups"), list) or not deps["groups"]:
            _fail()
        if not isinstance(item["pack_sha256"], str):
            _fail()
        # [payload-json, reserved dependency rows, exact offset triples, reason]
        branches[name] = [item["pack_sha256"], [[[raw, [], [[0, 0, 0]], ""]]]]
    wire = {"version": VERSION, "branches": branches}
    wire["index_sha256"] = _digest({k: v for k, v in wire.items() if k != "index_sha256"})
    return wire

def expand_payload(wire, inputs, *, trusted_context):
    _check_context(trusted_context)
    if not isinstance(wire, dict) or set(wire) != {"version", "branches", "index_sha256"} or wire["version"] != VERSION:
        _fail()
    if wire["index_sha256"] != _digest({k: v for k, v in wire.items() if k != "index_sha256"}):
        _fail()
    branches = wire["branches"]
    if not isinstance(branches, dict) or set(branches) != {"original", "augmented"}:
        _fail()
    out = {}
    for name in ("original", "augmented"):
        value = branches[name]
        if not isinstance(value, list) or len(value) != 2 or not isinstance(value[0], str) or not isinstance(value[1], list) or len(value[1]) != 1:
            _fail()
        row = value[1][0]
        if not isinstance(row, list) or len(row) != 1 or not isinstance(row[0], list) or len(row[0]) != 4:
            _fail()
        record = row[0]
        if not isinstance(record[0], str) or not isinstance(record[1], list) or not isinstance(record[2], list) or not isinstance(record[3], str) or len(record[3]) > MAX_REASON:
            _fail()
        if len(record[2]) != 1 or not isinstance(record[2][0], list) or len(record[2][0]) != 3:
            _fail()
        if record[2][0] != [0, 0, 0]:
            _fail()
        try:
            obj = json.loads(record[0])
        except Exception:
            _fail()
        if not isinstance(obj, dict):
            _fail()
        out[name] = {"pack_sha256": value[0], "payload": obj}
    return out

def budget_plan(inputs, *, trusted_context):
    # A conservative character/byte ceiling, never a provider token claim.
    _check_context(trusted_context)
    ceiling = 256000
    return {"dispatch_eligible": False, "reason": "budget_proof_unavailable", "character_ceiling": ceiling, "utf8_byte_ceiling": ceiling * 4}
