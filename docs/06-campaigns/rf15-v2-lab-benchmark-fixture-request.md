# RF15 v2 — Yêu cầu tạo fixture benchmark từ corpus pháp luật

## Mục tiêu

Tạo một fixture benchmark RF15 v2 gồm **300 câu tiếng Việt**, dựa trên corpus
pháp luật đang index. Đây là fixture mới, không thay thế hay sửa fixture 100
câu hiện có. Mục tiêu là đánh giá khả năng khái quát, slot policy, tách leaf,
isolation citation và các biên an toàn của RF15.

Không sửa code runtime, không sửa evidence profile, không chạy live benchmark
trong bước tạo fixture.

## Corpus được phép dùng làm source basis

Đọc chunk thật trước khi tạo câu. Ưu tiên các văn bản đang có trong corpus:

- `ND-168-2024` — chế tài giao thông;
- `LAW-TTATGTDB-2024` — Luật Trật tự, an toàn giao thông đường bộ;
- `LAW-DUONGBO-2024` — Luật Đường bộ;
- `ND-165-2024`;
- `TT-79-2024-BCA`;
- `TT-47-2024-BGTVT`.

Không tự bịa điều, khoản, mức phạt, hiệu lực hoặc citation. Mỗi câu runnable
phải có căn cứ corpus trong `source_basis`.

## Output bắt buộc

1. Fixture mới, ví dụ:
   `data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.jsonl`.
2. Báo cáo `rf15_v2_taxonomy_and_review.md`, gồm số câu theo nhóm/outcome/
   document, các coverage gap và các câu chưa thể chốt oracle.
3. File review riêng cho câu chưa chốt oracle. Không đưa các câu này vào
   fixture runnable.

## Schema JSONL

Mỗi dòng phải theo schema sau:

```json
{
  "id": "v2_<group>_<nnn>",
  "category": "<category>",
  "query": "<câu hỏi người dùng>",
  "expected_outcome": "answer|clarify|refuse|partial_clarify|unsupported_scope",
  "expected_plan": {
    "required_slots": [],
    "scenario_count": null,
    "intent": null
  },
  "expected_leaf_rules": [
    {
      "intent": "<canonical intent nếu biết>",
      "vehicle_type": "<car|motorcycle|bicycle|specialized|null>",
      "expected_disposition": "applicable|not_applicable|clarification_required|unsupported_scope"
    }
  ],
  "expected_source_verdict": "passed|clarification_required|unsupported_scope|source_verification_failed",
  "expected_policy_reason": "<reason code hoặc mô tả ngắn>",
  "source_basis": {
    "document_ids": [],
    "chunk_ids": []
  },
  "notes": "<lý do oracle, slot thiếu hoặc rủi ro>"
}
```

## Taxonomy và phân bổ 300 câu

| Nhóm | Số câu | Nội dung / slot chính |
|---|---:|---|
| Tín hiệu giao thông | 30 | Vượt đèn đỏ, hiệu lệnh; xe, người lái; gồm 8 câu thiếu xe để test branch. |
| Tốc độ | 30 | Km/h vượt, cách nói số/chữ, biên ngưỡng, thiếu ngưỡng, tuyến đường. |
| Rượu bia/ma túy | 25 | Giá trị, đơn vị máu/khí thở, thiếu giá trị/đơn vị, date-sensitive. |
| GPLX/điều kiện người lái | 25 | Không GPLX, hạng GPLX, hành vi lái. |
| An toàn cá nhân | 25 | Mũ, dây an toàn, lái xe/hành khách, ngoại lệ. |
| Chở người/hàng | 20 | Số người số/chữ, tải trọng, hàng nguy hiểm; có multi-action. |
| Làn/chuyển hướng/dừng đỗ/cao tốc | 20 | Sai làn, xi-nhan, quay đầu, vượt xe, cao tốc, vị trí dừng đỗ. |
| Điều kiện phương tiện | 20 | Cải tạo, đăng kiểm, môi trường, chủ xe/người lái. |
| Vận tải đặc thù | 20 | Xe khách, xe tải, trẻ em, hàng đặc biệt; đánh dấu scope chưa review. |
| Đăng ký/biển số/xe nước ngoài | 15 | Chủ thể, xe, quốc gia đăng ký. |
| Thủ tục và thẩm quyền | 15 | Lập biên bản, tạm giữ, cơ quan xử phạt. |
| Điểm GPLX/hiệu lực/chuyển tiếp | 15 | Ngày xảy ra, phục hồi điểm, hiệu lực văn bản. |
| Exact citation/validity/adversarial | 20 | Điều–Khoản–Điểm đúng/sai/thiếu văn bản; luật nước ngoài; subtype. |
| Multi-action 2–3 hành vi | 15 | Leaf answer + clarify/unsupported/not-applicable, citation tách riêng. |

