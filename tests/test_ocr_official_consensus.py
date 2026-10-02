from scripts.ocr_official_consensus import apply_consensus, apply_verified_overrides
from scripts.ocr_candidate_qa import audit_candidate


def test_apply_consensus_preserves_page_markers_without_appending_page_numbers() -> None:
    candidate = (
        "# Header\n\n"
        "<!-- tc_page: 1 method: tesseract -->\n"
        "Luật ban hành tháng I1 năm 2020.\n"
        "<!-- tc_page: 2 method: tesseract -->\n"
        "Nội dung trang hai.\n"
    )
    reviews = {
        1: [
            {
                "original": "tháng I1",
                "suggestion": "tháng 11",
                "left_context": "Luật ban hành ",
                "right_context": " năm 2020.",
                "confidence": 0.99,
                "source_support": "page_image",
            }
        ]
    }
    official = "Luật ban hành tháng 11 năm 2020."

    output, ledger = apply_consensus(candidate, reviews, official)

    assert "<!-- tc_page: 1 method: tesseract -->\n" in output
    assert "-->1" not in output
    assert "tháng 11" in output
    assert ledger[0]["accepted"] is True


def test_apply_consensus_rejects_change_not_confirmed_by_official_text() -> None:
    candidate = "<!-- tc_page: 1 method: tesseract -->\nđiểm e khoản 1"
    reviews = {
        1: [
            {
                "original": "điểm e",
                "suggestion": "điểm c",
                "left_context": "",
                "right_context": " khoản 1",
                "confidence": 0.99,
                "source_support": "page_image",
            }
        ]
    }

    output, ledger = apply_consensus(candidate, reviews, "điểm e khoản 1")

    assert "điểm e" in output
    assert ledger[0]["accepted"] is False


def test_verified_override_is_page_scoped_and_requires_expected_count() -> None:
    candidate = (
        "<!-- tc_page: 1 method: tesseract -->\ntháng I1 và tháng I1\n"
        "<!-- tc_page: 2 method: tesseract -->\ntháng I1\n"
    )
    output, ledger = apply_verified_overrides(
        candidate,
        [{"page": 1, "original": "tháng I1", "suggestion": "tháng 11", "expected_count": 2}],
    )

    assert "tháng 11 và tháng 11" in output
    assert "<!-- tc_page: 2 method: tesseract -->\ntháng I1" in output
    assert ledger[0]["applied"] is True


def test_consensus_locations_are_stable_when_nearby_patch_changes_context() -> None:
    candidate = "<!-- tc_page: 1 method: tesseract -->\nGiấy phép không đo cơ quan\ncó thấm quyền cấp hợp lệ"
    reviews = {
        1: [
            {
                "original": "không đo cơ quan",
                "suggestion": "không do cơ quan",
                "left_context": "Giấy phép ",
                "right_context": " có thấm quyền",
                "confidence": 0.99,
                "source_support": "page_image",
            },
            {
                "original": "có thấm quyền",
                "suggestion": "có thẩm quyền",
                "left_context": "không đo cơ quan ",
                "right_context": " cấp hợp lệ",
                "confidence": 0.99,
                "source_support": "page_image",
            },
        ]
    }
    official = "Giấy phép không do cơ quan có thẩm quyền cấp hợp lệ"

    output, ledger = apply_consensus(candidate, reviews, official)

    assert "Giấy phép không do cơ quan có thẩm quyền cấp hợp lệ" in output.replace("\n", " ")
    assert all(row["accepted"] for row in ledger)


def test_consensus_bulk_fixes_repeated_long_phrase_only_when_official_excludes_original() -> None:
    candidate = (
        "<!-- tc_page: 1 method: tesseract -->\n"
        "tổ chức tín dụng, chỉ nhánh ngân hàng; chỉ nhánh ngân hàng"
    )
    reviews = {
        1: [
            {
                "original": "chỉ nhánh ngân hàng",
                "suggestion": "chi nhánh ngân hàng",
                "left_context": "tổ chức tín dụng, ",
                "right_context": " nước ngoài",
                "confidence": 0.99,
                "source_support": "page_image",
            }
        ]
    }
    official = "tổ chức tín dụng, chi nhánh ngân hàng; chi nhánh ngân hàng"

    output, ledger = apply_consensus(candidate, reviews, official)

    assert output.count("chi nhánh ngân hàng") == 2
    assert "chỉ nhánh" not in output
    assert ledger[0]["acceptance_mode"] == "official_exact_bulk"


def test_verified_override_can_truncate_non_substantive_signature_block() -> None:
    candidate = "<!-- tc_page: 111 method: tesseract -->\nThi hành./.\nNơi nhận:\nRác chữ ký"

    output, ledger = apply_verified_overrides(
        candidate,
        [{"page": 111, "operation": "truncate_after", "anchor": "Thi hành./."}],
    )

    assert output.endswith("Thi hành./.\n")
    assert "Nơi nhận" not in output
    assert ledger[0]["applied"] is True


def test_candidate_qa_counts_only_real_article_headings(tmp_path) -> None:
    candidate = tmp_path / "law.md"
    candidate.write_text(
        "<!-- tc_page: 1 method: tesseract -->\n"
        "## Điều 1. Phạm vi\nTheo Điều 64 của Luật.\n"
        "Điều 2. Đối tượng\n",
        encoding="utf-8",
    )

    report = audit_candidate(candidate, expected_pages=1)

    assert report["article_heading_count"] == 2
    assert report["article_heading_numbers"] == [1, 2]
    assert report["missing_article_headings"] == []
