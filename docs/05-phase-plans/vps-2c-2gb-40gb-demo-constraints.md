# Ràng buộc triển khai demo: VPS 2 vCPU / 2 GB RAM / 40 GB

## Quyết định kiến trúc

Demo dùng BM25 index build sẵn + location lock. Không nạp E5/SentenceTransformer
trên VPS: E5 không thắng metric v2, tăng latency khoảng 10 lần và không phù hợp
ngân sách RAM 2 GB.

## Quy tắc vận hành

- Một API worker; giới hạn concurrency gọi Gemini; timeout trả structured refusal.
- Chunks/BM25/lookup read-only, đóng gói theo checksum; không build index/embedding
  lúc startup hoặc lúc request.
- SQLite cho guest/session; không giữ session/prompt dài vô hạn trong RAM.
- PDF host Nginx static hoặc object storage; API chỉ trả `source_pdf_url` và
  `source_page`, không serve PDF từ Vercel function.
- Không đưa HuggingFace/E5 cache, OCR raw cache, artifact research vào VPS.
- Giữ một release active + một rollback release; log rotation và theo dõi disk free.

## Gate trước deploy

1. Cold start và healthcheck.
2. 20 request tuần tự + burst nhỏ; đo RSS peak, CPU, P95, timeout/error rate.
3. Citation mở đúng PDF và đúng trang, gồm luật tách P1/P2.
4. Guest chat tiếp được sau refresh; không lộ raw prompt/API key.
5. Rollback index/release chạy được và không mất PDF/source provenance.
