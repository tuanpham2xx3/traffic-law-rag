---
name: table extraction hardening
overview: Củng cố pipeline trích xuất bảng trong `ingestion/` để xử lý header 2 tầng, gắn caption "Bảng N" vào bảng, loại bảng giả (false-positive), khắc phục cell text bị cắt, và sinh đoạn diễn giải table-to-text phục vụ RAG.
todos:
  - id: create_tables_module
    content: Tạo ingestion/tables.py với is_likely_real_table, flatten_hierarchical_header, table_to_facts
    status: pending
  - id: patch_extract
    content: "Sửa ingestion/extract.py: stricter find_tables settings, validate, attach caption, tích hợp flatten + facts trong table_to_markdown"
    status: pending
  - id: add_unit_tests
    content: Thêm 5 unit test trong tests/test_ingestion_unit.py cho các hàm mới
    status: pending
  - id: run_pytest
    content: Chạy py -3 -m pytest -q, fix nếu có fail
    status: pending
  - id: rerun_pilot
    content: Chạy lại --pilot TT-38-2024-BGTVT, diền diễn 3 vùng (Bảng 1, Bảng 2, Chương III) trước/sau
    status: pending
  - id: review_diff
    content: Trình diff cho user duyệt trước khi không còn thêm sửa đổi
    status: pending
isProject: false
---

# Kế hoạch: củng cố trích xuất bảng cho `ingestion/`

## Bối cảnh & vấn đề đã xác định

Sau khi soi pilot output [data/laws/preprocessed/_pilot/TT-38-2024-BGTVT/TT-38-2024-BGTVT.md](data/laws/preprocessed/_pilot/TT-38-2024-BGTVT/TT-38-2024-BGTVT.md):

- **A.** Header 2 tầng (merged) bị flatten sai: dòng 67 có cột 3 rỗng, dòng 69 lặp lại "Loại xe..." (`Bảng 1, 2`).
- **B.** Caption "Bảng 1/2/3" là plain text rời, không gắn vào table → chunker có thể tách caption khỏi bảng → mất ngữ cảnh quyết định "trong/ngoài khu vực đông dân cư".
- **C.** False-positive: `Chương III HIỆU LỰC THI HÀNH` (dòng 114+) bị `pdfplumber` detect nhầm thành bảng 26 cột, sinh gibberish.
- **D.** Cell text bị cắt giữa từ (dòng 73 có `xi téc)` lẻ ngoặc) — do `pdfplumber.extract_words()` chia sai ranh giới cell.

## Tổng quan luồng dữ liệu (sau khi sửa)

```mermaid
flowchart TD
    PDF[PDF page] --> Detect["find_tables<br/>(strategy: lines)"]
    Detect --> Validate["_validate_table<br/>heuristics"]
    Validate -->|reject| Outside["coi như text<br/>(words_outside_tables<br/>vẫn extract nội dung)"]
    Validate -->|accept| Flatten["_flatten_hierarchical_header"]
    Flatten --> ToMd["table_to_markdown"]
    ToMd --> Caption["_attach_caption<br/>(ghép Bảng N + table)"]
    Caption --> Facts["_table_to_facts<br/>(diễn giải)"]
    Facts --> Out[Markdown chunk]
    Outside --> Out
```

## Phạm vi thay đổi

### File mới: `ingestion/tables.py`

Tách logic bảng ra module riêng để [extract.py](ingestion/extract.py) gọn và dễ test. Cung cấp các hàm thuần (không phụ thuộc `pdfplumber`):

- `is_likely_real_table(rows: list[list[Any]]) -> tuple[bool, str]`
  - Return `(False, reason)` nếu:
    - `> 6` cột AND tỉ lệ cell rỗng `> 0.4`
    - Tỉ lệ cell có `<= 2` ký tự `> 0.5` (trừ header)
    - Có cell bắt đầu bằng chữ thường đứng giữa, không phải Roman/digit/punct (gợi ý là fragment giữa từ)
    - Tổng số dòng `>= 3` mà `>= 50%` cell chứa khoảng trắng giữa hai ký tự đơn lẻ
  - Reason string ghi vào `warnings` để debug.

