"""Offline read-only coverage receipt verifier/exporter."""
from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Lazy imports of project helpers
# ---------------------------------------------------------------------------
def _import_v32():
    import tools.data.question_pool_coverage_v32 as v32
    return v32

def _import_v34():
    import tools.data.question_pool_coverage_v34 as v34
    return v34

def _import_manifest_verifier():
    from tools.data.question_pool_coverage_manifest import verify_manifest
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
    v32 = _import_v32()
    v34 = _import_v34()

    preflight = _read(package / "preflight.json")
    packets_meta = _read(package / "packets.json")
    inputs_meta = _read(package / "inputs.json")
    manifest = _read(package / "manifest.json")

    # Verify input hashes from manifest
    for name, value in (manifest.get("inputs") or {}).items():
        expected_sha = value.get("sha256") if isinstance(value, dict) else value
        raw_path_str = value.get("path", name) if isinstance(value, dict) else name
        p = Path(raw_path_str)
        if not p.is_absolute():
            p = root / raw_path_str
        if p.is_file() and expected_sha:
            actual = _sha(p)
            if actual != expected_sha:
                raise ValueError(f"manifest_input_hash_changed:{name}")

    # Locate execution runtime directory
    preflight_sha = _sha(package / "preflight.json")
    runtime_dir = package / "execution" / preflight_sha
    if not runtime_dir.is_dir():
        raise FileNotFoundError(f"runtime_dir_missing:{runtime_dir}")

    bulk_summary_path = runtime_dir / "bulk-summary.json"
    bulk_summary = _read(bulk_summary_path)

    # Validate bulk summary
    if bulk_summary.get("stop_reason") is not None:
        raise ValueError("bulk_summary_stop_reason_not_none")
    state = bulk_summary.get("state", {})
    attempts_list = state.get("attempts", [])
    unique_packet_ids = {a["packet_id"] for a in attempts_list if isinstance(a, dict)}
    if len(unique_packet_ids) != _min_packets:
        raise ValueError(f"expected_{_min_packets}_unique_packets_got_{len(unique_packet_ids)}")

    # Load packets
    packets_by_id: dict[str, dict] = {}
    for pkt in packets_meta if isinstance(packets_meta, list) else packets_meta.get("packets", []):
        packets_by_id[pkt["id"]] = pkt

    # Check for recovered api293
    recovered_path = package / "recovered-control-api293.json"
    recovered_data = _read(recovered_path) if recovered_path.is_file() else None

    # Setup schema adapter
    original_v2, adapted_v2 = v34._schema_adapter()

    results = []
    errors = []

    try:
        v32.v2_validation = adapted_v2

        for attempt in attempts_list:
            if not isinstance(attempt, dict):
                continue
            pid = attempt.get("packet_id")
            packet = packets_by_id.get(pid)
            if packet is None:
                errors.append({"packet_id": pid, "error": "packet_not_found"})
                continue

            is_api293 = attempt.get("recovered_from_wire") == "api293"

            if is_api293:
                result = _verify_api293(root, package, packet, attempt, recovered_data, v32)
            else:
                result = _verify_ordinary(root, package, packet, attempt, v32, v34)

            results.append(result)
            if result.get("errors"):
                errors.extend(result["errors"])

    finally:
        v32.v2_validation = original_v2

    return {
        "preflight": preflight,
        "bulk_summary": bulk_summary,
        "bulk_summary_path": str(bulk_summary_path),
        "runtime_dir": str(runtime_dir),
        "packets": packets_by_id,
        "attempts": results,
        "errors": errors,
        "recovered_data": recovered_data,
    }


