"""Apply a stricter second-pass subset of cached Gemini OCR findings."""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from traffic_corpus.ingestion.ocr_corrections import _touches_protected_field


PAGE_MARKER = re.compile(r"(<!--\s*tc_page:\s*\d+\s+method:\s*[^>]+-->)")
PAGE_NUMBER = re.compile(r"tc_page:\s*(\d+)")
GEMINI_CONFIRMED_GLYPH_MAP = str.maketrans(
    {
        "\uf06f": "□",
        "\uf0a0": "□",
        "\uf0a3": "□",
        "\uf0a8": "□",
    }
)

# Residuals from the final image-review queue.  Keep these page-scoped and exact:
# they are layout fragments, so a broad replacement could corrupt legal prose.
PAGE_SCOPED_IMAGE_FIXES: dict[int, tuple[tuple[str, str], ...]] = {
    1: (
        # TT-79 signature/stamp furniture is not legal content. Keep the
        # replacements exact and page-scoped.
        ("CHINHPHU.VNThời gian ký: 10.12.2024 08:57:14 +07:00\n", ""),
        ("ngày 15 tháng l] năm 2024", "ngày 15 tháng 11 năm 2024"),
        ("CHINHPHU.VNThời gian ký: 21.11.2024 Ì6:47:18 +07:00\n", ""),
        ("65/2024/TT-BCA ngày 12 tháng l1 năm 2024", "65/2024/TT-BCA ngày 12 tháng 11 năm 2024"),
        ("I. Nội dung kiểm tra bao gồm", "1. Nội dung kiểm tra bao gồm"),
        ("khoản § Điều 7", "khoản 8 Điều 7"),
    ),
    2: (
        ("các loại xe quy định tại khoản I Điều này", "các loại xe quy định tại khoản 1 Điều này"),
        ("khoản § Điều 37", "khoản 5 Điều 37"),
        ("khoản §\nĐiều 37", "khoản 5\nĐiều 37"),
        ("BCA ngày 15 tháng II năm 2024", "BCA ngày 15 tháng 11 năm 2024"),
        ("79/2024/T1-", "79/2024/TT-"),
        ("BCA ngày 15 tháng l1 năm 2024", "BCA ngày 15 tháng 11 năm 2024"),
        ("79/2024/TT1-BCA", "79/2024/TT-BCA"),
        ("ngày I5 tháng II", "ngày 15 tháng 11"),
    ),
    3: (("§. Tổ chức, cá nhân", "8. Tổ chức, cá nhân"),),
    27: (
        ("Điều § Thông tư này.", "Điều 8 Thông tư này."),
        ("§. Xe ô tô chuyên dùng thuê", "8. Xe ô tô chuyên dùng thuê"),
    ),
    4: (
        ("kẠ Người dự kiểm tra là người nước ngoài", "7. Người dự kiểm tra là người nước ngoài"),
        ("§. Người dự kiểm tra là người dân tộc thiểu số", "8. Người dự kiểm tra là người dân tộc thiểu số"),
        ("giấy phép lái xe mô tô hạng AI", "giấy phép lái xe mô tô hạng A1"),
    ),
    7: (("§", "5"),),
    8: (
        ("khoản §;", "khoản 5;"),
        ("I1. 08  [Cần điền thông tin] (1+1", "Tên tôi là: ............................................................................................"),
        ("i6 1n -ad[Cần điền thông tin]", "Sinh ngày: ............................................................................................"),
    ),
    12: (
        ("khoản §", "khoản 5"),
        ("điểm Ï", "điểm l"),
        ("Điều §", "Điều 8"),
    ),
    37: (("- §5.6 mm › CỘNG HÒA", "- 85.6 mm\nCỘNG HÒA"),),
    42: (("§5.6 mm", "85.6 mm"),),
    45: (
        (
            "(3) Ở Bộ ghỉ Cục CSGT; ở Tỉnh, Tp trực thuộc Trung ương ghỉ Phòng C§GT:",
            "(2) Ở Bộ ghi Cục CSGT; ở Tỉnh, Tp trực thuộc Trung ương ghi Phòng CSGT;",
        ),
    ),
    # ND-241 residual clause markers confirmed against the rendered page image.
    # Keep these exact and page-scoped because the same glyph can represent a
    # form/table symbol elsewhere in the corpus.
    11: (("khoản 4 Điều § Luật Đường bộ", "khoản 4 Điều 8 Luật Đường bộ"),),
    21: (("\"§. Ủy ban nhân dân cấp tỉnh", "\"8. Ủy ban nhân dân cấp tỉnh"),),
    64: (("Đối với....(§):", "Đối với....(8):"),),
    76: (("§. Các thông tin về trạm thu phí đường bộ.", "8. Các thông tin về trạm thu phí đường bộ."),),
    51: (("l§ Góc lệch trên, dưới đèn pha phải (%)", "15 Góc lệch trên, dưới đèn pha phải (%)"),),
    63: (("®\n§ Động học lái", "□\n□ Động học lái"),),
    72: (
        (
            "$0 47/2024/TT-BGTVT **ngày 15 tháng 11 năm 2024** của Bộ trưởng Bộ Giao thông vận tải)",
            "(Ban hành kèm theo Thông tư số 47/2024/TT-BGTVT ngày 15 tháng 11 năm 2024 của Bộ trưởng Bộ Giao thông vận tải)",
        ),
    ),
    84: (
        (
            "VỊ trí in ảnh tổng thê xe cơ giới khi vào kiểm định (kích thước.\n"
            "80 mm x 60 mm); đối với xe miễn kiêm định lần đầu ghỉ rõ:\n"
            "“Xe thuộc đổi tượng miễn kiêm định lần đầu  \n"
            "!\nỊ\n\nj\nỊ\nỊ\nỊ\n' (Image Pasition oƒ Iehiele) ì à\nỊ",
            "Vị trí in ảnh tổng thể xe cơ giới khi vào kiểm định (kích thước 80 mm x 60 mm); "
            "đối với xe miễn kiểm định lần đầu ghi rõ: “Xe thuộc đối tượng miễn kiểm định lần đầu” "
            "(Image Position of Vehicle)",
        ),
    ),
    82: (
        (
            "v\nH\n$Z0Z-£-SI Á§2N/9/ÿ + €¿ 0S/OVđ ĐNỌ2\nc8",
            "CÔNG BÁO/Số 475 + 476/Ngày 15-3-2025\n83",
        ),
    ),
    90: (
        (
            "v\n$Z0Z-£-SI Á§2N/9/ÿ + €¿ 0S/OVđ ĐNỌ2",
            "CÔNG BÁO/Số 475 + 476/Ngày 15-3-2025",
        ),
    ),
    93: (("1. Mặt trước §5.6 mm s", "1. Mặt trước 85.6 mm"),),
}


