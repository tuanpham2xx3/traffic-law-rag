from scripts.ocr_apply_gemini_cleanup import apply_cleanup
from scripts.clean_selected_ocr_9router import clean_appendix_noise, native_appendix_body, page_specific_fixes


def test_cleanup_accepts_page_verified_private_use_checkbox() -> None:
    candidate = "<!-- tc_page: 1 method: pdfplumber -->\nKết quả \uf06f Đạt"
    reviews = [{"page": 1, "issues": [{"original": "\uf06f", "suggestion": "□", "confidence": 0.99, "source_support": "page_image", "type": "strange_character"}]}]
    output, ledger = apply_cleanup(candidate, reviews)
    assert "□ Đạt" in output
    assert ledger[0]["accepted"] is True


def test_cleanup_rejects_numeric_and_protected_legal_changes() -> None:
    candidate = "<!-- tc_page: 1 method: tesseract -->\nĐiều 8 phạt 10 đồng"
    reviews = [{"page": 1, "issues": [
        {"original": "10", "suggestion": "20", "confidence": 0.99, "source_support": "page_image", "type": "number_or_unit"},
        {"original": "Điều 8", "suggestion": "Điều 3", "confidence": 0.99, "source_support": "page_image", "type": "legal_marker"},
    ]}]
    output, ledger = apply_cleanup(candidate, reviews)
    assert output.endswith("Điều 8 phạt 10 đồng")
    assert not any(row["accepted"] for row in ledger)


def test_cleanup_normalizes_all_gemini_confirmed_checkbox_glyphs() -> None:
    candidate = "<!-- tc_page: 1 method: pdfplumber -->\n\uf06f \uf0a0 \uf0a3 \uf0a8"
    output, ledger = apply_cleanup(candidate, [])
    assert output.endswith("□ □ □ □")
    assert sum(row.get("occurrences", 0) for row in ledger) == 4


def test_cleanup_normalizes_targeted_table_noise() -> None:
    candidate = '<!-- tc_page: 44 method: tesseract -->\n§.1 A ¬ B ¡ C "`'
    output, _ = apply_cleanup(candidate, [])
    assert "8.1 A   B   C" in output


def test_cleanup_applies_residual_fixes_only_on_the_verified_page() -> None:
    candidate = (
        "<!-- tc_page: 50 method: tesseract -->\nl§ Góc lệch trên, dưới đèn pha phải (%)\n"
        "<!-- tc_page: 51 method: tesseract -->\nl§ Góc lệch trên, dưới đèn pha phải (%)"
    )
    output, ledger = apply_cleanup(candidate, [])
    assert output.count("l§ Góc lệch") == 1
    assert output.count("15 Góc lệch") == 1
    assert any(row["accepted"] and row["page"] == 51 for row in ledger)


def test_cleanup_repairs_image_verified_rotated_footer_and_dimension() -> None:
    candidate = (
        "<!-- tc_page: 82 method: pdfplumber -->\n"
        "v\nH\n$Z0Z-£-SI Á§2N/9/ÿ + €¿ 0S/OVđ ĐNỌ2\nc8\n"
        "<!-- tc_page: 93 method: pdfplumber -->\n1. Mặt trước §5.6 mm s"
    )
    output, _ = apply_cleanup(candidate, [])
    assert "CÔNG BÁO/Số 475 + 476/Ngày 15-3-2025\n83" in output
    assert "1. Mặt trước 85.6 mm" in output


def test_cleanup_repairs_page_two_image_verified_legal_numbers() -> None:
    candidate = (
        "<!-- tc_page: 2 method: tesseract -->\n"
        "các loại xe quy định tại khoản I Điều này; khoản § Điều 37; "
        "79/2024/TT1-BCA; ngày I5 tháng II"
    )
    output, _ = apply_cleanup(candidate, [])
    assert "các loại xe quy định tại khoản 1 Điều này; khoản 5 Điều 37" in output
    assert "79/2024/TT-BCA; ngày 15 tháng 11" in output


def test_cleanup_repairs_tt105_image_verified_clause_numbers() -> None:
    candidate = (
        "<!-- tc_page: 1 method: tesseract -->\nI. Nội dung kiểm tra bao gồm; khoản § Điều 7\n"
        "<!-- tc_page: 4 method: tesseract -->\nkẠ Người dự kiểm tra là người nước ngoài\n"
        "§. Người dự kiểm tra là người dân tộc thiểu số; giấy phép lái xe mô tô hạng AI"
    )
    output, _ = apply_cleanup(candidate, [])
    assert "1. Nội dung kiểm tra bao gồm; khoản 8 Điều 7" in output
    assert "7. Người dự kiểm tra là người nước ngoài" in output
    assert "8. Người dự kiểm tra là người dân tộc thiểu số" in output
    assert "hạng A1" in output