- `flatten_hierarchical_header(rows) -> tuple[list[list[str]], int]`
  - Nếu `rows[0]` có cell `None`/empty mà `rows[1]` có giá trị tại đúng cột đó → coi `rows[0..1]` là header 2 tầng.
  - Build header gộp dạng `"<top> — <sub>"` (ưu tiên forward-fill `top` từ trái sang để xử lý merged cell ngang).
  - Trả về `([merged_header] + rows[2:], n_header_rows_consumed)`.

- `table_to_facts(caption: str | None, header: list[str], data_rows: list[list[str]], max_rows: int = 20) -> str`
  - Sinh đoạn `> Diễn giải <caption>: ...` chỉ khi `data_rows` có `<= max_rows` (tránh bảng quá dài).
  - Format cho mỗi data row: `"<row[0]>: <header[1]>=<row[1]>; <header[2]>=<row[2]>; ..."`.
  - Encode bằng dấu chấm phẩy + chấm cuối.

### Sửa `ingestion/extract.py`

- **Stricter `find_tables` settings** trong `_table_y_and_md()`:

```python
table_settings = {
    "vertical_strategy": "lines",
    "horizontal_strategy": "lines",
    "intersection_tolerance": 5,
    "snap_tolerance": 3,
}
for t in (page.find_tables(table_settings=table_settings) or []):
    ...
```

Lý do: PDF luật/thông tư VN luôn có ruling lines cho bảng thật → chiến lược `"lines"` loại được Chương III. Nếu thấy mất bảng nào ở pilot, sẽ relax thành `{"vertical_strategy": "lines", "horizontal_strategy": "text"}`.

- **Validate trước khi render**: gọi `is_likely_real_table(data)`. Nếu reject → bỏ qua, không thêm vào `out`, đồng thời append warning vào danh sách warning của page.

- **Gắn caption**: trong `extract_page_markdown()`, sau khi `events.sort(...)`:
  - Quét tuần tự: nếu có `("text", line)` khớp regex `r"^(Bảng|Phụ\s*lục|Hình|Biểu)\s+\d+"` đứng **ngay trước** một `("table", md)` (tức là event kế tiếp) → gộp: bỏ event text đó, prepend `f"**{line}**\n"` vào `md` của event table. Caption đi cùng table trong cùng một chunk Markdown.

- **Gọi `flatten_hierarchical_header` trong `table_to_markdown`** trước khi build markdown:

```31:51:c:\PROJECT\GP\ingestion\extract.py
def table_to_markdown(rows: list[list[Any]]) -> str:
    if not rows:
        return ""
    rows = _forward_fill_rows(rows)
    header = rows[0]
    lines = [
        "| " + " | ".join(escape_md_cell(c) for c in header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    for r in rows[1:]:
        lines.append("| " + " | ".join(escape_md_cell(c) for c in r) + " |")
    return "\n".join(lines)
```

→ sửa thành:

```python
def table_to_markdown(rows, caption: str | None = None) -> str:
    if not rows:
        return ""
    rows = _forward_fill_rows(rows)
    rows, _ = flatten_hierarchical_header(rows)
    header = rows[0]
    data = rows[1:]
    md_lines = []
    if caption:
        md_lines.append(f"**{caption}**")
    md_lines += [
        "| " + " | ".join(escape_md_cell(c) for c in header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    for r in data:
        md_lines.append("| " + " | ".join(escape_md_cell(c) for c in r) + " |")
    facts = table_to_facts(caption, [str(c) for c in header], [[str(c) for c in r] for r in data])
    return "\n".join(md_lines) + (("\n\n" + facts) if facts else "")
```

- **Cell fragment guard (vấn đề D)**: trong `is_likely_real_table`, đếm số cell có dấu `)` không có `(` tương ứng hoặc bắt đầu bằng chữ thường không phải tiếng Việt từ đầu — nếu nhiều → ghi warning `"table_cell_fragments"` (không reject hẳn vì có thể là bảng thật, chỉ cảnh báo để theo dõi).

### Sửa `tests/test_ingestion_unit.py`

Thêm 5 test cho hàm thuần (không cần PDF):