def _location(text: str, issue: dict[str, Any]) -> tuple[int, int] | None:
    original = str(issue.get("original") or "")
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


def _safe_second_pass(issue: dict[str, Any]) -> tuple[bool, str]:
    original = str(issue.get("original") or "")
    suggestion = str(issue.get("suggestion") or "")
    if not original or original == suggestion:
        return False, "empty_or_noop"
    if float(issue.get("confidence") or 0) < 0.99:
        return False, "confidence_below_099"
    if str(issue.get("source_support") or "") != "page_image":
        return False, "not_verified_from_page_image"
    if re.findall(r"\d+", original) != re.findall(r"\d+", suggestion):
        return False, "numeric_sequence_changed"
    if _touches_protected_field(original, suggestion):
        return False, "protected_legal_field_changed"
    private_use = any(unicodedata.category(char) == "Co" for char in original)
    if not suggestion:
        garbage = str(issue.get("type") or "") in {"garbage_token", "layout_loss"}
        return (private_use or garbage), "verified_garbage_deletion"
    return True, "high_confidence_page_image_non_numeric_patch"


def apply_cleanup(candidate: str, reviews: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    by_page = {int(row["page"]): list(row.get("issues") or []) for row in reviews}
    parts = PAGE_MARKER.split(candidate)
    ledger: list[dict[str, Any]] = []
    for index in range(1, len(parts), 2):
        match = PAGE_NUMBER.search(parts[index])
        if match is None:
            continue
        page = int(match.group(1))
        body_index = index + 1
        body = parts[body_index]
        patches: list[tuple[int, int, str, int]] = []
        for issue_index, issue in enumerate(by_page.get(page, [])):
            accepted, reason = _safe_second_pass(issue)
            location = _location(body, issue) if accepted else None
            row = {
                "page": page,
                "issue_index": issue_index,
                "original": issue.get("original"),
                "suggestion": issue.get("suggestion"),
                "accepted": bool(accepted and location),
                "reason": reason if location else ("not_uniquely_located" if accepted else reason),
            }
            ledger.append(row)
            if row["accepted"] and location:
                patches.append((location[0], location[1], str(issue.get("suggestion") or ""), len(ledger) - 1))
        occupied: list[tuple[int, int]] = []
        for start, end, suggestion, ledger_index in sorted(patches, reverse=True):
            if any(start < other_end and end > other_start for other_start, other_end in occupied):
                ledger[ledger_index]["accepted"] = False
                ledger[ledger_index]["reason"] = "overlapping_patch"
                continue
            body = body[:start] + suggestion + body[end:]
            occupied.append((start, end))
        for original, suggestion in PAGE_SCOPED_IMAGE_FIXES.get(page, ()):
            count = body.count(original)
            if count == 1:
                body = body.replace(original, suggestion, 1)
            ledger.append(
                {
                    "page": page,
                    "issue_index": None,
                    "original": original,
                    "suggestion": suggestion,
                    "accepted": count == 1,
                    "occurrences": count,
                    "reason": "page_scoped_image_verified_residual" if count == 1 else "page_scoped_residual_not_unique",
                }
            )
        parts[body_index] = body
    output = "".join(parts)
    normalized = output.translate(GEMINI_CONFIRMED_GLYPH_MAP)
    for original, suggestion in {
        "\uf06f": "□",
        "\uf0a0": "□",
        "\uf0a3": "□",
        "\uf0a8": "□",
    }.items():
        count = output.count(original)
        if count:
            ledger.append(
                {
                    "page": None,
                    "issue_index": None,
                    "original": original,
                    "suggestion": suggestion,
                    "accepted": True,
                    "occurrences": count,
                    "reason": "gemini_confirmed_checkbox_glyph_normalization",
                }
            )
    for original, suggestion in {
        "§.1": "8.1",
        "§.2": "8.2",
        "§.3": "8.3",
        "¬": " ",
        "¡": " ",
        '"`': " ",
    }.items():
        count = normalized.count(original)
        if count:
            normalized = normalized.replace(original, suggestion)
            ledger.append(
                {
                    "page": None,
                    "issue_index": None,
                    "original": original,
                    "suggestion": suggestion,
                    "accepted": True,
                    "occurrences": count,
                    "reason": "gemini_targeted_table_noise_normalization",
                }
            )
    return normalized, ledger


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    args = parser.parse_args()
    reviews = [json.loads(line) for line in args.reviews.read_text(encoding="utf-8").splitlines() if line.strip()]
    output, ledger = apply_cleanup(args.candidate.read_text(encoding="utf-8"), reviews)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.ledger.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(output, encoding="utf-8")
    args.ledger.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in ledger), encoding="utf-8")
    print(json.dumps({"accepted": sum(row["accepted"] for row in ledger), "considered": len(ledger), "out": str(args.out.resolve())}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
