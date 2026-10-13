import json
from pathlib import Path

from tools.eval.validate_tt30_supplemental_package import validate
from tests.test_tt30_supplemental_package import make_pdf


def test_validator_accepts_non_admitted_package(tmp_path):
    pdf = make_pdf(tmp_path)
    package = tmp_path / "package.json"
    from tools.eval.build_tt30_supplemental_package import build_package
    build_package(pdf, package)
    result = validate(package)
    assert result == {"valid": True, "errors": [], "chunk_count": 2, "source_sha256": result["source_sha256"], "admitted": False}


def test_validator_rejects_admitted_or_tampered_chunk(tmp_path):
    pdf = make_pdf(tmp_path)
    package = tmp_path / "package.json"
    from tools.eval.build_tt30_supplemental_package import build_package
    build_package(pdf, package)
    data = json.loads(package.read_text(encoding="utf-8"))
    data["chunks"][0]["admitted"] = True
    package.write_text(json.dumps(data), encoding="utf-8")
    result = validate(package)
    assert result["valid"] is False
    assert "unsafe_admission_flag" in result["errors"]
