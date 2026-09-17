# Ghi chú nghiên cứu corpus/OCR cho đồ án: Corpus v2

## Vấn đề dữ liệu

PDF pháp luật có thể là text-native hoặc scan, thường lẫn header Công báo, số
trang, chữ ký số, ký tự OCR rác, bảng nhiều cột và phụ lục biểu mẫu. Đưa thẳng
những phần này vào embedding làm sai ngữ nghĩa và tăng nhiễu retrieval.

## Pipeline corpus

1. Giữ PDF gốc làm nguồn sự thật và provenance.
2. Chọn text extraction hoặc OCR theo từng trang; lưu `tc_page`, method và page.
3. Làm sạch ký tự rác, header/footer lặp, số trang đứng riêng và lỗi OCR có ngữ
   cảnh; không tự bịa nội dung luật.
4. Phân biệt phần quy phạm với phụ lục biểu mẫu. Form trống không vào normative
   index; giữ riêng để tra cứu khi cần.
5. Chuyển bảng đã xác nhận thành semantic facts có tiêu đề, hàng/cột/đơn vị/trang.
6. Chunk theo Chương -> Mục -> Điều -> Khoản -> Điểm, kèm `doc_id`, source page,
   content hash và quan hệ hiệu lực/sửa đổi khi có.
7. Gemini qua 9Router chỉ dùng để audit/đề xuất; deterministic check và PDF gốc
   quyết định cuối cùng.

## Trạng thái corpus candidate

- 13 văn bản quy phạm được phép ingest.
- 5.088 chunks.
- 395 table facts đã duyệt.
- Forms raw, bảng pending và cache review không nằm trong normative index.
- Corpus checksum: `679adf88cc84cc2f1f23ef111f7f6a2dfe65c67749b0425285ffa2ef836bad64`.

## Chỉ số cần ghi trong báo cáo

| Nhóm | Số liệu phải báo cáo |
| --- | --- |
| Coverage | PDF/văn bản ingest, loại trừ, page count |
| OCR | text-native/OCR, trang review, correction ledger, risk còn mở |
| Structure | chunks theo document, Điều/Khoản/Điểm coverage, orphan rate |
| Tables/forms | bảng semantic đã duyệt, pending/excluded forms |
| Provenance | tỷ lệ chunk có doc/page/hash, checksum build tái lập |
| Quality | sample lỗi trước/sau, lỗi critical còn mở, người/AI review boundary |

## Cách diễn giải khoa học

Không nói corpus "sạch tuyệt đối". Cách nói đúng: corpus là candidate đã kiểm
soát provenance, có ledger correction/risk, loại phần không phù hợp khỏi index và
có thể tái build cùng checksum. Các risk còn lại phải được liệt kê, không ẩn.

## Hình nên đưa vào slide/báo cáo

`PDF gốc -> extraction/OCR -> clean + review -> luật/form/table phân loại ->
semantic chunks + provenance -> BM25/vector -> evidence -> Gemini + citation guard`.

## Việc trước nghiệm thu cuối

Freeze corpus và Gold checksum; chạy lại build; tạo holdout mới; đối chiếu source
page cho sample/risk cao; ghi environment, command, thời gian, RAM/VRAM và artifact
index để người khác có thể tái lập.
