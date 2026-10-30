"""Offline read-only coverage receipt verifier/exporter."""
from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Lazy imports of project helpers
# ---------------------------------------------------------------------------
def _import_v32():
    import tools.data.question_pool_coverage_execution_v3_2 as v32
    return v32

def _import_v34():
    import tools.data.question_pool_coverage_execution_v3_4 as v34
    return v34

def _import_manifest_verifier():
    try:
        from tools.data.question_pool_source_rebind import verify_manifest
    except Exception as exc:
        raise ImportError(f"manifest_verifier_import_failed:{exc}") from exc
    return verify_manifest

# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
def _sha(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()

def _sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def _read(path: Path) -> Any:
    return json.loads(path.read_bytes())

def _write(path: Path, obj: Any) -> str:
    data = json.dumps(obj, ensure_ascii=False, indent=2)
    path.write_text(data, encoding="utf-8")
    return _sha_text(data)

def _write_jsonl(path: Path, rows: list) -> str:
    lines = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)
    path.write_text(lines + "\n" if lines else "", encoding="utf-8")
    return _sha(path)

# ---------------------------------------------------------------------------
# reconstruct
# ---------------------------------------------------------------------------
EXPECTED_PACKETS = 102
EXPECTED_BODIES = 555
WIRE_MODEL = "gemini-3.8-flash-n"

