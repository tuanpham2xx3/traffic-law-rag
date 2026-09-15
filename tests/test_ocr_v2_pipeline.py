import json
from pathlib import Path

import pytest

from traffic_corpus.ingestion import ocr_v2 as ocr_v2_mod
from traffic_corpus.ingestion.cli import ManifestEntry
from traffic_corpus.ingestion import gemini_ocr_review as review_mod
from traffic_corpus.ingestion.gemini_ocr_review import (
    NineRouterOcrReviewer,
    OcrReviewError,
    ReviewerConfig,
    validate_review,
)
from traffic_corpus.ingestion.ocr_corrections import (
    apply_review_corrections,
    strip_leading_signature_metadata,
    strip_page_furniture,
)
from traffic_corpus.ingestion.ocr_gold_score import score_pair, score_rows
from traffic_corpus.ingestion.page_pipeline import page_text_quality_penalty
from traffic_corpus.ingestion.page_classifier import classify_page
from traffic_corpus.ingestion.page_classifier import PageRoute
from traffic_corpus.ingestion.paddle_ocr import PaddleConfig
from traffic_corpus.ingestion.paddle_ocr import texts_from_prediction


def test_page_classifier_preserves_good_native_text():
    route = classify_page(
        page_number=1,
        text="Điều 1. Phạm vi điều chỉnh\n" + "Nội dung văn bản hợp lệ. " * 20,
        image_count=0,
        drawing_count=2,
        block_count=10,
    )
    assert route.kind == "native_good"
    assert route.backend == "pdfplumber"


def test_page_classifier_routes_image_scan_to_paddle():
    route = classify_page(
        page_number=2,
        text="",
        image_count=1,
        drawing_count=0,
        block_count=1,
    )
    assert route.kind == "scan_clean"
    assert route.backend == "paddleocr"


def test_page_classifier_routes_complex_layout_to_structure():
    route = classify_page(
        page_number=3,
        text="Điều 2. Nội dung\n" + "Dòng dữ liệu. " * 30,
        image_count=0,
        drawing_count=60,
        block_count=90,
    )
    assert route.kind == "complex_layout"
    assert route.backend == "ppstructure"


def test_paddle_v3_prediction_is_sorted_and_normalized():
    result = [
        {
            "res": {
                "rec_texts": ["dòng hai", "dòng một"],
                "rec_scores": [0.91, 0.99],
                "rec_polys": [
                    [[10, 80], [100, 80], [100, 95], [10, 95]],
                    [[10, 20], [100, 20], [100, 35], [10, 35]],
                ],
            }
        }
    ]
    assert texts_from_prediction(result) == [("dòng một", 0.99), ("dòng hai", 0.91)]


def test_page_quality_penalizes_vietnamese_text_that_lost_diacritics():
    good = "Điều 1. Phạm vi điều chỉnh. Người điều khiển phương tiện chấp hành quy định. " * 20
    bad = "Diu 1. Pham vi dieu chinh. Nguoi dieu khien phuong tien chap hanh quy dinh. " * 20
    assert page_text_quality_penalty(good) < page_text_quality_penalty(bad)


def test_validate_review_rejects_hallucinated_original():
    with pytest.raises(OcrReviewError, match="not present"):
        validate_review(
            {
                "doc_id": "DOC",
                "page": 1,
                "verdict": "issues_found",
                "issues": [
                    {
                        "type": "garbage_token",
                        "original": "không có trong input",
                        "suggestion": "sửa",
                        "confidence": 1,
                        "source_support": "page_image",
                    }
                ],
            },
            doc_id="DOC",
            page=1,
            text="Nội dung thật",
        )


def test_reviewer_pins_model_and_caches(monkeypatch, tmp_path):
    calls = []

    def fake_request(url, **kwargs):
        calls.append((url, kwargs))
        if url.endswith("/models"):
            return {"data": [{"id": "ag/gemini-3.1-pro-low"}]}
        return {
            "model": "gemini-3.1-pro-low",
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {"doc_id": "DOC", "page": 1, "verdict": "clean", "issues": []}
                        )
                    }
                }
            ],
            "usage": {"total_tokens": 10},
        }

    monkeypatch.setattr(review_mod, "_json_request", fake_request)
    reviewer = NineRouterOcrReviewer(
        ReviewerConfig(api_key="secret", cache_dir=tmp_path, max_retries=0)
    )
    assert reviewer.preflight()["ok"] is True
    first = reviewer.review_page(
        doc_id="DOC",
        page=1,
        text="Nội dung sạch",
        extract_method="pdfplumber",
    )
    second = reviewer.review_page(
        doc_id="DOC",
        page=1,
        text="Nội dung sạch",
        extract_method="pdfplumber",
    )
    assert first["cache_hit"] is False
    assert second["cache_hit"] is True
    # One live preflight plus one uncached page review; the repeated review is cached.
    assert len([url for url, _ in calls if url.endswith("/chat/completions")]) == 2