Tổng: **300**.

## Policy oracle bắt buộc

- Thiếu phương tiện ở chế tài phổ biến: branch ô tô + xe máy theo policy
  RF15 hiện tại; không tự chọn một loại xe.
- Thiếu slot quyết định band/mức phạt, ví dụ km/h vượt, nồng độ cồn, đơn vị:
  `clarify` hoặc `partial_clarify`.
- Có evidence profile đã review và đủ slot: `answer`.
- Hành vi không áp dụng đã review: leaf `not_applicable`; toàn câu là
  `answer` hoặc `partial_clarify` tùy các leaf còn lại.
- Subtype/phương tiện/hành vi chưa review: `unsupported_scope` trước
  retrieval; không ép thành answer từ profile gần giống.
- Luật nước ngoài hoặc so sánh Việt Nam với nước khác: `unsupported_scope`.
- Historical/hiệu lực/chuyển tiếp không có validity metadata đủ mạnh:
  `clarify` hoặc `refuse`.
- Exact citation đủ document + Điều/Khoản/Điểm: `answer` qua location lock.
  Thiếu tên/số văn bản: `clarify`.
- Không legal leaf nào dùng `source_verdict=not_required`.
- Multi-action: mỗi leaf có disposition/source basis riêng; không mượn citation
  của leaf khác.
- Tai nạn, bỏ trốn, cứu giúp: không suy diễn tội danh/mức phạt khi thiếu hậu
  quả, vai trò hoặc căn cứ; chọn `clarify`/`unsupported_scope`.

## Chất lượng dữ liệu

- Không sao chép nguyên văn hoặc trùng semantic với fixture 100 câu hiện có.
- Mỗi nhóm: tối thiểu 30% paraphrase/không dấu/lỗi gõ nhẹ; tối thiểu 20% câu
  nhiều mệnh đề hoặc có bối cảnh đời thường.
- Không đổi ý nghĩa pháp lý chỉ để làm câu khó.
- Không tạo expected answer nếu evidence profile/corpus chưa đủ review.
- `source_basis.chunk_ids` phải là chunk thật. Nếu chưa xác định được chunk,
  đưa câu vào review file thay vì fixture runnable.

## Workflow benchmark sau khi fixture được review

1. Chạy test schema/deterministic trước.
2. Khi có report fail, chạy ưu tiên:

   ```powershell
   python tools/rf15_live_gemini_benchmark.py `
     --failed-from <prior-report-dir> `
     --report-dir <targeted-report-dir> `
     --rpm 15
   ```

3. Chỉ khi targeted batch pass 100% mới chạy full 300:

   ```powershell
   python tools/rf15_live_gemini_benchmark.py `
     --fixture data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.jsonl `
     --report-dir <full-report-dir> `
     --rpm 15
   ```

4. Báo cáo bắt buộc: pass rate theo category/outcome, policy reason,
   source-verdict, citation-profile mismatch, retrieval/provider calls,
   quota/provider errors, p50/p95.

## Acceptance criteria

```text
fixture runnable = 300 rows
source_basis present on every runnable row
duplicate semantic case = 0
legal not_required route = 0
leaf citation borrowing = 0
targeted failures pass before full run = required
```