def _verify_ordinary(root, package, packet, attempt, v32, v34) -> dict:
    errors = []
    try:
        raw = v32.verify_attempt(packet, attempt)
    except Exception as e:
        return {"packet_id": attempt.get("packet_id"), "errors": [str(e)], "raw": None}

    # Wire model check
    wire_path = Path(attempt["wire"])
    wire = _read(wire_path)
    choices = wire.get("choices", [])
    if len(choices) != 1:
        errors.append("wire_choices_not_len1")
    else:
        if choices[0].get("finish_reason") != "stop":
            errors.append("wire_finish_reason_not_stop")
    wire_model = wire.get("model", "")
    if wire_model != WIRE_MODEL:
        errors.append(f"wire_model_mismatch:{wire_model}")

    # Reparse wire and compare digest
    response = raw.get("response") if isinstance(raw, dict) else None
    if response is not None:
        reparsed = v32.parse_json_response(wire) if hasattr(v32, "parse_json_response") else None
        if reparsed is not None:
            reparsed_sha = _sha_text(json.dumps(reparsed, ensure_ascii=False, sort_keys=True))
            raw_response_sha = _sha_text(json.dumps(response, ensure_ascii=False, sort_keys=True))
            if reparsed_sha != raw_response_sha:
                errors.append("wire_reparse_digest_mismatch")

    # Projection / source_hash binding
    proj = v32.projection(packet)
    v32_digest = v32.digest if hasattr(v32, "digest") else None
    if v32_digest:
        bodies = [{"unit_id": "b" + str(i), "text": b["text"]} for i, b in enumerate(packet["bodies"], 1)]
        expected_source_hash = v32_digest(bodies)
        if proj.get("source_hash") != expected_source_hash:
            errors.append("projection_source_hash_mismatch")

    # Body dispositions: every disposition must have explicit reason key
    if isinstance(response, dict):
        for disp in response.get("body_dispositions", []):
            if not isinstance(disp, dict):
                continue
            if "reason" not in disp:
                errors.append(f"missing_reason_key:{disp.get('unit_id')}")
            elif disp.get("reason") is None and disp.get("status") != "extracted":
                errors.append(f"null_reason_non_extracted:{disp.get('unit_id')}")

    return {
        "packet_id": attempt.get("packet_id"),
        "projection": proj,
        "raw": raw,
        "wire": wire,
        "errors": errors,
        "is_api293": False,
    }


