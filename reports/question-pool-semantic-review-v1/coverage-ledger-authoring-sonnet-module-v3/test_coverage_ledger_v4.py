import importlib.util, sys, json, hashlib, types
from pathlib import Path
import pytest

ROOT = Path("C:/PROJECT/GP")
PKG = Path("reports/question-pool-semantic-review-v1/coverage-full92-v11-execution-v3_4b")
EXPECTED_PACKETS = 102
EXPECTED_BODIES = 555
OBSERVED_UNITS = 613
PREFLIGHT_SHA = "a51a2da4bbadb59d79abddea2052c4de20c812fc6bdea69086577358827f93d0"

def load_proposal():
    spec = importlib.util.spec_from_file_location(
        "proposal_working", Path(__file__).with_name("proposal-working.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

@pytest.fixture(scope="module")
def mod():
    return load_proposal()

@pytest.fixture(scope="module")
def result(mod):
    return mod.reconstruct(ROOT, ROOT / PKG)

# --- Requirement 1 ---

def test_reconstruct_returns_102_attempts(result):
    assert len(result["attempts"]) == EXPECTED_PACKETS

def test_all_attempts_verified_no_errors(result):
    for a in result["attempts"]:
        assert a.get("errors", []) == []

def test_bodies_count(result):
    total = sum(
        len(pkt.get("bodies", pkt.get("source_bodies", [])))
        for pkt in result["packets"].values()
    )
    assert total == EXPECTED_BODIES



def test_denominator_is_none(result):
    assert result.get("denominator") is None

def _count_units_local(result):
    count = 0
    for a in result["attempts"]:
        proj = a.get("projection") or {}
        derived = a.get("derived") or {}
        units = derived.get("units", [])
        count += len(units)
    return count


# --- Requirement 2 ---





# --- Requirement 3 ---



def test_missing_reason_key_fails(mod):
    packet = {"id": "p1", "bodies": []}
    response = {"body_dispositions": [{"source_unit_id": "u1", "status": "extracted"}]}
    issues = mod.validate_dispositions(packet, response)
    assert any(i.get("issue") == "missing_reason_key" for i in issues)

def test_valid_reason_null_extracted_passes(mod):
    packet = {"id": "p1", "bodies": []}
    response = {"body_dispositions": [{"source_unit_id": "u1", "status": "extracted", "reason": None}]}
    issues = mod.validate_dispositions(packet, response)
    assert issues == []

def test_null_reason_non_extracted_fails(mod):
    packet = {"id": "p1", "bodies": []}
    response = {"body_dispositions": [{"source_unit_id": "u1", "status": "skipped", "reason": None}]}
    issues = mod.validate_dispositions(packet, response)
    assert any(i.get("issue") == "null_reason_non_extracted" for i in issues)

# --- Requirement 4 ---



def test_disposition_alias_source_unit_id(mod):
    packet = {"id": "p1", "bodies": []}
    response = {"body_dispositions": [{"source_unit_id": "u1", "status": "extracted", "reason": None}]}
    issues = mod.validate_dispositions(packet, response)
    assert issues == []
    response2 = {"body_dispositions": [{"source_unit_id": "u2", "status": "skipped", "reason": "no match"}]}
    issues2 = mod.validate_dispositions(packet, response2)
    assert issues2 == []

# --- Combined Export Audit ---

def test_export_audit_combined(mod, tmp_path, result):
    out = tmp_path / "out"
    mod.export(ROOT, ROOT / PKG, out)

    # File existence
    for fname in ("packet-receipts.jsonl", "units.silver.jsonl", "body-dispositions.jsonl",
                  "source-bindings.jsonl", "summary.json", "manifest.json"):
        assert (out / fname).exists(), f"missing {fname}"

    # Summary counts
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["packet_count"] == EXPECTED_PACKETS
    assert summary["body_count"] == EXPECTED_BODIES
    assert summary["unit_count"] == OBSERVED_UNITS
    model_counts = summary.get("model_counts") or summary.get("models") or {}
    assert model_counts.get("gemini-3.8-flash-n") == EXPECTED_PACKETS

    # Units: all semantic_review_pending=True, train_admitted=False
    units = [json.loads(l) for l in (out / "units.silver.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(units) == OBSERVED_UNITS
    for u in units:
        assert u.get("semantic_review_pending") is True
        assert u.get("train_admitted") is False

    # Source bindings: every source_unit_id maps to actual packet body
    bindings = [json.loads(l) for l in (out / "source-bindings.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(bindings) == EXPECTED_BODIES
    for b in bindings:
        pid = b["packet_id"]
        src_uid = b["source_unit_id"]
        pkt = result["packets"].get(pid, {})
        bodies = pkt.get("bodies", pkt.get("source_bodies", []))
        body = next((bo for bo in bodies if bo.get("id") == src_uid or bo.get("unit_id") == src_uid), None)
        assert body is not None, f"no body for source_unit_id={src_uid} in packet={pid}"
        if "text" in b:
            assert b["text"] == (body.get("text") or body.get("body_text"))
        if "body_sha256" in b:
            assert b["body_sha256"] == body.get("body_sha256")
        if "source_record" in b:
            assert b["source_record"] in (body.get("source_records") or [])

    # Manifest: every input and output file exists + hash matches
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    for name, val in (manifest.get("inputs") or {}).items():
        p_str = val.get("path", name) if isinstance(val, dict) else name
        p = Path(p_str) if Path(p_str).is_absolute() else ROOT / p_str
        assert p.exists(), f"input missing: {p_str}"
        if isinstance(val, dict) and "sha256" in val:
            actual = hashlib.sha256(p.read_bytes()).hexdigest()
            assert actual == val["sha256"], f"input hash mismatch: {p_str}"
    for name, val in (manifest.get("outputs") or {}).items():
        sha = val.get("sha256") if isinstance(val, dict) else val
        p = out / name
        assert p.exists(), f"output missing: {name}"
        if sha:
            actual = hashlib.sha256(p.read_bytes()).hexdigest()
            assert actual == sha, f"output hash mismatch: {name}"

    # Each state attempt has raw/request/wire input pins and recovered control keys
    for a in result["attempts"]:
        assert "request_sha256" in a or "request" in a, f"attempt missing request pin: {a.get('packet_id')}"
        assert "wire_sha256" in a or "wire" in a or "raw" in a, f"attempt missing wire/raw pin: {a.get('packet_id')}"
        if a.get("recovered_from_wire") or a.get("is_api293"):
            saved = a.get("_saved_record") or {}
            for key in ("recovered_response", "recovered_response_sha256", "actual_wire_model",
                        "finish_reason", "schema_validation_errors", "immutable_receipts"):
                assert key in saved, f"missing recovered control key: {key} in {a.get('packet_id')}"


# --- Boundary Test ---

def test_export_boundary(mod, tmp_path):
    # Output inside package must raise ValueError
    pkg_tmp = tmp_path / "pkg"
    pkg_tmp.mkdir()
    out_inside = pkg_tmp / "out"
    with pytest.raises((ValueError, Exception), match="output_inside_package|inside|overlap"):
        mod.export(ROOT, pkg_tmp, out_inside)

    # Output path already exists as directory must raise FileExistsError
    existing = tmp_path / "existing"
    existing.mkdir()
    with pytest.raises(FileExistsError):
        mod.export(ROOT, ROOT / PKG, existing)


# --- Tamper Test ---

@pytest.mark.parametrize("use_recovered", [False, True])
def test_tamper_attempt(mod, result, tmp_path, use_recovered):
    import copy, tempfile

    # Select matching attempt type
    attempt_orig = next(
        (a for a in result["attempts"] if bool(a.get("recovered_from_wire")) == use_recovered),
        None
    )
    if attempt_orig is None:
        pytest.skip(f"no attempt with recovered_from_wire={use_recovered}")

    pkt = result["packets"][attempt_orig["packet_id"]]
    all_pkts = list(result["packets"].values())
    pkg_path = ROOT / PKG

    # Tamper 1: corrupt request_sha256
    attempt_bad_req = copy.deepcopy(attempt_orig)
    attempt_bad_req["request_sha256"] = "deadbeef" * 8
    errors = mod.verify_attempt(ROOT, pkg_path, pkt, attempt_bad_req, None, all_pkts).get("errors", [])
    joined = " ".join(str(e) for e in errors).lower()
    assert "request" in joined and ("hash" in joined or "sha" in joined or "mismatch" in joined or "changed" in joined), \
        f"expected request hash error, got: {errors}"

    # Tamper 2: corrupt wire JSON (wrong model field)
    attempt_bad_wire = copy.deepcopy(attempt_orig)
    wire_key = "wire" if "wire" in attempt_bad_wire else "raw"
    try:
        wire_data = json.loads(attempt_bad_wire[wire_key]) if isinstance(attempt_bad_wire.get(wire_key), str) else dict(attempt_bad_wire.get(wire_key, {}))
    except Exception:
        pytest.skip("wire not parseable")
    wire_data["model"] = "tampered-model-xyz"
    wire_json = json.dumps(wire_data)
    wire_file = tmp_path / "wire_tampered.json"
    wire_file.write_text(wire_json, encoding="utf-8")
    attempt_bad_wire[wire_key] = wire_json
    attempt_bad_wire["wire_sha256"] = hashlib.sha256(wire_json.encode()).hexdigest()
    errors2 = mod.verify_attempt(ROOT, pkg_path, pkt, attempt_bad_wire, None, all_pkts).get("errors", [])
    joined2 = " ".join(str(e) for e in errors2).lower()
    assert "model" in joined2 or "wire" in joined2 or "mismatch" in joined2, \
        f"expected model/wire error, got: {errors2}"
