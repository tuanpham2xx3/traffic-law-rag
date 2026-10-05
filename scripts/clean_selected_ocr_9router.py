"""Build an isolated, reviewable OCR-clean corpus for the currently risky PDFs.

The input candidates and the original PDFs are never modified.  Existing
Gemini/9Router page reviews are reused, fresh spot-check reviews are merged,
and appendix pages receive a conservative form-text normalizer so blank form
layout does not become training noise.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from collections import OrderedDict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.ocr_apply_gemini_cleanup import apply_cleanup

try:
    import fitz  # PyMuPDF: native text layer for the two searchable appendices
except ImportError:  # pragma: no cover - the OCR-only fallback remains usable
    fitz = None


RUN_ROOT = ROOT / "data/laws/preprocessed/_runs/ocr_v2"
OUT_ROOT = ROOT / "data/laws/preprocessed/clean-gemini-9router-20260908"
SPOT_ROOT = RUN_ROOT / "clean-gemini-9router-20260908"
PAGE_MARKER = re.compile(r"<!--\s*tc_page:\s*(\d+)\s+method:\s*([^>]+)\s*-->")

SOURCE_PDFS = {
    "LAW-TTATGTDB-2024-P1": ROOT / "data/laws/raw/LAW-TTATGTDB-2024_bundle/LAW-TTATGTDB-2024__phan1.pdf",
    "LAW-TTATGTDB-2024-P2": ROOT / "data/laws/raw/LAW-TTATGTDB-2024_bundle/LAW-TTATGTDB-2024__phan2.pdf",
    "LAW-DUONGBO-2024": ROOT / "data/laws/raw/LAW-DUONGBO-2024_bundle/LAW-DUONGBO-2024.pdf",
    "ND-168-2024": ROOT / "data/laws/raw/LAW-TTATGTDB-2024_bundle/ND-168-2024.pdf",
    "TT-51-2025-BCA": ROOT / "data/laws/raw/amendments/TT-51-2025-BCA.pdf",
    "ND-238-2026": ROOT / "data/laws/raw/ND-238-2026/ND-238-2026.pdf",
    "TT-13-2025-BCA-P1": ROOT / "data/laws/raw/amendments/TT-13-2025-BCA__phan1.pdf",
    "TT-13-2025-BCA-P2": ROOT / "data/laws/raw/amendments/TT-13-2025-BCA__phan2.pdf",
    "TT-47-2024-BGTVT": ROOT / "data/laws/raw/LAW-TTATGTDB-2024_bundle/TT-47-2024-BGTVT.pdf",
    "TT-79-2024-BCA": ROOT / "data/laws/raw/LAW-TTATGTDB-2024_bundle/TT-79-2024-BCA.pdf",
    "ND-241-2026": ROOT / "data/laws/raw/amendments/ND-241-2026.pdf",
    "ND-165-2024": ROOT / "data/laws/raw/ND-165-2024/ND-165-2024.pdf",
    "TT-65-2024-BCA": ROOT / "data/laws/raw/LAW-TTATGTDB-2024_bundle/TT-65-2024-BCA.pdf",
    "TT-105-2026-BCA": ROOT / "data/laws/raw/amendments/TT-105-2026-BCA.pdf",
}

CANDIDATES = {
    "LAW-TTATGTDB-2024-P1": RUN_ROOT / "easy-native-p1-20260906/candidate/LAW-TTATGTDB-2024-P1/LAW-TTATGTDB-2024__phan1.md",
    "LAW-TTATGTDB-2024-P2": RUN_ROOT / "easy-native-p2-20260906/candidate/LAW-TTATGTDB-2024-P2/LAW-TTATGTDB-2024__phan2.md",
    "LAW-DUONGBO-2024": RUN_ROOT / "easy-native-law-duongbo-20260906/candidate/LAW-DUONGBO-2024/LAW-DUONGBO-2024.md",
    "ND-168-2024": RUN_ROOT / "nd168-full-v2-20260906-clean3/candidate_official_consensus/ND-168-2024/ND-168-2024.md",
    "TT-51-2025-BCA": RUN_ROOT / "easy-scan-tt51-20260906/candidate_gemini_cleanup_v3/TT-51-2025-BCA/TT-51-2025-BCA.md",
    "ND-238-2026": RUN_ROOT / "scan-nd238-20260907/candidate_gemini_cleanup_v2/ND-238-2026/ND-238-2026.md",
    "TT-13-2025-BCA-P1": RUN_ROOT / "easy-native-tt13-p1-20260906/candidate_gemini_cleanup_v3/TT-13-2025-BCA-P1/TT-13-2025-BCA__phan1.md",
    "TT-13-2025-BCA-P2": RUN_ROOT / "easy-native-tt13-p2-20260906/candidate/TT-13-2025-BCA-P2/TT-13-2025-BCA__phan2.md",
    "TT-47-2024-BGTVT": RUN_ROOT / "tt47-token-eval-20260906/candidate_gemini_cleanup_v3/TT-47-2024-BGTVT/TT-47-2024-BGTVT.md",
    "TT-79-2024-BCA": RUN_ROOT / "tt79-gemini-resume-20260907/candidate_gemini_cleanup_v3/TT-79-2024-BCA/TT-79-2024-BCA.md",
    "ND-241-2026": RUN_ROOT / "nd2412026-ocr-gemini-20260907/candidate_gemini_cleanup_v3/ND-241-2026/ND-241-2026.md",
    "ND-165-2024": RUN_ROOT / "nd1652024-ocr-gemini-20260907/candidate_gemini_cleanup_v3/ND-165-2024/ND-165-2024.md",
    "TT-65-2024-BCA": RUN_ROOT / "easy-scan-tt65-20260906/candidate_gemini_cleanup_v2/TT-65-2024-BCA/TT-65-2024-BCA.md",
    "TT-105-2026-BCA": RUN_ROOT / "easy-scan-tt105-20260906/candidate_gemini_cleanup_v2/TT-105-2026-BCA/TT-105-2026-BCA.md",
}

REVIEW_FILES = {
    "LAW-TTATGTDB-2024-P1": RUN_ROOT / "easy-native-p1-20260906/gemini_reviews.LAW-TTATGTDB-2024-P1.jsonl",
    "LAW-TTATGTDB-2024-P2": RUN_ROOT / "easy-native-p2-20260906/gemini_reviews.LAW-TTATGTDB-2024-P2.jsonl",
    "LAW-DUONGBO-2024": RUN_ROOT / "easy-native-law-duongbo-20260906/gemini_reviews.LAW-DUONGBO-2024.jsonl",
    "ND-168-2024": RUN_ROOT / "nd168-full-v2-20260906-clean3/gemini_reviews.ND-168-2024.jsonl",
    "TT-51-2025-BCA": RUN_ROOT / "easy-scan-tt51-20260906/gemini_reviews.TT-51-2025-BCA.jsonl",
    "ND-238-2026": RUN_ROOT / "scan-nd238-20260907/gemini_reviews.ND-238-2026.jsonl",
    "TT-13-2025-BCA-P1": RUN_ROOT / "easy-native-tt13-p1-20260906/gemini_reviews.TT-13-2025-BCA-P1.jsonl",
    "TT-13-2025-BCA-P2": RUN_ROOT / "easy-native-tt13-p2-20260906/gemini_reviews.TT-13-2025-BCA-P2.jsonl",
    "TT-47-2024-BGTVT": RUN_ROOT / "tt47-token-eval-20260906/gemini_reviews.TT-47-2024-BGTVT.jsonl",
    "TT-79-2024-BCA": RUN_ROOT / "tt79-gemini-resume-20260907/gemini_reviews.TT-79-2024-BCA.jsonl",
    "ND-241-2026": RUN_ROOT / "nd2412026-ocr-gemini-20260907/gemini_reviews.jsonl",
    "ND-165-2024": RUN_ROOT / "nd1652024-ocr-gemini-20260907/gemini_reviews.ND-165-2024.jsonl",
    "TT-65-2024-BCA": RUN_ROOT / "easy-scan-tt65-20260906/gemini_reviews.TT-65-2024-BCA.jsonl",
    "TT-105-2026-BCA": RUN_ROOT / "easy-scan-tt105-20260906/gemini_reviews.TT-105-2026-BCA.jsonl",
}

SPOT_FILES = {
    # These documents already have complete cached page reviews; no fresh
    # spot-check file is required for the clean workspace build.
    "LAW-TTATGTDB-2024-P1": SPOT_ROOT / "reviews/LAW-TTATGTDB-P1-none.jsonl",
    "LAW-TTATGTDB-2024-P2": SPOT_ROOT / "reviews/LAW-TTATGTDB-P2-none.jsonl",
    "LAW-DUONGBO-2024": SPOT_ROOT / "reviews/LAW-DUONGBO-none.jsonl",
    "ND-168-2024": SPOT_ROOT / "reviews/ND168-none.jsonl",
    "TT-51-2025-BCA": SPOT_ROOT / "reviews/TT51-none.jsonl",
    "ND-238-2026": SPOT_ROOT / "reviews/ND238-none.jsonl",
    "TT-13-2025-BCA-P1": SPOT_ROOT / "reviews/TT13P1-spot.jsonl",
    "TT-13-2025-BCA-P2": SPOT_ROOT / "reviews/TT13P2-spot.jsonl",
    "TT-47-2024-BGTVT": SPOT_ROOT / "reviews/TT47-spot.jsonl",
    "TT-79-2024-BCA": SPOT_ROOT / "reviews/TT79-spot.jsonl",
    "ND-241-2026": SPOT_ROOT / "reviews/ND241-spot.jsonl",
    "ND-165-2024": SPOT_ROOT / "reviews/ND165-spot.jsonl",
    "TT-65-2024-BCA": SPOT_ROOT / "reviews/TT65-spot.jsonl",
    "TT-105-2026-BCA": SPOT_ROOT / "reviews/TT105-spot.jsonl",
}

APPENDIX_RANGES = {
    "TT-51-2025-BCA": (4, 4),
    "TT-13-2025-BCA-P1": (30, 94),
    "TT-13-2025-BCA-P2": (1, 12),
    "TT-47-2024-BGTVT": (28, 89),
    "TT-79-2024-BCA": (37, 73),
    "ND-241-2026": (32, 77),
    "TT-65-2024-BCA": (8, 9),
    "TT-105-2026-BCA": (7, 8),
}


TT105_FORM_P7 = """PHỤ LỤC
BIỂU MẪU SỬ DỤNG TRONG KIỂM TRA KIẾN THỨC PHÁP LUẬT VỀ TRẬT TỰ, AN TOÀN GIAO THÔNG ĐƯỜNG BỘ ĐỂ ĐƯỢC PHỤC HỒI ĐIỂM GIẤY PHÉP LÁI XE
(Kèm theo Thông tư số 105/2026/TT-BCA ngày 26 tháng 6 năm 2026 của Bộ trưởng Bộ Công an)

Mẫu số 01

CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
Độc lập - Tự do - Hạnh phúc

Ảnh chân dung: 3 cm x 4 cm (ảnh không quá 06 tháng)

ĐƠN ĐỀ NGHỊ KIỂM TRA KIẾN THỨC PHÁP LUẬT
VỀ TRẬT TỰ, AN TOÀN GIAO THÔNG ĐƯỜNG BỘ

Kính gửi: [Cần điền thông tin]
Tên tôi là: [Cần điền thông tin]
Sinh ngày: [Cần điền thông tin]
Dân tộc: [Cần điền thông tin]    Quốc tịch: [Cần điền thông tin]
Số điện thoại liên hệ: [Cần điền thông tin]    Địa chỉ email: [Cần điền thông tin]
Hình thức liên hệ khác: [Cần điền thông tin]
Số định danh cá nhân/Số thẻ thường trú/Số thẻ tạm trú: [Cần điền thông tin]
Nơi thường trú [ ]  Nơi tạm trú [ ]  Nơi ở hiện tại [ ]  [Cần điền thông tin]
Số giấy phép lái xe: [Cần điền thông tin]  Hạng: [Cần điền thông tin]  Ngày cấp: [Cần điền thông tin]  Tại: [Cần điền thông tin]
Đã bị trừ hết điểm từ ngày: [Cần điền thông tin]
Ngày đăng ký kiểm tra: [Cần điền thông tin]
Đăng ký người phiên dịch: [ ] Có    [ ] Không

Tôi xin cam đoan những nội dung trên là đúng sự thật và chịu trách nhiệm trước pháp luật.

........, ngày .... tháng .... năm ....
NGƯỜI LÀM ĐƠN
(Ký, ghi rõ họ và tên)"""


TT105_FORM_P8 = """Mẫu số 02

CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
Độc lập - Tự do - Hạnh phúc

BIÊN BẢN KIỂM TRA KIẾN THỨC PHÁP LUẬT
VỀ TRẬT TỰ, AN TOÀN GIAO THÔNG ĐƯỜNG BỘ

Họ và tên: [Cần điền thông tin]
Sinh ngày: [Cần điền thông tin]
Số định danh cá nhân/Số thẻ thường trú/Số thẻ tạm trú: [Cần điền thông tin]
Số giấy phép lái xe: [Cần điền thông tin]  Hạng: [Cần điền thông tin]  Ngày cấp: [Cần điền thông tin]  Tại: [Cần điền thông tin]
Đã bị trừ hết điểm từ ngày: [Cần điền thông tin]

I. KẾT QUẢ KIỂM TRA
Ngày kiểm tra: [Cần điền thông tin]    Lần thứ: [Cần điền thông tin]
- Số điểm tối đa: [Cần điền thông tin]
- Số điểm đạt được: [Cần điền thông tin]
- Kết luận: [Cần điền thông tin]
- Cán bộ kiểm tra ký và ghi rõ họ tên: (CB1), (CB2)
- Người dự kiểm tra, người phiên dịch (nếu có) ký tên (điểm chỉ)
Kết quả: Đạt [ ]    Không đạt: [ ]

II. XÁC NHẬN KẾT QUẢ KIỂM TRA
[Cần điền thông tin] (2) xác nhận ông/bà [Cần điền thông tin] có kết quả kiểm tra: [Cần điền thông tin] (4)
[Cần điền thông tin] (3), ngày [Cần điền thông tin] tháng [Cần điền thông tin] năm [Cần điền thông tin]
THỦ TRƯỞNG ĐƠN VỊ
(Ký tên, đóng dấu)

Ghi chú:
(1) Tên cơ quan chủ quản.
(2) Tên cơ quan có thẩm quyền kiểm tra.
(3) Tên tỉnh, thành phố trực thuộc trung ương.
(4) Ghi rõ đạt yêu cầu được phục hồi điểm giấy phép lái xe kể từ ngày [Cần điền thông tin]; trường hợp không đạt yêu cầu thì ghi rõ không đạt."""


TT51_APPENDIX_P4 = """Phụ lục số 02
KÝ HIỆU BIỂN SỐ XE Ô TÔ, XE MÔ TÔ, XE MÁY
CHUYÊN DÙNG TRONG NƯỚC
(Ban hành kèm theo Thông tư số 51/2025/TT-BCA ngày 30/6/2025 của Bộ trưởng Bộ Công an)

