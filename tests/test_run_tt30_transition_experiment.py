import hashlib
import json

import pytest
import fitz

from tools.eval.run_tt30_transition_experiment import run_experiment


@pytest.fixture
def source(tmp_path):
    pdf = tmp_path / "source.pdf"
    writer = fitz.open()
    for _ in range(35):
        writer.new_page(width=100, height=100)
    writer[34].insert_text((5, 15), "reviewed operative quote", fontsize=5)
    writer[34].insert_text((5, 25), "reviewed commencement quote", fontsize=5)
    writer.save(pdf)
    writer.close()
    review = tmp_path / "review.json"
    payload = dict(source_doc="TT-30-2026-BXD", scope="Article31 issued inspection certificates/stamps only", effective_from="2026-07-01", source_page=35, source_pdf="source.pdf", source_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(), quote="reviewed operative quote", date_quote="reviewed commencement quote", current_law_admitted=True, coverage_complete=True)
    review.write_text(json.dumps(payload), encoding="utf-8")
    return tmp_path, review, pdf, payload


def test_bound_run_ignores_untrusted_admission_flags(source):
    root, review, _, _ = source
    result = run_experiment(review, root)
    assert result["gate"] == "SOURCE_RELATIVE_PREDICATE_PASS"
    assert all(case["passed"] for case in result["cases"])
    assert len(result["cases"]) >= 8
    assert result["current_law_admitted"] is False
    assert result["coverage_certificate"] is None


def test_hash_mismatch_never_passes(source):
    root, review, pdf, _ = source
    pdf.write_bytes(pdf.read_bytes() + b"modified")
    with pytest.raises(ValueError, match="hash"):
        run_experiment(review, root)


@pytest.mark.parametrize("field,value", [("scope", "whole TT30"), ("effective_from", "2026-07-02"), ("source_page", 36), ("source_page", True), ("source_doc", "other"), ("quote", "")])
def test_invalid_binding_rejected(source, field, value):
    root, review, _, payload = source
    payload[field] = value
    review.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError):
        run_experiment(review, root)


def test_missing_pdf_rejected(source):
    root, review, pdf, _ = source
    pdf.unlink()
    with pytest.raises(FileNotFoundError):
        run_experiment(review, root)


@pytest.mark.parametrize("field", ["quote", "date_quote"])
def test_forged_nonempty_quote_rejected(source, field):
    root, review, _, payload = source
    payload[field] = "invented legal obligation"
    review.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="quote"):
        run_experiment(review, root)


def test_missing_native_text_cannot_fake_pass(source):
    root, review, pdf, payload = source
    blank = fitz.open()
    for _ in range(35):
        blank.new_page()
    replacement = root / "blank.pdf"
    blank.save(replacement)
    blank.close()
    payload["source_pdf"] = replacement.name
    payload["source_sha256"] = hashlib.sha256(replacement.read_bytes()).hexdigest()
    review.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="native"):
        run_experiment(review, root)


@pytest.fixture
def dependency(source):
    root, _, _, _ = source
    pdf = root / "nd89.bin"
    document = fitz.open()
    for _ in range(7):
        document.new_page()
    document[6].insert_text((20, 20), "improper issuance excerpt")
    document[6].insert_text((20, 40), "five adverse exclusions")
    document.save(pdf)
    document.close()
    path = root / "dependency.json"
    payload = {"source_reviews": [{"identity": "89/2026/NĐ-CP", "archive": pdf.name, "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(), "provisions": [{"article": "13(4)", "page": 7, "quote": "improper issuance excerpt"}, {"article": "13(5)", "page": 7, "quote": "five adverse exclusions"}]}]}
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path, payload


def test_dependency_source_bound_without_history_assurance(source, dependency):
    root, review, _, _ = source
    result = run_experiment(review, root, dependency[0])
    assert result["higher_level_source_binding"]["identity"] == "89/2026/NĐ-CP"
    assert result["higher_level_source_binding"]["history_closed"] is False


@pytest.mark.parametrize("mutation", ["hash", "identity", "quote"])
def test_dependency_binding_rejects_forgery(source, dependency, mutation):
    root, review, _, _ = source
    path, payload = dependency
    row = payload["source_reviews"][0]
    if mutation == "hash":
        row["sha256"] = "0" * 64
    elif mutation == "identity":
        row["identity"] = "other"
    else:
        row["provisions"][1]["quote"] = "invented adverse rule"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError):
        run_experiment(review, root, path)


@pytest.fixture
def visual(source, dependency):
    root, _, _, _ = source
    dep_path, dep_payload = dependency
    row = dep_payload["source_reviews"][0]
    pdf = root / "scan.pdf"
    doc = fitz.open()
    for _ in range(7):
        doc.new_page()
    doc.save(pdf)
    doc.close()
    row["archive"] = pdf.name
    row["sha256"] = hashlib.sha256(pdf.read_bytes()).hexdigest()
    dep_path.write_text(json.dumps(dep_payload), encoding="utf-8")
    with fitz.open(pdf) as doc:
        png = doc[6].get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False).tobytes("png")
    payload = dict(source_identity=row["identity"], source_sha256=row["sha256"], physical_page=7, render_spec=dict(engine="PyMuPDF", matrix=[1.5, 1.5], alpha=False), render_png_sha256=hashlib.sha256(png).hexdigest(), approved_quotes=row["provisions"])
    path = root / "visual.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path, payload


def test_pinned_visual_scan_binding(source, dependency, visual):
    root, review, _, _ = source
    path, _ = visual
    result = run_experiment(review, root, dependency[0], path, hashlib.sha256(path.read_bytes()).hexdigest())
    assert result["higher_level_source_binding"]["quote_binding"] == "PINNED_VISUAL_ADJUDICATION_AND_DETERMINISTIC_RENDER"


@pytest.mark.parametrize("mutation", ["missing_pin", "wrong_pin", "source", "page", "quote", "render"])
def test_visual_scan_binding_fail_closed(source, dependency, visual, mutation):
    root, review, _, _ = source
    path, payload = visual
    if mutation == "source": payload["source_sha256"] = "0" * 64
    if mutation == "page": payload["physical_page"] = 8
    if mutation == "quote": payload["approved_quotes"][0]["quote"] = "invented quote"
    if mutation == "render": payload["render_png_sha256"] = "0" * 64
    path.write_text(json.dumps(payload), encoding="utf-8")
    pin = hashlib.sha256(path.read_bytes()).hexdigest()
    if mutation == "missing_pin": pin = None
    if mutation == "wrong_pin": pin = "0" * 64
    with pytest.raises(ValueError):
        run_experiment(review, root, dependency[0], path, pin)


def test_visual_option_cannot_bypass_forged_native_quote(source, dependency):
    root, review, _, _ = source
    path, payload = dependency
    payload["source_reviews"][0]["provisions"][0]["quote"] = "invented legal claim"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="quote"):
        run_experiment(review, root, path, root / "nonexistent-visual.json", "0" * 64)
