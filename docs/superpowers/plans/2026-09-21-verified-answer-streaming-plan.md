# Kế hoạch streaming câu trả lời có kiểm chứng

Ngày lập: 2026-09-21
Phạm vi: `frontend-v2` + API/RAG runtime, triển khai trên VPS 2 vCPU / 2 GB RAM / 40 GB và Vercel.

## Trạng thái thực hiện

- Pha A: **hoàn thành và đã deploy production** ngày 2026-09-21.
- Production deployment: `dpl_EAxfuARhWFFygcyesNVoZ7eMFQzD`, alias `https://pl.tuanpq.com`.
- FE hiển thị các stage backend ngay khi xử lý, sau đó reveal câu trả lời đã xác minh theo cụm từ tiếng Việt.
- Nội dung lịch sử và người dùng bật reduced motion được hiển thị ngay; citation/action chỉ xuất hiện sau khi reveal xong.
- Pha B: **Done**. Gemini dùng `streamGenerateContent`, buffer nội bộ và ghi first-chunk/chunk-count metrics; thought parts không đi vào structured response.
- Pha C-safe: **Done**. Backend phát `answer_delta` có sequence chỉ sau khi toàn bộ kết quả đạt `source_verdict=passed`; raw token vẫn không được phát trước bước kiểm chứng.
- Pha C theo claim trước khi hoàn tất toàn bộ câu trả lời: chưa bật vì runtime hiện dùng một JSON answer contract; cần một benchmark/gate riêng trước khi thay đổi contract pháp lý.
- Nghiệm thu hiện tại: FE `95/95`, BE/runtime `87/87`, production verified-stream E2E pass, context tuần tự pass `6.7s`.

## 1. Mục tiêu

- Người dùng thấy phản hồi trạng thái gần như ngay sau khi gửi câu hỏi, thay vì chờ khoảng 6 giây trong im lặng.
- Câu trả lời xuất hiện dần theo từ/cụm từ như chatbot hiện đại.
- Không phát ra nội dung pháp lý chưa qua kiểm chứng nguồn, không lộ chain-of-thought, prompt, model, khóa API hoặc metadata nội bộ.
- Giữ tương thích với luồng guest, lịch sử theo tab/trình duyệt và cơ chế polling hiện tại.
- Không làm tăng đáng kể RAM/CPU hoặc số lần ghi SQLite trên VPS 2-2-40.

## 2. Hiện trạng và quyết định kiến trúc

Hiện tại provider gọi Gemini bằng `generateContent` một lần. Endpoint SSE chỉ phát trạng thái request; khi hoàn tất mới gửi toàn bộ kết quả. FE vì vậy nhận một khối văn bản sau khi backend xử lý xong.

Gemini có `streamGenerateContent` qua SSE. Tuy nhiên, phát thẳng token của model là không phù hợp với RAG pháp luật vì pipeline hiện chỉ xác minh trích dẫn và kết luận sau khi đã có câu trả lời hoàn chỉnh.

Kiến trúc được chọn:

1. Phát ngay các sự kiện tiến độ an toàn: phân tích câu hỏi, tìm văn bản, kiểm tra nguồn, soạn câu trả lời, kiểm tra câu trả lời.
2. Provider có thể stream vào buffer nội bộ của backend để đo time-to-first-token và giảm độ trễ xử lý.
3. Chỉ phát nội dung ra FE sau ranh giới kiểm chứng:
   - Giai đoạn đầu: kiểm chứng toàn bộ rồi phát câu trả lời đã duyệt theo từng cụm từ.
   - Giai đoạn sau: kiểm chứng theo câu/claim rồi phát từng đoạn đã duyệt, nếu benchmark chứng minh an toàn.
4. Kết quả `completed` cuối cùng là bản chuẩn; FE đối chiếu và thay thế buffer hiển thị nếu có sai khác.
5. Nếu SSE lỗi hoặc mất kết nối, FE quay về polling hiện có và không mất câu trả lời.

## 3. Giao thức sự kiện

Giữ endpoint `/v1/requests/{request_id}/events`, bổ sung event có phiên bản:

- `status`: `{stage, label, seq, at}`.
- `source_ready`: metadata nguồn đã được backend cho phép công khai.
- `answer_delta`: `{text, seq}`; chỉ chứa nội dung đã qua cổng kiểm chứng.
- `completed`: kết quả cuối, citations, hash nội dung và request metadata công khai.
- `transport_error`: lỗi kết nối có thể retry; không chứa stack trace.

Mỗi event có `seq` tăng đơn điệu để FE bỏ bản trùng khi reconnect. Có heartbeat, giới hạn kích thước event và giới hạn tổng buffer cho mỗi request.

## 4. Các pha triển khai

### Pha A — UX an toàn, hiệu quả nhanh

Trạng thái: **Done**.

- Chuẩn hóa state machine tiến độ ở backend và FE.
- FE hiển thị trạng thái suy nghĩ thực tế, không giả tên công đoạn đã hoàn tất.
- Sau `completed`, dùng `Intl.Segmenter('vi', { granularity: 'word' })` để phát 1–3 từ mỗi 20–35 ms.
- Tăng kích thước cụm khi hàng đợi dài, dừng nhẹ ở dấu câu, hiển thị ngay nếu người dùng bật reduced motion.
- Markdown đang stream chỉ render theo khối ổn định; citations và source cards dùng dữ liệu cuối từ server.
- Cho phép dừng hiệu ứng mà không hủy câu trả lời đã hoàn tất.

### Pha B — Provider streaming nội bộ