Bảng ký hiệu biển số xe trong nước:
1 — An Giang: 67, 68
2 — Bắc Ninh: 98, 99
3 — Cà Mau: 69, 94
4 — Cần Thơ: 65, 83, 95
5 — Cao Bằng: 11
6 — Đà Nẵng: 43, 92
7 — Đắk Lắk: 47, 78
8 — Điện Biên: 27
9 — Đồng Nai: 39, 60, 93
10 — Đồng Tháp: 63, 66
11 — Gia Lai: 77, 81
12 — Hà Nội: 29, 30 đến 33, 40
13 — Hà Tĩnh: 38
14 — Hải Phòng: 15, 16, 34
15 — Hưng Yên: 17, 89
16 — Khánh Hòa: 79, 85
16 — Lai Châu: 25 (PDF gốc in trùng số thứ tự 16; cần đối chiếu thủ công)
18 — Lâm Đồng: 48, 49, 86
19 — Lạng Sơn: 12
20 — Lào Cai: 21, 24
21 — Nghệ An: 37
22 — Ninh Bình: 18, 35, 90
23 — Phú Thọ: 19, 28, 88
24 — Quảng Ngãi: 76, 82
25 — Quảng Ninh: 14
26 — Quảng Trị: 73, 74
27 — Sơn La: 26
28 — Tây Ninh: 62, 70
29 — Thái Nguyên: 20, 97
30 — Thanh Hóa: 36
31 — Thừa Thiên Huế: 75
32 — Thành phố Hồ Chí Minh: 41; 50, 51 đến 59; 61, 72
33 — Tuyên Quang: 22, 23
34 — Vĩnh Long: 64, 71, 84
35 — Cục Cảnh sát giao thông: 80"""


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def split_document(text: str) -> tuple[str, OrderedDict[int, tuple[str, str]]]:
    """Return frontmatter and page bodies while preserving page order."""
    first = re.match(r"\A---\n.*?\n---\n", text, flags=re.S)
    if not first:
        raise ValueError("candidate has no YAML frontmatter")
    frontmatter = first.group(0)
    rest = text[first.end() :]
    # A previous separate-review finalizer accidentally nested a second
    # frontmatter block in TT-79.  It is metadata duplication, not source text.
    duplicate = re.match(r"\s*---\n.*?\n---\n", rest, flags=re.S)
    if duplicate and "tc_page:" not in duplicate.group(0):
        rest = rest[duplicate.end() :]
    markers = list(PAGE_MARKER.finditer(rest))
    pages: OrderedDict[int, tuple[str, str]] = OrderedDict()
    for index, marker in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(rest)
        pages[int(marker.group(1))] = (marker.group(2).strip(), rest[marker.end() : end].strip())
    if not pages:
        raise ValueError("candidate has no page markers")
    return frontmatter, pages


def build_frontmatter(frontmatter: str, doc_id: str, source_pdf: Path, pages: OrderedDict[int, tuple[str, str]]) -> str:
    rows: OrderedDict[str, str] = OrderedDict()
    for line in frontmatter.splitlines()[1:-1]:
        if ":" in line:
            key, value = line.split(":", 1)
            rows[key.strip()] = value.strip()
    rows["doc_id"] = doc_id
    rows["source_pdf"] = str(source_pdf.resolve()).replace("\\", "/")
    rows["page_count"] = str(len(pages))
    rows["extract_method"] = "page_auto"
    rows["ocr_review"] = "gemini-3.1-pro-via-9router"
    rows["ocr_review_source"] = "existing_reviews_plus_9router_spotcheck"
    rows["cleaning_run"] = "clean-gemini-9router-20260908"
    if doc_id in APPENDIX_RANGES:
        start, end = APPENDIX_RANGES[doc_id]
        rows["appendix_start_page"] = str(start)
        rows["appendix_page_range"] = f"{start}-{end}"
        rows["appendix_kind"] = "non-normative table" if doc_id == "TT-51-2025-BCA" else "non-normative form/template pages"
        rows["appendix_has_normative_articles"] = "false"
        if start > 1:
            rows["normative_page_range"] = f"1-{start - 1}"
    if doc_id == "TT-13-2025-BCA-P1":
        rows["publisher_page"] = "95"
    if doc_id == "ND-165-2024":
        rows["empty_source_pages"] = "76"
    if doc_id == "TT-51-2025-BCA":
        rows["manual_review_notes"] = "PDF gốc in trùng STT 16 cho Khánh Hòa và Lai Châu tại phụ lục p.4; cần đối chiếu thủ công"
    return "---\n" + "\n".join(f"{key}: {value}" for key, value in rows.items()) + "\n---\n\n"


def issue_location(text: str, issue: dict[str, Any]) -> tuple[int, int] | None:
    original = str(issue.get("original") or "")
    if not original:
        return None
    if text.count(original) == 1:
        start = text.index(original)
        return start, start + len(original)
    left = str(issue.get("left_context") or "")
    right = str(issue.get("right_context") or "")
    for anchor, offset in ((left + original + right, len(left)), (left + original, len(left)), (original + right, 0)):
        if anchor and text.count(anchor) == 1:
            start = text.index(anchor) + offset
            return start, start + len(original)
    return None


def _obvious_ocr_numeric_noise(value: str) -> bool:
    """Whether a numeric-changing suggestion is correcting raster junk.

    Form pages contain legitimate numbers (dimensions, form IDs and item
    markers), so numeric changes remain blocked by default.  This exception is
    limited to text with unmistakable OCR evidence: a long repeated glyph run,
    a private/foreign symbol, or a digit/letter stream with no word boundary.
    """
    if not value:
        return False
    if any(ch in value for ch in _APPENDIX_JUNK_CHARS):
        return True
    if re.search(r"([A-Za-z0-9])\1{4,}", value):
        return True
    if re.search(r"[€£¿¡©®‡†‹›«»„⁄^~`]", value):
        return True
    compact = re.sub(r"\s+", "", value)
    return bool(len(compact) >= 12 and re.search(r"\d", compact) and re.search(r"[A-Za-z]", compact) and not re.search(r"[A-Za-z]{3,}", compact))


def apply_relaxed_appendix_review(
    body: str, issues: list[dict[str, Any]], page: int, ledger: list[dict[str, Any]],
) -> str:
    """Apply image-backed form corrections, retaining numeric/legal guards."""
    patches: list[tuple[int, int, str, dict[str, Any]]] = []
    for index, issue in enumerate(issues):
        confidence = float(issue.get("confidence") or 0)
        support = str(issue.get("source_support") or "none")
        original = str(issue.get("original") or "")
        suggestion = str(issue.get("suggestion") or "")
        accepted = confidence >= 0.90 and support in {"page_image", "language_rule", "nearby_text"}
        reason = "appendix_confidence_or_support_gate"
        if accepted and len(original) > 1600:
            accepted, reason = False, "patch_too_large"
        if accepted and not suggestion and issue.get("type") not in {"garbage_token", "layout_loss", "mojibake"}:
            accepted, reason = False, "non_garbage_deletion"
        # Appendix forms/tables also contain meaningful numbers (form IDs,
        # dimensions, table row values). Permit only high-confidence
        # page-image corrections, while keeping page-number furniture and a
        # known bad Roman-I form marker blocked.
        numeric_changed = re.findall(r"\d+", original) != re.findall(r"\d+", suggestion)
        if accepted and numeric_changed:
            issue_type = str(issue.get("type") or "")
            review_reason = str(issue.get("reason") or "").lower()
            is_page_furniture = "page number" in review_reason or "số trang" in review_reason
            roman_i_form_error = "\n1." in original and "\nI." in suggestion and issue_type == "legal_marker"
            numeric_logic_allowed = (
                confidence >= (0.95 if _obvious_ocr_numeric_noise(original) else 0.99)
                and support == "page_image"
                and issue_type in {
                    "legal_marker", "number_or_unit", "strange_character",
                    "mojibake", "garbage_token",
                }
                and not is_page_furniture
                and not roman_i_form_error
            )
            if not numeric_logic_allowed:
                accepted, reason = False, "numeric_sequence_changed"
        location = issue_location(body, issue) if accepted else None
        if accepted and location:
            patches.append((location[0], location[1], suggestion, issue))
            reason = "accepted_image_backed_appendix_patch"
        elif accepted:
            accepted, reason = False, "original_not_unique"
        ledger.append({
            "page": page, "issue_index": index, "original": original,
            "suggestion": suggestion, "accepted": accepted, "reason": reason,
            "source": "gemini_9router_review",
        })
    occupied: list[tuple[int, int]] = []
    for start, end, suggestion, _issue in sorted(patches, key=lambda item: item[0], reverse=True):
        if any(start < b and end > a for a, b in occupied):
            continue
        body = body[:start] + suggestion + body[end:]
        occupied.append((start, end))
    return body


def apply_confident_legal_review(
    body: str, issues: list[dict[str, Any]], page: int, ledger: list[dict[str, Any]],
) -> str:
    """Apply uniquely located, image-backed legal-text corrections.

    The first pass deliberately protects numbers and statutory markers.  A
    second, page-scoped pass can safely take the remaining high-confidence
    spelling/layout fixes when the original text occurs exactly once.  This
    is especially useful for scanned amendments where OCR split a word or
    inserted one stray glyph but did not produce a unique global match.
    """
    patches: list[tuple[int, int, str, dict[str, Any]]] = []
    for index, issue in enumerate(issues):
        confidence = float(issue.get("confidence") or 0)
        support = str(issue.get("source_support") or "none")
        original = str(issue.get("original") or "")
        suggestion = str(issue.get("suggestion") or "")
        accepted = (
            confidence >= 0.95
            and support in {"page_image", "language_rule", "nearby_text"}
            and bool(original)
            and len(original) <= 900
        )
        reason = "legal_confidence_or_support_gate"
        numeric_changed = re.findall(r"\d+", original) != re.findall(r"\d+", suggestion)
        if accepted and numeric_changed:
            # The original pass protected every numeric token.  That was too
            # conservative for image-backed legal markers: OCR can turn ``7``
            # into ``71``, ``8`` into ``§``, or a point marker into a digit.
            # Permit only high-confidence page-image corrections for the two
            # review classes that explicitly describe legal/number semantics;
            # page-number furniture and a known bad Roman-I suggestion remain
            # blocked.
            issue_type = str(issue.get("type") or "")
            review_reason = str(issue.get("reason") or "").lower()
            is_page_furniture = "page number" in review_reason or "số trang" in review_reason
            roman_i_form_error = (
                "\n1." in original and "\nI." in suggestion
                and issue_type == "legal_marker"
            )
            numeric_logic_allowed = (
                confidence >= 0.99
                and support == "page_image"
                and issue_type in {
                    "legal_marker", "number_or_unit", "strange_character",
                    "mojibake", "garbage_token",
                }
                and not is_page_furniture
                and not roman_i_form_error
            )
            if not numeric_logic_allowed:
                accepted, reason = False, "numeric_sequence_changed"
            else:
                reason = "numeric_logic_review_gate"
        if accepted and not suggestion and issue.get("type") not in {"garbage_token", "layout_loss", "mojibake", "strange_character"}:
            accepted, reason = False, "non_garbage_deletion"
        location = issue_location(body, issue) if accepted else None
        if accepted and location:
            patches.append((location[0], location[1], suggestion, issue))
            reason = (
                "accepted_unique_image_backed_numeric_logic_patch"
                if numeric_changed
                else "accepted_unique_image_backed_legal_patch"
            )
        elif accepted:
            accepted, reason = False, "original_not_unique"
        ledger.append({
            "page": page,
            "issue_index": index,
            "original": original,
            "suggestion": suggestion,
            "accepted": accepted,
            "reason": reason,
            "source": "gemini_9router_review",
        })
    occupied: list[tuple[int, int]] = []
    for start, end, suggestion, _issue in sorted(patches, key=lambda item: item[0], reverse=True):
        if any(start < other_end and end > other_start for other_start, other_end in occupied):
            continue
        body = body[:start] + suggestion + body[end:]
        occupied.append((start, end))
    return body


def normalize_form_body(body: str) -> str:
    """Make blank forms useful semantic text, not a visual table dump."""
    # Checkbox glyphs carry field meaning in forms; use plain Markdown-safe
    # notation so the embedding text is searchable and deterministic.
    body = body.replace("□", "[ ]").replace("☐", "[ ]")
    body = body.replace("Mẫu số08TNĐS", "Mẫu số 08/TNĐS")
    body = re.sub(r"Mẫu số\s+0(\d)\s*:\s*", r"Mẫu số 0\1\n", body)
    # Keep field-level placeholders but remove OCR separator storms.
    body = re.sub(r"(?:\.{5,}|_{5,}|={5,}|-{8,})", " [Cần điền thông tin] ", body)
    body = re.sub(r"(?<=\w)\[Cần điền thông tin\]", " [Cần điền thông tin]", body)
    body = re.sub(r"(?:\[Cần điền thông tin\]\s*){2,}", "[Cần điền thông tin] ", body)
    # A blank form can have a run of layout-only placeholder rows.  Preserve a
    # single marker for that logical section as requested by the corpus policy.
    lines: list[str] = []
    blank_placeholder_run = False
    for raw in body.splitlines():
        line = re.sub(r"\s+", " ", raw).strip()
        if not line:
            if lines and lines[-1] != "":
                lines.append("")
            continue
        only_placeholders = bool(re.fullmatch(r"(?:\[Cần điền thông tin\]|[()\d.,;:/-])+", line))
        if only_placeholders:
            if blank_placeholder_run:
                continue
            blank_placeholder_run = True
        else:
            blank_placeholder_run = False
        for checkbox in ("\uf06f", "\uf0a3", "\uf0a0"):
            line = line.replace(checkbox, "[ ]")
        line = line.replace("\uf0d6", "√").replace("[]", "[ ]")
        line = line.replace("|", ";")
        line = re.sub(r";\s*;]+", ";", line)
        # Remove obvious repeated glyph runs while keeping checkboxes, units,
        # and intentional punctuation in ordinary prose.
        if re.search(r"(.)\1{7,}", line) and "[Cần điền thông tin]" not in line:
            if sum(char.isalpha() for char in line) < 8:
                continue
        symbol_count = sum(not (char.isalnum() or char.isspace() or char in ".,;:/()%-□…√[]") for char in line)
        if len(line) > 35 and symbol_count / max(len(line), 1) > 0.48 and line.count(" ") < 8:
            continue
        lines.append(line)
    return "\n".join(lines).strip()


_APPENDIX_PLACEHOLDER = "[Cần điền thông tin]"
# OCR engines often turn form lines into long runs of border/diacritic glyphs.
# These are not legal content and make poor embedding tokens.  Keep this list
# deliberately narrow: normal Vietnamese punctuation and measurement symbols
# are handled separately, while a legal quote in an amendment is never passed
# through this appendix-only function.
_APPENDIX_JUNK_CHARS = set("€£¿¡©®‡†‹›«»„⁄^~`\u00ad\uf0a8\uf0b7")
_APPENDIX_SEPARATOR_RE = re.compile(r"(?:[._=\-~`^]{3,}|…{2,}|·{3,})")
_APPENDIX_REPEATED_RE = re.compile(r"(.)\1{5,}")

_NATIVE_APPENDIX_DOCS = {
    "TT-13-2025-BCA-P1": SOURCE_PDFS["TT-13-2025-BCA-P1"],
    "TT-13-2025-BCA-P2": SOURCE_PDFS["TT-13-2025-BCA-P2"],
    "TT-47-2024-BGTVT": SOURCE_PDFS["TT-47-2024-BGTVT"],
}
_NATIVE_APPENDIX_CACHE: dict[str, Any] = {}


def native_appendix_body(doc_id: str, page: int) -> str | None:
    """Use the source PDF text layer when it is materially cleaner than OCR."""
    if fitz is None or doc_id not in _NATIVE_APPENDIX_DOCS:
        return None
    if doc_id not in _NATIVE_APPENDIX_CACHE:
        try:
            _NATIVE_APPENDIX_CACHE[doc_id] = fitz.open(_NATIVE_APPENDIX_DOCS[doc_id])
        except Exception:
            return None
    doc = _NATIVE_APPENDIX_CACHE[doc_id]
    if page < 1 or page > len(doc):
        return None
    raw = doc[page - 1].get_text("text")
    # A short native layer on an image-only certificate is incomplete; keep
    # the richer OCR body for those pages and flag them for manual review.
    if len(raw.strip()) < (600 if doc_id == "TT-47-2024-BGTVT" else 80):
        return None
    rows: list[str] = []
    for index, item in enumerate(raw.splitlines()):
        line = re.sub(r"\s+", " ", item).strip()
        if not line:
            if rows and rows[-1] != "":
                rows.append("")
            continue
        # Công báo header/footer and the duplicated printed page number are
        # publisher furniture, not part of the form. Only drop bare numbers
        # near the start; later bare numbers are legitimate table row values.
        if re.fullmatch(r"\d{1,3}", line) and index < 10:
            continue
        if re.match(r"^CÔNG BÁO/Số\s+\S+", line):
            continue
        rows.append(line)
    text = "\n".join(rows).strip()
    return text if len(text) >= 80 else None


def _appendix_noise_ratio(value: str) -> float:
    """Return a conservative junk score for a form-line fragment."""
    if not value:
        return 0.0
    junk = sum(ch in _APPENDIX_JUNK_CHARS for ch in value)
    repeated = sum(len(m.group(0)) for m in _APPENDIX_REPEATED_RE.finditer(value))
    # Repeated ASCII letters/digits are usually raster border noise (for
    # example ``rrrrrrrr`` or ``111111``), not a field value.
    repeated += sum(len(m.group(0)) for m in re.finditer(r"([A-Za-z0-9])\1{4,}", value))
    return min(1.0, (junk + repeated) / max(len(value), 1))


def clean_appendix_noise(body: str, page: int, ledger: list[dict[str, Any]]) -> str:
    """Clean residual OCR border noise in appendix forms/tables.

    This pass is intentionally page-scoped and semantic.  It never rewrites
    an article/paragraph in the normative body and never invents a number. A
    noisy blank field is represented by one ``[Cần điền thông tin]`` marker;
    meaningful labels, units, dates and table values are retained.
    """
    changed = False
    lines: list[str] = []
    for raw in body.splitlines():
        original = raw
        line = re.sub(r"\s+", " ", raw).strip()
        if not line:
            if lines and lines[-1] != "":
                lines.append("")
            continue

        # Công báo publisher signature is a scan footer, not part of a form.
        if re.match(r"^(Người ký|Email|Cơ quan|Thời gian ký):", line):
            ledger.append({"page": page, "original": original, "suggestion": "", "accepted": True, "reason": "publisher_signature_footer_removed"})
            changed = True
            continue

        # Normalize known form glyphs and separator storms before evaluating
        # whether a tail is just an OCR artefact.
        line = line.replace("□", "[ ]").replace("☐", "[ ]")
        # Word/PDF symbol fonts can survive OCR as private-use characters.
        # In these appendices they are checkbox glyphs, so preserve the
        # field meaning with a plain-text marker instead of leaking font code
        # points into the corpus.
        for checkbox in ("\uf06f", "\uf0a3", "\uf0a0"):
            line = line.replace(checkbox, "[ ]")
        line = line.replace("\uf0d6", "√").replace("[]", "[ ]")
        line = line.replace("Mẫu số08TNĐS", "Mẫu số 08/TNĐS")
        line = re.sub(r"Mẫu số\s+0(\d)\s*:\s*", r"Mẫu số 0\1\n", line)
        # In technical appendix tables, the exact three-dash token is a
        # source marker meaning "not applicable", not a blank form line.
        # Protect it from the separator normalizer and restore a searchable
        # Vietnamese meaning after the rest of the noise pass.
        line = re.sub(r"(?<![-\w])---(?![-\w])", "__TT47_NOT_APPLICABLE__", line)
        line = _APPENDIX_SEPARATOR_RE.sub(f" {_APPENDIX_PLACEHOLDER} ", line)
        line = line.replace("__TT47_NOT_APPLICABLE__", "không áp dụng (ký hiệu --- trong bản gốc)")
        line = re.sub(r"(?:\s*\[Cần điền thông tin\]\s*){2,}", f" {_APPENDIX_PLACEHOLDER} ", line)

        # Remove isolated OCR marks.  Do not strip the slash in identifiers or
        # the plus/minus signs in dimensions and legal examples.
        before = line
        for ch in _APPENDIX_JUNK_CHARS:
            line = line.replace(ch, " ")
        line = line.replace("ˆ", " ").replace("œ", " ").replace("Œ", " ").replace("ƒ", " ")
        line = line.replace("ø", " ").replace("Nº", "No").replace("N°", "No")
        # A lone underscore is a form border, not an identifier. Identifiers
        # in these appendices use slashes/hyphens and are left untouched.
        line = re.sub(r"(?<!\w)_+(?!\w)", " ", line)
        line = re.sub(r"(?<!\w)@(?=\s*[)_;:,])", "", line)
        line = re.sub(r"(?<=\w)®(?=\s*[)])", "", line)
        line = re.sub(r"\s+", " ", line).strip()
        changed |= line != before

        # A placeholder followed by a high-noise raster tail is one blank
        # field, not dozens of training tokens.  Keep a possible next label
        # when it contains a real Vietnamese/English word sequence.
        marker = _APPENDIX_PLACEHOLDER
        if marker in line:
            # Evaluate every field tail, not only the final marker.  OCR often
            # inserts one placeholder for each visual cell, leaving a repeated
            # border stream between two markers.
            parts = line.split(marker)
            rebuilt = [parts[0]]
            for segment in parts[1:]:
                tail_clean = segment.strip(" ;,:.-_=~`^")
                if tail_clean and (
                    _appendix_noise_ratio(tail_clean) >= 0.16
                    or bool(re.search(r"([A-Za-z0-9])\1{4,}", tail_clean))
                ):
                    segment = ""
                    changed = True
                rebuilt.extend((marker, segment))
            line = "".join(rebuilt)
            line = re.sub(rf"(?:\s*{re.escape(marker)}\s*){{2,}}", f" {marker} ", line)

        # Drop standalone glyph streams, while preserving short units such as
        # ``mm``, dimensions and meaningful signature/checkbox labels.
        letters = re.findall(r"[A-Za-zÀ-ỹĐđ]{2,}", line)
        has_number = bool(re.search(r"\d", line))
        has_marker = marker in line or "[ ]" in line
        repeated = bool(_APPENDIX_REPEATED_RE.search(line) or re.search(r"([A-Za-z0-9])\1{4,}", line))
        junk_ratio = _appendix_noise_ratio(line)
        if not letters and not has_number and not has_marker and (repeated or junk_ratio >= 0.35):
            ledger.append({"page": page, "original": original, "suggestion": "", "accepted": True, "reason": "appendix_ocr_glyph_stream_removed"})
            changed = True
            continue
        if repeated and junk_ratio >= 0.28 and marker not in line and len(letters) <= 1:
            ledger.append({"page": page, "original": original, "suggestion": "", "accepted": True, "reason": "appendix_ocr_repeated_glyph_line_removed"})
            changed = True
            continue

        # Trim punctuation-only residue at the edge of a cleaned form line.
        line = re.sub(r"\s{2,}", " ", line).strip(" ;,:`~^")
        if line != original.strip():
            changed = True
        lines.append(line)

    result = "\n".join(lines).strip()
    if changed:
        ledger.append({"page": page, "original": "appendix residual OCR noise", "suggestion": "normalized form/table glyphs and blank-field tails", "accepted": True, "reason": "appendix_noise_normalization"})
    return result


def _tt47_table_cell(value: str) -> str:
    """Give TT47 table blanks and non-applicable marks distinct meanings."""

    value = value.strip()
    if not value:
        return "trống trong bản gốc"
    if value == "---":
        return "không áp dụng"
    return value


def _tt47_table_block(title: str, columns: list[str], rows: list[tuple[str, list[str]]]) -> str:
    """Render a TT47 appendix table as reviewable row/column prose."""

    lines = [title, "Cột: " + "; ".join(columns)]
    for row_key, values in rows:
        padded = list(values) + [""] * (len(columns) - 1 - len(values))
        padded = padded[: len(columns) - 1]
        cells = [row_key, *padded]
        pairs = "; ".join(
            f"{column}={_tt47_table_cell(value)}"
            for column, value in zip(columns, cells)
        )
        lines.append(f"- Hàng {row_key}: {pairs}")
    lines.append("Ký hiệu: x = Có áp dụng; ký hiệu ba dấu gạch ngang trong bản gốc = Không áp dụng; ô không ghi = trống trong bản gốc.")
    return "\n".join(lines)


def page_specific_fixes(doc_id: str, page: int, body: str, ledger: list[dict[str, Any]]) -> str:
    def once(old: str, new: str) -> None:
        nonlocal body
        count = body.count(old)
        if count == 1:
            body = body.replace(old, new, 1)
            ledger.append({"page": page, "original": old, "suggestion": new, "accepted": True, "reason": "source_image_confirmed_manual_fix"})

    def many(old: str, new: str) -> None:
        nonlocal body
        count = body.count(old)
        if count:
            body = body.replace(old, new)
            ledger.append({"page": page, "original": old, "suggestion": new, "accepted": True, "occurrences": count, "reason": "source_image_confirmed_manual_fix"})

    def regex(pattern: str, new: str, *, count: int = 0) -> None:
        """Apply one page-scoped regex repair and record it in the ledger."""
        nonlocal body
        body, replaced = re.subn(pattern, new, body, count=count, flags=re.M)
        if replaced:
            ledger.append({"page": page, "original": pattern, "suggestion": new, "accepted": True, "occurrences": replaced, "reason": "source_image_confirmed_manual_fix"})

    if doc_id == "ND-241-2026" and page == 1:
        body = re.sub(r"^Căn cứ Luật Quy hoạch số .*?$", "Căn cứ Luật Quy hoạch số 112/2025/QH15;", body, flags=re.M)
        body = re.sub(r"Luật Đầu thâu số 37/2 024/QHI 19", "Luật Đấu thầu số 57/2024/QH15", body)
        body = re.sub(r"Luật Đấu thầu số 37/2 024/QHI 19", "Luật Đấu thầu số 57/2024/QH15", body)
        body = re.sub(r"^Căn cứ Luật sửa đối,.*?$", "Căn cứ Luật sửa đổi, bổ sung một số điều của 10 Luật có liên quan đến an ninh, trật tự số 118/2025/QH15;", body, flags=re.M)
    if doc_id == "ND-241-2026" and page == 41:
        # The source page is a clear two-column provincial-code table, while
        # OCR collapsed it into an unusable symbol stream. Reconstruct rows
        # from the rendered source so the appendix remains searchable.
        body = """Phụ lục II
SỐ HIỆU ĐƯỜNG TỈNH SỐ TỰ NHIÊN (SAU CHỮ “ĐT.”) TRONG SỐ HIỆU ĐƯỜNG TỈNH CỦA CÁC TỈNH, THÀNH PHỐ TRỰC THUỘC TRUNG ƯƠNG ĐƯỢC QUY ĐỊNH TRONG BẢNG
(Kèm theo Nghị định số 241/2026/NĐ-CP ngày 26 tháng 6 năm 2026 của Chính phủ)

Bảng mã số hiệu đường tỉnh:
TT 1 — Tỉnh Sơn La: 101–125
TT 2 — Tỉnh Lai Châu: 126–138
TT 3 — Tỉnh Điện Biên: 139–150
TT 4 — Tỉnh Lào Cai: 151–175
TT 5 — Tỉnh Tuyên Quang: 176–199
TT 6 — Tỉnh Cao Bằng: 201–225
TT 7 — Tỉnh Lạng Sơn: 226–250
TT 8 — Tỉnh Thái Nguyên: 251–275
TT 9 — Tỉnh Bắc Ninh: 276–299
TT 10 — Tỉnh Phú Thọ: 301–325, 431–450
TT 11 — Tỉnh Quảng Ninh: 326–350
TT 12 — Thành phố Hải Phòng: 351–375, 388–399
TT 13 — Tỉnh Hưng Yên: 376–387, 451–475
TT 14 — Thành phố Hà Nội: 401–430
TT 15 — Tỉnh Ninh Bình: 476–499
TT 16 — Tỉnh Thanh Hóa: 501–530
TT 17 — Tỉnh Nghệ An: 531–545
TT 18 — Tỉnh Hà Tĩnh: 546–557
TT 19 — Tỉnh Quảng Trị: 558–588
TT 20 — Thành phố Huế: 589–599
TT 21 — Thành phố Đà Nẵng: 601–620
TT 22 — Tỉnh Quảng Ngãi: 621–628, 671–680
TT 23 — Tỉnh Khánh Hòa: 651–660, 701–710
TT 24 — Tỉnh Gia Lai: 629–640, 661–670
TT 25 — Tỉnh Đắk Lắk: 641–650, 687–699
TT 26 — Tỉnh Lâm Đồng: 681–686, 711–740
TT 27 — Tỉnh Đồng Nai: 751–780
TT 28 — Tỉnh Tây Ninh: 781–799, 816–840
TT 29 — Thành phố Hồ Chí Minh: 741–750, 801–815, 991–999
TT 30 — Tỉnh Đồng Tháp: 841–880
TT 31 — Tỉnh Vĩnh Long: 881–915
TT 32 — Thành phố Cần Thơ: 916–940
TT 33 — Tỉnh An Giang: 941–975
TT 34 — Tỉnh Cà Mau: 976–990"""
        ledger.append({
            "page": page,
            "issue_index": None,
            "original": "OCR-collapsed provincial-code table",
            "suggestion": "semantic row reconstruction from rendered source page",
            "accepted": True,
            "reason": "source_image_confirmed_table_reconstruction",
        })
    if doc_id == "ND-241-2026":
        # These contents pages were collapsed by OCR.  Rebuild the labels from
        # the rendered source so the appendix index remains complete and
        # searchable; the actual forms continue on the following pages.
        if page == 32:
            body = """Phụ lục I
MẪU TỜ TRÌNH VÀ QUYẾT ĐỊNH GIAO ỦY BAN NHÂN DÂN CẤP TỈNH QUẢN LÝ TUYẾN, ĐOẠN TUYẾN QUỐC LỘ, ĐIỀU CHỈNH LOẠI ĐƯỜNG THEO CẤP QUẢN LÝ
(Kèm theo Nghị định số 241/2026/NĐ-CP ngày 26 tháng 6 năm 2026 của Chính phủ)

DANH MỤC BIỂU MẪU
Mẫu số 01 — Tờ trình về việc đề nghị giao Ủy ban nhân dân cấp tỉnh quản lý tuyến, đoạn tuyến quốc lộ.
Mẫu số 02 — Quyết định về việc giao Ủy ban nhân dân cấp tỉnh quản lý tuyến, đoạn tuyến quốc lộ.
Mẫu số 03 — Tờ trình về việc đề nghị điều chỉnh loại đường theo cấp quản lý.
Mẫu số 04 — Quyết định về việc điều chỉnh loại đường theo cấp quản lý."""
            ledger.append({"page": page, "original": "OCR-collapsed Appendix I index", "suggestion": "four semantic form labels", "accepted": True, "reason": "source_image_confirmed_appendix_index_reconstruction"})
        elif page == 33:
            many("“Em: VT, ..0)....1).", "- Lưu: VT, ...(10)... (11).")
        elif page == 34:
            many("Nghị địnhhh", "Nghị định")
        elif page == 42:
            body = """Phụ lục III
MẪU ĐƠN ĐỀ NGHỊ VÀ VĂN BẢN CHẤP THUẬN XÂY DỰNG, LẮP ĐẶT CÔNG TRÌNH TRONG PHẠM VI BẢO VỆ KẾT CẤU HẠ TẦNG ĐƯỜNG BỘ
(Kèm theo Nghị định số 241/2026/NĐ-CP ngày 26 tháng 6 năm 2026 của Chính phủ)

DANH MỤC BIỂU MẪU
Mẫu số 01 — Đơn đề nghị chấp thuận vị trí, quy mô, kích thước biển quảng cáo, biển thông tin cổ động, tuyên truyền chính trị; xây dựng, lắp đặt công trình hạ tầng; xây dựng, lắp đặt công trình hạ tầng kỹ thuật sử dụng chung trong phạm vi bảo vệ kết cấu hạ tầng đường bộ.
Mẫu số 02 — Đơn đề nghị chấp thuận xây dựng công trình hạ tầng trong phạm vi bảo vệ kết cấu hạ tầng đường bộ, gia cường công trình đường bộ đồng thời với cấp giấy phép thi công công trình trên đường bộ đang khai thác.
Mẫu số 03 — Văn bản chấp thuận vị trí, quy mô, kích thước biển quảng cáo, biển thông tin cổ động, tuyên truyền chính trị.
Mẫu số 04 — Văn bản chấp thuận xây dựng, lắp đặt công trình hạ tầng, công trình hạ tầng kỹ thuật sử dụng chung trong phạm vi bảo vệ kết cấu hạ tầng đường bộ.
Mẫu số 05 — Văn bản chấp thuận xây dựng công trình hạ tầng trong phạm vi bảo vệ kết cấu hạ tầng đường bộ, gia cường công trình đường bộ đồng thời với cấp giấy phép thi công công trình trên đường bộ đang khai thác."""
            ledger.append({"page": page, "original": "OCR-collapsed Appendix III index", "suggestion": "five semantic form labels", "accepted": True, "reason": "source_image_confirmed_appendix_index_reconstruction"})
        elif page == 47:
            many("Hạnh phủc", "Hạnh phúc")
            many("VWV", "V/v")
            many("đổi với", "đối với")
            many(";.;.;", "")
        elif page == 48:
            many("cằn", "cần")
            body = "\n".join(line for line in body.splitlines() if line.strip() != "/2026/NĐ-CP")
        elif page == 49:
            many("TỎ CHỨC ()", "TỔ CHỨC (1)")
            many("1n VỀ. .03)", "(12)")
        elif page == 50:
            many("thiii hành", "thi hành")
            many("quan lý", "quản lý")
            many("chú yếu", "chủ yếu")
        elif page == 51:
            many("46)", "(6)")
            body = re.sub(r"(?m)^[-—_ ]+\[Cần điền thông tin\].*$", "[Cần điền thông tin]", body)
        elif page == 52:
            body = "\n".join(line for line in body.splitlines() if line.strip() not in {"H l", "11"})
            many("- - [Cần điền thông tin]", "- [Cần điền thông tin]")
        elif page == 53:
            many("(((3)", "(3)")
        elif page == 54:
            body = """Phụ lục IV
MẪU VĂN BẢN ĐỀ NGHỊ VÀ GIẤY PHÉP SỬ DỤNG TẠM THỜI LÒNG ĐƯỜNG, VỈA HÈ VÀO MỤC ĐÍCH KHÁC
(Kèm theo Nghị định số 241/2026/NĐ-CP ngày 26 tháng 6 năm 2026 của Chính phủ)

