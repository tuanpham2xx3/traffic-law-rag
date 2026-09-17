# Khung thuyết trình đồ án — Legal RAG giao thông

## 1. Bài toán và rủi ro

- Người dùng hỏi bằng ngôn ngữ tự nhiên; văn bản pháp luật có cấu trúc Điều–Khoản–Điểm, quan hệ sửa đổi và hiệu lực theo thời gian.
- Sai nguồn hoặc thiếu ngoại lệ nguy hiểm hơn một câu trả lời kém tự nhiên.
- Mục tiêu: tìm đúng evidence, trả lời dễ hiểu và mở được PDF đúng trang.

## 2. Vì sao v1 chưa đủ

- OCR còn rác; bảng/form bị nhận diện sai; nguồn và trang chưa nhất quán.
- Parser hỏi lại quá nhiều thông tin, làm trải nghiệm demo nặng nề.
- Một số metric cũ là evidence-oracle, không phải chất lượng câu trả lời tự sinh.

## 3. Pipeline v2

`PDF gốc → extraction/OCR theo trang → clean/review → phân loại luật–bảng–form → chunk Điều/Khoản/Điểm + provenance → BM25/E5 → structural evidence pack → Gemini → citation guard`.

## 4. Dữ liệu

- 13 văn bản quy phạm trong normative corpus.
- 5.088 chunks; 395 table facts đã duyệt.
- Gold 150 câu đã review; 138 câu answerable dùng cho retrieval, 12 câu thiếu dữ kiện dành cho refusal/abstention.

## 5. Thiết kế thí nghiệm

- Cùng corpus, Gold, top-k=10 và cache embedding.
- So sánh BM25, E5, hybrid RRF, router/filter, rerank và mở rộng cấu trúc.
- Tách retrieval khỏi generation; không dùng sealed holdout để tune.

## 6. Hành trình kết quả

- BM25 full: Any Recall@10 94,93%.
- BM25 + E5 RRF: 96,38%, nhưng có regression.
- Thêm structural anchor: 97,83%, không regression so với BM25 full.
- Thêm parent→children expansion: 99,28% (137/138), không any-hit regression so với anchor.
- Một case còn thiếu do quan hệ văn bản sửa đổi ND-241/ND-165 chưa có temporal resolver đáng tin.

## 7. Answer pilot

- Flash/9Router, 10 câu cân bằng: citation faithfulness 100%, expected-citation hit 100%, measured fact coverage 96,67%, latency trung bình 7,0 giây.
- Một “miss” là Gold lệch phạm vi câu hỏi; không ép model trả lời thừa để lấy điểm.
- Đây là pilot nhỏ, chưa phải kết luận production.

## 8. Quyết định kiến trúc demo

- VPS 2C/2GB không chạy model embedding/Gemini local.
- Corpus/index build offline; VPS chạy API một worker, index read-only và gọi Gemini qua API.
- Pro dùng reviewer offline; Flash phù hợp hơn cho generation nhưng vẫn cần timeout, cache và concurrency limit.
- PDF đặt ở object storage/Nginx; citation trả `source_pdf_url#page=X`.

## 9. Điểm mới và đóng góp

- Corpus pháp luật sạch có provenance và ledger rủi ro.
- Benchmark tách retrieval, evidence packing, generation và refusal.
- Mở rộng cấu trúc nhẹ theo Điều–Khoản–Điểm, phù hợp tài nguyên thấp.
- Báo cáo cả thí nghiệm thất bại và bug metric, không chỉ kết quả đẹp.

## 10. Giới hạn và hướng tiếp theo

- Xây temporal/amendment resolver có dữ liệu hiệu lực được xác minh.
- Review Gold scope và tạo sealed holdout mới.
- Benchmark 30–50 câu answer trước, sau đó full dev; đo RAM/CPU/P95 trên VPS thật.
- Hoàn thiện link PDF đúng trang và kiểm thử E2E.
