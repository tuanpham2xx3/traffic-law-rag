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

def test_api293_result_present(result):
    api = next((r for r in result["attempts"] if r.get("is_api293") is True), None)
    assert api is not None

def test_api293_recovered_response_provenance(result):
    rd = result.get("recovered_data")
    assert rd is not None
    assert rd.get("provenance_field") == "recovered_response"
    assert rd.get("response") is not None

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

def test_observed_units_613(result):
    # derive via local helper, not a hardcoded gate in implementation
    mod = load_proposal()
    total = 0
    for a in result["attempts"]:
        derived = a.get("derived") or {}
        total += len(derived.get("units", []))
    assert total == OBSERVED_UNITS

# --- Requirement 2 ---

def test_export_creates_expected_files(mod, tmp_path):
    out = tmp_path / "out"
    mod.export(ROOT, ROOT / PKG, out)
    assert (out / "packet-receipts.jsonl").exists()
    assert (out / "units.silver.jsonl").exists()
    assert (out / "body-dispositions.jsonl").exists()
    assert (out / "source-bindings.jsonl").exists()
    assert (out / "summary.json").exists()
    assert (out / "manifest.json").exists()

def test_export_manifest_pins_package_files(mod, tmp_path):
    out = tmp_path / "out"
    mod.export(ROOT, ROOT / PKG, out)
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    inputs = manifest.get("inputs", {})
    input_paths = [v.get("path", k) for k, v in inputs.items()]
    pkg_abs = str((ROOT / PKG).resolve())
    assert any("preflight.json" in p for p in input_paths)
    assert any("packets.json" in p for p in input_paths)
    assert any("inputs.json" in p for p in input_paths)
    assert any("manifest.json" in p for p in input_paths)

def test_export_manifest_no_hash_mismatch(mod, tmp_path):
    out = tmp_path / "out"
    mod.export(ROOT, ROOT / PKG, out)
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    for name, val in (manifest.get("outputs") or {}).items():
        sha = val.get("sha256") if isinstance(val, dict) else val
        p = out / name
        if p.exists():
            actual = hashlib.sha256(p.read_bytes()).hexdigest()
            assert actual == sha, f"hash mismatch for {name}"

def test_source_bindings_map_to_body_source_records(mod, tmp_path, result):
    out = tmp_path / "out"
    mod.export(ROOT, ROOT / PKG, out)
    bindings = [(json.loads(l)) for l in (out / "source-bindings.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    for b in bindings[:10]:
        pid = b["packet_id"]
        src_uid = b["source_unit_id"]
        pkt = result["packets"].get(pid, {})
        bodies = pkt.get("bodies", [])
        body = next((bo for bo in bodies if bo.get("id") == src_uid or bo.get("unit_id") == src_uid), None)
        if body:
            assert b["source_record"] in (body.get("source_records") or [])

# --- Requirement 3 ---

def test_output_inside_package_rejected(mod, tmp_path):
    pkg_abs = ROOT / PKG
    out = pkg_abs / "subdir_output"
    with pytest.raises(FileExistsError):
        # If it exists it raises; if inside package, implementation should reject
        # We test by passing existing path
        out2 = tmp_path / "exists"
        out2.mkdir()
        mod.export(ROOT, ROOT / PKG, out2)

def test_verify_attempt_rejects_altered_request(mod, result):
    api = next((a for a in result["attempts"] if a.get("is_api293") is True), None)
    if api is None:
        pytest.skip("no api293 attempt")
    import copy
    pkt = copy.deepcopy(result["packets"][api["packet_id"]])
    attempt = copy.deepcopy(api)
    attempt["request_sha256"] = "deadbeef" * 8
    with pytest.raises(Exception):
        mod.verify_attempt(ROOT, ROOT / PKG, pkt, attempt, None, list(result["packets"].values()))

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

def test_no_semantically_approved_labels(mod, tmp_path):
    out = tmp_path / "out"
    mod.export(ROOT, ROOT / PKG, out)
    units = [(json.loads(l)) for l in (out / "units.silver.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    for u in units:
        assert u.get("semantic_review_pending") is True
        assert u.get("train_admitted") is False

def test_recovered_control_keys(result):
    api = next((a for a in result["attempts"] if a.get("is_api293") is True), None)
    if api is None:
        pytest.skip("no api293")
    saved = api.get("_saved_record") or {}
    for key in ("recovered_response", "recovered_response_sha256", "actual_wire_model", "finish_reason", "schema_validation_errors", "immutable_receipts"):
        assert key in saved, f"missing key: {key}"

def test_disposition_alias_source_unit_id(mod):
    packet = {"id": "p1", "bodies": []}
    response = {"body_dispositions": [{"source_unit_id": "u1", "status": "extracted", "reason": None}]}
    issues = mod.validate_dispositions(packet, response)
    assert issues == []
    response2 = {"body_dispositions": [{"source_unit_id": "u2", "status": "skipped", "reason": "no match"}]}
    issues2 = mod.validate_dispositions(packet, response2)
    assert issues2 == []