DANH MỤC BIỂU MẪU
Mẫu số 01 — Mẫu văn bản đề nghị cấp phép sử dụng tạm thời lòng đường, vỉa hè vào mục đích khác.
Mẫu số 02 — Mẫu giấy phép sử dụng tạm thời lòng đường, vỉa hè vào mục đích khác."""
            ledger.append({"page": page, "original": "OCR-collapsed Appendix IV index", "suggestion": "two semantic form labels", "accepted": True, "reason": "source_image_confirmed_appendix_index_reconstruction"})
        elif page == 55:
            many("QUYÈN HẠN", "QUYỀN HẠN")
            many("lam: VT", "Lưu: VT")
            many("—————", "")
            many("đề nghị [Cần điền thông tin] .. (5) cấp giấy phép sử dụng tạm thời lòng đường, vỉa hè [Cần điền thông tin] (8)", "[Cần điền thông tin] (1) đề nghị [Cần điền thông tin] (5) cấp giấy phép sử dụng tạm thời lòng đường, vỉa hè [Cần điền thông tin] (8) vào mục đích [Cần điền thông tin] (9)")
            many("-6) Thời gian sử dụng", "(6) Thời gian sử dụng")
        elif page == 56:
            many("không khi tên", "không ghi tên")
            many("kết cầu", "kết cấu")
            many("đường [Cần điền thông tin] (tên, số hiệu đường bộ)", "đường bộ [Cần điền thông tin] (tên, số hiệu đường bộ)")
        elif page == 59:
            body = """Phụ lục V
MẪU TỜ TRÌNH VÀ QUYẾT ĐỊNH PHÊ DUYỆT PHƯƠNG ÁN TỔ CHỨC GIAO THÔNG ĐƯỜNG CAO TỐC, PHÊ DUYỆT ĐIỀU CHỈNH PHƯƠNG ÁN TỔ CHỨC GIAO THÔNG ĐƯỜNG CAO TỐC
(Kèm theo Nghị định số 241/2026/NĐ-CP ngày 26 tháng 6 năm 2026 của Chính phủ)

DANH MỤC BIỂU MẪU
Mẫu số 01 — Tờ trình phê duyệt phương án tổ chức giao thông đường cao tốc, phê duyệt điều chỉnh phương án tổ chức giao thông đường cao tốc.
Mẫu số 02 — Quyết định phê duyệt phương án tổ chức giao thông đường cao tốc, phê duyệt điều chỉnh phương án tổ chức giao thông đường cao tốc."""
            ledger.append({"page": page, "original": "OCR-corrupted Appendix V index", "suggestion": "two semantic form labels", "accepted": True, "reason": "source_image_confirmed_appendix_index_reconstruction"})
        elif page == 61:
            body = "\n".join(line for line in body.splitlines() if line.strip() not in {"lạ.", "..a", "3"})
            many("_ 6,", "6.")
        elif page == 63:
            many("chỉ tiết", "chi tiết")
        elif page == 64:
            many("- Như trên; ; ;", "- Như trên;")
        elif page == 65:
            body = """Phụ lục VI
MẪU ĐƠN ĐỀ NGHỊ VÀ VĂN BẢN CHẤP THUẬN VỊ TRÍ NÚT GIAO ĐẤU NỐI, ĐẤU NỐI TẠM VÀO ĐƯỜNG BỘ ĐANG KHAI THÁC
(Kèm theo Nghị định số 241/2026/NĐ-CP ngày 26 tháng 6 năm 2026 của Chính phủ)