Trạng thái: **Done**.

- Thêm interface streaming vào Gemini provider bằng `streamGenerateContent`.
- Parser chịu được chunk JSON/SSE bị chia giữa ký tự UTF-8 hoặc giữa các frame.
- Buffer nội bộ tối đa 32–64 KB/request; không ghi SQLite theo token.
- Ghi metrics: provider first-token latency, thời gian sinh, số chunk, kích thước buffer và lỗi stream.
- Khi provider stream lỗi, tự động fallback một lần sang unary `generateContent`; tuân thủ rotation/retry budget hiện có.

### Pha C — Phát câu/claim đã kiểm chứng

Trạng thái: **Done ở chế độ fail-closed sau full verification**; incremental claim verification trước khi hoàn tất toàn bộ answer vẫn giữ feature boundary và chưa promotion.

- Chia đầu ra thành câu/claim hoàn chỉnh ở backend, không dùng token rời làm đơn vị kiểm chứng.
- Mỗi claim phải đi qua kiểm tra grounding/citation và policy trước khi tạo `answer_delta`.
- Claim chưa đủ bằng chứng được giữ lại, sửa hoặc loại; không phát rồi thu hồi.
- Chỉ bật qua feature flag sau khi vượt bộ gold và security regression.

### Pha D — hardening và rollout

- Canary 10%, 50%, 100%; theo dõi lỗi SSE, fallback, latency và tỷ lệ câu trả lời hoàn chỉnh.
- Có kill switch để quay về polling + final answer tức thì.
- Cập nhật tài liệu vận hành, bằng chứng benchmark và phần giải thích lựa chọn cho báo cáo đồ án.

## 5. Kiểm thử bắt buộc

### Unit và contract

- Provider: nhiều chunk, chunk rỗng, Unicode tiếng Việt bị tách, frame JSON dở dang, timeout và quota error.
- SSE: thứ tự `seq`, deduplicate, heartbeat, reconnect, event-size cap và backpressure.
- FE: segment tiếng Việt, Markdown chưa hoàn chỉnh, abort/unmount, tab nền, reduced motion và final reconciliation.
- Persistence: chỉ lưu câu trả lời cuối; reload hội thoại nhận đúng nội dung và citations.

### Security và pháp lý

- Không stream chain-of-thought, system prompt, model name, API key, filesystem path, stack trace hoặc metadata nội bộ.
- Prompt injection không làm thay đổi event protocol hay phát dữ liệu ngoài allowlist.
- Không có `answer_delta` trước khi qua cổng kiểm chứng tương ứng.
- Lỗi verifier phải fail-closed: giữ nội dung và trả thông báo an toàn hoặc fallback.

### E2E và benchmark

- Chat mới, chat nối tiếp có context, reload URL hội thoại, reconnect SSE, mạng chậm, rate limit và provider failover.
- So sánh trước/sau: time-to-first-status, provider first-token, time-to-first-safe-text, tổng latency, RAM, CPU và số request provider.
- Chạy lại full gold/eval hiện hành; không chấp nhận giảm chất lượng hoặc sai citations để đổi lấy cảm giác nhanh.

## 6. Tiêu chí nghiệm thu đề xuất

- Trạng thái đầu tiên xuất hiện trong 300 ms sau khi API chấp nhận request ở điều kiện mạng bình thường.
- Nội dung cuối trên FE khớp 100% với `completed` sau reconciliation.
- Không có nội dung chưa kiểm chứng hoặc dữ liệu nội bộ trong stream ở toàn bộ security suite.
- Tỷ lệ hoàn tất/reconnect đạt 100% trong E2E bắt buộc.
- p95 tổng latency không tăng quá 10% so với baseline; RAM tăng thêm được đo và giữ trong ngân sách VPS.
- Pha C chỉ được promotion nếu gold benchmark không regression và audit thủ công mẫu claim đạt yêu cầu.

Các ngưỡng latency là mục tiêu ban đầu; phải chốt lại sau khi đo baseline thật ở Vercel và VPS.

## 7. Thứ tự file dự kiến thay đổi

- `traffic_rag/runtime/gemini.py`: provider streaming và parser frame.
- `traffic_rag/api/app.py`: event contract, buffer, heartbeat, fallback.
- `traffic_rag/config.py`: feature flags và giới hạn tài nguyên.
- `frontend-v2/src/lib/api.ts`: subscribe/reconnect/deduplicate.
- `frontend-v2/src/App.tsx` và component message: state machine, renderer theo cụm từ.
- Test Python, Vitest và Playwright tương ứng; tài liệu benchmark/triển khai.

## 8. Nguồn tham khảo

- Google Gemini API, phương thức `streamGenerateContent`: https://ai.google.dev/api/generate-content
- Google Gemini text generation và streaming: https://ai.google.dev/gemini-api/docs/generate-content/text-generation
- Vercel AI SDK `smoothStream`: https://ai-sdk.dev/docs/reference/ai-sdk-core/smooth-stream
- Vercel AI SDK UI stream protocol: https://ai-sdk.dev/docs/ai-sdk-ui/stream-protocol

## 9. Deliverable cho báo cáo đồ án

- Sơ đồ luồng unary cũ và verified streaming mới.
- Bảng benchmark trước/sau theo p50/p95, first status, first safe text, total latency, RAM/CPU.
- Bảng ablation: final-only, smooth-after-verify, provider-stream-buffered, verified-claim-streaming.
- Kết quả gold/security/E2E, lý do không phát raw token và giới hạn của phương pháp.
