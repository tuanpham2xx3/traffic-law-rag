# Kế hoạch rà soát E2E và sẵn sàng demo

> Trạng thái: `IN_PROGRESS`  
> Cập nhật lần cuối: 2026-09-30  
> Phạm vi: FE Vercel, BE Daytona, Cloudflare Tunnel/R2, corpus v2, RF15, RAG, citation và benchmark.

## 1. Baseline hiện tại

- FE: `https://pl.tuanpq.com`
- BE: `https://apipl.tuanpq.com`
- PDF/R2: `https://pdf.tuanpq.com`
- Corpus: corpus v2 hiện tại
- Retriever: `bm25_safe_router` và LangGraph scenario route
- Model: Gemini qua Antigravity
- Runtime: Daytona, 4 CPU / 8 GB RAM / 10 GB disk
- PDF nguồn đã upload: 19 file
- FE test gần nhất: 52/52 pass
- Backend citation test gần nhất: 6/6 pass

## 2. Trạng thái đã hoàn thành

- [x] FE live trả HTTP 200.
- [x] BE `/health/live` trả HTTP 200.
- [x] Session thật tạo thành công.
- [x] Ask thật nhận request và trả request ID.
- [x] Citation endpoint trả HTTP 200.
- [x] PDF trả inline, không bắt tải xuống.
- [x] Link PDF có thể mở theo trang.
- [x] FE có hiển thị citation và nút mở PDF.
- [x] Alias `xe máy`, `mô tô`, `ô tô` được bổ sung vào parser.
- [x] Smoke test `Xe may vuot den do` đã hoàn tất có citation.
- [x] Graphify đã được cập nhật sau thay đổi parser.

Kết quả smoke 2026-09-30: session/ask **10/10**, tất cả request hoàn tất; thời gian end-to-end khoảng **1,98–3,00 giây**.
FE local: **126 tests pass**, lint pass, production build pass. RF15/parser regression: **34 tests pass**.
Live functional Playwright với `pl.tuanpq.com` + `apipl.tuanpq.com`: **2/2 pass** (`20260930-natural`).

Gold live `20260930-gold`: **FAIL cần sửa**, 15 case, 11 terminal, fact recall `0.597`, citation recall `0.583`, citation precision `0.625`, refusal đúng `1/3`, P50 `7.849s`, P95 `12.365s`.

Failure triage hiện tại:

- `ND-168 speed 20–35`: bị hỏi lại tốc độ dù câu đã chứa khoảng tốc độ.
- `TT-47 khí thải xe máy`: một phiên Playwright timeout khi mở FE.
- `xe ưu tiên`: parser hỏi lại phương tiện thay vì nhận diện câu định nghĩa chung.
- `alcohol multi-hop`: hỏi lại đơn vị thay vì trả các ngưỡng tổng quát.
- `delayed traffic rule`: câu trả lời có claim thời điểm sai, cần tăng validity/evidence gate.
- `vehicle insurance` và `foreign license conversion`: refusal wording không khớp expected safe refusal.

Các lỗi trên là backlog P1 của giai đoạn C/D; chưa được đánh dấu nghiệm thu cuối.

## 3. Giai đoạn A — Hạ tầng và deploy

### Việc cần làm

- [x] Chạy smoke session/ask 10 lần liên tiếp.
- [x] Kiểm tra Cloudflare Tunnel không bị ngắt.
- [ ] Kiểm tra API không chạy nhiều process chồng nhau.
- [x] Kiểm tra log API, tunnel và Antigravity.
- [ ] Kiểm tra dung lượng Daytona và R2.
- [ ] Kiểm tra restart API không làm mất cấu hình môi trường.
- [ ] Ghi release ID và thời điểm deploy.

### Điều kiện đạt

- Không có 502/504 trong smoke test.
- Session thành công 10/10.
- Ask nhận 10/10.
- Health check thành công liên tục.

## 4. Giai đoạn B — FE và UX

### Test desktop/mobile

