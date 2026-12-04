from __future__ import annotations

import importlib.util
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "tools/data/unified37_tt17_input_grid_repair_v2.py"
spec = importlib.util.spec_from_file_location("tt17_input_grid_repair_v2", BUILDER)
module = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(module)


def test_repair_targets_page65_grid_only_and_preserves_every_other_page():
    source = (
        "<!-- tc_page: 43 method: tesseract -->\n"
        "earlier repeated header: Dữ liệu đầu vào Tên trường Kiểu dữ liệu Độ dài kí tự Bắt buộc Mô tả\n"
        "unrelated page 43 content\n\n"
        "<!-- tc_page: 65 method: tesseract -->\n"
        "Dữ liệu đầu vào Tên trường Kiểu dữ liệu Độ dài kí tự Bắt buộc Mô tả\n"
        "VerifyType an 2 Có Loại đối soát\n\n"
        "<!-- tc_page: 66 method: tesseract -->\n"
        "Verify array Thông tin phiên học\n"
        "| Dữ liệu trả về | Tên trường | Kiểu dữ liệu | Độ dài kí tự | Mô tả |\n"
        "response grid unchanged\n<!-- tc_page: 67 method: tesseract -->\npage 67 unchanged\n"
    )

    result = module.replace_input_grid_scoped(source)
    repaired = result["text"]
    assert result["end"] - result["start"] < 2500
    assert repaired[: result["start"]] == source[: result["start"]]
    assert repaired[result["start"] + len(result["replacement"]) :] == source[result["end"] :]
    assert "unrelated page 43 content" in repaired
    assert "response grid unchanged" in repaired
    assert "page 67 unchanged" in repaired
    assert re.findall(r"tc_page: (\d+)", repaired) == re.findall(r"tc_page: (\d+)", source)
    assert "| Dữ liệu đầu vào | VerifyType | an | 2 | Có |" in repaired


def test_repair_on_pinned_full_appendix_preserves_pages_43_to_64_and_response_table():
    source_path = ROOT / "reports/unified37-train-ready-controller-v1/appendix-structure-repair-v1/before/tt17-input-grid.md"
    source = source_path.read_text(encoding="utf-8")
    result = module.replace_input_grid_scoped(source)
    repaired = result["text"]
    assert "<!-- tc_page: 43 method: tesseract -->" in repaired
    assert "<!-- tc_page: 64 method: tesseract -->" in repaired
    assert "| Dữ liệu trả về | Tên trường | Kiểu dữ liệu | Độ dài kí tự | Mô tả |" in repaired
    assert "| | Time | an | 20 |" in repaired
    assert result["page_marker_sequence_before"] == result["page_marker_sequence_after"]
    assert int(result["end"]) - int(result["start"]) < 2500