def reconstruct(root: Path, package: Path, *, _min_packets: int = EXPECTED_PACKETS) -> dict:
    """Read and verify the execution package; return structured receipt data."""
    try:
        verify_manifest = _import_manifest_verifier()
    except Exception as exc:
        raise RuntimeError(f"fail_closed_manifest_verifier:{exc}") from exc

    issues = verify_manifest(root, package)
    if issues:
        raise RuntimeError(f"fail_closed_manifest_verify:{issues}")

    v32 = _import_v32()
    v34 = _import_v34()

    preflight = _read(package / "preflight.json")
    packets_meta = _read(package / "packets.json")
    inputs_meta = _read(package / "inputs.json")
    manifest = _read(package / "manifest.json")

    manifest_inputs = manifest.get("inputs") or {}
    for name, value in manifest_inputs.items():
        expected_sha = value.get("sha256") if isinstance(value, dict) else value
        raw_path_str = value.get("path", name) if isinstance(value, dict) else name
        p = Path(raw_path_str)
        if not p.is_absolute():
            p = root / raw_path_str
        if not p.is_file():
            raise FileNotFoundError(f"manifest_input_missing:{name}:{p}")
        if not expected_sha:
            raise ValueError(f"manifest_input_missing_hash:{name}")
        actual = _sha(p)
        if actual != expected_sha:
            raise ValueError(f"manifest_input_hash_mismatch:{name}:expected={expected_sha}:got={actual}")

    if not isinstance(inputs_meta, dict):
        raise ValueError("inputs_json_not_dict")
    inputs_keys = set(inputs_meta.keys())
    manifest_keys = set(manifest_inputs.keys())
    if inputs_keys != manifest_keys:
        raise ValueError(f"inputs_json_manifest_inputs_mismatch:inputs={inputs_keys}:manifest={manifest_keys}")
    for name in manifest_keys:
        m_val = manifest_inputs[name]
        m_sha = m_val.get("sha256") if isinstance(m_val, dict) else m_val
        i_val = inputs_meta[name]
        i_sha = i_val.get("sha256") if isinstance(i_val, dict) else i_val
        if not m_sha:
            raise ValueError(f"manifest_input_hash_missing:{name}")
        if not i_sha:
            raise ValueError(f"inputs_json_hash_missing:{name}")
        if m_sha != i_sha:
            raise ValueError(f"inputs_json_hash_mismatch:{name}:manifest={m_sha}:inputs_json={i_sha}")

    for name, value in (manifest.get("outputs") or {}).items():
        expected_sha = value.get("sha256") if isinstance(value, dict) else value
        raw_path_str = value.get("path", name) if isinstance(value, dict) else name
        p = Path(raw_path_str)
        if not p.is_absolute():
            p = package / raw_path_str
        if not p.is_file():
            raise FileNotFoundError(f"manifest_output_missing:{name}:{p}")
        if not expected_sha:
            raise ValueError(f"manifest_output_missing_hash:{name}")
        actual = _sha(p)
        if actual != expected_sha:
            raise ValueError(f"manifest_output_hash_mismatch:{name}:expected={expected_sha}:got={actual}")

    preflight_sha = _sha(package / "preflight.json")
    runtime_dir = package / "execution" / preflight_sha
    if not runtime_dir.is_dir():
        raise FileNotFoundError(f"runtime_dir_missing:{runtime_dir}")

    bulk_summary = _read(runtime_dir / "bulk-summary.json")
    state = _read(runtime_dir / "state.json")

    if not isinstance(bulk_summary, dict):
        raise ValueError("bulk_summary_not_dict")
    if bulk_summary.get("stop_reason") is not None:
        raise ValueError(f"bulk_summary_stop_reason_not_none:got={bulk_summary.get('stop_reason')}")
    processed = bulk_summary.get("processed")
    packets_total = bulk_summary.get("packets_total")
    if processed != _min_packets:
        raise ValueError(f"bulk_summary_processed_mismatch:expected={_min_packets}:got={processed}")
    if packets_total != _min_packets:
        raise ValueError(f"bulk_summary_packets_total_mismatch:expected={_min_packets}:got={packets_total}")

    raw_packets = packets_meta if isinstance(packets_meta, list) else packets_meta.get("packets", [])
    if len(raw_packets) != _min_packets:
        raise ValueError(f"packets_list_length_mismatch:expected={_min_packets}:got={len(raw_packets)}")
    packets_by_id: dict[str, dict] = {}
    for pkt in raw_packets:
        if not isinstance(pkt, dict):
            raise ValueError(f"packet_not_dict:{pkt}")
        pid = pkt.get("id")
        if pid is None:
            raise ValueError("packet_missing_id")
        if pid in packets_by_id:
            raise ValueError(f"duplicate_packet_id:{pid}")
        packets_by_id[pid] = pkt
    if len(packets_by_id) != _min_packets:
        raise ValueError(f"unique_packet_ids_mismatch:expected={_min_packets}:got={len(packets_by_id)}")

    if not isinstance(state, dict):
        raise ValueError("state_not_dict")
    attempts_list = state.get("attempts", [])
    seen_attempt_ids = set()
    for a in attempts_list:
        if not isinstance(a, dict):
            raise ValueError(f"attempt_not_dict:{a}")
        pid = a.get("packet_id")
        if pid is None:
            raise ValueError("attempt_missing_packet_id")
        if pid in seen_attempt_ids:
            raise ValueError(f"duplicate_attempt_packet_id:{pid}")
        seen_attempt_ids.add(pid)
    if len(seen_attempt_ids) != _min_packets:
        raise ValueError(f"attempt_count_mismatch:expected={_min_packets}:got={len(seen_attempt_ids)}")
    missing = set(packets_by_id.keys()) - seen_attempt_ids
    if missing:
        raise ValueError(f"missing_attempts_for_packets:{sorted(missing)}")
    unknown = seen_attempt_ids - set(packets_by_id.keys())
    if unknown:
        raise ValueError(f"unknown_attempt_packet_ids:{sorted(unknown)}")

    if "target_bodies" not in preflight:
        raise ValueError("preflight_missing_target_bodies")
    EXPECTED_BODIES = preflight["target_bodies"]

    actual_bodies = sum(
        len(pkt.get("bodies", pkt.get("source_bodies", [])))
        for pkt in packets_by_id.values()
    )
    if actual_bodies != EXPECTED_BODIES:
        raise ValueError(f"source_bodies_total_mismatch:expected={EXPECTED_BODIES}:got={actual_bodies}")

    budget_root = root / "reports" / "question-pool-semantic-review-v1"
    all_packet_objects = list(packets_by_id.values())
    attempts_by_pid = {a["packet_id"]: a for a in attempts_list}

    verified_attempts = []
    all_errors = []
    for pid, pkt in packets_by_id.items():
        attempt = attempts_by_pid[pid]
        result = verify_attempt(root, package, pkt, attempt, budget_root, all_packet_objects)
        errs = result.get("errors", [])
        if errs:
            all_errors.extend(errs)
        verified_attempts.append(result)

    if all_errors:
        raise RuntimeError(f"verify_attempt_errors:{all_errors}")

    api293_result = next((r for r in verified_attempts if r.get("is_api293") is True), None)
    top_level_recovered_data = None
    if api293_result is not None:
        saved = api293_result.get("_saved_record") or {}
        top_level_recovered_data = {
            "response": saved.get("recovered_response"),
            "provenance_field": "recovered_response",
            "sha256": saved.get("recovered_response_sha256"),
        }

    return {
        "preflight": preflight,
        "bulk_summary": bulk_summary,
        "state": state,
        "runtime_dir": str(runtime_dir),
        "packets": packets_by_id,
        "attempts": verified_attempts,
        "package_scope": True,
        "denominator": None,
        "recovered_data": top_level_recovered_data,
    }