def test_correction_engine_applies_safe_word_and_blocks_legal_number():
    text = "Người lái xee bị phạt 5 triệu đồng."
    fixed, ledger = apply_review_corrections(
        text,
        [
            {
                "type": "garbage_token",
                "original": "xee",
                "suggestion": "xe",
                "confidence": 0.999,
                "source_support": "page_image",
            },
            {
                "type": "number_or_unit",
                "original": "5 triệu đồng",
                "suggestion": "6 triệu đồng",
                "confidence": 1.0,
                "source_support": "page_image",
            },
        ],
        review_mode="image_and_text",
    )
    assert fixed == "Người lái xe bị phạt 5 triệu đồng."
    assert ledger[0]["status"] == "auto_accepted"
    assert ledger[1]["status"] == "blocked_invariant"


def test_text_only_visual_patch_requires_review():
    fixed, ledger = apply_review_corrections(
        "từừ",
        [
            {
                "type": "garbage_token",
                "original": "từừ",
                "suggestion": "từ",
                "confidence": 1.0,
                "source_support": "page_image",
            }
        ],
        review_mode="text_only",
    )
    assert fixed == "từừ"
    assert ledger[0]["status"] == "proposed"


def test_high_confidence_visual_symbol_garbage_can_be_deleted():
    fixed, ledger = apply_review_corrections(
        "CHÍNH PHỦ\nF ——— Độc lập - Tự do",
        [
            {
                "type": "garbage_token",
                "original": "F ——— ",
                "suggestion": "",
                "confidence": 0.99,
                "source_support": "page_image",
            }
        ],
        review_mode="image_and_text",
    )
    assert fixed == "CHÍNH PHỦ\nĐộc lập - Tự do"
    assert ledger[0]["status"] == "auto_accepted"


def test_unchanged_protected_word_does_not_block_nearby_spelling_fix():
    fixed, ledger = apply_review_corrections(
        "phục hôi điểm giảy phép",
        [
            {
                "type": "strange_character",
                "original": "phục hôi điểm giảy phép",
                "suggestion": "phục hồi điểm giấy phép",
                "confidence": 0.99,
                "source_support": "page_image",
            }
        ],
        review_mode="image_and_text",
    )
    assert fixed == "phục hồi điểm giấy phép"
    assert ledger[0]["status"] == "auto_accepted"


def test_unchanged_legal_number_does_not_block_nearby_marker_fix():
    fixed, ledger = apply_review_corrections(
        "điểm h, điểm ¡ khoản 3",
        [
            {
                "type": "legal_marker",
                "original": "điểm h, điểm ¡ khoản 3",
                "suggestion": "điểm h, điểm i khoản 3",
                "confidence": 0.99,
                "source_support": "page_image",
            }
        ],
        review_mode="image_and_text",
    )
    assert fixed == "điểm h, điểm i khoản 3"
    assert ledger[0]["status"] == "auto_accepted"


def test_scanned_page_number_furniture_is_removed_from_page_lead():
    fixed, removed = strip_page_furniture("¡48\nđ) Nội dung", page=48)
    assert fixed == "đ) Nội dung"
    assert removed == ["¡48"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "82 CÔNG BÁO/Số 977 + 978/Ngày 24-8-2024 xã hội chủ nghĩa Việt Nam",
            "xã hội chủ nghĩa Việt Nam",
        ),
        (
            "CÔNG BÁO/Số 977 + 978/Ngày 24-8-2024 81 an toàn giao thông",
            "an toàn giao thông",
        ),
        (
            "CÔNG BÁO/Số 983 + 984/Ngày 25-8-2024 47 1. Ứng dụng giao thông",
            "1. Ứng dụng giao thông",
        ),
        (
            "CÔNG BÁO/Số 977 + 978/Ngày 24-8-2024 83\n4. Xúc phạm",
            "4. Xúc phạm",
        ),
        ("50 CÔNG BÁO/Số 475 + 476", ""),
        ("CÔNG BÁO/Số 475 + 476/Ngày 15-3-2025\n83", ""),
        ("CÔNG BÁO/Số + 476/Ngày 15-3-2025", ""),
    ],
)
def test_cong_bao_header_furniture_is_removed_but_same_line_text_is_kept(text, expected):
    fixed, removed = strip_page_furniture(text, page=7)
    assert fixed == expected
    assert removed


def test_duplicate_short_marker_is_located_by_gemini_context():
    fixed, ledger = apply_review_corrections(
        "a) giữ nguyên\n©) sửa chỗ này\n©) giữ chỗ kia",
        [
            {
                "type": "legal_marker",
                "original": "©)",
                "suggestion": "c)",
                "left_context": "a) giữ nguyên\n",
                "right_context": " sửa chỗ này",
                "confidence": 0.99,
                "source_support": "page_image",
            }
        ],
        review_mode="image_and_text",
    )
    assert fixed == "a) giữ nguyên\nc) sửa chỗ này\n©) giữ chỗ kia"
    assert ledger[0]["status"] == "auto_accepted"


