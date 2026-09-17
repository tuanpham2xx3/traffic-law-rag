from traffic_eval.holdout_v2.freeze import freeze_holdout, verify_frozen_bundle
from traffic_eval.holdout_v2.validation import HOLDOUT_V2_QUOTAS, required_human_sample_ids
from scripts.audit_sealed_holdout_v2_9router import audit_cases
import fitz
import json
import hashlib
import yaml
import pytest


@pytest.fixture
def valid_inputs(tmp_path):
    cases, chunks = [], []
    for kind, count in HOLDOUT_V2_QUOTAS.items():
        for number in range(count):
            case_id = f"{kind}-{number}"
            cid = f"chunk-{case_id}"
            case = {"id": case_id, "question_type": kind, "question": f"Unique question {case_id}",
                    "expected_answer": "Answer", "expected_citations": [cid],
                    "required_facts": [{"text": "Fact", "supported_by": [cid]}],
                    "answerable": kind != "insufficient_context"}
            if kind == "insufficient_context":
                case.update(clarification_fields=["vehicle"], covered_scenarios=["car", "bike"])
            cases.append(case)
            chunks.append({"chunk_id": cid, "doc_id": "D", "page_start": 1, "text": "Evidence"})
    candidate = tmp_path / "candidate.yaml"
    candidate.write_text(yaml.safe_dump({"cases": cases}), encoding="utf-8")
    corpus = tmp_path / "chunks.jsonl"
    corpus.write_text("".join(json.dumps(row) + "\n" for row in chunks), encoding="utf-8")
    vector_cache = tmp_path / "vectors"
    vector_cache.mkdir()
    (vector_cache / "cache.bin").write_bytes(b"fixture vectors")
    pdf_dir = tmp_path / "pdfs"
    pdf_dir.mkdir()
    document = fitz.open()
    document.new_page()
    document.save(pdf_dir / "D.pdf")
    document.close()
    one, two = audit_cases(cases, {row["chunk_id"]: row for row in chunks}, model="fixture",
                           requester=lambda **_: {"verdict": "pass", "reasons": []})
    audit_paths = []
    for number, rows in enumerate((one, two), 1):
        path = tmp_path / f"audit-{number}.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        audit_paths.append(path)
    decisions = tmp_path / "decisions.json"
    decisions.write_text(json.dumps([{"case_id": cid, "verdict": "approve", "note": "checked"}
                                     for cid in required_human_sample_ids([case["id"] for case in cases])]), encoding="utf-8")
    observed = tmp_path / "observed.yaml"
    observed.write_text(yaml.safe_dump({"cases": [{"id": "old", "question": "other"}]}), encoding="utf-8")
    generation = tmp_path / "generation-run.json"
    generation.write_text(json.dumps({"model": "fixture", "seed": 1, "accepted": 60,
                                      "accepted_by_type": HOLDOUT_V2_QUOTAS,
                                      "rejected": [{"reason": "source_overlap"}]}), encoding="utf-8")
    inputs = {"candidate": candidate, "corpus": corpus, "vector_cache": vector_cache, "pdf_dir": pdf_dir,
              "audit_1": audit_paths[0], "audit_2": audit_paths[1], "decisions": decisions,
              "observed": [observed], "generation_run": generation}
    return cases, inputs


def test_writer_to_freeze_success_and_tamper(tmp_path, valid_inputs):
    cases, inputs = valid_inputs
    result = freeze_holdout(cases=cases, validation={"pass": False}, output_dir=tmp_path, inputs=inputs)
    assert result["frozen"], result
    assert verify_frozen_bundle(tmp_path)["passed"]
    manifest = json.loads((tmp_path / "frozen" / "manifest.json").read_text())
    assert manifest["official_run_count"] == 0
    assert manifest["question_type_counts"] == HOLDOUT_V2_QUOTAS
    assert manifest["human_review_count"] == 12
    contamination = json.loads((tmp_path / "frozen" / "contamination-report.json").read_text())
    assert contamination["rejected_by_reason"] == {"source_overlap": 1}
    assert not verify_frozen_bundle(tmp_path, expected_manifest_sha256="0" * 64)["passed"]
    (tmp_path / "frozen" / "holdout.yaml").write_text("tampered")
    assert not verify_frozen_bundle(tmp_path)["passed"]


def test_current_corpus_change_invalidates_bundle(tmp_path, valid_inputs):
    cases, inputs = valid_inputs
    assert freeze_holdout(cases=cases, validation=None, output_dir=tmp_path, inputs=inputs)["frozen"]
    inputs["corpus"].write_text(inputs["corpus"].read_text() + "\n")
    assert not verify_frozen_bundle(tmp_path)["passed"]