- `test_flatten_hierarchical_header_merges_two_rows()`
  - Input: `[["Loại xe", "Tốc độ (km/h)", None], [None, "Đường đôi", "Đường hai chiều"], ["Xe buýt", "70", "60"]]`
  - Assert: header có 3 cell, cell 1 chứa "Tốc độ (km/h)" và "Đường đôi"; data row đầu là `["Xe buýt", "70", "60"]`.

- `test_flatten_hierarchical_header_no_op_when_flat()`
  - Input: `[["A", "B"], ["1", "2"]]` → header và rows không đổi.

- `test_is_likely_real_table_rejects_paragraph_mistake()`
  - Input: row 26 cột với `>= 50%` empty cell, simulate Chương III gibberish.
  - Assert: trả `(False, reason)`.

- `test_is_likely_real_table_accepts_normal()`
  - Input: Bảng 3 (tốc độ vs khoảng cách an toàn) → trả `(True, "")`.

- `test_table_to_markdown_with_caption_and_facts()`
  - Input rows + caption `"Bảng 2"` → output chứa `**Bảng 2**`, header gộp, và dòng `> Diễn giải Bảng 2:` với các vế `"Xe buýt: ... =70; ... =60"`.

### Không thay đổi

- [ingestion/clean.py](ingestion/clean.py), [ingestion/bbox.py](ingestion/bbox.py), [ingestion/cli.py](ingestion/cli.py), [ingestion/frontmatter.py](ingestion/frontmatter.py): giữ nguyên (logic của chúng độc lập với cách render bảng).
- API public của `table_to_markdown(rows)` giữ tương thích ngược (caption là optional kwarg, default `None`).

## Kết quả mong đợi (Bảng 2 sau khi sửa)

```markdown
**Bảng 2**
| Loại xe cơ giới đường bộ | Tốc độ khai thác tối đa (km/h) — Đường đôi; đường một chiều có từ hai làn xe cơ giới trở lên | Tốc độ khai thác tối đa (km/h) — Đường hai chiều; đường một chiều có một làn xe cơ giới |
| --- | --- | --- |
| Xe ô tô chở người đến 28 chỗ ... | 90 | 80 |
| Xe ô tô chở người trên 28 chỗ ... | 80 | 70 |
| Xe buýt; ô tô đầu kéo ... | 70 | 60 |
| Ô tô kéo rơ moóc; ... | 60 | 50 |

> Diễn giải Bảng 2: Xe ô tô chở người đến 28 chỗ ...: Tốc độ khai thác tối đa (km/h) — Đường đôi=90; Tốc độ khai thác tối đa (km/h) — Đường hai chiều=80. Xe buýt ...: Tốc độ khai thác tối đa (km/h) — Đường đôi=70; Tốc độ khai thác tối đa (km/h) — Đường hai chiều=60. ...
```

Và Chương III: bảng giả biến mất, text gốc được phục hồi từ `_words_outside_tables` (đã có sẵn trong code).

## Kiểm thử

- `py -3 -m pytest -q` → tất cả test cũ + 5 test mới pass.
- `py -3 -m ingestion --pilot --only TT-38-2024-BGTVT --manifest data/laws/corpus_v1_manifest.yaml` → ghi đè pilot output.
- Diff thủ công 3 vùng: Bảng 1, Bảng 2, Chương III. Mình sẽ in side-by-side diff trước/sau cho bạn duyệt.

## Rủi ro & dự phòng

- **Stricter `find_tables` có thể miss bảng không có ruling lines** trong các PDF khác → fallback: thử lần đầu với `"lines"`, nếu page không có table nào và `extract_words` trên page đó có pattern căn cột nghi ngờ, thử lại với strategy default. (Phase 2 — chỉ thêm nếu pilot khác bị mất bảng.)
- **`table_to_facts` có thể quá dài** nếu cột 1 chứa nguyên đoạn văn dài (như "Xe ô tô chở người đến 28 chỗ không kể chỗ của người lái xe..."). Truncate cột 1 còn 80 ký tự + `...` trong facts để không bloat chunk.
- **Header gộp dài (`top — sub`)** làm bảng nhìn xấu trong preview Markdown. Đây là trade-off có chủ ý: ưu tiên embedding RAG hơn human-readable. Có thể thêm flag CLI `--no-flatten-header` về sau nếu cần bản "đẹp mắt".
