"""Repair one confirmed table extraction failure for manual approval.

The source candidate is never overwritten.  This trial replaces the malformed
table on tc_page 19 with the linear text verified against the source PDF.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


DEFAULT_SOURCE = Path(
    "data/laws/preprocessed/_runs/ocr_v2/easy-native-tt13-p1-20260906/"
    "candidate_gemini_cleanup_v3/TT-13-2025-BCA-P1/TT-13-2025-BCA__phan1.md"
)
DEFAULT_OUTPUT = Path(
    "data/laws/preprocessed/_runs/ocr_v2/table_cleanup_trial_20260907/"
    "candidate_clean_v1/TT-13-2025-BCA-P1/TT-13-2025-BCA__phan1.md"
)
DEFAULT_NOTE = Path("docs/03-corpus-data/table-trial-tt13-p1-page19-2026-09-07.md")


OLD_BLOCK = """|  | 1. Sửa đổi, bổ sung điểm b khoản 1 Điều 18 như sau: — “ | 1. Sửa đổi, bổ sung điểm b khoản 1 Điều 18 như sau: — b) | 1. Sửa đổi, bổ sung điểm b khoản 1 Điều 18 như sau: — Gửi thông báo yêu cầu chủ phương tiện, tổ chức, cá nhân có liên quan đến |
| --- | --- | --- | --- |
| vi phạm hành chính đến trụ sở cơ quan Công an nơi phát hiện vi phạm hành chính | “ | b) | Gửi thông báo yêu cầu chủ phương tiện, tổ chức, cá nhân có liên quan đến |
> Diễn giải: vi phạm hành chính đến trụ sở cơ quan Công an nơi phát hiện vi phạm hành chính: 1. Sửa đổi, bổ sung điểm b khoản 1 Điều 18 như sau: — “=“; 1. Sửa đổi, bổ sung điểm b khoản 1 Điều 18 như sau: — b)=b); 1. Sửa đổi, bổ sung điểm b khoản 1 Điều 18 như sau: — Gửi thông báo yêu cầu chủ phương tiện, tổ chức, cá nhân có liên quan đến=Gửi thông báo yêu cầu chủ phương tiện, tổ chức, cá nhân có liên quan đến.
hoặc đến trụ sở các đội, trạm Cảnh sát giao thông thuộc Phòng Cảnh sát giao thông nơi cư trú, đóng trụ sở để giải quyết vụ việc vi phạm hành chính nếu việc đi lại gặp khó khăn và không có điều kiện trực tiếp đến trụ sở cơ quan Công an nơi phát hiện vi phạm hành chính theo quy định tại khoản 2 Điều 15 Nghị định số 135/2021/NĐ-CP.
"""

NEW_BLOCK = """1. Sửa đổi, bổ sung điểm b khoản 1 Điều 18 như sau:
“b) Gửi thông báo yêu cầu chủ phương tiện, tổ chức, cá nhân có liên quan đến vi phạm hành chính đến trụ sở cơ quan Công an nơi phát hiện vi phạm hành chính hoặc đến trụ sở các đội, trạm Cảnh sát giao thông thuộc Phòng Cảnh sát giao thông nơi cư trú, đóng trụ sở để giải quyết vụ việc vi phạm hành chính nếu việc đi lại gặp khó khăn và không có điều kiện trực tiếp đến trụ sở cơ quan Công an nơi phát hiện vi phạm hành chính theo quy định tại khoản 2 Điều 15 Nghị định số 135/2021/NĐ-CP.
Việc gửi thông báo vi phạm được thực hiện bằng văn bản giấy hoặc bằng phương thức điện tử (khi đáp ứng điều kiện về cơ sở hạ tầng, kỹ thuật, thông tin).”.
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--note", type=Path, default=DEFAULT_NOTE)
    args = parser.parse_args()

    source = args.source.read_text(encoding="utf-8")
    occurrences = source.count(OLD_BLOCK)
    if occurrences != 1:
        raise SystemExit(f"expected exactly one malformed table block, found {occurrences}")
    cleaned = source.replace(OLD_BLOCK, NEW_BLOCK, 1)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(cleaned, encoding="utf-8", newline="\n")

    note = f"""# Trial table cleanup — TT-13-2025-BCA-P1 page 19

Status: **chờ owner kiểm tra**, chưa thay candidate chính.

## Nguồn và output

- PDF gốc: `data/laws/raw/amendments/TT-13-2025-BCA__phan1.pdf`, trang PDF 19 (in số 20).
- Candidate trước: `{args.source}`.
- Candidate thử: `{args.output}`.

## Phát hiện

Block Markdown cũ bị parser dựng sai thành 4 cột, lặp cùng một câu ở nhiều ô và sinh dòng `Diễn giải`. Đối chiếu ảnh/text PDF cho thấy đây là **đoạn văn tuyến tính**, không phải bảng. Candidate cũ cũng làm mất câu `Việc gửi thông báo vi phạm...`.

## Bản thay thế đã dựng

```text
{NEW_BLOCK.rstrip()}
```

## Checklist owner

- [ ] Câu mở đầu `1. Sửa đổi...` đúng vị trí.
- [ ] Dấu ngoặc kép mở/đóng quanh toàn bộ điểm `b)` đúng PDF.
- [ ] Đủ đoạn `Việc gửi thông báo vi phạm...`.
- [ ] Không còn 4 cột giả hoặc dòng `Diễn giải`.
- [ ] Sau khi duyệt mới áp dụng pattern này cho các bảng tương tự.
"""
    args.note.parent.mkdir(parents=True, exist_ok=True)
    args.note.write_text(note, encoding="utf-8", newline="\n")
    print(json.dumps({
        "source": str(args.source),
        "output": str(args.output),
        "note": str(args.note),
        "replaced_blocks": occurrences,
        "old_chars": len(OLD_BLOCK),
        "new_chars": len(NEW_BLOCK),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