def test_tt47_page43_rebuilds_inspection_cycle_columns_and_values() -> None:
    ledger: list[dict] = []
    output = page_specific_fixes("TT-47-2024-BGTVT", 43, "flattened OCR table", ledger)
    continuation = page_specific_fixes("TT-47-2024-BGTVT", 44, "flattened OCR continuation", ledger)
    footnote = page_specific_fixes("TT-47-2024-BGTVT", 45, "separated footnote", ledger)

    assert "Chu kỳ đầu (1): 36 tháng" in output
    assert "Chu kỳ định kỳ (2): 24 tháng" in output
    assert "TT 1.2" in output and "Chu kỳ định kỳ (2): 12 tháng" in output
    assert "trống trong bản gốc" in output
    assert "Bảng tiếp tục ở PDF trang 44" in output
    assert "TT 2.3" in continuation and "Chu kỳ đầu (1): 12 tháng" in continuation
    assert "TT 8.1" in continuation and "Chu kỳ kiểm định (tháng): 60 tháng (4)" in continuation
    assert "TT 8.3" in continuation and "Chu kỳ kiểm định (tháng): 12 tháng" in continuation
    assert "Phần chú thích (4) tiếp tục ở PDF trang 45" in continuation
    assert "(4) 60 tháng tính từ ngày xuất xưởng xe mô tô, xe gắn máy" in footnote
    assert any(item["reason"] == "source_image_confirmed_table_reconstruction" for item in ledger)


def test_tt47_rebuilds_dense_appendix_tables_with_explicit_rows_and_not_applicable() -> None:
    ledger: list[dict] = []
    page63 = page_specific_fixes("TT-47-2024-BGTVT", 63, native_appendix_body("TT-47-2024-BGTVT", 63) or "", ledger)
    page64 = page_specific_fixes("TT-47-2024-BGTVT", 64, native_appendix_body("TT-47-2024-BGTVT", 64) or "", ledger)
    page65 = page_specific_fixes("TT-47-2024-BGTVT", 65, native_appendix_body("TT-47-2024-BGTVT", 65) or "", ledger)
    page75 = page_specific_fixes("TT-47-2024-BGTVT", 75, native_appendix_body("TT-47-2024-BGTVT", 75) or "", ledger)
    page76 = page_specific_fixes("TT-47-2024-BGTVT", 76, native_appendix_body("TT-47-2024-BGTVT", 76) or "", ledger)
    page80 = page_specific_fixes("TT-47-2024-BGTVT", 80, native_appendix_body("TT-47-2024-BGTVT", 80) or "", ledger)

    assert "Hàng 4: STT=4" in page63 and "Rơ moóc, sơ mi rơ moóc=không áp dụng" in page63
    assert "Hàng 10.1:" in page64 and "Hàng 10.2:" in page64
    assert "Hàng 2: STT=2" in page65 and "Hàng 3: STT=3" in page65
    assert "Hàng 2: STT=2" in page75 and "Hàng 7: STT=7" in page75
    assert "Hàng 8: STT=8" in page76 and "Hàng 11: STT=11" in page76
    assert "Hàng 2: TT=2" in page80 and "Hàng 8: TT=8" in page80


def test_appendix_noise_preserves_not_applicable_marker() -> None:
    ledger: list[dict] = []
    output = clean_appendix_noise("STT 1 ---", 63, ledger)
    assert "không áp dụng" in output
    assert "[Cần điền thông tin]" not in output


def test_tt47_form_tables_keep_field_groups_and_signature_outside_grid() -> None:
    ledger: list[dict] = []
    page37 = page_specific_fixes("TT-47-2024-BGTVT", 37, native_appendix_body("TT-47-2024-BGTVT", 37) or "", ledger)
    page50 = page_specific_fixes("TT-47-2024-BGTVT", 50, native_appendix_body("TT-47-2024-BGTVT", 50) or "", ledger)
    page55 = page_specific_fixes("TT-47-2024-BGTVT", 55, native_appendix_body("TT-47-2024-BGTVT", 55) or "", ledger)
    page50 = page_specific_fixes("TT-47-2024-BGTVT", 50, page50, ledger)

    assert "Bộ trường biểu mẫu kỹ thuật (không có dữ liệu điền sẵn)" in page37
    assert "Bảng thông tin các trục" in page37
    assert "Bộ trường biểu mẫu kỹ thuật" in page50
    assert page50.count("Bộ trường biểu mẫu kỹ thuật") == 1
    assert "Bảng phương tiện đề nghị kiểm định ngoài cơ sở" in page50
    assert "Bảng thông số kiểm tra bằng thiết bị" in page55
    assert "Ký xác nhận" in page55 and "Nguồn: ngoài bảng" in page55
    assert page55.count("Đăng kiểm viên") == 1


def test_tt47_checklist_span_is_not_interleaved_with_duplicate_form_header() -> None:
    ledger: list[dict] = []
    page52 = page_specific_fixes("TT-47-2024-BGTVT", 52, native_appendix_body("TT-47-2024-BGTVT", 52) or "", ledger)
    page53 = page_specific_fixes("TT-47-2024-BGTVT", 53, native_appendix_body("TT-47-2024-BGTVT", 53) or "", ledger)

    assert "Bảng checklist kiểm định xe máy chuyên dùng" in page52
    assert "Hàng 1: TT=1" in page52 and "Hàng 6: TT=6" in page52
    assert page52.count("CƠ SỞ ĐĂNG KIỂM") == 1
    assert "Hàng 7: TT=7" in page53 and "Hàng 18: TT=18" in page53
