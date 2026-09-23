from scripts.scan_pdf_appendices import _is_appendix_heading


def test_appendix_heading_ignores_markdown_bold_wrapper() -> None:
    assert _is_appendix_heading(["**Phụ lục II**", "MẪU THÔNG BÁO"], 0) == (
        "II",
        "Phụ lục II",
    )


def test_appendix_heading_ignores_markdown_heading_wrapper() -> None:
    assert _is_appendix_heading(["### **Phụ lục XI**", "THÔNG BÁO"], 0) == (
        "XI",
        "Phụ lục XI",
    )