def _verify_ordinary(root, package, packet, attempt, v32, v34) -> dict:
    errors = []
    try:
        raw = v32.verify_attempt(packet, attempt)
    except Exception as e:
        return {"packet_id": attempt.get("packet_id"), "errors": [str(e)], "raw": None}

    wire_path = Path(attempt["wire"])
    try:
        wire = _read(wire_path)
    except Exception as e:
        return {"packet_id": attempt.get("packet_id"), "errors": [f"wire_read_error:{e}"], "raw": raw}

    if not isinstance(wire, dict):
        return {"packet_id": attempt.get("packet_id"), "errors": ["wire_json_invalid"], "raw": raw}

    choices = wire.get("choices")
    content_string = None
    if not isinstance(choices, list) or len(choices) != 1:
        errors.append("wire_choices_not_len1")
    else:
        if choices[0].get("finish_reason") != "stop":
            errors.append("wire_finish_reason_not_stop")
        try:
            content_string = choices[0]["message"]["content"]
        except Exception:
            pass
        if not isinstance(content_string, str):
            errors.append("wire_content_absent")

    wire_model = wire.get("model", "")
    if wire_model != WIRE_MODEL:
        errors.append(f"wire_model_mismatch:{wire_model}")

    response = raw.get("response") if isinstance(raw, dict) else None

    if isinstance(content_string, str):
        try:
            reparsed = v32.parse_json_response(content_string)
        except Exception:
            reparsed = None
            errors.append("wire_content_parse_error")
        if reparsed is not None and response is not None:
            reparsed_sha = _sha_text(json.dumps(reparsed, ensure_ascii=False, sort_keys=True))
            raw_response_sha = _sha_text(json.dumps(response, ensure_ascii=False, sort_keys=True))
            if reparsed_sha != raw_response_sha:
                errors.append("wire_reparse_digest_mismatch")

    proj = v32.projection(packet)

    if isinstance(response, dict):
        disp_issues = validate_dispositions(packet, response)
        for issue in disp_issues:
            errors.append(f"{issue['issue']}:{issue['unit_id']}")

    return {
        "packet_id": attempt.get("packet_id"),
        "projection": proj,
        "raw": raw,
        "wire": wire,
        "errors": errors,
        "is_api293": False,
    }