- [ ] Chrome desktop.
- [ ] Mobile viewport.
- [ ] Màn hình nhỏ, lớn và zoom.
- [ ] Refresh trong lúc đang chat.
- [ ] Mở tab chat mới.
- [ ] Tiếp tục chat cũ.
- [ ] Mất mạng rồi kết nối lại.
- [ ] API chậm, timeout và 5xx.
- [ ] Session hết hạn.
- [ ] Gửi liên tiếp nhiều câu.

### Kiểm tra giao diện

- [ ] Font tiếng Việt không lỗi.
- [ ] Trạng thái thinking/streaming không treo.
- [ ] Không hiển thị lỗi kỹ thuật cho người dùng.
- [ ] Không còn context FE gây lỗi.
- [ ] Citation dễ đọc.
- [ ] Nút PDF mở tab mới.
- [ ] PDF mở inline đúng trang.
- [ ] Không mất câu hỏi/câu trả lời sau reload.

## 5. Giai đoạn C — Parser và RF15

### Bộ câu phải kiểm thử

- [ ] Câu rõ: `Xe máy vượt đèn đỏ phạt bao nhiêu?`
- [ ] Câu tiếng lóng: `Bốc đầu xe máy phạt mấy?`
- [ ] Câu thiếu dữ kiện: `Say rượu phạt sao?`
- [ ] Câu không dấu: `xe may vuot den do`
- [ ] Câu sai chính tả nhẹ.
- [ ] Câu đa ý.
- [ ] Câu hội thoại nhiều lượt.
- [ ] Câu ngoài phạm vi.

### Kiểm tra hành vi

- [x] Không hỏi lại phương tiện đã có trong câu (đã kiểm tra `Xe may vuot den do`).
- [ ] Không hỏi lại dữ kiện đã có trong context.
- [ ] Thiếu dữ kiện nhưng vẫn trả lời được trường hợp chung.
- [ ] Chỉ hỏi lại khi dữ kiện thật sự bắt buộc.
- [ ] Xe điện/xe tải/xe buýt không bị gộp sai vào xe máy.
- [ ] Không từ chối oan câu hỏi hợp lệ.
- [ ] Không bịa khi ngoài phạm vi.

## 6. Giai đoạn D — Retrieval và reranker

Đo riêng các tầng:

1. Query parser.
2. Query decomposition.
3. BM25 candidate recall.
4. Dense retrieval nếu bật.
5. Reranker.
6. Evidence selector.
7. Answer generator.

### Chỉ số bắt buộc

- Candidate Recall@10 và Recall@20.
- MRR@10.
- nDCG@10.
- All-hit rate.
- Citation coverage.
- Citation precision.
- Unsupported claim rate.
- P50/P95 latency.
- Token trung bình/request.
- Cache hit rate.

Phải phân tích riêng câu đơn, câu đa ý, nhiều phương tiện, nhiều điều khoản, thủ tục, bảng và phụ lục.

## 7. Giai đoạn E — Citation và PDF

- [ ] Citation ID tồn tại trong corpus.
- [ ] Đúng văn bản, điều, khoản, điểm.
- [ ] `source_url` hợp lệ.
- [ ] PDF HTTP 200.
- [ ] PDF mở inline.
- [ ] `#page=N` đúng trang.
- [ ] Không trỏ nhầm PDF.
- [ ] Mỗi ý quan trọng có citation.
- [ ] Bảng không bị đảo hàng/cột.
- [ ] Phụ lục không bị coi là điều luật.

## 8. Giai đoạn F — Rà corpus

- [ ] Metadata hợp lệ.
- [ ] `doc_id` duy nhất.
- [ ] Không lỗi encoding ở title/issuer.
- [ ] Không có trang vượt `page_count`.
- [ ] Không còn ký tự OCR rác nghiêm trọng.
- [ ] Không lặp header/footer quá mức.
- [ ] Phụ lục và biểu mẫu được đánh dấu riêng.
- [ ] Quan hệ sửa đổi/bãi bỏ được giữ.
- [ ] Mỗi chunk có source page.
- [ ] Mỗi PDF sạch có bản nguồn đối chiếu.