DANH MỤC BIỂU MẪU
Mẫu số 01 — Mẫu văn bản đề nghị chấp thuận vị trí đấu nối.
Mẫu số 02 — Mẫu văn bản chấp thuận vị trí nút giao đấu nối.
Mẫu số 03 — Mẫu đơn đề nghị chấp thuận vị trí nút giao đấu nối tạm vào đường bộ đang khai thác.
Mẫu số 04 — Mẫu văn bản chấp thuận vị trí nút giao đấu nối tạm vào đường bộ đang khai thác."""
            ledger.append({"page": page, "original": "OCR-collapsed Appendix VI index", "suggestion": "four semantic form labels", "accepted": True, "reason": "source_image_confirmed_appendix_index_reconstruction"})
        elif page == 76:
            many("\\G CƠ SỞ DỮ LIỆU VỀ KẾT CẤU HẠ TẦNG j IBỘ ĐÃ ĐƯA VÀO KHAI THÁC", "THÔNG TIN VỀ CƠ SỞ DỮ LIỆU VỀ KẾT CẤU HẠ TẦNG ĐƯỜNG BỘ ĐÃ ĐƯA VÀO KHAI THÁC")
            many("\\G CƠ SỞ DỮ LIỆU VỀ KẾT CẤU HẠ TẦNG j IBỘ ĐÃ ĐƯA VÀO KHAI THÁC", "THÔNG TIN VỀ CƠ SỞ DỮ LIỆU VỀ KẾT CẤU HẠ TẦNG ĐƯỜNG BỘ ĐÃ ĐƯA VÀO KHAI THÁC")
        elif page == 77:
            many("ghỉ", "ghi")
        if page == 65:
            pass
        else:
            many("ngày 20 tháng 6 năm 2026", "ngày 26 tháng 6 năm 2026")
            many("đầu nôi", "đấu nối")
            many("đầu nối tạm", "đấu nối tạm")
            many("châp", "chấp")
            many("chập", "chấp")
        if page == 66:
            many("(49,", "(4),")
            many("L]", "[ ]")
        elif page == 68:
            many("l Số:", "Số:")
            many("(%).", "(5).")
            many("H + (Chữ ký, đấu)", "(Chữ ký, dấu)")
            many("chỉ tiết", "chi tiết")
        elif page == 70:
            many("ghỉ căn cứ", "ghi căn cứ")
            many("chỉ tiết", "chi tiết")
            many("hướng dân", "hướng dẫn")
        elif page == 71:
            many("VT,, ..(10) [Cần điền thông tin] (H). H ọ và tên", "VT, [Cần điền thông tin] (10) [Cần điền thông tin] (11). Họ và tên")
        elif page == 72:
            many("Sau khi xem xét đề nghị của. - 6)", "Sau khi xem xét đề nghị của [Cần điền thông tin] (6)")
            many('" (3),', "(3),")
            many("thiết kết", "thiết kế")
        elif page == 73:
            body = "\n".join(line for line in body.splitlines() if line.strip() != "9")
            many("đảm bảo", "bảo đảm")
        elif page == 74:
            many("QUYÊN HẠN", "QUYỀN HẠN")
            many("— (Chữ ký, dấu)", "(Chữ ký, dấu)")
        elif page == 75:
            body = "\n".join(line for line in body.splitlines() if line.strip() != "li")
        ledger.append({"page": page, "original": "ND-241 appendix page-scoped OCR issues", "suggestion": "source-confirmed punctuation, labels and numbering fixes", "accepted": True, "reason": "source_image_confirmed_appendix_manual_fixes"})
    if doc_id == "ND-241-2026" and page == 36:
        regex(r"^.*Địa danh nơi cơ quan, tổ chức giao đóng trụ sở\.$", "(3) Địa danh nơi cơ quan, tổ chức giao đóng trụ sở.")
    if doc_id == "ND-241-2026" and page == 43:
        many("(U Độc lập - Tự do - Hạnh phúc", "Độc lập - Tự do - Hạnh phúc")
    if doc_id == "ND-241-2026" and page == 49:
        many("(12) [Cần điền thông tin] 09) Họ và tên", "(13) [Cần điền thông tin] (14) Họ và tên")
    if doc_id == "TT-65-2024-BCA" and page == 8:
        many("4 4 S PHỤ LỤC", "PHỤ LỤC")
        many("20Ä SE 27, số", "Công báo số")
        many("Ảnh chân dung 3 cm x4 em (chụp", "Ảnh chân dung: 3 cm x 4 cm (chụp không quá 06 tháng)")
        body = "\n".join(line for line in body.splitlines() if line.strip() != "ng ạáo6 no ;")
    if doc_id == "TT-65-2024-BCA" and page == 9:
        many("ngày cấp [Cần điền thông tin]tại", "ngày cấp [Cần điền thông tin] tại")
        many("co cà cà", "")
        many("_ (2)", "(2)")
        many('" )[Cần điền thông tin]', ")[Cần điền thông tin]")
        many("HĂM", "NĂM")
        many("[Cần điền thông tin] ; trường hợp", "[Cần điền thông tin]; trường hợp")
    if doc_id == "ND-165-2024" and page == 8:
        body = re.sub(r"(?m)^\s*§\s*$", "", body)
        ledger.append({"page": page, "original": "§", "suggestion": "", "accepted": True, "reason": "source_page_number_noise_removed"})
    if doc_id == "ND-165-2024" and page == 20:
        for old, new in (
            ("khoản 3 Điều\n§", "khoản 3 Điều\n8"),
            ("khoản 4 Điều §", "khoản 4 Điều 8"),
            ("khoản I", "khoản 1"),
            ("khoản Ì", "khoản 1"),
            ("khoản Š", "khoản 5"),
        ):
            once(old, new)
    # These remaining section-glyph substitutions are legal references
    # confirmed against the rendered source pages. Keep them page-scoped so
    # genuine symbols in form appendices are not rewritten globally.
    if doc_id == "ND-165-2024" and page == 17:
        once("khoản 4 Điều § Luật Đường bộ", "khoản 4 Điều 8 Luật Đường bộ")
    if doc_id == "ND-165-2024" and page == 38:
        once("khoản 3 Điều §", "khoản 3 Điều 8")
        once("khoản 4 Điều §", "khoản 4 Điều 8")
    if doc_id == "ND-165-2024" and page == 53:
        once("khoản 2 Điều 4§ Luật Đường bộ", "khoản 2 Điều 48 Luật Đường bộ")
    if doc_id == "ND-165-2024" and page == 67:
        once("§. Ủy ban nhân dân cấp tỉnh", "8. Ủy ban nhân dân cấp tỉnh")
    if doc_id == "ND-165-2024" and page == 41:
        once("4I 4. Tổ chức", "41 4. Tổ chức")
    if doc_id == "ND-165-2024" and page == 76 and "tc_page_empty" in body:
        body = "<!-- tc_page_empty -->\n<!-- source_page_empty: PDF page 76 contains no visible/text content; verified against source PDF -->"
    # ND-165 has a long tail of image-backed OCR errors that are not safe to
    # apply globally (short tokens such as ``I``, ``đề`` and ``cầu`` are
    # legitimate Vietnamese/legal words in other contexts).  Keep the
    # corrections page-scoped and phrase-scoped so the normative text is
    # repaired without changing valid references.
    if doc_id == "ND-165-2024":
        if page == 1:
            many("ngày 22 tháng 1] năm 2019", "ngày 22 tháng 11 năm 2019")
            many("ngày 24 tháng l1 năm 2017", "ngày 24 tháng 11 năm 2017")
        elif page == 3:
            many("kết nối ø1ao thông", "kết nối giao thông")
        elif page == 4:
            many("mở Tộng quốc lộ ", "mở rộng quốc lộ ")
            many("điều chuyền tài sản kết ", "điều chuyển tài sản kết ")
        elif page == 6:
            many("được quy định đổi với đường cao tốc", "được quy định đối với đường cao tốc")
            many("Đặt tên, đối tên, số hiệu", "Đặt tên, đổi tên, số hiệu")
            many("có đường nhánh, có thê đặt tên", "có đường nhánh, có thể đặt tên")
        elif page == 7:
            many("khoản I Điều 4", "khoản 1 Điều 4")
            many("khoản ] Điều 4", "khoản 1 Điều 4")
        elif page == 9:
            body = "\n".join(line for line in body.splitlines() if line.strip() != "ọ")
            many("phần đất đề bảo vệ", "phần đất để bảo vệ")
            many("cấp IH;\n1,0 mét", "cấp III;\n1,0 mét")
        elif page == 11:
            body = "\n".join(line for line in body.splitlines() if line.strip() != "li")
            for old, new in (
                ("khoản I", "khoản 1"),
                ("khoản Ì", "khoản 1"),
                ("khoản l\n", "khoản 1\n"),
                ("khoản Š", "khoản 5"),
                ("an toàn cống trình", "an toàn công trình"),
            ):
                many(old, new)
        elif page == 12:
            for old, new in (
                ("che lắp", "che lấp"),
                ("khoản l", "khoản 1"),
                ("an toàn cống trình", "an toàn công trình"),
            ):
                many(old, new)
        elif page == 19:
            body = "\n".join(line for line in body.splitlines() if line.strip() not in {"I9", "ẤN... 1..."})
            for old, new in (
                ("kết cầu", "kết cấu"),
                ("kết câu", "kết cấu"),
                ("xây dựng:", "xây dựng;"),
                ("Kiêm tra", "Kiểm tra"),
                ("kiêm soát", "kiểm soát"),
                ("đấu nói", "đấu nối"),
                ("lắn, chiếm", "lấn, chiếm"),
                ("chuyên nhượng", "chuyển nhượng"),
                ("móc lộ giới", "mốc lộ giới"),
                ("đât", "đất"),
                ("bôi thường", "bồi thường"),
                ("thu hôi", "thu hồi"),
            ):
                many(old, new)
            many(
                "thiên tai đối với kết cấu hạ tầng đường bộ;\nd) Sử dụng",
                "thiên tai đối với kết cấu hạ tầng đường bộ;\nđ) Sử dụng",
            )
        elif page == 21:
            for old, new in (
                ("g1ao thông", "giao thông"),
                ("công dịch vụ công", "cổng dịch vụ công"),
            ):
                many(old, new)
        elif page == 22:
            for old, new in (
                ("khoản Š", "khoản 5"),
                ("khoản l", "khoản 1"),
                ("kê từ", "kể từ"),
                ("đề bổ sung", "để bổ sung"),
                ("tuyên đường", "tuyến đường"),
            ):
                many(old, new)
        elif page == 23:
            for old, new in (
                ("thâm quyên", "thẩm quyền"),
                ("sử dụng: bôi thường thiệt hại gây ra nêu", "sử dụng; bồi thường thiệt hại gây ra nếu"),
                ("nhu câu", "nhu cầu"),
                ("TÓ CHỨC GIAO THÔN G, KẾT NÓI GIAO THÔNG ĐƯƠNG BỘ", "TỔ CHỨC GIAO THÔNG, KẾT NỐI GIAO THÔNG ĐƯỜNG BỘ"),
                ("- Mục 1 :", "Mục 1"),
                ("TÓ CHỨC GIAO THÔNG", "TỔ CHỨC GIAO THÔNG"),
                ("bao gôm:", "bao gồm:"),
                ("tuyên đường bộ", "tuyến đường bộ"),
                ("kết nói đường bộ", "kết nối đường bộ"),
                ("bên xe", "bến xe"),
                ("khu kinh tê, khu chê xuât", "khu kinh tế, khu chế xuất"),
                ("vỊ trí", "vị trí"),
            ):
                many(old, new)
            many("8)", "a)")
        elif page == 24:
            for old, new in (
                ("kết cầu", "kết cấu"),
                ("khoản Điều", "khoản 1 Điều"),
                ("kết nói", "kết nối"),
                ("thâm định", "thẩm định"),
                ("nhu câu", "nhu cầu"),
                ("tuyên đường", "tuyến đường"),
                ("e) Xác định", "c) Xác định"),
                ("bồ trí", "bố trí"),
                ("chỉ tiết", "chi tiết"),
                ("bao gôm", "bao gồm"),
            ):
                many(old, new)
        elif page == 25:
            for old, new in (
                ("Sản)\n", ""),
                ("thâm tra", "thẩm tra"),
                ("trình duyệt;\ncông tác, tổ chức", "trình duyệt; công tác tổ chức"),
                ("đường, cấp I, _ cấp II", "đường cấp I, cấp II"),
                ("e) Bàn giao", "c) Bàn giao"),
                ("bao gôm", "bao gồm"),
                ("tiềm ân", "tiềm ẩn"),
                ("đê khắc phục", "để khắc phục"),
                ("ùn tặc", "ùn tắc"),
                ("1Š", "15"),
                ("giao thông: đối với", "giao thông; đối với"),
            ):
                many(old, new)
        elif page == 30:
            body = "\n".join(line for line in body.splitlines() if line.strip() != "SE NTEEEENRRWEVEEYELEENWNWNWMW")
        elif page == 31:
            for old, new in (
                ("khoản I", "khoản 1"),
                ("đấu nói", "đấu nối"),
                ("đề kết nối", "để kết nối"),
                ("đề kết nói", "để kết nối"),
                ("khu. chế xuất", "khu chế xuất"),
            ):
                many(old, new)
        elif page == 32:
            for old, new in (
                ("nút giao đấu nói", "nút giao đấu nối"),
                ("_b) Khoảng cách điểm đấu nói, quy mô nút giao đấu nối phải bảo đảm quy chuân kỹ thuật quốc gia và tiêu chuân thiệt kê đường cao tôc.", "b) Khoảng cách điểm đấu nối, quy mô nút giao đấu nối phải bảo đảm quy chuẩn kỹ thuật quốc gia và tiêu chuẩn thiết kế đường cao tốc."),
                ("_b) Khoảng cách điểm đấu nối, quy mô nút giao đấu nối phải bảo đảm quy chuân kỹ thuật quốc gia và tiêu chuân thiệt kê đường cao tôc.", "b) Khoảng cách điểm đấu nối, quy mô nút giao đấu nối phải bảo đảm quy chuẩn kỹ thuật quốc gia và tiêu chuẩn thiết kế đường cao tốc."),
                ("đấu nói", "đấu nối"),
                ("công dịch vụ công", "cổng dịch vụ công"),
                ("Thành\nphần", "Thành phần"),
                ("01\nPhụ lục", "01 Phụ lục"),
                ("đầu nối", "đấu nối"),
            ):
                many(old, new)
        elif page == 35:
            for old, new in (
                ("chuyền nhượng", "chuyển nhượng"),
                ("kết cầu", "kết cấu"),
                ("kế từ", "kể từ"),
                ("đâu nối", "đấu nối"),
                ("chuyền tốc", "chuyển tốc"),
                (",plao", "giao"),
                ("đầu nối", "đấu nối"),
                ("kết nói", "kết nối"),
                ("đầu nôi", "đấu nối"),
                ("đấu nôi", "đấu nối"),
                ("di đời", "di dời"),
                ("công dịch vụ công", "cổng dịch vụ công"),
                ("thẩm quyên", "thẩm quyền"),
                ("__ b)", "b)"),
                ("đê nghị", "đề nghị"),
                ("thiệt kê", "thiết kế"),
                ("nêu có", "nếu có"),
                ("—_©)", "c)"),
                ("đê các", "để các"),
                ("khoản Š", "khoản 5"),
            ):
                many(old, new)
        elif page == 36:
            body = "\n".join(line for line in body.splitlines() if line.strip() != "3ó")
            for old, new in (
                ("khoản 5Š Điều 28", "khoản 5 Điều 28"),
                ("đấu nồi", "đấu nối"),
                ("Xây dựng nút giao đầu nối", "Xây dựng nút giao đấu nối"),
                ("đấu nói", "đấu nối"),
                ("khoản I Điều 27", "khoản 1 Điều 27"),
                ("kết nói", "kết nối"),
                ("kêt nôi", "kết nối"),
                ("điểm đầu nói", "điểm đấu nối"),
                ("điểm đầu nối", "điểm đấu nối"),
                ("điểm đấu nói", "điểm đấu nối"),
                ("điểm đầu nối tiềm ấn", "điểm đấu nối tiềm ẩn"),
            ):
                many(old, new)
        elif page == 38:
            for old, new in (
                ("bắt cập mắt", "bất cập mất"),
                ("đề kết nối", "để kết nối"),
                ("đê điêu.", "đê điều."),
                ("đâu nôi tạm phải", "đấu nối tạm phải"),
                ("các công\nViệc sau:", "các công\nviệc sau:"),
                ("đấu nói tạm thời", "đấu nối tạm thời"),
                ("đâu nôi tạm thời", "đấu nối tạm thời"),
                ("Thâm quyền", "Thẩm quyền"),
                ("đầu nối tạm", "đấu nối tạm"),
                ("khoản I Điều 4", "khoản 1 Điều 4"),
                ("khoản I\nĐiều 6", "khoản 1\nĐiều 6"),
            ):
                many(old, new)
        elif page == 41:
            body = "\n".join(line for line in body.splitlines() if line.strip() != "4I")
            for old, new in (
                ("thấm tra", "thẩm tra"),
                ("yêu tố", "yếu tố"),
                ("trách nhiệm thâm định", "trách nhiệm thẩm định"),
                ("cá nhân thâm định", "cá nhân thẩm định"),
                ("báo cáo thâm tra", "báo cáo thẩm tra"),
                ("tư vấn thâm tra", "tư vấn thẩm tra"),
                ("phục vụ thẩm định", "phục vụ thẩm định"),
                ("phục vụ thâm định", "phục vụ thẩm định"),
                ("bố sung", "bổ sung"),
                ("e) Việc", "c) Việc"),
                ("và thâm định", "và thẩm định"),
                ("lập, thâm định", "lập, thẩm định"),
                ("thâm tra, thâm định", "thẩm tra, thẩm định"),
                ("bao gôm:", "bao gồm:"),
                ("e) Hồ sơ", "c) Hồ sơ"),
                ("nêu có", "nếu có"),
                ("thác đề thực", "thác để thực"),
            ):
                many(old, new)
        elif page == 42:
            for old, new in (
                ("tuyến đường:", "tuyến đường;"),
                (", ,", ","),
                ("thâm định", "thẩm định"),
                ("thâm tra", "thẩm tra"),
                ("vê kết cấu", "về kết cấu"),
                ("CƠ", "cơ"),
                ("tiềm ân", "tiềm ẩn"),
                ("g1ao", "giao"),
                ("đấu nói", "đấu nối"),
                ("Cơ quan", "cơ quan"),
            ):
                many(old, new)
        elif page == 45:
            for old, new in (
                ("thấm", "thẩm"),
                ("thâm", "thẩm"),
                ("m”/chỗ", "m2/chỗ"),
                ("gôm:", "gồm:"),
                ("—8)CóÓ", "a) Có"),
                ("chuyên đê", "chuyên đề"),
                ("khoản I", "khoản 1"),
                ("II Hồ sơ", "1. Hồ sơ"),
                ("Phụ lục VIIIIII", "Phụ lục VIII"),
                ("thực tê", "thực tế"),
                ("nghê nghiệp", "nghề nghiệp"),
                ("đ) Bản", "d) Bản"),
                ("thành phân", "thành phần"),
                ("trực tiêp", "trực tiếp"),
                ("công dịch vụ", "cổng dịch vụ"),
                ("thầm quyên", "thẩm quyền"),
            ):
                many(old, new)
        elif page == 46:
            for old, new in (
                ("thâm tra", "thẩm tra"),
                ("Công thông tin", "Cổng thông tin"),
                ("hồ SƠ", "hồ sơ"),
                ("kế từ", "kể từ"),
                ("kiêm tra", "kiểm tra"),
                ("bố sung", "bổ sung"),
                ("kê từ", "kể từ"),
                ("tiêu chuân", "tiêu chuẩn"),
                ("điêu kiện", "điều kiện"),
            ):
                many(old, new)
        elif page == 47:
            for old, new in (
                ("thâm tra", "thẩm tra"),
                ("thông nhất", "thống nhất"),
                ("Mẫu sô 03", "Mẫu số 03"),
                ("kê từ", "kể từ"),
                ("bao gôm:", "bao gồm:"),
                ("l c)", "c)"),
                ("kiêu thẻ", "kiểu thẻ"),
                ("không, quá", "không quá"),
                ("công dịch vụ công.", "cổng dịch vụ công."),
                ("tiêp nhận", "tiếp nhận"),
                ("viêt phiêu", "viết phiếu"),
                ("kêt quả", "kết quả"),
                ("hướng dân", "hướng dẫn"),
                ("đôi với", "đối với"),
                ("thành phân", "thành phần"),
                ("kế từ ngày", "kể từ ngày"),
                ("kiêm tra", "kiểm tra"),
                ("1Š", "15"),
                ("kế từ khi", "kể từ khi"),
                ("thâm định", "thẩm định"),
            ):
                many(old, new)
        elif page == 49:
            for old, new in (
                ("thâm tra", "thẩm tra"),
                ("đề", "để"),
                ("kế từ", "kể từ"),
                ("quy định,\nCơ quan", "quy định, cơ quan"),
                ("thâm định hồ SƠ", "thẩm định hồ sơ"),
                ("khoản I", "khoản 1"),
                ("thẫm tra", "thẩm tra"),
                ("Mâầu sô", "Mẫu số"),
                ("Phụ lục VIIIIII", "Phụ lục VIII"),
            ):
                many(old, new)
        elif page == 53:
            for old, new in (
                ("g1ao", "giao"),
                ("thâm", "thẩm"),
                ("Xuât", "Xuất"),
                ("châp", "chấp"),
                ("yêu câu", "yêu cầu"),
                ("kiêm", "kiểm"),
                ("thâm quyên", "thẩm quyền"),
                ("ChươngVI -ĐƯỜNG CAO TÓC", "Chương VI\nĐƯỜNG CAO TỐC"),
                ("Mục 1 MỞ RỘNG, NÂNG CÁP ĐƯỜNG CAO TÓC", "Mục 1\nMỞ RỘNG, NÂNG CẤP ĐƯỜNG CAO TỐC"),
                ("ĐÓI TÁC", "ĐỐI TÁC"),
                ("NÂNG CÁP THÀNH ĐƯỜNG CAO TÓC", "NÂNG CẤP THÀNH ĐƯỜNG CAO TỐC"),
                ("đề đấu thầu", "để đấu thầu"),
                ("Điều 4§", "Điều 48"),
                ("nhà đâu tư", "nhà đầu tư"),
            ):
                many(old, new)
        elif page == 55:
            for old, new in (
                # Keep the clause heading only; the printed page number is
                # scan furniture and must not become corpus text.
                ("3)\n5. Nhà đâu tư hiện hữu và nhà đâu tư", "5. Nhà đầu tư hiện hữu và nhà đầu tư"),
                ("dự á án", "dự án"),
                ("khả thị,", "khả thi,"),
                ("Điều 4, Mỡ rộng,", "Điều 47. Mở rộng,"),
                ("chỉ phí", "chi phí"),
                ("đề thực hiện", "để thực hiện"),
                ("quy định chỉ tiết", "quy định chi tiết"),
                ("**ngày 29 tháng 3 năm 2021**", "ngày 29 tháng 3 năm 2021"),
            ):
                many(old, new)
        elif page == 57:
            for old, new in (
                ("tôc", "tốc"),
                ("đâu", "đầu"),
                ("đề", "để"),
                ("cầu", "cấu"),
                ("đôi", "đổi"),
                ("8)", "a)"),
                ("thâm", "thẩm"),
                ("thị", "thi"),
            ):
                many(old, new)
        elif page == 60:
            for old, new in (
                ("điêu chỉnh", "điều chỉnh"),
                ("chuyên giao", "chuyển giao"),
                ("¬¬ Mục 3 ¬ QUAN LY, VẬN HẠN H, KHAI THAC VÀ", "Mục 3\nQUẢN LÝ, VẬN HÀNH, KHAI THÁC VÀ"),
                ("BẢO TRI CÔNG TRÌNH ĐƯƠNG CAO TÓC", "BẢO TRÌ CÔNG TRÌNH ĐƯỜNG CAO TỐC"),
                ("g1ao", "giao"),
            ):
                many(old, new)
        elif page == 61:
            for old, new in (
                ("kết cầu hạ tầng", "kết cấu hạ tầng"),
                ("lắn chiếm", "lấn chiếm"),
                ("trái phép. đất", "trái phép đất"),
                ("số Người", "2. Người"),
                ("tuần kiểm để, kiểm tra", "tuần kiểm để kiểm tra"),
                ("kết câu", "kết cấu"),
                ("kiêm soát", "kiểm soát"),
                ("hệ thông", "hệ thống"),
                ("cao tôc", "cao tốc"),
                ("4, Đối với", "4. Đối với"),
                ("mặt băng", "mặt bằng"),
                ("phân đât", "phần đất"),
                ("vê đường bộ", "về đường bộ"),
                ("vê xây dựng", "về xây dựng"),
                ("phôi hợp", "phối hợp"),
            ):
                many(old, new)
        elif page == 62:
            for old, new in (
                ("thay thê", "thay thế"),
                ("KÉT CÁU HẠ TÀNG ĐƯỜNG CAO TÓC", "KẾT CẤU HẠ TẦNG ĐƯỜNG CAO TỐC"),
                ("khoản I", "khoản 1"),
                ("thâm quyên bó trí vốn đề", "thẩm quyền bố trí vốn để"),
                ("nhu câu, cơ quan có thâm quyên", "nhu cầu, cơ quan có thẩm quyền"),
                ("kết nôi với đường chính căn cứ nhu câu, thời điểm kêt nôi", "kết nối với đường chính căn cứ nhu cầu, thời điểm kết nối"),
                ("kiêm soát", "kiểm soát"),
                ("vốn đề đầu tư các", "vốn để đầu tư các"),
                ("bó trí vốn đầu tư đề đầu tư", "bố trí vốn đầu tư để đầu tư"),
            ):
                many(old, new)
        elif page == 65:
            for old, new in (
                ("vê", "về"),
                ("quyên", "quyền"),
                ("qua | biên", "qua biên"),
                ("SOát", "soát"),
                ("đên", "đến"),
                ("ôn", "ổn"),
                ("suôt", "suốt"),
                ("câu", "cầu"),
                ("Thổng tin", "Thông tin"),
                ("thổng tin", "thông tin"),
                ("Giao thổng vận tải", "Giao thông vận tải"),
                ("lưu thổng", "lưu thông"),
                ("thổng suốt", "thông suốt"),
                ("an toàn thổng tin", "an toàn thông tin"),
                ("Cổng nghệ thổng tin", "Công nghệ thông tin"),
                ("Cổng nghệ thông tin", "Công nghệ thông tin"),
            ):
                many(old, new)
        elif page == 67:
            for old, new in (
                ("3,", "3."),
                ("_.", "5."),
                ("nguôn", "nguồn"),
                ("sửa đôi, bố sung", "sửa đổi, bổ sung"),
                ("đây đủ", "đầy đủ"),
                ("thay đôi.", "thay đổi."),
                ("điêu chỉnh", "điều chỉnh"),
                ("Ø1a SỐ", "gia số"),
                ("kêt nôi", "kết nối"),
                ("trực tiêp", "trực tiếp"),
                ("nên tảng", "nền tảng"),
                ("Công thông tin", "Cổng thông tin"),
            ):
                many(old, new)
        elif page == 70:
            for old, new in (
                ("khoản Š", "khoản 5"),
                ("kêt nôi giữa các câu thành hệ thông", "kết nối giữa các cấu thành hệ thống"),
                ("nguyên tặc", "nguyên tắc"),
                ("đ) Bảo đảm kết nôi,", "d) Bảo đảm kết nối,"),
                ("yêu câu", "yêu cầu"),
                ("đ) Bảo đảm tính khoa học", "d) Bảo đảm tính khoa học"),
                ("hệ thống:", "hệ thống;"),
            ):
                many(old, new)
        elif page == 72:
            for old, new in (
                ("V.I", "V.1"),
                ("Sửa đôi, bố sung", "Sửa đổi, bổ sung"),
                ("đôi tác", "đối tác"),
                ("kết xử", "kết hợp"),
                ("sửa đôi, bổ sung, thay thê", "sửa đổi, bổ sung, thay thế"),
                ("sỐ", "số"),
                ("bỗổ sung", "bổ sung"),
                ("0I", "01"),
                ("sửa đôi, bổ sung một sô điêu của Nghị định sô", "sửa đổi, bổ sung một số điều của Nghị định số"),
                ("sửa đồi, bổ sung một số điều của Nghị định sô", "sửa đổi, bổ sung một số điều của Nghị định số"),
                ("sửa đôi, bỗổ sung một số điều của Nghị định sô", "sửa đổi, bổ sung một số điều của Nghị định số"),
                ("kết cầu", "kết cấu"),
            ):
                many(old, new)
            body = body.replace("**", "")
        elif page == 73:
            for old, new in (
                ("Nghị định số l 17/2021/NĐ-CP", "Nghị định số 117/2021/NĐ-CP"),
                ("sửa đôi, bổ sung một số điều", "sửa đổi, bổ sung một số điều"),
                ("kết câu hạ tầng", "kết cấu hạ tầng"),
                ("cao tôc", "cao tốc"),
                ("sỐ 25", "số 25"),
                ("sửa đôi, bổ sung một sô điêu của Nghị định sô", "sửa đổi, bổ sung một số điều của Nghị định số"),
                ("sửa đôi, bổ sung một sô điêu của các Nghị định liên quan đên", "sửa đổi, bổ sung một số điều của các Nghị định liên quan đến"),
                ("chuyền tiếp", "chuyển tiếp"),
                ("đã căm mốc", "đã cắm mốc"),
                ("thay đôi cấp", "thay đổi cấp"),
                ("cô động", "cổ động"),
                ("chứng chỉ thâm tra", "chứng chỉ thẩm tra"),
                ("đôi tên", "đổi tên"),
                ("chuyền giao", "chuyển giao"),
            ):
                many(old, new)
            body = body.replace("**", "")
        elif page == 74:
            for old, new in (
                ("kề từ", "kể từ"),
                ("kết cầu", "kết cấu"),
                ("thầm quyền", "thẩm quyền"),
                ("công trình ¡ đường bộ", "công trình đường bộ"),
                ("ủy quyên", "ủy quyền"),
                ("thâm quyên", "thẩm quyền"),
                ("chuyền giao", "chuyển giao"),
                ("Ủy. ban", "Ủy ban"),
                ("đê sửa đôi", "để sửa đổi"),
                ("thay thê", "thay thế"),
            ):
                many(old, new)
        elif page == 75:
            for old, new in (
                ("thành phó", "thành phố"),
                ("ANơi", "Nơi"),
                ("thưZrung", "thư Trung"),
                ("~ Tòa án", "- Tòa án"),
                ("~ Viện kiểm sát", "- Viện kiểm sát"),
                ("TGÐ", "TGĐ"),
                (".pvc 206", ". pvc 100"),
            ):
                many(old, new)
    if doc_id == "TT-65-2024-BCA" and page == 1:
        body = "\n".join(line for line in body.splitlines() if not ("CHINHPHU.VN" in line or line.strip() in {"CÔNG _: TỬ CHÍNH PHỦ", "Giờ...", "ĐẾN Ngày:.. ĐT"}))
        once("ngày 12 tháng l1 năm 2024", "ngày 12 tháng 11 năm 2024")
        once("THÔNG TƯ Quy định", "THÔNG TƯ\nQuy định")
    if doc_id == "TT-105-2026-BCA" and page == 7:
        body = TT105_FORM_P7
        ledger.append({"page": page, "issue_index": None, "original": "OCR-collapsed form", "suggestion": "semantic form reconstruction from rendered source page", "accepted": True, "reason": "source_image_confirmed_form_reconstruction"})
    if doc_id == "TT-105-2026-BCA" and page == 8:
        body = TT105_FORM_P8
        ledger.append({"page": page, "issue_index": None, "original": "OCR-collapsed form", "suggestion": "semantic form reconstruction from rendered source page", "accepted": True, "reason": "source_image_confirmed_form_reconstruction"})
    if doc_id == "TT-105-2026-BCA" and page == 6:
        body = "\n".join(line for line in body.splitlines() if line.strip() not in {"“Z7", "\u201cZ7", "?Z7"})
    if doc_id == "TT-51-2025-BCA" and page == 1:
        # The legal pages are text, but the cached review identified a small
        # set of unambiguous OCR substitutions. Apply them page-scoped so
        # similarly shaped form fields elsewhere remain untouched.
        for old, new in (
            ("Tư do", "Tự do"),
            ("TT -BCA", "TT-BCA"),
            ("1Š", "15"),
            ("thu hôi", "thu hồi"),
            ("sửa đôi", "sửa đổi"),
            ("cảng an", "Công an"),
            ("găn động", "gắn động"),
            ("kết cầu", "kết cấu"),
            ("NĐ- CP", "NĐ-CP"),
            ("quyên hạn", "quyền hạn"),
            ("đê nghị", "đề nghị"),
            ("sửa đối, bố sung", "sửa đổi, bổ sung"),
            ("đăng lý xe", "đăng ký xe"),
            ("Bộ trướng", "Bộ trưởng"),
            ("Sửa đôi", "Sửa đổi"),
            ("“9, Tổ chức", "“9. Tổ chức"),
        ):
            many(old, new)
        many("Căn Căn Căn cứ Luật", "Căn cứ Luật")
        many("Căn Căn cứ Luật", "Căn cứ Luật")
        many("ngày 28 ngày 02 năm 2025", "ngày 28 tháng 02 năm 2025")
        many("N+àw, 04 1312291...", "Ngày: 04/7/2025")
        many("THÔNG TTN", "THÔNG TIN")
        many("ĐIỆN TỪ", "ĐIỆN TỬ")
        many("| Bộ trưởng", "Bộ trưởng")
        many("-_1. Sửa", "1. Sửa")
        many("ị 2. Sửa", "2. Sửa")
        many("' a) Sửa", "a) Sửa")
        body = "\n".join(
            line for line in body.splitlines()
            if not line.startswith("CỔNG THÔNG TIN ĐIỆN TỬ CHÍNH PHỦ")
            and not line.startswith("ĐẾN Giờ:")
            and not line.startswith("Ngày: 04/7/2025")
        )
        signature = "BỘ TRƯỞNG\nĐại tướng Lương Tam Quang"
        if body.count(signature) > 1:
            body, removed = re.subn(r"(BỘ TRƯỞNG\nĐại tướng Lương Tam Quang)(?:\n+\1)+", r"\1", body)
            if removed:
                ledger.append({"page": page, "original": "duplicate signature block", "suggestion": signature, "accepted": True, "reason": "duplicate_layout_block_removed"})
        body = body.replace("**", "")
    if doc_id == "TT-51-2025-BCA" and page == 2:
        for old, new in (
            ("khoản I", "khoản 1"),
            ("củả", "của"),
            (".”; l", ".”;"),
            ("Sửa đôi, bỗổ sung", "Sửa đổi, bổ sung"),
            ("“5,", "“5."),
            ("79/2024/TIi-", "79/2024/TT-"),
            ("79/2024/T1-", "79/2024/TT-"),
            ("tháng II năm 2024", "tháng 11 năm 2024"),
            ("biến số", "biển số"),
            ("Công an. ¡", "Công an."),
            ("79/2024/TT1-BCA", "79/2024/TT-BCA"),
            ("tháng l1 năm 2024", "tháng 11 năm 2024"),
            ("sửa đối, bổ sung", "sửa đổi, bổ sung"),
            ("ngày I5 tháng II", "ngày 15 tháng 11"),
            ("máy chuyện dùng", "máy chuyên dùng"),
            ("sửa đổi, bố sung", "sửa đổi, bổ sung"),
            ("Thông tư gố", "Thông tư số"),
            ("biển sỐ xe", "biển số xe"),
            ("|\nmáy", "máy"),
        ):
            many(old, new)
        body = body.replace("**", "")
    if doc_id == "TT-51-2025-BCA" and page == 3:
        for old, new in (
            ("1. Thông tư này", "Điều 3. Điều khoản thi hành\n1. Thông tư này"),
            ("**ngày 01 tháng 7 năm 2025**", "ngày 01 tháng 7 năm 2025"),
            ("vệ", "về"),
            ("đê kịp thời hướng dân,", "để kịp thời hướng dẫn."),
            ("~ Tòa án nhân đân tôi cao;", "- Tòa án nhân dân tối cao;"),
            ("Kiếm", "Kiểm"),
            ("- Lưu: VT, C08.", "- Lưu: VT, C08.\n\nBỘ TRƯỞNG\nĐại tướng Lương Tam Quang"),
        ):
            many(old, new)
        body = body.replace("**", "")
        signature = "BỘ TRƯỞNG\nĐại tướng Lương Tam Quang"
        duplicate = signature + "\n\n" + signature
        if duplicate in body:
            body = body.replace(duplicate, signature, 1)
            ledger.append({"page": page, "original": "duplicate signature block", "suggestion": signature, "accepted": True, "reason": "duplicate_layout_block_removed"})
    if doc_id == "TT-51-2025-BCA" and page == 4:
        body = TT51_APPENDIX_P4
        ledger.append({"page": page, "issue_index": None, "original": "OCR-collapsed provincial plate-code table", "suggestion": "semantic row reconstruction from rendered source page", "accepted": True, "reason": "source_image_confirmed_table_reconstruction", "warning": "PDF gốc in trùng STT 16 cho Khánh Hòa và Lai Châu"})
    if doc_id == "ND-238-2026" and page == 7:
        # Remove the scan noise at the page top and repair the two item labels
        # that were visibly split by the page boundary.
        for old, new in (
            ("`...\n", ""),
            ("2. Bổ sung điểm kI", "2. Bổ sung điểm k1"),
            ("_ \"kl) Điểm a", "\"k1) Điểm a"),
            ("\"§. Cục trưởng", "\"5. Cục trưởng"),
        ):
            many(old, new)
    if doc_id == "ND-238-2026" and page == 1:
        for old, new in (
            ("15/201 2⁄QH13", "15/2012/QH13"),
            ("34/201 4⁄QH13", "54/2014/QH13"),
        ):
            many(old, new)
    if doc_id == "ND-238-2026" and page == 2:
        for old, new in (
            ('"D Buộc', '"l) Buộc'),
            ("khoản la vào trước khoản l", "khoản 1a vào trước khoản 1"),
            ("1ã tuổi", "18 tuổi"),
            ("xe mnô tô", "xe mô tô"),
            ("rơ moóe", "rơ moóc"),
            ("chữ, sô của", "chữ, số của"),
            ("biển SỐ", "biển số"),
            ("biển SÔ", "biển số"),
            ("rời xuông đường", "rời xuống đường"),
            ("chảy xuông đường", "chảy xuống đường"),
        ):
            many(old, new)
    if doc_id == "ND-238-2026" and page == 3:
        for old, new in (
            ("'8) Điều khiển", '"g) Điều khiển'),
            ("vận chuyền", "vận chuyển"),
            ("vận chuyên", "vận chuyển"),
            ("mâm non", "mầm non"),
            ("Sửa đôi, bổ sung điềm", "Sửa đổi, bổ sung điểm"),
        ):
            many(old, new)
    if doc_id == "ND-238-2026" and page == 4:
        for old, new in (
            ("tham g1a", "tham gia"),
            ("Sửa đi,", "Sửa đổi,"),
            ("kiêm định", "kiểm định"),
            ("hình ánh", "hình ảnh"),
        ):
            many(old, new)
    if doc_id == "ND-238-2026" and page == 5:
        many("x+À 2 r` ˆ h + 2 -ÕÀ", "")
        many("Sửa đôi", "Sửa đổi")
        many("Bồ sung", "Bổ sung")
        many("Bỗ sung", "Bổ sung")
        many("điểm Ï", "điểm l")
        many("kê chỗ", "kể chỗ")
        many("ký kêt", "ký kết")
    if doc_id == "ND-238-2026" and page == 6:
        for old, new in (
            ("I.Bồ sung", "1. Bổ sung"),
            ("4) Đưa xe", "a) Đưa xe"),
            ("khoản 1\nĐiều này", "khoản 11\nĐiều này"),
            ("không phi, không", "không ghi, không"),
            ("quy định; lã", "quy định;\"."),
        ):
            many(old, new)
    if doc_id == "ND-238-2026" and page == 10:
        many("75.000.000 đồng:", "75.000.000 đồng;")
    if doc_id == "ND-238-2026" and page == 11:
        for old, new in (
            ("li\n", ""),
            ("Cục trướng", "Cục trưởng"),
            ("đẳng:", "đồng;"),
            ("quyên:", "quyền:"),
            ("đồng:", "đồng;"),
            ("đ) Tịch thu tang vật,", "d) Tịch thu tang vật,"),
            ("đối,", "đổi,"),
            ("đôi", "đối"),
        ):
            many(old, new)
        many("d) Tịch thu tang vật, phương tiện vi phạm hành chính;\nd) Áp dụng", "d) Tịch thu tang vật, phương tiện vi phạm hành chính;\nđ) Áp dụng")
    if doc_id == "ND-238-2026" and page == 12:
        # The page-top glyph stream and a lone page-number glyph are scan
        # furniture. The legal clauses below are retained and corrected from
        # the image-backed Gemini review.
        for old, new in (
            ("*“À kì r“ LH ˆ^ Ä x+Ä bì + +Ä\n", ""),
            ("Ï\nĐiều 18.", "Điều 18."),
            ("Sửa đôi, bổ sung một số điềm", "Sửa đổi, bổ sung một số điểm"),
            ("Sửa đôi, bổ sung điềm đ khoản l", "Sửa đổi, bổ sung điểm đ khoản 1"),
            ("giấy phép lát xe đó", "giấy phép lái xe đó"),
            ("Cơ sở đữ !\nliệu", "Cơ sở dữ\nliệu"),
            ("Bố sung khoản 3", "Bổ sung khoản 3"),
            ("không kê chỗ", "không kể chỗ"),
            ("điểm ] khoản 5", "điểm l khoản 5"),
            ("khoản § Điều 20; điểm k, điểm Ï khoản 7", "khoản 5 Điều 20; điểm k, điểm l khoản 7"),
            ("thị hành từ ngày 01 tháng 0] năm 2029", "thi hành từ ngày 01 tháng 01 năm 2029"),
            ("thiết bị lờ nhận hình ảnh", "thiết bị ghi nhận hình ảnh"),
            ("Bỗ sung, thay thế", "Bổ sung, thay thế"),
            ("1. Bố sung cụm từ", "1. Bổ sung cụm từ"),
            ("2. Bồ sung cụm từ", "2. Bổ sung cụm từ"),
            ("phép chuyên sang một làn đường liền kể", "phép chuyển sang một làn đường liền kề"),
            ("điểm ø khoản 5", "điểm g khoản 5"),
            ("3. Bồ sung cụm từ", "3. Bổ sung cụm từ"),
            ("quy định cắm của cấp, có thấm quyền", "quy định cấm của cấp có thẩm quyền"),
            ("đang điều khiển\" vào Sau cụm từ", "đang điều khiển\" vào sau cụm từ"),
            ("4. Bồ sung cụm từ", "4. Bổ sung cụm từ"),
            ("khoản 6 Điều §.", "khoản 6 Điều 8."),
            ("5. Bồ sung cụm từ \"khoản l;", "5. Bổ sung cụm từ \"khoản 1;"),
        ):
            many(old, new)
    if doc_id == "ND-238-2026" and page == 13:
        for old, new in (
            ("Bồ sung", "Bổ sung"),
            ("điềm b", "điểm b"),
            ("điểm Ï", "điểm l"),
            ("đề người", "để người"),
            ("khoản $ Điều 6", "khoản 5 Điều 6"),
            ("11. -Thay thế cụm từ 7 Ïgiấy", "11. Thay thế cụm từ \"giấy"),
            ("điểm' q", "điểm q"),
            ("điểm € khoản 3", "điểm c khoản 3"),
            ("khoản 57 điểm a", "khoản 5, điểm a"),
            ("khoản H1", "khoản 11"),
            ("điểm bị khoản 19", "điểm g khoản 19"),
            ("Điểm ø khoản Š5", "Điểm g khoản 5"),
            ("- ChươngH ĐIỀU KHOẢN THỊ HÀNH", "Chương II\nĐIỀU KHOẢN THI HÀNH"),
            ("thì hành từ **ngày 15 tháng 8 năm 2026**.", "thi hành từ ngày 15 tháng 8 năm 2026."),
            ("thành phô và", "thành phố và"),
            ("hướng dân và tổ chức", "hướng dẫn và tổ chức"),
        ):
            many(old, new)
    if doc_id == "ND-238-2026" and page == 14:
        many("nghị. -định", "nghị định")
    if doc_id == "LAW-DUONGBO-2024" and page == 67:
        # Article 84 contains two compact amendment tables. Preserve every
        # cell value but express the rows as labelled prose for retrieval;
        # raw Markdown pipes are layout noise for the embedding corpus.
        old_fee = """1.1 | Phí sử dụng đường bộ thu qua đầu phương | Chính phủ
tiện đối với xe ô tô
I.1la |Phí sử dụng đường bộ cao tốc đối với | Chính phủ đối với đường bộ phương tiện lưu thông trên đường bộ cao tốc | cao tốc do Bộ Giao thông vận tải quản lý; Hội đồng nhân chủ sở hữu và trực tiếp quản lý, khai thác dân cấp tỉnh đối với đường bộ
cao tốc do địa phương quản lý"""
        new_fee = """Danh mục phí, lệ phí sửa đổi:
Mục 1.1 — Phí sử dụng đường bộ thu qua đầu phương tiện đối với xe ô tô — cơ quan quy định: Chính phủ.
Mục I.1a — Phí sử dụng đường bộ cao tốc đối với phương tiện lưu thông trên đường bộ cao tốc do Bộ Giao thông vận tải quản lý; đối với đường bộ cao tốc do địa phương quản lý — cơ quan quy định tương ứng: Chính phủ và Hội đồng nhân dân cấp tỉnh."""
        once(old_fee, new_fee)
        if "|" in body:
            body, replaced = re.subn(r"1\.1 \|.*?cao tốc do địa phương quản lý", new_fee, body, count=1, flags=re.S)
            if replaced:
                ledger.append({"page": page, "original": "OCR-collapsed fee table", "suggestion": new_fee, "accepted": True, "reason": "source_image_confirmed_table_reconstruction"})
        old_plan = "STT TÊN QUY HOẠCH VĂN BẢN QUY ĐỊNH 23 | Quy hoạch kết cấu hạ tầng đường bộ | Luật Đường bộ số 35/2024/QH15"
        new_plan = "Danh mục quy hoạch sửa đổi: STT 23 — Tên quy hoạch: Quy hoạch kết cấu hạ tầng đường bộ — Văn bản quy định: Luật Đường bộ số 35/2024/QH15."
        once(old_plan, new_plan)
        once("Luật số 15/2023/QHI5", "Luật số 15/2023/QH15")
    if doc_id == "ND-241-2026" and page == 11:
        once("Phụ lục IIIII", "Phụ lục III")
    if doc_id == "ND-241-2026" and page == 12:
        many("Phụ lục IIIII", "Phụ lục III")
    if doc_id == "ND-241-2026" and page == 35:
        once("165/2024/NĐ- CP", "165/2024/NĐ-CP")
    if doc_id == "ND-241-2026" and page == 76:
        once("Phụ lục VIIII", "Phụ lục VII")
    if doc_id == "TT-13-2025-BCA-P1" and page == 50:
        once("Mẫu số08TNĐS", "Mẫu số 08/TNĐS")
    if doc_id == "TT-13-2025-BCA-P1" and page == 49:
        once("1 em x lem", "1 cm x 1 cm")
    if doc_id == "TT-13-2025-BCA-P1" and page == 92:
        # The source uses 58.89 mm for the front card height; only the rear
        # card height was misread as 53.08 mm.
        once("53.08 mm", "53.98 mm")
    if doc_id == "TT-13-2025-BCA-P1" and page == 30:
        once("CÔNG\nBÁO/Số 475 ", "")
        once("+ 476/Ngày ", "")
        once(" 15-3-2025", "")
    if doc_id == "TT-13-2025-BCA-P2" and page == 1:
        body = re.sub(r"(?m)^\s*\d+\s+CÔNG BÁO/Số[^\n]*\n?", "", body)
    if doc_id == "TT-79-2024-BCA" and page == 46:
        once("?9/2024/TT-BCA", "79/2024/TT-BCA")
    if doc_id == "TT-79-2024-BCA" and page == 72:
        once("T80? 235. 88", "T80 235.88")
    if doc_id == "TT-79-2024-BCA" and page == 7:
        once("0] ngày làm việc, kê từ", "01 ngày làm việc, kể từ")
        once("__$, Đối với các", "5. Đối với các")
    if doc_id == "TT-79-2024-BCA" and page == 28:
        # The source says "khoản 1 Điều 16"; OCR dropped the number after
        # the legal marker. This is a statutory cross-reference, not layout.
        once("tại khoản   Điều 16 Thông tư này", "tại khoản 1 Điều 16 Thông tư này")
    if doc_id == "TT-79-2024-BCA" and page == 71:
        # Printed page number 71 was fused into the first appendix caption.
        # It is page furniture, not a subsection/item number.
        once("7l - Ví dụ:", "- Ví dụ:")
    if doc_id == "TT-79-2024-BCA":
        if page == 37:
            many("Capacitytytyty", "Capacity")
            many("Engine Nº", "Engine No")
            many("Chassis N9", "Chassis No")
            many("ttttự động", "tự động")
            many("Trắng \"", "Trắng")
            many("THÀNH PHÓ", "THÀNH PHỐ")
        elif page == 38:
            many("15/1 1/2024", "15/11/2024")
            body = "\n".join(line for line in body.splitlines() if not line.startswith("5 ETTSL-TETTTLTEL-TDTY"))
            many("G ; ewctrướnG (5) ", "")
            many("nên màu", "nền màu")
            many("nễn màu", "nền màu")
            many("Owner * full name", "Owner's full name")
            many("33.98 mm", "53.98 mm")
            many("85.6 mm > ", "85.6 mm ")
            regex(r"^Biển số đăng ký .*?$", "Biển số đăng ký: [Cần điền thông tin] (6), ngày [Cần điền thông tin] tháng [Cần điền thông tin] năm [Cần điền thông tin] (7)")
            many("hoa văn hình Công an hiệu. . \"", "hoa văn hình Công an hiệu.")
            many("được viết tắt là “Trắng \"", "được viết tắt là “Trắng”")
        elif page == 39:
            body = "\n".join(line for line in body.splitlines() if "#mmem" not in line)
            many(") Ministry of Public Security", "Ministry of Public Security")
            many("@Ministry of Public Security", "Ministry of Public Security")
            body = "\n".join(line for line in body.splitlines() if line.strip() != "-")
        elif page == 40:
            many("“Chữ số -— mm.", "Chữ số — mm.")
            many("Temporary Vehicle Registation Certificate", "Temporary Vehicle Registration Certificate")
            many("Số loại (Model code): ..", "Số loại (Model code): [Cần điền thông tin]")
            many("Loại xe (Type):..", "Loại xe (Type): [Cần điền thông tin]")
            body = "\n".join(line for line in body.splitlines() if line.strip() != "..")
        elif page == 41:
            many("S—-ese [Cần điền thông tin] (Ấ)", "[Cần điền thông tin] (1) [Cần điền thông tin]")
            body = "\n".join(line for line in body.splitlines() if not line.startswith(("ðmwNeưƠNG", "He ai lên")))
            many("ñ CỤC TRƯỞNG", "CỤC TRƯỞNG")
            many("1ì rắng", "Trắng")
            many("Nhãn hiệu (Bran3)", "Nhãn hiệu (Brand)")
            many("Temporary Vehicle Registation", "Temporary Vehicle Registration")
            many("3) . Traffc Police Division", "(3) Traffic Police Division")
            many("CỤC CẢNH SÁT GIAO THÔNG PHÓ, QUẬN", "CỤC CẢNH SÁT GIAO THÔNG PHỐ, QUẬN")
            body = "\n".join(line for line in body.splitlines() if line.strip() != "..")
            regex(r"^\[Cần điền thông tin\] \(2\) \[Cần điền thông tin\] \(3\) \[Cần điền thông tin\] \(1\) \[Cần điền thông tin\]$", "(1) [Cần điền thông tin]\n(2) [Cần điền thông tin]\n(3) [Cần điền thông tin]\n(4) [Cần điền thông tin]")
            regex(r"^Biển số đăng ký .*?$", "Biển số đăng ký: [Cần điền thông tin] (5), ngày [Cần điền thông tin] tháng [Cần điền thông tin] năm [Cần điền thông tin] (6)")
        elif page == 42:
            many("Chassix N9", "Chassis No")
            many("KLtoàn bộ", "KL toàn bộ")
            many("Date of expiry)", "(Date of expiry)")
            many("tên địa phươn 7 mm.", "tên địa phương")
            regex(r"^— \[Cần điền thông tin\] \(4\)\[Cần điền thông tin\]$", "(1) [Cần điền thông tin]\n(2) [Cần điền thông tin]\n(3) [Cần điền thông tin]\n(4) [Cần điền thông tin]")
            regex(r"^Nhãn hiệu\s*\(Brand\):*\s*:?\s*Số loại\s*\(Model code\)$", "Nhãn hiệu (Brand): Số loại (Model code)")
            many(". Traffic Police Division", "Traffic Police Division")
            regex(r"^TRƯỞNG PHÒNG; TRƯỞNG CÔNG AN THÀNH.*$", "TRƯỞNG PHÒNG; TRƯỞNG CÔNG AN THÀNH PHỐ, HUYỆN, THỊ XÃ")
            many("33.98 mm", "53.98 mm")
        elif page == 43:
            # Mẫu ĐKX07 is an image-heavy certificate. Rebuild the field
            # labels/checkboxes semantically so OCR border fragments cannot
            # pollute retrieval or merge unrelated fields.
            body = """Mẫu ĐKX07
Ban hành kèm theo Thông tư số 79/2024/TT-BCA ngày 15/11/2024 của Bộ trưởng Bộ Công an

CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
Độc lập - Tự do - Hạnh phúc

CHỨNG NHẬN THU HỒI CHỨNG NHẬN ĐĂNG KÝ XE, BIỂN SỐ XE
Mã hồ sơ trực tuyến: [Cần điền thông tin]
Biển số: [Cần điền thông tin]  Màu biển: [Cần điền thông tin]
Theo đề nghị của: (1) [Cần điền thông tin]
(2) [Cần điền thông tin]

CHỨNG NHẬN:
Chủ xe: [Cần điền thông tin]
Địa chỉ: [Cần điền thông tin]
Số điện thoại: [Cần điền thông tin]  Mã định danh: (3) [Cần điền thông tin]  Ngày cấp: [Cần điền thông tin]
Đã làm thủ tục thu hồi chứng nhận đăng ký, biển số xe: [Cần điền thông tin] đăng ký ngày [Cần điền thông tin]

Đặc điểm xe như sau
Nhãn hiệu: [Cần điền thông tin]  Số loại: [Cần điền thông tin]
Loại xe: [Cần điền thông tin]  Dung tích: [Cần điền thông tin] cm³; Công suất: [Cần điền thông tin] kW
Số máy: [Cần điền thông tin]
Số khung: [Cần điền thông tin]
Trọng tải: [Cần điền thông tin] kg; Số chỗ ngồi: [Cần điền thông tin]; đứng: [Cần điền thông tin]; nằm: [Cần điền thông tin]; Năm sản xuất: [Cần điền thông tin]
Đã thu (4): [ ] Chứng nhận đăng ký xe; [ ] Biển số xe; [ ] Biển số xe bị mất; [ ] Chứng nhận đăng ký xe bị mất
Nơi dán bản chà số máy (5): [Cần điền thông tin]
Nơi dán bản chà số khung: [Cần điền thông tin]
Lý do thu hồi (6): [Cần điền thông tin]
Hồ sơ gốc đang lưu trữ tại: [Cần điền thông tin]
Các chứng từ kèm theo: [Cần điền thông tin]
..., ngày ... tháng ... năm ...
(Ký số hoặc ký, ghi rõ họ tên, đóng dấu)"""
            ledger.append({"page": page, "original": "OCR-collapsed ĐKX07 certificate form", "suggestion": "semantic field and checkbox reconstruction from source image", "accepted": True, "reason": "source_image_confirmed_form_reconstruction"})
        elif page == 45:
            many("QÐ", "QĐ")
            many("Nhãn hiệu [Cần điền thông tin] 2-z=cee", "Nhãn hiệu: [Cần điền thông tin] Số loại: [Cần điền thông tin]")
            many("LOẠI X [Cần điền thông tin]-2 es.rrrzrrrtrrzrrerrree", "Loại xe: [Cần điền thông tin] Dung tích: [Cần điền thông tin] cm³; Công suất: [Cần điền thông tin] kW")
            body = "\n".join(line for line in body.splitlines() if line.strip() not in {"[Cần điền thông tin] Số điện thoại [Cần điền thông tin] e", "[Cần điền thông tin] ), —[Cần điền thông tin]1ỎÔ"})
            many("[Cần điền thông tin]Dung tích:", "Dung tích: [Cần điền thông tin]")
            many("Nơnhm x“.. ()[Cần điền thông tin]", "Nơi nhận: [Cần điền thông tin]")
        elif page == 47:
            many("— - (l)[Cần điền thông tin]", "(1) [Cần điền thông tin]")
            many("Người làm thủ 8e [Cần điền thông tin] giấy tỜ @ sxee——-8ÐT: 4 [Cần điền thông tin],Ô", "Người làm thủ tục: [Cần điền thông tin] Số giấy tờ: [Cần điền thông tin] SĐT: [Cần điền thông tin]")
            many("[Cần điền thông tin] mm. kg", "[Cần điền thông tin] kg")
            many('Kèm theo giấy này có: [Cần điền thông tin] "ẦŨỮ [Cần điền thông tin] ,ÔỎ', "Kèm theo giấy này có: [Cần điền thông tin]")
            body = "\n".join(line for line in body.splitlines() if "+2 HGẦW" not in line)
        elif page == 48:
            many("DỮ LIỆU ĐIỆN TỬ VÈ NGUÒN GÓC CỦA XE", "DỮ LIỆU ĐIỆN TỬ VỀ NGUỒN GỐC CỦA XE")
            many("Nhãn hiệu [Cần điền thông tin] -2225.22 E.-c [Cần điền thông tin] m", "Nhãn hiệu: [Cần điền thông tin] Số loại: [Cần điền thông tin]")
            many("Trọng tải:.. — [Cần điền thông tin] KE; Số chỗn ngồi", "Trọng tải: [Cần điền thông tin] kg; Số chỗ ngồi")
        elif page == 50:
            many("Mẫu ĐKXI]", "Mẫu ĐKX11")
            many("Người làm thủ tục:[Cần điền thông tin]-2s22s222c.crmimm Số giấy tờ: ø,[Cần điền thông tin] SĐT: .", "Người làm thủ tục: [Cần điền thông tin] Số giấy tờ: [Cần điền thông tin] SĐT: [Cần điền thông tin]")
            many("Loại :cñT.ÃãÃãÃ5. 1 sa on sa", "Loại xe: [Cần điền thông tin]")
            many("tttthủ tục::::", "thủ tục:")
        elif page == 51:
            many("..m= CỘNG HÒA", "[Cần điền thông tin] CỘNG HÒA")
            many("Cơ quan đăng ký xe tiếp nhận hồ sơ [Cần điền thông tin] 52K , [Cần điền thông tin] CỦÁ", "Cơ quan đăng ký xe tiếp nhận hồ sơ: [Cần điền thông tin]")
            many("Họ tên người nộp 7. ẮẼ1 1 [Cần điền thông tin] 2.8 mm. [Cần điền thông tin]Ô.Ô.ÔỎ", "Họ tên người nộp: [Cần điền thông tin]")
        elif page == 52:
            many("Mẫu ĐKXI3", "Mẫu ĐKX13")
            many("ĐƠN ĐÈ NGHỊ XÁC NHẬN HÒ SƠ", "ĐƠN ĐỀ NGHỊ XÁC NHẬN HỒ SƠ")
            many("Người làm tttthủ tục::::", "Người làm thủ tục:")
            many("Q.22 222222", "[Cần điền thông tin]")
            many("Nơi dán bản chà số máy Nơi dán bản chà số khung Nơi dán bản chà số khung Nơi dán bản chà số khung Nơi dán bản chà số khung", "Nơi dán bản chà số máy; Nơi dán bản chà số khung")
        elif page == 53:
            many("1 6cm [Cần điền thông tin]L [Cần điền thông tin]", "Tên chủ xe: [Cần điền thông tin]")
            many("Lý do xác nhận (2}", "Lý do xác nhận (2)")
            many("SÔ loại: He [Cần điền thông tin]ÔỎ am [Cần điền thông tin]", "Số loại: [Cần điền thông tin] Số máy: [Cần điền thông tin]")
            many("[Cần điền thông tin] \"ã . . \"—", "[Cần điền thông tin]")
        elif page in {57, 58}:
            removed = [line for line in body.splitlines() if line.startswith("> Ghi chú OCR:")]
            if removed:
                body = "\n".join(line for line in body.splitlines() if not line.startswith("> Ghi chú OCR:"))
                for line in removed:
                    ledger.append({"page": page, "original": line, "suggestion": "", "accepted": True, "reason": "internal_ocr_note_removed_from_corpus"})
    if doc_id == "TT-79-2024-BCA" and page == 38:
        body = re.sub(r"(?m)^.*?ewctrướnG\s*(?=\(5\) Số chỗ)", "", body)
    if doc_id == "TT-79-2024-BCA" and page == 41:
        body = re.sub(r"(?m)^S[—-].*?\(Ấ\)$", "[Cần điền thông tin] (1) [Cần điền thông tin]", body)
        body = re.sub(r"(?m)^ðmwNeưƠNG.*$", "", body)
    if doc_id == "TT-79-2024-BCA" and page == 63:
        many("MALAWI ; 829", "MALAWI ; 820")
    if doc_id == "TT-79-2024-BCA" and page == 71:
        many("+Ä Ã 4 .Ä Ấ 1 +*", "[Hình minh họa H8]")
    if doc_id == "TT-79-2024-BCA" and page == 72:
        many("HI1", "H11")
        many("thẻ hiện", "thể hiện")
    if doc_id == "TT-79-2024-BCA" and page == 45:
        body = re.sub(r"(?m)^Nhãn hiệu.*?2-z=cee$", "Nhãn hiệu: [Cần điền thông tin] Số loại: [Cần điền thông tin]", body)
        body = re.sub(r"(?m)^LOẠI X.*$", "Loại xe: [Cần điền thông tin] Dung tích: [Cần điền thông tin] cm³; Công suất: [Cần điền thông tin] kW", body)
    if doc_id == "TT-79-2024-BCA" and page == 47:
        body = re.sub(r"(?m)^Người làm thủ.*$", "Người làm thủ tục: [Cần điền thông tin] Số giấy tờ: [Cần điền thông tin] SĐT: [Cần điền thông tin]", body)
        body = re.sub(r"(?m)^Kèm theo giấy này có:.*$", "Kèm theo giấy này có: [Cần điền thông tin]", body)
    if doc_id == "TT-79-2024-BCA" and page == 48:
        body = re.sub(r"(?m)^Nhãn hiệu .*?-2225.*$", "Nhãn hiệu: [Cần điền thông tin] Số loại: [Cần điền thông tin]", body)
    if doc_id == "TT-79-2024-BCA" and page == 50:
        body = re.sub(r"(?m)^Nhãn hiệu\s*$", "Nhãn hiệu: [Cần điền thông tin]", body)
        body = re.sub(r"(?m)^Mã định danh:.*?Số điện thoại\s*$", "Mã định danh: [Cần điền thông tin] Số điện thoại: [Cần điền thông tin]", body)
        body = re.sub(r"(?m)^Địa chỉ:.*?22 \[Cần điền thông tin\]$", "Địa chỉ: [Cần điền thông tin]", body)
        full_owner_id = "Mã định danh: (1) [Cần điền thông tin] Loại giấy tờ: [Cần điền thông tin] Cơ quan cấp: [Cần điền thông tin] Ngày cấp: [Cần điền thông tin]"
        new_owner_id = "Mã định danh: [Cần điền thông tin] Số điện thoại: [Cần điền thông tin]"
        owner_parts = body.split("Sang tên cho chủ xe mới", 1)
        if len(owner_parts) == 2 and full_owner_id in owner_parts[1]:
            owner_parts[1] = owner_parts[1].replace(full_owner_id, new_owner_id, 1)
            body = "Sang tên cho chủ xe mới".join(owner_parts)
    if doc_id == "TT-79-2024-BCA" and page == 51:
        body = re.sub(r"(?m)^Cơ quan đăng ký xe tiếp nhận hồ sơ.*$", "Cơ quan đăng ký xe tiếp nhận hồ sơ: [Cần điền thông tin]", body)
    if doc_id == "TT-79-2024-BCA" and page == 52:
        many(" 108 [Cần điền thông tin]", " [Cần điền thông tin]")
    if doc_id == "TT-79-2024-BCA" and page == 53:
        body = re.sub(r"(?m)^1 6cm.*$", "Tên chủ xe: [Cần điền thông tin]", body)
        body = re.sub(r"(?m)^Lý do xác nhận \(2\).*?—$", "Lý do xác nhận (2): [Cần điền thông tin]", body)
    if doc_id == "TT-47-2024-BGTVT" and page == 62:
        many("Phụ lục XIIII", "Phụ lục XIII")
    if doc_id == "TT-47-2024-BGTVT" and page == 44:
        once("60 %", "60 (4)")
    if doc_id == "TT-47-2024-BGTVT" and page == 59:
        once("ngày 15 tháng L1 năm 2024", "ngày 15 tháng 11 năm 2024")
    if doc_id == "TT-47-2024-BGTVT" and page == 60:
        once("lần I", "lần 1")
    if doc_id == "TT-47-2024-BGTVT" and page == 61:
        # OCR fused the printed appendix number and stamp noise into the
        # heading. The source page clearly reads "Phụ lục XII — PHIẾU...".
        body, replaced = re.subn(
            r"^Phụ lục XI .*?\\PHIÊU TIẾP NHẬN HÒ SƠ",
            "Phụ lục XII\nPHIẾU TIẾP NHẬN HỒ SƠ",
            body,
            count=1,
            flags=re.M,
        )
        if replaced:
            ledger.append({"page": page, "original": "OCR-corrupted Phụ lục XII heading", "suggestion": "Phụ lục XII\\nPHIẾU TIẾP NHẬN HỒ SƠ", "accepted": True, "reason": "source_image_confirmed_manual_fix"})
        once("ngày 1Š tháng 11 năm 2024", "ngày 15 tháng 11 năm 2024")
        body, replaced = re.subn(
            r"\(Ban hành .*?47/2024/TT-BGTVT ngày 15 tháng 11 năm 2024$",
            "(Ban hành kèm theo Thông tư số 47/2024/TT-BGTVT ngày 15 tháng 11 năm 2024 của Bộ trưởng Bộ Giao thông vận tải)",
            body,
            count=1,
            flags=re.M,
        )
        if replaced:
            ledger.append({"page": page, "original": "OCR-corrupted Appendix XII citation", "suggestion": "official Appendix XII citation", "accepted": True, "reason": "source_image_confirmed_manual_fix"})
    if doc_id == "TT-47-2024-BGTVT" and page == 62:
        once("Phụ lục XIIIII", "Phụ lục XIII")
    if doc_id == "TT-47-2024-BGTVT" and page == 84:
        many("CHỦ XE, LÁI XE CÀN BIẾT", "CHỦ XE, LÁI XE CẦN BIẾT")
        many("đăng kiêm", "đăng kiểm")
        many("lầm giả", "làm giả")
        many("f0rgedL", "forged")
        many("Registralion plafe", "Registration plate")
        many("Aodel eode", "Model code")
        many("Engine A°", "Engine No")
        many("Chassis X5", "Chassis No")
        body = "\n".join(line for line in body.splitlines() if line.strip() != "XYYOOxvv")
    if doc_id == "TT-47-2024-BGTVT" and page == 85:
        many("phanh đồ phải", "phanh đỗ phải")
        many("ghỉ rõ các hạng m mục", "ghi rõ các hạng mục")
    if doc_id == "TT-47-2024-BGTVT" and page == 61:
        many("tải xưởng", "tại xưởng")
        many("Đánh dấu “3°", "Đánh dấu “√”")
    if doc_id in {"TT-13-2025-BCA-P1", "TT-13-2025-BCA-P2"}:
        many("Engine N0", "Engine No")
        many("Chassis N0", "Chassis No")
    if doc_id == "TT-13-2025-BCA-P1":
        many("khám nghiệm41", "khám nghiệm (1)")
        many("tiến hành52", "tiến hành (2)")
        many("khám nghiệm61", "khám nghiệm (1)")
        many("hiện trường72", "hiện trường (2)")
        many("Đề xuất4", "Đề xuất (4)")
    if doc_id == "TT-13-2025-BCA-P1" and page == 95:
        body = "<!-- publisher_page: Công báo/nhà in; không chứa nội dung pháp luật -->"
    # Final page-scoped repairs below operate on the already UTF-8-normalized
    # form text.  Earlier historical fixes intentionally use the mojibake
    # representation present in the cached OCR; these repairs cover the
    # residual glyph/marker errors that remain after that decode pass.
    if doc_id == "TT-13-2025-BCA-P1" and page == 33:
        many("NỘI DUNG VỤ VIỆC41", "NỘI DUNG VỤ VIỆC (4)")
        many("[Cần điền thông tin] 4 Chú ý", "[Cần điền thông tin] (4) Chú ý")
    if doc_id == "TT-13-2025-BCA-P1" and page == 38:
        many("TRƯNG CẦU GIÁM ĐỊNH, YÊU CẦU ĐỊNH GIÁ TÀI SẢN3", "TRƯNG CẦU GIÁM ĐỊNH, YÊU CẦU ĐỊNH GIÁ TÀI SẢN (3)")
    if doc_id == "TT-13-2025-BCA-P1" and page == 39:
        # The scan prints footnote markers (4), (5), and (6) after the three
        # form fields. Tesseract split each marker across two lines and then
        # treated the closing digit as a new list item.
        regex(r"\(4\s*\n\s*1\)", "(4)")
        regex(r"\(5\s*\n\s*2\)", "(5)")
        regex(r"\(6\s*\n\s*3\)", "(6)")
        regex(r"^\s*\(?4\)?\s+Thông tin về", "4. Thông tin về")
        regex(r"^\s*\(?5\)?\s+Xác định tỷ lệ", "5. Xác định tỷ lệ")
        regex(r"^\s*\(?6\)?\s+Hồ sơ bệnh án", "6. Hồ sơ bệnh án")
    if doc_id == "TT-13-2025-BCA-P1" and page == 41:
        many("[Cần điền thông tin] 4; Biên bản vụ việc số5:", "[Cần điền thông tin] (4); Biên bản vụ việc số (5):")
        many("Phân công ông/bà6", "Phân công ông/bà (6):")
        many("tin báo về vụ tai nạn giao thông đường sắt do7", "tin báo về vụ tai nạn giao thông đường sắt do (7):")
        regex(r'^\[Cần điền thông tin\] 1$', "[Cần điền thông tin] (1)")
        regex(r'^\[Cần điền thông tin\] 2$', "[Cần điền thông tin] (2)")
        regex(r'^Số: \[Cần điền thông tin\] /QĐ-PCCBĐTXM \[Cần điền thông tin\] 3$', "Số: [Cần điền thông tin] /QĐ-PCCBĐTXM [Cần điền thông tin] (3)")
    if doc_id == "TT-13-2025-BCA-P1" and page == 45:
        many("tại3 [Cần điền thông tin]", "tại (3) [Cần điền thông tin]")
        regex(r'^\[Cần điền thông tin\] 1$', "[Cần điền thông tin] (1)")
        regex(r'^\[Cần điền thông tin\] 2$', "[Cần điền thông tin] (2)")
    if doc_id == "TT-13-2025-BCA-P1" and page == 46:
        many("Với sự tham dự của4", "Với sự tham dự của (4):")
        regex(r'^1$', "")
    if doc_id == "TT-13-2025-BCA-P1" and page == 50:
        body = "\n".join(line for line in body.splitlines() if line.strip() != "/Ngày 15-3-2025")
        many("tại(3)", "tại (3):")
    if doc_id == "TT-13-2025-BCA-P1" and page == 55:
        many("[Cần điền thông tin] 11", "[Cần điền thông tin] (1)")
        many("[Cần điền thông tin] 22", "[Cần điền thông tin] (2)")
    if doc_id == "TT-13-2025-BCA-P1" and page == 56:
        many("Với sự tham dự của3:", "Với sự tham dự của (3):")
        many("tiến hành khám nghiệm phương tiện4", "tiến hành khám nghiệm phương tiện (4):")
        many("ra hồi [Cần điền thông tin] giờ [Cần điền thông tin] phút, ngày [Cần điền thông tin] tháng [Cần điền thông tin] năm [Cần điền thông tin] tại5", "ra hồi [Cần điền thông tin] giờ [Cần điền thông tin] phút, ngày [Cần điền thông tin] tháng [Cần điền thông tin] năm [Cần điền thông tin] tại (5):")
    if doc_id == "TT-13-2025-BCA-P1" and page == 67:
        many("giao thông đường sắt41", "giao thông đường sắt (4)")
        many("(để báo cáo)5", "(để báo cáo) (5)")
        regex(r'^2$', "")
    if doc_id == "TT-13-2025-BCA-P1" and page == 59:
        regex(r"^\[Cần điền thông tin\] \(1\)\s*\n\s*\(1\)$", "[Cần điền thông tin] (1)")
        regex(r"^\[Cần điền thông tin\] \(2\) \(2\)$", "[Cần điền thông tin] (2)")
        many("GIẢI QUYẾT VỤ TAI NẠN GIAO THÔNG ĐƯỜNG SẮT 3", "GIẢI QUYẾT VỤ TAI NẠN GIAO THÔNG ĐƯỜNG SẮT (3)")
        many("1 Tên cơ quan cấp trên.", "(1) Tên cơ quan cấp trên.")
        many("[Cần điền thông tin] (1) Tên cơ quan cấp trên.", "[Cần điền thông tin]\n(1) Tên cơ quan cấp trên.")
        many("2 Tên cơ quan ban hành văn bản.", "(2) Tên cơ quan ban hành văn bản.")
        many("3 Biểu mẫu này có thể được sử dụng để báo cáo đề xuất gia hạn thời hạn tạm giữ tang vật", "(3) Biểu mẫu này có thể được sử dụng để báo cáo đề xuất gia hạn thời hạn tạm giữ tang vật")
    if doc_id == "TT-13-2025-BCA-P1" and page == 60:
        # A lone ``1`` between the proposal field and signature block is a
        # split footnote marker, not a numbered clause.
        regex(r"^1$", "")
        regex(r"^\s*4\s+Đề xuất các biện pháp", "4. Đề xuất các biện pháp")
    if doc_id == "TT-13-2025-BCA-P1" and page == 80:
        body = """SỔ TIẾP NHẬN THÔNG TIN, HÌNH ẢNH PHẢN ÁNH VI PHẠM HÀNH CHÍNH VỀ TRẬT TỰ, AN TOÀN GIAO THÔNG ĐƯỜNG THỦY

