# Handoff backend: API usage và model-role routing

Ngày cập nhật: 30/06/2026.

## Đã triển khai

1. Profile quota theo model tại `config/gemini.usage-profiles.json`.
2. Reservation SQLite hai giai đoạn `reserve/commit/cancel`.
3. Đối soát token vào đúng cửa sổ lúc request bắt đầu.
4. RPM/RPD/TPM và input/output/thought/total token.
5. Mức cảnh báo utilization: 70% notice, 85% warning, 90% critical.
6. Protected endpoint `GET /ops/api-usage`.
7. Router vai trò nội bộ:
   - `rag` → `gemini-3.1-flash-lite`
   - `chore` → `gemma-4-26b-a4b-it`
   - `chore_hard` → `gemma-4-31b-it`

## Chưa nối vào request flow production

### Dispatcher việc vặt

Public API hiện chỉ có contract hỏi đáp RAG. Chưa có trường `task_role` đáng tin
cậy và chưa có endpoint/job worker riêng cho việc vặt. Vì vậy
`ModelRoleRouter` đã sẵn sàng nhưng chưa được gọi từ `/v1/ask`.

Agent backend tiếp theo cần:

1. Chốt contract nội bộ hoặc queue job cho `chore`/`chore_hard`.
2. Không cho client public tự chọn model trực tiếp.
3. Backend phải gán role từ loại job đã xác thực.
4. Tạo `GeminiRuntime` riêng cho từng role/model để profile quota đúng model.
5. Không dùng Gemma cho câu trả lời luật cần source verification mặc định.

### Gửi cảnh báo chủ động

Đã bổ sung `UsageAlertMonitor` để chuyển status quota thành `AlertEvent`, dùng
`AlertDispatcher` hiện hữu cho suppression/recovery. Project label và model ID
được băm trước khi vào payload; chiều quota vượt ngưỡng vẫn được giữ để vận
hành. Tên đầy đủ chỉ xem tại protected ops endpoint. Monitor được thiết kế cho
background/operations poller, không gửi mạng đồng bộ trên request path.

FastAPI hiện khởi tạo Telegram transport từ secret production và chạy monitor
bằng background task có start/stop theo lifespan. Poll interval mặc định 60
giây, cấu hình bằng `TRAFFIC_RAG_API_USAGE_ALERT_INTERVAL_SECONDS`. Việc gửi
Telegram chạy ngoài event loop để không chặn request.

### Token estimation

Ước lượng trước request hiện dùng `ceil(len(prompt) / 2)`, bảo thủ cho text tiếng
Việt. Số thực được reconcile sau response. Chưa gọi `countTokens` vì việc đó tạo
thêm request và latency.

Hướng cải thiện:

- Tokenizer local tương thích từng model; hoặc
- calibration định kỳ từ sai lệch estimate/actual; hoặc
- `countTokens` chỉ cho prompt rất lớn gần TPM threshold.

### Đồng bộ quota từ Google

Profile hiện là cấu hình local có review. Chưa có API ổn định để tự lấy active
rate limits của từng AI Studio project. Agent vận hành phải đối chiếu AI Studio
khi tier/quota thay đổi rồi cập nhật JSON profile.

### Notification và dashboard UI

Đã có dashboard nội bộ trên ops hostname, đọc `GET /ops/api-usage`, tự refresh
30 giây và hiển thị RPM/TPM/RPD, token theo ngày, reset time và alert level.
Trang gốc ops yêu cầu Access JWT tại origin; bundle không chứa API key.

## Quy tắc an toàn

- Quota Google tính theo project, không theo API key.
- Key cùng project phải dùng cùng `GEMINI_API_PROJECTS` label.
- Không lưu hoặc trả raw API key.
- Chỉ cancel reservation khi chắc chắn provider call chưa bắt đầu.
- Lỗi sau khi request đã gửi phải giữ request count.
- Không suy luận task role bằng cách ghi raw query vào log/database.
- Client public không được truyền `task_role` hoặc `model_id`; backend gán role
  từ loại job đã xác thực.
- `rag` dùng Gemini Flash-Lite. Gemma chỉ xử lý job nội bộ có schema, không tạo
  câu trả lời pháp luật hoặc citation cho người dùng.

## Ảnh hưởng tới BE-10 đến BE-15

- BE-10 kiểm tra đủ ba model role, project mapping, quyền file usage SQLite và
  smoke quota/role isolation.
- BE-11 chỉ lưu `model_id`/role do backend quyết định; không nhận chúng từ client.
- BE-12 tái sử dụng `UsageTracker` làm enforcement ledger và ghi projection
  reporting sang Supabase; không xây quota engine thứ hai.
- BE-14 có thể dùng `chore_hard` cho structured compaction sau verification.
- BE-15 có thể dùng `chore` cho optional last-resort classifier; tối đa một
  provider call cho mỗi message và không fallback sang model thứ hai.

## Lệnh kiểm thử

```powershell
py -3 -m pytest -q tests/test_gemini_api_usage.py tests/test_gemini_runtime.py tests/test_model_roles.py
py -3 -m pytest -q tests/production/test_p10_15_monitoring.py
```

Kết quả regression toàn repo tại thời điểm handoff: `472 passed`.