def _verify_api293(root, package, packet, attempt, budget_root, all_packets, recovered_data, v32) -> dict:
    errors = []
    pid = attempt.get("packet_id")

    if attempt.get("packet_id") != packet.get("id"):
        errors.append("api293_packet_id_mismatch")

    attempt_hash = attempt.get("hash")
    if attempt_hash is not None:
        recomputed = v32.digest(attempt) if hasattr(v32, "digest") else None
        if recomputed is not None and recomputed != attempt_hash:
            errors.append("api293_attempt_hash_mismatch")

    for path_key, sha_key in (("raw", "raw_sha256"), ("request", "request_sha256"), ("wire", "wire_sha256")):
        if sha_key in attempt:
            raw_path_str = attempt.get(path_key)
            if raw_path_str:
                p = Path(raw_path_str)
                if not p.is_absolute():
                    p = package / raw_path_str
                if p.is_file():
                    actual = _sha(p)
                    if actual != attempt[sha_key]:
                        errors.append(f"api293_{sha_key}_changed")
                else:
                    errors.append(f"api293_{path_key}_file_missing")

    if recovered_data is None:
        errors.append("api293_recovered_data_missing")
        return {"packet_id": pid, "is_api293": True, "errors": errors, "raw": None, "response": None, "recovered_data": None, "usage": None}

    if attempt.get("packet_id") != recovered_data.get("packet_id"):
        errors.append("api293_attempt_recovered_packet_id_mismatch")
    if recovered_data.get("packet_id") != packet.get("id"):
        errors.append("api293_recovered_packet_id_packet_id_mismatch")
    attempt_psha = attempt.get("packet_sha256")
    recovered_psha = recovered_data.get("packet_sha256")
    if attempt_psha is None:
        errors.append("api293_attempt_packet_sha256_missing")
    if recovered_psha is None:
        errors.append("api293_recovered_packet_sha256_missing")
    if attempt_psha is not None and recovered_psha is not None and attempt_psha != recovered_psha:
        errors.append("api293_packet_sha256_mismatch_attempt_vs_recovered")
    _computed_psha = v32.digest(packet) if hasattr(v32, "digest") else None
    if _computed_psha is not None and recovered_psha is not None and _computed_psha != recovered_psha:
        errors.append("api293_packet_sha256_mismatch_computed_vs_recovered")
    if _computed_psha is not None and attempt_psha is not None and _computed_psha != attempt_psha:
        errors.append("api293_packet_sha256_mismatch_computed_vs_attempt")
    for _cross_key in ("raw", "request", "wire", "prompt_sha256", "raw_sha256", "request_sha256", "wire_sha256"):
        if _cross_key not in attempt:
            errors.append(f"api293_attempt_missing_key:{_cross_key}")
        if _cross_key not in recovered_data:
            errors.append(f"api293_recovered_missing_key:{_cross_key}")
        if _cross_key in attempt and _cross_key in recovered_data and attempt.get(_cross_key) != recovered_data.get(_cross_key):
            errors.append(f"api293_key_mismatch_attempt_vs_recovered:{_cross_key}")
    recovered_response = recovered_data.get("recovered_response")
    recovered_response_sha256 = recovered_data.get("recovered_response_sha256")

    if recovered_response is None:
        errors.append("api293_recovered_response_missing")
    if recovered_response_sha256 is None:
        errors.append("api293_recovered_response_sha256_missing")

    if recovered_response is not None and recovered_response_sha256 is not None:
        actual_sha = v32.digest(recovered_response) if hasattr(v32, "digest") else None
        if actual_sha is None:
            import hashlib, json as _json
            actual_sha = hashlib.sha256(_json.dumps(recovered_response, ensure_ascii=False, sort_keys=False).encode()).hexdigest()
        if actual_sha != recovered_response_sha256:
            errors.append("api293_recovered_response_sha256_mismatch")

    immutable_receipts = recovered_data.get("immutable_receipts")
    if not isinstance(immutable_receipts, dict):
        errors.append("api293_immutable_receipts_not_dict")

    requested_model = recovered_data.get("requested_model")
    actual_wire_model = recovered_data.get("actual_wire_model")
    if not requested_model:
        errors.append("api293_requested_model_missing")
    if not actual_wire_model:
        errors.append("api293_actual_wire_model_missing")

    finish_reason = recovered_data.get("finish_reason")
    if finish_reason != "stop":
        errors.append(f"api293_finish_reason_not_stop:got={finish_reason}")

    schema_validation_errors = recovered_data.get("schema_validation_errors", [])
    if schema_validation_errors:
        errors.append(f"api293_schema_validation_errors_nonempty:{schema_validation_errors}")

    raw_file_mutated = recovered_data.get("raw_file_mutated")
    if raw_file_mutated is not False:
        errors.append(f"api293_raw_file_mutated_not_false:got={raw_file_mutated}")

    usage = recovered_data.get("usage")

    fresh = None
    try:
        fresh = v32.recover_api293_control(root, budget_root, all_packets)
    except Exception as e:
        errors.append(f"api293_fresh_recovery_error:{e}")

    if fresh is not None and fresh != recovered_data:
        errors.append("api293_fresh_recovery_mismatch")

    top_level_recovered = {
        "response": recovered_response,
        "provenance_field": "recovered_response",
        "sha256": recovered_response_sha256,
    }

    return {
        "packet_id": pid,
        "is_api293": True,
        "errors": errors,
        "raw": None,
        "response": recovered_response,
        "recovered_data": top_level_recovered,
        "usage": usage,
        "_saved_record": recovered_data,
    }