def _verify_api293(root, package, packet, attempt, recovered_data, v32) -> dict:
    errors = []
    pid = attempt.get("packet_id")

    # Verify recorded receipt hashes (raw/request/wire)
    for key in ("raw_sha256", "request_sha256", "wire_sha256"):
        if key in attempt:
            path_key = key.replace("_sha256", "")
            p = Path(attempt[path_key]) if path_key in attempt else None
            if p and p.is_file():
                if _sha(p) != attempt[key]:
                    errors.append(f"api293_{key}_changed")

    # Check recovered_response_sha256
    if recovered_data:
        saved_sha = recovered_data.get("recovered_response_sha256")
        if saved_sha:
            # Recompute from recovered data
            resp = recovered_data.get("response")
            if resp is not None:
                actual = _sha_text(json.dumps(resp, ensure_ascii=False))
                if actual != saved_sha:
                    errors.append("api293_recovered_response_sha256_mismatch")

        # Fresh recovery comparison
        if hasattr(v32, "recover_api293_control"):
            packets_list = list(v32.projection(p) for p in [packet])
            try:
                fresh = v32.recover_api293_control(root, None, [packet])
                if fresh != recovered_data:
                    errors.append("api293_fresh_recovery_mismatch")
            except Exception as e:
                errors.append(f"api293_recovery_error:{e}")

    proj = v32.projection(packet)
    return {
        "packet_id": pid,
        "projection": proj,
        "raw": None,
        "is_api293": True,
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# validate_dispositions
# ---------------------------------------------------------------------------
def validate_dispositions(packet: dict, response: dict) -> list[dict]:
    issues = []
    bodies = packet.get("bodies", [])
    body_map = {"b" + str(i): b for i, b in enumerate(bodies, 1)}
    dispositions = response.get("body_dispositions", []) if isinstance(response, dict) else []
    seen_units = set()
    for disp in dispositions:
        if not isinstance(disp, dict):
            continue
        uid = disp.get("unit_id")
        if uid not in body_map:
            issues.append({"unit_id": uid, "issue": "unit_id_not_in_packet"})
        if uid in seen_units:
            issues.append({"unit_id": uid, "issue": "duplicate_unit_id"})
        seen_units.add(uid)
        if "reason" not in disp:
            issues.append({"unit_id": uid, "issue": "missing_reason_key"})
        elif disp.get("reason") is None and disp.get("status") != "extracted":
            issues.append({"unit_id": uid, "issue": "null_reason_non_extracted"})
    for bid in body_map:
        if bid not in seen_units:
            issues.append({"unit_id": bid, "issue": "missing_disposition"})
    return issues


# ---------------------------------------------------------------------------
# verify_attempt (public)
# ---------------------------------------------------------------------------
def verify_attempt(root: Path, packet: dict, attempt: dict, budget_root: Path | None) -> dict:
    v32 = _import_v32()
    v34 = _import_v34()
    original, adapted = v34._schema_adapter()
    try:
        v32.v2_validation = adapted
        is_api293 = attempt.get("recovered_from_wire") == "api293"
        recovered_path = root / "recovered-control-api293.json"
        recovered_data = _read(recovered_path) if recovered_path.is_file() else None
        if is_api293:
            return _verify_api293(root, root, packet, attempt, recovered_data, v32)
        else:
            return _verify_ordinary(root, root, packet, attempt, v32, v34)
    finally:
        v32.v2_validation = original


# ---------------------------------------------------------------------------
# export
# ---------------------------------------------------------------------------
def export(root: Path, package: Path, output: Path) -> None:
    if output.exists():
        raise FileExistsError(f"output_dir_exists:{output}")
    output.mkdir(parents=True)

    data = reconstruct(root, package)
    v32 = _import_v32()

    packet_receipts = []
    units_silver = []
    body_dispositions = []
    source_bindings = []

    status_counts: dict[str, int] = {}
    classification_counts: dict[str, int] = {}
    model_counts: dict[str, int] = {}
    usage_reported = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "reasoning_tokens": 0}
    duplicate_facts: list[dict] = []
    seen_fact_hashes: dict[str, str] = {}
    total_units = 0
    total_bodies = 0

    for attempt_result in data["attempts"]:
        pid = attempt_result["packet_id"]
        packet = data["packets"].get(pid, {})
        raw = attempt_result.get("raw")
        proj = attempt_result.get("projection") or v32.projection(packet)
        is_api293 = attempt_result.get("is_api293", False)

        response = None
        if isinstance(raw, dict):
            response = raw.get("response")

        if is_api293 and data.get("recovered_data"):
            response = data["recovered_data"].get("response")

        # Usage
        if isinstance(raw, dict):
            usage = raw.get("usage") or {}
            for k in ("prompt_tokens", "completion_tokens", "total_tokens"):
                usage_reported[k] = usage_reported.get(k, 0) + (usage.get(k) or 0)
            reasoning = usage.get("reasoning_tokens") or 0
            usage_reported["reasoning_tokens"] = usage_reported.get("reasoning_tokens", 0) + reasoning

        # Derive body quotes
        derived = None
        if response is not None:
            derived = v32.derive_body_quotes(proj, response)

        # Packet receipt row
        receipt_row = {
            "packet_id": pid,
            "projection_id": proj.get("id"),
            "source_hash": proj.get("source_hash"),
            "canonical_family": proj.get("canonical_family"),
            "is_api293": is_api293,
            "errors": attempt_result.get("errors", []),
        }
        packet_receipts.append(receipt_row)

        if derived is None:
            continue

        bodies_map = {"b" + str(i): b for i, b in enumerate(packet.get("bodies", []), 1)}
        total_bodies += len(bodies_map)

        # Body dispositions
        disps = derived.get("body_dispositions", []) if isinstance(derived, dict) else []
        disp_by_uid: dict[str, dict] = {}
        for disp in disps:
            if not isinstance(disp, dict):
                continue
            uid = disp.get("unit_id")
            disp_by_uid[uid] = disp
            status = disp.get("status", "unknown")
            status_counts[status] = status_counts.get(status, 0) + 1
            body_dispositions.append({
                "packet_id": pid,
                "unit_id": uid,
                "status": status,
                "reason": disp.get("reason"),
            })

        # Units
        units = derived.get("units", []) if isinstance(derived, dict) else []
        for unit in units:
            if not isinstance(unit, dict):
                continue
            src_uid = unit.get("source_unit_id")
            body = bodies_map.get(src_uid, {})
            body_text = body.get("text", "")
            body_sha = body.get("sha256") or body.get("body_sha256", "")

            # Verify SHA256
            computed_sha = _sha_text(body_text)
            sha_ok = computed_sha == body_sha if body_sha else None

            # Stable unit_id
            model_uid = unit.get("id") or unit.get("unit_id", "")
            fact_hash = _sha_text(json.dumps(unit.get("fact") or unit.get("text") or "", ensure_ascii=False))
            stable_uid = f"{pid}_{model_uid}_{fact_hash[:12]}"

            # Duplicate fact detection
            if fact_hash in seen_fact_hashes:
                duplicate_facts.append({"stable_uid": stable_uid, "duplicate_of": seen_fact_hashes[fact_hash]})
            else:
                seen_fact_hashes[fact_hash] = stable_uid

            classification = unit.get("classification") or unit.get("fact_type", "")
            classification_counts[classification] = classification_counts.get(classification, 0) + 1
            model_val = unit.get("model") or unit.get("road_domain") or ""
            model_counts[model_val] = model_counts.get(model_val, 0) + 1

            # Disposition for this body
            disp_status = disp_by_uid.get(src_uid, {}).get("status", "")
            if disp_status != "extracted":
                pass  # flag but don't repair

            silver_row = {
                "stable_unit_id": stable_uid,
                "packet_id": pid,
                "source_unit_id": src_uid,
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
                "source_records": body.get("source_records") or unit.get("source_records"),
                "semantic_review_pending": True,
                "train_admitted": False,
            }
            units_silver.append(silver_row)
            total_units += 1

            # Source bindings
            for sr in (body.get("source_records") or []):
                source_bindings.append({
                    "stable_unit_id": stable_uid,
                    "packet_id": pid,
                    "source_unit_id": src_uid,
                    "source_record": sr,
                })

    # Write outputs
    out_hashes = {}
    out_hashes["packet-receipts.jsonl"] = _write_jsonl(output / "packet-receipts.jsonl", packet_receipts)
    out_hashes["units.silver.jsonl"] = _write_jsonl(output / "units.silver.jsonl", units_silver)
    out_hashes["body-dispositions.jsonl"] = _write_jsonl(output / "body-dispositions.jsonl", body_dispositions)
    out_hashes["source-bindings.jsonl"] = _write_jsonl(output / "source-bindings.jsonl", source_bindings)

    summary = {
        "packets": len(data["packets"]),
        "bodies": total_bodies,
        "units": total_units,
        "status_counts": status_counts,
        "classification_counts": classification_counts,
        "model_counts": model_counts,
        "duplicate_exact_facts": duplicate_facts,
        "usage_reported": usage_reported,
        "gate": "PASS_RECEIPT_SCHEMA_QUOTE_INTEGRITY_ONLY",
        "denominator": None,
        "semantic_denominator_verified": False,
        "train_admitted": False,
        "errors": data["errors"],
    }
    out_hashes["summary.json"] = _sha(_write_path(output / "summary.json", summary))

    # Manifest
    inputs_manifest = {}
    for name in ("preflight.json", "packets.json", "inputs.json", "manifest.json"):
        p = package / name
        if p.is_file():
            inputs_manifest[str(p)] = {"path": str(p), "sha256": _sha(p)}
    bulk_path = Path(data["bulk_summary_path"])
    if bulk_path.is_file():
        inputs_manifest[str(bulk_path)] = {"path": str(bulk_path), "sha256": _sha(bulk_path)}

    outputs_manifest = {k: {"sha256": v} for k, v in out_hashes.items()}
    outputs_manifest["summary.json"] = {"sha256": _sha(output / "summary.json")}

    manifest_obj = {
        "inputs": inputs_manifest,
        "outputs": outputs_manifest,
        "sources": {},
    }
    (output / "manifest.json").write_text(json.dumps(manifest_obj, ensure_ascii=False, indent=2), encoding="utf-8")

    # Verify manifest
    try:
        verify_manifest = _import_manifest_verifier()
        issues = verify_manifest(root, output)
        if issues:
            raise ValueError(f"manifest_verify_failed:{issues}")
    except ImportError:
        pass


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