def test_current_vector_change_invalidates_bundle(tmp_path, valid_inputs):
    cases, inputs = valid_inputs
    assert freeze_holdout(cases=cases, validation=None, output_dir=tmp_path, inputs=inputs)["frozen"]
    (inputs["vector_cache"] / "cache.bin").write_bytes(b"tampered")
    assert not verify_frozen_bundle(tmp_path)["passed"]


def test_load_bearing_code_hash_change_invalidates_bundle(tmp_path, valid_inputs):
    cases, inputs = valid_inputs
    assert freeze_holdout(cases=cases, validation=None, output_dir=tmp_path, inputs=inputs)["frozen"]
    manifest_path = tmp_path / "frozen" / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["script_hashes"]["config"] = "0" * 64
    manifest_path.write_text(json.dumps(manifest))
    (tmp_path / "frozen" / "manifest.sha256").write_text(hashlib.sha256(manifest_path.read_bytes()).hexdigest())
    assert not verify_frozen_bundle(tmp_path)["passed"]


def test_rename_failure_leaves_no_partial_bundle(tmp_path, valid_inputs, monkeypatch):
    cases, inputs = valid_inputs
    original = type(tmp_path).rename
    def fail_staged_rename(self, target):
        if self.name.startswith(".frozen-"):
            raise OSError("simulated rename failure")
        return original(self, target)
    monkeypatch.setattr(type(tmp_path), "rename", fail_staged_rename)
    assert not freeze_holdout(cases=cases, validation=None, output_dir=tmp_path, inputs=inputs)["frozen"]
    assert not (tmp_path / "frozen").exists()
    assert not list(tmp_path.glob(".frozen-*"))


@pytest.mark.parametrize("existing", ["frozen", "official-run"])
def test_existing_bundle_or_run_blocks_freeze(tmp_path, valid_inputs, existing):
    cases, inputs = valid_inputs
    (tmp_path / existing).mkdir()
    assert not freeze_holdout(cases=cases, validation=None, output_dir=tmp_path, inputs=inputs)["frozen"]


@pytest.mark.parametrize("mutation", ["edit", "reject", "missing_review", "quota", "stale_audit", "missing_pdf", "bad_page", "overlap"])
def test_freeze_refuses_invalid_candidate(tmp_path, valid_inputs, mutation):
    cases, inputs = valid_inputs
    if mutation in {"edit", "reject"}:
        rows = json.loads(inputs["decisions"].read_text())
        rows[0]["verdict"] = mutation
        if mutation == "edit":
            rows[0]["corrected_fields"] = {"question": "changed"}
            rows[0]["requires_revalidation"] = True
        inputs["decisions"].write_text(json.dumps(rows))
    elif mutation == "missing_review":
        inputs["decisions"].write_text("[]")
    elif mutation == "quota":
        cases[0]["question_type"] = "direct" if cases[0]["question_type"] != "direct" else "cross_reference"
        inputs["candidate"].write_text(yaml.safe_dump({"cases": cases}))
    elif mutation == "stale_audit":
        cases[0]["question"] = "Modified after audit"
        inputs["candidate"].write_text(yaml.safe_dump({"cases": cases}))
    elif mutation == "missing_pdf":
        (inputs["pdf_dir"] / "D.pdf").unlink()
    elif mutation == "bad_page":
        rows = [json.loads(line) for line in inputs["corpus"].read_text().splitlines()]
        rows[0]["page_start"] = 2
        inputs["corpus"].write_text("".join(json.dumps(row) + "\n" for row in rows))
    elif mutation == "overlap":
        inputs["observed"][0].write_text(yaml.safe_dump({"cases": [{"id": cases[0]["id"], "question": cases[0]["question"]}]}))
    assert not freeze_holdout(cases=cases, validation={"pass": True}, output_dir=tmp_path, inputs=inputs)["frozen"]
    assert not (tmp_path / "frozen").exists()


def test_freeze_refuses_unvalidated_inputs(tmp_path):
    result = freeze_holdout(cases=[{"id": "a"}], validation={"pass": False},
                            output_dir=tmp_path, inputs={}, protocol={})
    assert result["frozen"] is False
    assert not (tmp_path / "frozen").exists()


def test_verify_refuses_missing_bundle(tmp_path):
    assert verify_frozen_bundle(tmp_path)["passed"] is False


def test_self_attested_validation_cannot_freeze(tmp_path):
    result = freeze_holdout(cases=[], validation={"pass": True, "revalidated": True},
                            output_dir=tmp_path, inputs={}, protocol={})
    assert result["frozen"] is False
    assert not (tmp_path / "frozen").exists()


def test_verify_detects_manifest_tamper(tmp_path):
    frozen = tmp_path / "frozen"
    frozen.mkdir()
    (frozen / "manifest.json").write_text('{"official_run_count": 0, "hashes": {}}')
    (frozen / "manifest.sha256").write_text("0" * 64)
    assert verify_frozen_bundle(tmp_path)["passed"] is False