# ---------------------------------------------------------------------------
# validate_dispositions
# ---------------------------------------------------------------------------
def validate_dispositions(packet: dict, response: dict) -> list[dict]:
    issues = []
    raw_dispositions = response.get("body_dispositions") if isinstance(response, dict) else None
    if not isinstance(raw_dispositions, list):
        return issues
    for disp in raw_dispositions:
        if not isinstance(disp, dict):
            continue
        uid = disp.get("source_unit_id")
        status = disp.get("status")
        if "reason" not in disp:
            issues.append({"unit_id": uid, "issue": "missing_reason_key"})
        elif disp["reason"] is None and status != "extracted":
            issues.append({"unit_id": uid, "issue": "null_reason_non_extracted"})
    return issues


# ---------------------------------------------------------------------------
# verify_attempt (public)
# ---------------------------------------------------------------------------
def verify_attempt(root: Path, package: Path, packet: dict, attempt: dict, budget_root: Path | None, all_packets: list) -> dict:
    v32 = _import_v32()
    v34 = _import_v34()
    original, adapted = v34._schema_adapter()
    try:
        v32.v2_validation = adapted
        is_api293 = attempt.get("recovered_from_wire") is True
        recovered_path = package / "recovered-control-api293.json"
        recovered_data = _read(recovered_path) if recovered_path.is_file() else None
        if is_api293:
            return _verify_api293(root, package, packet, attempt, budget_root, all_packets, recovered_data, v32)
        else:
            return _verify_ordinary(root, package, packet, attempt, v32, v34)
    finally:
        v32.v2_validation = original