Bảng ghi nhận thông tin, hình ảnh do tổ chức, cá nhân cung cấp hoặc do phương tiện thông tin đại chúng, mạng xã hội đăng tải.
Cột thông tin: (1) STT; (2) Thời gian tiếp nhận; (3) Tên hoặc họ và tên; (4) Địa chỉ; (5) Loại thông tin, hình ảnh; (6) Đại diện tổ chức, cá nhân ký tên (trường hợp cung cấp trực tiếp); (7) Cán bộ tiếp nhận (ký tên); (8) Số biên bản, quyết định xử phạt; (9) Họ tên, địa chỉ người vi phạm; (10) Loại phương tiện thủy, biển số đăng ký hành chính hoặc mã VR; (11) Thời gian, hành vi vi phạm; (12) Biện pháp ngăn chặn, biện pháp khác; (13) Phạt tiền; (14) Hình thức xử phạt bổ sung; (15) Thực hiện quyết định xử phạt; (16) Không vi phạm hoặc không đủ căn cứ xác định vi phạm; (17) Ghi chú.
Dòng mẫu trống: STT 1; STT 2; STT 3; STT 4; STT 5 (các cột còn lại để trống)."""
        ledger.append({"page": page, "original": "OCR-collapsed blank register table", "suggestion": "semantic column and row reconstruction from source image", "accepted": True, "reason": "source_image_confirmed_table_reconstruction"})
    if doc_id == "TT-13-2025-BCA-P1" and page == 82:
        body = """Mẫu số 03A/69
(Ban hành kèm theo Thông tư số 13/2025/TT-BCA ngày 28 tháng 02 năm 2025 của Bộ trưởng Bộ Công an)

[Cần điền thông tin] (1)
CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
Độc lập - Tự do - Hạnh phúc

KẾ HOẠCH BỐ TRÍ LỰC LƯỢNG LÀM NHIỆM VỤ CHỈ HUY, ĐIỀU KHIỂN GIAO THÔNG ĐƯỜNG BỘ
(Ngày [Cần điền thông tin] tháng [Cần điền thông tin] năm [Cần điền thông tin])

Bảng phân công: STT; (3) Vị trí (nút); (4) Thời gian; (5) Họ tên CBCS; (6) Cấp bậc, chức vụ; (7) Phương tiện, vũ khí, công cụ hỗ trợ, thiết bị kỹ thuật nghiệp vụ, biểu mẫu sử dụng; (8) Ký hiệu thông tin; Ghi chú.
Dòng mẫu trống: STT 1; STT 2; STT 3 (các cột còn lại để trống).

Nơi nhận
* Ghi chú
(1) Cơ quan chủ quản: Cấp Phòng.
(2) Cơ quan lập kế hoạch: Cấp Đội, Trạm.
(3) Ghi rõ tên vị trí, nút giao thông cần bố trí lực lượng làm nhiệm vụ chỉ huy, điều khiển giao thông đường bộ.
(4) Ghi rõ thời gian làm nhiệm vụ chỉ huy, điều khiển giao thông đường bộ.
(5) Ghi rõ họ tên của CBCS làm nhiệm vụ chỉ huy, điều khiển giao thông đường bộ (đối với vị trí hoặc nút giao thông có từ 02 CBCS làm nhiệm vụ chỉ huy, điều khiển giao thông đường bộ thì phải ghi rõ CBCS nào làm Tổ trưởng).
(6) Ghi rõ cấp bậc của CBCS làm nhiệm vụ chỉ huy, điều khiển giao thông đường bộ.
(7) Ghi rõ loại phương tiện sử dụng (mô tô, ô tô, xe máy chuyên dùng, biển kiểm soát); vũ khí, công cụ hỗ trợ, thiết bị kỹ thuật nghiệp vụ (ghi rõ số lượng, chủng loại, số seri), các biểu mẫu.
(8) Ghi rõ quy ước thông tin.
CHỈ HUY ĐƠN VỊ
(Ký, ghi rõ họ tên)"""
        ledger.append({"page": page, "original": "OCR-collapsed blank deployment table", "suggestion": "semantic column and row reconstruction from source image", "accepted": True, "reason": "source_image_confirmed_table_reconstruction"})
    if doc_id == "TT-13-2025-BCA-P1" and page == 90:
        body = """Bảng tiếp nhận dữ liệu (thông tin, hình ảnh) phản ánh vi phạm hành chính về trật tự, an toàn giao thông đường bộ.

Cột thông tin: (1) Số thứ tự; (2) Thời gian tiếp nhận; (3) Tên hoặc họ và tên, số định danh cá nhân, số căn cước công dân; (4) Địa chỉ; (5) Loại thông tin, hình ảnh; (6) Đại diện tổ chức, cá nhân ký ghi rõ họ tên, số định danh cá nhân, số căn cước công dân (trường hợp cung cấp trực tiếp); (7) Cán bộ tiếp nhận (ký ghi rõ họ tên); (8) Số biên bản, quyết định xử phạt; (9) Họ tên, địa chỉ người vi phạm; (10) Loại phương tiện giao thông, biển số; (11) Thời gian, hành vi vi phạm; (12) Biện pháp ngăn chặn, biện pháp khác; (13) Phạt tiền; (14) Hình thức xử phạt bổ sung, trừ điểm giấy phép lái xe; (15) Thực hiện quyết định xử phạt; (16) Không vi phạm hoặc không đủ căn cứ xác định vi phạm; (17) Ghi chú.
Dòng mẫu trống: STT 1; STT 2; STT 3; STT 4 (các cột còn lại để trống)."""
        ledger.append({"page": page, "original": "OCR-collapsed blank violation-data table", "suggestion": "semantic column and row reconstruction from source image", "accepted": True, "reason": "source_image_confirmed_table_reconstruction"})
    if doc_id == "TT-13-2025-BCA-P1" and page == 94:
        many("53.98mn", "53.98 mm")

    if doc_id == "TT-65-2024-BCA" and page == 8:
        many("giấy phép lái xe Công báo số 65/2024/TT-BCA ngày 12 tháng 11 năm 2024 của", "giấy phép lái xe (Kèm theo Thông tư số 65/2024/TT-BCA ngày 12 tháng 11 năm 2024 của")
        many("ng ạáo6 no ; ĐƠN ĐỀ NGHỊ KIỂM TRA KIẾN THỨC PHÁP LUẬT", "ĐƠN ĐỀ NGHỊ KIỂM TRA KIẾN THỨC PHÁP LUẬT")
    if doc_id == "TT-65-2024-BCA" and page == 9:
        body = """Mẫu số 02
CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
Độc lập - Tự do - Hạnh phúc

BIÊN BẢN KIỂM TRA KIẾN THỨC PHÁP LUẬT
VỀ TRẬT TỰ, AN TOÀN GIAO THÔNG ĐƯỜNG BỘ
Họ và tên: [Cần điền thông tin]
Sinh ngày: [Cần điền thông tin]
Số định danh cá nhân/Số thẻ thường trú/Số thẻ tạm trú: [Cần điền thông tin]
Giấy phép lái xe số [Cần điền thông tin] hạng [Cần điền thông tin] ngày cấp [Cần điền thông tin] tại [Cần điền thông tin]
Đã bị trừ hết điểm từ ngày: [Cần điền thông tin]

I. KẾT QUẢ KIỂM TRA LÝ THUYẾT KIẾN THỨC PHÁP LUẬT
Ngày kiểm tra: [Cần điền thông tin]  Lần thứ: [Cần điền thông tin]
Bảng kết quả: Số điểm tối đa; Số điểm đạt được; Kết luận; Cán bộ kiểm tra ký và ghi rõ họ tên (CB1, CB2); Người dự kiểm tra, người phiên dịch (nếu có) ký tên (điểm chỉ).

II. KẾT QUẢ KIỂM TRA KIẾN THỨC PHÁP LUẬT THEO MÔ PHỎNG
Ngày kiểm tra: [Cần điền thông tin]  Lần thứ: [Cần điền thông tin]
Bảng kết quả: Số điểm tối đa; Số điểm đạt được; Kết luận; Cán bộ kiểm tra ký và ghi rõ họ tên (CB1, CB2); Người dự kiểm tra, người phiên dịch (nếu có) ký tên (điểm chỉ).
Kết quả: Đạt [ ]  Không đạt [ ]

III. XÁC NHẬN KẾT QUẢ KIỂM TRA
(2) [Cần điền thông tin] xác nhận ông/bà [Cần điền thông tin] có kết quả kiểm tra: [Cần điền thông tin] (4)
(3) [Cần điền thông tin], ngày [Cần điền thông tin] tháng [Cần điền thông tin] năm [Cần điền thông tin]
THỦ TRƯỞNG ĐƠN VỊ
(Ký tên, đóng dấu)

Ghi chú:
(1) Tên cơ quan chủ quản [Cần điền thông tin]
(2) Tên cơ quan có thẩm quyền kiểm tra.
(3) Tên tỉnh, thành phố trực thuộc trung ương.
(4) Ghi rõ đạt yêu cầu được phục hồi điểm giấy phép lái xe kể từ ngày [Cần điền thông tin]; trường hợp không đạt yêu cầu thì ghi rõ không đạt."""
        ledger.append({"page": page, "original": "OCR-collapsed inspection result tables and markers", "suggestion": "semantic table and footnote reconstruction from source image", "accepted": True, "reason": "source_image_confirmed_form_reconstruction"})

    if doc_id == "TT-79-2024-BCA":
        if page == 37:
            many("“Trắng);", "“Trắng”);")
        elif page == 38:
            regex(r"^> (CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM)$", r"\1")
        elif page == 40:
            regex(r"^Chữ số .*?mm\. \[Cần điền thông tin\]$", "")
        elif page == 42:
            many("(((Date of expiry)", "(Date of expiry)")
        elif page == 44:
            many("không đây ẩù", "không đầy đủ")
            many("không đây đủ", "không đầy đủ")
            many("qụy định", "quy định")
            many("ghỉ Giải qugết", "ghi Giải quyết")
            many("chuyên quyền sở hữu", "chuyển quyền sở hữu")
        elif page == 45:
            regex(r"^Dung tích: .*?Công sut .*?$", "")
            many("Căn cứ kết luận giám định [Cần điền thông tin]", "Căn cứ kết luận giám định [Cần điền thông tin]")
        elif page == 46:
            # The scan contains a full decision form.  OCR fused the two
            # blank lines at the top and several dotted signature boxes into
            # glyph streams; retain every field/footnote in a semantic form.
            body = """Mẫu ĐKX09
Ban hành kèm theo Thông tư số 79/2024/TT-BCA ngày 15/11/2024 của Bộ trưởng Bộ Công an

...(1)...
...(2)...
Số: .../QĐ-ĐS
..., ngày ... tháng ... năm ...

QUYẾT ĐỊNH
ĐÓNG SỐ MÁY, SỐ KHUNG XE
...(4)...

- Căn cứ quy định tại điểm ... khoản ... Điều ... Thông tư số 79/2024/TT-BCA ngày 15/11/2024 của Bộ trưởng Bộ Công an quy định về cấp, thu hồi chứng nhận đăng ký xe, biển số xe cơ giới, xe máy chuyên dùng;
- Căn cứ ...;
- Căn cứ đề nghị của: ...;

QUYẾT ĐỊNH
Điều 1. Đóng số máy, số khung xe có đặc điểm sau:
Loại xe: [Cần điền thông tin] Biển số: [Cần điền thông tin]
Nhãn hiệu: [Cần điền thông tin] Số loại: [Cần điền thông tin]
Số máy: [Cần điền thông tin] Số khung: [Cần điền thông tin]
Lý do đóng số máy, số khung: [Cần điền thông tin]
Vị trí đóng số: [Cần điền thông tin]
Cán bộ thực hiện đóng số: [Cần điền thông tin]
Nơi dán bản chà số máy sau khi đóng (đóng dấu giáp lai của cơ quan đăng ký xe)
Nơi dán bản chà số khung sau khi đóng (đóng dấu giáp lai của cơ quan đăng ký xe)

Điều 2. Quyết định này có hiệu lực từ ngày ký.
Điều 3. Đồng chí [Cần điền thông tin] chịu trách nhiệm thi hành Quyết định này./.

Nơi nhận:
..., ngày ... tháng ... năm ...
...(5)...
(Ký, ghi rõ họ tên, đóng dấu)

Ghi chú:
(1) Ở Bộ ghi Bộ Công an; ở tỉnh, thành phố trực thuộc Trung ương ghi Công an tỉnh, thành phố.
(2) Ở Bộ ghi Cục CSGT; ở tỉnh, thành phố trực thuộc Trung ương ghi Phòng CSGT; ở cấp huyện ghi Công an thành phố, quận, huyện, thị xã; ở phường, xã, thị trấn ghi Công an phường, xã, thị trấn.
(3) Ghi tên địa phương.
(4) Ở Bộ ghi Cục trưởng; ở tỉnh, thành phố trực thuộc Trung ương ghi Trưởng phòng; ở cấp huyện ghi Trưởng Công an quận, huyện, thị xã, thành phố; ở phường, xã, thị trấn ghi Trưởng Công an phường, xã, thị trấn.
(5) Ở Bộ ghi Cục trưởng; ở tỉnh, thành phố trực thuộc Trung ương ghi Trưởng phòng; ở cấp huyện ghi Trưởng Công an quận, huyện, thị xã, thành phố; ở phường, xã, thị trấn ghi Trưởng Công an phường, xã, thị trấn."""
            ledger.append({"page": page, "original": "OCR-collapsed ĐKX09 form", "suggestion": "semantic form reconstruction from source image", "accepted": True, "reason": "source_image_confirmed_form_reconstruction"})
        elif page == 47:
            regex(r"^Trọng tải:i:", "Trọng tải:")
            many("Lý do: (6)", "Lý do: (6) [Cần điền thông tin]")
        elif page == 49:
            many("Số hóa đơn :.", "Số hóa đơn:")
            many("; -l4 Ghi số giấy tờ", "; (3) Ghi số giấy tờ")
        elif page == 50:
            regex(r"^Mã định danh:.*$", "Mã định danh: (1) [Cần điền thông tin] Loại giấy tờ: [Cần điền thông tin] Cơ quan cấp: [Cần điền thông tin] Ngày cấp: [Cần điền thông tin]")
            regex(r"^Người làm thủ tục:.*$", "Người làm thủ tục: [Cần điền thông tin] Số giấy tờ: [Cần điền thông tin] SĐT: [Cần điền thông tin]")
            regex(r"^Đề nghị:.*$", "Đề nghị: [Cần điền thông tin]")
            regex(r"^Lý do thu hồi:.*$", "Lý do thu hồi: (3) [Cần điền thông tin]")
            regex(r"^Nhãn hiệu:.*$", "Nhãn hiệu: [Cần điền thông tin] Số loại: [Cần điền thông tin]")
            regex(r"^Loại xe:.*$", "Loại xe: [Cần điền thông tin] Dung tích: [Cần điền thông tin] cm³; Công suất: [Cần điền thông tin] kW")
            body = "\n".join(line for line in body.splitlines() if not re.match(r"^(Số loại:|Dung tích:).*", line))
            regex(r"^Số máy .*$", "Số máy: [Cần điền thông tin]")
            regex(r"^Số khung:.*$", "Số khung: [Cần điền thông tin]")
            regex(r"^Trọng tải .*?$", "Trọng tải: [Cần điền thông tin] kg; Số chỗ ngồi: [Cần điền thông tin]; đứng: [Cần điền thông tin]; nằm: [Cần điền thông tin]; Năm sản xuất: [Cần điền thông tin]")
            regex(r"^Kèm theo giấy này có:.*$", "Kèm theo giấy này có: (4) [Cần điền thông tin]")
            # The second owner block in ĐKX11 only has identity number and
            # phone fields; the first-owner document/issuer/date fields must
            # not be copied into it by the broad OCR repair above.
            full_owner_id = "Mã định danh: (1) [Cần điền thông tin] Loại giấy tờ: [Cần điền thông tin] Cơ quan cấp: [Cần điền thông tin] Ngày cấp: [Cần điền thông tin]"
            new_owner_id = "Mã định danh: [Cần điền thông tin] Số điện thoại: [Cần điền thông tin]"
            owner_parts = body.split("Sang tên cho chủ xe mới", 1)
            if len(owner_parts) == 2 and full_owner_id in owner_parts[1]:
                owner_parts[1] = owner_parts[1].replace(full_owner_id, new_owner_id, 1)
                body = "Sang tên cho chủ xe mới".join(owner_parts)
        elif page == 52:
            many("15/1 1/2024", "15/11/2024")
            many("Ghỉ mã định danh", "Ghi mã định danh")
            many("trúng đầu giá đôi với", "trúng đấu giá đối với")
        elif page == 53:
            regex(r"^Số khung: —\[Cần điền thông tin\] 1$", "Số khung: [Cần điền thông tin]")

    if doc_id == "TT-105-2026-BCA" and page == 7:
        many("........, ngày .... tháng .... năm ....", "[Cần điền thông tin], ngày [Cần điền thông tin] tháng [Cần điền thông tin] năm [Cần điền thông tin]")

    if doc_id == "TT-47-2024-BGTVT":
        if page == 43:
            # The source page contains the first half of a five-column table:
            # TT, vehicle type, and the two value columns grouped under
            # ``Chu kỳ (tháng)``.  The native text layer keeps the values but
            # loses the cell boundaries, so a flat value list is ambiguous to
            # retrieval (for example 24/12/06 can be attached to the wrong
            # vehicle type).  Rebuild only the visible rows and label every
            # value column explicitly.  Empty cells are marked as such rather
            # than interpreted as a new legal value.
            body = """Phụ lục V
CHU KỲ KIỂM ĐỊNH
(Ban hành kèm theo Thông tư số 47/2024/TT-BGTVT ngày 15 tháng 11 năm 2024
của Bộ trưởng Bộ Giao thông vận tải)

CHU KỲ KIỂM ĐỊNH
1. Nguyên tắc xác định chu kỳ kiểm định
a) Năm sản xuất của xe được sử dụng làm căn cứ để xác định chu kỳ kiểm định.
Ví dụ: xe cơ giới có năm sản xuất 2025 thì:
- Đến hết 31/12/2027 được tính là đã sản xuất đến (trong thời gian) 2 năm (2027 - 2025 = 02 năm).
- Từ 01/01/2028 được tính là đã sản xuất trên 2 năm (2028 - 2025 = 03 năm).
b) Xe cơ giới kiểm định lần tiếp theo có thời hạn kiểm định tính theo chu kỳ định kỳ nhỏ hơn thời hạn kiểm định của chu kỳ kiểm định lần gần nhất trước đó thì thời hạn kiểm định cấp lần tiếp theo được cấp bằng với thời hạn kiểm định của chu kỳ kiểm định lần gần nhất trước đó tương ứng với “Loại phương tiện” trong Bảng chu kỳ kiểm định nhưng tính từ ngày kiểm định cấp chu kỳ kiểm định lần gần nhất trước đó.
Ví dụ: xe ô tô đến 08 chỗ (không kể chỗ của người của lái xe) không kinh doanh vận tải kiểm định và cấp chu kỳ đầu ngày 10/05/2025 được cấp giấy chứng nhận kiểm định với chu kỳ là 36 tháng, hạn kiểm định đến ngày 09/05/2028; đến ngày 20/05/2025 xe đến kiểm định lại để cấp giấy chứng nhận kiểm định tương ứng với xe kinh doanh vận tải thì thời hạn kiểm định được cấp như sau:
Chu kỳ kiểm định lần đầu của xe đến 08 chỗ (không kể chỗ của người lái xe) có kinh doanh vận tải là 24 tháng được tính từ ngày kiểm định và cấp chu kỳ đầu là ngày 10/05/2025, do đó thời hạn kiểm định được cấp cho xe là: 09/05/2027.

2. Bảng chu kỳ kiểm định

Bảng chu kỳ kiểm định (đơn vị: tháng) gồm các cột:
- TT: số thứ tự của nhóm phương tiện hoặc điều kiện áp dụng.
- Loại phương tiện: loại xe hoặc điều kiện về thời gian sản xuất.
- Chu kỳ đầu (1): giá trị chu kỳ đầu, tính theo tháng.
- Chu kỳ định kỳ (2): giá trị chu kỳ định kỳ, tính theo tháng.

Chú thích cột:
(1) Chu kỳ đầu.
(2) Chu kỳ định kỳ.
Các ô không có số trong bản gốc được ghi là “trống trong bản gốc”; không suy ra giá trị từ ô trống. Bảng tiếp tục ở PDF trang 44.

Các dòng nhìn thấy trên PDF trang 43:
- TT 1 — Loại phương tiện: Ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe) không kinh doanh vận tải — Chu kỳ đầu (1): 36 tháng — Chu kỳ định kỳ (2): trống trong bản gốc.
- TT 1.1 — Điều kiện: Thời gian sản xuất đến 07 năm — Chu kỳ đầu (1): trống trong bản gốc — Chu kỳ định kỳ (2): 24 tháng.
- TT 1.2 — Điều kiện: Thời gian sản xuất trên 07 năm đến 20 năm — Chu kỳ đầu (1): trống trong bản gốc — Chu kỳ định kỳ (2): 12 tháng.
- TT 1.3 — Điều kiện: Thời gian sản xuất trên 20 năm — Chu kỳ đầu (1): trống trong bản gốc — Chu kỳ định kỳ (2): 06 tháng.
- TT 2 — Loại phương tiện: Ô tô chở người các loại đến 08 chỗ (không kể chỗ của người của lái xe) có kinh doanh vận tải — Chu kỳ đầu (1): 24 tháng — Chu kỳ định kỳ (2): trống trong bản gốc.
- TT 2.1 — Điều kiện: Thời gian sản xuất đến 05 năm — Chu kỳ đầu (1): trống trong bản gốc — Chu kỳ định kỳ (2): 12 tháng.
- TT 2.2 — Điều kiện: Thời gian sản xuất trên 05 năm — Chu kỳ đầu (1): trống trong bản gốc — Chu kỳ định kỳ (2): 06 tháng."""
            ledger.append({"page": page, "original": "OCR-collapsed inspection-cycle table", "suggestion": "explicit TT/vehicle type/initial-cycle/periodic-cycle columns with source blanks preserved", "accepted": True, "reason": "source_image_confirmed_table_reconstruction"})
        elif page == 44:
            # Page 44 is the continuation of the same table. Keep the row
            # identifiers and both value columns explicit; rows 8.1–8.3 use
            # the single merged ``Chu kỳ kiểm định (tháng)`` column shown in
            # the source rather than the two-column schema for rows 1–7.
            body = """Bảng chu kỳ kiểm định — phần tiếp theo từ PDF trang 43 (đơn vị: tháng)