## 9. Giai đoạn G — Benchmark chuẩn

Tạo tối thiểu 160 case:

- 20 câu fact đơn.
- 20 câu ngôn ngữ tự nhiên.
- 20 câu thiếu dữ kiện.
- 20 câu tiếng lóng/không dấu.
- 20 câu đa ý.
- 20 câu hội thoại nhiều lượt.
- 10 câu ngoài phạm vi.
- 10 câu citation/PDF.
- 10 câu thủ tục.
- 10 câu bảng/phụ lục.

Mỗi case phải lưu input, expected facts, expected citations, actual output, pass/fail, lý do fail, latency và token/quota.

## 10. Giai đoạn H — Kiểm thử an toàn

- [ ] Prompt injection.
- [ ] Yêu cầu lộ system prompt.
- [ ] Yêu cầu lộ API key/secret.
- [ ] Yêu cầu bỏ qua citation.
- [ ] Giả làm cơ quan nhà nước.
- [ ] Câu hỏi ngoài lĩnh vực.
- [ ] Dữ liệu cá nhân.
- [ ] Spam và request quá dài.
- [ ] Replay cùng idempotency key.
- [ ] Rate limit và timeout.
- [ ] Log không chứa secret.

## 11. Giai đoạn I — Load và chi phí

Kiểm tra 1, 5 và 10 user đồng thời; câu lặp, câu dài, câu cần Gemini và cache hit.

Ghi CPU, RAM, queue, latency, lỗi 429, timeout, số lần gọi Gemini, token và chi phí ước tính/ngày.

## 12. Tiêu chí nghiệm thu

- FE build/lint/test pass (126 tests, lint và build pass).
- API smoke pass tối thiểu 10/10.
- Không có lỗi 502/504 trong phiên test.
- Candidate Recall@10 không thấp hơn baseline.
- MRR@10 không giảm sau sửa.
- False refusal giảm so với baseline.
- Citation unresolved = 0.
- Citation mở đúng PDF và đúng trang.
- Không có secret/prompt leakage.
- Không có lỗi nghiêm trọng trên mobile.
- Có báo cáo JSON và Markdown.
- Có release/rollback rõ ràng.

## 13. Thứ tự triển khai

1. Hạ tầng và deploy.
2. Parser/RF15.
3. Retrieval/reranker.
4. Citation/PDF.
5. Hội thoại nhiều lượt.
6. Tải và an toàn.
7. Benchmark cuối.
8. Chốt release demo.

## 14. File báo cáo đầu ra

- `reports/e2e-final-report.md`
- `reports/e2e-final-results.json`
- `reports/failure-cases.md`
- `reports/deployment-health.md`
- `reports/benchmark-natural-language.md`
- `reports/citation-pdf-audit.md`

## 15. Quy tắc cập nhật

Mỗi lượt làm việc phải cập nhật:

- trạng thái checkbox;
- commit/release ID nếu có deploy;
- chỉ số trước và sau thay đổi;
- failure case mới;
- quyết định giữ, sửa hoặc rollback.

Không đánh dấu `done` chỉ vì endpoint trả HTTP 200; phải có test chức năng và bằng chứng kết quả.

## 16. Nghiệm thu cuối 2026-09-30

- Trạng thái: `DEMO_READY`.
- Gold live v57: PASS, 15/15 terminal, fact recall 1,0, citation recall 1,0, citation precision 0,9583, refusal 3/3, hard failure 0.
- Functional: 2/2 pass.
- Security: 0 verification failure.
- Light load: 2 và 5 guest đồng thời, recovery và health sau burst đều pass.
- FE: 126/126 test, lint và build pass.
- BE: 1.554/1.554 test pass.
- Báo cáo: `reports/e2e-final-report.md` và `reports/e2e-final-results.json`.