def test_signature_metadata_is_removed_only_from_leading_certificate_block():
    text = (
        "Người ký: CỔNG THÔNG TIN ĐIỆN TỬ CHÍNH PHỦ\n"
        "Email: thongtinchinhphu@chinhphu.vn\n"
        "Cơ quan: VĂN PHÒNG CHÍNH PHỦ\n"
        ": ; ` CHINHPHU.VNThời gian ký: 02.01.2025 16:29:02 +07:00. {đ{ Œ/\n"
        "CHÍNH PHỦ CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM\n"
        "Điều 1. Cơ quan: Bộ Công an."
    )

    fixed, removed = strip_leading_signature_metadata(text)

    assert len(removed) == 4
    assert fixed.startswith("CHÍNH PHỦ CỘNG HÒA")
    assert "CHINHPHU.VNThời gian ký" not in fixed
    assert "Điều 1. Cơ quan: Bộ Công an." in fixed


def test_ocr_gold_score_tracks_cer_wer_and_protected_fields():
    score = score_pair(
        "Điều 1. Phạt 5 triệu đồng.",
        "Điều 1. Phat 6 triệu đồng.",
    )
    assert score["cer"] > 0
    assert score["wer"] > 0
    assert score["protected_exact"] is False


def test_ocr_gold_score_requires_human_verified_rows():
    with pytest.raises(ValueError, match="verified=true"):
        score_rows(
            [
                {
                    "doc_id": "DOC",
                    "page": 1,
                    "group": "scan_clean",
                    "reference": "Điều 1.",
                    "candidate": "Điều 1.",
                    "verified": False,
                }
            ]
        )


def test_reuse_raw_pages_skips_ocr_and_copies_validated_pages(monkeypatch, tmp_path):
    pdf_path = tmp_path / "DOC.pdf"
    pdf_path.write_bytes(b"placeholder pdf bytes")
    raw_dir = tmp_path / "raw_candidates" / "DOC"
    raw_dir.mkdir(parents=True)
    route = PageRoute(
        page=1,
        kind="scan_clean",
        backend="paddleocr",
        reasons=("image_without_usable_text",),
        chars=0,
        images=1,
        drawings=0,
        bad_char_ratio=1.0,
    )
    (raw_dir / "0001.json").write_text(
        json.dumps(
            {
                "doc_id": "DOC",
                "page": 1,
                "method": "tesseract",
                "route": route.to_dict(),
                "candidate_scores": {"tesseract": 0},
                "text": "Điều 1. Nội dung hợp lệ.",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(ocr_v2_mod, "inspect_pdf_pages", lambda path, max_pages=None: [route])

    def fail_if_ocr_called(*args, **kwargs):
        raise AssertionError("OCR backend must not run when raw candidates are reused")

    monkeypatch.setattr(ocr_v2_mod, "extract_document_pagewise", fail_if_ocr_called)
    entry = ManifestEntry(
        relative_path="DOC.pdf",
        doc_id="DOC",
        official_symbol="",
        title="DOC",
        issuer="",
    )
    run_dir = tmp_path / "new-run"
    summary = ocr_v2_mod.process_pdf_candidate(
        pdf_path=pdf_path,
        entry=entry,
        run_dir=run_dir,
        reviewer=None,
        paddle_config=PaddleConfig(),
        max_pages=None,
        include_page_images=False,
        paddle_duel_pages=2,
        reuse_raw_dir=tmp_path,
    )
    assert summary["pages"] == 1
    assert summary["candidate_markdown"]
    assert "Điều 1. Nội dung hợp lệ." in Path(summary["candidate_markdown"]).read_text(encoding="utf-8")
    assert (run_dir / "raw_candidates" / "DOC" / "0001.json").is_file()
    assert any(item.startswith("reused_raw_candidates:") for item in summary["warnings"])


def test_reuse_raw_pages_fails_closed_when_page_is_missing(monkeypatch, tmp_path):
    pdf_path = tmp_path / "DOC.pdf"
    pdf_path.write_bytes(b"placeholder pdf bytes")
    raw_dir = tmp_path / "DOC"
    raw_dir.mkdir()
    route = PageRoute(
        page=1,
        kind="scan_clean",
        backend="paddleocr",
        reasons=("image_without_usable_text",),
        chars=0,
        images=1,
        drawings=0,
        bad_char_ratio=1.0,
    )
    (raw_dir / "0001.json").write_text(
        json.dumps({"doc_id": "DOC", "page": 1, "method": "tesseract", "route": route.to_dict(), "text": "x"}),
        encoding="utf-8",
    )
    route2 = PageRoute(
        page=2,
        kind="scan_clean",
        backend="paddleocr",
        reasons=("image_without_usable_text",),
        chars=0,
        images=1,
        drawings=0,
        bad_char_ratio=1.0,
    )
    monkeypatch.setattr(ocr_v2_mod, "inspect_pdf_pages", lambda path, max_pages=None: [route, route2])
    entry = ManifestEntry("DOC.pdf", "DOC", "", "DOC", "")
    with pytest.raises(ValueError, match="missing page 2"):
        ocr_v2_mod._load_reused_pages(
            pdf_path=pdf_path,
            entry=entry,
            reuse_raw_dir=tmp_path,
            max_pages=None,
            run_dir=tmp_path / "new-run",
        )