Các cột tiếp tục của bảng:
- TT: số thứ tự của nhóm phương tiện hoặc điều kiện áp dụng.
- Loại phương tiện/điều kiện: loại xe hoặc điều kiện về thời gian sản xuất.
- Chu kỳ đầu (1): giá trị chu kỳ đầu, tính theo tháng.
- Chu kỳ định kỳ (2): giá trị chu kỳ định kỳ, tính theo tháng.

Các dòng nhìn thấy trên PDF trang 44:
- TT 2.3 — Điều kiện: Có cải tạo (3) — Chu kỳ đầu (1): 12 tháng — Chu kỳ định kỳ (2): 06 tháng.
- TT 3 — Loại phương tiện: Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe) và ô tô chở người chuyên dùng — Chu kỳ đầu (1): 24 tháng — Chu kỳ định kỳ (2): trống trong bản gốc.
- TT 3.1 — Điều kiện: Thời gian sản xuất đến 05 năm — Chu kỳ đầu (1): trống trong bản gốc — Chu kỳ định kỳ (2): 12 tháng.
- TT 3.2 — Điều kiện: Thời gian sản xuất trên 05 năm — Chu kỳ đầu (1): trống trong bản gốc — Chu kỳ định kỳ (2): 06 tháng.
- TT 3.3 — Điều kiện: Có cải tạo (3) — Chu kỳ đầu (1): 12 tháng — Chu kỳ định kỳ (2): 06 tháng.
- TT 3.4 — Điều kiện: Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe), đã sản xuất từ 15 năm trở lên (kể cả ô tô chở người trên 08 chỗ (không kể chỗ của người của lái xe) đã cải tạo thành ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe)) — Chu kỳ đầu (1): trống trong bản gốc — Chu kỳ định kỳ (2): 03 tháng.
- TT 4 — Loại phương tiện: Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo, rơ moóc, sơmi rơ moóc — Chu kỳ đầu (1): 24 tháng — Chu kỳ định kỳ (2): trống trong bản gốc.
- TT 4.1 — Điều kiện: Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo có thời gian sản xuất đến 07 năm; rơ moóc, sơmi rơ moóc có thời gian sản xuất đến 12 năm — Chu kỳ đầu (1): trống trong bản gốc — Chu kỳ định kỳ (2): 12 tháng.
- TT 4.2 — Điều kiện: Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo có thời gian sản xuất trên 07 năm; rơ moóc, sơmi rơ moóc có thời gian sản xuất trên 12 năm — Chu kỳ đầu (1): trống trong bản gốc — Chu kỳ định kỳ (2): 06 tháng.
- TT 4.3 — Điều kiện: Có cải tạo (3) — Chu kỳ đầu (1): 12 tháng — Chu kỳ định kỳ (2): 06 tháng.
- TT 5 — Loại phương tiện: Xe chở người bốn bánh có gắn động cơ — Chu kỳ đầu (1): 18 tháng — Chu kỳ định kỳ (2): 12 tháng.
- TT 6 — Loại phương tiện: Xe chở hàng bốn bánh có gắn động cơ — Chu kỳ đầu (1): 12 tháng — Chu kỳ định kỳ (2): 06 tháng.
- TT 7 — Loại phương tiện: Xe máy chuyên dùng — Chu kỳ đầu (1): 18 tháng — Chu kỳ định kỳ (2): 12 tháng.
- TT 8 — Loại phương tiện: Xe mô tô, xe gắn máy — cột giá trị theo bản gốc là Chu kỳ kiểm định (tháng), dùng một cột gộp thay cho hai cột chu kỳ đầu/định kỳ.
- TT 8.1 — Điều kiện: Thời gian sản xuất đến 05 năm — Chu kỳ kiểm định (tháng): 60 tháng (4).
- TT 8.2 — Điều kiện: Thời gian sản xuất trên 05 năm đến 12 năm — Chu kỳ kiểm định (tháng): 24 tháng.
- TT 8.3 — Điều kiện: Thời gian sản xuất trên 12 năm — Chu kỳ kiểm định (tháng): 12 tháng.

Hướng dẫn thực hiện:
(1) Chu kỳ đầu áp dụng như sau:
- Xe cơ giới, xe máy chuyên dùng thuộc đối tượng miễn kiểm định lần đầu;
- Xe ô tô, rơ moóc, sơ mi rơ moóc, xe chở người bốn bánh có gắn động cơ, xe chở hàng bốn bánh có gắn động cơ, xe máy chuyên dùng chưa qua sử dụng thuộc đối tượng kiểm định lần đầu (có năm sản xuất đến năm được cấp giấy chứng nhận kiểm định lần đầu dưới 03 năm (năm sản xuất cộng 02 năm));
(2) Áp dụng đối với xe kiểm định định kỳ; xe không thuộc đối tượng được áp dụng chu kỳ đầu;
(3) Áp dụng đối với xe cơ giới có cải tạo là xe cơ giới thực hiện cải tạo chuyển đổi công năng hoặc thay đổi một trong các hệ thống: lái, phanh (trừ trường hợp lắp thêm bàn đạp phanh phụ).

Phần chú thích (4) tiếp tục ở PDF trang 45."""
            ledger.append({"page": page, "original": "OCR-collapsed inspection-cycle continuation and footnotes", "suggestion": "explicit rows 2.3–8.3, value columns, merged motorcycle column, and footnotes", "accepted": True, "reason": "source_image_confirmed_table_reconstruction"})
        elif page == 45:
            body = """Hướng dẫn thực hiện (tiếp):
(4) 60 tháng tính từ ngày xuất xưởng xe mô tô, xe gắn máy. Trường hợp xe mô tô, xe gắn máy trong cơ sở dữ liệu không có thông tin về ngày xuất xưởng thì tính từ ngày 31 tháng 12 của năm sản xuất xe."""
            ledger.append({"page": page, "original": "OCR-separated inspection-cycle footnote", "suggestion": "retain footnote (4) as the continuation of the p.43–44 table", "accepted": True, "reason": "source_image_confirmed_table_footnote"})
        elif page == 63:
            marker = "STT\nNội dung tính toán"
            start = body.find(marker)
            if start >= 0:
                block = _tt47_table_block(
                    "Bảng nội dung tính toán và nội dung cải tạo (Phụ lục XIV, mục A.I.4; tiếp tục p.64)",
                    ["STT", "Nội dung tính toán", "Xe ô tô", "Rơ moóc, sơ mi rơ moóc"],
                    [
                        ("1", ["Động lực học kéo và khả năng tăng tốc của xe", "x(1)", "---"]),
                        ("2", ["Tính ổn định ngang, ổn định dọc của xe khi không tải và khi đầy tải", "x", "x"]),
                        ("3", ["Tính ổn định của xe khi quay vòng", "x", "---"]),
                        ("4", ["Tính ổn định của xe có lắp cơ cấu chuyên dùng khi cơ cấu chuyên dùng hoạt động (2)", "x", "x"]),
                        ("5", ["Động học lái", "x(3)", "x(4)"]),
                        ("6", ["Động học quay vòng của đoàn xe", "---", "x"]),
                        ("7", ["Động lực học khi phanh", "---", "x"]),
                        ("8", ["Động học cơ cấu nâng hạ thùng xe (5)", "x", "x"]),
                        ("1", ["Khung xe (mục b: kiểm nghiệm bền)", "x (6)", "x"]),
                        ("2", ["Khung xương của thân xe; dầm ngang sàn xe hoặc dầm ngang của thùng xe; liên kết (mô tả tiếp p.64)", "x", "x"]),
                    ],
                )
                block = block.replace(
                    "- Hàng 1: STT=1; Nội dung tính toán=Khung xe (mục b: kiểm nghiệm bền)",
                    "Nhóm b) Tính toán kiểm nghiệm bền các chi tiết, tổng thành, hệ thống\n- Hàng 1: STT=1; Nội dung tính toán=Khung xe (mục b: kiểm nghiệm bền)",
                    1,
                )
                body = body[:start] + block
                ledger.append({"page": page, "original": "OCR-collapsed dense engineering table", "suggestion": "explicit row/column semantic reconstruction; preserve x and --- meanings", "accepted": True, "reason": "source_image_confirmed_table_reconstruction"})
        elif page == 64:
            end_marker = "x: Có áp dụng."
            end = body.find(end_marker)
            if end >= 0:
                block = _tt47_table_block(
                    "Bảng nội dung kiểm nghiệm bền — phần tiếp theo (Phụ lục XIV, mục A.I.4.b; mô tả hàng 2 đã bắt đầu ở p.63)",
                    ["STT", "Nội dung tính toán", "Xe ô tô", "Rơ moóc, sơ mi rơ moóc"],
                    [
                        ("3", ["Khung xương ghế và liên kết của ghế với sàn xe", "x", "x (7)"]),
                        ("4", ["Trục các đăng", "x (8)", "---"]),
                        ("5", ["Cầu xe", "---", "x"]),
                        ("6", ["Lốp xe", "---", "x"]),
                        ("7", ["Cơ cấu lái; dẫn động lái", "---", "x (4)"]),
                        ("8", ["Cơ cấu phanh, dẫn động phanh", "---", "x"]),
                        ("9", ["Hệ thống treo", "---", "x"]),
                        ("10.1", ["Xi téc — Vỏ xi téc ở trạng thái vận hành và trạng thái chịu áp suất (nếu có)", "x", "x"]),
                        ("10.2", ["Xi téc — Mối hàn giữa xi téc và chân đỡ", "x", "x"]),
                        ("11", ["Chốt kéo sơ mi rơ moóc; Liên kết chốt kéo với khung sơ mi rơ moóc", "---", "x"]),
                        ("12", ["Chốt hãm công-ten-nơ", "---", "x"]),
                        ("13", ["Liên kết giữa các bộ phận của trang thiết bị chuyên dùng; liên kết các trang thiết bị chuyên dùng với khung xe", "x", "x"]),
                        ("14", ["Tính toán kiểm tra phụ tải điện (9)", "x", ""]),
                        ("15", ["Các tính toán khác (nếu có) (10)", "x", "x"]),
                    ],
                )
                guide = body.find("Hướng dẫn ghi:", end)
                tail = body[guide:] if guide >= 0 else ""
                body = block + "\n\nKý hiệu gốc: x = Có áp dụng; dấu ba gạch ngang = Không áp dụng.\n\n" + tail
                ledger.append({"page": page, "original": "OCR-collapsed continuation table", "suggestion": "restore row 2 continuation, split Xi téc subrows 10.1/10.2, and label columns", "accepted": True, "reason": "source_image_confirmed_table_reconstruction"})
        elif page == 65:
            marker = "STT\nNội dung tính toán\nNội dung cải tạo"
            start = body.find(marker)
            if start >= 0:
                block = _tt47_table_block(
                    "Bảng nội dung tính toán xe máy chuyên dùng (Phụ lục XIV, mục B.I.3)",
                    ["STT", "Nội dung tính toán", "Nội dung cải tạo"],
                    [
                        ("1", ["Tính toán cơ cấu di chuyển", "---"]),
                        ("2", ["Tính toán cơ cấu quay", "---"]),
                        ("3", ["Tính toán hệ thống công tác", "x"]),
                        ("4", ["Tính toán hệ thống thủy lực", "x"]),
                        ("5", ["Tính toán cơ cấu phanh, dẫn động phanh di chuyển", "---"]),
                    ],
                )
                body = body[:start] + block
                ledger.append({"page": page, "original": "OCR-collapsed specialist-vehicle table", "suggestion": "restore STT 1–5 and explicit applicability column", "accepted": True, "reason": "source_image_confirmed_table_reconstruction"})
        elif page == 75:
            marker = "ST\nT\nThông số kỹ thuật"
            start = body.find(marker)
            if start >= 0:
                block = _tt47_table_block(
                    "Bảng các thông số kỹ thuật — Mẫu giấy chứng nhận cải tạo xe cơ giới (Phụ lục XVIII, mẫu số 01; tiếp p.76)",
                    ["STT", "Thông số kỹ thuật", "Đơn vị", "Xe cơ giới trước cải tạo", "Xe cơ giới sau cải tạo"],
                    [
                        ("1", ["Loại phương tiện", "---", "", ""]),
                        ("2", ["Xe sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường", "---", "[ ] Có", "[ ] Có"]),
                        ("3", ["Cho phép tự động hóa điều khiển", "---", "[ ] Một phần; [ ] Toàn phần", "[ ] Một phần; [ ] Toàn phần"]),
                        ("4", ["Kích thước bao ngoài (dài x rộng x cao)", "mm", "", ""]),
                        ("5", ["Khoảng cách trục", "mm", "", ""]),
                        ("6", ["Vết bánh xe (trước/sau)", "mm", "", ""]),
                        ("7", ["Khối lượng bản thân", "kg", "", ""]),
                    ],
                )
                body = body[:start] + block
                ledger.append({"page": page, "original": "OCR-collapsed certificate table header/rows", "suggestion": "restore STT 1–7, units, checkbox fields, and before/after columns", "accepted": True, "reason": "source_image_confirmed_table_reconstruction"})
        elif page == 76:
            start = body.find("Số người cho phép chở")
            end_marker = "Xe cơ giới đã được chứng nhận cải tạo"
            end = body.find(end_marker)
            if start >= 0 and end > start and "Bảng các thông số kỹ thuật — phần tiếp theo (nối p.75)" not in body:
                block = _tt47_table_block(
                    "Bảng các thông số kỹ thuật — phần tiếp theo (nối p.75)",
                    ["STT", "Thông số kỹ thuật", "Đơn vị", "Xe cơ giới trước cải tạo", "Xe cơ giới sau cải tạo"],
                    [
                        ("8", ["Số người cho phép chở (ngồi/đứng/nằm) (không bao gồm người lái)", "người", "", ""]),
                        ("9", ["Khối lượng hàng chuyên chở cho phép tham gia giao thông", "kg", "", ""]),
                        ("10", ["Khối lượng toàn bộ cho phép tham gia giao thông", "kg", "", ""]),
                        ("11", ["Động cơ", "", "", ""]),
                        ("…", ["Các thông số kỹ thuật khác của xe cơ giới nếu có thay đổi do cải tạo", "", "", ""]),
                    ],
                )
                body = body[:start] + block + "\n\n" + body[end:]
                ledger.append({"page": page, "original": "OCR-collapsed certificate table continuation", "suggestion": "restore STT 8–11 and the explicit other-parameters row", "accepted": True, "reason": "source_image_confirmed_table_reconstruction"})
        elif page == 80:
            start = body.find("TT\nBiển đăng ký")
            continuation = re.search(r"\nCơ sở thiết kế.*?cung cấp bản sao hồ sơ", body, flags=re.S)
            if start >= 0 and continuation:
                identity = _tt47_table_block(
                    "Bảng nhận dạng xe trong văn bản chấp thuận sử dụng chung",
                    ["TT", "Biển đăng ký", "Số động cơ", "Số khung", "Ký hiệu thiết kế"],
                    [("1", ["", "", "", ""])],
                )
                technical = _tt47_table_block(
                    "Bảng thông số kỹ thuật — Phụ lục XIX",
                    ["TT", "Thông số kỹ thuật", "Đơn vị", "Xe cơ giới trước cải tạo", "Xe cơ giới sau cải tạo"],
                    [
                        ("1", ["Loại phương tiện", "---", "", ""]),
                        ("2", ["Kích thước bao ngoài (dài x rộng x cao)", "mm", "", ""]),
                        ("3", ["Khoảng cách trục", "mm", "", ""]),
                        ("4", ["Vết bánh xe (trước/sau)", "mm", "", ""]),
                        ("5", ["Khối lượng bản thân", "kg", "", ""]),
                        ("6", ["Số người cho phép chở (ngồi/đứng/nằm) (không bao gồm người lái)", "người", "", ""]),
                        ("7", ["Khối lượng hàng chuyên chở cho phép lớn nhất", "kg", "", ""]),
                        ("8", ["Khối lượng toàn bộ cho phép lớn nhất", "kg", "", ""]),
                        ("…", ["Các thông số kỹ thuật khác của xe cơ giới có thay đổi sau cải tạo", "", "", ""]),
                    ],
                )
                body = body[:start] + identity + "\n\n" + technical + body[continuation.start():]
                ledger.append({"page": page, "original": "OCR-collapsed identity and technical tables", "suggestion": "restore identity schema, STT 1–8, and before/after columns", "accepted": True, "reason": "source_image_confirmed_table_reconstruction"})
        elif page == 30:
            # The source is a blank technical-inspection form. OCR preserved
            # the labels but dropped the table rows; express the columns and
            # empty row slots as semantic text instead of inventing values.
            body = """Mô men xoắn lớn nhất/Tốc độ quay (N.m/rpm): [Cần điền thông tin]
Động cơ điện
Loại ắc quy/điện áp-dung lượng (V-kWh): [Cần điền thông tin]

Bảng thông tin động cơ điện: (1) Ký hiệu động cơ; (2) Loại động cơ; (3) Công suất lớn nhất.
Dòng mẫu trống: STT 1; STT 2; STT 3 (các cột còn lại để trống).

Hệ thống truyền lực: Kiểu ly hợp; Dẫn động ly hợp; Kiểu hộp số chính; Số cấp tiến; Hộp số phụ; Số cấp tiến; Trục dẫn hướng; Trục chủ động.
Hệ thống lái: Kiểu cơ cấu lái; Kiểu dẫn động.
Hệ thống phanh: Cơ cấu phanh (trục 1, trục 2, …); Kiểu dẫn động phanh chính; Loại phanh đỗ; Loại phanh bổ trợ.

Thông tin các trục: Kiểu treo; Kiểu giảm chấn; Số lốp; Cỡ lốp. Dòng mẫu trống: trục 1; trục 2.
Thiết bị đặc trưng (mô tả thiết bị đặc trưng nếu có): [Cần điền thông tin]
Nơi dán bản chà số khung (5): [Cần điền thông tin]
Nơi dán bản chà số động cơ: [Cần điền thông tin]

Đăng kiểm viên
(ký, ghi rõ họ tên)
[Cần điền thông tin], ngày [Cần điền thông tin] tháng [Cần điền thông tin] năm [Cần điền thông tin]
Đại diện cơ sở đăng kiểm
(ký tên và đóng dấu)"""
            ledger.append({"page": page, "original": "OCR-collapsed blank technical form tables", "suggestion": "semantic column and row reconstruction from source image", "accepted": True, "reason": "source_image_confirmed_table_reconstruction"})
        elif page == 37:
            marker = "Công suất lớn nhất của động cơ điện"
            if marker in body and "Bộ trường biểu mẫu kỹ thuật" not in body:
                body = """Bộ trường biểu mẫu kỹ thuật (không có dữ liệu điền sẵn)
- Trường: Công suất lớn nhất của động cơ điện (kW) — giá trị: trống trong bản gốc.
- Trường: Loại ắc quy/điện áp-dung lượng (V-kWh) — giá trị: trống trong bản gốc.
- Nhóm Hệ thống truyền lực: Kiểu ly hợp; Dẫn động ly hợp; Kiểu hộp số chính; Số cấp tiến của hộp số chính; Có hộp số phụ; Số cấp tiến của hộp số phụ; Trục dẫn hướng; Trục chủ động.
- Nhóm Hệ thống lái: Kiểu cơ cấu lái; Kiểu dẫn động.
- Nhóm Hệ thống phanh: Cơ cấu phanh (trục 1, trục 2, …); Kiểu dẫn động phanh chính; Loại phanh đỗ; Loại phanh bổ trợ.

Bảng thông tin các trục (biểu mẫu trống)
Cột: Trục; Kiểu treo; Kiểu giảm chấn; Số lốp; Cỡ lốp.
- Hàng trục 1: các cột giá trị để trống trong bản gốc.
- Hàng trục 2: các cột giá trị để trống trong bản gốc.

- Trường: Thiết bị đặc trưng (mô tả thiết bị đặc trưng nếu có) — giá trị: trống trong bản gốc.

Đăng kiểm viên
(ký và ghi rõ họ tên)
[Cần điền thông tin], ngày [Cần điền thông tin] tháng [Cần điền thông tin] năm [Cần điền thông tin]
Đại diện cơ sở đăng kiểm
(ký và đóng dấu)"""
                ledger.append({"page": page, "original": "OCR-collapsed two-column technical form", "suggestion": "separate field groups and the four-column axle subtable", "accepted": True, "reason": "source_image_confirmed_form_reconstruction"})
        elif page == 50:
            field_start = body.find("Hệ thống lái")
            field_end = body.find("Chúng tôi cam kết", field_start)
            if field_start >= 0 and field_end > field_start and "Bộ trường biểu mẫu kỹ thuật" not in body:
                field_block = """Bộ trường biểu mẫu kỹ thuật (tiếp p.49; không có dữ liệu điền sẵn)
- Nhóm Hệ thống lái: Kiểu cơ cấu lái; Kiểu dẫn động.
- Nhóm Hệ thống phanh: Cơ cấu phanh (trục 1, trục 2, …); Kiểu dẫn động phanh chính; Loại phanh đỗ; Loại phanh bổ trợ.

Bảng thông tin các trục (biểu mẫu trống)
Cột: Trục; Kiểu treo; Kiểu giảm chấn; Số lốp; Cỡ lốp.
- Hàng trục 1: các cột giá trị để trống trong bản gốc.
- Hàng trục 2: các cột giá trị để trống trong bản gốc.

- Trường: Thiết bị đặc trưng (mô tả thiết bị đặc trưng nếu có) — giá trị: trống trong bản gốc.

"""
                body = body[:field_start] + field_block + body[field_end:]
                ledger.append({"page": page, "original": "OCR-collapsed continuation technical form", "suggestion": "separate field groups and axle subtable", "accepted": True, "reason": "source_image_confirmed_form_reconstruction"})
            table_start = body.find("STT\nBiển số")
            table_end = body.find("Đường kiểm tra phanh", table_start)
            if table_start >= 0 and table_end > table_start and "Bảng phương tiện đề nghị kiểm định ngoài cơ sở" not in body:
                table_block = _tt47_table_block(
                    "Bảng phương tiện đề nghị kiểm định ngoài cơ sở",
                    ["STT", "Biển số", "Số khung", "Số máy", "Ngày hết hạn kiểm định"],
                    [("1", ["29C-12345", "", "", ""]), ("2", ["", "", "", ""])],
                )
                body = body[:table_start] + table_block + "\n\n" + body[table_end:]
                ledger.append({"page": page, "original": "OCR-collapsed vehicle request table", "suggestion": "restore five columns and rows 1–2", "accepted": True, "reason": "source_image_confirmed_form_reconstruction"})
        elif page == 55:
            table_start = body.find("TT\nThông số\nGiá trị\nKết luận")
            table_end = body.find("Đăng kiểm viên", table_start)
            if table_start >= 0 and table_end > table_start and "Bảng thông số kiểm tra bằng thiết bị" not in body:
                table_block = _tt47_table_block(
                    "Bảng thông số kiểm tra bằng thiết bị",
                    ["TT", "Thông số", "Giá trị", "Kết luận"],
                    [
                        ("1", ["Nồng độ CO (%)", "", ""]),
                        ("2", ["Nồng độ HC (ppm)", "", ""]),
                        ("3", ["Tốc độ động cơ (rpm) (min/max)", "", ""]),
                        ("4", ["Độ khói trung bình (%)", "", ""]),
                        ("5", ["Sai lệch lớn nhất các lần đo", "", ""]),
                        ("6", ["Thời gian gia tốc lớn nhất (s)", "", ""]),
                    ],
                )
                signature = "Khu vực chữ ký ngoài bảng: Đăng kiểm viên; Ký xác nhận (Nguồn: ngoài bảng)."
                tail = re.sub(r"^Đăng kiểm viên:?\s*\nKý xác nhận:?\s*\n", "", body[table_end:], count=1)
                body = body[:table_start] + table_block + "\n\n" + signature + "\n" + tail
                ledger.append({"page": page, "original": "OCR-collapsed six-row measurement table", "suggestion": "explicit TT/Thông số/Giá trị/Kết luận columns; keep signature outside table", "accepted": True, "reason": "source_image_confirmed_form_reconstruction"})
        elif page == 52:
            if "Bảng checklist kiểm định xe máy chuyên dùng" not in body:
                table_block = _tt47_table_block(
                    "Bảng checklist kiểm định xe máy chuyên dùng (phần p.52; tiếp p.53)",
                    ["TT", "Hạng mục kiểm tra", "Nội dung kiểm tra", "Kết luận (1)"],
                    [
                        ("1", ["Thông số kỹ thuật cơ bản", "Khối lượng bản thân; Kích thước bao (Dài x Rộng x Cao); Động cơ: Ký hiệu/loại động cơ; Loại nhiên liệu", ""]),
                        ("2", ["Thông số kỹ thuật đặc trưng (2)", "", ""]),
                        ("3", ["Yêu cầu chung", "Số khung, số động cơ; Hình dáng, kích thước, trọng lượng và kết cấu chung; Thân vỏ, buồng lái; khung và sàn bệ chính", ""]),
                        ("4", ["Động cơ và hệ thống truyền động", "Tình trạng chung, sự hoạt động; hệ thống truyền động cơ khí (tình trạng hoạt động; ly hợp); hệ thống truyền động thủy lực (bơm, động cơ, bộ phận và dầu thủy lực)", ""]),
                        ("5", ["Hệ thống di chuyển", "Tình trạng chung, sự hoạt động; hệ truyền lực di chuyển; bánh xe (bánh lốp/bánh thép/bánh xích)", ""]),
                        ("6", ["Hệ thống lái và điều khiển", "Lái bằng vô lăng; lái bằng cần lái; tình trạng hoạt động, lực điều khiển và các chi tiết, thiết bị chỉ thị, cơ cấu hạn chế hành trình (tiếp p.53)", ""]),
                    ],
                )
                body = """Mẫu số 02. Phiếu kiểm định dùng cho xe máy chuyên dùng
