# Ghi chú nghiên cứu retrieval cho đồ án: Corpus v2

## Câu hỏi nghiên cứu

Với corpus pháp luật giao thông tiếng Việt đã làm sạch, phương án nào lấy được
đúng căn cứ pháp lý tốt nhất: BM25, dense E5, hybrid, hay BM25 có khóa vị trí
pháp lý?

## Thiết kế đo

- Corpus candidate: 13 văn bản quy phạm, 5.088 chunks, 395 table facts đã duyệt.
- Gold chính: RF2 frozen, 50 case source-check/human-approved; 45 answerable,
  5 refusal.
- Các candidate dùng cùng corpus, Gold và `top_k=10`.
- Chỉ số: Any Recall@10, All Recall@10, MRR@10, latency trung bình/P95, empty
  rate và accuracy của câu có `văn bản + điều + khoản + điểm`.

## Kết quả thực nghiệm

| Candidate | Any Recall@10 | MRR@10 | Latency trung bình | Quyết định |
| --- | ---: | ---: | ---: | --- |
| BM25 thuần | 38/45 = 84,44% | baseline | - | baseline lexical |
| BM25 + location lock | 42/45 = 93,33% | - | - | candidate demo |
| BM25 safe router | 84,44% | 0,500 | 22,2 ms | baseline Phase 4 |
| BM25 + E5 hybrid | 84,44% | 0,499 | 225,1 ms | không promote |

Location lock trả đúng 12/12 câu có Điều/Khoản/Điểm. Nó mở rộng canonical ID
`LAW-TTATGTDB-2024` sang hai file vật lý `P1/P2` trước khi exact-match.

E5 dùng `intfloat/multilingual-e5-base`, prefix chuẩn `query:` và `passage:`,
768 chiều. Cache v2 build thành công khoảng 14,5 MB. E5/hybrid không tăng recall
hay MRR trên Gold hiện tại nhưng tăng độ trễ khoảng 10 lần.

## Lý do lựa chọn

Chọn **BM25 + location lock** cho demo vì đặc trưng câu hỏi pháp luật chứa từ
khóa và trích dẫn chính xác, đạt số đo tốt nhất hiện tại, nhẹ cho VPS 2 GB và dễ
truy vết/rollback. E5 được giữ ở chế độ research/shadow.

Kết luận phải viết đúng phạm vi: trên corpus, Gold và cấu hình của đề tài này,
BM25 + location lock tốt hơn; không kết luận BM25 luôn tốt hơn embedding.

## Failure còn mở

Ba case chưa hit: vượt đèn đỏ xe máy, vượt đèn đỏ ô tô, và multi-hop bán xe/thu
hồi đăng ký-biển số. Không sửa Gold để tăng điểm; đưa vào failure ledger và
holdout/iteration tiếp theo.

## Khi trình bày hội đồng

- E5 đã được thử và đo, không bị bỏ qua.
- Không chọn E5 vì không thắng metric nhưng tăng latency.
- Gemini chỉ sinh câu trả lời từ evidence retriever; không phải nguồn luật.
- Trước nghiệm thu cuối cần holdout mới, freeze checksum, rồi chấm citation,
  groundedness, completeness và refusal riêng.

## Hạng mục bắt buộc trước demo: mở nguồn PDF theo citation

Mỗi citation API phải có `doc_id`, `source_page`, `source_pdf_url` và `chunk_id`.
FE hiển thị nút **Xem văn bản gốc — trang X**, mở PDF công khai/signed URL theo
`source_pdf_url#page=source_page`. PDF gốc nên đặt ở object storage (R2/Supabase
Storage) hoặc VPS Nginx static, không đặt trong Vercel function.

Sau demo cơ bản có thể dùng PDF.js để highlight đúng đoạn bằng text anchor hoặc
tọa độ. Trước khi deploy phải smoke test từng document: URL mở được, số trang
khớp `tc_page`, không lộ file ngoài corpus và citation không trỏ nhầm P1/P2.

## Backlog sau demo: trả lời theo nhánh điều kiện, không hỏi dồn user

Mục tiêu là chuyển từ hành vi v1 “thiếu slot thì hỏi lại” sang “trả lời khung
pháp lý trước, chỉ hỏi tối đa một biến quyết định ở cuối”. Điều này phù hợp cho
các câu hỏi giao thông tự nhiên như vượt đèn đỏ, nồng độ cồn và tốc độ.

Phân tách trách nhiệm:

| Lớp | Nhiệm vụ |
| --- | --- |
| Query parser | Nhận diện hành vi; trích xuất phương tiện/tốc độ/nồng độ đã có; đánh dấu `missing_decisive_slots` và độ tin cậy. Không quyết định hỏi lại. |
| Retriever | Lấy tất cả nhánh luật có thể áp dụng, gồm ngoại lệ/các mức/ngưỡng. |
| Answer planner | Chọn: kết luận cụ thể, trả lời theo nhánh, hoặc trả lời khung + một câu hỏi làm rõ. |
| Gemini | Diễn đạt tự nhiên từ evidence pack đã chọn; không suy đoán slot người dùng chưa xác nhận. |

Chính sách đề xuất:

1. Đủ dữ kiện: trả lời kết luận cụ thể và citation.
2. Thiếu dữ kiện nhưng vẫn có khung luật: nêu các nhánh và điều kiện thay đổi kết quả.
3. Thiếu biến làm thay đổi kết luận/mức phạt: nêu khung trước, hỏi đúng một biến quyết định.
4. Thiếu căn cứ trong corpus hoặc ngoài phạm vi: refusal có kiểm soát.

Session memory chỉ lưu sự kiện do user tự nói (ví dụ `vehicle_type=xe_may`), có
thể sửa ở lượt sau; không biến suy đoán của model thành context. Cần thêm Gold
cases cho conditional answer, multi-turn clarification và chống giả định sai
trước khi promote tính năng này.