# ---------------------------------------------------------------------------
# export
# ---------------------------------------------------------------------------
def export(root: Path, package: Path, output: Path) -> None:
    # Resolve paths
    root = root.resolve()
    package = package.resolve()
    output = output.resolve()
    if output == package or output.parts[:len(package.parts)] == package.parts:
        raise ValueError("output_inside_package")
    if output.exists():
        raise FileExistsError(f"output_dir_exists:{output}")

    data = reconstruct(root, package)
    v32 = _import_v32()

    packet_receipts = []
    units_silver = []
    body_dispositions = []
    source_bindings = []
    status_counts: dict[str, int] = {}
    classification_counts: dict[str, int] = {}
    model_counts: dict[str, int] = {}
    wire_model_counts: dict[str, int] = {}
    usage_reported = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "reasoning_tokens": 0}
    duplicate_facts: list[dict] = []
    seen_fact_hashes: dict[str, str] = {}
    total_units = 0
    total_bodies = 0
    all_errors: list = []

    runtime_dir = Path(data["runtime_dir"])
    state_attempts = data["state"].get("attempts", [])
    attempts_by_pid_raw = {a["packet_id"]: a for a in state_attempts}

    # Collect manifest inputs
    manifest_inputs: dict[str, dict] = {}
    def _add_input(p: Path):
        p = p.resolve()
        if p.is_file():
            manifest_inputs[str(p)] = {"path": str(p), "sha256": _sha(p)}
        else:
            all_errors.append(f"manifest_input_file_missing:{p}")

    for name in ("preflight.json", "packets.json", "inputs.json", "manifest.json"):
        _add_input(package / name)
    recovered_control = package / "recovered-control-api293.json"
    if recovered_control.is_file():
        _add_input(recovered_control)
    _add_input(runtime_dir / "state.json")
    _add_input(runtime_dir / "bulk-summary.json")

    # Add all attempt raw/request/wire files
    for a in state_attempts:
        for fk in ("raw", "request", "wire"):
            fv = a.get(fk)
            if fv:
                p = Path(fv)
                if not p.is_absolute():
                    p = package / fv
                _add_input(p)

    # Add package manifest inputs and sources
    pkg_manifest = _read(package / "manifest.json")
    for section in ("inputs", "sources"):
        for name, value in (pkg_manifest.get(section) or {}).items():
            raw_path_str = value.get("path", name) if isinstance(value, dict) else name
            p = Path(raw_path_str)
            if not p.is_absolute():
                p = root / raw_path_str
            _add_input(p)

    # Add this file
    _add_input(Path(__file__))

    # Build rows
    for attempt_result in data["attempts"]:
        pid = attempt_result["packet_id"]
        packet = data["packets"].get(pid, {})
        raw = attempt_result.get("raw")
        is_api293 = attempt_result.get("is_api293", False)
        proj = attempt_result.get("projection") or v32.projection(packet)
        orig_attempt = attempts_by_pid_raw.get(pid, {})

        # Determine actual wire model
        actual_wire_model = ""
        if is_api293:
            saved = attempt_result.get("_saved_record") or {}
            actual_wire_model = saved.get("actual_wire_model", "")
        else:
            wire_dict = attempt_result.get("wire")
            if isinstance(wire_dict, dict):
                actual_wire_model = wire_dict.get("model", "")

        # Usage: always load from wire file
        wire_path_str = orig_attempt.get("wire")
        if wire_path_str:
            wp = Path(wire_path_str)
            if not wp.is_absolute():
                wp = package / wire_path_str
            try:
                wire_file = _read(wp)
                if isinstance(wire_file, dict):
                    usage = wire_file.get("usage") or {}
                    for k in ("prompt_tokens", "completion_tokens", "total_tokens"):
                        usage_reported[k] += usage.get(k) or 0
                    details = usage.get("completion_tokens_details") or {}
                    usage_reported["reasoning_tokens"] += details.get("reasoning_tokens") or 0
            except Exception as e:
                all_errors.append(f"wire_usage_read_error:{pid}:{e}")

        # Count wire model per packet
        wire_model_counts[actual_wire_model] = wire_model_counts.get(actual_wire_model, 0) + 1

        # Packet receipt
        receipt_row = {
            "packet_id": pid,
            "projection_id": proj.get("id"),
            "source_hash": proj.get("source_hash"),
            "canonical_family": proj.get("canonical_family"),
            "is_api293": is_api293,
            "actual_wire_model": actual_wire_model,
            "raw_path": orig_attempt.get("raw"),
            "request_path": orig_attempt.get("request"),
            "wire_path": orig_attempt.get("wire"),
            "raw_sha256": orig_attempt.get("raw_sha256"),
            "request_sha256": orig_attempt.get("request_sha256"),
            "wire_sha256": orig_attempt.get("wire_sha256"),
            "errors": attempt_result.get("errors", []),
        }
        packet_receipts.append(receipt_row)

        # Response
        response = None
        if is_api293:
            response = attempt_result.get("response")
        elif isinstance(raw, dict):
            response = raw.get("response")

        # Projected bodies: unit_id=bN
        proj_bodies = proj.get("bodies", [])
        # Original packet bodies
        orig_bodies = packet.get("bodies", [])
        # Build alias map: bN -> original body
        alias_map: dict[str, dict] = {}
        orig_uid_map: dict[str, dict] = {}
        for i, (pb, ob) in enumerate(zip(proj_bodies, orig_bodies), 1):
            alias = f"b{i}"
            alias_map[alias] = ob
            orig_uid = ob.get("unit_id", alias)
            orig_uid_map[alias] = orig_uid

        total_bodies += len(alias_map)

        # Build source_bindings: one row per body regardless of extraction status
        for alias, ob in alias_map.items():
            orig_uid = orig_uid_map.get(alias, alias)
            body_text = ob.get("text", "")
            body_sha = ob.get("sha256") or ob.get("body_sha256", "")
            computed_sha = _sha_text(body_text)
            if body_sha and computed_sha != body_sha:
                all_errors.append(f"body_sha256_mismatch:{pid}:{alias}")
            source_bindings.append({
                "stable_unit_id": None,
                "packet_id": pid,
                "source_unit_id": orig_uid,
                "projected_source_unit_id": alias,
                "body_sha256": body_sha,
                "text": body_text,
                "source_records": ob.get("source_records") or [],
            })

        if response is None:
            continue

        # derive_body_quotes expects projected packet
        derived = v32.derive_body_quotes(proj, response)

        disps = derived.get("body_dispositions", []) if isinstance(derived, dict) else []
        disp_by_alias: dict[str, dict] = {}
        for disp in disps:
            if not isinstance(disp, dict):
                continue
            alias = disp.get("source_unit_id") or disp.get("unit_id")
            disp_by_alias[alias] = disp
            status = disp.get("status", "unknown")
            status_counts[status] = status_counts.get(status, 0) + 1
            orig_uid = orig_uid_map.get(alias, alias)
            body_dispositions.append({
                "packet_id": pid,
                "source_unit_id": orig_uid,
                "projected_source_unit_id": alias,
                "status": status,
                "reason": disp.get("reason"),
            })

        units = derived.get("units", []) if isinstance(derived, dict) else []
        for unit in units:
            if not isinstance(unit, dict):
                continue
            alias = unit.get("source_unit_id") or unit.get("unit_id", "")
            ob = alias_map.get(alias, {})
            orig_uid = orig_uid_map.get(alias, alias)
            body_text = ob.get("text", "")
            body_sha = ob.get("sha256") or ob.get("body_sha256", "")

            computed_sha = _sha_text(body_text)
            if body_sha and computed_sha != body_sha:
                all_errors.append(f"body_sha256_mismatch:{pid}:{alias}")
            sha_ok = (computed_sha == body_sha) if body_sha else None

            model_uid = unit.get("id") or unit.get("unit_id", "")
            fact_val = unit.get("fact") or unit.get("text") or ""
            fact_hash = _sha_text(json.dumps(fact_val, ensure_ascii=False))
            pkt_sha = proj.get("source_hash") or ""
            attempt_pkt_sha = orig_attempt.get("packet_sha256") or ""
            preflight_sha_val = _sha(package / "preflight.json")
            stable_uid = _sha_text(f"{pid}|{attempt_pkt_sha}|{preflight_sha_val}|{model_uid}|{fact_hash}")[:40]

            if stable_uid in seen_fact_hashes:
                all_errors.append(f"duplicate_stable_unit_id:{stable_uid}")
                duplicate_facts.append({"stable_uid": stable_uid, "duplicate_of": seen_fact_hashes[stable_uid]})
            else:
                seen_fact_hashes[stable_uid] = stable_uid

            classification = unit.get("classification") or unit.get("fact_type", "")
            classification_counts[classification] = classification_counts.get(classification, 0) + 1

            silver_row = {
                "stable_unit_id": stable_uid,
                "packet_id": pid,
                "source_unit_id": orig_uid,
                "projected_source_unit_id": alias,
                "model_unit_id": model_uid,
                "canonical_family": proj.get("canonical_family"),
                "body_sha256": body_sha,
                "body_sha256_verified": sha_ok,
                "text": body_text,
                "quote": unit.get("quote"),
                "model_quote_original": unit.get("model_quote_original"),
                "quote_provenance": unit.get("quote_provenance"),
                "fact": unit.get("fact"),
                "classification": classification,
                "road_domain": unit.get("road_domain"),
                "source_records": ob.get("source_records") or unit.get("source_records"),
                "model_fields": {k: v for k, v in unit.items()},
                "semantic_review_pending": True,
                "train_admitted": False,
            }
            units_silver.append(silver_row)
            total_units += 1

            # Update stable_unit_id in the corresponding source_binding row
            for sb in source_bindings:
                if sb["packet_id"] == pid and sb["projected_source_unit_id"] == alias and sb["stable_unit_id"] is None:
                    sb["stable_unit_id"] = stable_uid
                    break

    if all_errors:
        raise RuntimeError(f"export_errors:{all_errors}")

    # Write to temp sibling, then rename
    temp = output.parent / (output.name + ".tmp")
    if temp.exists():
        raise FileExistsError(f"temp_dir_already_exists:{temp}")
    temp.mkdir(parents=True, exist_ok=False)

    out_hashes: dict[str, str] = {}
    out_hashes["packet-receipts.jsonl"] = _write_jsonl(temp / "packet-receipts.jsonl", packet_receipts)
    out_hashes["units.silver.jsonl"] = _write_jsonl(temp / "units.silver.jsonl", units_silver)
    out_hashes["body-dispositions.jsonl"] = _write_jsonl(temp / "body-dispositions.jsonl", body_dispositions)
    out_hashes["source-bindings.jsonl"] = _write_jsonl(temp / "source-bindings.jsonl", source_bindings)

    summary = {
        "packets": len(data["packets"]),
        "bodies": total_bodies,
        "units": total_units,
        "status_counts": status_counts,
        "classification_counts": classification_counts,
        "model_counts": wire_model_counts,
        "duplicate_exact_facts": duplicate_facts,
        "usage_reported": usage_reported,
        "gate": "PASS_RECEIPT_SCHEMA_QUOTE_INTEGRITY_ONLY",
        "denominator": None,
        "semantic_denominator_verified": False,
        "train_admitted": False,
    }
    summary_path = temp / "summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    out_hashes["summary.json"] = _sha(summary_path)

    outputs_manifest = {k: {"path": k, "sha256": v} for k, v in out_hashes.items()}
    manifest_obj = {
        "inputs": manifest_inputs,
        "outputs": outputs_manifest,
        "sources": {},
    }
    (temp / "manifest.json").write_text(json.dumps(manifest_obj, ensure_ascii=False, indent=2), encoding="utf-8")

    verify_manifest = _import_manifest_verifier()
    issues = verify_manifest(root, temp)
    if issues:
        raise ValueError(f"manifest_verify_failed_temp:{issues}")

    temp.rename(output)

    verify_manifest = _import_manifest_verifier()
    issues = verify_manifest(root, output)
    if issues:
        raise ValueError(f"manifest_verify_failed_final:{issues}")



def _write_path(path: Path, obj: Any) -> Path:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
PRODUCTION_PACKAGE = "reports/question-pool-semantic-review-v1/coverage-full92-v11-execution-v3_4b"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--execution-package", default=PRODUCTION_PACKAGE)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path.cwd()
    package = Path(args.execution_package)
    if not package.is_absolute():
        package = root / package
    output = Path(args.output)
    if not output.is_absolute():
        output = root / output
    export(root, package, output)
    print(f"Exported to {output}")


if __name__ == "__main__":
    main()