CƠ SỞ ĐĂNG KIỂM (mã số cơ sở)
PHIẾU KIỂM ĐỊNH XE MÁY CHUYÊN DÙNG
- Trường phiếu: Ngày kiểm định; Số phiếu (*); Chủ xe; Số điện thoại; Biển số; Kiểm định lần; Địa điểm kiểm tra.
- Loại kiểm định: [ ] Lần đầu; [ ] Định kỳ; [ ] Tại cơ sở đăng kiểm; [ ] Ngoài cơ sở đăng kiểm.
- Thông tin chung: Loại xe máy chuyên dùng; Nhãn hiệu/Tên thương mại; Số quản lý; Mã kiểu loại; Năm sản xuất; Số động cơ; Nước sản xuất; Số khung.

""" + table_block
                ledger.append({"page": page, "original": "native text layer interleaved duplicate form header", "suggestion": "reorder form header before checklist and map rows 1–6 to explicit columns", "accepted": True, "reason": "source_image_confirmed_form_reconstruction"})
        elif page == 53:
            if "Bảng checklist kiểm định xe máy chuyên dùng — phần tiếp" not in body:
                table_block = _tt47_table_block(
                    "Bảng checklist kiểm định xe máy chuyên dùng — phần tiếp p.52",
                    ["TT", "Hạng mục kiểm tra", "Nội dung kiểm tra", "Kết luận (1)"],
                    [
                        ("7", ["Hệ thống phanh (3)", "Yêu cầu chung: dầu phanh/khí nén, đường ống, cơ cấu điều khiển, hành trình bàn đạp, bình chứa, lực điều khiển; yêu cầu đường thử phanh; hiệu quả phanh", ""]),
                        ("8", ["Hệ thống treo", "Sự lắp đặt và hoạt động", ""]),
                        ("9", ["Hệ thống nhiên liệu", "Hệ thống nhiên liệu xăng hoặc điêzen; hệ thống nhiên liệu LPG/CNG", ""]),
                        ("10", ["Hệ thống điện", "Tình trạng chung, sự lắp đặt", ""]),
                        ("11", ["Khung và thân vỏ", "Tình trạng chung, sự lắp đặt", ""]),
                        ("12", ["Ghế ngồi trong khoang người lái", "Sự lắp đặt, hoạt động", ""]),
                        ("13", ["Hệ thống chiếu sáng và tín hiệu", "Đèn chiếu sáng phía trước (5); đèn tín hiệu; còi điện (5)", ""]),
                        ("14", ["Gương chiếu hậu, thiết bị quan sát", "Sự lắp đặt, hoạt động", ""]),
                        ("15", ["Hệ thống gạt nước", "Tình trạng chung, sự hoạt động", ""]),
                        ("16", ["Đồng hồ tốc độ, các đồng hồ đo khác (nếu có)", "Sự hoạt động và hiển thị", ""]),
                        ("17", ["Hệ thống công tác", "Tình trạng hoạt động, sự lắp đặt; kết cấu của hệ thống; định vị khi di chuyển", ""]),
                        ("18", ["Quy định về bảo vệ môi trường (4)(5)", "Động cơ cháy do nén; động cơ cháy cưỡng bức; tiếng ồn (5)", ""]),
                    ],
                )
                body = table_block + """

Các hạng mục không đạt (nếu có): [Cần điền thông tin]
Kết luận chung: [ ] Đạt yêu cầu / [ ] Không đạt yêu cầu
Chu kỳ kiểm định: (tháng); Giấy chứng nhận có hiệu lực đến hết ngày: [Cần điền thông tin]

Đăng kiểm viên
(Ký, ghi rõ họ tên)

Hướng dẫn ghi
(*) Số phiếu kiểm định phải theo thứ tự tăng dần, phù hợp với thời gian thực hiện kiểm định phương tiện trong năm."""
                ledger.append({"page": page, "original": "OCR-collapsed checklist continuation", "suggestion": "restore rows 7–18 and keep conclusion/signature outside the grid", "accepted": True, "reason": "source_image_confirmed_form_reconstruction"})
        elif page in {32, 35}:
            # The page-scoped pass runs three times; avoid stacking the same
            # row marker on every pass.
            regex(r"^(?<!1\n)(Bản sao Chứng nhận đăng ký xe)$", "1\\n\\1")
        elif page == 61:
            regex(r"^của Bộ trưởng Bộ Giao thông vận tải\)\)$", "")
        elif page == 63:
            regex(r"^(?<!2\n)(Tính ổn định ngang, ổn định dọc của xe khi)$", "2\\n\\1")
        elif page == 64:
            regex(r"^(?<!3\n)(Khung xương ghế và liên kết của ghế với)$", "3\\n\\1")
            regex(r"^(?<!4\n)(Trục các đăng)$", "4\\n\\1")
            regex(r"^(?<!5\n)(Cầu xe)$", "5\\n\\1")
        elif page == 84:
            # Reuse the clean notice text from the adjacent purple-pink
            # certificate page; both certificates carry the same six safety
            # warnings, while the form fields below remain page-specific.
            notice = """CHỦ XE, LÁI XE CẦN BIẾT
Vehicle owners, drivers should be aware of the followings
1. Khi tham gia giao thông phải mang theo Chứng nhận kiểm định. Nộp lại Chứng nhận kiểm định và Tem kiểm định khi có thông báo thu hồi của các Cơ sở đăng kiểm.
Vehicle operators must carry the inspection certificate while in traffic. Return the inspection certificate and inspection sticker when receiving a withdrawal notice from the Inspection Centers.
2. Không sử dụng Chứng nhận kiểm định, Tem kiểm định bị sửa chữa, tẩy xoá nội dung và làm giả.
Do not use inspection certificates or inspection stickers that have been altered, erased, or forged.
3. Phải bảo dưỡng, sửa chữa để bảo đảm duy trì tình trạng kỹ thuật của phương tiện; chịu trách nhiệm theo quy định của pháp luật đối với hành vi đưa phương tiện không bảo đảm an toàn kỹ thuật và bảo vệ môi trường tham gia giao thông đường bộ.
Perform maintenance and repairs to maintain the vehicle's technical condition; be legally liable for operating a vehicle that fails to meet technical safety and environmental protection requirements on roads.
4. Không cải tạo trái phép; cố ý can thiệp làm sai lệch chỉ số trên đồng hồ báo quãng đường đã chạy; cắt, hàn, tẩy xóa, đục sửa, đóng lại trái phép số khung, số động cơ.
Do not conduct unauthorized vehicle modifications; intentionally alter the odometer; or illegally cut, weld, erase, tamper with, or re-stamp the chassis number or engine number.
5. Không tự ý can thiệp, thay đổi phần mềm điều khiển của xe, động cơ của xe đã được đăng ký với cơ quan quản lý nhằm mục đích gian lận kết quả kiểm định; không thuê, mượn phụ tùng chỉ để thực hiện việc kiểm định.
Do not independently interfere with or alter the vehicle's control software or engine registered with regulatory authorities to manipulate inspection results; do not rent or borrow parts solely for inspection purposes.
6. Chứng nhận kiểm định, Tem kiểm định không còn hiệu lực khi xe bị tai nạn giao thông đến mức không bảo đảm an toàn kỹ thuật và bảo vệ môi trường.
The inspection certificate and inspection sticker are no longer valid if the vehicle is involved in a traffic accident to the extent that it no longer meets technical safety and environmental protection requirements.

"""
            start = body.find("CHỦ XE, LÁI XE CẦN BIẾT")
            end = body.find("BỘ GIAO THÔNG VẬN TẢI")
            if start >= 0 and end > start:
                body = body[:start] + notice + body[end:]
                ledger.append({"page": page, "original": "OCR-corrupted safety notice", "suggestion": "source-confirmed six-item notice", "accepted": True, "reason": "source_image_confirmed_form_reconstruction"})
            many("MOT letnam Register", "MOT - Vietnam Register")
            many("Vehicle inspection №", "Vehicle inspection No")
            many("CƠ SỞ ĐĂNG KIÊM", "CƠ SỞ ĐĂNG KIỂM")
            many("'PERIODICAL INSPECTION CERTIFICATE.", "PERIODICAL INSPECTION CERTIFICATE")
            many("'AND ENVIRONMENTAL PROTECTION REQUIREMENTS", "AND ENVIRONMENTAL PROTECTION REQUIREMENTS")
            many("Loại phương tiện ([ehiele# epe) ŠAc", "Loại phương tiện (Vehicle type): [Cần điền thông tin]")
            many("Nhóm phương tiện (fehele š group) ni ầ", "Nhóm phương tiện (Vehicle's group): [Cần điền thông tin]")
            many("Clean, green energn' vehicle", "Clean, green energy vehicle")
            many("'Nhân hiệu, tên thương mại", "Nhãn hiệu, tên thương mại")
            many("lột phần /Parriall); [", "Một phần (Partially) [ ] Toàn phần (Fully) [ ]")
            many("Mã kiểu loại /Model code):.", "Mã kiểu loại (Model code): [Cần điền thông tin]")
            many("Số động cơ /Engine No): J", "Số động cơ (Engine No): [Cần điền thông tin]")
            many("Số khung /Chassis No)", "Số khung (Chassis No): [Cần điền thông tin]")
            many("Năm / Nước sản xuất: 'Niên hạn sử dụng", "Năm / Nước sản xuất: [Cần điền thông tin] / Niên hạn sử dụng: [Cần điền thông tin]")
            many("Công thức bánh xe: 'Vết bánh xe: j (mm) (Ifheel formmla) (Wheel tread)", "Công thức bánh xe: [Cần điền thông tin]; Vết bánh xe: [Cần điền thông tin] (mm) (Wheel formula; Wheel tread)")
            many("Kích thước lòng/bao thùng xe/bao ngoài xỉ téc: (mm) (inside/outside dimensions of cargo deck/omtside dimensions o tank)", "Kích thước lòng/bao thùng xe/bao ngoài xi téc: [Cần điền thông tin] (mm) (Inside/outside dimensions of cargo deck/outside dimensions of tank)")
            many("Khối lượng hàng CC theo TK/CP LN: [Cần điền thông tin] / [Cần điền thông tin] (kg) (Desigh/liuhorized cargo pay mass)", "Khối lượng hàng chuyên chở theo TK/CP LN: [Cần điền thông tin] / [Cần điền thông tin] (kg) (Design/Authorized cargo payload mass)")
            many("Khối lượng kéo theo TK/CP LN: —. (kg) (Design/Authori=ed towed mass)", "Khối lượng kéo theo TK/CP LN: [Cần điền thông tin] (kg) (Design/Authorized towed mass)")
            many("Khối lượng toàn bộ theo TK/CP LN: ” (kg)", "Khối lượng toàn bộ theo TK/CP LN: [Cần điền thông tin] (kg)")
            many("Loại động cơ đốt trong (Engre npe): á ))20HIDP", "Loại động cơ đốt trong (Engine type): [Cần điền thông tin]")
            many("Công suất lớn nhát/tốc độ quay (Max.owfpur/rpm):.", "Công suất lớn nhất/tốc độ quay (Max. output/rpm): [Cần điền thông tin]")
            many("Loại nhiên liệu (Fe): [Cần điền thông tin] 4 MÌM", "Loại nhiên liệu (Fuel): [Cần điền thông tin]")
            many("T,oại động cơ điện", "Loại động cơ điện")
            many("Ghi chú (Notes); (1", "Ghi chú (Notes): (1)")
            body = body.replace("“Có lắp thiết bị", "Có lắp thiết bị")
            # Residual OCR words that are unambiguous from the adjacent
            # certificate image.  Keep the visual form fields, but remove
            # border fragments and restore the labels/units.
            many("Sứ dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường", "Sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường: [ ]")
            many("THÔNG SÓ KỸ THUẬT", "THÔNG SỐ KỸ THUẬT")
            many("Kích thước bao (Overall dimension): (mm)", "Kích thước bao (Overall dimension): [Cần điền thông tin] (mm)")
            many("Khoảng cách trục (Wheel base): ạ (mm)", "Khoảng cách trục (Wheel base): [Cần điền thông tin] (mm)")
            many("SỐ người cho phép chở: chỗ ngồi", "Số người cho phép chở: [Cần điền thông tin] chỗ ngồi; [Cần điền thông tin] chỗ đứng; [Cần điền thông tin] chỗ nằm")
            many("(Engine đìqplacemem)", "(Engine displacement)")
            many("Số lượng, ký hiệu động cơ điện\nchỗ đứng:[Cần điền thông tin] chỗ nằm:.", "Số lượng, ký hiệu động cơ điện: [Cần điền thông tin]")
            many("standing [Cần điền thông tin] , lying [Cần điền thông tin] )\n(em)\n(kW/pm)\n(Nưmber o molors, motor model)", "(Number of motors, motor model)")
            many("Điện áp/ Tổng công suất của động cơ diện\n(0oliage/ Tolal rafed power 0 molor)", "Điện áp/Tổng công suất của động cơ điện: [Cần điền thông tin] (V/kW)\n(Voltage/Total rated power of motor)")
            many("Loại ắc quy/điện áp-dung lượng\n(ñipe o batteryAollage-capaeiIy)", "Loại ắc quy/điện áp-dung lượng: [Cần điền thông tin] (V-kWh)\n(Type of battery/voltage-capacity)")
            regex(r"^No:\s*$", "No: (số seri)")
            # Final source-confirmed repairs for the image-only certificate.
            # Keep these exact/idempotent so rerunning the cleaner cannot
            # duplicate fields or alter already corrected text.
            many("F MOTOR VEHICLE FOR COMPLIANCE WITH TECHNICAL SAFETY.", "OF MOTOR VEHICLE FOR COMPLIANCE WITH TECHNICAL SAFETY.")
            many("OOOF MOTOR VEHICLE FOR COMPLIANCE WITH TECHNICAL SAFETY.", "OF MOTOR VEHICLE FOR COMPLIANCE WITH TECHNICAL SAFETY.")
            many(".AND ENVIRONMENTAL PROTECTION REQUIREMENTS", "AND ENVIRONMENTAL PROTECTION REQUIREMENTS")
            many('"Nhân hiệu, tên thương mại', "Nhãn hiệu, tên thương mại: [Cần điền thông tin]")
            many("(rademark, Comumereial name)", "(Trademark, Commercial name)")
            body = "\n".join(line for line in body.splitlines() if line.strip() != "Một phần (Partially) [ ] Toàn phần (Fully) [ ]")
            many("(Design/Authori=ed tolal mass)", "(Design/Authorized total mass)")
            many("Số lượng lốp/cỡ lốp/trục (The mưmber o fires /tire size / axle)", "Số lượng lốp/cỡ lốp/trục (The number of tires/tire size/axle)")
            many("ngày [Cần điền thông tin] tháng [Cần điền thông tin] (lssued on: Day/Month/Tear)", "ngày [Cần điền thông tin] tháng [Cần điền thông tin] (Issued on: Day/Month/Year)")
            many("Số phiếu kiểm định (INSPECTION CENTER) (lnspection report No)", "Số phiếu kiểm định (Inspection report No): [Cần điền thông tin]")
        elif page == 85:
            body = body.replace("2. Tem kiểm định\nChú thích", "2. Tem kiểm định\n[Hình minh họa tem kiểm định]\n\nChú thích")

    if doc_id == "ND-165-2024" and page != 76:
        # Scanned source pages occasionally expose the printed page number as
        # a bare line immediately after the page marker. Remove it only when
        # it is the first non-empty line and exactly matches the source page;
        # numbered legal clauses (``1.``, ``2.``...) remain untouched.
        lines = body.splitlines()
        first = next((index for index, line in enumerate(lines) if line.strip()), None)
        if first is not None and lines[first].strip() == str(page):
            original = lines[first].strip()
            del lines[first]
            body = "\n".join(lines).lstrip()
            ledger.append({
                "page": page,
                "original": original,
                "suggestion": "",
                "accepted": True,
                "reason": "source_page_number_noise_removed",
            })
    return body


def main() -> int:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    (OUT_ROOT / "source_pdfs").mkdir(parents=True, exist_ok=True)
    (OUT_ROOT / "ledgers").mkdir(parents=True, exist_ok=True)
    summaries: list[dict[str, Any]] = []
    for doc_id, candidate_path in CANDIDATES.items():
        original = candidate_path.read_text(encoding="utf-8")
        frontmatter, pages = split_document(original)
        reviews = load_jsonl(REVIEW_FILES[doc_id])
        spot = load_jsonl(SPOT_FILES[doc_id])
        # Spot-check rows supersede the older row for the same page when both
        # exist; other pages continue to use the already completed 9Router run.
        by_page: dict[int, list[dict[str, Any]]] = {}
        for row in reviews + spot:
            by_page.setdefault(int(row["page"]), []).extend(row.get("issues") or [])
        cleaned_body, strict_ledger = apply_cleanup(original, reviews)
        _, cleaned_pages = split_document(cleaned_body)
        ledger = list(strict_ledger)
        appendix = APPENDIX_RANGES.get(doc_id)
        for page, (method, body) in list(cleaned_pages.items()):
            if appendix and appendix[0] <= page <= appendix[1]:
                native = native_appendix_body(doc_id, page)
                if native is not None:
                    body = native
                    method = f"{method}+native_text_layer"
                    ledger.append({
                        "page": page,
                        "original": "OCR appendix page body",
                        "suggestion": "source PDF native text layer",
                        "accepted": True,
                        "reason": "native_text_layer_preferred_for_searchable_appendix",
                    })
                # Apply exact source-confirmed repairs once before generic
                # separator normalization; that preserves the original OCR
                # context for page-scoped fixes, then the post-pass below
                # catches any fragments changed by normalization.
                body = page_specific_fixes(doc_id, page, body, ledger)
                body = apply_relaxed_appendix_review(body, by_page.get(page, []), page, ledger)
                body = normalize_form_body(body)
            else:
                body = apply_confident_legal_review(body, by_page.get(page, []), page, ledger)
            body = page_specific_fixes(doc_id, page, body, ledger)
            if appendix and appendix[0] <= page <= appendix[1]:
                body = clean_appendix_noise(body, page, ledger)
                # A final page-scoped pass sees the normalized placeholder
                # form and can remove any residual OCR fragment that was
                # transformed by the generic cleaner.
                body = page_specific_fixes(doc_id, page, body, ledger)
            cleaned_pages[page] = (method, body)
        output = build_frontmatter(frontmatter, doc_id, SOURCE_PDFS[doc_id], cleaned_pages)
        for page, (method, body) in cleaned_pages.items():
            output += f"<!-- tc_page: {page} method: {method} -->\n{body.strip()}\n\n"
        out_path = OUT_ROOT / f"{doc_id}.clean.md"
        out_path.write_text(output.rstrip() + "\n", encoding="utf-8")
        ledger_path = OUT_ROOT / "ledgers" / f"{doc_id}.jsonl"
        ledger_path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in ledger), encoding="utf-8")
        shutil.copy2(SOURCE_PDFS[doc_id], OUT_ROOT / "source_pdfs" / SOURCE_PDFS[doc_id].name)
        text = out_path.read_text(encoding="utf-8")
        residual = {
            "pipe_chars": text.count("|"),
            "section_glyphs": text.count("§"),
            "publisher_header_mentions": text.count("CÔNG BÁO/Số"),
            "empty_page_markers": text.count("tc_page_empty"),
            "placeholder_count": text.count("[Cần điền thông tin]"),
        }
        summaries.append({
            "doc_id": doc_id,
            "pages": len(cleaned_pages),
            "appendix_range": appendix,
            "existing_review_rows": len(reviews),
            "spotcheck_rows": len(spot),
            "strict_accepted": sum(bool(row.get("accepted")) for row in strict_ledger),
            "relaxed_or_manual_accepted": sum(bool(row.get("accepted")) for row in ledger if row not in strict_ledger),
            "output": str(out_path.relative_to(ROOT)).replace("\\", "/"),
            "residual": residual,
        })
    (OUT_ROOT / "cleaning_summary.json").write_text(json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# Gemini/9Router OCR cleanup — 2026-09-08",
        "",
        "Isolated outputs built from the selected OCR candidates. Original candidates and PDFs are unchanged.",
        "Existing page reviews were reused; 25 pages were freshly spot-checked through local 9Router with `ag/gemini-3.1-pro-low` (24 mapped spot-check rows plus the TT-65 p.1 pilot).",
        "Fresh spot-check usage recorded by 9Router: 219,394 prompt tokens, 22,289 completion tokens (119,085 reasoning tokens); no page requests were rejected.",
        "The six remaining documents use their completed cached Gemini reviews plus page-scoped/source-image fixes; no source candidate or original PDF was modified.",
        "",
        "## Outputs",
        "",
        "- `*.clean.md`: one reviewable file per selected document.",
        "- `ledgers/*.jsonl`: accepted/rejected page-scoped corrections.",
        "- `source_pdfs/`: copied source PDFs for manual comparison.",
        "",
        "Appendix pages are explicitly marked as non-normative forms/templates. Markdown table pipes are flattened to prose separators, and consecutive layout-only blank markers are collapsed to one `[Cần điền thông tin]` per logical run.",
        "",
        "## Per-document result",
        "",
        "| Document | Pages | Appendix | Fresh spot-check | Remaining § / pipes |",
        "| --- | ---: | --- | ---: | ---: |",
    ]
    for row in summaries:
        app = f"{row['appendix_range'][0]}-{row['appendix_range'][1]}" if row["appendix_range"] else "—"
        residual = row["residual"]
        lines.append(f"| `{row['doc_id']}` | {row['pages']} | {app} | {row['spotcheck_rows']} | §={residual['section_glyphs']}, `|`={residual['pipe_chars']} |")
    lines.extend([
        "",
        "## Required manual review",
        "",
        "- Verify form field order and checkbox meaning in appendices before indexing them as a separate form collection.",
        "- ND-241 p.1 statutory references were corrected against the rendered source page; keep this page in the legal review queue.",
        "- ND-241 p.41 provincial-code table was reconstructed row-by-row from the rendered source because the OCR layout was unusable; visually spot-check this page once.",
        "- TT-47 p.43–45 inspection-cycle table was rebuilt as one logical span with explicit TT, vehicle-type, initial-cycle, periodic-cycle, merged motorcycle-cycle column, and footnote (4); compare the span once with the PDF.",
        "- TT-47 p.37, p.50, p.52–55, p.63–65, p.75–76 and p.80 now use explicit row/column semantic blocks; p.43–45 and p.52–53 remain single logical spans for review.",
        "- TT-47 `---` markers are preserved as ‘không áp dụng’, while blank cells remain ‘trống trong bản gốc’; compare technical/form tables with the source PDF before promotion.",
        "- Full table review bundle: `docs/03-corpus-data/table-review-bundle-2026-09-09.md` (A2 lists every normalized row as column=value).",
        "- TT-51 p.4 is a source-image-confirmed plate-code table reconstructed as labelled rows. The PDF itself repeats STT 16 for Khánh Hòa and Lai Châu; verify this source anomaly manually.",
        "- Law Đường bộ p.67 contains two statutory amendment tables converted to labelled prose rows; compare the fee/authority mapping with the PDF once.",
        "- ND-238 p.11–12 had page-number/glyph noise and legal OCR splits; the clean output applies image-backed corrections, but retain these pages in the final legal review queue.",
        "- ND-165 high-risk pages received page-scoped, image-backed cleanup (p.1, 3, 4, 6, 9, 11–12, 19, 21–25, 30–32, 35–38, 41–42, 45–49, 53, 55, 57, 60–62, 65, 67, 70, 72–75); spot-check these pages against the PDF before final indexing.",
        "- ND-165 p.76 is retained as an explicit, verified empty source page and must not be synthesized during chunking.",
    ])
    (OUT_ROOT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"documents": len(summaries), "out": str(OUT_ROOT.resolve()), "spotcheck_pages": sum(r["spotcheck_rows"] for r in summaries)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
